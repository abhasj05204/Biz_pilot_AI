import unittest
from pdf_ingest import eligible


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

    def test_open_license_allowed(self):
        self.entry["license"] = "CC-BY-SA-4.0"
        self.assertTrue(eligible(self.entry, "commercial"))


if __name__ == "__main__":
    unittest.main()
