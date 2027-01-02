# SmartAPI Local — code reduction review

**Status: approved small reductions implemented; latest LOC pass below. Broader legacy/auth reductions remain conditional.** R-1–R-8 and D-1 from the audit summary were approved along with the separate B-1–B-5 maintenance fixes. R-9 (centralized authentication) and legacy parity runner removal remain deferred. No live broker capture or trading was performed. Do not delete features or merge distinct contracts just to reduce LOC.

## Measured baseline

The reviewed main commit has 17 top-level Python modules. Core hotspots: market.py (679 lines), admin.py (623), orders.py (511), smartapi_parity.py (486), extra_routes.py (419), app.py (347), angelone_proxy.py (310), market_controls.py (261), auth.py (233). scripts/audit_yahoo_mapping.py has 612 lines. These are current file sizes, not claimed savings. These are historical sizes before the approved work; see implementation record below.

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

1. Fix confirmed live-write gating/cleanup risk and false-PASS comparison before attempting any live parity. Legacy live safety and genuine capture gaps remain unresolved; do not run the legacy runner with real credentials.
2. Capture schema and SDK behavior for every alias; verify actual broker contract, including errors and empty vs populated data. Keep production account credentials and raw capture outside Git.
3. The narrower approved R-1–R-8 changes are implemented below. Broader CR-1/2 work was later reviewed; see the latest pass below. Require equivalent coverage before retiring the legacy runner, measure before/after nonblank LOC, and confirm no route, branch or behavior was removed.
4. Remaining CR-3 through CR-12 work is optional, only if a measured improvement exists with passing tests. Reject complexity increases, unnecessary factories/wrappers and speculative abstractions. Keep files focused; breaking a large file into many smaller files without removing duplication is not code reduction.
5. Run smoke, full offline, comparator/inventory and known regressions. Do not loosen XFAIL assertions; remove strict marker only after confirmed fix. Update README, routes and plan in same commit for any behavior change. No live orders or capture without separate approval.

## Approved implementation record

| ID | Implemented |
|---|---|
| R-1 | One proxy path/method/source map; SDK inventory and special order-details GET preserved. |
| R-2 | Existing owned-table loop includes accounts and sessions. |
| R-3/R-4 | Fill passes its row to required_funds; modify/cancel share client-scoped lookup, retaining both transactional checks. |
| R-5 | Reuse charges.money for admin fund input rounding only. |
| R-6/R-7/R-8 | Remove unused imports, reuse existing broker header builder and test auth helper. |
| D-1 | Link common configuration/market documentation instead of duplicating it. |
| B-1 | Await current checker pass before full reset; regression models an in-flight cache write. |
| B-2 | Correct reset wording; realized P&L remains preserved. |
| B-3 | Discard relevant in-memory sessions after successful delete/reset transactions; retain unrelated sessions and shared internal broker on delete. |
| B-4 | Stub SDK collection-time IP lookup only; no change to production SDK or test HTTP calls. |
| B-5 | Recheck GTT authentication before insertion; return existing 403 envelope rather than dereferencing an expired session. |

At the time of this historical pass, R-9 and removal of the legacy parity runner were not approved; the 8 strict XFAIL tests and 110/54 parity cases remain intact. No claim of actual broker parity. Phase 14 remains IN PROGRESS.

### Verified offline results

- Full suite: 259 passed, 1 skipped (optional live Yahoo), 8 strict XFAIL; no unexpected failures.
- Smoke: 67 passed; parity comparator/inventory suite: 21 passed (included in full suite).
- The two full-reset regressions passed in five independent reruns (10 passes).
- SDK validation-only: 54 cases/38 methods. Empty capture comparator: 110 BLOCKED, expected nonzero exit. Running known regressions with --runxfail gave 8 expected failures and 1 passing GTT expiry regression.

Physical Python LOC (nonblank LOC in parentheses), compared with branch ce24ec0:

