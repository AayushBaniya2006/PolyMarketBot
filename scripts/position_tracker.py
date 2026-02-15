"""Position tracker — manages open positions and resolves outcomes."""

import json
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
POSITIONS_FILE = os.path.join(DATA_DIR, "positions.json")
HISTORY_FILE = os.path.join(DATA_DIR, "trade_history.json")


def load_positions() -> list[dict]:
    try:
        with open(POSITIONS_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_positions(positions: list[dict]):
    with open(POSITIONS_FILE, "w") as f:
        json.dump(positions, f, indent=2)


def load_history() -> list[dict]:
    try:
        with open(HISTORY_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_history(history: list[dict]):
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)


def add_position(
    market_slug: str,
    condition_id: str,
    token_id: str,
    direction: str,
    bet_amount: float,
    entry_price: float,
    shares: float,
    signal_confidence: float,
    ta_details: dict,
    sentiment_details: dict,
    end_time: int,
):
    """Record a new open position."""
    positions = load_positions()
    position = {
        "id": len(positions) + len(load_history()) + 1,
        "market_slug": market_slug,
        "condition_id": condition_id,
        "token_id": token_id,
        "direction": direction,
        "bet_amount": bet_amount,
        "entry_price": entry_price,
        "shares": shares,
        "signal_confidence": signal_confidence,
        "ta_details": ta_details,
        "sentiment_details": sentiment_details,
        "opened_at": datetime.now(timezone.utc).isoformat(),
        "end_time": end_time,
        "status": "open",
    }
    positions.append(position)
    save_positions(positions)
    return position


def check_resolutions() -> list[dict]:
    """Check all open positions for resolution. Returns list of newly resolved positions."""
    from lib.gamma_client import GammaClient

    positions = load_positions()
    history = load_history()
    resolved = []
    still_open = []

    gamma = GammaClient()
    now = time.time()

    for pos in positions:
        # Market should be resolved after end_time + small buffer
        if now < pos["end_time"] + 30:
            still_open.append(pos)
            continue

        # Check resolution via Gamma API
        try:
            market = gamma.get_market_by_slug(pos["market_slug"])
            if not market:
                # Try by condition ID
                market = gamma.get_market_by_id(pos["condition_id"])

            if market and market.get("closed"):
                # Determine if we won
                winning_outcome = market.get("outcome", "").upper()
                # Polymarket resolves to the winning outcome
                # If market question is "BTC Up?" and resolves YES, UP won
                won = (
                    (pos["direction"] == "UP" and winning_outcome in ("YES", "UP"))
                    or (pos["direction"] == "DOWN" and winning_outcome in ("NO", "DOWN"))
                )

                pnl = pos["shares"] - pos["bet_amount"] if won else -pos["bet_amount"]

                pos["status"] = "resolved"
                pos["result"] = "WIN" if won else "LOSS"
                pos["pnl"] = round(pnl, 4)
                pos["winning_outcome"] = winning_outcome
                pos["resolved_at"] = datetime.now(timezone.utc).isoformat()

                history.append(pos)
                resolved.append(pos)
            else:
                # Not yet resolved
                still_open.append(pos)
        except Exception as e:
            # Keep position open if we can't check
            pos["last_check_error"] = str(e)
            still_open.append(pos)

    save_positions(still_open)
    save_history(history)

    return resolved


def get_capital_balance() -> float:
    """Calculate current effective capital from trade history."""
    history = load_history()
    positions = load_positions()

    # Start with initial capital ($10), add all P&L, subtract open bets
    initial = 10.0
    total_pnl = sum(t.get("pnl", 0) for t in history)
    open_bets = sum(p.get("bet_amount", 0) for p in positions)

    return round(initial + total_pnl - open_bets, 4)


def get_stats() -> dict:
    """Get trading statistics."""
    history = load_history()
    positions = load_positions()

    if not history:
        return {
            "total_trades": 0,
            "wins": 0,
            "losses": 0,
            "win_rate": 0,
            "total_pnl": 0,
            "capital": get_capital_balance(),
            "open_positions": len(positions),
        }

    wins = sum(1 for t in history if t.get("result") == "WIN")
    losses = len(history) - wins
    total_pnl = sum(t.get("pnl", 0) for t in history)

    return {
        "total_trades": len(history),
        "wins": wins,
        "losses": losses,
        "win_rate": round(wins / len(history) * 100, 1),
        "total_pnl": round(total_pnl, 4),
        "capital": get_capital_balance(),
        "open_positions": len(positions),
        "avg_pnl": round(total_pnl / len(history), 4),
    }


def format_stats(stats: dict) -> str:
    """Format stats for display/Telegram."""
    lines = [
        f"Trading Stats:",
        f"  Trades: {stats['total_trades']} ({stats['wins']}W / {stats['losses']}L)",
        f"  Win Rate: {stats['win_rate']:.1f}%",
        f"  Total P&L: ${stats['total_pnl']:+.2f}",
        f"  Capital: ${stats['capital']:.2f}",
        f"  Open: {stats['open_positions']}",
    ]
    if stats.get("avg_pnl") is not None:
        lines.append(f"  Avg P&L: ${stats['avg_pnl']:+.4f}")
    return "\n".join(lines)


def format_resolution(pos: dict) -> str:
    """Format a resolved position for Telegram notification."""
    emoji = "+" if pos["result"] == "WIN" else ""
    return (
        f"{'WIN' if pos['result'] == 'WIN' else 'LOSS'}: {pos['direction']} on {pos['market_slug']}\n"
        f"  Bet: ${pos['bet_amount']:.2f} | P&L: ${pos['pnl']:{emoji}.2f}\n"
        f"  Confidence was {pos['signal_confidence']:.0f}%"
    )


if __name__ == "__main__":
    print("Checking position resolutions...")
    resolved = check_resolutions()
    if resolved:
        for r in resolved:
            print(format_resolution(r))
    else:
        print("No positions resolved.")

    print()
    stats = get_stats()
    print(format_stats(stats))
