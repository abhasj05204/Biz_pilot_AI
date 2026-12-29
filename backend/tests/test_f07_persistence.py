"""Live PostgreSQL migration, authenticated account/project isolation and snapshot parity."""
import os
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy import select, delete
from app.main import create_app
from app.config import get_settings
from app.db import get_engine
from app.auth import token_hash
from app.models import UserAccount, LoginSession, SavedPlan, ConversationProject

pytestmark=pytest.mark.skipif(not os.getenv("BIZPILOT_DATABASE_URL"),reason="PostgreSQL required")
FLAGS=dict(delivery="physical",recurring_need=True,has_inventory=True,serves_businesses=False,low_capital=True)
BASE=dict(model="product",monthly_units=1500,unit_price="150",unit_cost="90",monthly_fixed_cost="60000",initial_cash="100000",startup_cost="0",monthly_growth_pct="0")
FINANCE=dict(confirmed=True,currency="INR",horizon=12,base=BASE)

@pytest.fixture
def accounts(monkeypatch):
    monkeypatch.setenv("BIZPILOT_AUTH_REQUIRED","true")
    get_settings.cache_clear()
    users=[];headers=[]
    with Session(get_engine()) as session:
        for i in range(2):
            user=UserAccount(id=uuid4(),email=str(uuid4())+"@example.test",password_hash="unused")
            session.add(user);session.flush()
            token=str(uuid4())
            session.add(LoginSession(token_hash=token_hash(token),user_id=user.id,expires_at=datetime.now(timezone.utc)+timedelta(hours=1)))
            users.append(user.id);headers.append({"Authorization":"Bearer "+token})
        session.commit()
    try:
        yield headers
    finally:
        with Session(get_engine()) as session:
            session.execute(delete(SavedPlan).where(SavedPlan.owner_id.in_(users)))
            session.execute(delete(ConversationProject).where(ConversationProject.owner_id.in_(users)))
            session.execute(delete(LoginSession).where(LoginSession.user_id.in_(users)))
            session.execute(delete(UserAccount).where(UserAccount.id.in_(users)))
            session.commit()
        get_settings.cache_clear()

def project(client,header,title):
    r=client.post("/api/v1/conversations",headers=header,json=dict(title=title,request=dict(idea=title+" for local office workers",geography="Indore"),currency="INR",strategy=FLAGS))
    assert r.status_code==201,r.text
    return r.json()

def turn(client,header,p,action="ask",**payload):
    return client.post("/api/v1/conversations/"+p["id"]+"/turns",headers=header,json=dict(version=p["version"],action=action,**payload))

def test_persistent_isolation_and_concurrent_lease(accounts):
    a,b=accounts
    path="/api/v1/conversations"
    with TestClient(create_app()) as client:
        assert client.get(path).status_code==401
        p=project(client,a,"Tiffin enterprise");other=project(client,a,"Tailoring enterprise")
        foreign=project(client,b,"Other account")
        url=path+"/"+p["id"]
        for method,tail,body in [("GET","",None),("POST","/turns",dict(version=1,query="profit")),("POST","/plans",dict(version=1)),("DELETE","?version=1",None)]:
            result=client.request(method,url+tail,headers=b,json=body)
            assert result.status_code==404,result.text
        assert {r["id"] for r in client.get(path,headers=a).json()}=={p["id"],other["id"]}
        assert {r["id"] for r in client.get(path,headers=b).json()}=={foreign["id"]}
        payload=dict(query="profit; monthly units 1500; price 150; unit cost 90; fixed cost 60000")
        # Both requests race the same version. Only one may consume it.
        with ThreadPoolExecutor(2) as pool:
            responses=list(pool.map(lambda _:turn(client,a,p,**payload),range(2)))
        assert sorted(r.status_code for r in responses)==[200,409]
        updated=client.get(url,headers=a).json()
        assert updated["version"]==2 and len(updated["state"]["turns"])==1
        assert turn(client,a,p,action="confirm").status_code==409
        confirmed=turn(client,a,updated,action="confirm")
        assert confirmed.status_code==200,confirmed.text
        p=confirmed.json()
        assert p["state"]["turns"][-1]["answer"]["current_finance"]["profit"]=="30000.00"
        assert client.get(path+"/"+other["id"],headers=a).json()["state"]["financial"]["confirmed"]=={}
        # New app instance simulates reconnect/restart against the same durable store.
        with TestClient(create_app()) as resumed:
            assert resumed.get(url,headers=a).json()==p
        assert client.delete(url+"?version=1",headers=a).status_code==409
        assert client.delete(url+"?version="+str(p["version"]),headers=a).status_code==204
        assert client.get(url,headers=a).status_code==404

def test_project_saved_plan_revisions_and_pdf(accounts):
    a,b=accounts
    with TestClient(create_app()) as client:
        p=project(client,a,"Tiffin strategy")
        other=project(client,a,"Separate plan project")
        path="/api/v1/conversations/"+p["id"]
        r=turn(client,a,p,action="finance",finance=FINANCE)
        assert r.status_code==200,r.text
        p=r.json()
        r=client.post(path+"/plans",headers=a,json={"version":p["version"]})
        assert r.status_code==201,r.text
        p=r.json();first=p["state"]["saved_plan_ids"][0]
        plan=client.get(path+"/plans/"+first,headers=a).json()["plan"]
        assert plan["advanced_finance_result"]["base"]["metrics"]["operating_profit"]=="30000.00"
        assert client.get("/api/v1/conversations/"+other["id"]+"/plans/"+first,headers=a).status_code==404
        assert client.get(path+"/plans/"+first,headers=b).status_code==404
        assert client.get("/api/v1/saved-plans/"+first+"/pdf",headers=b).status_code==404
        assert client.get("/api/v1/saved-plans/"+first+"/pdf",headers=a).content.startswith(b"%PDF-")
        r=turn(client,a,p,query="price 180 kar do")
        assert r.status_code==200,r.text
        p=r.json()
        assert client.post(path+"/plans",headers=a,json={"version":p["version"]}).status_code==422
        r=turn(client,a,p,action="confirm")
        assert r.status_code==200,r.text
        p=r.json()
        r=client.post(path+"/plans",headers=a,json={"version":p["version"]})
        assert r.status_code==201,r.text
        p=r.json();second=p["state"]["saved_plan_ids"][1]
        assert second!=first
        assert client.get(path+"/plans/"+second,headers=a).json()["plan"]["advanced_finance_result"]["base"]["metrics"]["operating_profit"]=="75000.00"
        assert client.get(path+"/plans/"+first,headers=a).json()["plan"]==plan
        assert client.get("/api/v1/saved-plans/"+second+"/pdf",headers=a).content.startswith(b"%PDF-")
        # No cross-project or currency changes via patch.
        revised=p["state"]["project"];revised["currency"]="USD"
        assert client.patch(path,headers=a,json={"version":p["version"],"project":revised}).status_code==422
        assert client.patch(path,headers=b,json={"version":p["version"],"project":revised}).status_code==404
