"""
orders.py — Order construction and placement logic.

Sits between the CLI and the raw client: builds the correct parameter dict
for each order type, calls the client, and returns a normalised result dict.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from .client import BinanceFuturesClient
from .logging_config import get_logger

logger = get_logger("orders")


def _fmt(value: Any, decimals: int = 8) -> str:
    """Format a numeric value to fixed decimal places, stripping trailing zeros."""
    try:
        return f"{float(value):.{decimals}f}".rstrip("0").rstrip(".")
    except (TypeError, ValueError):
        return str(value)


class OrderManager:
    """High-level order operations over a BinanceFuturesClient."""

    def __init__(self, client: BinanceFuturesClient):
        self._client = client

    # ------------------------------------------------------------------
    # Public methods
    # ------------------------------------------------------------------

    def place_market(self, symbol: str, side: str, quantity: float) -> Dict[str, Any]:
        """Place a MARKET order."""
        params = dict(symbol=symbol, side=side, type="MARKET", quantity=quantity)
        logger.info(
            "Placing MARKET order | symbol=%s side=%s qty=%s",
            symbol, side, _fmt(quantity),
        )
        return self._submit(params)

    def place_limit(
        self, symbol: str, side: str, quantity: float, price: float
    ) -> Dict[str, Any]:
        """Place a LIMIT GTC order."""
        params = dict(
            symbol=symbol,
            side=side,
            type="LIMIT",
            quantity=quantity,
            price=price,
            timeInForce="GTC",
        )
        logger.info(
            "Placing LIMIT order | symbol=%s side=%s qty=%s price=%s",
            symbol, side, _fmt(quantity), _fmt(price),
        )
        return self._submit(params)

    def place_stop_market(
        self, symbol: str, side: str, quantity: float, stop_price: float
    ) -> Dict[str, Any]:
        """Place a STOP_MARKET order (bonus order type)."""
        params = dict(
            symbol=symbol,
            side=side,
            type="STOP_MARKET",
            quantity=quantity,
            stopPrice=stop_price,
        )
        logger.info(
            "Placing STOP_MARKET order | symbol=%s side=%s qty=%s stopPrice=%s",
            symbol, side, _fmt(quantity), _fmt(stop_price),
        )
        return self._submit(params)

    def place_stop_limit(
        self,
        symbol: str,
        side: str,
        quantity: float,
        price: float,
        stop_price: float,
    ) -> Dict[str, Any]:
        """Place a STOP (stop-limit) order (bonus order type)."""
        params = dict(
            symbol=symbol,
            side=side,
            type="STOP",
            quantity=quantity,
            price=price,
            stopPrice=stop_price,
            timeInForce="GTC",
        )
        logger.info(
            "Placing STOP_LIMIT order | symbol=%s side=%s qty=%s price=%s stopPrice=%s",
            symbol, side, _fmt(quantity), _fmt(price), _fmt(stop_price),
        )
        return self._submit(params)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _submit(self, params: Dict[str, Any]) -> Dict[str, Any]:
        logger.debug("Order params: %s", params)
        response = self._client.place_order(**params)
        logger.info(
            "Order accepted | orderId=%s status=%s executedQty=%s avgPrice=%s",
            response.get("orderId"),
            response.get("status"),
            response.get("executedQty", "N/A"),
            response.get("avgPrice", "N/A"),
        )
        return response


def normalise_response(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Extract the fields we care about for display purposes."""
    return {
        "orderId": raw.get("orderId"),
        "symbol": raw.get("symbol"),
        "side": raw.get("side"),
        "type": raw.get("type"),
        "status": raw.get("status"),
        "origQty": raw.get("origQty"),
        "executedQty": raw.get("executedQty"),
        "avgPrice": raw.get("avgPrice"),
        "price": raw.get("price"),
        "stopPrice": raw.get("stopPrice"),
        "timeInForce": raw.get("timeInForce"),
        "updateTime": raw.get("updateTime"),
        "clientOrderId": raw.get("clientOrderId"),
    }
