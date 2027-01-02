# SmartAPI Local Server

Local SmartAPI REST simulator. Most official SDK REST wrappers support this server as `root`; full broker response parity is not yet established. SDK 1.5.5 individual-order-details has a hardcoded-root limitation (see [ROUTES.md](ROUTES.md)). WebSocket APIs are outside the current scope.

## Run

```text
git clone https://github.com/AshweejaKR/smartapi-local.git
cd smartapi-local
python -m venv .venv
```

Activate: Windows `.venv\Scripts\activate`; Linux `source .venv/bin/activate`.

```text
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

EC2: use `--host 0.0.0.0`, limit port 8000 to your IP/VPN, and use HTTPS for remote Admin access.

## Admin PIN

Set `SMARTAPI_ADMIN_PIN` in the server environment before starting. `/admin` redirects to `/admin/login`; the login cookie expires after 12 hours, logout, or server restart. Without the variable, `/admin` returns a setup error while SmartAPI and `/health` keep running. `admin_pin_enabled: false` in YAML explicitly disables the Admin PIN for local use. The PIN is never saved to YAML; see [SMARTAPI_ADMIN_PIN_PLAN.md](SMARTAPI_ADMIN_PIN_PLAN.md).

## Config

`default.yaml` is used unless `SMARTAPI_CONFIG_FILE` names another YAML file. Edit it, or use **Admin → Settings**, which validates the values and saves them atomically to the active file. Restart the server to apply saved settings.

| Setting | Values | Default |
|---|---|---|
| market_data_source | `angelone` broker quotes · `yahoo` verified Yahoo symbols · `null` LTP 100.05, 25 candles | `angelone` |
| order_data | `angelone` real broker orders · `null` local SQLite orders | `null` |
| account_data | `angelone` broker RMS/margin · `null` local SQLite funds | `null` |
| client_auth | `dummy` local users · `real` Angel One credentials | `dummy` |
| credentials_file | Angel One keys used by `dummy` mode (relative to the YAML file) | `angelone_keys.env` |
| admin_pin_enabled | `true` protects browser Admin; `false` disables PIN | `true` |

Existing configuration combinations, both with `client_auth: dummy` (not safe as a shared live-order proxy):

| | market_data_source | order_data | account_data |
|---|---|---|---|
| A | angelone | angelone | angelone |
| B | angelone | null | angelone |

**Safety:** `order_data: angelone` sends real orders; dummy clients share the configured broker account. Do not use that setting in parity tests, expose shared live broker authority, or run the legacy live parity script. Use isolated test data and simulated or mocked transports.

The shipped default uses Angel One for market data and keeps orders and account data local. If the internal Angel One login fails, only market data falls back to Yahoo for that process.

### Client login

- `dummy`: clients log in with a local user. Default: client code `DUMMY001`, password `password`, API key `DUMMY_API_KEY`, TOTP `123456`. Sources set to `angelone` use one server-side broker session from `credentials_file` (`API_KEY`, `CLIENT_CODE`/`CLIENT_ID`, `PASSWORD`, `TOTP_SECRET`).
- `real`: clients log in with their own Angel One API key, client code, password and TOTP. The server validates them with Angel One and returns local tokens. Each local session keeps its own broker session in memory, used for the `angelone` routes; `order_data: null` still keeps orders local. A broker token that expires is refreshed once; if that fails, the local session ends and the client logs in again. Real sessions end when the server restarts.

The intended separation is that upstream API keys, passwords, TOTP seeds and broker tokens stay in broker-session memory rather than SQLite. Dummy credentials and local session tokens are stored locally; the admin user pages display dummy API keys and fixed TOTP values. Broker error-message and parity-report redaction still need verification; never put real credentials in reports or Git.

Real-client profile responses are currently synthesized locally (not a live broker profile), and protected routes currently validate the local bearer rather than rechecking the API key. See [Phase 14](SMARTAPI_LOCAL_SERVER_PLAN.md#phase-14) for outstanding contract checks.

### Fallback

In `dummy` mode the server logs in to Angel One once at startup. If that fails, market data switches to Yahoo for this process only: the saved setting is unchanged, Admin → Settings shows the reason, and an audit row is recorded. Order and account routes set to `angelone` return `Angel One request is unavailable` (`AB2001`, HTTP 503); they never fall back to local orders. A failed internal login is remembered until restart; an already established internal session can attempt a fresh login after broker refresh failure.

## Instruments and Yahoo symbols

The Angel One instrument master is downloaded with GET once per calendar day (IST) at startup and cached in `smartapi_local.db` (not in Git). If the download fails, the last valid cache is kept. Admin → Instruments shows the last successful refresh, source URL, row count and last failure, has a lookup, and **Refresh now** downloads it on demand.

Requests identify instruments by exchange and token; display symbols come from the current master. Yahoo market data resolves enabled symbol mappings, normally from `yahoo_catalog.csv` (VERIFIED audit rows), keyed by exchange and Angel trading symbol. Manually configured mappings are also supported. After each refresh the current token is looked up again for every catalog symbol. Other instruments (derivatives, commodities, currencies, debt, funds, unreviewed series) return `Failed to get symbol details` (`AB1018`) with Yahoo. Broker-proxied market routes rely on Angel One for supported instruments. The local `searchScrip` currently searches enabled Yahoo mappings, not the complete instrument master; this is a known parity gap. With no cached master or manual mapping for an instrument, Yahoo lookups return `AB1018`.

Rebuild the catalog after a new audit run:

```text
python scripts/audit_yahoo_mapping.py --master reports/yahoo_audit/OpenAPIScripMaster.json --full
python scripts/build_yahoo_catalog.py
```

The audit compares Yahoo and Angel One prices only when both are from the same market date; other rows are labelled `STALE` or `NOT_COMPARABLE`. It logs progress every 100 checks.

## Market controls (HIJACK)

REST-only local test controls under `/local/v1/market` set an instrument's LTP and candles. While HIJACK is on, local `getLtpData`, `quote` and `getCandleData` use it in every market source (Angel One, Yahoo, dummy); nothing is sent to the broker or Yahoo for that instrument. Endpoints, bodies and validation are in [ROUTES.md](ROUTES.md#local-market-controls); Admin → Market shows a read-only status.

```bash
R=http://127.0.0.1:8000
T=$(curl -s $R/rest/auth/angelbroking/user/v1/loginByPassword -H 'X-PrivateKey: DUMMY_API_KEY' \
  -H 'Content-Type: application/json' -d '{"clientcode":"DUMMY001","password":"password","totp":"123456"}' \
  | python -c 'import json,sys; print(json.load(sys.stdin)["data"]["jwtToken"])')
