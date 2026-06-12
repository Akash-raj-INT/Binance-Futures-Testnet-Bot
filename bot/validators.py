"""
validators.py — Input validation for CLI arguments and order parameters.
"""

from __future__ import annotations

import re
from typing import Optional

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET", "STOP"}

# Binance symbol pattern: uppercase letters only
_SYMBOL_RE = re.compile(r"^[A-Z]{3,20}$")


class ValidationError(ValueError):
    """Raised when user input fails validation."""


def validate_symbol(symbol: str) -> str:
    s = symbol.strip().upper()
    if not _SYMBOL_RE.match(s):
        raise ValidationError(
            f"Invalid symbol '{symbol}'. Expected uppercase letters, e.g. BTCUSDT."
        )
    return s


def validate_side(side: str) -> str:
    s = side.strip().upper()
    if s not in VALID_SIDES:
        raise ValidationError(
            f"Invalid side '{side}'. Choose from: {', '.join(sorted(VALID_SIDES))}."
        )
    return s


def validate_order_type(order_type: str) -> str:
    t = order_type.strip().upper()
    if t not in VALID_ORDER_TYPES:
        raise ValidationError(
            f"Invalid order type '{order_type}'. "
            f"Choose from: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return t


def validate_quantity(quantity: str) -> float:
    try:
        q = float(quantity)
    except (TypeError, ValueError):
        raise ValidationError(f"Invalid quantity '{quantity}'. Must be a positive number.")
    if q <= 0:
        raise ValidationError(f"Quantity must be > 0, got {q}.")
    return q


def validate_price(price: Optional[str], order_type: str) -> Optional[float]:
    if order_type in {"LIMIT", "STOP"}:
        if price is None:
            raise ValidationError(f"--price is required for {order_type} orders.")
        try:
            p = float(price)
        except (TypeError, ValueError):
            raise ValidationError(f"Invalid price '{price}'. Must be a positive number.")
        if p <= 0:
            raise ValidationError(f"Price must be > 0, got {p}.")
        return p
    if price is not None:
        # Warn but don't block — price is silently ignored for MARKET
        pass
    return None


def validate_stop_price(stop_price: Optional[str], order_type: str) -> Optional[float]:
    if order_type in {"STOP_MARKET", "STOP"}:
        if stop_price is None:
            raise ValidationError(f"--stop-price is required for {order_type} orders.")
        try:
            sp = float(stop_price)
        except (TypeError, ValueError):
            raise ValidationError(f"Invalid stop price '{stop_price}'. Must be a positive number.")
        if sp <= 0:
            raise ValidationError(f"Stop price must be > 0, got {sp}.")
        return sp
    return None
