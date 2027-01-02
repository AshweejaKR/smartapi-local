"""Real HTTP fixtures; SDK REST calls use the unmodified SDK and real HTTP."""
from contextlib import contextmanager
import socket
import sqlite3
import threading
import time

from fastapi.testclient import TestClient
import httpx
import pandas as pd
import pytest
import requests
from unittest.mock import patch
import uvicorn

# SDK 1.5.5 discovers its public IP during import. Keep collection offline.
def _sdk_import_request(session, method, url, *args, **kwargs):
    assert method.upper() == "GET" and url == "https://api.ipify.org", "Unexpected SDK import request"
    response = requests.Response()
    response.status_code = 200
    response._content = b"127.0.0.1"
    return response

with patch.object(requests.Session, "request", _sdk_import_request):
    from SmartApi import SmartConnect

import angelone_proxy
import app as app_module
import instrument_master
import market
import offline_data
from portfolio import api_order_status


LOGIN_PATH = "/rest/auth/angelbroking/user/v1/loginByPassword"
DUMMY_LOGIN = {"clientcode": "DUMMY001", "password": "password", "totp": "123456"}


def pytest_configure(config):
    config.addinivalue_line("markers", "smoke: fast offline checks run with `pytest -m smoke`")


@contextmanager
def local_client(monkeypatch, db, *, disable_limits=False, raise_server_exceptions=True):
    monkeypatch.setattr(app_module, "DB_PATH", db)
    with TestClient(app_module.app, raise_server_exceptions=raise_server_exceptions) as client:
        if disable_limits:
            with sqlite3.connect(db) as conn:
                conn.execute("UPDATE rate_limit_config SET enabled=0")
        yield client


def sign_in(client):
    """Log DUMMY001 in over REST and return its token data."""
    response = client.post(LOGIN_PATH, headers={"X-PrivateKey": "DUMMY_API_KEY"}, json=DUMMY_LOGIN)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def auth_headers(client):
    return {"Authorization": f"Bearer {sign_in(client)['jwtToken']}"}


class Ticker:
    """Deterministic Yahoo transport, retaining the real provider/conversion code."""
    fail = False
    symbols = []

    def __init__(self, symbol):
        self.symbol = symbol

    def history(self, **kwargs):
        if self.fail:
            raise ConnectionError("Yahoo unavailable")
        self.symbols.append(self.symbol)
        return pd.DataFrame(
            {"Open": [98., 99.], "High": [101., 102.], "Low": [97., 98.],
             "Close": [99., 100.], "Volume": [200, 300]},
            index=pd.date_range("2026-09-08 10:00", periods=2, freq="min", tz=market.IST),
        )


class SDKServer:
    def __init__(self, db):
        self.db = db
        self.server = self.thread = None
        self.port = 0

    def start(self):
        listener = socket.socket()
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", self.port))
        self.port = listener.getsockname()[1]
        self.root = f"http://127.0.0.1:{self.port}"
        self.server = uvicorn.Server(uvicorn.Config(
            app_module.app, host="127.0.0.1", port=self.port, log_level="error",
        ))
        self.thread = threading.Thread(
            target=self.server.run, kwargs={"sockets": [listener]}, daemon=True,
        )
        self.thread.start()
        deadline = time.monotonic() + 10
        while not self.server.started and self.thread.is_alive() and time.monotonic() < deadline:
            time.sleep(.01)
        assert self.server.started, "Uvicorn did not start"

    def stop(self):
        if self.server:
            self.server.should_exit = True
            self.thread.join(10)
            assert not self.thread.is_alive(), "Uvicorn failed to stop"

    def restart(self):
        self.stop()
        self.start()

    def control(self, path, **body):
        """Call a /local/v1/market control as the SDK's logged-in client."""
        response = self.http.post(f"/local/v1/market/{path}", json=body,
                                  headers={"Authorization": f"Bearer {self.sdk.access_token}"})
        assert response.status_code == 200, response.text
        return response.json()["data"]

    def hijack(self, price, **values):
        self.control("hijack", exchange="NSE", symboltoken="3045", ltp=price, volume=1234, **values)

    def wait_order(self, order_id, status="FILLED", timeout=4):
        expected = api_order_status(status)
        deadline = time.monotonic() + timeout
        row = None
        while time.monotonic() < deadline:
            result = self.sdk.orderBook()
            assert result["status"], result
            row = next((r for r in result["data"] if r["orderid"] == order_id), None)
            if row and str(row["status"]).lower() == expected:
                return row
            time.sleep(.05)
        pytest.fail(f"Order {order_id} did not become {status}: {row}")


@pytest.fixture(autouse=True)
def disable_startup_banner(monkeypatch):
    monkeypatch.setenv("SMARTAPI_STARTUP_BANNER", "0")


@pytest.fixture(autouse=True)
def legacy_admin_without_pin(tmp_path, monkeypatch):
    """Existing Admin behavior tests use the explicit local opt-out."""
    path = tmp_path / "legacy.yaml"
    path.write_text("admin_pin_enabled: false\n", encoding="utf-8")
    monkeypatch.setenv("SMARTAPI_CONFIG_FILE", str(path))


@pytest.fixture(autouse=True)
def offline_sources(tmp_path, monkeypatch):
    """No test downloads the master or reaches Angel One unless it mocks that itself."""
    monkeypatch.setattr(market, "CATALOG_PATH", offline_data.write_catalog(tmp_path / "catalog.csv"))
    monkeypatch.setattr(instrument_master, "download", offline_data.download)
    monkeypatch.setattr(angelone_proxy, "send", offline_data.no_network)


@pytest.fixture
def sdk_server(tmp_path, monkeypatch):
    db = tmp_path / "sdk.db"
    monkeypatch.setattr(app_module, "DB_PATH", db)
    monkeypatch.setattr(market, "PROVIDER", market.YahooProvider(Ticker))
    monkeypatch.setattr(Ticker, "fail", False)
    monkeypatch.setattr(Ticker, "symbols", [])
    monkeypatch.chdir(tmp_path)  # SDK writes logs to its own working directory.
    for key in ("SMARTAPI_FORCE_TOKEN_EXPIRY", "SMARTAPI_ACCESS_TOKEN_TTL_SECONDS",
                "SMARTAPI_REFRESH_TOKEN_TTL_SECONDS", "SMARTAPI_MARKET_FILL_DELAY_MS",
                "SMARTAPI_ORDER_CHECK_INTERVAL_MS"):
        monkeypatch.delenv(key, raising=False)
    market.CACHE.clear()
    server = SDKServer(db)
    try:
        server.start()
        with sqlite3.connect(db) as conn:
            conn.execute("UPDATE rate_limit_config SET enabled=0")
            conn.execute("UPDATE accounts SET available_balance=100000")
        server.http = httpx.Client(base_url=server.root, timeout=5)
        server.sdk = SmartConnect(api_key="DUMMY_API_KEY", root=server.root)
        session = server.sdk.generateSession("DUMMY001", "password", "123456")
        assert session["status"], session
        server.session = session
        yield server
    finally:
        if hasattr(server, "http"):
            server.http.close()
        server.stop()
        market.CACHE.clear()
