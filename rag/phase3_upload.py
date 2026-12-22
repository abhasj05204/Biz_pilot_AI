"""Verify a reviewed ZIP, stage approved files only, and reproduce the combined corpus."""

import argparse
import hashlib
import json
import shutil
import stat
from collections import Counter
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from pdf_ingest import build, digest, eligible, MAX_BYTES
from phase3_snapshot import REGISTRY, ROOT, verify

AUDIT = Path(__file__).with_name("phase3_upload_audit.json")
COMBINED = Path(__file__).with_name("phase3_combined_registry.json")
MAX_ARCHIVE_BYTES = 1024 * 1024 * 1024
MAX_MEMBER_BYTES = 150 * 1024 * 1024
MAX_MEMBERS = 100


def stage_archive(archive, output, ledger, registry):
    """Hash every PDF member; write only reviewed bytes with a hash-derived filename."""
    output = output.resolve()
    if output.is_relative_to(ROOT) or output.exists():
        raise ValueError("Choose a fresh private staging directory")
    records = ledger["records"]
    expected = {}
    for record in records:
        for name in record["members"]:
            if name in expected:
                raise ValueError("Duplicate member in review ledger")
            expected[name] = record
    approved = {
        e["sha256"]: e for e in registry["documents"] if eligible(e, "commercial")
        and e["filename"] == e["sha256"] + ".pdf"
    }
    reviewed = {r["sha256"] for r in records if r["decision"] == "approved_private_review"}
    if approved.keys() != reviewed or len(expected) != ledger["expected_pdf_members"]:
        raise ValueError("Approval and archive ledger disagree")
    with ZipFile(archive) as z:
        infos = z.infolist()
        if len(infos) > MAX_MEMBERS or sum(i.file_size for i in infos) > MAX_ARCHIVE_BYTES:
            raise ValueError("Archive exceeds review limits")
        names = []
        for info in infos:
            path = PurePosixPath(info.filename)
            if (path.is_absolute() or ".." in path.parts or "\\" in info.filename
                or ":" in info.filename or stat.S_ISLNK(info.external_attr >> 16)):
                raise ValueError("Unsafe ZIP member")
            if info.is_dir():
                continue
            if info.filename not in expected or info.file_size > MAX_MEMBER_BYTES:
                raise ValueError("Unknown or oversized ZIP member")
            names.append(info.filename)
        if Counter(names) != Counter(expected.keys()):
            raise ValueError("ZIP does not match reviewed member list")
        output.mkdir(parents=True)
        try:
            seen = set()
            for info in infos:
                if info.is_dir():
                    continue
                record = expected[info.filename]
                sha = record["sha256"]
                if info.file_size != record["bytes"]:
                    raise ValueError("Member size differs from review")
                target = output / (sha + ".pdf") if sha in approved and sha not in seen else None
                if target and info.file_size > MAX_BYTES:
                    raise ValueError("Approved PDF exceeds extraction limit")
                h = hashlib.sha256()
                size = 0
                with z.open(info) as stream:
                    if target:
                        writer = target.open("xb")
                    else:
                        writer = None
                    try:
                        while block := stream.read(1024 * 1024):
                            size += len(block)
                            if size > info.file_size:
                                raise ValueError("Expanded member exceeds declared size")
                            h.update(block)
                            if writer:
                                writer.write(block)
                    finally:
                        if writer:
                            writer.close()
                if size != info.file_size or h.hexdigest() != sha:
                    raise ValueError("ZIP member differs from reviewed hash")
                seen.add(sha)
            if len(seen) != ledger["unique_pdfs"]:
                raise ValueError("Unique PDF count differs from review")
        except BaseException:
            shutil.rmtree(output)
            raise
    return len(approved)


def reproduce(archive, official_sources, output):
    output = output.resolve()
    if output.is_relative_to(ROOT) or output.exists():
        raise ValueError("Choose a fresh private output directory")
    ledger = json.loads(AUDIT.read_text(encoding="utf-8"))
    combined = json.loads(COMBINED.read_text(encoding="utf-8"))
    staged = output / "sources"
    stage_archive(archive, staged, ledger, combined)
    try:
        official = json.loads(REGISTRY.read_text(encoding="utf-8"))["documents"]
        for entry in official:
            source = official_sources / entry["filename"]
            if digest(source) != entry["sha256"]:
                raise ValueError("Official source differs from reviewed hash")
            shutil.copyfile(source, staged / entry["filename"])
        folder = output / "review_corpus"
        build(COMBINED, staged, folder, "review")
        return verify(folder, COMBINED)
    except BaseException:
        shutil.rmtree(output)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("official_sources", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(reproduce(args.archive, args.official_sources, args.output), indent=2))
