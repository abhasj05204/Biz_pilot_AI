"""Owner-side verification of a private F04 snapshot and its Colab receipt.

Run from backend: python evaluation/verify_f04_runtime.py /path/to/market.sqlite3
Raw CSV equality was checked in Colab; this checks the delivered DB and HTTP routes.
No private data is sent to a provider or written into the repository.
"""
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import guarded_routes, intent_routes
from app.config import Settings
from app.market_data import INDICATORS, read_decimal

def require(condition, label):
    if not condition:
        raise ValueError(label)

def verify(path):
    db = Path(path).resolve(strict=True)
    receipt = json.loads(db.with_name("f04_data_integration_report.json").read_text())
    snapshot = receipt["snapshot"]
    validation = receipt["validation"]
    require(receipt["status"] == "validated", "Colab did not validate")
    require(hashlib.sha256(db.read_bytes()).hexdigest() == snapshot["output_sha256"], "snapshot digest mismatch")
    require(validation["actual_rows_checked"] >= 42 and validation["actual_rows_passed"] == validation["actual_rows_checked"], "raw checks incomplete")
    require(validation["critical_cases"] >= 10 and validation["critical_passed"] == validation["critical_cases"], "Colab safety checks incomplete")
    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as con:
        require(con.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "database integrity")
        require(not con.execute("PRAGMA foreign_key_check").fetchall(), "foreign key failure")
        meta = dict(con.execute("SELECT key,value FROM metadata"))
        require(meta["input_sha256"] == receipt["inputs"]["raw_sha256"] and meta["country_sha256"] == receipt["inputs"]["country_sha256"], "source mismatch")
        require(meta["snapshot_date"] == snapshot["snapshot_date"], "snapshot date mismatch")
        coverage = con.execute("SELECT indicator,count(*),count(distinct country),min(year),max(year) FROM observations GROUP BY indicator ORDER BY indicator").fetchall()
        require([list(x) for x in coverage] == snapshot["coverage"], "coverage mismatch")
        require(con.execute("SELECT count(*) FROM countries").fetchone()[0] == snapshot["country_metadata"], "country count mismatch")
        n = 0
        for indicator, year, value in con.execute("SELECT indicator,year,value FROM observations"):
            require(indicator in INDICATORS and 1960 <= year < int(meta["snapshot_date"][:4]), "invalid indicator or period")
            read_decimal(value, indicator)
            n += 1
        require(n == snapshot["rows"], "row count mismatch")
        cases = validation["checks"]
        require(len(cases) == validation["actual_rows_checked"] and all(x["passed"] for x in cases), "raw receipt inconsistent")
        require(len({(x["country"], x["indicator"], x["year"]) for x in cases}) == len(cases), "duplicate verification keys")
        require({x["indicator"] for x in cases} == set(INDICATORS), "incomplete indicator coverage")
        app = FastAPI()
        app.include_router(guarded_routes.router)
        app.include_router(intent_routes.router)
        settings = Settings(market_snapshot_path=str(db))
        counts = {"direct": 0, "routed": 0, "comparisons": 0, "abstentions": 0}
        with TestClient(app) as client, patch.object(guarded_routes,"get_settings",return_value=settings), patch.object(guarded_routes.retrieval_limit,"allow",return_value=True):
            def post(route, payload):
                resp = client.post("/api/v1/guarded/" + route, json=payload)
                require(resp.status_code == 200, "HTTP error: " + str(resp.status_code))
                return resp.json()
            def check_fact(f, country, indicator, year):
                expected = con.execute("SELECT value FROM observations WHERE country=? AND indicator=? AND year=?", (country,indicator,year)).fetchone()
                require(expected is not None, "missing test observation")
                require((f["country_code"], f["indicator"], f["year"], f["value"]) == (country,indicator,year,expected[0]), "numeric/geographic mismatch")
                require(f["evidence_id"] == f"WDI:{country}:{indicator}:{year}" and f["url"] == f"https://data.worldbank.org/indicator/{indicator}" and f["unit"] == INDICATORS[indicator][1] and f["source_sha256"] == meta["input_sha256"] and f["snapshot_date"] == meta["snapshot_date"] and f["publication_date"] is None, "invalid citation")
            for case in cases:
                country,indicator,year = (case[k] for k in ("country","indicator","year"))
                q = f"{INDICATORS[indicator][2][0]} of {country} in {year}"
                for intent in ("specific_fact","general_guidance"):
                    evidence = post("evidence", {"query":q,"intent":intent})
                    require(evidence["status"] == "verified_facts" and len(evidence["facts"]) == 1, "missing evidence")
                    check_fact(evidence["facts"][0],country,indicator,year)
                    counts["direct"] += 1
                task = post("route", {"query":q,"use_ai":True})[0]
                require(task["status"] == "verified_facts" and task["recommendation"] is None, "route must bypass the advisor")
                check_fact(task["evidence"]["facts"][0],country,indicator,year)
                counts["routed"] += 1
            for indicator in ("NY.GDP.MKTP.CD","FP.CPI.TOTL.ZG"):
                task = post("route", {"query":f"Compare {INDICATORS[indicator][2][0]} of India and Brazil in 2023"})[0]
                require(task["status"] == "verified_facts" and len(task["evidence"]["facts"]) == 2, "comparison invalid")
                for fact,country in zip(task["evidence"]["facts"], ("IND","BRA")):
                    check_fact(fact,country,indicator,2023)
                counts["comparisons"] += 1
            safety = validation["safety"]
            require(len(safety) == validation["critical_cases"] and all(x["passed"] for x in safety), "safety receipt inconsistent")
            for item in safety:
                for intent in ("specific_fact","general_guidance"):
                    result = post("evidence", {"query":item["query"],"intent":intent})
                    require(result["status"] != "verified_facts" and not result["facts"], "unsupported fact returned")
                    counts["abstentions"] += 1
    return {"snapshot_rows_scanned":n, "economies":snapshot["country_metadata"], "indicators":len(coverage),
            "receipt_raw_checks":validation["actual_rows_passed"], "receipt_safety":validation["critical_passed"],
            "runtime_checks":counts,"status":"pass"}

if __name__ == "__main__":
    print(json.dumps(verify(sys.argv[1]), indent=2))
