"""Conservative retrieval normalization for the existing local knowledge index."""
import re
from .retrieval import tokens

# Phrase-level translations, not a claim of general multilingual understanding.
PHRASES = {
    "grahak kaise": "customer acquisition", "pehle customers": "customer acquisition",
    "grahak": "customer", "kharidaar": "buyer", "munafa": "profit", "kharcha": "cost",
    "daam": "pricing", "kimat": "pricing", "vyapar": "business", "karobar": "business",
    "jokhim": "risk", "nuksan": "loss", "bikri": "sales", "karz": "debt",
    "badha": "expansion", "badhaun": "expansion", "badhana": "expansion", "paisa": "cash",
    "bazaar": "market", "dukaan": "retail", "dost": "referral",
    "marketing kaise": "marketing channels", "repeat grahak": "repeat customers",
    "nakad": "cash", "udhaar": "payment delay", "lagat": "cost",
}
STOP = frozenset("""a an the is are was were be been being how what which where when why who do does did can could should would will i we my our me us you your for of on to in at by from with and or as about please tell give show help need want business question plan information ka ki ke ko se aur hai hain tha thi kaise kya karu karo chahiye batao mein me liye mujhe mera meri""".split())

def normalize_query(query):
    q = query.casefold()
    for phrase, replacement in sorted(PHRASES.items(), key=lambda p: -len(p[0])):
        q = re.sub(r"\b"+re.escape(phrase)+r"\b",replacement,q)
    return " ".join(t for t in tokens(q) if t not in STOP)

def factual_request(query):
    # Explicit freshness/date or a named numerical market fact is never inferred
    # from methodology passages. This is a conservative guard, not full NLP.
    return bool(re.search(r"\b(?:latest|current (?:market|gdp|inflation|population|unemployment|statistics|figures|rates)|today|right now|real[- ]time|verified (?:rates?|data|figures?|competitors?)|actual (?:market|sales|gdp|revenue|population)|market share|publication date|(?:sales|turnover|revenue|market size) of .{1,120} (?:this|last|past) (?:day|week|month|quarter|year)|(?:this|last|past|previous) (?:day|week|month|quarter|year)(?:'s)? (?:sales|turnover|market size) (?:of|for|at)|(?:in|for|during|year)\s+(?:19[6-9]\d|20\d\d)|kitna percent)\b",query,re.I))

def search_guidance(index, query, k=3):
    normalized = normalize_query(query)
    if not normalized:
        return []
    terms = set(tokens(normalized))
    hits = index.search(normalized, k=min(24, max(k*4,k)))
    result, seen = [], set()
    # Exact overlap is an answerability signal, not proof of claim entailment.
    # Keep one chunk per source; skip duplicate normalized passage content.
    bodies = set()
    for chunk, score in hits:
        words = set(tokens(chunk.title+" "+chunk.text)) - STOP
        body = " ".join(tokens(chunk.text))
        if score <= 0 or not terms.intersection(words) or chunk.source_id in seen or body in bodies:
            continue
        seen.add(chunk.source_id)
        bodies.add(body)
        result.append((chunk,score))
        if len(result) >= k:
            break
    return result
