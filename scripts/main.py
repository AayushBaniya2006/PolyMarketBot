#!/usr/bin/env python3
"""Main CLI dispatcher for the BTC 5-minute Polymarket trading bot.

Usage:
    uv run python scripts/main.py analyze          # Get market signal
    uv run python scripts/main.py trade UP 1.50    # Execute trade
    uv run python scripts/main.py trade auto       # Auto-analyze and trade
    uv run python scripts/main.py positions         # Check resolved positions
    uv run python scripts/main.py journal           # Log results and learn
    uv run python scripts/main.py status            # Show wallet + stats
    uv run python scripts/main.py market            # Show current market
    uv run python scripts/main.py run               # Full autonomous cycle
    uv run python scripts/main.py wallet approve    # One-time contract approvals
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.analyzer import format_signal, get_combined_signal
from scripts.market_finder import find_active_5m_market, format_market_info
from scripts.position_tracker import (
    check_resolutions,
    format_resolution,
    format_stats,
    get_capital_balance,
    get_stats,
)
from scripts.risk_manager import calculate_bet_size
from scripts.journal import process_resolved_trades


def cmd_analyze():
    """Analyze current BTC conditions and print signal."""
    signal = get_combined_signal()
    print(format_signal(signal))
    return signal


def cmd_market():
    """Show current active 5m BTC market."""
    market = find_active_5m_market()
    if market:
        print(format_market_info(market))
    else:
        print("No active 5-minute BTC market found.")
    return market


def cmd_trade(direction: str | None = None, amount: float | None = None, dry_run: bool = False):
    """Execute a trade. If direction is 'auto', analyze first."""
    from scripts.trader import execute_trade

    # Find active market
    market = find_active_5m_market()
    if not market:
        print("ERROR: No active 5-minute BTC market found.")
        return None

    # Auto mode: analyze and decide
    if direction is None or direction.lower() == "auto":
        signal = get_combined_signal()
        print(format_signal(signal))
        direction = signal.direction

        if direction == "NEUTRAL":
            print("Signal is NEUTRAL — skipping trade.")
            return None

        # Calculate bet size from risk manager
        capital = get_capital_balance()
        yes_price = market.get("yes_price") or 0.5
        no_price = market.get("no_price") or 0.5
        risk = calculate_bet_size(capital, signal.confidence, yes_price, no_price, direction)

        if not risk.should_trade:
            print(f"Risk manager says NO: {risk.reason}")
            return None

        amount = risk.bet_size
        print(f"Risk: {risk.reason}")
    else:
        direction = direction.upper()
        if direction not in ("UP", "DOWN"):
            print(f"ERROR: Invalid direction '{direction}'. Use UP or DOWN.")
            return None
        if amount is None or amount <= 0:
            print("ERROR: Must specify a positive amount.")
            return None

    print(f"\nExecuting: {direction} ${amount:.2f} {'(DRY RUN)' if dry_run else ''}")

    result = execute_trade(
        direction=direction,
        bet_amount=amount,
        market=market,
        dry_run=dry_run,
    )

    if result.get("success"):
        print(f"Trade executed! Entry: {result.get('entry_price', '?')}")
        print(f"  TX: {result.get('tx_hash', 'N/A')}")
    else:
        print(f"Trade failed: {result.get('error', 'unknown')}")

    return result


def cmd_positions():
    """Check for resolved positions and display stats."""
    resolved = check_resolutions()
    if resolved:
        print(f"Resolved {len(resolved)} position(s):")
        for r in resolved:
            print(format_resolution(r))
    else:
        print("No positions resolved.")

    print()
    stats = get_stats()
    print(format_stats(stats))
    return resolved


def cmd_journal():
    """Log resolved trades and run strategy review if due."""
    resolved = check_resolutions()
    if resolved:
        summary = process_resolved_trades(resolved)
        print(f"Journaled {len(resolved)} trade(s):")
        print(summary)
    else:
        print("No new trades to journal.")


def cmd_status():
    """Show wallet balance and trading stats."""
    try:
        from lib.wallet_manager import WalletManager
        wm = WalletManager()
        print(f"Wallet: {wm.get_address()}")
        print(f"  POL:    {wm.get_pol_balance():.4f}")
        print(f"  USDC.e: ${wm.get_usdc_balance():.2f}")

        approvals = wm.check_approvals()
        all_ok = approvals.get("all_approved", False)
        print(f"  Approvals: {'All set' if all_ok else 'MISSING'}")
    except Exception as e:
        print(f"Wallet error: {e}")
        print(f"  Effective capital (from history): ${get_capital_balance():.2f}")

    print()
    stats = get_stats()
    print(format_stats(stats))


def cmd_wallet_approve():
    """Run one-time contract approvals."""
    from lib.wallet_manager import WalletManager
    wm = WalletManager()
    print(f"Wallet: {wm.get_address()}")
    print("Sending 6 approval transactions...")
    hashes = wm.approve_contracts()
    for i, h in enumerate(hashes, 1):
        print(f"  {i}. {h}")
    print("All approvals complete!")


def cmd_run(dry_run: bool = False):
    """Full autonomous trading cycle: analyze → trade → check positions → journal."""
    print("=" * 50)
    print("BTC 5-Min Trading Cycle")
    print("=" * 50)

    # Step 1: Check for resolved positions first
    print("\n--- Checking Positions ---")
    resolved = check_resolutions()
    if resolved:
        summary = process_resolved_trades(resolved)
        print(f"Resolved {len(resolved)} position(s):")
        print(summary)
    else:
        print("No positions resolved.")

    # Step 2: Find active market
    print("\n--- Finding Market ---")
    market = find_active_5m_market()
    if not market:
        print("No active 5-minute BTC market. Cycle complete.")
        return

    print(format_market_info(market))

    # Step 3: Analyze and trade
    print("\n--- Analyzing ---")
    result = cmd_trade(direction="auto", dry_run=dry_run)

    # Step 4: Print final stats
    print("\n--- Stats ---")
    stats = get_stats()
    print(format_stats(stats))

    # Build Telegram summary
    capital = stats["capital"]
    if capital < 2.0:
        print("\n*** ALERT: Capital below $2.00! Trading paused. ***")

    return result


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    command = sys.argv[1].lower()
    dry_run = "--dry-run" in sys.argv

    if command == "analyze":
        cmd_analyze()
    elif command == "market":
        cmd_market()
    elif command == "trade":
        direction = sys.argv[2] if len(sys.argv) > 2 else "auto"
        amount = float(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] != "--dry-run" else None
        cmd_trade(direction=direction, amount=amount, dry_run=dry_run)
    elif command == "positions":
        cmd_positions()
    elif command == "journal":
        cmd_journal()
    elif command == "status":
        cmd_status()
    elif command == "wallet" and len(sys.argv) > 2 and sys.argv[2] == "approve":
        cmd_wallet_approve()
    elif command == "run":
        cmd_run(dry_run=dry_run)
    else:
        print(f"Unknown command: {command}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
