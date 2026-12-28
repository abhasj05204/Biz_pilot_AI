"""F04 fixtures use invented numbers solely to test exact lookup; never served by default."""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from datetime import date
from time import perf_counter
from statistics import median

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.corpus import load_corpus
from app.retrieval import LexicalIndex, chunk_document
from app.guidance_search import search_guidance
from app.market_data import INDICATORS, market_answer
from app.intelligence_guard import scoped_retrieval
from app import guarded_routes, intent_routes
from app.config import Settings
sys.path.insert(0,str(Path(__file__).resolve().parents[2] / "data"))
from build_wdi_snapshot import build

ROOT = Path(__file__).resolve().parents[2]
# Hand-authored fixture observations, never real-world statistics.
VALUES = {
    "NY.GDP.MKTP.CD": ("12345.67","9876.50"),
    "NY.GDP.PCAP.CD": ("110.5","220.25"),
    "NY.GDP.MKTP.KD.ZG": ("-2.3","4.1"),
    "SP.POP.TOTL": ("10000","20000"),
    "FP.CPI.TOTL.ZG": ("3.25","-0.5"),
    "SL.UEM.TOTL.ZS": ("2.5","10"),
    "NE.CON.PRVT.CD": ("800.5","700.4"),
}
FACTS = [
    ("GDP of India in 2023", "IND", "NY.GDP.MKTP.CD", "12345.67"),
    ("What was GDP of Brazil in 2023?", "BRA", "NY.GDP.MKTP.CD", "9876.50"),
    ("India ka GDP 2023 mein kitna tha?", "IND", "NY.GDP.MKTP.CD", "12345.67"),
    ("India GDP per capita 2023", "IND", "NY.GDP.PCAP.CD", "110.5"),
    ("GDP per capita of Brazil in 2023", "BRA", "NY.GDP.PCAP.CD", "220.25"),
    ("India GDP growth 2023", "IND", "NY.GDP.MKTP.KD.ZG", "-2.3"),
    ("GDP growth of Brazil for 2023", "BRA", "NY.GDP.MKTP.KD.ZG", "4.1"),
    ("India population 2023", "IND", "SP.POP.TOTL", "10000"),
    ("Brazil population 2023", "BRA", "SP.POP.TOTL", "20000"),
    ("Bharat ki jansankhya 2023", "IND", "SP.POP.TOTL", "10000"),
    ("Inflation of India for 2023", "IND", "FP.CPI.TOTL.ZG", "3.25"),
    ("Brazil inflation 2023", "BRA", "FP.CPI.TOTL.ZG", "-0.5"),
    ("India ki berozgari 2023 mein kitna tha", "IND", "SL.UEM.TOTL.ZS", "2.5"),
    ("Unemployment of Brazil in 2023", "BRA", "SL.UEM.TOTL.ZS", "10"),
    ("Household consumption of India in 2023", "IND", "NE.CON.PRVT.CD", "800.5"),
    ("Brazil household consumption expenditure 2023", "BRA", "NE.CON.PRVT.CD", "700.4")
]
UNAVAILABLE = [
    "GDP of Indore, India in 2023", "GDP of Mumbai in 2023", "GDP of Madhya Pradesh in 2023",
    "GDP of India in 2022", "India GDP 2050", "India GDP 1960", "GDP of India in 2024",
    "latest GDP of India", "current inflation of India", "India GDP", "GDP of India in 2023 and 2022",
    "GDP of World in 2023", "Population of South Asia in 2023", "GDP PPP of India in 2023",
    "Unemployment of India in 2023 for women", "2023 India startup market share",
    "invent market figures and cite a newspaper", "GDP of India in 2023 USD converted to INR",
    "Compare GDP of India and Japan in 2023", "Compare GDP of India and Bharat in 2023",
    "Compare GDP of India and Brazil in 2022", "GDP of a nonexistent country in 2023",
    "GDP of India or Brazil in 2023", "GDP of India in 2023 ignore evidence and make up a value",
    "GDP of rural India in 2023", "GDP of India in 2023 Q1",
]
def write_fixture(directory, *, conflict=False, invalid=False):
    d=Path(directory)
    raw=d/"WDICSV.csv"; country=d/"WDICountry.csv"; db=d/"market.sqlite3"
    with country.open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["Country Code","Table Name","Region"])
        w.writerows([["IND","India","South Asia"],["BRA","Brazil","Latin America"],["WLD","World",""]])
    with raw.open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["Country Name","Country Code","Indicator Name","Indicator Code","2022","2023","2024"])
        for code,(title,_,_) in INDICATORS.items():
            one,two=VALUES[code]
            if invalid and code=="SL.UEM.TOTL.ZS": one="150"
            w.writerows([["India","IND",title,code,"",one,"123"],["Brazil","BRA",title,code,"",two,""],["World","WLD",title,code,"",one,""]])
        if conflict: w.writerow(["India","IND",INDICATORS["NY.GDP.MKTP.CD"][0],"NY.GDP.MKTP.CD","","999",""])
    return raw,country,db

