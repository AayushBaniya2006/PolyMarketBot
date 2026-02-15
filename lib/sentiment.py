"""Sentiment analysis via OpenRouter LLM and news/social signals."""

import os
from dataclasses import dataclass

import httpx

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
CRYPTOPANIC_URL = "https://cryptopanic.com/api/free/v1/posts/"


@dataclass
class SentimentResult:
    signal: str  # "bullish", "bearish", "neutral"
    confidence: float  # 0-100
    summary: str  # brief explanation


def fetch_btc_headlines(limit: int = 10) -> list[str]:
    """Fetch recent BTC news headlines from CryptoPanic (free, no key needed for basic)."""
    try:
        resp = httpx.get(
            CRYPTOPANIC_URL,
            params={"currencies": "BTC", "kind": "news", "public": "true"},
            timeout=10,
        )
        resp.raise_for_status()
        posts = resp.json().get("results", [])[:limit]
        return [p.get("title", "") for p in posts if p.get("title")]
    except Exception:
        return []


def analyze_sentiment_llm(headlines: list[str]) -> SentimentResult:
    """Use OpenRouter LLM to classify BTC sentiment from headlines.

    Uses a free/cheap model for cost efficiency on repeated calls.
    """
    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key or not headlines:
        return SentimentResult(signal="neutral", confidence=50.0, summary="No data available")

    prompt = f"""Analyze these recent Bitcoin headlines and determine short-term (next 5 minutes) market sentiment.

Headlines:
{chr(10).join(f'- {h}' for h in headlines)}

Respond with EXACTLY this JSON format, nothing else:
{{"signal": "bullish" or "bearish" or "neutral", "confidence": 0-100, "summary": "one sentence explanation"}}"""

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
                "temperature": 0.1,
                "max_tokens": 150,
            },
            timeout=15,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"].strip()

        import json
        data = json.loads(content)
        return SentimentResult(
            signal=data.get("signal", "neutral"),
            confidence=float(data.get("confidence", 50)),
            summary=data.get("summary", ""),
        )
    except Exception as e:
        return SentimentResult(
            signal="neutral",
            confidence=50.0,
            summary=f"Sentiment analysis failed: {e}",
        )


def get_sentiment() -> SentimentResult:
    """Main entry point: fetch headlines and analyze sentiment."""
    headlines = fetch_btc_headlines(limit=10)
    return analyze_sentiment_llm(headlines)


if __name__ == "__main__":
    result = get_sentiment()
    print(f"Sentiment: {result.signal} ({result.confidence:.0f}%)")
    print(f"Summary: {result.summary}")
