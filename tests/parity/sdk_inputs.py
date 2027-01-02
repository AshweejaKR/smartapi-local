"""Resolve one shared plan; only authentication and generated references vary."""
from copy import deepcopy

class Blocked(Exception):
    pass


def at(value, pointer):
    if pointer == "":
        return value
    if not pointer.startswith("/"):
        raise Blocked("invalid result pointer")
    try:
        for key in pointer[1:].split("/"):
            key = key.replace("~1", "/").replace("~0", "~")
            value = value[int(key)] if isinstance(value, list) else value[key]
        return value
    except (KeyError, IndexError, TypeError, ValueError):
        raise Blocked("required preceding result missing") from None


def resolve(value, inputs, auth, sdk, results):
    if isinstance(value, list):
        return [resolve(v, inputs, auth, sdk, results) for v in value]
    if not isinstance(value, dict):
        return deepcopy(value)
    if "$input" in value:
        if set(value) != {"$input"} or inputs.get(value["$input"]) is None:
            raise Blocked("shared input not configured")
        return deepcopy(inputs[value["$input"]])
    if "$auth" in value:
        if set(value) != {"$auth"} or value["$auth"] not in {"client_code", "password", "totp", "pan"}:
            raise Blocked("invalid authentication reference")
        field = auth.get(value["$auth"])
        if not field:
            raise Blocked("authentication input missing")
        return field
    if "$session" in value:
        if set(value) != {"$session"} or value["$session"] not in {"refresh_token", "access_token"}:
            raise Blocked("invalid session reference")
        token = getattr(sdk, value["$session"], None)
        if not token:
            raise Blocked("session token missing")
        return token
    if "$result" in value:
        if set(value) - {"$result", "pointer", "fallback"}:
            raise Blocked("invalid result reference")
        try:
            result = at(results[value["$result"]], value.get("pointer", ""))
            if result is None or result == "":
                raise Blocked("empty preceding result")
            return deepcopy(result)
        except (Blocked, KeyError):
            # Explicit invalid sentinel permits negative modify/cancel/detail
            # tests when the place call was rejected. Never choose an existing ID.
            if value.get("fallback") == "PARITY-NO-OWNED-ID":
                return value["fallback"]
            raise Blocked("preceding result unavailable") from None
    if "$merge" in value:
        if set(value) != {"$merge"} or not isinstance(value["$merge"], list):
            raise Blocked("invalid merge")
        merged = {}
        for item in value["$merge"]:
            part = resolve(item, inputs, auth, sdk, results)
            if not isinstance(part, dict):
                raise Blocked("merge input must be an object")
            merged.update(part)
        return merged
    if any(k.startswith("$") for k in value):
        raise Blocked("unknown input directive")
    return {k: resolve(v, inputs, auth, sdk, results) for k, v in value.items()}