| Scope | Before | After |
|---|---:|---:|
| Production (excluding legacy runner) | 4,307 (3,650) | 4,290 (3,627) |
| Legacy runner | 486 (430) | 484 (429) |
| Scripts | 661 (583) | 656 (578) |
| Tests | 3,947 (3,345) | 4,096 (3,467) |
| Total | 9,401 (8,008) | 9,526 (8,101) |

Production + legacy + scripts shrank by 24 physical lines; new regression coverage increases overall Python LOC. The original estimates were proposals, not a quota. No test was removed or weakened to meet a line target.

## 2027-01-02 approved LOC reduction pass

Reviewed base main `da18ea7b4d6d6de3f249f489deecb505c056dd04`. User approved the LOC audit and a separate branch. The following changes preserve existing REST/SDK behavior; no dependencies, schemas, test cases or SDK routes were removed.

| Audit ID | Result |
|---|---|
| L1 (CR-1) | Single neutral `route_inventory.SPECS` defines method/path, SDK keys and optional proxy source. Existing SDK/proxy mappings derive from it. Explicit local handler maps and independent inventory/policy tests retained to avoid cycles and self-referential tests. |
| L2 (CR-7) | Shared stored-candle OHLCV serialization; existing range and IST normalization stay distinct from provider candles. |
| L3 (CR-3) | Share reservation calculation and insufficient-cash validation for place/modify. Place still records a rejected order/event; modify leaves the existing order untouched. Both transactional checks and fill-specific rounding remain explicit. Added modify rejection/reservation assertions. |
| L4 (CR-6) | Shared user-form rendering and visible SQL projection. Added invalid-edit action/status assertions. |
| L8 / L9 (CR-10) | Shared isolated TestClient/limiter setup and fresh test-only order payload builder. Per-test settings, numeric/string inputs, independent assertions and process-restart/HTTP coverage retained. |
| L5 / L6 / L7 | Not applied: GTT expiry handling, distinct RMS rounding, and audit/master parser differences make a broader consolidation non-equivalent or not net-positive. |
| L10 / L11 | Legacy parity runner and centralized authorization retained. Approval of reduction does not prove equivalent coverage: unique legacy scenarios/cleanup and real broker evidence remain unresolved; moving auth guards changes expiry/middleware behavior. Do not run the legacy runner with real credentials. |
| L12 | Existing template macros retained; documentation corrected. No minification or data removal. |

### Measured LOC (physical / nonblank)

| Scope | Before | After | Net physical saved |
|---|---:|---:|---:|
| Runtime | 4,290 / 3,627 | 4,266 / 3,600 | 24 |
| Legacy runner | 485 / 429 | 485 / 429 | 0 |
| Scripts | 656 / 578 | 656 / 578 | 0 |
| Tests | 4,096 / 3,467 | 4,095 / 3,462 | 1 |
| **Total** | **9,527 / 8,101** | **9,502 / 8,069** | **25** |

Nonblank reduction: 32. Counts include all tracked Python files and new helpers. Extra regression assertions were added instead of removing test coverage to meet a LOC estimate.

### Verified offline results

- Full baseline and refactored suites: 259 passed, 1 skipped (optional live Yahoo), 8 strict XFAIL; same 268 collected node IDs.
- Smoke: 67 passed. Parity unit/inventory: 21 passed. Known regressions with `--runxfail`: 8 expected failures, 1 pass.
- Direct SDK validation-only plan: 54 cases / 38 methods. Offline empty REAL/LOCAL comparison: 110 BLOCKED (expected exit 1). No actual broker parity claim.
- Python 3.12 with available SDK 1.5.5 and local test dependencies. Package installation was unavailable for yfinance; a temporary offline-only import stand-in rejected all real Yahoo calls, while repository test-specific providers/fakes exercised the actual application, official SDK HTTP transport and isolated SQLite. Loopback HTTP did not use the environment SOCKS proxy. No test stand-in or environment files were committed; no live broker/Yahoo calls made.

## 2027-01-02 follow-up approved LOC reduction and defect fixes

Execution baseline: loc-reduction commit `9aabd0e3a5dadb99a349b04697dfbfe594ff79bd`. L1, L2, L3, L4, L8 and L9 were already on that branch and were not repeated.

