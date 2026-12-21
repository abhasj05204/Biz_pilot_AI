"""Stream the two UCI Online Retail II sheets. Retain returns and within-sheet repeats."""

import csv
import hashlib
import io
import json
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path

HEAD = (
    "Invoice",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "Price",
    "Customer ID",
    "Country",
)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def retail(source, target):
    from openpyxl import load_workbook

    with zipfile.ZipFile(source) as archive:
        data = archive.getinfo("online_retail_II.xlsx")
        if data.file_size > 80_000_000:
            raise ValueError("Unexpected workbook size")
        book = load_workbook(
            io.BytesIO(archive.read(data)), read_only=True, data_only=True
        )
    if book.sheetnames != ["Year 2009-2010", "Year 2010-2011"]:
        raise ValueError("Unexpected retail sheets")
    overlap, orders, counts = Counter(), {}, Counter()
    earliest, latest = datetime.max, datetime.min
    with target.open("x", newline="", encoding="utf-8") as stream:
        out = csv.writer(stream)
        out.writerow(
            [
                "order_key",
                "stock_code",
                "date",
                "country",
                "quantity",
                "unit_price_gbp",
                "cancelled",
            ]
        )
        for sheet_no, sheet in enumerate(book):
            rows = sheet.values
            if next(rows) != HEAD:
                raise ValueError("Invalid retail columns")
            for row in rows:
                inv, sku, desc, qty, when, price, customer, country = row
                counts["input"] += 1
                if (
                    not inv
                    or not sku
                    or not isinstance(when, datetime)
                    or type(qty) is not int
                    or type(price) not in (int, float)
                    or not country
                ):
                    raise ValueError(f"Bad retail input at {counts['input']}")
                # Match equal multiplicities only across annual extracts.
                key = hashlib.sha256(repr(row).encode()).digest()
                if not sheet_no:
                    overlap[key] += 1
                elif overlap[key]:
                    overlap[key] -= 1
                    counts["overlapping_lines_removed"] += 1
                    continue
                earliest, latest = min(when, earliest), max(when, latest)
                cancelled = str(inv).upper().startswith("C")
                counts["negative_quantity"] += qty < 0
                counts["nonpositive_price"] += price <= 0
                counts["cancelled"] += cancelled
                counts["missing_customer_before_removal"] += customer is None
                counts["missing_description_before_removal"] += desc is None
                counts["rows"] += 1
                out.writerow(
                    [
                        orders.setdefault(str(inv), len(orders) + 1),
                        sku,
                        when.date(),
                        country,
                        qty,
                        price,
                        int(cancelled),
                    ]
                )
    book.close()
    if (
        counts["input"] != 1067371
        or counts["input"] != counts["rows"] + counts["overlapping_lines_removed"]
    ):
        raise ValueError("Unexpected retail row count")
    return dict(
        counts,
        orders=len(orders),
        start=str(earliest.date()),
        end=str(latest.date()),
        source_sha256=digest(source),
        sha256=digest(target),
    )


if __name__ == "__main__":
    import sys

    root = Path(sys.argv[1])
    result = retail(root / "raw/502.zip", root / "tables/retail.csv")
    (root / "retail.json").write_text(json.dumps(result, indent=2))
    print(result)