c() { curl -s "$R$1" -H "Authorization: Bearer $T" -H 'Content-Type: application/json' ${2:+-d "$2"}; echo; }
I='"exchange":"NSE","symboltoken":"3045"'
c /local/v1/market/hijack      "{$I,\"ltp\":100}"
c /local/v1/market/ltp/set     "{$I,\"ltp\":101}"
c /local/v1/market/ltp/step    "{$I,\"step\":-0.5}"
c /local/v1/market/ltp/percent "{$I,\"percent\":2}"
c /local/v1/market/candles     "{$I,\"timestamp\":\"2026-09-08T10:00\",\"open\":100,\"high\":102,\"low\":99,\"close\":101,\"volume\":500}"
c /rest/secure/angelbroking/order/v1/getLtpData "{$I,\"tradingsymbol\":\"SBIN-EQ\"}"
c /rest/secure/angelbroking/historical/v1/getCandleData "{$I,\"interval\":\"ONE_MINUTE\",\"fromdate\":\"2026-09-08 09:15\",\"todate\":\"2026-09-08 15:30\"}"
c /local/v1/market/clear       "{$I}"
```

## Simulation boundaries

The local order engine implements MARKET and LIMIT fills, not full broker stop-loss, AMO, IOC or partial-fill semantics. Locally generated OI, GTT, margin, charges, EDIS and derivatives analytics are simulator responses unless explicitly proxied by [ROUTES.md](ROUTES.md#source-routing). The dummy candle source currently returns 25 rows ending at the requested end time, which can precede the requested start. HIJACK returns saved minute rows without re-aggregation for other intervals. These limitations remain Phase 14 work. Admin position reset clears positions/holdings and used funds, preserving realized P&L, balances, fees and order/trade history. A full reset waits for the background order checker to finish its current pass before clearing the cache. Deleting a user or performing a full reset discards the corresponding local in-memory broker sessions after the SQLite transaction commits; it does not send broker logout or other upstream mutations.

## Test

```text
python -m pip install -r requirements-dev.txt
python -m pytest -m smoke -q
python -m pytest -q
python -m pytest tests/parity -q
python -m pytest tests/test_known_regressions.py --runxfail -q
```

Normal tests use mocked master, Yahoo and Angel One transports. The SDK 1.5.5 import-time public-IP request to api.ipify.org is stubbed during test collection only; SDK REST calls retain their real HTTP transport to the isolated local server. The optional Yahoo integration test needs `SMARTAPI_LIVE_YAHOO=1`. The Phase 14 suite includes offline comparator/inventory tests and eight strict XFAIL regression tests; `--runxfail` deliberately exposes the unresolved failures.

See [offline parity tests](tests/parity/README.md) for the 110-scenario starter matrix covering all 38 SDK route keys. Genuine Angel One response captures are still missing; the example comparison reports all 110 as BLOCKED. **Do not run `smartapi_parity.py` with real credentials until the live-order safety blockers are fixed.** No actual broker parity is claimed.

Direct SDK-to-SDK testing is also available through [sdk_runner.py](tests/parity/README.md#direct-sdk-to-sdk-runner-54-cases--all-38-methods): 54 configurable cases cover all 38 methods, compare returned pattern and exact content separately, and support market/off-market/available-cash scenarios without clock gating. Live mutation requires explicit opt-in and isolated LOCAL confirmation; SDK 1.5.5 individual-order-details remains blocked.

Local GTT requests recheck bearer validity after parsing the payload; expired/revoked sessions return 403 AG8001 without modifying rules. Place and modify compare free cash at two decimal places (consistent with fill), accepting exactly sufficient funds including fees. See [CODE_REDUCTION_PLAN.md](CODE_REDUCTION_PLAN.md) for implemented simplifications, measured LOC and deferred work.
