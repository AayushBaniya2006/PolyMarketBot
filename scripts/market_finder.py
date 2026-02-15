"""
Finds the current, next, and previous 5-minute BTC prediction markets
on Polymarket and returns structured market info.

Slug format: btc-updown-5m-{epoch_timestamp}
  where epoch_timestamp is the start of the 5-minute window, aligned to
  multiples of 300 seconds.
"""

from __future__ import annotations

import logging
import sys
import time
from datetime import datetime, timezone
from typing import Any

# Allow running as both `python -m scripts.market_finder` (package mode)
# and `python scripts/market_finder.py` (direct invocation).
try:
    from lib.gamma_client import GammaClient
except ImportError:
    import os

    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from lib.gamma_client import GammaClient

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
WINDOW_SECONDS = 300  # 5 minutes
SLUG_PREFIX = "btc-updown-5m-"


# ---------------------------------------------------------------------------
# Slug generators
# ---------------------------------------------------------------------------

def _window_start(offset: int = 0) -> int:
    """Return the epoch timestamp for the 5-min window with *offset* steps.

    offset=0  -> current window start
    offset=1  -> next window start
    offset=-1 -> previous window start
    """
    now = int(time.time())
    base = (now // WINDOW_SECONDS) * WINDOW_SECONDS
    return base + offset * WINDOW_SECONDS


def get_current_5m_slug() -> str:
    """Slug for the 5-minute window that is currently in progress."""
    return f"{SLUG_PREFIX}{_window_start(0)}"


def get_next_5m_slug() -> str:
    """Slug for the upcoming 5-minute window (next tradeable period)."""
    return f"{SLUG_PREFIX}{_window_start(1)}"


def get_previous_5m_slug() -> str:
    """Slug for the most recently closed 5-minute window."""
    return f"{SLUG_PREFIX}{_window_start(-1)}"


# ---------------------------------------------------------------------------
# Market lookup
# ---------------------------------------------------------------------------

def _extract_tokens(market: dict[str, Any]) -> dict[str, str | None]:
    """Pull YES and NO token IDs out of a Gamma market response."""
    yes_token: str | None = None
    no_token: str | None = None

    tokens = market.get("tokens", [])
    for tok in tokens:
        outcome = tok.get("outcome", "").upper()
        if outcome == "YES":
            yes_token = tok.get("token_id")
        elif outcome == "NO":
            no_token = tok.get("token_id")

    return {"yes": yes_token, "no": no_token}


def find_active_5m_market() -> dict[str, Any] | None:
    """Look up the current or next 5-minute BTC market on Polymarket.

    Strategy: try the *next* slug first (that is the tradeable window
    where orders can still be placed), then fall back to the current slug.

    Returns a dict with:
        slug, condition_id, yes_token_id, no_token_id,
        yes_price, no_price, start_time, end_time, volume
    or None if no matching market is found.
    """
    slugs_to_try = [get_next_5m_slug(), get_current_5m_slug()]

    client = GammaClient()
    try:
        for slug in slugs_to_try:
            logger.info("Trying slug: %s", slug)
            try:
                market = client.get_market_by_slug(slug)
            except Exception:
                logger.exception("Error fetching market for slug %s", slug)
                continue

            if market is None:
                logger.debug("No market found for slug %s", slug)
                continue

            # Extract token IDs
            tokens = _extract_tokens(market)
            yes_token_id = tokens["yes"]
            no_token_id = tokens["no"]

            # Fetch prices (use YES token if available)
            yes_price: float | None = None
            no_price: float | None = None
            if yes_token_id:
                try:
                    prices = client.get_market_prices(yes_token_id)
                    yes_price = prices.get("yes")
                    no_price = prices.get("no")
                except Exception:
                    logger.exception(
                        "Error fetching prices for token %s", yes_token_id
                    )

            # Derive window timestamps from the slug
            try:
                ts_str = slug.replace(SLUG_PREFIX, "")
                start_ts = int(ts_str)
            except (ValueError, TypeError):
                start_ts = _window_start(0)
            end_ts = start_ts + WINDOW_SECONDS

            return {
                "slug": slug,
                "condition_id": market.get("conditionId"),
                "yes_token_id": yes_token_id,
                "no_token_id": no_token_id,
                "yes_price": yes_price,
                "no_price": no_price,
                "start_time": start_ts,
                "end_time": end_ts,
                "volume": market.get("volume"),
            }

        logger.warning("No active 5-minute BTC market found.")
        return None
    finally:
        client.close()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_market_time_remaining() -> int:
    """Seconds remaining until the current 5-minute window closes."""
    now = int(time.time())
    window_end = ((now // WINDOW_SECONDS) + 1) * WINDOW_SECONDS
    return max(0, window_end - now)


def format_market_info(market: dict[str, Any]) -> str:
    """Human-readable summary of a 5-minute BTC market (for Telegram)."""
    slug = market.get("slug", "unknown")

    start_ts = market.get("start_time", 0)
    end_ts = market.get("end_time", 0)
    start_utc = datetime.fromtimestamp(start_ts, tz=timezone.utc).strftime(
        "%H:%M:%S UTC"
    )
    end_utc = datetime.fromtimestamp(end_ts, tz=timezone.utc).strftime(
        "%H:%M:%S UTC"
    )

    yes_price = market.get("yes_price")
    no_price = market.get("no_price")
    yes_str = f"${yes_price:.2f}" if yes_price is not None else "N/A"
    no_str = f"${no_price:.2f}" if no_price is not None else "N/A"

    volume = market.get("volume")
    vol_str = f"${float(volume):,.2f}" if volume is not None else "N/A"

    remaining = get_market_time_remaining()
    mins, secs = divmod(remaining, 60)

    lines = [
        f"BTC 5-Min Market",
        f"  Slug:       {slug}",
        f"  Window:     {start_utc} -> {end_utc}",
        f"  YES price:  {yes_str}",
        f"  NO  price:  {no_str}",
        f"  Volume:     {vol_str}",
        f"  Remaining:  {mins}m {secs}s",
        f"  Condition:  {market.get('condition_id', 'N/A')}",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    print("=" * 60)
    print("Polymarket BTC 5-Minute Market Finder")
    print("=" * 60)
    print()

    print(f"Current slug:  {get_current_5m_slug()}")
    print(f"Next slug:     {get_next_5m_slug()}")
    print(f"Previous slug: {get_previous_5m_slug()}")
    print(f"Time remaining in current window: {get_market_time_remaining()}s")
    print()

    market = find_active_5m_market()
    if market:
        print(format_market_info(market))
    else:
        print("No active 5-minute BTC market found on Polymarket.")
