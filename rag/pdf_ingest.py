"""Build a private, page-level corpus from explicitly reviewed PDFs."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse

COMMERCIAL = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0"}
ACADEMIC = COMMERCIAL | {"CC-BY-NC-4.0", "CC-BY-NC-SA-4.0", "CC-BY-NC-SA-3.0"}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def eligible(entry, mode):
    if mode not in ("commercial", "academic"):
        raise ValueError("Unknown corpus mode")
    allowed = COMMERCIAL if mode == "commercial" else ACADEMIC
    return (
        entry.get("approved") is True
        and entry.get("license") in allowed
        and all(isinstance(entry.get(k), str) and entry[k].strip()
                for k in ("title", "author", "url", "sha256", "review_note"))
        and urlparse(entry["url"]).scheme == "https"
        and bool(urlparse(entry["url"]).hostname)
        and bool(re.fullmatch(r"[0-9a-fA-F]{64}", entry["sha256"]))
    )


def build(registry, source_dir, output, mode):
    from pypdf import PdfReader
    source_dir = source_dir.resolve()
    entries = json.loads(registry.read_text(encoding="utf-8"))["documents"]
    output = output.resolve()
    if output.exists():
        raise FileExistsError("Choose a new private output directory")
    if output.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Output must be outside the public repository")
    documents, pages, seen = [], [], set()
    for entry in entries:
        if not eligible(entry, mode):
            continue
        path = (source_dir / entry["filename"]).resolve()
        if not path.is_relative_to(source_dir) or path.suffix.lower() != ".pdf":
            raise ValueError("Invalid source path")
        checksum = digest(path)
        if checksum != entry["sha256"].lower():
            raise ValueError("Source hash differs from reviewed copy")
        if checksum in seen:
            continue
        seen.add(checksum)
        reader = PdfReader(path)
        for number, page in enumerate(reader.pages, 1):
            content = " ".join((page.extract_text() or "").split())
            if not content:
                continue
            name = f"{checksum[:24]}-p{number}.txt"
            pages.append((name, content))
            documents.append({
                "source_id": f"{checksum[:24]}-p{number}",
                "title": f'{entry["title"]} — page {number}',
                "url": entry["url"],
                "path": name,
                "license": entry["license"],
                "approved_for_use": True,
                "author": entry["author"],
                "page": number,
                "sha256": checksum,
            })
    if not documents:
        raise ValueError("No approved readable pages")
    output.mkdir(parents=True, exist_ok=False)
    for name, content in pages:
        (output / name).write_text(content, encoding="utf-8")
    (output / "manifest.json").write_text(
        json.dumps({"documents": documents}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return len(documents)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("academic", "commercial"), default="commercial")
    args = parser.parse_args()
    print("Extracted pages:", build(args.registry, args.source_dir, args.output, args.mode))
