# SmartAPI Local — code reduction review

**Status: proposal only.** No application refactor is made on `smartapi-parity-tests`. First preserve behavior with capture-backed tests and fix live-write safety. Do not delete features or merge distinct contracts just to reduce LOC.

## Measured baseline

The reviewed main commit has 17 top-level Python modules. Core hotspots: market.py (679 lines), admin.py (623), orders.py (511), smartapi_parity.py (486), extra_routes.py (419), app.py (347), angelone_proxy.py (310), market_controls.py (261), auth.py (233). scripts/audit_yahoo_mapping.py has 612 lines. These are current file sizes, not claimed savings. No production LOC reduction has been implemented.

## Candidate reductions

| ID | Where | Proposal | Safety / acceptance |
|---|---|---|---|
| CR-1 | app.py SDK_ROUTES, CORE_HANDLERS, MARKET_PROXY_PATHS, ORDER_PROXY_PATHS, ACCOUNT_PROXY_PATHS; angelone_proxy.py ROUTES; tests/test_sdk_routes.py SDK_METHODS | One explicit route descriptor table with HTTP method, SDK keys, handler and allowed source; derive sets and proxy method lookup. Keep external SDK inventory check independent, not derived from the same source. | High priority after safety gate. All 36 routes/38 keys preserved; unknown routes fail closed; order detail path expansion covered. |
| CR-2 | smartapi_parity.py and tests/parity/strict_contract.py | Replace repeated snapshots/report logic and legacy shape/norm/diff with small fixture-driven case loop and one strict comparator. Remove legacy live mutation code only after replacement approved. | High priority. Lower complexity and fix P0/P1 simultaneously. No silent skipping, no actual write transport by default. Do not duplicate comparison logic. |
| CR-3 | orders.py place_order/modify_order and fill_order | Share narrowly scoped validation, price resolution and reservation calculation where semantics match. Keep transactional recheck and rejection/event differences explicit. | Verify unchanged results for invalid/funds/holdings/modify/cancel/fill, races, and all business invariants. Avoid generic service/factory. |
| CR-4 | extra_routes.py GTT create/modify/cancel/details/list | Reuse one ownership lookup and one validated rule transition helper. Keep SDK-specific scalar vs envelope return logic separate. | GTT state and ownership verified; no change until captured contract and validation decisions. |
| CR-5 | auth.py, market.py, orders.py, extra_routes.py, portfolio.py | Repeated active_session plus identical auth error envelopes; use one small helper only if it reduces actual code without changing auth and middleware behavior. | Do not hide special refresh/login errors or add decorators/factories just to shorten handlers. |
| CR-6 | admin.py CRUD/session invalidation and reset paths; common.delete_client | Reuse small existing client/session cleanup primitives; explicitly release real session registry for delete/reset when approved. Consolidate reset table operations only where semantics match. | No accidental deletion of historical data, funds or charges; transactional rollback and preservation tests. |
| CR-7 | market.py market controls, cache and provider views | Separate or reuse focused shared instrument identity validation and OHLC/candle conversion, only if it reduces duplicate formatting. | Preserve provider-specific state, HIJACK priority, requested intervals and types; avoid new provider framework. |
| CR-8 | scripts/audit_yahoo_mapping.py vs instrument_master.py; catalog builder | Reuse validated instrument field parsing and common public master URL where behavior is equivalent. Keep audit-only network/retry rules separate from server. | Verify audit checkpoint and catalog format. No unsupported mapping promotion; retain stand-alone script workflow. |
| CR-9 | templates/admin.html, components.html, monitor.html, audit.html, account.html, rate_limits.html | Existing shared table macros already remove much duplication. Use existing macro for simple read-only tables only; leave forms and special fields explicit. | Low priority; no UI feature loss. Verify escaping, pagination, forms and mount paths. |
| CR-10 | tests: repeated TestClient setup, auth, order payload, database seed; conftest.py | Reuse existing offline fixtures, common payload builders, and parametrized positive/negative cases. Keep independent expected fixtures; avoid self-referential tests. | Separate captured REAL oracle from local implementation; preserve regression visibility, no reduction of independent assertions. |
| CR-11 | README.md, ROUTES.md, SMARTAPI_LOCAL_SERVER_PLAN.md | Route inventory and parity test operating procedure each have one canonical document; link rather than copy examples into every plan. Separate implemented vs planned status. | Maintain user's requested documentation consistency; no loss of route information. |
| CR-12 | charges.py, common.py, portfolio.py | Review duplicated financial formatting only after exact broker response serializers are established. Keep Decimal arithmetic and internal P&L fields; do not merge numeric and string wire fields blindly. | Low priority; financial invariants and full nested contract tests must pass. |

## Execution order and guardrails

1. Fix confirmed live-write gating/cleanup risk and false-PASS comparison before attempting any live parity. Current branch only installs offline comparator, regression tests and documentation.
2. Capture schema and SDK behavior for every alias; verify actual broker contract, including errors and empty vs populated data. Keep production account credentials and raw capture outside Git.
3. Implement CR-1/2 first only after approval. Each candidate gets its own small commit, before/after nonblank LOC measured; do not invent savings. Confirm no route, branch or behavior was removed.
4. CR-3 through CR-12 are optional, only if a measured improvement exists with passing tests. Reject complexity increases, unnecessary factories/wrappers and speculative abstractions. Keep files focused; breaking a large file into many smaller files without removing duplication is not code reduction.
5. Run smoke, full offline, comparator/inventory and known regressions. Do not loosen XFAIL assertions; remove strict marker only after confirmed fix. Update README, routes and plan in same commit for any behavior change. No live orders or capture without separate approval.

**Proposed vs implemented:** No code reduction applied. No claim of actual broker parity. Phase 14 remains IN PROGRESS.
