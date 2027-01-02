"""Deterministic routing and conservative extraction for the guarded workspace."""
import re
from decimal import Decimal
from unicodedata import normalize
from .language import normalize_hindi

PATTERNS = {
    "market_size": r"tam\b|\bsam\b|\bsom\b|addressable market|market siz(?:e|ing)|bazaar ka size|market kitna bada",
    "financial": r"profit|revenue(?! model)|contribution(?: margin| per unit)|break[ -]?even|runway|cash burn|cash flow|how long (?:can|could|will) (?:i|we|the business) (?:operate|survive|last)|financial|munafa|kamai|kitna kama|kharcha",
    "competitors": r"compare .{1,100}(?:swiggy|zomato|whatsapp|channels)|competit(?:ors?|ion|ive landscape)|competes with|substitutes?|rivals?|pratidvandvi",
    "market_research": r"market research|market (?:data|trends?|demand|statistics|share)|industry (?:data|trends?|statistics)|demand for|estimate .{0,80} demand|\bgdp\b|inflation|population|unemployment|household consumption|jansankhya|abaadi|mehangai|mahangai|berozgari|bazaar ki jankari|(?:sales|turnover) of .{1,120} (?:this|last|past) (?:day|week|month|quarter|year)|(?:this|last|past|previous) (?:day|week|month|quarter|year)(?:'s)? (?:sales|turnover) (?:of|for|at)",
    "gtm": r"go[ -]to[ -]market|\bgtm\b|launch|customer acquisition|(?:win|find|get|acquire|attract|reach) (?:new|more|initial|potential|first) (?:clients?|customers?|buyers?)|pehle (?:\d+ )?(?:customers|grahak)|first (?:\d+ )?customers|(?:get|acquire|attract|find|reach|win) (?:the )?(?:first )?\d+ (?:customers|clients|buyers)|customers kaise (?:laun|laoon|lau|layen|laayen)|market entry|grahak kaise (?:layen|laayen|laaye|laen|laana|lauen)|enter the .{1,40} market",
    "growth": r"scal(?:e|ing)|expan(?:d(?:ing|ed|s)?|sion)|growth strategy|grow (?:my|our|the)|(?:business|vyapar|karobar) (?:ko )?kaise (?:aage )?badh(?:a(?:na|un|oon|u|aye|yen|ayein)?|aye|ayen|ayein)|grow without",
    "risk": r"risks?|\bswot\b|exposure|mitigat(?:e|ion)|jokhim|khatre",
    "strategy": r"pricing|(?:how (?:should|would|can|do) (?:we|i|you|they) price)|business (?:plan|model|strategy)|monetiz(?:e|ation)|pricing strategy|vyapar ki yojana|business ka plan|revenue model|subscription model|commission model|compare .{0,100}(?:subscription|pay.per.booking|one.off)|subscription.{0,80}(?:versus|vs\.?|one.off|pay.per.booking)|earn money|(?:daam|kimat|keemat) (?:kaise|test|tay|kitna rakh)",
}
FIELDS = {
    "financial": {
        "units": r"(?:(?:monthly|yearly|annual|mahine ke|saal ke) )?(?:units(?: sold)?|orders(?: sold)?|order volume|sales volume|units bikte hain)",
        "price": r"(?:(?:selling|unit) )?price(?: per (?:unit|order|meal|item|product))?|average order value|aov|bikri daam",
        "variable_cost": r"variable cost(?:(?: per |/)(?:unit|order|meal|item|product))?|unit cost|per unit cost|cost per order|prati unit kharcha",
        "fixed_cost": r"(?:(?:monthly|yearly|annual|mahine ka|saal ka) )?(?:fixed costs?|fixed expenses?|overhead)|pakka kharcha",
        "cash": r"(?:available |initial )?cash(?: balance| available)?|nakad",
    },
    "market_size": {
        "buyers": r"(?:potential )?(?:buyers|customers)|kharidaar",
        "annual_spend": r"(?:(?:annual|yearly|monthly|saalana|mahine ka) )?spend(?: per buyer)?|saalana kharch",
        "serviceable_pct": r"serviceable(?: share| percentage| pct| market)?|reachable share|reach|pahunch",
        "capture_pct": r"(?:expected )?capture(?: share| percentage| pct| rate)?|obtainable share",
    },
}
MONEY = r"₹|\$|€|£|\binr\b|\busd\b|\beur\b|\bgbp\b|\brs\b\.?"
CURRENCIES = {"₹": "INR", "rs": "INR", "$": "USD", "€": "EUR", "£": "GBP"}
NUMBER = r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3}|\d+)(?:\.\d+)?"
SCALE = r"crores?|lakhs?|lacs?|thousand|million|billion|k"
PERIOD = r"per month|per year|monthly|yearly|annually|/month|/year|mahine mein|saal mein"
SEPARATOR = re.compile(r"[;!?\n]+|(?<!rs)\.(?!\d)|\b(?:and then|then|also|aur phir|aur|and)\b")
FOLLOW = re.compile(r"\b(?:change|update|instead|actually|now|badlo|kar do|what if|ab)\b")
COUNT = {"units", "buyers"}
SHARE = {"serviceable_pct", "capture_pct"}


