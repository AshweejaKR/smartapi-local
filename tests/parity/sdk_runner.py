"""Direct SDK comparison. Live calls via CLI only; no auto-retries or cleanup orders."""
import argparse
from copy import deepcopy
from datetime import datetime
from decimal import Decimal, InvalidOperation
import importlib.metadata
import inspect
import json
import logging
import os
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from sdk_compare import evaluate
from sdk_inputs import Blocked, resolve

MUTATIONS = {
    "placeOrder", "placeOrderFullResponse", "modifyOrder", "cancelOrder",
    "convertPosition", "gttCreateRule", "gttModifyRule", "gttCancelRule",
    "verifyDis", "generateTPIN",
}
METHODS = {
    "generateSession", "terminateSession", "generateToken", "renewAccessToken",
    "getProfile", "placeOrder", "placeOrderFullResponse", "modifyOrder", "cancelOrder",
    "orderBook", "ltpData", "tradeBook", "rmsLimit", "holding", "position",
    "convertPosition", "gttCreateRule", "gttModifyRule", "gttCancelRule", "gttDetails",
    "gttLists", "getCandleData", "getOIData", "getMarketData", "searchScrip",
    "allholding", "individual_order_details", "getMarginApi", "estimateCharges",
    "verifyDis", "generateTPIN", "getTranStatus", "optionGreek", "gainersLosers",
    "putCallRatio", "oIBuildup", "nseIntraday", "bseIntraday",
}
IST = ZoneInfo("Asia/Kolkata")


def timestamp():
    return datetime.now(IST).isoformat(timespec="seconds")


def validate_plan(plan):
    cases = plan["cases"]
    if not isinstance(plan.get("inputs"), dict) or not isinstance(cases, list):
        raise ValueError("plan needs inputs and cases")
    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)) or {case["method"] for case in cases} != METHODS:
        raise ValueError("plan must cover all 38 SDK methods with unique case IDs")
    if cases[0]["method"] != "generateSession" or cases[-1]["method"] != "terminateSession":
        raise ValueError("plan must start with login and end with logout")
    for case in cases:
        if not isinstance(case.get("args"), list):
            raise ValueError("each case needs positional SDK args")
        if case["method"] in MUTATIONS and not isinstance(case.get("approve_mutation"), bool):
            raise ValueError("mutation approval must be explicit in plan")
    return cases


def invoke(client, method, args):
    try:
        return {"outcome": "return", "result": getattr(client, method)(*deepcopy(args)),
                "exception_type": None, "message": None}
    except Exception as exc:
        return {"outcome": "exception", "result": None,
                "exception_type": type(exc).__name__, "message": str(exc)}


def details_safe(client):
    """Fail closed for SDK versions whose direct wrapper ignores instance root."""
    try:
        source = inspect.getsource(client.individual_order_details)
    except (OSError, TypeError):
        return False
    return "_rootUrl" not in source or getattr(client, "_rootUrl", None) == client.root


def balance_category(observation):
    try:
        cash = Decimal(str(observation["result"]["data"]["availablecash"]))
        if not cash.is_finite():
            return "unknown"
        return "positive" if cash > 0 else "nonpositive"
    except (InvalidOperation, KeyError, TypeError, ValueError):
        return "unknown"


def run(plan, real, local, auth, allow_mutations=False, delay=1.1, balance_state="any"):
    cases = validate_plan(plan)
    results = [{}, {}]
    clients = (real, local)
    report = []
    writes_uncertain = False
    balance_verified = balance_state == "any"
    for case in cases:
        method, cid = case["method"], case["id"]
        row = {"id": cid, "method": method, "started_ist": timestamp()}
        try:
            if method in MUTATIONS and (not allow_mutations or not case["approve_mutation"] or writes_uncertain):
                raise Blocked("mutation not authorized or earlier write outcome uncertain")
            if method in MUTATIONS and not balance_verified:
                raise Blocked("requested balance scenario not verified for both accounts")
            if method == "individual_order_details" and not details_safe(local):
                raise Blocked("installed SDK individual_order_details ignores local root")
            args = [resolve(case["args"], plan["inputs"], account, client, seen)
                    for account, client, seen in zip(auth, clients, results)]
        except Blocked as exc:
            report.append({**row, "status": "BLOCKED", "reason": str(exc)})
            continue
        # One direct invocation per target. Identical literal args are independently
        # copied because SDK methods may mutate incoming dictionaries.
        observations = []
        for client, actual in zip(clients, args):
            observations.append(invoke(client, method, actual))
            if delay:
                time.sleep(delay)
        for seen, observed in zip(results, observations):
            if observed["outcome"] == "return":
                seen[cid] = observed["result"]
        if cid == "rms-before" and method == "rmsLimit":
            categories = [balance_category(o) for o in observations]
            row["balance_category"] = dict(zip(("REAL", "LOCAL"), categories))
            balance_verified = balance_state == "any" or all(c == balance_state for c in categories)
            row["balance_scenario_verified"] = balance_verified
        if method in MUTATIONS and any(o["outcome"] == "exception" for o in observations):
            writes_uncertain = True
        try:
            verdict = evaluate({"sdk": observations[0]}, {"sdk": observations[1]}, case.get("exceptions", []))
        except (ValueError, TypeError, KeyError):
            verdict = {"status": "FAIL", "reason": "invalid comparison rule"}
        if cid == "rms-before" and not balance_verified:
            verdict["status"] = "FAIL"
            verdict["reason"] = "balance precondition not met"
        # Both exceptions may match, but network faults are not proof of API parity.
        if any(o["outcome"] == "exception" for o in observations):
            verdict["status"] = "FAIL"
            verdict["exception_types"] = [o["exception_type"] for o in observations]
        if method == "generateSession" and not all(isinstance(o["result"], dict)
                and o["result"].get("status") is True for o in observations):
            verdict["status"] = "FAIL"
            verdict["reason"] = "login did not establish both sessions"
            report.append({**row, **verdict})
            report.extend({"id": c["id"], "method": c["method"], "status": "BLOCKED",
                           "reason": "login failed; no further calls"}
                          for c in cases[len(report):])
            break
        report.append({**row, **verdict, "mutation_invoked": method in MUTATIONS})
    return report


