"""
Trade execution module using the split + CLOB strategy.

Strategy:
  1. Split USDC.e into YES + NO conditional tokens via the CTF contract.
  2. Sell the unwanted side on Polymarket's CLOB order book.
  3. Hold the wanted side until market resolution.

This yields a position at an effective price equal to
  (bet_amount - sell_proceeds) / shares.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from typing import Any

# Allow running as both package and direct invocation.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.wallet_manager import WalletManager
from lib.clob_client import ClobClient
from lib.contracts import (
    USDC_ADDRESS,
    USDC_DECIMALS,
    CTF_ADDRESS,
)
from scripts.position_tracker import add_position

logger = logging.getLogger(__name__)

# Zero bytes32 — used as the parentCollectionId for top-level splits.
PARENT_COLLECTION_ID = b"\x00" * 32


# ---------------------------------------------------------------------------
# Core trade execution
# ---------------------------------------------------------------------------

def execute_trade(
    direction: str,
    bet_amount: float,
    market: dict[str, Any],
    dry_run: bool = False,
    skip_sell: bool = False,
    signal_confidence: float = 0.0,
    ta_details: dict | None = None,
    sentiment_details: dict | None = None,
) -> dict[str, Any]:
    """Execute a split+CLOB trade on a Polymarket binary market.

    Args:
        direction: ``"UP"`` or ``"DOWN"`` — the side the bot wants to hold.
        bet_amount: Amount of USDC.e to convert into conditional tokens.
        market: Dict returned by ``scripts.market_finder.find_active_5m_market()``.
            Expected keys: slug, condition_id, yes_token_id, no_token_id,
            yes_price, no_price, start_time, end_time.
        dry_run: If True, simulate the trade without executing on-chain.
        skip_sell: If True, skip the CLOB sell step (keep both tokens).
        signal_confidence: Confidence score from the analyzer (0-100).
        ta_details: Technical analysis details dict.
        sentiment_details: Sentiment analysis details dict.

    Returns:
        A result dict with keys: success, direction, bet_amount, entry_price,
        shares, tx_hash, sell_order_id, skip_sell.
    """
    ta_details = ta_details or {}
    sentiment_details = sentiment_details or {}

    # ----- 1. Determine which token to hold and which to sell -----
    if direction.upper() == "UP":
        hold_token_id = market["yes_token_id"]
        sell_token_id = market["no_token_id"]
        hold_side = "YES"
        sell_side = "SELL"
        hold_price = market.get("yes_price") or 0.5
        sell_price = market.get("no_price") or 0.5
    elif direction.upper() == "DOWN":
        hold_token_id = market["no_token_id"]
        sell_token_id = market["yes_token_id"]
        hold_side = "NO"
        sell_side = "SELL"
        hold_price = market.get("no_price") or 0.5
        sell_price = market.get("yes_price") or 0.5
    else:
        return {
            "success": False,
            "direction": direction,
            "bet_amount": bet_amount,
            "error": f"Invalid direction '{direction}'. Must be 'UP' or 'DOWN'.",
        }

    # Number of shares produced by splitting: each USDC.e produces 1 YES + 1 NO.
    shares = bet_amount  # 1:1 split ratio in USDC.e terms

    logger.info(
        "Trade plan: direction=%s hold=%s(%s) sell=%s amount=%.2f USDC.e",
        direction,
        hold_side,
        hold_token_id,
        sell_token_id,
        bet_amount,
    )

    # ----- 2. Dry-run simulation -----
    if dry_run:
        # Estimate effective entry price assuming sell at current market price.
        sell_proceeds = shares * sell_price
        net_cost = bet_amount - sell_proceeds
        entry_price = net_cost / shares if shares > 0 else hold_price

        logger.info(
            "[DRY RUN] Would split %.2f USDC.e, sell %s at ~%.4f, "
            "effective entry ~%.4f",
            bet_amount,
            sell_token_id,
            sell_price,
            entry_price,
        )
        return {
            "success": True,
            "dry_run": True,
            "direction": direction,
            "bet_amount": bet_amount,
            "entry_price": round(entry_price, 6),
            "shares": shares,
            "hold_token_id": hold_token_id,
            "sell_token_id": sell_token_id,
            "tx_hash": None,
            "sell_order_id": None,
            "skip_sell": False,
        }

    # ----- 3. Initialise wallet -----
    wallet = WalletManager()
    logger.info("Wallet: %s", wallet.get_address())

    # ----- 4. Check USDC.e balance -----
    usdc_balance = wallet.get_usdc_balance()
    if usdc_balance < bet_amount:
        return {
            "success": False,
            "direction": direction,
            "bet_amount": bet_amount,
            "error": (
                f"Insufficient USDC.e balance: have ${usdc_balance:.2f}, "
                f"need ${bet_amount:.2f}"
            ),
        }

    # ----- 5. Split Phase -----
    # Convert bet_amount USDC.e into YES + NO conditional tokens via the CTF
    # contract's splitPosition function.
    amount_raw = int(bet_amount * (10 ** USDC_DECIMALS))
    condition_id = market["condition_id"]

    # Ensure condition_id is bytes32.
    if isinstance(condition_id, str):
        if condition_id.startswith("0x"):
            condition_id_bytes = bytes.fromhex(condition_id[2:])
        else:
            condition_id_bytes = bytes.fromhex(condition_id)
    else:
        condition_id_bytes = condition_id

    logger.info(
        "Splitting %d raw USDC.e (%.2f) via CTF splitPosition...",
        amount_raw,
        bet_amount,
    )

    from web3 import Web3

    try:
        tx_hash = wallet._send_tx(
            wallet.ctf.functions.splitPosition(
                Web3.to_checksum_address(USDC_ADDRESS),   # collateralToken
                PARENT_COLLECTION_ID,                      # parentCollectionId
                condition_id_bytes,                        # conditionId
                [1, 2],                                    # partition (YES=1, NO=2)
                amount_raw,                                # amount
            )
        )
        logger.info("Split TX confirmed: %s", tx_hash)
    except Exception as exc:
        logger.error("Split transaction failed: %s", exc)
        return {
            "success": False,
            "direction": direction,
            "bet_amount": bet_amount,
            "error": f"Split transaction failed: {exc}",
            "tx_hash": None,
            "sell_order_id": None,
        }

    # ----- 6. Sell Phase -----
    sell_order_id = None
    sell_proceeds = 0.0

    if skip_sell:
        logger.info("--skip-sell mode: keeping both YES and NO tokens.")
    else:
        try:
            clob = ClobClient(
                private_key=wallet.private_key,
                chain_id=wallet.w3.eth.chain_id,
            )

            # Get current market price for the token we want to sell.
            current_sell_price = clob.get_price(sell_token_id, side="buy")
            if current_sell_price is None or current_sell_price <= 0:
                current_sell_price = sell_price  # Fall back to market dict price.

            logger.info(
                "Selling %s tokens: amount=%.4f price=%.4f",
                sell_token_id,
                shares,
                current_sell_price,
            )

            order_result = clob.create_and_post_order(
                token_id=sell_token_id,
                side="SELL",
                amount=shares,
                price=current_sell_price,
            )

            sell_order_id = order_result.get("orderID") or order_result.get("id")
            sell_proceeds = shares * current_sell_price
            logger.info(
                "Sell order placed: id=%s proceeds=~%.4f",
                sell_order_id,
                sell_proceeds,
            )

        except Exception as exc:
            logger.error(
                "CLOB sell failed (Cloudflare / network): %s — keeping both tokens.",
                exc,
            )
            skip_sell = True

    # ----- 7. Calculate effective entry price -----
    # Cost basis = USDC.e spent - proceeds from selling the unwanted side.
    net_cost = bet_amount - sell_proceeds
    entry_price = net_cost / shares if shares > 0 else hold_price

    logger.info(
        "Trade complete: direction=%s entry=%.6f shares=%.4f net_cost=%.4f",
        direction,
        entry_price,
        shares,
        net_cost,
    )

    # ----- 8. Record position -----
    try:
        add_position(
            market_slug=market["slug"],
            condition_id=market["condition_id"],
            token_id=hold_token_id,
            direction=direction,
            bet_amount=bet_amount,
            entry_price=round(entry_price, 6),
            shares=shares,
            signal_confidence=signal_confidence,
            ta_details=ta_details,
            sentiment_details=sentiment_details,
            end_time=market["end_time"],
        )
        logger.info("Position recorded for market %s", market["slug"])
    except Exception as exc:
        logger.error("Failed to record position: %s", exc)

    # ----- 9. Return result -----
    return {
        "success": True,
        "dry_run": False,
        "direction": direction,
        "bet_amount": bet_amount,
        "entry_price": round(entry_price, 6),
        "shares": shares,
        "hold_token_id": hold_token_id,
        "sell_token_id": sell_token_id,
        "tx_hash": tx_hash,
        "sell_order_id": sell_order_id,
        "skip_sell": skip_sell,
    }


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Execute a split+CLOB trade on Polymarket."
    )
    parser.add_argument(
        "direction",
        choices=["UP", "DOWN"],
        help="Direction to bet on.",
    )
    parser.add_argument(
        "amount",
        type=float,
        help="Bet amount in USDC.e.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Simulate the trade without executing on-chain.",
    )
    parser.add_argument(
        "--skip-sell",
        action="store_true",
        default=False,
        help="Skip the CLOB sell step (keep both YES and NO tokens).",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # Find the active market.
    from scripts.market_finder import find_active_5m_market, format_market_info

    logger.info("Looking for active 5-minute BTC market...")
    market = find_active_5m_market()

    if market is None:
        logger.error("No active 5-minute BTC market found. Cannot trade.")
        sys.exit(1)

    print()
    print(format_market_info(market))
    print()

    result = execute_trade(
        direction=args.direction,
        bet_amount=args.amount,
        market=market,
        dry_run=args.dry_run,
        skip_sell=args.skip_sell,
    )

    if result["success"]:
        print("Trade executed successfully!")
        print(f"  Direction:    {result['direction']}")
        print(f"  Bet amount:   ${result['bet_amount']:.2f}")
        print(f"  Entry price:  {result['entry_price']:.6f}")
        print(f"  Shares:       {result['shares']:.4f}")
        print(f"  TX hash:      {result.get('tx_hash', 'N/A')}")
        print(f"  Sell order:   {result.get('sell_order_id', 'N/A')}")
        if result.get("skip_sell"):
            print("  NOTE: CLOB sell was skipped — holding both tokens.")
        if result.get("dry_run"):
            print("  (DRY RUN — no on-chain transactions)")
    else:
        print(f"Trade FAILED: {result.get('error', 'unknown error')}")
        sys.exit(1)


if __name__ == "__main__":
    main()
