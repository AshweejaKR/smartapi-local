from strict_contract import compare
import pytest

def test_every_array_row_checked():
    assert compare([{"qty": 1}, {"qty": 2}], [{"qty": 1}, {"qty": "2"}])

def test_row_count_and_order_checked():
    assert compare([1, 2], [1])
    assert compare([1, 2], [2, 1])

def test_stable_values_and_null_checked():
    assert compare({"message": "SUCCESS", "data": None}, {"message": "OK", "data": []})
    assert compare({"x": False}, {"x": 0})
    assert compare({"x": 1}, {"x": 1.0})

def test_explicit_identity_rule_preserves_type():
    rule = [{"path": "/http/body/data/clientcode", "kind": "identity", "reason": "different test accounts"}]
    assert not compare({"http": {"body": {"data": {"clientcode": "X"}}}},
                       {"http": {"body": {"data": {"clientcode": "Y"}}}}, rule)
    assert compare({"http": {"body": {"data": {"clientcode": "X"}}}},
                   {"http": {"body": {"data": {"clientcode": 1}}}}, rule)

def test_no_status_or_wildcard_override():
    for path in ("/http/body/status", "/http/body/data/*"):
        with pytest.raises(ValueError):
            compare({}, {}, [{"path": path, "kind": "identity", "reason": "wrong"}])

def test_unused_and_container_overrides_rejected():
    r = [{"path": "/http/body/data/field", "kind": "secret", "reason": "test"}]
    assert compare({}, {}, r)
    a = {"http": {"body": {"data": {"field": []}}}}
    assert compare(a, a, r)
