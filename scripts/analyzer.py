"""Combined technical + sentiment analyzer for BTC 5-minute direction prediction."""

import json
import os
import sys
from dataclasses import dataclass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.price_feed import candles_to_dataframe, fetch_btc_candles
from lib.sentiment import SentimentResult, get_sentiment

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


@dataclass
class Signal:
    direction: str  # "UP", "DOWN", "NEUTRAL"
    confidence: float  # 0-100
    ta_details: dict
    sentiment_details: dict


def load_strategy_params() -> dict:
    """Load adaptive strategy parameters."""
    path = os.path.join(DATA_DIR, "strategy_params.json")
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"ta_weight": 0.7, "sentiment_weight": 0.3, "confidence_threshold": 55}


def get_technical_signal() -> tuple[str, float, dict]:
    """Analyze BTC price action using RSI, MACD, Bollinger Bands, and volume.

    Returns: (direction, confidence, details_dict)
    """
    import ta

    candles = fetch_btc_candles(interval="1m", limit=30)
    df = candles_to_dataframe(candles)

    # RSI (14-period)
    rsi = ta.momentum.RSIIndicator(df["close"], window=14)
    current_rsi = rsi.rsi().iloc[-1]

    # MACD
    macd = ta.trend.MACD(df["close"], window_slow=26, window_fast=12, window_sign=9)
    macd_line = macd.macd().iloc[-1]
    signal_line = macd.macd_signal().iloc[-1]
    macd_hist = macd.macd_diff().iloc[-1]
    macd_prev_hist = macd.macd_diff().iloc[-2] if len(macd.macd_diff()) > 1 else 0

    # Bollinger Bands
    bb = ta.volatility.BollingerBands(df["close"], window=20, window_dev=2)
    bb_high = bb.bollinger_hband().iloc[-1]
    bb_low = bb.bollinger_lband().iloc[-1]
    bb_mid = bb.bollinger_mavg().iloc[-1]
    current_price = df["close"].iloc[-1]

    # Volume trend (compare last 5 candles vs previous 5)
    recent_vol = df["volume"].iloc[-5:].mean()
    prev_vol = df["volume"].iloc[-10:-5].mean() if len(df) >= 10 else recent_vol
    vol_ratio = recent_vol / prev_vol if prev_vol > 0 else 1.0

    # Score each indicator (-1 to +1 scale, positive = UP)
    scores = []

    # RSI scoring
    if current_rsi < 30:
        rsi_score = 0.8  # Oversold → expect UP
    elif current_rsi < 40:
        rsi_score = 0.4
    elif current_rsi > 70:
        rsi_score = -0.8  # Overbought → expect DOWN
    elif current_rsi > 60:
        rsi_score = -0.4
    else:
        rsi_score = 0.0
    scores.append(("rsi", rsi_score, 0.3))

    # MACD scoring
    if macd_hist > 0 and macd_hist > macd_prev_hist:
        macd_score = 0.7  # Bullish and strengthening
    elif macd_hist > 0:
        macd_score = 0.3  # Bullish but weakening
    elif macd_hist < 0 and macd_hist < macd_prev_hist:
        macd_score = -0.7  # Bearish and strengthening
    elif macd_hist < 0:
        macd_score = -0.3  # Bearish but weakening
    else:
        macd_score = 0.0
    scores.append(("macd", macd_score, 0.3))

    # Bollinger Band scoring
    bb_range = bb_high - bb_low if bb_high != bb_low else 1.0
    bb_position = (current_price - bb_low) / bb_range  # 0=low band, 1=high band

    if bb_position < 0.15:
        bb_score = 0.8  # Near lower band → expect bounce UP
    elif bb_position < 0.35:
        bb_score = 0.3
    elif bb_position > 0.85:
        bb_score = -0.8  # Near upper band → expect reversion DOWN
    elif bb_position > 0.65:
        bb_score = -0.3
    else:
        bb_score = 0.0
    scores.append(("bb", bb_score, 0.25))

    # Volume confirmation
    if vol_ratio > 1.5:
        vol_score = 0.3  # High volume confirms trend
    elif vol_ratio < 0.5:
        vol_score = -0.1  # Low volume → less conviction
    else:
        vol_score = 0.0
    scores.append(("volume", vol_score, 0.15))

    # Weighted composite score
    total_weight = sum(w for _, _, w in scores)
    composite = sum(s * w for _, s, w in scores) / total_weight

    # Convert to direction and confidence
    if composite > 0.1:
        direction = "UP"
        confidence = min(50 + composite * 50, 95)
    elif composite < -0.1:
        direction = "DOWN"
        confidence = min(50 + abs(composite) * 50, 95)
    else:
        direction = "NEUTRAL"
        confidence = 50 - abs(composite) * 50

    details = {
        "rsi": round(current_rsi, 2),
        "rsi_score": round(rsi_score, 2),
        "macd_hist": round(macd_hist, 6),
        "macd_score": round(macd_score, 2),
        "bb_position": round(bb_position, 3),
        "bb_score": round(bb_score, 2),
        "vol_ratio": round(vol_ratio, 2),
        "vol_score": round(vol_score, 2),
        "composite": round(composite, 4),
        "price": round(current_price, 2),
    }

    return direction, round(confidence, 1), details


