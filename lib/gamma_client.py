"""
Client for Polymarket's Gamma API (market metadata & discovery)
and the CLOB API (order book prices).

Gamma API docs: https://docs.polymarket.com/#gamma-markets-api
CLOB API docs:  https://docs.polymarket.com/#clob-api
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

GAMMA_BASE_URL = "https://gamma-api.polymarket.com"
CLOB_BASE_URL = "https://clob.polymarket.com"

# Default timeout for all HTTP requests (seconds).
REQUEST_TIMEOUT = 15.0


class GammaClient:
    """Thin wrapper around Polymarket Gamma + CLOB REST endpoints."""

    def __init__(
        self,
        gamma_base_url: str = GAMMA_BASE_URL,
        clob_base_url: str = CLOB_BASE_URL,
        timeout: float = REQUEST_TIMEOUT,
    ) -> None:
        self.gamma_base_url = gamma_base_url.rstrip("/")
        self.clob_base_url = clob_base_url.rstrip("/")
        self._client = httpx.Client(timeout=timeout)

    # ------------------------------------------------------------------
    # Gamma endpoints
    # ------------------------------------------------------------------

    def get_market_by_slug(self, slug: str) -> dict[str, Any] | None:
        """Fetch a single market by its URL slug.

        Endpoint: GET /markets?slug={slug}
        Returns the first matching market dict, or None if not found.
        """
        try:
            resp = self._client.get(
                f"{self.gamma_base_url}/markets",
                params={"slug": slug},
            )
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, list) and len(data) > 0:
                return data[0]
            return None
        except httpx.HTTPStatusError as exc:
            logger.warning(
                "Gamma API HTTP error fetching market slug=%s: %s", slug, exc
            )
            return None
        except httpx.RequestError as exc:
            logger.error(
                "Gamma API request error fetching market slug=%s: %s", slug, exc
            )
            return None

    def get_event_by_slug(self, slug: str) -> dict[str, Any] | None:
        """Fetch an event by its URL slug.

        Endpoint: GET /events?slug={slug}
        Returns the first matching event dict, or None if not found.
        """
        try:
            resp = self._client.get(
                f"{self.gamma_base_url}/events",
                params={"slug": slug},
            )
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, list) and len(data) > 0:
                return data[0]
            return None
        except httpx.HTTPStatusError as exc:
            logger.warning(
                "Gamma API HTTP error fetching event slug=%s: %s", slug, exc
            )
            return None
        except httpx.RequestError as exc:
            logger.error(
                "Gamma API request error fetching event slug=%s: %s", slug, exc
            )
            return None

    def get_market_by_id(self, market_id: str) -> dict[str, Any] | None:
        """Fetch a market by its condition ID.

        Endpoint: GET /markets?condition_id={market_id}
        Returns the first matching market dict, or None if not found.
        """
        try:
            resp = self._client.get(
                f"{self.gamma_base_url}/markets",
                params={"condition_id": market_id},
            )
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, list) and len(data) > 0:
                return data[0]
            return None
        except httpx.HTTPStatusError as exc:
            logger.warning(
                "Gamma API HTTP error fetching market id=%s: %s", market_id, exc
            )
            return None
        except httpx.RequestError as exc:
            logger.error(
                "Gamma API request error fetching market id=%s: %s", market_id, exc
            )
            return None

    def get_active_markets(
        self, tag: str | None = None, limit: int = 10
    ) -> list[dict[str, Any]]:
        """Fetch active (open) markets, optionally filtered by tag.

        Endpoint: GET /markets?active=true[&tag={tag}][&limit={limit}]
        Returns a (possibly empty) list of market dicts.
        """
        params: dict[str, Any] = {
            "active": "true",
            "closed": "false",
            "limit": limit,
        }
        if tag is not None:
            params["tag"] = tag

        try:
            resp = self._client.get(
                f"{self.gamma_base_url}/markets",
                params=params,
            )
            resp.raise_for_status()
            data = resp.json()
            return data if isinstance(data, list) else []
        except httpx.HTTPStatusError as exc:
            logger.warning(
                "Gamma API HTTP error fetching active markets: %s", exc
            )
            return []
        except httpx.RequestError as exc:
            logger.error(
                "Gamma API request error fetching active markets: %s", exc
            )
            return []

    # ------------------------------------------------------------------
    # CLOB endpoint
    # ------------------------------------------------------------------

    def get_market_prices(self, token_id: str) -> dict[str, float | None]:
        """Get current YES/NO prices for a conditional token.

        Calls the CLOB endpoint:
            GET https://clob.polymarket.com/price?token_id={token_id}&side=buy

        Returns a dict with keys ``"yes"`` and ``"no"`` (each a float or
        None if unavailable).
        """
        result: dict[str, float | None] = {"yes": None, "no": None}

        try:
            resp = self._client.get(
                f"{self.clob_base_url}/price",
                params={"token_id": token_id, "side": "buy"},
            )
            resp.raise_for_status()
            data = resp.json()

            # The CLOB /price endpoint returns {"price": "0.55"} for the
            # requested token side.  YES price is the buy price; NO price
            # is its complement (1 - YES).
            price_str = data.get("price")
            if price_str is not None:
                yes_price = float(price_str)
                result["yes"] = round(yes_price, 4)
                result["no"] = round(1.0 - yes_price, 4)

        except httpx.HTTPStatusError as exc:
            logger.warning(
                "CLOB API HTTP error fetching price for token=%s: %s",
                token_id,
                exc,
            )
        except httpx.RequestError as exc:
            logger.error(
                "CLOB API request error fetching price for token=%s: %s",
                token_id,
                exc,
            )
        except (ValueError, TypeError) as exc:
            logger.warning("Could not parse price response: %s", exc)

        return result

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def close(self) -> None:
        """Close the underlying HTTP client."""
        self._client.close()

    def __enter__(self) -> GammaClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
