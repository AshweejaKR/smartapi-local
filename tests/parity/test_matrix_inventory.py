"""Keep the offline parity manifest aligned with the actual REST inventory."""
import json
import re
from pathlib import Path

from app import SDK_ROUTES
from strict_contract import compare, main

BASE = Path(__file__).parent


def test_matrix_covers_all_sdk_route_keys_and_methods():
    matrix = json.loads((BASE / "matrix.json").read_text())
    expected = {
        key.strip(): (method, path)
        for method, path, names in SDK_ROUTES
        for key in names.split(",")
    }
    assert len(expected) == 38
    assert len({(method, path) for method, path in expected.values()}) == 36
    assert len({case["id"] for case in matrix}) == len(matrix)
    assert {case["sdk_key"] for case in matrix} == set(expected)
    for key, (method, path) in expected.items():
        cases = [case for case in matrix if case["sdk_key"] == key]
        assert {case["expect"] for case in cases if case["expect"] is not None} == {True, False}
        assert all((case["http_method"], case["path"]) == (method, path) for case in cases)


def test_mutations_are_capture_only_even_for_negative_cases():
    mutable = {
        "placeOrder", "placeOrderFullResponse", "modifyOrder", "cancelOrder",
        "convertPosition", "gttCreateRule", "gttModifyRule", "gttCancelRule",
        "verifyDis", "generateTPIN",
    }
    matrix = json.loads((BASE / "matrix.json").read_text())
    assert all(case["live_policy"] == "CAPTURE_ONLY_MUTATION"
               for case in matrix if case["sdk_method"] in mutable)


def test_missing_captures_block_parity(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", [
        "strict_contract.py", str(BASE / "matrix.json"),
        str(BASE / "observations.example.json"),
    ])
    assert main() == 1
    output = capsys.readouterr().out
    assert "PASS 0 | FAIL 0 | BLOCKED 110" in output


def test_http_status_and_sdk_result_are_both_checked():
    a = {"http": {"status": 200}, "sdk": {"result": "123"}}
    b = {"http": {"status": 403}, "sdk": {"result": {"orderid": "123"}}}
    differences = compare(a, b)
    assert len(differences) == 2
    assert any("/http/status" in difference for difference in differences)
    assert any("/sdk/result" in difference for difference in differences)


def test_route_document_matches_runtime_inventory():
    text = (BASE.parents[1] / "ROUTES.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (GET|POST) \| `(/(?:rest|gtt-service/rest)/[^`]+)` \| ([^|]+) \|$", text, re.MULTILINE)
    documented = {
        key.strip(): (method, path)
        for method, path, keys in rows
        for key in keys.split(",")
    }
    expected = {
        key.strip(): (method, path)
        for method, path, keys in SDK_ROUTES
        for key in keys.split(",")
    }
    assert len(rows) == 36
    assert documented == expected
