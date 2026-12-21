from fastapi.testclient import TestClient
from app.main import app
from app.studio import CompatibleProvider
from app.grounded_analysis import GroundedAnalysis
from app.config import get_settings
from app.intelligence import BusinessAnalysis

client = TestClient(app)


def brief():
    return dict(title='Lunch', currency='INR',
                request=dict(idea='Weekly tiffin meal delivery for students', geography='Indore'),
                strategy=dict(delivery='physical', has_inventory=True, recurring_need=True,
                              serves_businesses=False, low_capital=True),
                financials=dict(monthly_units=100, unit_price=100, unit_cost=60,
                                monthly_fixed_cost=2000, startup_cost=5000, initial_cash=10000))


def test_local_report():
    p = client.post('/api/v1/studio', json=brief()).json()['plan']
    assert len(p['strategies']) == 5
    assert [s['projection']['closing_cash'] for s in p['scenarios']] == ['14600.00','29000.00','43400.00']
    assert p['scenarios'][1]['break_even_units'] == 50
    assert p['grounded']['evidence'] and not p['grounded']['citations']
    assert len(p['grounded']['analysis']['risks']) == 5
    assert client.post('/api/v1/studio',json=brief() | {'selected_model':'Other'}).status_code == 422


def test_tool_payload_and_rejection(monkeypatch):
    b = brief()
    analysis = BusinessAnalysis.model_validate(client.post('/api/v1/studio',json=b).json()['plan']['grounded']['analysis'])
    analysis.summary = 'Test a weekly lunch route.'
    for item in analysis.launch_steps:
        item.action = 'Interview buyers'
    analysis.monetization[0].pricing_approach = 'Test prepaid orders'
    analysis.monetization[0].assumptions = ['Confirm packaging cost']
    citations = ['E1']

    def fake(self, request, evidence, tools):
        assert tools['scenarios'][1]['projection']['closing_cash'] == '29000.00'
        assert tools['chosen_model'] == 'Direct sales'
        return GroundedAnalysis(analysis=analysis, citations=citations)

    monkeypatch.setattr(CompatibleProvider,'analyze_grounded',fake)
    monkeypatch.setenv('BIZPILOT_LLM_BASE_URL','https://example.org')
    monkeypatch.setenv('BIZPILOT_LLM_API_KEY','mock')
    monkeypatch.setenv('BIZPILOT_LLM_MODEL','mock')
    get_settings.cache_clear()
    try:
        b['use_ai'] = True
        assert client.post('/api/v1/studio',json=b).json()['mode'].startswith('AI')
        citations[0] = 'E999'
        assert client.post('/api/v1/studio',json=b).json()['mode'].startswith('Local')
        citations[0] = 'E1'
        analysis.summary = 'Revenue is 99999'
        assert client.post('/api/v1/studio',json=b).json()['mode'].startswith('Local')
    finally:
        get_settings.cache_clear()
