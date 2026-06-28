#!/usr/bin/env python3
"""
cli.py – Command-line entry point for the Binance Futures Trading Bot.

Usage examples
--------------
# Market BUY
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Limit SELL
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 100000

# Stop-Limit BUY (bonus order type)
python cli.py --symbol BTCUSDT --side BUY --type STOP_LIMIT \
              --quantity 0.001 --price 95000 --stop-price 96000

Credentials
-----------
Set BINANCE_API_KEY and BINANCE_API_SECRET as environment variables,
or pass them via --api-key / --api-secret flags.
"""

from __future__ import annotations

import argparse
import os
import sys
import textwrap
from decimal import Decimal
from typing import Dict, Any

import requests
from dotenv import load_dotenv
import os

load_dotenv()

from bot.logging_config import setup_logging

setup_logging()

import logging

from bot.client import BinanceClient, BinanceAPIError
from bot.orders import place_market_order, place_limit_order, place_stop_limit_order
from bot.validators import (
    validate_symbol,
    validate_side,
    validate_order_type,
    validate_quantity,
    validate_price,
    validate_stop_price,
)

logger = logging.getLogger(__name__)


def _supports_colour() -> bool:
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


def _c(text: str, code: str) -> str:
    """Wrap text in an ANSI escape sequence if the terminal supports it."""
    if _supports_colour():
        return f"\033[{code}m{text}\033[0m"
    return text


GREEN  = lambda t: _c(t, "32")
RED    = lambda t: _c(t, "31")
YELLOW = lambda t: _c(t, "33")
BOLD   = lambda t: _c(t, "1")
CYAN   = lambda t: _c(t, "36")



SEPARATOR = "─" * 60


def print_separator() -> None:
    print(CYAN(SEPARATOR))


def print_request_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Decimal | None,
    stop_price: Decimal | None,
) -> None:
    """Print a formatted summary of the order that is about to be sent."""
    print()
    print_separator()
    print(BOLD("  ORDER REQUEST SUMMARY"))
    print_separator()
    print(f"  Symbol      : {BOLD(symbol)}")
    print(f"  Side        : {GREEN(side) if side == 'BUY' else RED(side)}")
    print(f"  Order Type  : {BOLD(order_type)}")
    print(f"  Quantity    : {quantity}")
    if price is not None:
        print(f"  Price       : {price}")
    if stop_price is not None:
        print(f"  Stop Price  : {stop_price}")
    print_separator()
    print()


def print_order_response(result: Dict[str, Any]) -> None:
    """Print the normalised order response in a readable format."""
    print_separator()
    print(BOLD("  ORDER RESPONSE"))
    print_separator()
    fields = [
        ("Order ID",       "orderId"),
        ("Symbol",         "symbol"),
        ("Side",           "side"),
        ("Type",           "type"),
        ("Status",         "status"),
        ("Orig Qty",       "origQty"),
        ("Executed Qty",   "executedQty"),
        ("Avg Price",      "avgPrice"),
        ("Limit Price",    "price"),
        ("Stop Price",     "stopPrice"),
        ("Time in Force",  "timeInForce"),
        ("Client Order ID","clientOrderId"),
    ]
    for label, key in fields:
        value = result.get(key)
        if value is not None and value != "":
            # Colour status
            if key == "status":
                value_str = GREEN(value) if value in ("FILLED", "NEW") else YELLOW(value)
            elif key == "side":
                value_str = GREEN(value) if value == "BUY" else RED(value)
            else:
                value_str = str(value)
            print(f"  {label:<18}: {value_str}")
    print_separator()
    print()


def print_success(order_type: str) -> None:
    print(GREEN(f"  ✔  {order_type} order placed successfully!"))
    print()


