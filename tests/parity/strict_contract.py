"""Offline, strict comparator for sanitized REAL and LOCAL observations.
No network, SDK import, broker credentials, or side effects.
"""
import json
from pathlib import Path
import re
import sys

ALLOWED_KINDS = {"identity", "secret", "generated_id", "timestamp", "market_value", "account_value"}

def pointer(path, key):
    return path + "/" + str(key).replace("~", "~0").replace("/", "~1")

def compare(real, local, exceptions=()):
    """Exact keys, types, ordered arrays and stable values. Exceptions are exact
    JSON pointers; wildcard paths and container exceptions are forbidden.
    Values are never included in diagnostics (even on failure).
    """
    rules = {}
    for rule in exceptions:
        path = rule["path"]
        if (not path.startswith("/") or "*" in path or path in rules
                or rule["kind"] not in ALLOWED_KINDS or not rule.get("reason", "").strip()):
            raise ValueError("Invalid or duplicate exception rule")
        if not path.startswith(("/http/body/", "/sdk/result/")) and not (
                path == "/sdk/result" and rule["kind"] == "generated_id"):
            raise ValueError("Only body/result scalar values may differ")
        leaf = path.rsplit("/", 1)[-1]
        if leaf.lower() in {"status", "message", "errorcode", "errortype", "error_type",
                           "orderstatus", "quantity", "qty", "exchange", "symboltoken",
                           "tradingsymbol", "producttype", "ordertype", "transactiontype"}:
            raise ValueError("Stable contract field cannot be exempted")
        rules[path] = rule
    used, diffs = set(), []

    def check(a, b, path=""):
        if type(a) is not type(b):
            diffs.append(f"{path}: type {type(a).__name__} != {type(b).__name__}")
            return
        if path in rules:
            used.add(path)
            rule = rules[path]
            if isinstance(a, (dict, list, bool)) or a is None:
                diffs.append(f"{path}: not an exemptible scalar")
                return
            pattern = rule.get("pattern")
            if pattern and (not re.fullmatch(pattern, str(a)) or not re.fullmatch(pattern, str(b))):
                diffs.append(f"{path}: scalar format differs from accepted pattern")
            if rule["kind"] in {"market_value", "account_value"}:
                if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
                    diffs.append(f"{path}: numeric comparison needs numeric values")
                elif abs(a-b) > rule.get("absolute_tolerance", 0):
                    diffs.append(f"{path}: numeric tolerance exceeded")
            return
        if isinstance(a, dict):
            for key in sorted(a.keys() | b.keys()):
                p = pointer(path, key)
                if key not in a or key not in b:
                    diffs.append(f"{p}: missing on {'REAL' if key not in a else 'LOCAL'}")
                else:
                    check(a[key], b[key], p)
        elif isinstance(a, list):
            if len(a) != len(b):
                diffs.append(f"{path}: length {len(a)} != {len(b)}")
            for i, (x, y) in enumerate(zip(a, b)):
                check(x, y, pointer(path, i))
        elif a != b:
            diffs.append(f"{path}: stable value differs")

    check(real, local)
    diffs.extend(f"{p}: unused exception rule" for p in sorted(set(rules)-used))
    return diffs


def validate_observation(value):
    if not isinstance(value, dict) or set(value) != {"http", "sdk"}:
        raise ValueError("Both HTTP and SDK observations required")
    h, s = value["http"], value["sdk"]
    if set(h) != {"status", "content_type", "body"} or type(h["status"]) is not int:
        raise ValueError("Invalid HTTP observation")
    if not isinstance(h["content_type"], str):
        raise ValueError("Missing content type")
    if set(s) != {"outcome", "result", "exception_type", "message"}:
        raise ValueError("Invalid SDK observation")
    if s["outcome"] not in {"return", "exception"}:
        raise ValueError("SDK outcome must be return or exception")
    if s["outcome"] == "return" and (s["exception_type"] is not None or s["message"] is not None):
        raise ValueError("Returned SDK result cannot have exception")
    if s["outcome"] == "exception" and (s["result"] is not None or not isinstance(s["exception_type"], str)):
        raise ValueError("Invalid SDK exception observation")


def main():
    if len(sys.argv) != 3:
        print("Usage: python strict_contract.py matrix.json observations.json")
        return 2
    matrix = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    observations = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    by_id = {row["id"]: row for row in observations}
    expected = {row["id"] for row in matrix}
    if len(by_id) != len(observations) or set(by_id) - expected:
        print("Duplicate or unexpected observation IDs")
        return 2
    failures = missing = passed = 0
    for case in matrix:
        cid = case["id"]
        if cid not in by_id:
            print(f"BLOCKED {cid}: missing REAL/LOCAL evidence")
            missing += 1
            continue
        row = by_id[cid]
        try:
            if not all(row.get(k) for k in ("source", "captured_at", "sdk_version", "local_commit", "scenario_evidence")):
                raise ValueError("Missing provenance or scenario evidence")
            if row["source"] != "broker_capture":
                raise ValueError("Not a real broker capture")
            validate_observation(row["real"])
            validate_observation(row["local"])
            changes = compare(row["real"], row["local"], row.get("exceptions", []))
            # Ensure the scenario succeeded or failed as specified, not merely both failed.
            for side in ("real", "local"):
                body = row[side]["http"]["body"]
                if case["expect"] in (True, False) and (not isinstance(body, dict) or body.get("status") is not case["expect"]):
                    changes.append(f"{side}: scenario outcome incorrect")
        except (ValueError, KeyError, TypeError) as err:
            changes = [type(err).__name__ + ": invalid evidence"]
        if changes:
            failures += 1
            print(f"FAIL {cid}: " + "; ".join(changes))
        else:
            passed += 1
            print(f"PASS {cid}")
    print(f"PASS {passed} | FAIL {failures} | BLOCKED {missing}")
    return 1 if failures or missing else 0

if __name__ == "__main__":
    sys.exit(main())
