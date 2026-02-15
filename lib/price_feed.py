"""BTC price feed from Binance API for technical analysis."""

import time
from dataclasses import dataclass

import httpx

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"


@dataclass
class Candle:
    timestamp: int
    open: float
    high: float
    low: float
    close: float
    volume: float


def fetch_btc_candles(interval: str = "1m", limit: int = 30) -> list[Candle]:
    """Fetch recent BTC/USDT candles from Binance.

    Args:
        interval: Candle interval (1m, 3m, 5m, 15m, etc.)
        limit: Number of candles to fetch (max 1000)

    Returns:
        List of Candle objects, oldest first.
    """
    resp = httpx.get(
        BINANCE_KLINES_URL,
        params={"symbol": "BTCUSDT", "interval": interval, "limit": limit},
        timeout=10,
    )
    resp.raise_for_status()

    candles = []
    for k in resp.json():
        candles.append(
            Candle(
                timestamp=int(k[0]),
                open=float(k[1]),
                high=float(k[2]),
                low=float(k[3]),
                close=float(k[4]),
                volume=float(k[5]),
            )
        )
    return candles


def get_current_btc_price() -> float:
    """Get the current BTC/USDT price from Binance."""
    resp = httpx.get(
        "https://api.binance.com/api/v3/ticker/price",
        params={"symbol": "BTCUSDT"},
        timeout=10,
    )
    resp.raise_for_status()
    return float(resp.json()["price"])


def candles_to_dataframe(candles: list[Candle]):
    """Convert candles to a pandas DataFrame for use with the `ta` library."""
    import pandas as pd

    df = pd.DataFrame(
        {
            "timestamp": [c.timestamp for c in candles],
            "open": [c.open for c in candles],
            "high": [c.high for c in candles],
            "low": [c.low for c in candles],
            "close": [c.close for c in candles],
            "volume": [c.volume for c in candles],
        }
    )
    return df


if __name__ == "__main__":
    price = get_current_btc_price()
    print(f"Current BTC price: ${price:,.2f}")

    candles = fetch_btc_candles(limit=30)
    print(f"Fetched {len(candles)} 1-min candles")
    print(f"Latest candle: open={candles[-1].open:.2f} close={candles[-1].close:.2f} vol={candles[-1].volume:.2f}")