def clean(query: str) -> str:
    return normalize_hindi(normalize("NFKC", query).lower().replace("−", "-").replace("’", "'"))


def classify(query: str) -> list[str]:
    query = clean(query)
    if (re.match(r"^(?:explain why|why (?:is|are|must|does|do|should)|what is the difference between)\b", query)
            and not re.search(r"\d|\b(?:calculate|compute|estimate|exact|latest|current)\b", query)
            and re.search(r"\b(?:revenue|cash|profit|contribution|break[ -]?even)\b", query)
            and not re.search(r"\b(?:gdp|inflation|market share|competitors?|population)\b", query)):
        return ["general"]
    # Distinguish operational diagnosis and prioritization trade-offs from a
    # request to launch an acquisition campaign or set a price.
    if not re.search(r"\b(?:calculate|compute|exact|latest|market share|gdp|tam|sam|som|runway|profit)\b",query):
        if (re.search(r"\b(?:should|prioriti[sz]e|which|first)\b",query) and re.search(r"\b(?:or|versus|vs)\b",query)
                and re.search(r"\b(?:acquir\w*|attract\w*|marketing|acquisition|demand)\b",query)
                and re.search(r"\b(?:reliability|capacity|completion|fulfillment|quality|cancellations?)\b",query)):
            return ["general"]
        if (re.search(r"\b(?:experiment|test|diagnos\w*|investigat\w*)\b",query)
                and re.search(r"\b(?:why|whether|cause|causes|result from|due to)\b",query)
                and re.search(r"\b(?:cancellations?|failures?|delays?|returns?|defects?)\b",query)
                and not re.search(r"\b(?:calculate|launch|market research)\b",query)):
            return ["general"]
        if (re.search(r"\bcapacity\b",query) and re.search(r"\b(?:readiness|evidence|limits?|sufficient|enough|support)\b",query)
                and re.search(r"\b(?:accept\w*|onboard\w*|add\w*|more|multiple|additional|new)\b",query)):
            return ["growth"]
    hits = []
    for intent, pattern in PATTERNS.items():
        match = re.search(rf"\b(?:{pattern})\b", query)
        if match:
            hits.append((match.start(), intent))
    hits.sort()
    return [intent for _, intent in hits] or ["general"]


def sections(query: str) -> list[tuple[str, str]]:
    """Keep input fields with the nearest explicit task."""
    tasks: list[tuple[str, str]] = []
    pending = []
    for clause in filter(None, map(str.strip, SEPARATOR.split(clean(query)))):
        intents = classify(clause)
        if intents == ["general"]:
            if tasks:
                intent, source = tasks[-1]
                tasks[-1] = (intent, source + "; " + clause)
            else:
                pending.append(clause)
            continue
        source = "; ".join([*pending, clause])
        pending.clear()
        tasks.extend((intent, source) for intent in intents)
    return tasks or [("general", clean(query))]


