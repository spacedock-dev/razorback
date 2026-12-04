"""Reconcile receipts from verified indexes; never infer execution from membership."""

from collections import defaultdict


def reconcile(target, sources, receipts):
    parent = target["parent"]
    sources = {
        s["digest"]: (s, set(map(tuple, s["cells"])))
        for s in sources
        if s["parent_hash"] == target["parent_hash"]
        and (
            s["digest"] == target["digest"]
            or (target["purpose"] == "full" and s["purpose"] == "contributing")
        )
    }
    joined = defaultdict(list)
    for receipt in receipts:
        source = sources.get(receipt["index_digest"])
        cell = receipt["arm"], receipt["task"], receipt["attempt"]
        if (
            not source
            or cell not in source[1]
            or receipt["parent_hash"] != target["parent_hash"]
            or receipt["study"] != parent["study"]
            or receipt["setting"] != parent["setting"]
        ):
            continue
        if not isinstance(receipt.get("receipt_id"), str) or not receipt["receipt_id"]:
            raise ValueError("observed cell requires a receipt identity")
        group = joined[cell]
        # A receipt copied into a second eligible input is still one observation.
        if not any(
            {k: v for k, v in receipt.items() if k != "index_digest"}
            == {k: v for k, v in old.items() if k != "index_digest"}
            for old in group
        ):
            group.append(receipt)
    rows = {}
    for arm, task, attempt in target["cells"]:
        key = arm, task, attempt
        group = joined[key]
        outcome = (
            "missing"
            if not group
            else group[0]["outcome"]
            if len(group) == 1
            else "conflict"
        )
        rows[key] = dict(
            arm=arm, task=task, attempt=attempt, outcome=outcome, receipts=group
        )
    pairs = []
    for left, right in parent["contrasts"]:
        if (
            parent["arms"][left]["author_model"]
            != parent["arms"][right]["author_model"]
        ):
            continue
        for task, attempt in dict.fromkeys(
            (t, n) for a, t, n in rows if a in (left, right)
        ):
            pairs.append(
                (rows.get((left, task, attempt)), rows.get((right, task, attempt)))
            )
    return list(rows.values()), pairs


def from_artifacts(index_path, source_paths, receipt_paths):
    """Public aggregation boundary: accept frozen artifacts, not claimed selectors."""
    import json
    from razorback.spec.matrix import verified_children

    target, _ = verified_children(index_path)
    sources = [target, *(verified_children(path)[0] for path in source_paths)]
    receipts = (
        json.loads(line)
        for path in receipt_paths
        for line in path.read_text().splitlines()
    )
    return reconcile(target, sources, receipts)
