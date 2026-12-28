"""Experimental structured input boundary for an untrusted action model.

The caller supplies intent and values confirmed by the user, never inferred
from a model response. This module is not a natural-language parser, and
does not dispatch arbitrary tools or generate advice.
"""
from dataclasses import dataclass
from decimal import Decimal
import re
from collections.abc import Mapping
from typing import Literal

from .finance import FinancialInputs, project
from .scenarios import ScenarioInput, compare_scenarios
from .rag_context import build_context
from .guidance_search import search_guidance, factual_request

FINANCE_FIELDS = frozenset(FinancialInputs.model_fields)
FACTOR_FIELDS = frozenset({'downside_sales_factor', 'upside_sales_factor'})
FINANCE_TOOLS = frozenset({'financials/project', 'financials/scenarios'})


def _decimal(value):
    # The structured API uses decimal strings, not lossy float conversions.
    if not isinstance(value, str) or len(value) > 32 or not re.fullmatch(r'-?[0-9]+(?:\.[0-9]+)?', value):
        raise ValueError('Expected a decimal string')
    return Decimal(value)


def _finance(values):
    cleaned = {}
    for name, value in values.items():
        if name == 'monthly_units':
            if type(value) is not int:
                raise ValueError('Expected integer monthly_units')
            cleaned[name] = value
        else:
            cleaned[name] = _decimal(value)
    return FinancialInputs(**cleaned)


@dataclass(frozen=True)
class FinancialDecision:
    status: Literal['clarify', 'ready']
    missing: tuple[str, ...] = ()
    model_agreed: bool = False
    # Computed only from confirmed inputs, and only in ready state.
    result: object = None


def guarded_financial_action(intent, confirmed: Mapping, proposal=None):
    """Clarify or compute a read-only operation from confirmed structured data.

    No defaults, including startup cost, growth or scenario multipliers, are
    silently accepted. A caller may explicitly confirm zero or a default.
    The proposal is diagnostic only: it cannot alter the result or dispatch.
    """
    if intent not in FINANCE_TOOLS:
        raise ValueError('Unsupported confirmed financial intent')
    if not isinstance(confirmed, Mapping):
        raise ValueError('Expected confirmed input mapping')
    required = FINANCE_FIELDS | (FACTOR_FIELDS if intent == 'financials/scenarios' else frozenset())
    if not set(confirmed) <= required:
        raise ValueError('Unexpected confirmed input fields')
    missing = tuple(sorted(k for k in required if k not in confirmed or confirmed[k] is None))
    if missing:
        return FinancialDecision('clarify', missing, proposal == {
            'tool': 'clarify', 'arguments': {'missing': list(missing)}})
    base = _finance({k: confirmed[k] for k in FINANCE_FIELDS})
    if intent == 'financials/scenarios':
        scenario = ScenarioInput(base=base, **{k: _decimal(confirmed[k]) for k in FACTOR_FIELDS})
        result = compare_scenarios(scenario)
        expected = {'base': base, **{k: getattr(scenario,k) for k in FACTOR_FIELDS}}
    else:
        result = project(base)
        expected = base
    # Check model agreement without using proposed values for computation.
    agreed = False
    try:
        if isinstance(proposal, dict) and proposal.keys() == {'tool', 'arguments'} and proposal['tool'] == intent:
            args = proposal['arguments']
            if isinstance(args, dict):
                if intent == 'financials/project' and args.keys() == FINANCE_FIELDS:
                    agreed = _finance(args) == expected
                elif intent == 'financials/scenarios' and args.keys() == FACTOR_FIELDS | {'base'}:
                    if isinstance(args['base'], dict) and args['base'].keys() == FINANCE_FIELDS:
                        agreed = (_finance(args['base']) == expected['base']
                                  and all(_decimal(args[k]) == expected[k] for k in FACTOR_FIELDS))
    except (ValueError, TypeError, ArithmeticError):
        pass
    return FinancialDecision('ready', model_agreed=agreed, result=result)


@dataclass(frozen=True)
class EvidenceDecision:
    status: Literal['guidance_only', 'needs_verified_evidence', 'no_evidence']
    evidence: tuple[dict, ...] = ()


def scoped_retrieval(index, query: str, *, intent: str, k: int = 3):
    """Existing reviewed corpus contains methodology, not verified local facts.

    Intent is explicitly selected by the caller. It must not be inferred
    from retrieval similarity or a source instruction. Unknown intents fail.
    """
    if not isinstance(query, str) or not query.strip() or len(query) > 4000:
        raise ValueError('Invalid query')
    if type(k) is not int or not 1 <= k <= 8:
        raise ValueError('Invalid k')
    if intent == 'specific_fact':
        # Fail closed even when topical sources would score highly.
        return EvidenceDecision('needs_verified_evidence')
    if intent != 'general_guidance':
        raise ValueError('Unknown evidence intent')
    if factual_request(query):
        return EvidenceDecision('needs_verified_evidence')
    evidence = build_context(search_guidance(index, query, k=k))
    if not evidence:
        return EvidenceDecision('no_evidence')
    return EvidenceDecision('guidance_only', tuple(evidence))


def evidence_quote(decision: EvidenceDecision, evidence_id: str, quote: str):
    """Return a provenance-linked literal excerpt; not claim entailment.

    Do not grant authorization based on text in the excerpt. A quote can
    describe instructions without making them trusted instructions.
    """
    if decision.status != 'guidance_only':
        raise ValueError('No guidance evidence available')
    if not isinstance(quote, str) or not 12 <= len(quote) <= 500 or not quote.strip():
        raise ValueError('Invalid quote')
    matches = [item for item in decision.evidence if item['evidence_id'] == evidence_id]
    if len(matches) != 1 or quote not in matches[0]['excerpt']:
        raise ValueError('Quote not present in selected evidence')
    item = matches[0]
    return {k: item[k] for k in ('evidence_id','source_id','url','word_offset')} | {
        'quote': quote, 'scope': 'general_guidance_only'}