def quantity(label, match, field):
    number = Decimal(match["number"].replace(",", ""))
    scale = match["scale"] or ""
    if scale.startswith(("lakh", "lac")):
        number *= 100000
    elif scale.startswith("crore"):
        number *= 10000000
    elif scale in {"thousand", "k"}:
        number *= 1000
    elif scale == "million":
        number *= 1000000
    elif scale == "billion":
        number *= 1000000000
    period = label + " " + (match["period"] or "")
    yearly = bool(re.search(r"annual|year|saal", period))
    monthly = bool(re.search(r"month|mahin", period))
    if yearly and monthly:
        raise ValueError("conflicting periods")
    if field in {"units", "fixed_cost"} and yearly:
        number /= 12
    if field == "annual_spend" and monthly:
        number *= 12
    if field in {"buyers", "price", "variable_cost", "cash", *SHARE} and (yearly or monthly):
        raise ValueError("unexpected period")
    currency = match["before"] or match["after"]
    if match["before"] and match["after"]:
        codes = {CURRENCIES.get(token.rstrip("."), token.upper()) for token in (match["before"], match["after"])}
        if len(codes) != 1:
            raise ValueError("conflicting currency")
    if (currency and field in COUNT | SHARE) or (match["pct"] and field not in SHARE):
        raise ValueError("incompatible unit")
    if field in COUNT and number != number.to_integral_value():
        raise ValueError("fractional count")
    return number, CURRENCIES.get(currency.rstrip("."), currency.upper()) if currency else None


def extract(query: str, intent: str) -> tuple[dict, dict, dict]:
    values, currencies, issues = {}, {}, {}
    for field, alias in FIELDS[intent].items():
        label = rf"(?P<label>\b(?:{alias})\b)"
        value = (
            rf"(?:(?P<before>{MONEY})\s*)?(?P<number>{NUMBER})(?!\d|[.,]\d)"
            rf"(?:\s*(?P<scale>{SCALE})\b)?(?:\s*(?P<after>{MONEY}))?"
            rf"(?:\s*(?P<pct>%|percent\b))?(?:\s*(?P<period>{PERIOD})\b)?"
        )
        pattern = label + rf"\s*(?:[:=]\s*|(?:is|are|hai|hain|to|of)\s+)?{value}"
        # Inspect every explicit mention so incompatible repeats are never overwritten.
        matches = list(re.finditer(pattern, query))
        if field in COUNT | SHARE | {"cash"}:
            # "285 units sold", "640 potential buyers", "18% serviceable share".
            reverse = (rf"(?<![\w.,])(?:(?P<before>{MONEY})\s*)?"
                       rf"(?P<number>{NUMBER})(?!\d|[.,]\d)(?:\s*(?P<scale>{SCALE})\b)?"
                       rf"(?:\s*(?P<after>{MONEY}))?(?:\s*(?P<pct>%|percent\b))?"
                       rf"\s+{label}(?:\s*(?P<period>{PERIOD})\b)?")
            for candidate in re.finditer(reverse, query):
                prefix=query[:candidate.start()]
                # Do not reinterpret a previous named input as a second field.
                other="|".join(f"(?:{a})" for k,a in FIELDS[intent].items() if k!=field)
                if re.search(rf"\b(?:{other})\b\s*(?:[:=]\s*|(?:is|are|hai|hain|to|of)\s+)?$",prefix):
                    continue
                if not any(candidate.start() < m.end() and m.start() < candidate.end() for m in matches):
                    matches.append(candidate)
        for match in sorted(matches, key=lambda m: m.start()):
            if match.start("number") < match.start("label") and re.search(
                r"\d\s*%?\s*(?:[–—/~+-]|(?:to|or|ya|se)\s+)\s*$", query[:match.start()]):
                issues[field] = "enter one value"
                continue
            tail = query[match.end():]
            if re.match(rf"\s*(?:[–—/~+;-]|(?:to|or|ya|se)\s+)\s*(?:{MONEY})?\s*\d", tail):
                issues[field] = "enter one value"
                continue
            if re.match(r"\s*(?:per\s+(?:day|week|quarter|hour)|/(?:day|week|quarter)|daily|weekly|quarterly|rozana)\b", tail):
                issues[field] = "use a monthly or yearly period"
                continue
            if re.match(r"\s*\?", tail) or re.search(r"\b(?:not|nahi)\s*$", query[:match.start()]):
                issues[field] = "confirm the value"
                continue
            if match["period"] and re.match(r"\s*(?:" + PERIOD + r")\b", tail):
                issues[field] = "conflicting periods"
                continue
            try:
                number, currency = quantity(match["label"], match, field)
            except ValueError as exc:
                issues[field] = str(exc)
                continue
            previous_currency = currencies.get(field)
            if field in values and (
                values[field] != number or (previous_currency and currency and previous_currency != currency)
            ):
                issues[field] = "conflicting values"
            values[field] = number
            if currency:
                currencies[field] = currency
    return values, currencies, issues

