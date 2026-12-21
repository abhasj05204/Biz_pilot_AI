"""Build a private page corpus from reviewed source files and reviewed page ranges."""

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

COMMERCIAL = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "NIST-TECHNICAL-SERIES"}
ACADEMIC = COMMERCIAL | {"CC-BY-NC-4.0", "CC-BY-NC-SA-4.0", "CC-BY-NC-SA-3.0"}
REVIEW = ACADEMIC | {"US-GOV-PUBLIC-DOMAIN"}
MAX_BYTES = 50 * 1024 * 1024
MAX_PAGES = 1000
MIN_WORDS = 30


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def https_url(value):
    if not isinstance(value, str):
        return False
    parts = urlparse(value)
    return (
        parts.scheme == "https"
        and bool(parts.hostname)
        and not parts.username
        and not parts.password
    )


def eligible(entry, mode):
    allowed = {"commercial": COMMERCIAL, "academic": ACADEMIC, "review": REVIEW}
    if mode not in allowed:
        raise ValueError("Unknown corpus mode")
    pages = entry.get("approved_pages")
    return (
        entry.get("approved") is True
        and entry.get("license") in allowed[mode]
        and all(
            isinstance(entry.get(k), str) and entry[k].strip()
            for k in (
                "title",
                "author",
                "url",
                "sha256",
                "review_note",
                "rights_url",
                "scope",
                "reviewed_at",
            )
        )
        and https_url(entry["url"])
        and https_url(entry["rights_url"])
        and bool(re.fullmatch(r"[0-9a-fA-F]{64}", entry["sha256"]))
        and isinstance(pages, list)
        and bool(pages)
        and all(type(p) is int and p > 0 for p in pages)
        and len(set(pages)) == len(pages)
    )


def normalized(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def quality(text):
    if not text:
        return "blank"
    if "\ufffd" in text or any(unicodedata.category(c) == "Cc" for c in text):
        return "invalid_characters"
    if len(text.split()) < MIN_WORDS:
        return "short_or_image_only"
    if len(text.encode("utf-8")) > 2_000_000:
        return "oversize"
    return None


def source_path(root, filename):
    path = (root / filename).resolve()
    if not path.is_relative_to(root) or path.suffix.lower() != ".pdf":
        raise ValueError("Invalid source path")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Oversized PDF")
    return path


def inventory(source_dir):
    """Hash-only inventory, including pending rights reviews. No text extraction."""
    source_dir = source_dir.resolve()
    entries, seen = [], set()
    for candidate in sorted(source_dir.glob("*.pdf")):
        path = source_path(source_dir, candidate.name)
        sha = digest(path)
        entries.append(
            {
                "filename": candidate.name,
                "source_sha256": sha,
                "bytes": path.stat().st_size,
                "duplicate": sha in seen,
            }
        )
        seen.add(sha)
    return {"files": entries, "unique_files": len(seen)}


def build(registry, source_dir, output, mode):
    from pypdf import PdfReader

    source_dir = source_dir.resolve()
    entries = json.loads(registry.read_text(encoding="utf-8"))["documents"]
    output = output.resolve()
    if output.exists():
        raise FileExistsError("Choose a new private output directory")
    if output.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Output must be outside the public repository")
    if mode not in ("commercial", "academic", "review"):
        raise ValueError("Unknown corpus mode")
    documents, pages, seen, text_seen, audits = [], [], {}, set(), []
    for entry in entries:
        audit = {
            "filename": entry["filename"],
            "status": "excluded",
            "accepted": [],
            "skipped": {},
        }
        audits.append(audit)
        if not eligible(entry, mode):
            audit["reason"] = "permissions_or_scope"
            continue
        path = source_path(source_dir, entry["filename"])
        checksum = digest(path)
        if checksum != entry["sha256"].lower():
            raise ValueError("Source hash differs from reviewed copy")
        approval = (
            entry["license"],
            entry["url"],
            entry["rights_url"],
            tuple(sorted(entry["approved_pages"])),
            entry["scope"],
        )
        if checksum in seen:
            if approval != seen[checksum]:
                raise ValueError("Conflicting review for duplicate PDF")
            audit["reason"] = "duplicate_pdf"
            continue
        seen[checksum] = approval
        with path.open("rb") as file:
            reader = PdfReader(file)
            if reader.is_encrypted:
                raise ValueError("Encrypted PDF requires manual review")
            total = len(reader.pages)
            if total > MAX_PAGES or max(entry["approved_pages"]) > total:
                raise ValueError("PDF page count outside review")
            audit.update(status="reviewed", source_sha256=checksum, total_pages=total)
            for number in sorted(entry["approved_pages"]):
                content = normalized(reader.pages[number - 1].extract_text() or "")
                problem = quality(content)
                text_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
                if not problem and text_hash in text_seen:
                    problem = "duplicate_text"
                if problem:
                    audit["skipped"][str(number)] = problem
                    continue
                text_seen.add(text_hash)
                name = f"{checksum[:24]}-p{number}.txt"
                pages.append((name, content))
                audit["accepted"].append(number)
                documents.append(
                    {
                        "source_id": f"{checksum[:24]}-p{number}",
                        "title": f"{entry['title']} — PDF page {number}",
                        "url": entry["url"],
                        "path": name,
                        "license": entry["license"],
                        "approved_for_use": True,
                        "approved_for_training": False,
                        "approved_for_external_provider": False,
                        "release_approved": False,
                        "author": entry["author"],
                        "rights_url": entry["rights_url"],
                        "scope": entry["scope"],
                        "reviewed_at": entry["reviewed_at"],
                        "page": number,
                        "source_sha256": checksum,
                        "sha256": text_hash,
                        "words": len(content.split()),
                    }
                )
    if not documents:
        raise ValueError("No approved readable pages")
    output.mkdir(parents=True, exist_ok=False)
    for name, content in pages:
        (output / name).write_text(content, encoding="utf-8")
    (output / "manifest.json").write_text(
        json.dumps(
            {"mode": mode, "purpose": "private_evaluation", "documents": documents},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (output / "audit.json").write_text(
        json.dumps({"mode": mode, "documents": audits}, indent=2), encoding="utf-8"
    )
    return len(documents)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--mode", choices=("academic", "commercial", "review"), default="commercial"
    )
    parser.add_argument("--inventory", action="store_true")
    args = parser.parse_args()
    if args.inventory:
        print(json.dumps(inventory(args.source_dir), indent=2))
    elif args.registry and args.output:
        print(
            "Extracted pages:",
            build(args.registry, args.source_dir, args.output, args.mode),
        )
    else:
        parser.error("Provide registry and output for extraction")