def print_failure(message: str) -> None:
    print(RED(f"  ✘  Order failed: {message}"))
    print()


 

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent(
            """\
            Binance Futures Testnet – Trading Bot
            ─────────────────────────────────────
            Place MARKET, LIMIT, or STOP_LIMIT orders via the CLI.
            """
        ),
        epilog=textwrap.dedent(
              """\
    Examples:
      python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

      python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 100000
    """
        ),
    )

    # -- Credentials --
    cred_group = parser.add_argument_group("credentials (env vars preferred)")
    cred_group.add_argument(
        "--api-key",
        default=os.getenv("BINANCE_API_KEY", ""),
        metavar="KEY",
        help="Binance API key (default: $BINANCE_API_KEY).",
    )
    cred_group.add_argument(
        "--api-secret",
        default=os.getenv("BINANCE_API_SECRET", ""),
        metavar="SECRET",
        help="Binance API secret (default: $BINANCE_API_SECRET).",
    )

    # -- Order parameters --
    order_group = parser.add_argument_group("order parameters")
    order_group.add_argument("--symbol",     required=True, help="E.g. BTCUSDT")
    order_group.add_argument("--side",       required=True, help="BUY or SELL")
    order_group.add_argument(
        "--type",
        dest="order_type",
        required=True,
        help="MARKET, LIMIT, or STOP_LIMIT",
    )
    order_group.add_argument("--quantity",   required=True, help="Order quantity")
    order_group.add_argument(
        "--price",
        default=None,
        help="Limit price (required for LIMIT and STOP_LIMIT).",
    )
    order_group.add_argument(
        "--stop-price",
        dest="stop_price",
        default=None,
        help="Trigger price (required for STOP_LIMIT).",
    )
    order_group.add_argument(
        "--tif",
        default="GTC",
        metavar="TIME_IN_FORCE",
        help="Time-in-force for LIMIT / STOP_LIMIT: GTC (default), IOC, FOK.",
    )

    # -- Misc --
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Console log verbosity (default: INFO).",
    )

    return parser

 

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # Re-apply logging with user-chosen level
    setup_logging(args.log_level)

    # --- Validate credentials  
    if not args.api_key or not args.api_secret:
        parser.error(
            "API credentials are required.\n"
            "Set BINANCE_API_KEY and BINANCE_API_SECRET environment variables, "
            "or pass --api-key / --api-secret."
        )

    # --- Validate inputs  
    try:
        symbol     = validate_symbol(args.symbol)
        side       = validate_side(args.side)
        order_type = validate_order_type(args.order_type)
        quantity   = validate_quantity(args.quantity)
        price      = validate_price(args.price, order_type)
        stop_price = validate_stop_price(args.stop_price, order_type)
    except ValueError as exc:
        logger.error("Input validation failed: %s", exc)
        print(RED(f"\n  ✘  Validation error: {exc}\n"))
        sys.exit(1)

    # --- Print request summary  
    print_request_summary(symbol, side, order_type, quantity, price, stop_price)
    logger.info(
        "Validated input | symbol=%s side=%s type=%s qty=%s price=%s stop=%s",
        symbol, side, order_type, quantity, price, stop_price,
    )

    # --- Build client and place order  
    try:
        client = BinanceClient(api_key=args.api_key, api_secret=args.api_secret)

        if order_type == "MARKET":
            result = place_market_order(client, symbol, side, quantity)

        elif order_type == "LIMIT":
            result = place_limit_order(
                client, symbol, side, quantity, price, time_in_force=args.tif
            )

        else:  # STOP_LIMIT
            result = place_stop_limit_order(
                client, symbol, side, quantity, price, stop_price, time_in_force=args.tif
            )

    except BinanceAPIError as exc:
        logger.error("Binance API error | code=%s msg=%s", exc.code, exc.message)
        print_failure(f"[Binance {exc.code}] {exc.message}")
        sys.exit(2)

    except requests.exceptions.Timeout:
        logger.error("Request timed out.")
        print_failure("The request timed out. Check your network connection.")
        sys.exit(3)

    except requests.exceptions.ConnectionError as exc:
        logger.error("Connection error: %s", exc)
        print_failure(f"Could not connect to Binance Testnet: {exc}")
        sys.exit(3)

    except requests.exceptions.RequestException as exc:
        logger.error("Unexpected network error: %s", exc)
        print_failure(f"Network error: {exc}")
        sys.exit(3)

    # --- Print response and success message  
    print_order_response(result)
    print_success(order_type)
    logger.info("Order workflow complete | orderId=%s", result.get("orderId"))


if __name__ == "__main__":
    main()
