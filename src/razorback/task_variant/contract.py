"""Compare raw files and independently resolved pins, not neighboring variants."""

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import stat

from . import harbor
from .records import Bundle, Catalog, Entry, Manifest, Receipt, Release


def sha(data):
    return hashlib.sha256(data).hexdigest()


def expect(condition, field):
    if not condition:
        raise ValueError(f"{field}: missing, unsupported or differs from trusted input")


def regular(path):
    expect(stat.S_ISREG(path.lstat().st_mode), f"{path} (symlink or nonregular file)")
    return path.read_bytes()


def pairs(items):
    obj = dict(items)
    expect(len(obj) == len(items), "duplicate JSON key")
    return obj


def parse(data, model):
    return model.model_validate(json.loads(data.decode("utf-8"), object_pairs_hook=pairs))


def resolve(root, pin, model):
    path = Path(pin.path)
    expect(
        not path.is_absolute()
        and path.as_posix() == pin.path
        and ".." not in path.parts
        and "\\" not in pin.path,
        pin.path,
    )
    for part in path.parts:
        root = root / part
        expect(not root.is_symlink(), f"{root} symlink")
    data = regular(root)
    expect(sha(data) == pin.sha256, f"{model.__name__.lower()} {pin.path} sha256")
    return parse(data, model)


def check_instruction(raw, m, task, entry):
    offset = 0
    spans, briefs = [], []
    for segment in task.template:
        expect(len(segment) == 1, "template segment")
        kind, value = next(iter(segment.items()))
        if kind == "brief" and value is True:
            data = task.brief.encode()
            briefs.append([offset, offset + len(data)])
        elif kind == "literal" and isinstance(value, str):
            data = value.encode()
        elif kind == "slot" and value in entry.substitutions:
            data = entry.substitutions[value].encode()
            spans.append([value, offset, offset + len(data)])
        else:
            raise ValueError(f"template segment {segment!r} unresolved")
        expect(raw[offset : offset + len(data)] == data, f"instruction {kind} at byte {offset}")
        offset += len(data)
    expect(offset == len(raw), "instruction trailing literal")
    expect(briefs == [m.brief_range], "brief_range")
    expect(sha(task.brief.encode()) == m.brief_sha256, "brief_sha256")
    expect(sha(raw) == m.instruction_sha256, "instruction_sha256")
    counts = Counter(s[0] for s in spans)
    expect(spans == m.substitutions and "deliverable" in counts, "substitutions")
    expect(dict(counts) == m.counts, "counts")


def tree(directory):
    """Never follow symlinks or read a special file (including FIFOs)."""
    files = {}

    def visit(parent):
        for p in parent.iterdir():
            name = p.relative_to(directory).as_posix()
            expect("\\" not in name, f"ambiguous verifier path {name}")
            mode = p.lstat().st_mode
            expect(not stat.S_ISLNK(mode), f"{name} symlink")
            if stat.S_ISDIR(mode) and (name == "tests" or name.startswith("tests/")):
                visit(p)
            elif name.startswith("tests/"):
                files[name] = sha(regular(p))
            else:
                expect(name in {"manifest.json", "task.toml", "instruction.md"} and stat.S_ISREG(mode), name)

    visit(directory)
    return files


def check_variant(d, bundle, catalog, root, receipts, seen, images, v):
    expect(not d.is_symlink(), f"{d} symlink")
    m = parse(regular(d / "manifest.json"), Manifest)
    key = m.arm_id, m.split, m.canonical_task_id
    v.update(arm_id=m.arm_id, split=m.split, canonical_task_id=m.canonical_task_id)
    expect(key not in seen, "duplicate arm/task key")
    seen.add(key)
    expect(d.name == m.canonical_task_id, "basename/canonical_task_id")
    expect(m.arm_id in bundle.entries, "arm_id")
    entry = resolve(root, bundle.entries[m.arm_id], Entry)
    expect(entry.arm_id == m.arm_id, "arm_id")
    expect(
        m.split in catalog.tasks and m.canonical_task_id in catalog.tasks[m.split], "split/canonical_task_id"
    )
    task = catalog.tasks[m.split][m.canonical_task_id]
    release = resolve(root, entry.release, Release)
    v["release_qualification"] = release.qualification
    expect({"kit", "guide", "checker", "hull", "renderer", "base"} <= release.pins.keys(), "release.pins")
    expect(entry.author_platform in release.platforms, "author_platform")
    digest = release.platforms[entry.author_platform]
    expected = dict(
        catalog_revision=catalog.revision,
        catalog_sha256=bundle.catalog.sha256,
        template_revision=task.template_revision,
        set_id=task.set_id,
        inventory_sha256=task.inventory_sha256,
        release_version=release.release_version,
        release_manifest_sha256=entry.release.sha256,
        author_platform=entry.author_platform,
        final_image_digest=digest,
        run_command=entry.run_command,
        question_graph_sha256=task.question_graph_sha256,
        author_inputs=["instruction.md"],
    )
    for field, value in expected.items():
        expect(getattr(m, field) == value, field)
    expect((task.set_id is None) == (task.inventory_sha256 is None), "set_id/inventory_sha256")
    v.update(expected)
    expect(digest is not None, "final_image_digest")
    expect(
        images.setdefault((release.release_version, entry.author_platform), digest) == digest,
        "release/platform final_image_digest drift",
    )
    if (entry.author_platform, digest) in receipts:
        v["image_contents_attested"] = "attested"
    check_instruction(regular(d / "instruction.md"), m, task, entry)
    harbor.check(regular(d / "task.toml"), m.canonical_task_id, digest, v)
    actual = tree(d)
    for name in sorted(
        actual.keys()
        | task.verifier.keys()
        | m.verifier.keys()
        | {"tests/Dockerfile", "tests/test.sh", "tests/questions.json"}
    ):
        expect(
            name in actual and actual[name] == task.verifier.get(name) == m.verifier.get(name),
            f"verifier {name}",
        )
    expect(actual["tests/questions.json"] == task.question_graph_sha256, "question_graph_sha256")


def validate(variant_dirs, trusted_inputs):
    """Return a JSON-compatible group report. Only structural success is decidable here."""
    variants, errors, images, seen = [], [], {}, set()
    try:
        path = Path(trusted_inputs)
        root = path.parent
        bundle = parse(regular(path), Bundle)
        catalog = resolve(root, bundle.catalog, Catalog)
        expect(catalog.revision == bundle.catalog.revision, "catalog_revision")
        records = (resolve(root, pin, Receipt) for pin in bundle.receipts)
        receipts = {(r.author_platform, r.final_image_digest) for r in records}
    except (ValueError, OSError, RecursionError) as exc:
        errors.append(f"trusted_inputs: {exc}")
    for directory in variant_dirs:
        v = dict(
            path=os.fspath(directory),
            errors=[],
            release_qualification="unknown",
            harbor_schema="unknown",
            image_contents_attested="unknown",
            dispatch_authorized=False,
        )
        variants.append(v)
        try:
            if not errors:
                check_variant(Path(directory), bundle, catalog, root, receipts, seen, images, v)
        except (ValueError, OSError, RecursionError) as exc:
            v["errors"].append(str(exc))
        v["manifest_matches_pins"] = not errors and not v["errors"]
    if not variants:
        errors.append("variant_dirs: empty")
    return dict(
        manifest_matches_pins=not errors and all(v["manifest_matches_pins"] for v in variants),
        variants=variants,
        errors=errors,
    )