def get_sentiment_signal() -> tuple[str, float, dict]:
    """Get sentiment-based signal.

    Returns: (direction, confidence, details_dict)
    """
    result = get_sentiment()

    if result.signal == "bullish":
        direction = "UP"
    elif result.signal == "bearish":
        direction = "DOWN"
    else:
        direction = "NEUTRAL"

    details = {
        "raw_signal": result.signal,
        "confidence": result.confidence,
        "summary": result.summary,
    }

    return direction, result.confidence, details


def get_combined_signal() -> Signal:
    """Produce a combined technical + sentiment signal."""
    params = load_strategy_params()
    ta_weight = params.get("ta_weight", 0.7)
    sent_weight = params.get("sentiment_weight", 0.3)

    ta_dir, ta_conf, ta_details = get_technical_signal()
    sent_dir, sent_conf, sent_details = get_sentiment_signal()

    # Convert directions to numeric: UP=+1, DOWN=-1, NEUTRAL=0
    dir_map = {"UP": 1, "DOWN": -1, "NEUTRAL": 0}
    ta_val = dir_map[ta_dir] * (ta_conf / 100)
    sent_val = dir_map[sent_dir] * (sent_conf / 100)

    # Weighted combination
    combined_val = ta_val * ta_weight + sent_val * sent_weight

    if combined_val > 0.05:
        direction = "UP"
    elif combined_val < -0.05:
        direction = "DOWN"
    else:
        direction = "NEUTRAL"

    # Confidence: how strongly aligned the signals are
    if ta_dir == sent_dir and ta_dir != "NEUTRAL":
        # Signals agree — high confidence
        confidence = ta_conf * ta_weight + sent_conf * sent_weight
    elif ta_dir != "NEUTRAL" and sent_dir == "NEUTRAL":
        # Only TA has opinion — moderate confidence
        confidence = ta_conf * ta_weight
    elif ta_dir == "NEUTRAL" and sent_dir != "NEUTRAL":
        # Only sentiment has opinion — lower confidence
        confidence = sent_conf * sent_weight
    elif ta_dir != sent_dir:
        # Conflicting signals — reduced confidence
        confidence = abs(ta_conf * ta_weight - sent_conf * sent_weight)
    else:
        confidence = 50.0

    return Signal(
        direction=direction,
        confidence=round(min(confidence, 95), 1),
        ta_details=ta_details,
        sentiment_details=sent_details,
    )


def format_signal(signal: Signal) -> str:
    """Format signal for display/Telegram."""
    ta = signal.ta_details
    sent = signal.sentiment_details
    lines = [
        f"Signal: {signal.direction} ({signal.confidence:.0f}% confidence)",
        f"  TA: RSI={ta.get('rsi', '?')} MACD={ta.get('macd_score', '?')} BB={ta.get('bb_position', '?')} Vol={ta.get('vol_ratio', '?')}",
        f"  Sentiment: {sent.get('raw_signal', '?')} ({sent.get('confidence', '?')}%) — {sent.get('summary', '')}",
        f"  BTC Price: ${ta.get('price', 0):,.2f}",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    print("Analyzing BTC 5-minute outlook...\n")
    signal = get_combined_signal()
    print(format_signal(signal))
