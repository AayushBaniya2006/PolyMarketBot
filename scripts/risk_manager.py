"""Risk manager with Kelly criterion sizing and adaptive behavior."""

import json
import os
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
PARAMS_FILE = os.path.join(DATA_DIR, "strategy_params.json")
HISTORY_FILE = os.path.join(DATA_DIR, "trade_history.json")


@dataclass
class RiskDecision:
    should_trade: bool
    bet_size: float
    reason: str


def load_params() -> dict:
    try:
        with open(PARAMS_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_params(params: dict):
    with open(PARAMS_FILE, "w") as f:
        json.dump(params, f, indent=4)


def load_trade_history() -> list[dict]:
    try:
        with open(HISTORY_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def get_recent_win_rate(lookback: int = 20) -> float | None:
    """Calculate win rate over the last N trades. Returns None if insufficient data."""
    history = load_trade_history()
    if len(history) < 5:
        return None
    recent = history[-lookback:]
    wins = sum(1 for t in recent if t.get("result") == "WIN")
    return wins / len(recent)


def kelly_criterion(win_prob: float, yes_price: float, no_price: float, direction: str) -> float:
    """Calculate Kelly fraction for optimal bet sizing.

    For a binary market:
    - If betting YES at price p, payout = 1/p - 1 if win (you get $1 back per share costing p)
    - kelly = (p_win * b - p_loss) / b where b = net odds
    """
    if direction == "UP":
        entry_price = yes_price
    else:
        entry_price = no_price

    if entry_price <= 0 or entry_price >= 1:
        return 0.0

    # Net odds: if you buy at price p and win, you get 1/p return on capital
    # So profit per $1 wagered = (1 - entry_price) / entry_price
    b = (1 - entry_price) / entry_price
    q = 1 - win_prob

    kelly = (win_prob * b - q) / b if b > 0 else 0
    return max(kelly, 0)


def calculate_bet_size(
    capital: float,
    confidence: float,
    yes_price: float,
    no_price: float,
    direction: str,
) -> RiskDecision:
    """Determine whether to trade and how much to bet.

    Args:
        capital: Current USDC.e balance
        confidence: Signal confidence (0-100)
        yes_price: Current YES token price (0-1)
        no_price: Current NO token price (0-1)
        direction: "UP" or "DOWN"
    """
    params = load_params()

    # Hard stop: minimum capital
    stop_capital = params.get("stop_capital", 2.0)
    if capital < stop_capital:
        return RiskDecision(False, 0, f"Capital ${capital:.2f} below stop threshold ${stop_capital:.2f}")

    # Confidence threshold
    threshold = params.get("confidence_threshold", 55)
    if confidence < threshold:
        return RiskDecision(False, 0, f"Confidence {confidence:.0f}% below threshold {threshold}%")

    # Consecutive loss check
    consecutive_losses = params.get("consecutive_losses", 0)
    max_losses = params.get("max_consecutive_losses", 3)
    if consecutive_losses >= max_losses:
        pause_until = params.get("pause_until")
        if pause_until and time.time() < pause_until:
            remaining = int(pause_until - time.time())
            return RiskDecision(False, 0, f"Paused after {max_losses} losses. Resuming in {remaining}s")
        else:
            # Pause expired, reset
            params["consecutive_losses"] = 0
            params["pause_until"] = None
            save_params(params)

    # Daily loss limit
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if params.get("daily_date") != today:
        params["daily_date"] = today
        params["daily_starting_capital"] = capital
        save_params(params)

    daily_start = params.get("daily_starting_capital", capital)
    daily_loss_limit = params.get("daily_loss_limit_pct", 0.5)
    if capital < daily_start * (1 - daily_loss_limit):
        return RiskDecision(False, 0, f"Daily loss limit hit. Started ${daily_start:.2f}, now ${capital:.2f}")

    # Kelly criterion sizing
    win_prob = confidence / 100
    kelly_frac = kelly_criterion(win_prob, yes_price, no_price, direction)
    safety_factor = params.get("kelly_fraction", 0.5)  # Half-Kelly
    raw_bet = capital * kelly_frac * safety_factor

    # Adaptive sizing based on recent win rate
    win_rate = get_recent_win_rate(params.get("win_rate_lookback", 20))
    if win_rate is not None:
        low_thresh = params.get("low_winrate_threshold", 0.4)
        high_thresh = params.get("high_winrate_threshold", 0.6)
        if win_rate < low_thresh:
            raw_bet *= params.get("low_winrate_size_factor", 0.5)
        elif win_rate > high_thresh:
            raw_bet *= params.get("high_winrate_size_factor", 1.25)

    # Apply hard constraints
    min_bet = params.get("min_bet_usd", 1.0)
    max_bet = capital * params.get("max_bet_pct", 0.25)

    bet_size = max(min(raw_bet, max_bet), min_bet)

    # Final check: can we afford this bet?
    if bet_size > capital - 0.5:  # Keep $0.50 buffer for gas
        bet_size = capital - 0.5
    if bet_size < min_bet:
        return RiskDecision(False, 0, f"Calculated bet ${bet_size:.2f} below minimum ${min_bet:.2f}")

    wr_str = f" WR={win_rate:.0%}" if win_rate is not None else ""
    reason = (
        f"Kelly={kelly_frac:.3f} x {safety_factor} → ${raw_bet:.2f}, "
        f"clamped to ${bet_size:.2f} (max ${max_bet:.2f}){wr_str}"
    )

    return RiskDecision(True, round(bet_size, 2), reason)


def record_trade_result(won: bool):
    """Update consecutive loss tracking and pause timer."""
    params = load_params()
    if won:
        params["consecutive_losses"] = 0
        params["pause_until"] = None
    else:
        params["consecutive_losses"] = params.get("consecutive_losses", 0) + 1
        if params["consecutive_losses"] >= params.get("max_consecutive_losses", 3):
            pause_min = params.get("pause_minutes_after_streak", 30)
            params["pause_until"] = time.time() + pause_min * 60

    params["total_trades"] = params.get("total_trades", 0) + 1
    save_params(params)


if __name__ == "__main__":
    decision = calculate_bet_size(
        capital=10.0,
        confidence=65,
        yes_price=0.52,
        no_price=0.48,
        direction="UP",
    )
    print(f"Should trade: {decision.should_trade}")
    print(f"Bet size: ${decision.bet_size:.2f}")
    print(f"Reason: {decision.reason}")
