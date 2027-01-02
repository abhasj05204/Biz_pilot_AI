"""Conservative retrieval normalization for the existing local knowledge index."""
import re
from .retrieval import tokens
from .language import normalize_hindi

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

# Small domain vocabulary for morphology and conceptual synonyms. These
# expand the query across all sources, not source-specific answer mappings.
CONCEPTS = (
    (r"\b(?:person|people|individual)\b.{0,45}\b(?:paying|pays|purchasing)\b", "buyer customer end user"),
    (r"\b(?:one[- ]off|one[- ]time|single purchase|discrete purchase)\b", "direct sales discrete purchases"),
    (r"\b(?:periodically|recurring benefit|repeating benefit|recurring payment)\b", "subscriptions recurring value"),
    (r"\b(?:refunds?|discounts?|discounting)\b", "pricing payment fees refunds discounts"),
    (r"\b(?:per[- ]order contribution|list price|unit contribution)\b", "selling price variable fulfillment costs contribution margin payment fees refunds discounts"),
    (r"\b(?:invoice|invoiced|receivables)\b.{0,65}\b(?:later|delay|cash|collection|credit)\b", "cash collected collection delays working capital"),
    (r"\b(?:fragile|breakable|perishable)\b.{0,35}\b(?:stock|inventory|goods|items)\b", "physical inventory risk quality control spoilage delivery reliability"),
    (r"\b(?:damaged|returned|rejected|unsold)\b.{0,50}\b(?:stock|merchandise|purchases|clothing|goods|items|inventory)\b", "retail damaged stock returns stock turnover return rates"),
    (r"\b(?:subcontractors?|subcontracting|outsourced service)\b", "subcontractor costs delivery hours utilization service fees"),
    (r"\b(?:timeliness|punctuality|timely delivery)\b", "on time delivery delivery windows"),
    (r"\b(?:order again|reorder|reorders|buy again)\b", "repeat orders repeat purchase renewal"),
)
def normalize_query(query):
    q = normalize_hindi(query.casefold())
    for phrase, replacement in sorted(PHRASES.items(), key=lambda p: -len(p[0])):
        q = re.sub(r"\b"+re.escape(phrase)+r"\b",replacement,q)
    concepts = [extra for pattern, extra in CONCEPTS if re.search(pattern, q)]
    # Retain original vocabulary; deduplicate expansion terms to avoid inflated
    # term frequencies and preserve ordinary ranking where no concept matches.
    original = [t for t in tokens(q) if t not in STOP]
    seen = set(original)
    for extra in concepts:
        for term in tokens(extra):
            if term not in seen and term not in STOP:
                original.append(term); seen.add(term)
    return " ".join(original)

def qualitative_request(query):
    """Explicit methodology/comparison, not actual observed values."""
    # Remove only explicit instructions to avoid inventing figures. A positive
    # request for current rates or actual market share still wins.
    q = re.sub(r"\b(?:without|do not|don't|never) (?:invent(?:ing)?|fabricat(?:e|ing)|mak(?:e|ing) up) (?:any )?(?:current |latest |actual )?(?:commission )?(?:rates|figures|numbers|statistics|data|sources)\b", "", query, flags=re.I)
    if re.search(r"\b(?:exact|actual|current|latest|today|market share|gdp|population|inflation|unemployment|how (?:many|much)|(?:in|for|during) (?:19|20)\d{2})\b", q, re.I):
        return False
    return bool(re.search(r"\b(?:compare|versus|tradeoffs?|trade-offs?|qualitative|how (?:do|can|should) (?:i|we) (?:estimate|research|validate|measure)|methodology|what (?:metrics|data) (?:should|can))\b", q, re.I))


def factual_request(query):
    if qualitative_request(query):
        return False
    # Explicit freshness/date or a named numerical market fact is never inferred
    # from methodology passages. This is a conservative guard, not full NLP.
    return bool(re.search(r"\b(?:latest|current (?:market|gdp|inflation|population|unemployment|statistics|figures|(?:commission )?rates)|today|right now|real[- ]time|verified (?:rates?|data|figures?|competitors?)|actual (?:market|sales|gdp|revenue|population)|market share|publication date|(?:sales|turnover|revenue|market size) of .{1,120} (?:this|last|past) (?:day|week|month|quarter|year)|(?:this|last|past|previous) (?:day|week|month|quarter|year)(?:'s)? (?:sales|turnover|market size) (?:of|for|at)|(?:in|for|during|year)\s+(?:19[6-9]\d|20\d\d)|kitna percent)\b",query,re.I))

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

