from typing import Literal
from pydantic import BaseModel, Field

class StrategyInput(BaseModel):
    delivery: Literal['physical','digital','hybrid']
    recurring_need: bool
    has_inventory: bool
    serves_businesses: bool
    low_capital: bool

class Candidate(BaseModel):
    model: str
    score: int
    reasons: list[str]


def recommend(p: StrategyInput) -> list[Candidate]:
    # Transparent provisional heuristics, not trained ML or probability estimates.
    rules = {
        'Direct sales': [(p.has_inventory, 30, 'Inventory supports product sales'), (p.delivery != 'digital', 20, 'Physical delivery fits direct sales')],
        'Subscription': [(p.recurring_need, 40, 'Recurring customer need'), (p.delivery != 'physical', 15, 'Digital delivery can support recurring access')],
        'Service fee': [(p.low_capital, 25, 'Services may require less inventory capital'), (p.serves_businesses, 20, 'Business clients may buy services')],
        'Licensing': [(p.delivery != 'physical', 30, 'Digital assets may be licensable'), (p.serves_businesses, 20, 'Business licensing may fit')],
        'Marketplace commission': [(not p.has_inventory, 25, 'No owned inventory required'), (p.delivery != 'physical', 20, 'Digital matching may fit')],
        'Wholesale': [(p.has_inventory, 25, 'Inventory supports bulk sales'), (p.serves_businesses, 30, 'Business customers may buy in bulk')],
        'Freemium': [(p.delivery == 'digital', 35, 'Digital delivery may support free access'), (p.recurring_need, 15, 'Repeat use may support upgrades')],
    }
    candidates = [Candidate(model=name, score=sum(weight for matched,weight,_ in checks if matched), reasons=[reason for matched,_,reason in checks if matched] or ['No positive rule matched; suitability unverified']) for name,checks in rules.items()]
    return sorted(candidates, key=lambda c: (-c.score,c.model))[:5]
