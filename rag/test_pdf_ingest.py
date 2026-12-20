import unittest
from pdf_ingest import eligible, build, digest
import tempfile
import json
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace


class LicenseTests(unittest.TestCase):
    def setUp(self):
        self.entry = dict(approved=True, license="CC-BY-NC-4.0",
                          title="Example", author="Example author",
                          url="https://example.org/book", sha256="a"*64,
                          review_note="Reviewed")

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


class ExtractionTests(unittest.TestCase):
    def test_deduplication_and_page_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "book.pdf"
            source.write_bytes(b"fixture")
            entry = dict(filename=source.name, approved=True,
                         license="CC-BY-4.0", title="Example", author="Author",
                         url="https://example.org/book", sha256=digest(source).upper(),
                         review_note="Test fixture")
            registry = root / "registry.json"
            registry.write_text(json.dumps({"documents": [entry, entry]}))
            pages = [SimpleNamespace(extract_text=lambda: "  Sample   text "),
                     SimpleNamespace(extract_text=lambda: "")]
            with patch("pypdf.PdfReader", return_value=SimpleNamespace(pages=pages)):
                self.assertEqual(build(registry, root, root / "out", "commercial"), 1)
            doc = json.loads((root / "out/manifest.json").read_text())["documents"][0]
            self.assertEqual(doc["page"], 1)
            self.assertEqual((root / "out" / doc["path"]).read_text(), "Sample text")
            self.assertEqual(doc["sha256"], entry["sha256"].lower())


if __name__ == "__main__":
    unittest.main()
