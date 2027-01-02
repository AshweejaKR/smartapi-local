"""Separate SDK pattern and exact content verdicts; no raw account data on disk."""
from strict_contract import compare
from sdk_inputs import Blocked, at


def pattern(value):
    """Match exact keys, list shape, every element and Python scalar type."""
    if isinstance(value, dict):
        return {key: pattern(item) for key, item in value.items()}
    if isinstance(value, list):
        return [pattern(item) for item in value]
    return type(value).__name__


def evaluate(real, local, exceptions=()):
    shape = compare(pattern(real), pattern(local))
    exact = compare(real, local)
    # Rules describe success fields; both absence (e.g. rejected order) or
    # both null must not hide/fabricate a mismatch. One missing side still fails.
    active = []
    # Validate all rules even on a rejected response where success fields are absent.
    if any(rule["kind"] not in {"identity", "secret", "generated_id"} for rule in exceptions):
        raise ValueError("Direct SDK comparison permits identity, secret and generated IDs only")
    compare({}, {}, exceptions)
    for rule in exceptions:
        try:
            a, b = at(real, rule["path"]), at(local, rule["path"])
        except Blocked:
            continue
        if a is None and b is None:
            continue
        active.append(rule)
    allowed = compare(real, local, active)
    shape.extend(d for d in allowed if "scalar format" in d)
    # Secret/identity exemptions preserve pattern and type; never erase a
    # stable mismatch. Report both exact and approved-content equality.
    return {
        "pattern_match": not shape,
        "exact_content_match": not exact,
        "approved_content_match": not allowed,
        "pattern_differences": shape,
        "exact_content_differences": exact,
        "unapproved_content_differences": allowed,
        "status": "PASS" if not shape and not allowed else "FAIL",
    }
