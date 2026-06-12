"""
client.py — Low-level Binance Futures REST client.

Handles:
  - HMAC-SHA256 request signing
  - Server-time synchronisation (timestamp offset)
  - Structured request/response logging
  - Retrying on transient network errors
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .logging_config import get_logger

logger = get_logger("client")

BASE_URL = "https://testnet.binancefuture.com"
_RECV_WINDOW = 5000


class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error payload."""

    def __init__(self, code: int, msg: str, status_code: int = 200):
        self.code = code
        self.msg = msg
        self.status_code = status_code
        super().__init__(f"Binance API error {code}: {msg}")


class BinanceFuturesClient:
    """Authenticated client for Binance USDT-M Futures Testnet."""

    def __init__(self, api_key: str, api_secret: str, base_url: str = BASE_URL):
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")
        self._api_key = api_key
        self._api_secret = api_secret.encode()
        self._base_url = base_url.rstrip("/")
        self._ts_offset: int = 0

        self._session = self._build_session()
        self._sync_time()

    # ------------------------------------------------------------------
    # Session helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _build_session() -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=3,
            backoff_factor=0.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST", "DELETE"],
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    # ------------------------------------------------------------------
    # Time sync
    # ------------------------------------------------------------------

    def _sync_time(self) -> None:
        """Compute offset between local clock and exchange clock."""
        try:
            local_before = int(time.time() * 1000)
            resp = self._session.get(f"{self._base_url}/fapi/v1/time", timeout=5)
            resp.raise_for_status()
            server_time: int = resp.json()["serverTime"]
            local_after = int(time.time() * 1000)
            local_time = (local_before + local_after) // 2
            self._ts_offset = server_time - local_time
            logger.debug("Time sync OK — offset %d ms", self._ts_offset)
        except Exception as exc:
            logger.warning("Time sync failed (%s); using offset=0", exc)
            self._ts_offset = 0

    def _timestamp(self) -> int:
        return int(time.time() * 1000) + self._ts_offset

    # ------------------------------------------------------------------
    # Signing
    # ------------------------------------------------------------------

    def _sign(self, params: Dict[str, Any]) -> str:
        query = urlencode(params)
        return hmac.new(self._api_secret, query.encode(), hashlib.sha256).hexdigest()

    # ------------------------------------------------------------------
    # Core request
    # ------------------------------------------------------------------

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = True,
    ) -> Any:
        url = f"{self._base_url}{path}"
        params = dict(params or {})

        if signed:
            params["timestamp"] = self._timestamp()
            params["recvWindow"] = _RECV_WINDOW
            params["signature"] = self._sign(params)

        headers = {"X-MBX-APIKEY": self._api_key}

        logger.debug("→ %s %s | params=%s", method.upper(), path, self._redact(params))

        try:
            if method.upper() in {"GET", "DELETE"}:
                response = self._session.request(
                    method, url, params=params, headers=headers, timeout=10
                )
            else:
                response = self._session.request(
                    method, url, data=params, headers=headers, timeout=10
                )
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network error reaching %s: %s", url, exc)
            raise ConnectionError(f"Cannot reach Binance testnet ({url}): {exc}") from exc
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out: %s", exc)
            raise TimeoutError(f"Request to {url} timed out.") from exc

        logger.debug("← HTTP %d | body=%s", response.status_code, response.text[:500])

        # Parse JSON
        try:
            data = response.json()
        except ValueError:
            logger.error("Non-JSON response (HTTP %d): %s", response.status_code, response.text[:200])
            response.raise_for_status()
            raise

        # Binance error envelope
        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            code = data["code"]
            msg = data.get("msg", "unknown error")
            logger.error("Binance API error %d: %s", code, msg)
            raise BinanceAPIError(code, msg, response.status_code)

        if response.status_code >= 400:
            logger.error("HTTP %d: %s", response.status_code, response.text[:200])
            response.raise_for_status()

        return data

    @staticmethod
    def _redact(params: Dict[str, Any]) -> Dict[str, Any]:
        """Remove signature from logs."""
        return {k: ("***" if k == "signature" else v) for k, v in params.items()}

    # ------------------------------------------------------------------
    # Public API surface
    # ------------------------------------------------------------------

    def get_exchange_info(self) -> Dict[str, Any]:
        return self._request("GET", "/fapi/v1/exchangeInfo", signed=False)

    def get_account(self) -> Dict[str, Any]:
        return self._request("GET", "/fapi/v2/account")

    def place_order(self, **kwargs: Any) -> Dict[str, Any]:
        """
        Place a futures order.  Accepts any kwargs supported by POST /fapi/v1/order.
        https://binance-docs.github.io/apidocs/futures/en/#new-order-trade
        """
        return self._request("POST", "/fapi/v1/order", params=kwargs)

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        return self._request("GET", "/fapi/v1/order", params={"symbol": symbol, "orderId": order_id})

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        return self._request("DELETE", "/fapi/v1/order", params={"symbol": symbol, "orderId": order_id})
