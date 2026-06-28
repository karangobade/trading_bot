"""
Input validation for trading bot CLI parameters.
All validation raises ValueError with descriptive messages on failure.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_LIMIT"}


def validate_symbol(symbol: str) -> str:
    """
    Normalise and validate a trading symbol.

    Rules:
    - Must be non-empty.
    - Converted to uppercase.
    - Must end with a recognised quote asset (USDT, BUSD, BTC, ETH, BNB).

    Returns the cleaned symbol string.
    """
    if not symbol or not symbol.strip():
        raise ValueError("Symbol must not be empty.")
    symbol = symbol.strip().upper()
    if len(symbol) < 5:
        raise ValueError(
            f"Symbol '{symbol}' looks too short. Expected something like BTCUSDT."
        )
    quote_assets = ("USDT", "BUSD", "BTC", "ETH", "BNB")
    if not any(symbol.endswith(q) for q in quote_assets):
        raise ValueError(
            f"Symbol '{symbol}' does not end with a recognised quote asset "
            f"({', '.join(quote_assets)}). Example: BTCUSDT."
        )
    return symbol


def validate_side(side: str) -> str:
    """Validate order side: must be BUY or SELL (case-insensitive)."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return side


def validate_order_type(order_type: str) -> str:
    """Validate order type: MARKET, LIMIT, or STOP_LIMIT (case-insensitive)."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return order_type


def validate_quantity(quantity: str | float) -> Decimal:
    """
    Validate and return quantity as a Decimal.
    Must be a positive, finite number.
    """
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Quantity '{quantity}' is not a valid number.")
    if qty <= 0:
        raise ValueError(f"Quantity must be greater than zero, got {qty}.")
    return qty


def validate_price(price: Optional[str | float], order_type: str) -> Optional[Decimal]:
    """
    Validate price.
    - MARKET orders: price must be None / omitted.
    - LIMIT / STOP_LIMIT orders: price must be a positive number.

    Returns the Decimal price, or None for MARKET orders.
    """
    order_type = order_type.upper()

    if order_type == "MARKET":
        if price is not None:
            raise ValueError("Price must not be specified for MARKET orders.")
        return None

    # LIMIT / STOP_LIMIT require a price
    if price is None:
        raise ValueError(
            f"Price is required for {order_type} orders. "
            "Specify it with --price."
        )
    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Price '{price}' is not a valid number.")
    if p <= 0:
        raise ValueError(f"Price must be greater than zero, got {p}.")
    return p


def validate_stop_price(
    stop_price: Optional[str | float], order_type: str
) -> Optional[Decimal]:
    """
    Validate stop price for STOP_LIMIT orders.
    Required when order_type is STOP_LIMIT, ignored otherwise.
    """
    order_type = order_type.upper()

    if order_type != "STOP_LIMIT":
        return None

    if stop_price is None:
        raise ValueError(
            "Stop price (--stop-price) is required for STOP_LIMIT orders."
        )
    try:
        sp = Decimal(str(stop_price))
    except InvalidOperation:
        raise ValueError(f"Stop price '{stop_price}' is not a valid number.")
    if sp <= 0:
        raise ValueError(f"Stop price must be greater than zero, got {sp}.")
    return sp