| ID | Implemented result | Physical / nonblank delta |
|---|---|---:|
| L1 follow-up | Independent expected mapping of all 16 exact proxy paths, methods and sources; SDK inventory remains separately checked. | tests +9 / +9 |
| BUG-1 | GTT modify/cancel/details/list recheck session validity after payload and return 403 AG8001 instead of 500 for expiry/revocation. Create transaction guard retained. Eight new offline HTTP regressions verify no rule mutation. | runtime +8 / +8; tests +38 / +33 |
| BUG-2 | Place and modify compare remaining cash at two decimal places, matching the existing fill check. One-paise-short requests still fail; exact cash including charges succeeds. Modify excludes its own reservation and rejection leaves ledger/order unchanged. Two new offline HTTP regressions. | runtime 0 / 0; tests +66 / +56 |
| N1 | Modify returns immutable identifiers from the existing in-transaction row. | -3 / -3 |
| N3 | SQL filters HIJACK directly. | -5 / -3 |
| N4 | Use standard session guard for market routes. | -4 / -2 |
| N5 | Inline one-use broker response wrapper without altering response bytes, status or content type. | -4 / -2 |
| N6 | Use standard GTT initial guard; retain post-await checks and create transaction guard. | -4 / -2 |
| N7 | Inline single-use fault alias lookup. | -4 / -2 |
| T1 | Share second-user SDK setup, keep three identities and ownership checks, require all user creations to return 303. | -8 / -10 |
| T2 | Share SDK alias parsing; keep document and runtime inputs separate. | -7 / -9 |
| N2 | Use a module-level broker import; no fallback or exception policy change. | -3 / -1 |

Still deferred: legacy runner retirement (P1), central authentication (R-9), BUG-3 (GTT list ordering), BUG-4 (oversized JSON integers), BUG-5 (legacy cleanup). X1 (merged handler table) not applied. Legacy REAL-order and failed-login safety concerns remain; do not run the legacy runner with real credentials. No live transport calls were performed.

### Measured result (physical / nonblank)

| Scope | Current branch before | After | Physical delta |
|---|---:|---:|---:|
| Runtime | 4,266 / 3,600 | 4,247 / 3,593 | -19 |
| Tests | 4,095 / 3,462 | 4,193 / 3,541 | +98 |
| Scripts | 656 / 578 | 656 / 578 | 0 |
| Legacy runner | 485 / 429 | 485 / 429 | 0 |
| Total Python | 9,502 / 8,069 | 9,581 / 8,141 | +79 |

The nine N/T refactors independently reduce 42 physical / 34 nonblank lines. Additional auth checks, independent route oracle and defect tests add 121 physical / 106 nonblank lines. Coverage takes priority over a LOC quota. Relative to main, runtime is down 43 physical / 34 nonblank lines. No existing test IDs or strict XFAILs were removed.

### Offline validation

- Full suite: 269 passed, 1 skipped (live Yahoo), 8 strict XFAIL. Collection: all previous 268 IDs retained, 10 new regression cases, 278 total.
- BUG-1: eight new cases reproduced 500 before the fix; all eight and the existing GTT create expiry case passed after it. BUG-2: both new tests reproduced rejection of exactly sufficient cash before the fix and passed afterward.
- Smoke: 67 passed; parity inventory/comparator: 21 passed. Known regressions with --runxfail: 8 expected failures and 11 passes.
- SDK validation-only: 54 cases/38 methods; strict empty-capture comparator: PASS 0 / FAIL 0 / BLOCKED 110 (expected exit 1).
- All 17 runtime modules imported in separate processes. Historical main and final SDK/proxy route inventories identical (36 REST routes, 38 keys, 16 proxy mappings).
- Python 3.12.16; available actual SmartAPI SDK 1.5.5 and local test dependencies, offline-only yfinance import stand-in which rejects network calls, existing fake transport/SQLite isolation. Clean requirements-dev installation was blocked by unavailable package artifacts (Jinja2 in the isolated environment); no dependency or stub files committed. No real broker/Yahoo parity claimed. Clean environment/CI validation and genuine evidence remain pending.
