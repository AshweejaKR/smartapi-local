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

The active YAML file (`SMARTAPI_CONFIG_FILE`, else `default.yaml`) selects each source and the client login mode. Admin → Settings edits it atomically; changes apply on restart.

- `market_data_source`: `angelone` (default), `yahoo` or `null` (LTP `100.05`, 25 candles).
- `order_data`, `account_data`: `angelone` or `null` (local SQLite).
- `client_auth`: `dummy` (default) or `real`.
- Real broker state stays outside local SQLite.

The shipped default is market `angelone`, orders `null`, account `null`, and client authentication `dummy`.

Implemented with `client_auth: dummy`: A = all `angelone`; B = market and account `angelone`, orders `null`. Only the routes listed in [ROUTES.md](ROUTES.md#source-routing) are proxied. A shares one live broker account across dummy clients; do not use A for parity tests or expose it as a multi-user live broker proxy.

## Login modes

- `dummy`: local users (`DUMMY001` / `password` / `DUMMY_API_KEY` / `123456`). `angelone` routes use one server session from `credentials_file`.
- `real`: the client's Angel One credentials are validated with the broker; the client gets local tokens only. One in-memory broker session per local session; expired broker tokens are refreshed once, otherwise the local session ends. Real sessions end on restart.

Upstream credentials/tokens are intended to stay separate from SQLite; local dummy credentials and session tokens are stored locally. Real login uses a synthetic local profile. Remaining error/report redaction and authentication-contract gaps need regression coverage.

## Fallback

If the internal (`dummy`) broker login fails, effective market data is Yahoo for this process. The saved setting is unchanged, the reason is shown in Admin → Settings and audited, and a failed login is not retried until restart. Previously established internal sessions may re-login after refresh failure. Order and account routes selected for `angelone` return the broker-unavailable response; they never become local orders.

## Instruments

- Master: GET `https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json` once per IST calendar day at startup, cached in SQLite; failures keep the last valid cache. Admin → Instruments shows status and offers a manual refresh and lookup.
- Identity is exchange + token; the display symbol comes from the current master.
- Automatic Yahoo symbols come from `yahoo_catalog.csv` (VERIFIED audit rows, keyed by exchange + trading symbol), re-resolved to current tokens after each refresh; enabled manual mappings are also supported. Rebuild it with `scripts/build_yahoo_catalog.py`.
- The audit compares prices only for the same market date and labels other rows `STALE`/`NOT_COMPARABLE`.

## Market controls

- REST-only under `/local/v1/market`, authenticated with a local session; documented in `ROUTES.md`. Admin → Market is read-only.
- HIJACK overrides local `getLtpData`, `quote` and `getCandleData` for one exchange/token in every market source, including Angel One (hijacked tokens are never forwarded). Nothing is written to the broker, Yahoo or the instrument master.
- LTP set/step/percent keep explicit OHLC/volume; results must stay above zero. Candles are minute-precision IST rows; with HIJACK on, `getCandleData` returns saved candles in range or one synthesized candle, never provider candles. Clearing HIJACK keeps saved candles but ignores them.
- State persists in SQLite; REST changes clear the instrument cache and record audit details. Overrides are currently server-wide, and saved minute candle rows are not resampled to requested intervals. The dummy provider returns a fixed 25-row series, including possible rows outside the requested range.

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

Done only when required capture-backed HTTP/SDK/lifecycle checks pass, justified differences documented and approved, no unresolved side effects or cleanup uncertainty. Keep secrets and unredacted captures outside Git. See [CODE_REDUCTION_PLAN.md](CODE_REDUCTION_PLAN.md) for deferred simplification opportunities.

## Rules

Keep changes small. Preserve SmartAPI response behavior. Never log secrets.
