import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import phase2 as p


class CollectionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_no_leaky_features(self):
        excluded = {
            "duration",
            "balance",
            "age",
            "campaign",
            "PageValues",
            "ExitRates",
            "Region",
        }
        self.assertFalse(excluded.intersection(set().union(*p.FIELDS.values())))
        self.assertEqual([v[-1] for v in p.FIELDS.values()], ["y", "Revenue"])

    def test_archive_subset_and_class(self):
        source = self.root / "data.zip"
        fields = p.EXPECTED["468"]
        row = ["1"] * (len(fields) - 1)
        with ZipFile(source, "w") as z:
            z.writestr(
                "online_shoppers_intention.csv",
                "\n".join(
                    ",".join(r) for r in [fields, row + ["TRUE"], row + ["FALSE"]]
                ),
            )
        with patch.dict(p.UCI, {"468": ("", "", "", 2)}):
            result = p.benchmark("468", source, self.root / "sessions.csv")
        self.assertEqual(result["rows"], 2)
        with (self.root / "sessions.csv").open() as f:
            self.assertEqual(next(csv.reader(f)), p.FIELDS["468"])
        with self.assertRaisesRegex(ValueError, "count"):
            p.benchmark("468", source, self.root / "short.csv")

    def test_oversized_archive(self):
        class Fake:
            def getinfo(self, name):
                return type("Info", (), {"file_size": 20_000_001})

        with self.assertRaises(ValueError):
            p.member(Fake(), "example")

    def test_repeated_company_pages(self):
        for page in ["page-0", "page-5000"]:
            f = self.root / (page + ".csv")
            f.write_text(
                "company,description,industry,industryLabel\nQ1,shop,Q2,retail\n"
            )
            q = self.root / (page + ".rq")
            q.write_text("test")
            (self.root / (page + ".metadata.json")).write_text(
                json.dumps(
                    {"rows": 1, "sha256": p.digest(f), "query_sha256": p.digest(q)}
                )
            )
        report = p.companies(self.root, self.root / "out.jsonl")
        self.assertEqual((report["input"], report["rows"]), (2, 1))
        f.write_text("changed")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            p.companies(self.root, self.root / "again.jsonl")

    def test_source_inventory(self):
        urls = dict(p.sources())
        self.assertEqual(len(urls), 26)
        self.assertTrue(all(u.startswith("https://") for u in urls.values()))

    def test_registry_matches_snapshot_and_gates(self):
        registry = p.read(p.HERE / "source_registry.json")
        files = p.read(p.HERE / "phase2_receipt.json")["files"]
        acquired = [
            s for s in registry["sources"] if s["status"] == "acquired_for_review"
        ]
        self.assertEqual({s["table"] for s in acquired}, set(files))
        for s in acquired:
            row = files[s["table"]]
            self.assertEqual(s["commercial_license_basis"], row["license"])
            for flag in [
                "release_approved",
                "approved_for_rag",
                "approved_for_training",
            ]:
                self.assertIs(row[flag], False)
                self.assertIs(s[flag], False)
            self.assertRegex(row["sha256"], r"^[0-9a-f]{64}$")
            self.assertGreater(row["rows"], 0)
        retail = files["retail.csv"]
        self.assertEqual(
            retail["rows"] + retail["overlapping_lines_removed"], retail["input"]
        )
        for k in ["sessions.csv", "campaigns.csv"]:
            self.assertEqual(sum(files[k]["outcomes"].values()), files[k]["rows"])
        self.assertEqual(set(files["india.csv"]["series"]), set(p.CODES))
        self.assertEqual(
            files["india.csv"]["missing"],
            sum(s["nulls"] for s in files["india.csv"]["series"].values()),
        )

    def test_no_overwrite(self):
        (self.root / "raw").mkdir()
        with self.assertRaises(FileExistsError):
            p.acquire(self.root)

    def test_reject_public_checkout_as_target(self):
        # The CLI rejects repo paths and the acquisition layer also blocks them.
        with self.assertRaisesRegex(ValueError, "outside"):
            p.acquire(p.HERE)
