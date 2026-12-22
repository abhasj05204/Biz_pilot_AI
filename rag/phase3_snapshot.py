"""Reproduce the reviewed official PDF snapshot and check the private extract."""

import argparse
import json
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen

from pdf_ingest import MAX_BYTES, build, digest, eligible, quality

REGISTRY = Path(__file__).with_name("phase3_registry.json")
ROOT = REGISTRY.parents[1]


def acquire(output):
    output = output.resolve()
    if output.is_relative_to(ROOT):
        raise ValueError("Choose a private directory outside the repository")
    output.mkdir(parents=True, exist_ok=False)
    entries = json.loads(REGISTRY.read_text())["documents"]
    for entry in entries:
        if not eligible(entry, "review"):
            raise ValueError("Unreviewed acquisition")
        request = Request(entry["url"], headers={"User-Agent": "BizPilotResearch/1.0"})
        with urlopen(request, timeout=90) as response:
            raw = response.read(MAX_BYTES + 1)
        if not raw.startswith(b"%PDF") or len(raw) > MAX_BYTES:
            raise ValueError("Invalid PDF download")
        path = output / entry["filename"]
        with path.open("xb") as stream:
            stream.write(raw)
        if digest(path) != entry["sha256"]:
            raise ValueError("Publisher changed PDF; review the new version before use")
    return len(entries)


def verify(folder, registry=REGISTRY):
    folder = folder.resolve()
    entries = json.loads(registry.read_text())["documents"]
    approved = {e["sha256"].lower(): e for e in entries if eligible(e, "review")}
    manifest = json.loads((folder / "manifest.json").read_text())
    if (
        manifest.get("purpose") != "private_evaluation"
        or manifest.get("mode") != "review"
    ):
        raise ValueError("Wrong corpus scope")
    hashes = set()
    page_keys = set()
    counts = Counter()
    words = 0
    for item in manifest["documents"]:
        entry = approved[item["source_sha256"]]
        number = item["page"]
        key = (item["source_sha256"], number)
        path = (folder / item["path"]).resolve()
        if (
            number not in entry["approved_pages"]
            or key in page_keys
            or not path.is_relative_to(folder)
            or path.suffix != ".txt"
            or item["sha256"] in hashes
            or digest(path) != item["sha256"]
            or any(
                item.get(k) is not False
                for k in (
                    "release_approved",
                    "approved_for_external_provider",
                    "approved_for_training",
                )
            )
            or any(
                item[k] != entry[k]
                for k in ("author", "url", "license", "rights_url", "scope")
            )
        ):
            raise ValueError("Invalid page receipt")
        text = path.read_text(encoding="utf-8")
        n = len(text.split())
        if quality(text) or n != item["words"]:
            raise ValueError("Text quality check failed")
        hashes.add(item["sha256"])
        page_keys.add(key)
        counts[entry["filename"]] += 1
        words += n
    audit = json.loads((folder / "audit.json").read_text())
    total = sum(d.get("total_pages", 0) for d in audit["documents"])
    expected = {
        (d["source_sha256"], n)
        for d in audit["documents"]
        if d["status"] == "reviewed"
        for n in d["accepted"]
    }
    if expected != page_keys:
        raise ValueError("Audit and manifest mismatch")
    return {
        "documents": len(counts),
        "source_pages": total,
        "accepted_pages": len(page_keys),
        "excluded_pages": total - len(page_keys),
        "words": words,
        "manifest_sha256": digest(folder / "manifest.json"),
        "pages_per_source": dict(counts),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        acquire(args.directory / "sources")
        build(
            REGISTRY,
            args.directory / "sources",
            args.directory / "review_corpus",
            "review",
        )
        args.directory = args.directory / "review_corpus"
    print(json.dumps(verify(args.directory), indent=2))
