# Phase 14: offline SmartAPI response contract tests

The offline comparator compares sanitized REAL and LOCAL captures only and makes no live requests. This folder also contains the separately gated direct SDK runner described below; its validation-only mode does not make live requests. Baseline implementation: main `37976c5e7b5c4ed4f1c3e5550d1799ca04cf679d`, SDK 1.5.5.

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

**Do not run the legacy smartapi_parity.py with real credentials.** The existing runner's live-order guard is incomplete, including negative order requests and LOCAL with live-order proxy configuration. This branch adds offline tests, not fixes to the legacy runner. Use an isolated temporary database with order_data=null, account_data=null, and fake external transports. Never use a production broker or production database in CI. For this offline capture workflow, actual read-only or authentication capture requires separate authorization; mutating endpoints require existing approved redacted captures, not unsolicited test orders. The separately authorized direct runner below is a different workflow.

Store sanitized observations outside version control (e.g. ignored reports directory). One JSON array item per case:

- id (matches matrix), source ("broker_capture"), captured_at, sdk_version, local_commit, scenario_evidence (sanitized explanation of equivalent requests/state and capture provenance; the comparator checks presence, not authenticity).
- real and local: each has http {status: integer, content_type: string, body: parsed JSON} and sdk {outcome: "return" or "exception", result: returned JSON or null, exception_type: string or null, message: string or null}. Capture HTTP and SDK separately when the SDK performs several calls.
- exceptions: optional array, exact JSON-pointer path, kind, reason, and optional pattern/absolute_tolerance. Kinds: identity, secret, generated_id, timestamp, market_value, account_value. Preserve keys and types. No wildcard, container, or stable status/error/quantity/enum exceptions. Values are not printed in diff output.
- Example path: /http/body/data/clientcode; use a separate rule for /sdk/result/data/clientcode. Verify credential/token formats before sanitizing. Verify ID relationships, refresh rotation, account balances, quantities, and lifecycle state in separate tests; the comparator cannot prove these cross-case invariants.

The comparator requires exact stable values, nested keys/types, all rows and list lengths, HTTP status and content type, SDK return/exception shape and messages. JSON object key ordering is immaterial. Controlled market/account values should be exact; if not aligned, mark the scenario not comparable/BLOCKED, rather than masking all prices or amounts. Capture-backed expectations must be reviewed for cases with expect=null and for no-match/empty/error outcomes; these are not complete lifecycle tests.

