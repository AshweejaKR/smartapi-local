"""Known unresolved parity regressions (strict xfail; --runxfail exposes them).
Only local or fake data. Never invoke smartapi_parity.run().
"""
import json
from datetime import datetime
import pytest
import smartapi_parity as parity
import market
import fault
from common import connect
from conftest import auth_headers, local_client

@pytest.fixture
def client(tmp_path, monkeypatch):
    config = tmp_path / "regression.yaml"
    config.write_text("market_data_source: null\norder_data: null\naccount_data: null\nclient_auth: dummy\nadmin_pin_enabled: false\n")
    monkeypatch.setenv("SMARTAPI_CONFIG_FILE", str(config))
    monkeypatch.setenv("SMARTAPI_MARKET_FILL_DELAY_MS", "3600000")
    with local_client(monkeypatch, tmp_path / "regression.db", disable_limits=True, raise_server_exceptions=False) as c:
        with connect() as conn:
            conn.execute("UPDATE accounts SET available_balance=100000")
        yield c

@pytest.mark.xfail(strict=True, raises=AssertionError, reason="P1-1: existing runner ignores stable-value differences")
def test_parity_message_mismatch_cannot_pass(tmp_path, monkeypatch):
    monkeypatch.setenv("PARITY_REPORT_DIR", str(tmp_path))
    monkeypatch.setenv("PARITY_API_DELAY", "0")
    p = parity.Parity()
    p.add("T1", "different message", {}, {},
          lambda: {"status": True, "message": "SUCCESS", "errorcode": "", "data": None},
          lambda: {"status": True, "message": "OK", "errorcode": "", "data": None})
    path, _ = p.reports()
    assert json.loads(path.read_text())["counts"]["FAIL"] == 1

@pytest.mark.xfail(strict=True, raises=AssertionError, reason="P1-1: existing runner compares first list row only")
def test_parity_second_list_row_must_be_checked():
    real = {"data": [{"qty": 1}, {"qty": 2}]}
    local = {"data": [{"qty": 1}, {"qty": "2"}]}
    assert parity.diff(real, local)
    assert parity.shape(real, True) != parity.shape(local, True)

@pytest.mark.xfail(strict=True, raises=AssertionError, reason="P1-4: stricter key policy; actual broker policy requires capture")
def test_bad_api_key_rejected_after_login(client):
    h = {**auth_headers(client), "X-PrivateKey": "not-the-valid-key"}
    res = client.get("/rest/secure/angelbroking/user/v1/getRMS", headers=h)
    assert res.json()["status"] is False

@pytest.mark.xfail(strict=True, raises=AssertionError, reason="P1-7: search only uses Yahoo mapping table")
def test_search_sees_master_without_yahoo_mapping(client):
    res = client.post("/rest/secure/angelbroking/order/v1/searchScrip", headers=auth_headers(client),
                      json={"exchange": "NSE", "searchscrip": "TCS"})
    assert any(row["symboltoken"] == "11536" for row in res.json()["data"])

@pytest.mark.xfail(strict=True, raises=AssertionError, reason="P1-8: fixed dummy series can precede fromdate")
def test_dummy_candles_respect_range():
    start = datetime(2026, 9, 8, 10, 0)
    end = datetime(2026, 9, 8, 10, 2)
    rows = market.DUMMY_PROVIDER.candles("ONE_MINUTE", end)
    assert all(start <= datetime.fromisoformat(row[0]).replace(tzinfo=None) <= end for row in rows)

@pytest.mark.xfail(strict=True, raises=AssertionError, reason="P2-1: infinity accepted as duration")
def test_fault_rejects_infinity(client):
    try:
        fault.start_fault("503", float("inf"))
    except ValueError:
        return
    assert False, "Infinite fault duration was accepted"

@pytest.mark.xfail(strict=True, raises=AssertionError, reason="P1-6: failure echoes supplied refresh token")
def test_invalid_refresh_not_echoed(client):
    value = "sentinel-sensitive-invalid-refresh"
    res = client.post("/rest/auth/angelbroking/jwt/v1/generateTokens", json={"refreshToken": value})
    assert value not in res.text

@pytest.mark.xfail(strict=True, raises=AssertionError, reason="P1-12: GTT quantity validation missing")
def test_gtt_negative_quantity_rejected(client):
    req = {"tradingsymbol":"SBIN-EQ","symboltoken":"3045","exchange":"NSE",
           "transactiontype":"BUY","producttype":"MARGIN","price":95,"qty":-2,"triggerprice":96}
    res = client.post("/gtt-service/rest/secure/angelbroking/gtt/v1/createRule", headers=auth_headers(client), json=req)
    assert res.json()["status"] is False


def test_gtt_expiry_during_create_returns_auth_error_without_insert(client, monkeypatch):
    import extra_routes

    h = auth_headers(client)
    lookup = extra_routes.active_session
    calls = 0

    def expires(request):
        nonlocal calls
        calls += 1
        return lookup(request) if calls == 1 else None

    monkeypatch.setattr(extra_routes, "active_session", expires)
    req = {"tradingsymbol": "SBIN-EQ", "symboltoken": "3045", "exchange": "NSE",
           "transactiontype": "BUY", "producttype": "MARGIN", "price": 95, "qty": 1, "triggerprice": 96}
    response = client.post("/gtt-service/rest/secure/angelbroking/gtt/v1/createRule", headers=h, json=req)
    assert response.status_code == 403
    assert response.json()["status"] is False and response.json()["errorcode"] == "AG8001"
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM gtt_rules").fetchone()[0] == 0


@pytest.mark.parametrize("session_change", ["access_expires_at=0", "active=0"])
@pytest.mark.parametrize("path,action", [
    ("/gtt-service/rest/secure/angelbroking/gtt/v1/modifyRule", {"price": 92}),
    ("/gtt-service/rest/secure/angelbroking/gtt/v1/cancelRule", {}),
    ("/rest/secure/angelbroking/gtt/v1/ruleDetails", {}),
    ("/rest/secure/angelbroking/gtt/v1/ruleList", {"status": ["FORALL"], "page": 1, "count": 10}),
])
def test_gtt_session_lost_during_payload_returns_auth_error_without_mutation(
        client, monkeypatch, session_change, path, action):
    import extra_routes

    h = auth_headers(client)
    req = {"tradingsymbol": "SBIN-EQ", "symboltoken": "3045", "exchange": "NSE",
           "transactiontype": "BUY", "producttype": "MARGIN", "price": 95, "qty": 1, "triggerprice": 96}
    res = client.post("/gtt-service/rest/secure/angelbroking/gtt/v1/createRule", headers=h, json=req)
    assert res.status_code == 200 and res.json()["status"]
    rule_id = res.json()["data"]["id"]
    with connect() as conn:
        before = [tuple(row) for row in conn.execute("SELECT * FROM gtt_rules")]
    original_payload = extra_routes.payload

    async def session_lost(request):
        values = await original_payload(request)
        # Simulate expiry or revocation after the first guard, while the handler awaits.
        with connect() as conn:
            conn.execute(f"UPDATE sessions SET {session_change} WHERE access_token=?",
                         (h["Authorization"].removeprefix("Bearer "),))
        return values

    monkeypatch.setattr(extra_routes, "payload", session_lost)
    res = client.post(path, headers=h, json={"id": rule_id, **action})
    assert res.status_code == 403
    assert res.json() == {"status": False, "message": "Invalid or expired token",
                          "errorcode": "AG8001", "data": None}
    with connect() as conn:
        assert [tuple(row) for row in conn.execute("SELECT * FROM gtt_rules")] == before
