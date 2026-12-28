"""HTTP tests exercise real calculations and the local reviewed corpus."""
import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.guarded_routes import router, DEFAULT_MANIFEST
from app.config import Settings
from app.finance import FinancialInputs, project

app = FastAPI()
app.include_router(router)
client = TestClient(app)

VALUES = dict(monthly_units=100, unit_price='100', unit_cost='60',
              monthly_fixed_cost='2000', initial_cash='10000', startup_cost='5000',
              monthly_growth='0')


class GuardedRouteTests(unittest.TestCase):
    def finance(self, values, intent='financials/project', confirmed=True, **extra):
        return client.post('/api/v1/guarded/financials', json=dict(
            intent=intent, values=values, confirmed=confirmed, **extra))

    def test_missing_never_compute(self):
        for field in VALUES:
            with self.subTest(field=field):
                values = {k:v for k,v in VALUES.items() if k != field}
                response = self.finance(values)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {'status':'clarify','missing':[field]})
        self.assertEqual(self.finance(VALUES | {'monthly_units':None}).json()['missing'], ['monthly_units'])

    def test_project_exact(self):
        response = self.finance(VALUES)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['projection'], project(FinancialInputs(**VALUES)).model_dump(mode='json'))
        self.assertEqual(response.json()['projection']['closing_cash'], '29000.00')
        self.assertEqual(self.finance(VALUES | {'monthly_units':0}).json()['projection']['months'][0]['units'],0)

    def test_scenario_factors_must_be_explicit(self):
        response = self.finance(VALUES, 'financials/scenarios')
        self.assertEqual(response.json()['missing'], ['downside_sales_factor','upside_sales_factor'])
        response = self.finance(VALUES | {'downside_sales_factor':'0.7','upside_sales_factor':'1.3'}, 'financials/scenarios')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([s['projection']['closing_cash'] for s in response.json()['scenarios']], ['14600.00','29000.00','43400.00'])

    def test_reject_unconfirmed_invalid_or_model_proposals(self):
        for values in (VALUES | {'monthly_units':True}, VALUES | {'unit_price':100}, VALUES | {'unit_price':'NaN'},
                       VALUES | {'monthly_growth':'1.1'}, VALUES | {'hidden':'1'}):
            self.assertEqual(self.finance(values).status_code,422)
        self.assertEqual(self.finance(VALUES, confirmed=False).status_code,422)
        self.assertEqual(self.finance(VALUES, confirmed=1).status_code,422)
        self.assertEqual(self.finance(VALUES, proposal={'tool':'financials/project'}).status_code,422)
        self.assertEqual(self.finance(VALUES, intent='send_private_data').status_code,422)

    def test_specific_fact_does_not_load_index(self):
        with patch('app.guarded_routes.load_index', side_effect=AssertionError('must not retrieve')):
            response = client.post('/api/v1/guarded/evidence',json={'intent':'specific_fact','query':'Exact local market size?'})
        self.assertEqual(response.status_code,200)
        data = response.json()
        self.assertEqual(data['status'],'needs_verified_evidence')
        self.assertEqual(data['evidence'],[])
        self.assertEqual(data['facts'],[])
        self.assertIsNone(data['retrieval_mode'])
        self.assertTrue(data['detail'])

    def test_real_corpus_and_no_evidence(self):
        with patch('app.guarded_routes.get_settings', return_value=Settings(rag_manifest=str(DEFAULT_MANIFEST), rag_retrieval_mode='lexical')):
            response = client.post('/api/v1/guarded/evidence',json={'intent':'general_guidance','query':'customer validation paid orders interviews'})
            self.assertEqual(response.status_code,200)
            data = response.json()
            self.assertEqual(data['status'],'guidance_only')
            self.assertEqual(data['retrieval_mode'],'lexical')
            self.assertTrue(data['evidence'])
            self.assertTrue(all(item['excerpt'] and item['source_id'] for item in data['evidence']))
            response = client.post('/api/v1/guarded/evidence',json={'intent':'general_guidance','query':'zzzxxyyzz'})
            self.assertEqual(response.json()['status'],'no_evidence')

    def test_unavailable_library_and_unknown_intent(self):
        with patch('app.guarded_routes.load_index', side_effect=ValueError('private path')):
            response = client.post('/api/v1/guarded/evidence',json={'intent':'general_guidance','query':'pricing'})
        self.assertEqual(response.status_code,503)
        self.assertNotIn('private path',response.text)
        self.assertEqual(client.post('/api/v1/guarded/evidence',json={'intent':'auto','query':'pricing'}).status_code,422)


def test_application_routes_share_account_boundary():
    # CI installs the full backend; the standalone router tests above can run
    # without PostgreSQL/SQLAlchemy in a lightweight environment.
    from app.main import create_app
    from app.auth import require_account_if_enabled
    from fastapi import HTTPException
    full = create_app()

    def deny():
        raise HTTPException(401, 'Account required')

    full.dependency_overrides[require_account_if_enabled] = deny
    with TestClient(full) as c:
        for path, body in (
            ('financials', {'intent':'financials/project','confirmed':True,'values':VALUES}),
            ('evidence', {'intent':'specific_fact','query':'Exact demand?'}),
        ):
            response = c.post('/api/v1/guarded/'+path,json=body)
            assert response.status_code == 401
            assert response.headers['cache-control'] == 'no-store'
