"""Inspect a local labelled industry CSV without exporting descriptions."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path


def audit(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"description", "industry", "group_id"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Missing required columns")
        counts, groups, descriptions = Counter(), defaultdict(set), defaultdict(set)
        missing = duplicates = total = 0
        seen = set()
        for row in reader:
            total += 1
            desc, label, group = ((row.get(k) or "").strip() for k in
                                  ("description", "industry", "group_id"))
            if not all((desc, label, group)):
                missing += 1
                continue
            normalized = " ".join(desc.casefold().split())
            key = (normalized, label, group)
            if key in seen:
                duplicates += 1
            seen.add(key)
            counts[label] += 1
            groups[label].add(group)
            descriptions[normalized].add((label, group))
    with path.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "sha256": checksum, "rows": total, "missing_rows": missing,
        "duplicate_rows": duplicates, "class_counts": dict(counts),
        "groups_per_class": {k: len(v) for k, v in groups.items()},
        "conflicting_labels": sum(len({x[0] for x in v}) > 1 for v in descriptions.values()),
        "cross_group_duplicates": sum(len({x[1] for x in v}) > 1 for v in descriptions.values()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.csv), indent=2))
