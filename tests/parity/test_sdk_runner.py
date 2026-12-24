"""Exercise direct comparison without importing or contacting the broker SDK."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from sdk_compare import evaluate
from sdk_inputs import resolve
from sdk_runner import METHODS, MUTATIONS, run, validate_plan

BASE = Path(__file__).parent


class FakeSDK:
    root = "http://local.invalid"
    refresh_token = "fake-refresh"
    access_token = "fake-token"

    def __init__(self, identity):
        self.identity, self.calls = identity, []

    def individual_order_details(self, identifier):
        return self.record("individual_order_details", [identifier])

    def __getattr__(self, method):
        if method not in METHODS:
            raise AttributeError(method)
        return lambda *args: self.record(method, args)

    def record(self, method, args):
        self.calls.append((method, deepcopy(args)))
        if method == "generateSession":
            return {"status": True, "data": {"clientcode": self.identity}}
        if method == "placeOrder":
            args[0]["mutation_inside_sdk"] = "not shared"
            return self.identity + "-order"
        if method == "placeOrderFullResponse":
            return {"status": True, "data": {"orderid": self.identity + "-full", "uniqueorderid": self.identity + "-unique"}}
        if method == "gttCreateRule":
            return self.identity + "-gtt"
        if method == "verifyDis":
            return {"status": True, "data": {"ReqId": self.identity+"-req", "DPId": "dp", "BOID": self.identity+"-boid"}}
        return {"status": True, "data": None}


def configured():
    plan = json.loads((BASE / "sdk_plan.example.json").read_text())
    # Fill simulated inputs. No real credentials or orders; SDK is a fake.
    plan["inputs"] = {k: {} if value is None else value for k, value in plan["inputs"].items()}
    plan["inputs"]["order_request"] = {"quantity": "test", "price": "test"}
    for case in plan["cases"]:
        if case["method"] in MUTATIONS:
            case["approve_mutation"] = True
    auth = tuple({"client_code": i, "password": "fake", "totp": "fake", "pan": "fake"} for i in ("real", "local"))
    return plan, FakeSDK("real"), FakeSDK("local"), auth


def test_plan_covers_all_methods_and_market_order_apis():
    plan = json.loads((BASE / "sdk_plan.example.json").read_text())
    cases = validate_plan(plan)
    assert len(cases) == 54
    assert {case["method"] for case in cases} == METHODS
    matrix = json.loads((BASE / "matrix.json").read_text())
    assert METHODS == {case["sdk_method"] for case in matrix}
    assert {"placeOrder", "placeOrderFullResponse"} <= {c["method"] for c in cases}
    assert all(not c["approve_mutation"] for c in cases if c["method"] in MUTATIONS)


def test_read_only_run_never_invokes_mutation_on_either_target():
    plan, real, local, auth = configured()
    rows = run(plan, real, local, auth, delay=0)
    assert not ({method for method, _ in real.calls + local.calls} & MUTATIONS)
    assert all(row["status"] == "BLOCKED" for row in rows if row["method"] in MUTATIONS)


def test_approved_fake_run_invokes_all_methods_same_inputs_and_generated_ids():
    plan, real, local, auth = configured()
    run(plan, real, local, auth, allow_mutations=True, delay=0)
    assert {method for method, _ in real.calls} == METHODS
    assert {method for method, _ in local.calls} == METHODS
    for method in ("placeOrder", "placeOrderFullResponse", "getCandleData", "ltpData"):
        assert [args for m, args in real.calls if m == method] == [args for m, args in local.calls if m == method]
    assert "mutation_inside_sdk" not in plan["inputs"]["order_request"]
    assert next(args for method, args in real.calls if method == "modifyOrder")[0]["orderid"] == "real-full"
    assert next(args for method, args in local.calls if method == "modifyOrder")[0]["orderid"] == "local-full"


def test_exact_values_distinct_from_pattern_and_approved_identity():
    a, b = {"sdk": {"result": {"status": True, "data": {"clientcode": "A", "price": 100}}}}, {"sdk": {"result": {"status": True, "data": {"clientcode": "B", "price": 101}}}}
    rules = [{"path": "/sdk/result/data/clientcode", "kind": "identity", "reason": "separate test accounts"}]
    r = evaluate(a, b, rules)
    assert r["pattern_match"] and not r["exact_content_match"] and not r["approved_content_match"]
    b["sdk"]["result"]["data"]["price"] = 100
    r = evaluate(a, b, rules)
    assert r["pattern_match"] and not r["exact_content_match"] and r["approved_content_match"]


def test_rejected_order_none_can_match_without_id_exception():
    rule = [{"path": "/sdk/result", "kind": "generated_id", "reason": "separate accepted IDs", "pattern": ".+"}]
    a = {"sdk": {"result": None}}
    assert evaluate(a, a, rule)["status"] == "PASS"
    assert evaluate({"sdk": {"result": "ABC"}}, a, rule)["status"] == "FAIL"


def test_missing_order_id_uses_only_explicit_invalid_reference():
    value = {"$result": "rejected", "pointer": "/data/orderid", "fallback": "PARITY-NO-OWNED-ID"}
    assert resolve(value, {}, {}, FakeSDK("local"), {"rejected": None}) == "PARITY-NO-OWNED-ID"


def test_no_automatic_write_retry_after_ambiguous_exception():
    plan, real, local, auth = configured()
    def timeout(*args):
        raise TimeoutError("secret details not to be reported")
    real.placeOrder = timeout
    rows = run(plan, real, local, auth, allow_mutations=True, delay=0)
    assert next(row for row in rows if row["id"] == "place-full")["status"] == "BLOCKED"
    assert not any(method == "placeOrderFullResponse" for method, _ in real.calls + local.calls)
    assert "secret details" not in json.dumps(rows)


def test_hardcoded_root_wrapper_is_blocked():
    class Broken(FakeSDK):
        _rootUrl = "https://broker.invalid"
        def individual_order_details(self, identifier):
            return self._rootUrl + identifier
    plan, real, local, auth = configured()
    rows = run(plan, real, Broken("local"), auth, delay=0)
    row = next(r for r in rows if r["id"] == "details")
    assert row["status"] == "BLOCKED" and "ignores local root" in row["reason"]
    assert not any(method == "individual_order_details" for method, _ in real.calls)


def test_balance_precondition_prevents_mutations_when_scenario_does_not_match():
    plan, real, local, auth = configured()
    real.rmsLimit = lambda: {"status": True, "data": {"availablecash": "0.00"}}
    local.rmsLimit = lambda: {"status": True, "data": {"availablecash": 100}}
    rows = run(plan, real, local, auth, allow_mutations=True, delay=0, balance_state="nonpositive")
    rms = next(row for row in rows if row["id"] == "rms-before")
    assert rms["balance_category"] == {"REAL": "nonpositive", "LOCAL": "positive"}
    assert rms["status"] == "FAIL"
    assert not ({method for method, _ in real.calls + local.calls} & MUTATIONS)

def test_direct_rules_cannot_exempt_account_values_or_hide_invalid_absent_fields():
    for rule in (
        {"path": "/sdk/result/data/availablecash", "kind": "account_value", "reason": "cash"},
        {"path": "/sdk/result/data/errorcode", "kind": "identity", "reason": "invalid"},
    ):
        with pytest.raises(ValueError):
            evaluate({"sdk": {"result": None}}, {"sdk": {"result": None}}, [rule])
