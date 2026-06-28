"""
Order placement logic for Binance Futures Testnet.

This module sits between the CLI layer and the raw API client.
It translates validated user inputs into the exact parameter
dictionaries expected by the Binance Futures REST API and
returns a clean, normalised result dict for the CLI to display.
"""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any, Dict, Optional

from .client import BinanceClient, BinanceAPIError

logger = logging.getLogger(__name__)




def _build_result(raw: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract the fields we care about from Binance's order response.
    Returns a clean dict that the CLI prints to the user.
    """
    return {
        "orderId":     raw.get("orderId"),
        "symbol":      raw.get("symbol"),
        "side":        raw.get("side"),
        "type":        raw.get("type"),
        "origQty":     raw.get("origQty"),
        "executedQty": raw.get("executedQty"),
        "avgPrice":    raw.get("avgPrice"),
        "price":       raw.get("price"),
        "stopPrice":   raw.get("stopPrice"),
        "status":      raw.get("status"),
        "timeInForce": raw.get("timeInForce"),
        "clientOrderId": raw.get("clientOrderId"),
    }




def place_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: Decimal,
) -> Dict[str, Any]:
    """
    Place a MARKET order.

    Args:
        client:   Authenticated BinanceClient instance.
        symbol:   Trading pair, e.g. 'BTCUSDT'.
        side:     'BUY' or 'SELL'.
        quantity: Order quantity (positive Decimal).

    Returns:
        Normalised order result dict.

    Raises:
        BinanceAPIError: On Binance-level failures.
        requests.RequestException: On network failures.
    """
    params = {
        "symbol":   symbol,
        "side":     side,
        "type":     "MARKET",
        "quantity": str(quantity),
    }
    logger.info(
        "Market order request | symbol=%s side=%s qty=%s",
        symbol, side, quantity,
    )
    raw = client.place_order(**params)
    result = _build_result(raw)
    logger.info("Market order placed | orderId=%s status=%s", result["orderId"], result["status"])
    return result


def place_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: Decimal,
    price: Decimal,
    time_in_force: str = "GTC",
) -> Dict[str, Any]:
    """
    Place a LIMIT order.

    Args:
        client:        Authenticated BinanceClient instance.
        symbol:        Trading pair, e.g. 'BTCUSDT'.
        side:          'BUY' or 'SELL'.
        quantity:      Order quantity.
        price:         Limit price.
        time_in_force: GTC (default), IOC, or FOK.

    Returns:
        Normalised order result dict.
    """
    params = {
        "symbol":      symbol,
        "side":        side,
        "type":        "LIMIT",
        "quantity":    str(quantity),
        "price":       str(price),
        "timeInForce": time_in_force,
    }
    logger.info(
        "Limit order request | symbol=%s side=%s qty=%s price=%s tif=%s",
        symbol, side, quantity, price, time_in_force,
    )
    raw = client.place_order(**params)
    result = _build_result(raw)
    logger.info("Limit order placed | orderId=%s status=%s", result["orderId"], result["status"])
    return result


def place_stop_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: Decimal,
    price: Decimal,
    stop_price: Decimal,
    time_in_force: str = "GTC",
) -> Dict[str, Any]:
    """
    Place a STOP / Stop-Limit order (bonus order type).

    Binance Futures uses type=STOP for stop-limit.
    The order triggers when the market reaches stopPrice, then
    executes as a limit order at price.

    Args:
        client:        Authenticated BinanceClient instance.
        symbol:        Trading pair.
        side:          'BUY' or 'SELL'.
        quantity:      Order quantity.
        price:         Limit price (executes at this price after trigger).
        stop_price:    Trigger price.
        time_in_force: GTC (default), IOC, or FOK.

    Returns:
        Normalised order result dict.
    """
    params = {
        "symbol":      symbol,
        "side":        side,
        "type":        "STOP",       # Binance Futures uses STOP (not STOP_LIMIT)
        "quantity":    str(quantity),
        "price":       str(price),
        "stopPrice":   str(stop_price),
        "timeInForce": time_in_force,
    }
    logger.info(
        "Stop-Limit order request | symbol=%s side=%s qty=%s price=%s stopPrice=%s",
        symbol, side, quantity, price, stop_price,
    )
    raw = client.place_order(**params)
    result = _build_result(raw)
    logger.info(
        "Stop-Limit order placed | orderId=%s status=%s",
        result["orderId"], result["status"],
    )
    return result
