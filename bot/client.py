"""
Binance Futures Testnet REST client.

Handles HMAC-SHA256 request signing, HTTP communication,
and structured error propagation.  All raw API calls live
here; higher-level order logic lives in orders.py.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
import urllib.parse
from typing import Any, Dict, Optional

import requests

logger = logging.getLogger(__name__)

 
BASE_URL = "https://testnet.binancefuture.com"

 
REQUEST_TIMEOUT = 10


class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error payload."""

    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message}")


class BinanceClient:
    """
    Thin wrapper around the Binance Futures Testnet REST API.

    Responsibilities:
    - Sign requests with HMAC-SHA256.
    - Add the required headers.
    - Log every outgoing request and incoming response at DEBUG level.
    - Raise BinanceAPIError for Binance-level errors.
    - Let network / timeout exceptions propagate as requests.RequestException.
    """

    def __init__(self, api_key: str, api_secret: str) -> None:
        if not api_key or not api_secret:
            raise ValueError("Both api_key and api_secret must be non-empty strings.")
        self._api_key = api_key
        self._api_secret = api_secret.encode()  # bytes for hmac
        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )

  
    def _timestamp_ms(self) -> int:
        """Return current UTC time in milliseconds."""
        return int(time.time() * 1000)

    def _sign(self, params: Dict[str, Any]) -> str:
        """Return HMAC-SHA256 hex digest of the URL-encoded parameter string."""
        query = urllib.parse.urlencode(params)
        return hmac.new(self._api_secret, query.encode(), hashlib.sha256).hexdigest()

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Dict[str, Any]:
        """
        Execute an HTTP request.

        Args:
            method:   HTTP verb ('GET', 'POST', 'DELETE').
            endpoint: API path, e.g. '/fapi/v1/order'.
            params:   Query / body parameters.
            signed:   If True, append timestamp + signature before sending.

        Returns:
            Parsed JSON response as a dict.

        Raises:
            BinanceAPIError: When the response JSON contains an error code.
            requests.RequestException: On network / timeout errors.
        """
        params = params or {}

        if signed:
            params["timestamp"] = self._timestamp_ms()
            params["signature"] = self._sign(params)

        url = BASE_URL + endpoint
        logger.debug("→ %s %s | params: %s", method, url, params)

        try:
            if method.upper() in ("GET", "DELETE"):
                response = self._session.request(
                    method, url, params=params, timeout=REQUEST_TIMEOUT
                )
            else:
                response = self._session.request(
                    method, url, data=params, timeout=REQUEST_TIMEOUT
                )
        except requests.exceptions.Timeout:
            logger.error("Request timed out: %s %s", method, url)
            raise
        except requests.exceptions.ConnectionError as exc:
            logger.error("Connection error: %s", exc)
            raise

        logger.debug(
            "← %s %s | status=%s | body=%s",
            method,
            url,
            response.status_code,
            response.text[:500],   
        )

        try:
            data = response.json()
        except ValueError:
            response.raise_for_status()
            raise

        # Binance signals errors via a top-level 'code' key (always negative)
        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            raise BinanceAPIError(data["code"], data.get("msg", "Unknown error"))

        return data

 

    def get_exchange_info(self) -> Dict[str, Any]:
        """Fetch exchange info (symbols, lot sizes, price filters, etc.)."""
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_account(self) -> Dict[str, Any]:
        """Fetch account information (balances, positions)."""
        return self._request("GET", "/fapi/v2/account", signed=True)

    def place_order(self, **order_params: Any) -> Dict[str, Any]:
        """
        Place a new futures order.

        Keyword arguments are passed directly to POST /fapi/v1/order.
        Required by Binance: symbol, side, type, quantity.
        Additional: price, timeInForce, stopPrice, etc.
        """
        logger.info(
            "Placing order | symbol=%s side=%s type=%s qty=%s price=%s",
            order_params.get("symbol"),
            order_params.get("side"),
            order_params.get("type"),
            order_params.get("quantity"),
            order_params.get("price", "N/A"),
        )
        return self._request("POST", "/fapi/v1/order", params=order_params, signed=True)

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Query a single order by orderId."""
        return self._request(
            "GET",
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order."""
        return self._request(
            "DELETE",
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )
