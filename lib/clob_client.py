"""
Wrapper around py-clob-client for executing trades on Polymarket's CLOB order book.

Handles the "sell unwanted side" step of the split+CLOB trading strategy.
Includes retry logic for Cloudflare blocks that the CLOB API sometimes returns.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any

from eth_account import Account
from py_clob_client.client import ClobClient as _ClobClient
from py_clob_client.clob_types import MarketOrderArgs, OrderType
from py_clob_client.order_builder.constants import BUY, SELL

logger = logging.getLogger(__name__)

CLOB_HOST = "https://clob.polymarket.com"

# HTTP status codes / error patterns that indicate Cloudflare blocking.
_CLOUDFLARE_INDICATORS = (403, 429, 503, 520, 521, 522, 523, 524)


class ClobClient:
    """Authenticated wrapper around the Polymarket CLOB client.

    Provides order creation, posting, order-book queries, and price lookups
    with automatic retry logic for transient Cloudflare blocks.
    """

    def __init__(
        self,
        private_key: str,
        chain_id: int = 137,
        proxy: str | None = None,
    ) -> None:
        self.private_key = private_key
        self.chain_id = chain_id
        self.proxy = proxy or os.environ.get("HTTPS_PROXY")
        self.max_retries = int(os.environ.get("CLOB_MAX_RETRIES", "5"))

        # Derive the wallet address from the private key.
        self.address = Account.from_key(private_key).address

        # Initialise the upstream py-clob-client.
        # signature_type=0 is for standard EOA wallets (MetaMask / hardware).
        self._client = _ClobClient(
            CLOB_HOST,
            key=private_key,
            chain_id=chain_id,
            signature_type=0,
            funder=self.address,
        )

        # Derive or create API credentials required for authenticated
        # endpoints (order creation/posting).
        creds = self._client.create_or_derive_api_creds()
        self._client.set_api_creds(creds)

        logger.info(
            "ClobClient initialised for %s (chain %d, max_retries=%d)",
            self.address,
            chain_id,
            self.max_retries,
        )

    # ------------------------------------------------------------------
    # Retry helper
    # ------------------------------------------------------------------

    def _retry(self, fn, *args, **kwargs) -> Any:
        """Execute *fn* with automatic retry on Cloudflare-like errors.

        Retries up to ``self.max_retries`` times with exponential back-off.
        """
        last_exc: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                return fn(*args, **kwargs)
            except Exception as exc:
                if self._is_cloudflare_error(exc):
                    wait = min(2 ** attempt, 30)
                    logger.warning(
                        "Cloudflare/transient error on attempt %d/%d: %s — "
                        "retrying in %ds",
                        attempt,
                        self.max_retries,
                        exc,
                        wait,
                    )
                    last_exc = exc
                    time.sleep(wait)
                else:
                    raise
        # All retries exhausted.
        raise RuntimeError(
            f"CLOB request failed after {self.max_retries} retries"
        ) from last_exc

    @staticmethod
    def _is_cloudflare_error(exc: Exception) -> bool:
        """Return True if *exc* looks like a Cloudflare block or transient network error."""
        msg = str(exc).lower()

        # Check for known HTTP status codes embedded in the exception message.
        for code in _CLOUDFLARE_INDICATORS:
            if str(code) in msg:
                return True

        # httpx-specific exceptions.
        try:
            import httpx

            if isinstance(exc, (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError)):
                return True
            if isinstance(exc, httpx.HTTPStatusError):
                if exc.response.status_code in _CLOUDFLARE_INDICATORS:
                    return True
        except ImportError:
            pass

        # requests-specific exceptions.
        try:
            import requests

            if isinstance(exc, (requests.ConnectionError, requests.Timeout)):
                return True
            if isinstance(exc, requests.HTTPError) and exc.response is not None:
                if exc.response.status_code in _CLOUDFLARE_INDICATORS:
                    return True
        except ImportError:
            pass

        # Generic connection-related keywords.
        if any(kw in msg for kw in ("cloudflare", "connection", "timed out", "reset by peer")):
            return True

        return False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def create_and_post_order(
        self,
        token_id: str,
        side: str,
        amount: float,
        price: float,
    ) -> dict[str, Any]:
        """Create and submit a Fill-or-Kill market order to the CLOB.

        Args:
            token_id: The conditional token ID to trade.
            side: ``"BUY"`` or ``"SELL"``.
            amount: Order size in USDC terms.
            price: Limit price (0-1).  For FOK orders this acts as a price
                   ceiling (BUY) or floor (SELL).

        Returns:
            The response dict from ``post_order``.
        """
        if side.upper() not in ("BUY", "SELL"):
            raise ValueError(f"side must be 'BUY' or 'SELL', got '{side}'")

        order_side = BUY if side.upper() == "BUY" else SELL

        logger.info(
            "Creating FOK order: token=%s side=%s amount=%.4f price=%.4f",
            token_id,
            side,
            amount,
            price,
        )

        def _do_create_and_post():
            market_args = MarketOrderArgs(
                token_id=token_id,
                amount=amount,
                side=order_side,
                price=price,
            )
            signed_order = self._client.create_market_order(market_args)
            resp = self._client.post_order(signed_order, OrderType.FOK)
            return resp

        result = self._retry(_do_create_and_post)
        logger.info("Order posted: %s", result)
        return result

    def get_order_book(self, token_id: str) -> dict[str, Any]:
        """Fetch the current order book for a conditional token.

        Returns:
            A dict with ``bids`` and ``asks`` lists.
        """
        return self._retry(self._client.get_order_book, token_id)

    def get_price(self, token_id: str, side: str = "buy") -> float | None:
        """Get the current best price for a token on the given side.

        Args:
            token_id: The conditional token ID.
            side: ``"buy"`` or ``"sell"`` (case-insensitive).

        Returns:
            The price as a float, or ``None`` if unavailable.
        """
        try:
            resp = self._retry(
                self._client.get_price, token_id, side.lower()
            )
            # The upstream client returns {"price": "0.55"} or similar.
            if isinstance(resp, dict):
                price_str = resp.get("price")
                if price_str is not None:
                    return float(price_str)
            elif isinstance(resp, (int, float)):
                return float(resp)
            elif isinstance(resp, str):
                return float(resp)
            return None
        except (ValueError, TypeError) as exc:
            logger.warning("Could not parse price for token %s: %s", token_id, exc)
            return None
        except Exception as exc:
            logger.error("Failed to get price for token %s: %s", token_id, exc)
            return None
