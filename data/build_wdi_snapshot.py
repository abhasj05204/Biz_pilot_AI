"""Build an atomic, read-only serving snapshot from the existing WDI CSV bundle."""
import argparse
import csv
from datetime import date
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from decimal import InvalidOperation
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.market_data import SCHEMA, INDICATORS, normal, read_decimal

def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def rows(path, marker):
    with open(path, encoding="utf-8-sig", newline="") as f:
        for line in f:
            if marker in line:
                header = next(csv.reader([line]))
                yield from csv.DictReader(f, fieldnames=header)
                return
    raise ValueError("Expected WDI CSV header not found")

def build(source, countries, target, snapshot_date, reviewed, series=None):
    if reviewed is not True:
        raise ValueError("Explicit indicator/source rights review required")
    vintage = date.fromisoformat(snapshot_date)
    if vintage > date.today() or vintage.year < 1961:
        raise ValueError("Invalid snapshot date")
    source, countries, target = map(Path, (source, countries, target))
    if target.resolve() in {source.resolve(), countries.resolve()}:
        raise ValueError("Output cannot replace inputs")
    raw_sha, country_sha = digest(source), digest(countries)
    signature = hashlib.sha256((raw_sha+country_sha+snapshot_date+str(SCHEMA)+",".join(INDICATORS)).encode()).hexdigest()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=target.name+".", suffix=".tmp", dir=target.parent)
    import os
    os.close(fd)
    tmp = Path(name)
    count = {"rows":0, "missing":0, "duplicate_equal":0, "invalid":0, "excluded_aggregate_rows":0}
    try:
        with sqlite3.connect(tmp) as con:
            con.executescript("""
            CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE countries(code TEXT PRIMARY KEY, name TEXT NOT NULL, normalized_name TEXT NOT NULL);
            CREATE TABLE observations(country TEXT NOT NULL, indicator TEXT NOT NULL, year INTEGER NOT NULL, value TEXT NOT NULL,
              PRIMARY KEY(country,indicator,year), FOREIGN KEY(country) REFERENCES countries(code));
            """)
            # WDI metadata uses Region only for individual economies, not aggregates.
            names = {}
            for row in rows(countries, "Country Code"):
                code, region = (row.get("Country Code") or "").strip(), (row.get("Region") or "").strip()
                if not region or len(code)!=3 or not code.isalpha():
                    continue
                display = (row.get("Table Name") or row.get("Short Name") or "").strip()
                if not display or code in names:
                    raise ValueError("Missing or duplicate economy metadata")
                names[code] = display
            if not names:
                raise ValueError("No reviewed country metadata")
            # If available, verify indicator codes against the companion series file.
            if series:
                codes = {row.get("Series Code") or row.get("Indicator Code") for row in rows(series, "Series Code")}
                if not set(INDICATORS) <= codes:
                    raise ValueError("Selected indicator absent from WDI series metadata")
            con.executemany("INSERT INTO countries VALUES(?,?,?)", [(c,n,normal(n)) for c,n in names.items()])
            for row in rows(source, "Country Code"):
                code, indicator = row.get("Country Code"), row.get("Indicator Code")
                if indicator not in INDICATORS:
                    continue
                if code not in names:
                    count["excluded_aggregate_rows"] += 1
                    continue
                if normal(row.get("Indicator Name") or "") != normal(INDICATORS[indicator][0]):
                    raise ValueError("Indicator label/unit mismatch")
                for year, raw in row.items():
                    if not year or not year.isdigit() or not 1960 <= int(year) < vintage.year:
                        continue
                    if raw is None or not raw.strip() or raw.strip() in {"..","NA","N/A"}:
                        count["missing"] += 1
                        continue
                    try:
                        value = read_decimal(raw.strip(), indicator)
                    except (ValueError, InvalidOperation):
                        count["invalid"] += 1
                        continue
                    key = (code,indicator,int(year))
                    prior = con.execute("SELECT value FROM observations WHERE country=? AND indicator=? AND year=?",key).fetchone()
                    if prior:
                        from decimal import Decimal
                        if Decimal(prior[0]) != Decimal(value):
                            raise ValueError("Conflicting observations; review source before publishing")
                        count["duplicate_equal"] += 1
                    else:
                        con.execute("INSERT INTO observations VALUES(?,?,?,?)",(*key,value))
                        count["rows"] += 1
            if not count["rows"] or count["invalid"]:
                raise ValueError(f"No usable snapshot or invalid numeric rows: {count}")
            meta = {"schema":str(SCHEMA),"source":"world-bank-wdi","reviewed":"yes","snapshot_date":snapshot_date,
                    "input_sha256":raw_sha,"country_sha256":country_sha,"signature":signature}
            con.executemany("INSERT INTO metadata VALUES(?,?)",meta.items())
            coverage = con.execute("SELECT indicator,COUNT(*),COUNT(DISTINCT country),MIN(year),MAX(year) FROM observations GROUP BY indicator").fetchall()
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("SQLite integrity failure")
        tmp.replace(target)
        return count | {"input_sha256":raw_sha,"country_sha256":country_sha,"snapshot_date":snapshot_date,
                        "output_sha256":digest(target),"country_metadata":len(names),"coverage":coverage,"bytes":target.stat().st_size}
    finally:
        tmp.unlink(missing_ok=True)

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",required=True);p.add_argument("--countries",required=True)
    p.add_argument("--series");p.add_argument("--output",required=True)
    p.add_argument("--snapshot-date",required=True,help="Verified snapshot release/access date, not year of observation")
    p.add_argument("--reviewed",action="store_true",help="Confirm selected indicator rights and input provenance")
    a=p.parse_args()
    print(json.dumps(build(a.source,a.countries,a.output,a.snapshot_date,a.reviewed,a.series),indent=2))
