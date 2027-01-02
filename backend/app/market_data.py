"""Read-only, exact-scope annual World Development Indicators. No implicit estimates."""
from dataclasses import dataclass
from contextlib import closing
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
import re
import sqlite3
from unicodedata import normalize

SCHEMA = 1
LICENSE = "CC BY 4.0; World Bank additional terms"
LICENSE_URL = "https://datacatalog.worldbank.org/public-licenses"
# Each official indicator page lists CC BY-4.0; review source-specific exceptions
# before a snapshot is released. GDP is nominal USD, not PPP or real GDP.
INDICATORS = {
    "NY.GDP.MKTP.CD": ("GDP (current US$)", "USD", ("gdp", "nominal gdp")),
    "NY.GDP.PCAP.CD": ("GDP per capita (current US$)", "USD/person", ("gdp per capita", "per capita gdp")),
    "NY.GDP.MKTP.KD.ZG": ("GDP growth (annual %)", "%", ("gdp growth", "economic growth")),
    "SP.POP.TOTL": ("Population, total", "people", ("population", "total population", "jansankhya", "abaadi")),
    "FP.CPI.TOTL.ZG": ("Inflation, consumer prices (annual %)", "%", ("inflation", "inflation rate", "cpi inflation", "mehangai", "mahangai")),
    "SL.UEM.TOTL.ZS": ("Unemployment, total (% of total labor force) (modeled ILO estimate)", "%", ("unemployment", "unemployment rate", "berozgari")),
    "NE.CON.PRVT.CD": ("Households and NPISHs final consumption expenditure (current US$)", "USD", ("household consumption expenditure", "household consumption")),
}
ALIASES = {alias: code for code, (_, _, aliases) in INDICATORS.items() for alias in aliases}
COUNTRY_ALIASES = {
    "united states": "USA", "usa": "USA", "us": "USA", "uk": "GBR", "united kingdom": "GBR",
    "south korea": "KOR", "vietnam": "VNM", "bharat": "IND", "india": "IND",
    "russia": "RUS", "egypt": "EGY", "iran": "IRN",
}
METRIC = "|".join(re.escape(x) for x in sorted(ALIASES, key=len, reverse=True))
YEAR = r"(?:19[6-9]\d|20\d\d)"
COUNTRY = r"[\w .,'’()&-]{1,100}?"
PREFIX = r"(?:(?:what (?:was|is)|show(?: me)?|give(?: me)?|tell me|find)(?: the)?\s+)?"

@dataclass(frozen=True)
class MarketQuestion:
    code: str
    countries: tuple[str, ...]
    year: int

def normal(text):
    return " ".join(normalize("NFKC", text).casefold().strip().split())

def parse_question(query):
    """Accept fully matched annual country-level queries; reject ambiguous scope.
    A recognizer, not an open-ended extraction model. Never drop extra qualifiers.
    """
    q = normal(query).rstrip("?! ")
    # Only strip a tightly bounded provenance request, never a geography,
    # time qualifier, or an additional requested statistic.
    q = re.sub(r"[?.]\s*(?:give|include|provide)(?: the)? historical world bank indicator, year, value and source\.?$", "", q)
    m = re.fullmatch(rf"compare ({METRIC}) (?:of|in|for) ({COUNTRY}) (?:and|vs\.?|versus|aur) ({COUNTRY}) (?:in|for) ({YEAR})", q)
    if m:
        return MarketQuestion(ALIASES[m[1]], (m[2], m[3]), int(m[4]))
    m = re.fullmatch(rf"{PREFIX}({METRIC}) (?:of|in|for) ({COUNTRY}) (?:in|for) ({YEAR})", q)
    if m:
        return MarketQuestion(ALIASES[m[1]], (m[2],), int(m[3]))
    m = re.fullmatch(rf"({COUNTRY})(?:'s| ka| ki)? ({METRIC})(?: in| for)? ({YEAR})(?: mein| me)?(?: kitna (?:tha|thi|hai))?", q)
    if m:
        return MarketQuestion(ALIASES[m[2]], (m[1],), int(m[3]))
    return None

def read_decimal(raw, code):
    # Exact source decimal, not a binary float or round-trip approximation.
    value = Decimal(raw)
    if not value.is_finite() or abs(value) > Decimal("1e30"):
        raise ValueError("invalid magnitude")
    if code in {"NY.GDP.MKTP.CD", "NY.GDP.PCAP.CD", "SP.POP.TOTL", "NE.CON.PRVT.CD"} and value < 0:
        raise ValueError("negative nonnegative indicator")
    if code == "SP.POP.TOTL" and value != value.to_integral_value():
        raise ValueError("fractional population")
    if code == "SL.UEM.TOTL.ZS" and not 0 <= value <= 100:
        raise ValueError("invalid share")
    return str(value)

def lookup(path, question):
    """All-or-nothing exact match; unknown geography/year/metric never backfilled."""
    if question is None or question.code not in INDICATORS or not 1960 <= question.year < date.today().year or not 1 <= len(question.countries) <= 2:
        return [], "Specify a supported indicator, exact country and completed year."
    if not path:
        return [], "No reviewed market snapshot is configured."
    try:
        resolved = Path(path).resolve(strict=True)
        uri = resolved.as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=2)) as con:
            con.execute("PRAGMA query_only=ON")
            meta = dict(con.execute("SELECT key,value FROM metadata"))
            if meta.get("schema") != str(SCHEMA) or meta.get("source") != "world-bank-wdi" or meta.get("reviewed") != "yes":
                raise ValueError("unreviewed snapshot")
            vintage = meta["snapshot_date"]
            if date.fromisoformat(vintage) > date.today() or int(vintage[:4]) <= question.year:
                return [], "Requested annual period is not complete in this snapshot."
            if not re.fullmatch(r"[a-f0-9]{64}", meta["input_sha256"]):
                raise ValueError("invalid source fingerprint")
            facts = []
            seen = set()
            title, unit, _ = INDICATORS[question.code]
            for name in question.countries:
                alias = normal(name)
                code = COUNTRY_ALIASES.get(alias, alias.upper() if len(alias) == 3 and alias.isalpha() else "")
                matches = con.execute("SELECT code,name FROM countries WHERE code=? OR normalized_name=?", (code, alias)).fetchall()
                if len(matches) != 1:
                    return [], "Country not uniquely present in reviewed national data."
                country, display = matches[0]
                if country in seen:
                    return [], "Use distinct countries for comparison."
                seen.add(country)
                rows = con.execute("SELECT value FROM observations WHERE country=? AND indicator=? AND year=?", (country, question.code, question.year)).fetchall()
                if len(rows) != 1:
                    return [], "Exact observation unavailable; no estimate or different year substituted."
                value = read_decimal(rows[0][0], question.code)
                facts.append(dict(evidence_id=f"WDI:{country}:{question.code}:{question.year}",
                    source_id="world-bank-wdi", title=title, country=display, country_code=country,
                    indicator=question.code, year=question.year, value=value, unit=unit,
                    url=f"https://data.worldbank.org/indicator/{question.code}",
                    snapshot_date=vintage, publication_date=None, source_sha256=meta["input_sha256"],
                    license=LICENSE, license_url=LICENSE_URL,
                    scope="Country-level annual WDI observation; historical, may be revised; not local or industry demand.",
                    kind="historical_statistic"))
            return facts, "Historical annual observations from the reviewed snapshot; not live figures."
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, InvalidOperation):
        return [], "Market snapshot unavailable or failed validation."

def market_answer(path, query):
    return lookup(path, parse_question(query))

