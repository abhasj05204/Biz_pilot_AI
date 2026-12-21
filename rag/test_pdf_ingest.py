import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pdf_ingest import build, digest, eligible, inventory


class LicenseTests(unittest.TestCase):
    def setUp(self):
        self.entry = dict(
            approved=True,
            license="CC-BY-NC-4.0",
            title="Example",
            author="Example author",
            url="https://example.org/book",
            rights_url="https://example.org/license",
            sha256="a" * 64,
            review_note="Reviewed",
            approved_pages=[1, 2],
            reviewed_at="2026-12-21",
            scope="Local fixture",
        )

    def test_noncommercial_excluded_from_commercial(self):
        self.assertFalse(eligible(self.entry, "commercial"))
        self.assertTrue(eligible(self.entry, "academic"))

    def test_unapproved_excluded(self):
        self.entry["approved"] = False
        self.assertFalse(eligible(self.entry, "academic"))

    def test_missing_attribution_excluded(self):
        self.entry["author"] = ""
        self.assertFalse(eligible(self.entry, "academic"))

    def test_invalid_mode_rejected(self):
        with self.assertRaises(ValueError):
            eligible(self.entry, "unknown")

    def test_invalid_hash_rejected(self):
        self.entry["sha256"] = "not-a-hash"
        self.assertFalse(eligible(self.entry, "academic"))

    def test_missing_hostname_rejected(self):
        self.entry["url"] = "https:///book"
        self.assertFalse(eligible(self.entry, "academic"))

    def test_open_license_allowed(self):
        self.entry["license"] = "CC-BY-SA-4.0"
        self.assertTrue(eligible(self.entry, "commercial"))

    def test_government_local_review_only(self):
        self.entry["license"] = "US-GOV-PUBLIC-DOMAIN"
        self.assertFalse(eligible(self.entry, "commercial"))
        self.assertTrue(eligible(self.entry, "review"))

    def test_no_page_review_excluded(self):
        for pages in [[], [True], [0], [1, 1], None]:
            self.entry["approved_pages"] = pages
            self.assertFalse(eligible(self.entry, "review"))


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "book.pdf"
        self.source.write_bytes(b"fixture")
        self.entry = dict(
            filename=self.source.name,
            approved=True,
            license="CC-BY-4.0",
            title="Example",
            author="Author",
            url="https://example.org/book",
            rights_url="https://example.org/license",
            sha256=digest(self.source).upper(),
            approved_pages=[1, 2, 3, 4, 5],
            reviewed_at="2026-12-21",
            scope="Local fixture",
            review_note="Test fixture",
        )
        self.registry = self.root / "registry.json"
        self.text = " ".join(["Sample text"] * 20)
        self.pages = [
            SimpleNamespace(extract_text=lambda t=t: t)
            for t in [
                self.text,
                "",
                self.text,
                "short",
                self.text + "\ufffd",
                "Unreviewed " * 45,
            ]
        ]

    def extract(self, entries, reader=None):
        self.registry.write_text(json.dumps({"documents": entries}))
        with patch(
            "pypdf.PdfReader",
            return_value=reader
            or SimpleNamespace(pages=self.pages, is_encrypted=False),
        ):
            return build(self.registry, self.root, self.root / "out", "commercial")

    def test_deduplication_page_provenance_and_quality(self):
        self.assertEqual(self.extract([self.entry, self.entry]), 1)
        manifest = json.loads((self.root / "out/manifest.json").read_text())
        self.assertEqual(manifest["purpose"], "private_evaluation")
        doc = manifest["documents"][0]
        self.assertEqual(doc["page"], 1)
        path = self.root / "out" / doc["path"]
        self.assertEqual(path.read_text(), self.text)
        self.assertEqual(doc["source_sha256"], self.entry["sha256"].lower())
        self.assertEqual(doc["sha256"], digest(path))
        self.assertFalse(doc["approved_for_external_provider"])
        self.assertFalse(doc["approved_for_training"])
        audit = json.loads((self.root / "out/audit.json").read_text())["documents"]
        self.assertEqual(
            set(audit[0]["skipped"].values()),
            {"blank", "duplicate_text", "short_or_image_only", "invalid_characters"},
        )
        self.assertEqual(audit[1]["reason"], "duplicate_pdf")

    def test_changed_pdf_rejected(self):
        self.source.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "hash"):
            self.extract([self.entry])
        self.assertFalse((self.root / "out").exists())

    def test_out_of_range_page_rejected(self):
        self.entry["approved_pages"] = [100]
        with self.assertRaisesRegex(ValueError, "page count"):
            self.extract([self.entry])

    def test_encrypted_rejected(self):
        with self.assertRaisesRegex(ValueError, "Encrypted"):
            self.extract([self.entry], SimpleNamespace(is_encrypted=True))

    def test_hash_inventory_only(self):
        (self.root / "copy.pdf").write_bytes(self.source.read_bytes())
        result = inventory(self.root)
        self.assertEqual(result["unique_files"], 1)
        self.assertEqual(sum(x["duplicate"] for x in result["files"]), 1)

    def test_conflicting_duplicate_review_rejected(self):
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            self.extract([self.entry, self.entry | {"approved_pages": [1]}])


class SnapshotTests(unittest.TestCase):
    def test_snapshot_verifies_and_rejects_modified_page(self):
        from phase3_snapshot import verify

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "test.pdf"
            source.write_bytes(b"fixture")
            entry = {
                "filename": source.name,
                "approved": True,
                "license": "CC-BY-4.0",
                "title": "Example",
                "author": "Author",
                "url": "https://example.org/book",
                "rights_url": "https://example.org/license",
                "sha256": digest(source),
                "approved_pages": [1],
                "reviewed_at": "2026-12-21",
                "scope": "Review",
                "review_note": "Fixture",
            }
            registry = root / "registry.json"
            registry.write_text(json.dumps({"documents": [entry]}))
            page = SimpleNamespace(extract_text=lambda: "business planning " * 20)
            with patch(
                "pypdf.PdfReader",
                return_value=SimpleNamespace(is_encrypted=False, pages=[page]),
            ):
                build(registry, root, root / "out", "review")
            result = verify(root / "out", registry)
            self.assertEqual(result["accepted_pages"], 1)
            next((root / "out").glob("*.txt")).write_text("changed")
            with self.assertRaisesRegex(ValueError, "receipt"):
                verify(root / "out", registry)


if __name__ == "__main__":
    unittest.main()
