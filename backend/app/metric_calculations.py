"""Scoped deterministic metrics; the existing complete typed tools stay compatible.

No value is imputed, and callers must enforce the confirmation boundary.
"""
from decimal import Decimal
import re
from pydantic import TypeAdapter, ValidationError
from .calculators import Amount, Count, Percent, display, operating_values, OperatingInputs
from .finance import break_even_units
from .financial_analysis import market_values

REQUIRED = {
    "revenue": ("units", "price"),
    "annual_revenue": ("units", "price"),
    "annual_profit": ("units", "price", "variable_cost", "fixed_cost"),
    "contribution_margin_pct": ("price", "variable_cost"),
    "profit": ("units", "price", "variable_cost", "fixed_cost"),
    "contribution": ("price", "variable_cost"),
    "break_even_units": ("price", "variable_cost", "fixed_cost"),
    "runway_months": ("units", "price", "variable_cost", "fixed_cost", "cash"),
    "tam": ("buyers", "annual_spend"),
    "sam": ("buyers", "annual_spend", "serviceable_pct"),
    "som": ("buyers", "annual_spend", "serviceable_pct", "capture_pct"),
}
FINANCE = ("units", "price", "variable_cost", "fixed_cost")
MARKET = REQUIRED["som"]
PATTERNS = {
    "financial": {
        "revenue": r"\b(?:revenue(?! model)|kamai|sales revenue)\b",
        "annual_revenue": r"\b(?:annual|yearly|saalana|saal ka) (?:sales )?revenue\b",
        "annual_profit": r"\b(?:annual|yearly|saalana|saal ka) (?:operating )?profit\b",
        "contribution_margin_pct": r"\bcontribution margin\s*(?:%|percent(?:age)?\b|ratio\b)",
        "profit": r"\b(?:operating profit|profit|munafa)\b",
        "contribution": r"\bcontribution(?: margin| per unit)?\b",
        "break_even_units": r"\bbreak[ -]?even\b",
        "runway_months": r"\b(?:runway|cash burn|cash flow|how long (?:can|could|will) (?:i|we|the business) (?:operate|survive|last))\b",
    },
    "market_size": {"tam": r"\b(?:tam|total addressable market)\b",
                    "sam": r"\b(?:sam|serviceable addressable market)\b",
                    "som": r"\b(?:som|serviceable obtainable market)\b"},
}
ADAPTERS = {k: TypeAdapter(Count if k in ("units", "buyers") else
                            Percent if k.endswith("_pct") else Amount)
            for k in (*FINANCE, "cash", *MARKET)}


def requested_metrics(intent: str, query: str) -> list[str]:
    # Broad overview means the full traditional contract. Specific metric names
    # only narrow requests, never collected inputs or validation.
    if re.search(r"\b(?:financial metrics|financial overview|all financial|all market|market metrics)\b", query):
        return []
    metrics = [m for m, pattern in PATTERNS[intent].items() if re.search(pattern, query)]
    if "annual_revenue" in metrics and not re.search(r"\bmonthly revenue\b",query):
        metrics.remove("revenue")
    if "annual_profit" in metrics and not re.search(r"\bmonthly (?:operating )?profit\b",query):
        metrics.remove("profit")
    if "contribution_margin_pct" in metrics and not re.search(r"\bcontribution per unit\b",query):
        metrics.remove("contribution")
    # A TAM-only shorthand accompanied by downstream market-share inputs is
    # ambiguous: the user may be asking for the complete funnel. Require the
    # complete funnel rather than silently discarding their assumptions.
    if metrics == ["tam"] and re.search(r"\b(?:reachable share|serviceable (?:share|percentage|pct|market)|reach|capture|obtainable share)\b", query):
        return []
    return metrics


def required_fields(intent, metrics, require_cash=False, *, legacy_cash=False):
    if not metrics:
        return [*FINANCE, *(["cash"] if require_cash or legacy_cash else [])] if intent == "financial" else list(MARKET)
    return list(dict.fromkeys(field for metric in metrics for field in REQUIRED[metric]))


def validate_inputs(values):
    parsed, issues = {}, {}
    for field, value in values.items():
        try:
            if field not in ADAPTERS or isinstance(value, bool):
                raise ValueError("Unsupported input")
            d = Decimal(value)
            if field in ("units", "buyers"):
                if not d.is_finite() or d != d.to_integral_value() or not 0 <= d <= 10**9:
                    raise ValueError("Enter a whole nonnegative count within supported bounds")
                d = int(d)
            parsed[field] = ADAPTERS[field].validate_python(d)
        except (ValidationError, ValueError, ArithmeticError, TypeError):
            issues[field] = "Enter a valid nonnegative value within supported bounds and precision."
    return parsed, issues


def results(intent, metrics, values, *, include_margin=True, full_if_available=True):
    """All supplied values have already been validated; no default zeroes."""
    if intent == "financial":
        if set(FINANCE) <= values.keys() and (full_if_available or not metrics):
            result = operating_values(OperatingInputs(**{k: values[k] for k in FINANCE}),
                                    values.get("cash"), include_margin=include_margin)
        else:
            result = {}
        for m in metrics:
            if m in ("revenue","annual_revenue"):
                result[m] = display(values["units"] * values["price"] * (12 if m=="annual_revenue" else 1))
            elif m == "contribution_margin_pct":
                result[m] = display((values["price"]-values["variable_cost"])*100/values["price"]) if values["price"] else None
            elif m == "contribution":
                result[m] = display(values["price"] - values["variable_cost"])
            elif m == "break_even_units":
                result[m] = break_even_units(values["price"], values["variable_cost"], values["fixed_cost"])
            elif m in ("profit", "annual_profit", "runway_months"):
                profit = values["units"] * (values["price"] - values["variable_cost"]) - values["fixed_cost"]
                result[m] = display(profit * (12 if m=="annual_profit" else 1)) if m in ("profit","annual_profit") else (display(values["cash"] / -profit) if profit < 0 else None)
        return result
    if set(MARKET) <= values.keys() and (full_if_available or not metrics):
        return {k: display(v) for k,v in market_values(values["buyers"] * values["annual_spend"],
                    values["serviceable_pct"], values["capture_pct"]).items()}
    tam = values["buyers"] * values["annual_spend"]
    return {m: display(tam if m == "tam" else tam * values["serviceable_pct"] / 100
                       if m == "sam" else tam * values["serviceable_pct"] * values["capture_pct"] / 10000)
            for m in metrics}

