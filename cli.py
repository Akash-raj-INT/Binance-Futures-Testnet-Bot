#!/usr/bin/env python3
"""
cli.py — Command-line interface for the Binance Futures Testnet trading bot.

Usage examples:
  python cli.py place --symbol BTCUSDT --side BUY  --type MARKET --qty 0.001
  python cli.py place --symbol BTCUSDT --side SELL --type LIMIT  --qty 0.001 --price 100000
  python cli.py place --symbol BTCUSDT --side BUY  --type STOP_MARKET --qty 0.001 --stop-price 95000
  python cli.py place --symbol BTCUSDT --side SELL --type STOP       --qty 0.001 --price 94000 --stop-price 95000
  python cli.py account
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Optional

from dotenv import load_dotenv

from bot.client import BinanceAPIError, BinanceFuturesClient
from bot.logging_config import setup_logging
from bot.orders import OrderManager, normalise_response
from bot.validators import (
    ValidationError,
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_stop_price,
    validate_symbol,
)

# ── ANSI colours (gracefully disabled if not a tty) ────────────────────────────
_USE_COLOUR = sys.stdout.isatty()


def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _USE_COLOUR else text


GREEN = lambda t: _c("32", t)   # noqa: E731
RED   = lambda t: _c("31", t)   # noqa: E731
CYAN  = lambda t: _c("36", t)   # noqa: E731
BOLD  = lambda t: _c("1",  t)   # noqa: E731
DIM   = lambda t: _c("2",  t)   # noqa: E731


# ── Helpers ─────────────────────────────────────────────────────────────────────

def _print_separator(char: str = "─", width: int = 60) -> None:
    print(DIM(char * width))


def _print_order_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float],
    stop_price: Optional[float],
) -> None:
    print()
    print(BOLD("📋  Order Request Summary"))
    _print_separator()
    print(f"  Symbol     : {CYAN(symbol)}")
    print(f"  Side       : {GREEN(side) if side == 'BUY' else RED(side)}")
    print(f"  Type       : {order_type}")
    print(f"  Quantity   : {quantity}")
    if price is not None:
        print(f"  Price      : {price}")
    if stop_price is not None:
        print(f"  Stop Price : {stop_price}")
    _print_separator()


def _print_order_response(result: dict) -> None:
    print()
    print(BOLD("✅  Order Response"))
    _print_separator()
    fields = [
        ("Order ID",      "orderId"),
        ("Symbol",        "symbol"),
        ("Side",          "side"),
        ("Type",          "type"),
        ("Status",        "status"),
        ("Orig Qty",      "origQty"),
        ("Executed Qty",  "executedQty"),
        ("Avg Price",     "avgPrice"),
        ("Limit Price",   "price"),
        ("Stop Price",    "stopPrice"),
        ("Time-in-Force", "timeInForce"),
        ("Client OID",    "clientOrderId"),
    ]
    for label, key in fields:
        val = result.get(key)
        if val not in (None, "", "0", "0.00000000"):
            print(f"  {label:<15}: {val}")
    _print_separator()


def _load_credentials() -> tuple[str, str]:
    """Load API credentials from environment or .env file."""
    load_dotenv()
    api_key    = os.getenv("BINANCE_API_KEY", "").strip()
    api_secret = os.getenv("BINANCE_API_SECRET", "").strip()
    if not api_key or not api_secret:
        print(
            RED("✗  BINANCE_API_KEY and BINANCE_API_SECRET must be set.\n")
            + "   Create a .env file or export them as environment variables.\n"
            + "   See README.md for instructions."
        )
        sys.exit(1)
    return api_key, api_secret


# ── Sub-command handlers ────────────────────────────────────────────────────────

def cmd_place(args: argparse.Namespace) -> None:
    logger = args._logger  # injected below

    # ── Validate inputs ────────────────────────────────────────────────────────
    try:
        symbol     = validate_symbol(args.symbol)
        side       = validate_side(args.side)
        order_type = validate_order_type(args.type)
        quantity   = validate_quantity(str(args.qty))
        price      = validate_price(str(args.price) if args.price else None, order_type)
        stop_price = validate_stop_price(
            str(args.stop_price) if args.stop_price else None, order_type
        )
    except ValidationError as exc:
        print(RED(f"✗  Validation error: {exc}"))
        logger.error("Validation error: %s", exc)
        sys.exit(2)

    _print_order_summary(symbol, side, order_type, quantity, price, stop_price)

    # ── Connect ────────────────────────────────────────────────────────────────
    api_key, api_secret = _load_credentials()
    try:
        client = BinanceFuturesClient(api_key, api_secret)
    except (ValueError, ConnectionError, TimeoutError) as exc:
        print(RED(f"✗  Failed to connect: {exc}"))
        logger.error("Connection failed: %s", exc)
        sys.exit(1)

    manager = OrderManager(client)

    # ── Place order ────────────────────────────────────────────────────────────
    try:
        if order_type == "MARKET":
            raw = manager.place_market(symbol, side, quantity)
        elif order_type == "LIMIT":
            raw = manager.place_limit(symbol, side, quantity, price)
        elif order_type == "STOP_MARKET":
            raw = manager.place_stop_market(symbol, side, quantity, stop_price)
        elif order_type == "STOP":
            raw = manager.place_stop_limit(symbol, side, quantity, price, stop_price)
        else:
            print(RED(f"✗  Order type '{order_type}' is not yet implemented."))
            sys.exit(2)

    except BinanceAPIError as exc:
        print(RED(f"✗  Binance API error [{exc.code}]: {exc.msg}"))
        logger.error("Binance API error %d: %s", exc.code, exc.msg)
        sys.exit(1)
    except (ConnectionError, TimeoutError) as exc:
        print(RED(f"✗  Network error: {exc}"))
        logger.error("Network error: %s", exc)
        sys.exit(1)
    except Exception as exc:
        print(RED(f"✗  Unexpected error: {exc}"))
        logger.exception("Unexpected error placing order")
        sys.exit(1)

    result = normalise_response(raw)
    _print_order_response(result)

    if args.json:
        print("\nRaw JSON response:")
        print(json.dumps(raw, indent=2))

    print(GREEN(f"\n✓  Order placed successfully — ID {result['orderId']}"))
    print()


def cmd_account(args: argparse.Namespace) -> None:
    logger = args._logger

    api_key, api_secret = _load_credentials()
    try:
        client = BinanceFuturesClient(api_key, api_secret)
        account = client.get_account()
    except BinanceAPIError as exc:
        print(RED(f"✗  Binance API error [{exc.code}]: {exc.msg}"))
        logger.error("Account fetch error %d: %s", exc.code, exc.msg)
        sys.exit(1)
    except Exception as exc:
        print(RED(f"✗  Error: {exc}"))
        logger.exception("Error fetching account")
        sys.exit(1)

    print()
    print(BOLD("🏦  Account Overview"))
    _print_separator()
    assets = [a for a in account.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
    if assets:
        print(f"  {'Asset':<10} {'Wallet Balance':<20} {'Unrealised PNL'}")
        _print_separator("·")
        for a in assets:
            print(
                f"  {a['asset']:<10} {float(a['walletBalance']):<20.4f} "
                f"{float(a.get('unrealizedProfit', 0)):+.4f}"
            )
    else:
        print("  No funded assets found.")
    _print_separator()
    print()


# ── Argument parser ─────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet trading bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity (default: INFO)",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    # ── place ──────────────────────────────────────────────────────────────────
    place = sub.add_parser("place", help="Place a new order")
    place.add_argument("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")
    place.add_argument(
        "--side", required=True, choices=["BUY", "SELL"], help="Order side"
    )
    place.add_argument(
        "--type",
        required=True,
        choices=["MARKET", "LIMIT", "STOP_MARKET", "STOP"],
        dest="type",
        metavar="TYPE",
        help="Order type: MARKET | LIMIT | STOP_MARKET | STOP",
    )
    place.add_argument("--qty", required=True, type=float, help="Order quantity")
    place.add_argument(
        "--price",
        type=float,
        default=None,
        help="Limit / stop-limit price (required for LIMIT and STOP)",
    )
    place.add_argument(
        "--stop-price",
        type=float,
        dest="stop_price",
        default=None,
        help="Trigger price (required for STOP_MARKET and STOP)",
    )
    place.add_argument(
        "--json", action="store_true", help="Also print raw JSON response"
    )
    place.set_defaults(func=cmd_place)

    # ── account ────────────────────────────────────────────────────────────────
    acc = sub.add_parser("account", help="Show account balance overview")
    acc.set_defaults(func=cmd_account)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    logger = setup_logging(args.log_level)
    args._logger = logger
    logger.info("=== trading_bot session start | command=%s ===", args.command)

    args.func(args)

    logger.info("=== trading_bot session end ===")


if __name__ == "__main__":
    main()
