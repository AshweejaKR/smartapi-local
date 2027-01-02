# SmartAPI Local Server — Plan

## Goal

Target: drop-in SmartAPI REST compatibility, with root and authentication/account identity as the only client configuration changes. This goal is not yet fully verified; SDK 1.5.5 individual-order-details currently needs a local-root-aware helper (see ROUTES.md). WebSocket APIs are out of scope.

## Status

| Phase | Result | Status |
|---|---|---|
| 1–12 | Server, simulation, admin, limits and faults | DONE |
| 13 | SDK regression and restart check | DONE |
| 14 | Real-versus-local parity | IN PROGRESS |
| Mapping 1 | Yahoo mapping audit of the instrument master | DONE |
| Mapping 2 | Instrument refresh, verified Yahoo catalog, settings, dummy/real login | DONE |
| Mapping 3 | REST HIJACK controls: LTP set/step/percent, candle set/list/delete | DONE |
| Admin PIN | Simple browser PIN authentication | DONE |

Mapping phases 1–3 and Admin PIN authentication are complete.

## Sources

The active YAML settings, supported modes, default values, credential handling, fallback, instrument master and Yahoo mapping are documented in [README.md](README.md#config) and [source routing](ROUTES.md#source-routing). Real broker state remains outside local SQLite. Do not use a shared dummy-client live-order proxy for parity tests.

## Instruments and market controls

See [instrument refresh and audited Yahoo catalog](README.md#instruments-and-yahoo-symbols) and [local market controls](ROUTES.md#local-market-controls) for implemented behavior and constraints. HIJACK overrides are server-wide and persisted; clearing HIJACK retains saved candles. Provider-specific simulation limitations are listed under [Simulation boundaries](README.md#simulation-boundaries).

## Maintenance fixes

Approved small reductions and separate B-1–B-5 maintenance fixes are tracked in [CODE_REDUCTION_PLAN.md](CODE_REDUCTION_PLAN.md). Full reset now waits for the current background order-check pass before clearing the cache. User deletion/full reset discard broker session references only after successful local commit. Position reset preserves realized P&L. All local GTT handlers return the existing 403 auth error if the token expires or is revoked after payload parsing. Place/modify compare free cash at paise precision, as fill already does. Tests stub the SDK import-time IP lookup; no live trading calls were made. The 2027-01-02 pass consolidates route metadata, stored candle formatting, admin forms, reservation checks and offline test helpers; measured results and conditional deferrals are in [CODE_REDUCTION_PLAN.md](CODE_REDUCTION_PLAN.md#2027-01-02-approved-loc-reduction-pass). The [follow-up pass](CODE_REDUCTION_PLAN.md#2027-01-02-follow-up-approved-loc-reduction-and-defect-fixes) deduplicates nine runtime/test patterns and adds GTT authorization and cash-boundary regressions.

## Admin PIN

Browser Admin uses `SMARTAPI_ADMIN_PIN` and a 12-hour in-memory session. The approved design and acceptance criteria are in [SMARTAPI_ADMIN_PIN_PLAN.md](SMARTAPI_ADMIN_PIN_PLAN.md).

## Phase 14

**Status: IN PROGRESS; test scaffolding added, real parity NOT VERIFIED.**

- [Offline parity suite](tests/parity/README.md): 110 starter scenarios across 36 REST routes and 38 SDK keys, exact HTTP/SDK comparisons, matrix inventory checks. Split grouped scenarios and add genuine sanitized captures and lifecycle assertions before claiming complete coverage.
- Direct SDK sequence: 54 configurable cases cover all 38 methods with shared business inputs and explicit per-account auth/generated references, separate pattern/exact/approved data verdicts, no clock gating and optional balance-category precondition. Actual live invocation requires explicit authorization; the individual-order-details root bug is BLOCKED. This is distinct from the 110-scenario capture inventory.
- Eight known regressions are strict XFAIL on the baseline. Run with --runxfail to see their failures. They include strict comparison, private-key policy (requires broker capture), master search, candle bounds, invalid-refresh redaction, GTT validation and finite fault duration.
- Stable keys, types, nested order/array structure, HTTP status/content type, return/exception behavior, messages and codes must match. Use justified path-level dynamic identity, token, ID, time and numeric value exceptions, with format/relationship assertions. Never ignore all list rows or report two unexpected failures as a success.
- Legacy smartapi_parity.py has incomplete mutation gating (including negative-order requests and LOCAL live-proxy settings), weak comparison and incomplete cleanup reconciliation. **Do not run with real credentials.** Fix the safety gate and validate offline before separate authorization for any live capture. Use existing approved redacted captures for mutating scenarios; never exercise real write routes in CI.
- Treat synthetic/nonproxied endpoints, local profile, provider search, order lifecycle and response serializer differences as open. Report missing genuine evidence as BLOCKED, not PASS.

Done only when required capture-backed HTTP/SDK/lifecycle checks pass, justified differences documented and approved, no unresolved side effects or cleanup uncertainty. Keep secrets and unredacted captures outside Git. See [CODE_REDUCTION_PLAN.md](CODE_REDUCTION_PLAN.md) for implemented and deferred simplification opportunities.

## Rules

Keep changes small. Preserve SmartAPI response behavior. Never log secrets.
