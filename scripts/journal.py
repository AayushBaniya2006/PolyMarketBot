"""Trade journal and self-learning system.

Logs every trade to daily markdown files and periodically reviews
strategy performance via LLM to update adaptive parameters.
"""

import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
MEMORY_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "memory")
MEMORY_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "MEMORY.md")
HISTORY_FILE = os.path.join(DATA_DIR, "trade_history.json")
PARAMS_FILE = os.path.join(DATA_DIR, "strategy_params.json")

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def load_trade_history() -> list[dict]:
    try:
        with open(HISTORY_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def load_params() -> dict:
    try:
        with open(PARAMS_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_params(params: dict):
    with open(PARAMS_FILE, "w") as f:
        json.dump(params, f, indent=4)


def log_trade(trade: dict):
    """Append a trade entry to today's daily journal."""
    os.makedirs(MEMORY_DIR, exist_ok=True)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    filepath = os.path.join(MEMORY_DIR, f"{today}.md")

    now = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
    trade_num = trade.get("id", "?")
    direction = trade.get("direction", "?")
    confidence = trade.get("signal_confidence", 0)
    bet = trade.get("bet_amount", 0)
    entry = trade.get("entry_price", 0)
    result = trade.get("result", "PENDING")
    pnl = trade.get("pnl", 0)

    ta = trade.get("ta_details", {})
    sent = trade.get("sentiment_details", {})

    rsi = ta.get("rsi", "?")
    macd_score = ta.get("macd_score", "?")
    bb_pos = ta.get("bb_position", "?")
    vol_ratio = ta.get("vol_ratio", "?")
    sent_signal = sent.get("raw_signal", "?")
    sent_conf = sent.get("confidence", "?")

    entry_str = (
        f"## Trade #{trade_num} — {today} {now}\n"
        f"- Market: {trade.get('market_slug', '?')}\n"
        f"- Direction: {direction} | Confidence: {confidence:.0f}%\n"
        f"- Signals: RSI={rsi} MACD={macd_score} BB={bb_pos} Vol={vol_ratio}\n"
        f"- Sentiment: {sent_signal} ({sent_conf}%)\n"
        f"- Bet: ${bet:.2f} | Entry: {entry:.4f}\n"
        f"- Result: {result} | P&L: ${pnl:+.2f}\n"
        f"\n"
    )

    # Append to daily log
    mode = "a" if os.path.exists(filepath) else "w"
    with open(filepath, mode) as f:
        if mode == "w":
            f.write(f"# Trade Journal — {today}\n\n")
        f.write(entry_str)


def should_review_strategy() -> bool:
    """Check if it's time for a strategy review (every N trades)."""
    params = load_params()
    review_interval = params.get("strategy_review_interval", 20)
    total_trades = params.get("total_trades", 0)
    last_review = params.get("last_review_at_trade", 0)
    return total_trades - last_review >= review_interval


def run_strategy_review():
    """Analyze recent trade history via LLM and update strategy parameters."""
    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        return "No OPENROUTER_API_KEY set, skipping review"

    history = load_trade_history()
    if len(history) < 10:
        return "Not enough trades for review"

    params = load_params()
    last_review = params.get("last_review_at_trade", 0)
    recent = history[last_review:]

    # Build trade summary for LLM
    trade_lines = []
    for t in recent:
        ta = t.get("ta_details", {})
        trade_lines.append(
            f"#{t.get('id','?')} {t.get('direction','?')} conf={t.get('signal_confidence',0):.0f}% "
            f"RSI={ta.get('rsi','?')} MACD={ta.get('macd_score','?')} BB={ta.get('bb_position','?')} "
            f"result={t.get('result','?')} pnl=${t.get('pnl',0):+.2f}"
        )

    wins = sum(1 for t in recent if t.get("result") == "WIN")
    total = len(recent)
    total_pnl = sum(t.get("pnl", 0) for t in recent)

    prompt = f"""You are analyzing a BTC 5-minute prediction market trading bot's performance.

Current strategy parameters:
- Confidence threshold: {params.get('confidence_threshold', 55)}%
- TA weight: {params.get('ta_weight', 0.7)} / Sentiment weight: {params.get('sentiment_weight', 0.3)}
- Kelly fraction: {params.get('kelly_fraction', 0.5)}

Recent {total} trades (win rate: {wins/total*100:.1f}%, total P&L: ${total_pnl:+.2f}):
{chr(10).join(trade_lines)}

Analyze the patterns and respond with EXACTLY this JSON format:
{{
    "insights": "2-3 sentence summary of what patterns you see",
    "confidence_threshold": <recommended int 50-80>,
    "ta_weight": <recommended float 0.5-0.9>,
    "sentiment_weight": <recommended float 0.1-0.5>,
    "kelly_fraction": <recommended float 0.25-0.75>,
    "best_indicators": "which TA indicators are most predictive",
    "avoid_patterns": "patterns that consistently lose"
}}"""

    try:
        resp = httpx.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "meta-llama/llama-3.3-8b-instruct:free",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
                "max_tokens": 500,
            },
            timeout=30,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"].strip()

        review = json.loads(content)

        # Update strategy params with LLM recommendations
        if "confidence_threshold" in review:
            params["confidence_threshold"] = max(50, min(80, int(review["confidence_threshold"])))
        if "ta_weight" in review:
            ta_w = max(0.5, min(0.9, float(review["ta_weight"])))
            params["ta_weight"] = round(ta_w, 2)
            params["sentiment_weight"] = round(1 - ta_w, 2)
        if "kelly_fraction" in review:
            params["kelly_fraction"] = max(0.25, min(0.75, float(review["kelly_fraction"])))

        params["last_review_at_trade"] = params.get("total_trades", 0)
        save_params(params)

        # Write insights to MEMORY.md
        _write_memory_insights(review, wins, total, total_pnl)

        return f"Strategy review complete: {review.get('insights', '')}"

    except Exception as e:
        return f"Strategy review failed: {e}"


def _write_memory_insights(review: dict, wins: int, total: int, total_pnl: float):
    """Append strategy insights to MEMORY.md for long-term learning."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    entry = (
        f"\n## Strategy Review — {now}\n"
        f"- Trades reviewed: {total} (WR: {wins/total*100:.1f}%, P&L: ${total_pnl:+.2f})\n"
        f"- Insights: {review.get('insights', 'N/A')}\n"
        f"- Best indicators: {review.get('best_indicators', 'N/A')}\n"
        f"- Avoid: {review.get('avoid_patterns', 'N/A')}\n"
        f"- Updated params: threshold={review.get('confidence_threshold', '?')}%, "
        f"ta_weight={review.get('ta_weight', '?')}, "
        f"kelly={review.get('kelly_fraction', '?')}\n"
    )

    mode = "a" if os.path.exists(MEMORY_FILE) else "w"
    with open(MEMORY_FILE, mode) as f:
        if mode == "w":
            f.write("# BTC 5-Min Trader — Strategy Memory\n\n")
            f.write("Long-term learnings from trade analysis.\n\n")
        f.write(entry)


def process_resolved_trades(resolved: list[dict]) -> str:
    """Log resolved trades and optionally run strategy review.

    Called after position_tracker.check_resolutions().
    Returns a summary string for Telegram.
    """
    from scripts.risk_manager import record_trade_result

    lines = []
    for trade in resolved:
        log_trade(trade)
        record_trade_result(trade.get("result") == "WIN")
        pnl_str = f"${trade.get('pnl', 0):+.2f}"
        lines.append(f"  {trade.get('result', '?')}: {trade.get('direction', '?')} → {pnl_str}")

    # Check if strategy review is due
    review_msg = ""
    if should_review_strategy():
        review_msg = run_strategy_review()
        lines.append(f"  Strategy review: {review_msg}")

    return "\n".join(lines) if lines else "No trades to journal."


if __name__ == "__main__":
    print("Trade Journal")
    print("=" * 40)

    history = load_trade_history()
    print(f"Total trades in history: {len(history)}")

    if should_review_strategy():
        print("Strategy review is due!")
        result = run_strategy_review()
        print(f"Review: {result}")
    else:
        params = load_params()
        total = params.get("total_trades", 0)
        last = params.get("last_review_at_trade", 0)
        interval = params.get("strategy_review_interval", 20)
        print(f"Next review in {interval - (total - last)} trades")