Real parity is not proven by mock-based tests, passing comparator self-tests, or matching route inventory. See [Phase 14 plan](../../SMARTAPI_LOCAL_SERVER_PLAN.md#phase-14) and [route inventory](../../ROUTES.md).

## Direct SDK-to-SDK runner (54 cases / all 38 methods)

The snapshot comparator above is separate from `sdk_runner.py`, which calls the real official Python SDK directly. Its only constructor differences are:

```python
obj_real = SmartConnect(api_key=real_api_key)
obj_local = SmartConnect(api_key=local_api_key, root=local_root_url)
```

The same public method and positional arguments are passed to both objects, with independent copies of mutable dictionaries. Authentication credentials/session tokens and generated order/GTT/EDIS reference IDs necessarily differ by account; the plan uses explicit references instead of silently replacing business arguments. For an expected rejection with no generated order/rule ID, the template uses a fixed invalid sentinel to exercise the respective negative follow-up. It never picks an unrelated order from an account.

The example has 54 cases covering all 38 methods (including both order placement helpers, modify/cancel, GTT and EDIS). It exercises LTP/OHLC/FULL and all eight candle intervals. It is a configurable direct test sequence, not the full 110-case capture inventory. Copy `sdk_plan.example.json` into the gitignored reports directory, configure identical scenario inputs, and supply credentials as environment variables, not committed files. Leave no required scenario input null for a complete run; missing inputs report BLOCKED rather than guessing.

```text
python tests/parity/sdk_runner.py tests/parity/sdk_plan.example.json --scenario validation-only
python tests/parity/sdk_runner.py reports/sdk_plan.json --execute --scenario market-with-balance --balance-state positive
python tests/parity/sdk_runner.py reports/sdk_plan.json --execute --scenario off-market-no-balance --balance-state nonpositive
```

The last two commands authorize actual broker login/read requests but **do not** submit mutations. To authorize a live mutation run, explicitly set `approve_mutation: true` on each intended write case and supply both `--allow-live-mutations` and `--confirm-local-isolated`. This is operator confirmation, not automated verification of the LOCAL server's running config. Before using it, inspect the running LOCAL settings (dummy auth, order_data=null, account_data=null, isolated database, no shared broker write authority). Never use a proxy to the same real account as LOCAL. **Both placeOrder and placeOrderFullResponse are actual independent submissions, twice per pair of clients if accepted.** GTT, conversion, EDIS and TPIN can also have real side effects. Do not enable blindly. No implicit retry, auto-liquidation or cleanup market order. Explicit cancellation cases use only the preceding result IDs or invalid sentinel. A timeout/exception on a mutation blocks later mutations; verify actual orders/positions manually. Each execution requires the flags again. Example explicit live mutation command (after preparing the plan and verifying isolation):

```text
python tests/parity/sdk_runner.py reports/sdk_plan.json --execute --allow-live-mutations --confirm-local-isolated --scenario market-with-balance --balance-state positive
```

Environment: PARITY_REAL_API_KEY, PARITY_REAL_CLIENT_CODE, PARITY_REAL_PASSWORD, PARITY_REAL_TOTP, PARITY_LOCAL_API_KEY, PARITY_LOCAL_CLIENT_CODE, PARITY_LOCAL_PASSWORD, PARITY_LOCAL_TOTP, PARITY_LOCAL_ROOT. Optional PARITY_REAL_PAN and PARITY_LOCAL_PAN are required only for TPIN. Supply valid current broker TOTP at run time. Do not paste credentials into JSON, logs or Git. The runner silences SDK logging, and reports field paths rather than raw returned values.

### Shared plan inputs

| Input | What to supply once for both environments |
|---|---|
| exchange, tradingsymbol, symboltoken, searchscrip | Current master instrument identity and search query |
| exchange_tokens | Quote map, exchange to token list |
| candle_request, oi_request | SDK historic parameters: exchange, symboltoken, fromdate, todate; OI also interval (candle intervals set by each case) |
| margin_request, charges_request | SDK basket objects, positions/orders arrays using documented field names |
| greeks_request, gainers_request, buildup_request | SDK analytics objects with current expiry/name or datatype/expirytype |
| order_request | Explicit user-selected complete SDK order request, including variety, side, type, product, quantity and price where needed. Null by default. |
| modify_request, order_variety | Explicit modification parameters and order variety; runner inserts the corresponding order ID |
| convert_request | Complete position conversion input for the intended test account state |
| gtt_create_request, gtt_modify_request, gtt_cancel_request | Explicit rule lifecycle parameters; runner inserts the generated rule ID |
| gtt_status, gtt_page, gtt_count | Common rule filters/pagination |
| edis_verify_request, tpin_request | Explicit permitted EDIS/TPIN parameters; request/account identifiers and PAN inserted per account |

### Market time and balance

There is no market-hour gating: the runner records IST timestamps and calls methods with the same inputs at either market or off-market time if authorized. Use identical intended scenario conditions in both accounts. The optional balance-state precondition checks the category of each account's RMS availablecash, not the actual available quantity/margin/holdings or market-open status. It prevents mutations if either category does not match the selected scenario. A positive balance alone never proves funds are sufficient. No real fund changes are made by the runner. Repeat with independently aligned funded, insufficient-fund and no-fund scenarios and market/off-market labels. Broker may accept AMO or queued orders outside market hours; do not assume an order is rejected.

### Verdicts

- pattern_match: exact nested key structure, every list element/count, Python scalar type and specified scalar format.
- exact_content_match: equality of every actual SDK-returned field/value or exception observation; different account balances/prices/IDs/times still appear as exact differences.
- approved_content_match: exact comparison allowing only the explicit per-case success-field rules; the direct runner permits only identity/token/generated ID rules, not balance or price differences. If the user wants literal equality, use empty exceptions arrays. Missing fields and differing error messages/codes remain failures.
- SDK methods that return None instead of an API error envelope cannot expose that envelope; the separate placeOrderFullResponse invocation compares full data.
- A matched SDK exception is reported with pattern/content verdicts but not considered a successful parity case. Login failure blocks remaining calls. Missing evidence, inputs, unapproved writes, or the known SDK 1.5.5 root bug are BLOCKED. The runner exits nonzero for FAIL or BLOCKED. No guarantee of equal actual market/account data is made; differences are exposed rather than hidden.
- The pinned SDK 1.5.5 individual_order_details direct method ignores the configured root. The runner intentionally blocks this pair instead of using a helper or changing the SDK object, honoring the constructor-only requirement. An upstream SDK fix is needed before that method can run on both with the exact interface.

Offline self-tests use fake SDK objects. No actual API captures, broker login or real orders were executed in developing this runner.