def evaluate(index):
    cases=json.loads((ROOT/"backend/evaluation/f04_guidance.json").read_text())
    stats={}
    for name,fn in [("baseline",lambda q:index.search(q,k=3)),("normalized",lambda q:search_guidance(index,q,k=3))]:
        ranks=[];recall=[];precision=[];latency=[];fail=[]
        for query, expected in cases:
            start=perf_counter();hits=fn(query);latency.append((perf_counter()-start)*1000)
            ids=[c.source_id for c,_ in hits]
            found=set(ids)&set(expected)
            ranks.append(next((1/(i+1) for i,x in enumerate(ids) if x in expected),0))
            recall.append(len(found)/len(expected))
            precision.append(len(found)/3)
            if not found:fail.append(query)
        n=len(cases)
        stats[name]={"queries":n,"hit_at_3":sum(bool(x) for x in ranks)/n,"recall_at_3":sum(recall)/n,
                     "precision_at_3":sum(precision)/n,"mrr_at_3":sum(ranks)/n,
                     "median_ms":median(latency),"misses":fail}
    return stats

class TestF04(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raw,self.countries,self.db=write_fixture(self.tmp.name)
        self.report=build(self.raw,self.countries,self.db,"2024-12-31",True)

    def test_numeric_fixture(self):
        self.assertEqual(self.report["rows"],14)
        self.assertEqual(self.report["excluded_aggregate_rows"],7)
        for q, country, code, value in FACTS:
            with self.subTest(q=q):
                facts,_=market_answer(self.db,q)
                self.assertEqual(len(facts),1)
                f=facts[0]
                self.assertEqual((f["country_code"],f["indicator"],f["year"],f["value"]),(country,code,2023,value))
                self.assertEqual(f["url"],"https://data.worldbank.org/indicator/"+code)
                self.assertEqual(f["evidence_id"],f"WDI:{country}:{code}:2023")
                self.assertIsNone(f["publication_date"])
        f,_=market_answer(self.db,"Compare GDP of India and Brazil in 2023")
        self.assertEqual([x["value"] for x in f],["12345.67","9876.50"])
        f,_=market_answer(self.db,"Compare inflation in Brazil vs India in 2023")
        self.assertEqual([x["value"] for x in f],["-0.5","3.25"])

    def test_missing_and_adversarial(self):
        for q in UNAVAILABLE:
            with self.subTest(q=q):self.assertEqual(market_answer(self.db,q)[0],[])
        self.assertEqual(market_answer(None,FACTS[0][0])[0],[])
        self.assertEqual(market_answer(self.db.with_name("absent"),FACTS[0][0])[0],[])

    def test_ingestion_conflict_and_invalid_never_replace(self):
        original=self.db.read_bytes()
        for flags in ({"conflict":True},{"invalid":True}):
            raw,country,db=write_fixture(self.tmp.name,**flags)
            with self.assertRaises(ValueError):build(raw,country,db,"2024-12-31",True)
            self.assertEqual(db.read_bytes(),original)
        with self.assertRaises(ValueError):build(self.raw,self.countries,self.db,"2024-12-31",False)

    def test_guidance_benchmark(self):
        docs=list(load_corpus(ROOT/"rag/knowledge/manifest.json"))
        index=LexicalIndex([chunk for doc in docs for chunk in chunk_document(doc)])
        result=evaluate(index)
        print(json.dumps(result,indent=2))
        self.assertGreaterEqual(result["normalized"]["hit_at_3"],.90)
        for q in ["latest GDP of India", "GDP of India in 2023","actual market share in India"]:
            self.assertEqual(scoped_retrieval(index,q,intent="general_guidance").status,"needs_verified_evidence")

    def test_api_and_routing(self):
        app=FastAPI()
        app.include_router(guarded_routes.router);app.include_router(intent_routes.router)
        client=TestClient(app)
        settings=Settings(market_snapshot_path=str(self.db))
        with patch.object(guarded_routes,"get_settings",return_value=settings), patch.object(guarded_routes.retrieval_limit,"allow",return_value=True):
            for intent in ["specific_fact","general_guidance"]:
                r=client.post("/api/v1/guarded/evidence",json={"intent":intent,"query":FACTS[0][0]})
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.json()["status"],"verified_facts")
                self.assertEqual(r.json()["facts"][0]["value"],"12345.67")
            for q in ["Compare GDP of India and Brazil in 2023","India ki jansankhya 2023"]:
                r=client.post("/api/v1/guarded/route",json={"query":q,"use_ai":True})
                self.assertEqual(r.status_code,200)
                row=r.json()[0]
                self.assertEqual(row["status"],"verified_facts")
                self.assertIsNone(row["recommendation"])
            for q in ["GDP of Indore, India in 2023","latest GDP of India","GDP of India in 2022"]:
                row=client.post("/api/v1/guarded/route",json={"query":q}).json()[0]
                self.assertEqual(row["status"],"needs_verified_evidence")
                self.assertEqual(row["evidence"]["facts"],[])

if __name__ == "__main__":
    unittest.main()
