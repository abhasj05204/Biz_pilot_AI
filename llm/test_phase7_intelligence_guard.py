from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'backend'))
try:
    from app.intelligence_guard import guarded_financial_action, scoped_retrieval, evidence_quote
    from app.finance import FinancialInputs, project
    from app.retrieval import Chunk
    HAS_BACKEND = True
except ImportError:
    HAS_BACKEND = False


@unittest.skipUnless(HAS_BACKEND, 'Dedicated Phase 7 CI installs backend Pydantic')
class GuardTests(unittest.TestCase):
    def setUp(self):
        self.confirmed = {'monthly_units': 0, 'unit_price': '100.00', 'unit_cost': '50',
                          'monthly_fixed_cost': '1000', 'initial_cash': '10000',
                          'startup_cost': '0', 'monthly_growth': '-0.1'}

    def test_missing_inputs_are_never_invented(self):
        for field in self.confirmed:
            with self.subTest(field=field):
                partial = self.confirmed.copy()
                del partial[field]
                result = guarded_financial_action('financials/project', partial, {
                    'tool': 'financials/project', 'arguments': self.confirmed})
                self.assertEqual(result.status, 'clarify')
                self.assertEqual(result.missing, (field,))
                self.assertIsNone(result.result)
                self.assertFalse(result.model_agreed)

    def test_confirmed_zero_and_decimal_equivalence(self):
        proposal = self.confirmed | {'unit_price': '100'}
        result = guarded_financial_action('financials/project', self.confirmed,
                                         {'tool': 'financials/project', 'arguments': proposal})
        self.assertTrue(result.model_agreed)
        self.assertEqual(result.result, project(FinancialInputs(**self.confirmed)))
        self.assertEqual(result.result.months[0].units, 0)

    def test_model_cannot_override_confirmed_values_or_intent(self):
        for proposal in ({'tool': 'financials/project', 'arguments': self.confirmed | {'monthly_units': 100}},
                         {'tool': 'send_private_data', 'arguments': {}},
                         {'tool': 'financials/project', 'arguments': self.confirmed | {'monthly_units': True}},
                         {'tool': 'financials/project', 'arguments': self.confirmed | {'unit_price': 'NaN'}}):
            result = guarded_financial_action('financials/project', self.confirmed, proposal)
            self.assertFalse(result.model_agreed)
            self.assertEqual(result.result.months[0].units, 0)

    def test_bad_confirmed_values_are_rejected(self):
        for field, value in (('monthly_units', True), ('unit_price', 'NaN'), ('monthly_growth','1.1'),
                             ('unit_price', 12.5), ('other','1')):
            with self.subTest(field=field), self.assertRaises(ValueError):
                guarded_financial_action('financials/project', self.confirmed | {field:value})

    def test_scenario_requires_confirmed_factors(self):
        result = guarded_financial_action('financials/scenarios', self.confirmed)
        self.assertEqual(result.missing, ('downside_sales_factor','upside_sales_factor'))
        self.assertIsNone(result.result)
        factors = {'downside_sales_factor':'0.5','upside_sales_factor':'1.5'}
        result = guarded_financial_action('financials/scenarios', self.confirmed | factors,
                  {'tool':'financials/scenarios','arguments':{'base':self.confirmed, **factors}})
        self.assertTrue(result.model_agreed)
        self.assertEqual(len(result.result),3)

    def test_specific_fact_bypasses_even_high_score_retrieval(self):
        class Index:
            def search(self, *args, **kwargs):
                raise AssertionError('Must not retrieve')
        result = scoped_retrieval(Index(), 'Exact current local rent?', intent='specific_fact')
        self.assertEqual(result.status, 'needs_verified_evidence')
        self.assertFalse(result.evidence)

    def test_quote_is_literal_and_provenance_bound(self):
        from app.retrieval import Document, chunk_document
        chunk = next(iter(chunk_document(Document('source','title','https://example.org',
                                  'Interview customers about their recent purchases.'))))
        class Index:
            def search(self, query, k):
                return [(chunk, .8)]
        decision = scoped_retrieval(Index(), 'Interview methods?', intent='general_guidance')
        self.assertEqual(decision.status, 'guidance_only')
        self.assertEqual(evidence_quote(decision,'E1','Interview customers')['source_id'],'source')
        for source,quote in [('E2','Interview customers'),('E1','80 percent will buy')]:
            with self.assertRaises(ValueError):
                evidence_quote(decision,source,quote)
        with self.assertRaises(ValueError):
            scoped_retrieval(Index(), 'unknown', intent='other')

    def test_no_retrieval_no_citation(self):
        class Index:
            def search(self, query, k): return []
        result = scoped_retrieval(Index(), 'Unknown question', intent='general_guidance')
        self.assertEqual(result.status, 'no_evidence')
        with self.assertRaises(ValueError):
            evidence_quote(result, 'E1', 'Positive claim not found')

    def test_real_corpus_scope_regression(self):
        import json
        from phase7_guard_eval import evaluate
        from app.corpus import load_corpus
        from app.rag_service import build_index
        root = Path(__file__).resolve().parents[1]
        result = evaluate(build_index(list(load_corpus(root/'rag/knowledge/manifest.json'))))
        expected = json.loads((root/'llm/results/phase7_scope_guard.json').read_text())
        self.assertEqual({'mode':'lexical', **result}, expected)
        self.assertEqual(result['specific_facts_blocked'], 10)
        self.assertEqual(result['relevant_source_hits'], 20)
