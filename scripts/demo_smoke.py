"""Authenticated synthetic smoke through the actual web proxy on a disposable stack."""
import argparse
import json
import secrets
from urllib.error import HTTPError
from urllib.request import Request, urlopen

DEFAULT = "http://localhost:5173"

def smoke(base):
    def call(path, method="GET", body=None, token=None, status=200, binary=False):
        data = None if body is None else json.dumps(body).encode()
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        try:
            with urlopen(Request(base+path, data=data, headers=headers, method=method), timeout=20) as response:
                assert response.status == status, (path, response.status)
                content = response.read()
        except HTTPError as error:
            assert error.code == status, (path, error.code)
            return None
        return content if binary else json.loads(content) if content else None

    auth = "/api/v1/auth"
    projects = "/api/v1/conversations"
    accounts = []
    assert call(auth+"/mode") == {"required": True}
    call(projects, status=401)
    for _ in range(2):
        credentials = {"email": "smoke-"+secrets.token_hex(10)+"@example.test",
                       "password": secrets.token_urlsafe(24)}
        call(auth+"/register", "POST", credentials, status=201)
        accounts.append(call(auth+"/login", "POST", credentials)["access_token"])
    a,b = accounts
    title = "Release smoke "+secrets.token_hex(8)
    p = call(projects, "POST", {
        "title": title, "currency": "INR",
        "request": {"idea": "Repair subscription for local bicycles", "geography": "Indore, India"},
        "strategy": {"delivery": "physical", "recurring_need": True, "has_inventory": False,
                     "serves_businesses": False, "low_capital": True}
    }, token=a, status=201)
    path = projects+"/"+p["id"]
    call(path, token=b, status=404)
    def turn(project, action, **extra):
        return call(path+"/turns", "POST", {"version": project["version"], "action": action, **extra}, token=a)
    p = turn(p, "ask", query="Revenue; units 57; price INR 125")
    row = p["state"]["turns"][-1]["answer"]["tasks"][0]
    assert row["status"] == "confirm" and row["result"] is None
    p = turn(p, "confirm")
    assert p["state"]["turns"][-1]["answer"]["current_finance"]["revenue"] == "7125.00"
    p = turn(p, "finance", finance={"confirmed": True, "currency": "INR", "horizon": 12,
         "base": {"model":"product","monthly_units":57,"unit_price":"125","unit_cost":"75",
                  "monthly_fixed_cost":"1000","initial_cash":"12000","startup_cost":"0","monthly_growth_pct":"0"}})
    p = call(path+"/plans", "POST", {"version":p["version"]}, token=a, status=201)
    plan_id = p["state"]["saved_plan_ids"][-1]
    assert call(path, token=a)["id"] == p["id"]
    assert call(path+"/plans/"+plan_id, token=a)["plan"]["advanced_finance_result"]["base"]["metrics"]["operating_profit"] == "1850.00"
    pdf_path = "/api/v1/saved-plans/"+plan_id+"/pdf"
    assert call(pdf_path, token=a, binary=True).startswith(b"%PDF-")
    call(pdf_path, token=b, status=404)
    call(auth+"/logout", "POST", token=a, status=204)
    call(projects, token=a, status=401)
    call(auth+"/logout", "POST", token=b, status=204)
    print("Authenticated proxy smoke passed: registration, sign-in, isolation, confirmation, finance, save, PDF, logout.")
    return p["id"],plan_id

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=DEFAULT)
    args = parser.parse_args()
    smoke(args.base)