def credentials(prefix):
    values = {name: os.getenv(prefix + "_" + name.upper(), "")
              for name in ("api_key", "client_code", "password", "totp", "pan")}
    if not all(values[name] for name in ("api_key", "client_code", "password", "totp")):
        raise ValueError(f"{prefix} authentication environment is incomplete")
    return values


def local_root():
    root = os.environ.get("PARITY_LOCAL_ROOT", "")
    url = urlsplit(root)
    if (url.scheme not in {"http", "https"} or not url.hostname or url.username
            or url.password or url.query or url.fragment
            or url.hostname.lower().endswith(("angelone.in", "angelbroking.com"))):
        raise ValueError("set a separate PARITY_LOCAL_ROOT, not broker root")
    return root


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--execute", action="store_true", help="authorize actual SDK calls, including login")
    parser.add_argument("--allow-live-mutations", action="store_true", help="authorize real orders and other state-changing requests")
    parser.add_argument("--confirm-local-isolated", action="store_true", help="operator verified running LOCAL is isolated with order_data/account_data null and dummy auth")
    parser.add_argument("--scenario", required=True, help="market/off-market and balance state label, no clock gating")
    parser.add_argument("--balance-state", choices=("any", "positive", "nonpositive"), default="any", help="optional RMS availablecash condition for both targets before mutations")
    parser.add_argument("--delay", type=float, default=1.1)
    parser.add_argument("--report", type=Path, default=Path("reports") / ("sdk_direct_parity_" + datetime.now(IST).strftime("%Y%m%d_%H%M%S") + ".json"))
    args = parser.parse_args(argv)
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    cases = validate_plan(plan)
    if not args.execute:
        print(f"Validated {len(cases)} cases / {len(METHODS)} SDK methods; no network calls.")
        return 0
    if args.delay < 1 or not args.delay < float("inf"):
        parser.error("delay must be finite and at least one second")
    if args.allow_live_mutations and not args.confirm_local_isolated:
        parser.error("live mutation runs require explicit isolated LOCAL confirmation")
    # SDK may log headers, passwords and response tokens. Suppress SDK logs before
    # importing/constructing clients; never print or persist raw results.
    logging.disable(logging.CRITICAL)
    import logzero
    logzero.logger.disabled = True
    from SmartApi import SmartConnect
    try:
        first, second = credentials("PARITY_REAL"), credentials("PARITY_LOCAL")
        root = local_root()
        obj_real = SmartConnect(api_key=first["api_key"])
        obj_local = SmartConnect(api_key=second["api_key"], root=root)
        rows = run(plan, obj_real, obj_local, (first, second), args.allow_live_mutations, args.delay, args.balance_state)
    except Exception as exc:
        print(f"Runner stopped: {type(exc).__name__}; inspect account if any mutation may have been submitted.")
        return 2
    counts = {status: sum(row["status"] == status for row in rows) for status in ("PASS", "FAIL", "BLOCKED")}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({"created_ist": timestamp(), "scenario": args.scenario,
        "sdk_version": importlib.metadata.version("smartapi-python"), "expected_balance_state": args.balance_state, "counts": counts,
        "cases": rows}, indent=2), encoding="utf-8")
    print(" | ".join(f"{name} {value}" for name, value in counts.items()))
    if args.allow_live_mutations:
        print("No automatic cleanup orders. Check actual broker account and outstanding orders.")
    return int(bool(counts["FAIL"] or counts["BLOCKED"]))


if __name__ == "__main__":
    sys.exit(main())
