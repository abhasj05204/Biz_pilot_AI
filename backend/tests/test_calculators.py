import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.calculators import router

app = FastAPI()
app.include_router(router)
client = TestClient(app)
path = "/api/v1/guarded/calculate"
finance = dict(units=10, price="10.25", variable_cost=7, fixed_cost=40, cash=15)
market = dict(buyers=3, annual_spend="0.05", serviceable_pct=50, capture_pct=50)


class CalculatorTests(unittest.TestCase):
    def test_loss(self):
        response = client.post(path, json=dict(tool="financial_metrics", arguments=finance))
        self.assertEqual(response.json(), dict(revenue="102.50", profit="-7.50",
                         contribution="3.25", break_even_units=13, runway_months="2.00"))

    def test_edges(self):
        for changes, threshold, runway in [
            (dict(price=7), None, "0.38"), (dict(price=6), None, "0.30"),
            (dict(price=7, fixed_cost=0), 0, None), (dict(price=11), 10, None),
            (dict(price=12), 8, None), (dict(cash=0), 13, "0.00"),
        ]:
            result = client.post(path, json=dict(tool="financial_metrics",
                                 arguments={**finance, **changes})).json()
            self.assertEqual((result["break_even_units"], result["runway_months"]),
                             (threshold, runway))

    def test_market_no_intermediate_rounding(self):
        response = client.post(path, json=dict(tool="market_size", arguments=market))
        self.assertEqual(response.json(), dict(tam="0.15", sam="0.08", som="0.04"))

    def test_invalid(self):
        for args in [{}, finance, dict(market, buyers=True), dict(market, buyers=1.1),
                     dict(market, capture_pct=101), dict(market, serviceable_pct=-1),
                     dict(market, annual_spend="NaN"), dict(market, annual_spend=True),
                     dict(market, annual_spend="0.001"), dict(market, other=1)]:
            with self.subTest(args=args):
                response = client.post(path, json=dict(tool="market_size", arguments=args))
                self.assertEqual(response.status_code, 422)
