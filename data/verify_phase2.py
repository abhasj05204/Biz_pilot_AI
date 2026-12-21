"""Verify a private extract against the tracked phase 2 receipt, without network access."""

import csv
import json
from collections import Counter
from datetime import date
from pathlib import Path

from phase2 import CODES, FIELDS, HERE, check, digest, read


def verify(folder, receipt):
    manifest = read(receipt)
    check(read(folder / "manifest.json") == manifest, "Receipt mismatch")
    files = manifest["files"]
    check(
        set(files)
        == {
            "retail.csv",
            "india.csv",
            "companies.jsonl",
            "sessions.csv",
            "campaigns.csv",
        },
        "Unexpected data inventory",
    )
    for name, info in files.items():
        path = folder / name
        check(digest(path) == info["sha256"], "Digest mismatch for " + name)
        check(
            all(
                info.get(k) is False
                for k in [
                    "approved_for_rag",
                    "approved_for_training",
                    "release_approved",
                ]
            ),
            "Review flag missing",
        )
        with path.open(encoding="utf-8", newline="") as stream:
            if name == "companies.jsonl":
                pairs = set()
                for line in stream:
                    item = json.loads(line)
                    check(
                        set(item)
                        == {
                            "company_id",
                            "description",
                            "industry_id",
                            "industry_label",
                        },
                        "Entity schema",
                    )
                    pairs.add(tuple(sorted(item.items())))
                check(len(pairs) == info["rows"], "Duplicate company record")
                continue
            rows = csv.reader(stream)
            header = next(rows)
            n = 0
            if name == "retail.csv":
                check(
                    header
                    == [
                        "order_key",
                        "stock_code",
                        "date",
                        "country",
                        "quantity",
                        "unit_price_gbp",
                        "cancelled",
                    ],
                    "Retail schema",
                )
                orders = set()
                cancels = negative = nonpositive = 0
                for order, sku, day, country, quantity, price, flag in rows:
                    check(
                        info["start"] <= day <= info["end"]
                        and flag in ("0", "1")
                        and sku
                        and country
                        and sku.lstrip()[0] not in "=+-@",
                        "Invalid retail line",
                    )
                    date.fromisoformat(day)
                    orders.add(int(order))
                    cancels += int(flag)
                    negative += int(quantity) < 0
                    nonpositive += float(price) <= 0
                    n += 1
                check(
                    (len(orders), cancels, negative, nonpositive)
                    == (
                        info["orders"],
                        info["cancelled"],
                        info["negative_quantity"],
                        info["nonpositive_price"],
                    ),
                    "Retail counts inconsistent",
                )
                check(
                    n + info["overlapping_lines_removed"] == info["input"],
                    "Retail reconciliation failed",
                )
            elif name == "india.csv":
                check(
                    header == ["country", "indicator", "year", "value"],
                    "Indicator schema",
                )
                missing = Counter()
                seen = set()
                for country, code, year, value in rows:
                    check(
                        country == "IND"
                        and code in CODES
                        and 2000 <= int(year) <= 2025,
                        "Wrong time series",
                    )
                    missing[code] += value == ""
                    seen.add((code, year))
                    n += 1
                check(
                    len(seen) == n == 26 * len(CODES)
                    and sum(missing.values()) == info["missing"],
                    "WDI coverage",
                )
            else:
                check(
                    header == FIELDS["222" if name == "campaigns.csv" else "468"],
                    "Benchmark schema",
                )
                dist = Counter()
                for row in rows:
                    check(len(row) == len(header), "Bad row")
                    dist[row[-1]] += 1
                    n += 1
                check(dict(dist) == info["outcomes"], "Response distribution mismatch")
            check(n == info["rows"], "Row count mismatch")
    return sum(f["rows"] for f in files.values())


if __name__ == "__main__":
    import sys

    print("Verified rows", verify(Path(sys.argv[1]), HERE / "phase2_receipt.json"))
