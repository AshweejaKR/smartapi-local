# Phase 14: offline SmartAPI response contract tests

This folder compares sanitized REAL and LOCAL captures only; it does not make live requests. Baseline implementation: main `37976c5e7b5c4ed4f1c3e5550d1799ca04cf679d`, SDK 1.5.5.

## Run

From repository root:

```text
python -m pip install -r requirements-dev.txt
python -m pytest tests/parity -q
python -m pytest tests/test_known_regressions.py -q
python -m pytest tests/test_known_regressions.py --runxfail -q
python tests/parity/strict_contract.py tests/parity/matrix.json tests/parity/observations.example.json
```

- Comparator and inventory tests must pass.
- Eight known regressions are strict XFAIL in the normal test run, not passes. Use `--runxfail` to expose the current failures. An unexpected pass (XPASS) fails the normal suite so the marker must be reviewed/removed when the relevant issue is fixed.
- Empty example observations return exit code 1, with all 110 cases BLOCKED. Genuine capture evidence is absent. The matrix covers 36 REST paths / 38 SDK keys; grouped scenario descriptions are starters and must be split into individual fixtures before declaring complete coverage.

## Capture and compare

**Do not run the legacy smartapi_parity.py with real credentials.** The existing runner's live-order guard is incomplete, including negative order requests and LOCAL with live-order proxy configuration. This branch adds offline tests, not fixes to the legacy runner. Use an isolated temporary database with order_data=null, account_data=null, and fake external transports. Never use a production broker or production database in CI. Any actual read-only or authentication capture requires separate authorization; mutating endpoints require existing approved redacted captures, not unsolicited test orders.

Store sanitized observations outside version control (e.g. ignored reports directory). One JSON array item per case:

- id (matches matrix), source ("broker_capture"), captured_at, sdk_version, local_commit, scenario_evidence (sanitized explanation of equivalent requests/state and capture provenance; the comparator checks presence, not authenticity).
- real and local: each has http {status: integer, content_type: string, body: parsed JSON} and sdk {outcome: "return" or "exception", result: returned JSON or null, exception_type: string or null, message: string or null}. Capture HTTP and SDK separately when the SDK performs several calls.
- exceptions: optional array, exact JSON-pointer path, kind, reason, and optional pattern/absolute_tolerance. Kinds: identity, secret, generated_id, timestamp, market_value, account_value. Preserve keys and types. No wildcard, container, or stable status/error/quantity/enum exceptions. Values are not printed in diff output.
- Example path: /http/body/data/clientcode; use a separate rule for /sdk/result/data/clientcode. Verify credential/token formats before sanitizing. Verify ID relationships, refresh rotation, account balances, quantities, and lifecycle state in separate tests; the comparator cannot prove these cross-case invariants.

The comparator requires exact stable values, nested keys/types, all rows and list lengths, HTTP status and content type, SDK return/exception shape and messages. JSON object key ordering is immaterial. Controlled market/account values should be exact; if not aligned, mark the scenario not comparable/BLOCKED, rather than masking all prices or amounts. Capture-backed expectations must be reviewed for cases with expect=null and for no-match/empty/error outcomes; these are not complete lifecycle tests.

Real parity is not proven by mock-based tests, passing comparator self-tests, or matching route inventory. See [Phase 14 plan](../../SMARTAPI_LOCAL_SERVER_PLAN.md#phase-14) and [route inventory](../../ROUTES.md).
