"""Generic Harbor dataset "view family" seam.

A benchmark family that needs razorback-side view materialization (spider2-dbt, swe-bench-pro, ...) is an OPT-IN plugin: it registers
an object under the `razorback.harbor_families` entry-point group with `is_family(dataset_ref)` and
`materialize(selected_sources, view_root, view_mode) -> list[Path]`. Core translate resolves the family here and fails closed when a
dataset names a known plugin family whose plugin is not installed.
"""
from __future__ import annotations

import importlib.metadata
from typing import Protocol

from razorback.errors import SpecError

# Dataset short names that always need an opt-in family plugin (never the plain dataset path).
KNOWN_PLUGIN_FAMILIES: tuple[str, ...] = ("spider2-dbt", "swe-bench-pro", "ade-bench")


class HarborFamily(Protocol):
    name: str

    def is_family(self, dataset_ref: str) -> bool: ...

    def materialize(self, selected_sources, view_root, view_mode): ...


def dataset_short_name(dataset_ref: str) -> str | None:
    from harbor.models.package.reference import PackageReference

    try:
        return PackageReference.parse(dataset_ref).short_name
    except Exception:
        return None


def registered_families() -> dict[str, HarborFamily]:
    out: dict[str, HarborFamily] = {}
    for ep in importlib.metadata.entry_points(group="razorback.harbor_families"):
        obj = ep.load()
        if isinstance(obj, type):  # entry points may name the class; the registry holds an instance
            obj = obj()
        out[obj.name] = obj
    return out


def resolve_family(dataset_ref: str) -> HarborFamily | None:
    """Return the registered family claiming this dataset, or None for a plain Harbor dataset.

    Fails closed when the dataset names a known plugin family whose plugin is not installed."""
    families = registered_families()
    for fam in families.values():
        if fam.is_family(dataset_ref):
            return fam
    short = dataset_short_name(dataset_ref)
    if short in KNOWN_PLUGIN_FAMILIES:
        raise SpecError(
            f"`kind: harbor` dataset {short} needs its opt-in benchmark plugin "
            "(razorback-benchmarks: install it and its entry points); it is not part of the razorback core"
        )
    return None
