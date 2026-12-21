"""Private, versioned benchmark acquisition. Never runs in application startup."""

import argparse
import csv
import io
import json
import re
import subprocess
import sys
import zipfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import Request, urlopen

from fetch_world_bank import INDICATORS, parse
from retail_extract import digest, retail

HERE = Path(__file__).resolve().parent
UCI = {
    "222": (
        "bank+marketing",
        "10.24432/C5K306",
        "Moro, S., Rita, P., & Cortez, P. (2014)",
        45211,
    ),
    "468": (
        "online+shoppers+purchasing+intention+dataset",
        "10.24432/C5F88Q",
        "Sakar, C. & Kastro, Y. (2018)",
        12330,
    ),
    "502": ("online+retail+ii", "10.24432/C5CG6D", "Chen, D. (2012)", 1067371),
}
CODES = [
    *INDICATORS,
    "IC.BUS.NREG",
    "IC.BUS.NDNS.ZS",
    "NV.SRV.TOTL.ZS",
    "NV.IND.MANF.ZS",
]
BY = "https://creativecommons.org/licenses/by/4.0/"
WB = "https://api.worldbank.org/v2/"
UC = "https://archive.ics.uci.edu/"
TERMS = "https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets"
FIELDS = {
    "222": ["contact", "day", "month", "previous", "poutcome", "y"],
    "468": ["Month", "VisitorType", "Weekend", "TrafficType", "SpecialDay", "Revenue"],
}
EXPECTED = {
    "222": [
        "age",
        "job",
        "marital",
        "education",
        "default",
        "balance",
        "housing",
        "loan",
        "contact",
        "day",
        "month",
        "duration",
        "campaign",
        "pdays",
        "previous",
        "poutcome",
        "y",
    ],
    "468": [
        "Administrative",
        "Administrative_Duration",
        "Informational",
        "Informational_Duration",
        "ProductRelated",
        "ProductRelated_Duration",
        "BounceRates",
        "ExitRates",
        "PageValues",
        "SpecialDay",
        "Month",
        "OperatingSystems",
        "Browser",
        "Region",
        "TrafficType",
        "VisitorType",
        "Weekend",
        "Revenue",
    ],
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sources():
    for key, (slug, *_) in UCI.items():
        yield key + ".zip", UC + f"static/public/{key}/{slug}.zip"
        yield "meta/uci" + key + ".json", UC + "api/dataset?id=" + key
    for code in CODES:
        yield (
            f"wdi/{code}.raw.json",
            WB
            + f"country/IND/indicator/{code}?format=json&date=2000:2025&per_page=100",
        )
        yield f"meta/{code}.json", WB + f"indicator/{code}?format=json"


def acquire(root):
    check(
        not root.resolve().is_relative_to(HERE.parent),
        "Choose a directory outside the repository",
    )
    raw = root / "raw"
    raw.mkdir(parents=True, exist_ok=False)
    for filename, url in sources():
        path = raw / filename
        path.parent.mkdir(exist_ok=True)
        limit = 80_000_000 if filename.endswith(".zip") else 2_000_000
        with urlopen(
            Request(url, headers={"User-Agent": "BizPilotResearch/1.0"}), timeout=90
        ) as response:
            data = response.read(limit + 1)
        check(0 < len(data) <= limit, "Invalid download size")
        with path.open("xb") as stream:
            stream.write(data)
    subprocess.run(
        [sys.executable, str(HERE.parent / "ml/fetch_pages.py"), str(raw / "wiki")],
        check=True,
    )


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def receipt(path):
    return {
        "sha256": digest(path),
        "retrieved_at": datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat(),
    }


def member(archive, name):
    item = archive.getinfo(name)
    check(item.file_size <= 20_000_000, "Oversized CSV or nested archive")
    return archive.read(item)


def benchmark(key, archive, target):
    with zipfile.ZipFile(archive) as z:
        if key == "222":
            with zipfile.ZipFile(io.BytesIO(member(z, "bank.zip"))) as bank:
                data = member(bank, "bank-full.csv")
        else:
            data = member(z, "online_shoppers_intention.csv")
    reader = csv.DictReader(
        io.StringIO(data.decode("utf-8-sig")), delimiter=";" if key == "222" else ","
    )
    check(reader.fieldnames == EXPECTED[key], "Unexpected benchmark schema")
    fields = FIELDS[key]
    labels = {"yes", "no"} if key == "222" else {"TRUE", "FALSE"}
    outcomes, seen, missing = Counter(), set(), Counter()
    with target.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        for row in reader:
            check(None not in row and None not in row.values(), "Malformed CSV row")
            check(row[fields[-1]] in labels, "Unexpected class")
            values = tuple(row[k] for k in fields)
            check(
                all(
                    v and not v.lstrip().startswith(("=", "+", "-", "@"))
                    for v in values
                ),
                "Unsafe or empty field",
            )
            missing.update(k for k in fields if row[k] == "unknown")
            seen.add(tuple(row.values()))
            outcomes[values[-1]] += 1
            writer.writerow(values)
    n = sum(outcomes.values())
    check(
        n == UCI[key][-1] and set(outcomes) == labels,
        "Unexpected count or class coverage",
    )
    return {
        "rows": n,
        "input": n,
        "repeated_full_rows": n - len(seen),
        "unknown_tokens": dict(missing),
        "outcomes": dict(outcomes),
        "target": fields[-1],
        "fields": fields,
    }


def companies(folder, target):
    records, provenance = set(), []
    for page in ["page-0", "page-5000"]:
        f = folder / (page + ".csv")
        meta = read(folder / (page + ".metadata.json"))
        check(
            digest(f) == meta["sha256"]
            and digest(folder / (page + ".rq")) == meta["query_sha256"],
            "Page or query mismatch",
        )
        with f.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        check(len(rows) == meta["rows"], "Truncated company data")
        records.update(
            tuple(r[k] for k in ["company", "description", "industry", "industryLabel"])
            for r in rows
        )
        provenance.append(meta)
    with target.open("x", encoding="utf-8") as stream:
        for company, description, industry, label in sorted(records):
            qid, sector = company.split("/")[-1], industry.split("/")[-1]
            check(
                all(re.fullmatch(r"Q[1-9][0-9]*", s) for s in [qid, sector])
                and description.strip()
                and label.strip(),
                "Invalid Wikidata record",
            )
            stream.write(
                json.dumps(
                    {
                        "company_id": qid,
                        "description": description,
                        "industry_id": sector,
                        "industry_label": label,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    return {
        "rows": len(records),
        "input": sum(p["rows"] for p in provenance),
        "unique_companies": len({r[0] for r in records}),
        "pages": provenance,
        "attribution": "Wikidata contributors, structured entity facts only",
        "license": "https://creativecommons.org/publicdomain/zero/1.0/",
        "source": "https://www.wikidata.org/wiki/Wikidata:Licensing",
        "changes": "Union of two pages with exact duplicate removal and QID normalization",
        "scope": "Historical company descriptions. Group by company before splitting. Not founder labels.",
    }


def economics(raw, target):
    series = {}
    with target.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["country", "indicator", "year", "value"])
        for code in CODES:
            meta_path = raw / f"meta/{code}.json"
            entries = [
                r
                for r in read(meta_path)[1]
                if r["id"] == code and r["source"]["id"] == "2"
            ]
            check(
                len(entries) == 1 and entries[0]["sourceOrganization"],
                "WDI metadata mismatch",
            )
            item = entries[0]
            file = raw / f"wdi/{code}.raw.json"
            response = read(file)
            check(str(response[0]["sourceid"]) == "2", "Wrong WDI collection")
            rows = parse(response, code, "IND")
            check(
                [r["year"] for r in rows] == list(range(2000, 2026)),
                "Missing year slot",
            )
            for r in rows:
                writer.writerow(["IND", code, r["year"], r["value"]])
            series[code] = dict(
                label=item["name"],
                attribution=item["sourceOrganization"],
                source="https://data.worldbank.org/indicator/" + code,
                edition=response[0]["lastupdated"],
                nulls=sum(r["value"] is None for r in rows),
                metadata_sha256=digest(meta_path),
                **receipt(file),
            )
    return {
        "series": series,
        "rows": 26 * len(series),
        "missing": sum(s["nulls"] for s in series.values()),
        "attribution": "World Development Indicators, World Bank and named source organizations",
        "changes": "India only, 2000–2025. Blank values remain missing.",
        "license": BY,
        "terms": TERMS,
        "scope": "National context only. No local demand inference or third-party endorsement.",
    }


def build(root):
    check(
        not root.resolve().is_relative_to(HERE.parent),
        "Choose a directory outside the repository",
    )
    raw, tables = root / "raw", root / "tables"
    tables.mkdir(exist_ok=True)
    files = {}
    for key, (slug, doi, author, count) in UCI.items():
        metadata = raw / f"meta/uci{key}.json"
        dataset = read(metadata)["data"]
        check(
            str(dataset["uci_id"]) == key
            and dataset["dataset_doi"] == doi
            and dataset["num_instances"] == count,
            "UCI version mismatch",
        )
        name = {"502": "retail.csv", "222": "campaigns.csv", "468": "sessions.csv"}[key]
        path = tables / name
        archive = raw / (key + ".zip")
        if key == "502":
            if (root / "retail.json").exists():
                result = read(root / "retail.json")
                check(
                    result["source_sha256"] == digest(archive)
                    and result["sha256"] == digest(path),
                    "Stale retail extract",
                )
            else:
                result = retail(archive, path)
        else:
            result = benchmark(key, archive, path)
        result.update(
            attribution=f"{author}. {dataset['name']} [Dataset]. UCI Machine Learning Repository.",
            source="https://doi.org/" + doi,
            license=BY,
            raw=receipt(archive),
            metadata_sha256=digest(metadata),
            download=UC + f"static/public/{key}/{slug}.zip",
        )
        files[name] = result
    files["retail.csv"].update(
        changes="Removed customer IDs, text, invoice IDs and time of day. Matched overlapping annual lines by full row and multiplicity.",
        scope="UK single retailer, GBP. Negative quantities, cancellations and adjustments retained. Never equate lines with purchases.",
    )
    files["campaigns.csv"].update(
        changes="Selected bank-full only. Removed client attributes, call duration, balance and campaign count.",
        scope="Portuguese bank calls, May 2008 to November 2010. Historical campaign benchmark only.",
    )
    files["sessions.csv"].update(
        changes="Limited to session context and label. Removed PageValues and behavioral aggregates.",
        scope="One e-commerce website over one year. Geography and exact year unverified. Descriptive use only.",
    )
    files["companies.jsonl"] = companies(raw / "wiki", tables / "companies.jsonl")
    files["india.csv"] = economics(raw, tables / "india.csv")
    for name, info in files.items():
        info.update(
            sha256=digest(tables / name),
            approved_for_training=False,
            approved_for_rag=False,
            release_approved=False,
        )
    manifest = {
        "schema": 1,
        "created_at": datetime.now(UTC).isoformat(),
        "files": files,
        "urls": dict(sources()),
        "notice": "Preserve attribution, changes and license links. No endorsement. Review rights and privacy before release.",
    }
    with (tables / "manifest.json").open("x", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    return manifest


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("directory", type=Path)
    cli.add_argument(
        "--prepared",
        action="store_true",
        help="Use an existing private raw acquisition",
    )
    args = cli.parse_args()
    root = args.directory.resolve()
    check(
        not root.is_relative_to(HERE.parent),
        "Choose a directory outside the repository",
    )
    if not args.prepared:
        acquire(root)
    for name, row in build(root)["files"].items():
        print(name, row["rows"])
