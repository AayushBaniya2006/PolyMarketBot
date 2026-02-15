# 🚀 PolyMarketBot - Complete Master Documentation

**Last Updated:** February 14, 2026
**Status:** Ready for Deployment
**Author:** Aayush (UT Austin CS/Math, 2nd Year)

---

## 📋 TABLE OF CONTENTS

1. [Project Goals & Mission](#project-goals--mission)
2. [Executive Summary](#executive-summary)
3. [Complete Hyperanalysis](#complete-hyperanalysis)
4. [Architecture Deep Dive](#architecture-deep-dive)
5. [Complete File Contents](#complete-file-contents)
6. [Setup & Deployment Guide](#setup--deployment-guide)
7. [Operational Procedures](#operational-procedures)
8. [Risk Management](#risk-management)
9. [Troubleshooting](#troubleshooting)
10. [Future Enhancements](#future-enhancements)

---

## 🎯 PROJECT GOALS & MISSION

### **Primary Mission**
Build a fully autonomous trading bot that:
- Trades BTC 5-minute up/down prediction markets on Polymarket
- Uses technical analysis + sentiment analysis for decision-making
- Manages risk with Kelly criterion and adaptive strategies
- Reports all activity to Telegram automatically
- Learns and improves from every trade via LLM strategy reviews

### **Success Criteria**
1. ✅ Deploy without human intervention (full automation)
2. ✅ Preserve capital (stop at $2 minimum)
3. ✅ Trade responsibly (max 25% per trade)
4. ✅ Self-improve (LLM reviews every 20 trades)
5. ✅ Full transparency (Telegram reports + daily journals)

### **Current Status**
- **Code:** 100% Complete
- **Testing:** Pending first deployment
- **Capital:** $10 initial (to be verified)
- **Trades Executed:** 0
- **OpenClaw:** Configured and ready

---

## 📊 EXECUTIVE SUMMARY

**PolyMarketBot** is a sophisticated autonomous trading system for Polymarket's 5-minute BTC prediction markets. Built with production-grade architecture, it combines:

### **Technical Stack**
- **Blockchain:** Polygon mainnet (Gnosis CTF + Polymarket exchanges)
- **Trading Strategy:** Split+CLOB hybrid (innovative dual-phase execution)
- **Analysis:** Multi-indicator TA (RSI, MACD, BB, Volume) + LLM sentiment
- **Risk Management:** Kelly criterion with adaptive sizing
- **Self-Learning:** LLM-powered strategy reviews every 20 trades
- **Automation:** OpenClaw agent with Telegram integration

### **Key Innovations**
1. **Split+CLOB Strategy:** Better pricing than direct market orders
2. **Adaptive Risk:** Performance-based Kelly adjustments
3. **LLM Meta-Learning:** Automated strategy evolution
4. **5-Min Resolution:** Ultra-short-term prediction markets

### **Architecture Highlights**
- Modular design (lib/ infrastructure + scripts/ business logic)
- Comprehensive error handling & retry mechanisms
- Cloudflare-resilient CLOB client
- Persistent state management (JSON-based)
- Daily trade journaling with LLM analysis

---

## 🔬 COMPLETE HYPERANALYSIS

### **Project Structure Analysis**

```
PolyMarketBot/
├── lib/                          # Core Infrastructure (6 modules)
│   ├── __init__.py              # Package marker
│   ├── contracts.py             # Polygon addresses & ABIs (164 lines)
│   ├── wallet_manager.py        # Web3 wallet operations (263 lines)
│   ├── clob_client.py           # CLOB order execution (233 lines)
│   ├── gamma_client.py          # Market metadata API (220 lines)
│   ├── price_feed.py            # Binance BTC data (88 lines)
│   └── sentiment.py             # LLM sentiment analysis (94 lines)
│
├── scripts/                      # Business Logic (7 modules)
│   ├── __init__.py              # Package marker
│   ├── main.py                  # CLI orchestrator (247 lines)
│   ├── trader.py                # Split+CLOB execution (375 lines)
│   ├── analyzer.py              # TA + sentiment signals (240 lines)
│   ├── market_finder.py         # 5-min market discovery (233 lines)
│   ├── position_tracker.py      # P&L tracking (219 lines)
│   ├── risk_manager.py          # Kelly sizing (197 lines)
│   └── journal.py               # Trade logging + reviews (254 lines)
│
├── data/                         # State Persistence
│   ├── positions.json           # Open positions (currently [])
│   ├── trade_history.json       # Resolved trades (currently [])
│   └── strategy_params.json     # Adaptive parameters (23 lines)
│
├── memory/                       # Daily Journals (auto-created)
│   └── YYYY-MM-DD.md           # Trade-by-trade logs
│
├── Configuration Files
│   ├── pyproject.toml           # Python project config
│   ├── openclaw.json            # OpenClaw agent config
│   ├── AGENTS.md                # Agent operating rules (49 lines)
│   ├── SKILL.md                 # OpenClaw skill definition (75 lines)
│   ├── MEMORY.md                # Long-term strategy insights
│   └── .gitignore               # Git exclusions
│
└── Documentation
    ├── MASTER_DOCUMENTATION.md  # This comprehensive guide
    └── README.md                # (To be created)
```

**Total Lines of Code:** ~2,600+ lines
**Language:** Python 3.11+
**Package Manager:** uv (modern pip replacement)
**Build System:** Hatchling

---

### **Component Analysis**

#### **1. lib/contracts.py**
**Purpose:** Contract addresses and ABIs for Polygon mainnet
**Key Constants:**
- `POLYGON_CHAIN_ID = 137`
- `USDC_ADDRESS = 0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174` (Bridged USDC)
- `CTF_ADDRESS = 0x4D97DCd97eC945f40cF65F87097ACe5EA0476045` (Gnosis CTF)
- `CTF_EXCHANGE_ADDRESS = 0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E`
- `NEG_RISK_EXCHANGE_ADDRESS = 0xC5d563A36AE78145C45a50134d48A1215220f80a`

**ABIs Defined:**
- USDC: approve, balanceOf, allowance
- CTF: splitPosition, mergePositions, balanceOf, setApprovalForAll
- Exchanges: setApprovalForAll, isApprovedForAll

---

#### **2. lib/wallet_manager.py**
**Purpose:** Wallet connection and contract interaction
**Key Features:**
- Web3 connection to Polygon via Chainstack RPC
- Derives wallet from `POLYCLAW_PRIVATE_KEY`
- Balance queries (POL, USDC.e, CTF tokens)
- **One-time approvals:** 6 transactions required before first trade
  1. USDC → CTF (for splitting)
  2. USDC → CTF Exchange
  3. USDC → Neg Risk Exchange
  4. CTF → CTF Exchange (ERC-1155 operator)
  5. CTF → Neg Risk Exchange
  6. Neg Risk → CTF Exchange (adapter)

**Gas Strategy:**
- 250k gas limit
- 2x current gas price for maxFeePerGas
- 30 gwei priority fee

**Safety:**
- Checks chain ID before operations
- Waits for transaction receipts (120s timeout)
- Throws on transaction revert

---

#### **3. lib/clob_client.py**
**Purpose:** Polymarket order book trading client
**Innovation:** Cloudflare-resilient with exponential backoff

**Key Features:**
- Wraps `py-clob-client` with retry logic
- Detects Cloudflare errors (403, 429, 503, 520-524)
- Retries up to 10 times (configurable via `CLOB_MAX_RETRIES`)
- Exponential backoff: 2^attempt seconds (max 30s)

**Order Types:**
- Fill-or-Kill (FOK) market orders
- Price acts as ceiling (BUY) or floor (SELL)

**Price Queries:**
- `get_price(token_id, side="buy")` → float
- `get_order_book(token_id)` → bids/asks

**Authentication:**
- Uses wallet private key for signing
- Derives API credentials automatically
- signature_type=0 (standard EOA)

---

#### **4. lib/gamma_client.py**
**Purpose:** Polymarket market metadata and discovery
**APIs Used:**
- Gamma API: `https://gamma-api.polymarket.com`
- CLOB API: `https://clob.polymarket.com`

**Key Methods:**
- `get_market_by_slug(slug)` → market dict
- `get_market_by_id(condition_id)` → market dict
- `get_active_markets(tag, limit)` → list of markets
- `get_market_prices(token_id)` → YES/NO prices

**Market Data Structure:**
```python
{
  "slug": "btc-updown-5m-1707408900",
  "conditionId": "0x...",
  "tokens": [
    {"outcome": "YES", "token_id": "123..."},
    {"outcome": "NO", "token_id": "456..."}
  ],
  "closed": False,
  "outcome": None,  # Set after resolution
  "volume": "1234.56"
}
```

**Error Handling:**
- Returns `None` on HTTP errors (not exceptions)
- Logs warnings for 4xx/5xx responses
- 15-second timeout per request

---

#### **5. lib/price_feed.py**
**Purpose:** BTC price data from Binance
**Data Source:** Binance Public API (no auth required)

**Functions:**
- `fetch_btc_candles(interval="1m", limit=30)` → list[Candle]
  - Returns OHLCV data
  - Max 1000 candles
- `get_current_btc_price()` → float
  - Instant spot price
- `candles_to_dataframe(candles)` → pandas.DataFrame
  - For use with `ta` library

**Candle Structure:**
```python
@dataclass
class Candle:
    timestamp: int      # Unix ms
    open: float
    high: float
    low: float
    close: float
    volume: float
```

---

#### **6. lib/sentiment.py**
**Purpose:** News sentiment analysis via LLM
**Data Sources:**
- CryptoPanic API (free, public BTC news)
- OpenRouter LLM (Llama 3.3 8B Instruct)

**Workflow:**
1. Fetch 10 recent BTC headlines from CryptoPanic
2. Send to LLM with prompt: "Analyze short-term (5-min) sentiment"
3. LLM returns JSON: `{signal, confidence, summary}`

**Output:**
```python
@dataclass
class SentimentResult:
    signal: str         # "bullish", "bearish", "neutral"
    confidence: float   # 0-100
    summary: str        # One-sentence explanation
```

**LLM Parameters:**
- Model: `meta-llama/llama-3.3-8b-instruct:free`
- Temperature: 0.1 (low variance)
- Max tokens: 150
- Timeout: 15s

**Fallback:** Returns neutral sentiment if API fails

---

#### **7. scripts/main.py**
**Purpose:** CLI dispatcher and orchestration
**Commands:**

```bash
# Individual operations
uv run python scripts/main.py analyze      # Get signal only
uv run python scripts/main.py market       # Show active market
uv run python scripts/main.py trade UP 1.5 # Manual trade
uv run python scripts/main.py trade auto   # Auto-trade from signal
uv run python scripts/main.py positions    # Check resolutions
uv run python scripts/main.py journal      # Log trades + review
uv run python scripts/main.py status       # Wallet + stats
uv run python scripts/main.py wallet approve # One-time setup

# Full autonomous cycle
uv run python scripts/main.py run          # Complete workflow
uv run python scripts/main.py run --dry-run # Simulation mode
```

**Autonomous Cycle (`run` command):**
1. Check for resolved positions → journal results
2. Find active 5-min BTC market
3. Analyze (TA + sentiment)
4. Calculate bet size (Kelly criterion)
5. Execute split+CLOB trade if approved
6. Display stats
7. Alert if capital < $2

**Exit Codes:**
- 0: Success
- 1: Error (unknown command, no market, etc.)

---

#### **8. scripts/trader.py**
**Purpose:** Split+CLOB trade execution
**Strategy Innovation:** Two-phase hybrid approach

**Phase 1: Split**
```python
# Convert USDC.e → YES + NO tokens via CTF contract
ctf.splitPosition(
    collateralToken=USDC_ADDRESS,
    parentCollectionId=0x00...00,  # Top-level
    conditionId=market["condition_id"],
    partition=[1, 2],  # YES=1, NO=2
    amount=bet_amount_raw  # In 6-decimal USDC.e
)
```
**Result:** 1 USDC.e → 1 YES token + 1 NO token

**Phase 2: CLOB Sell**
```python
# Sell unwanted side at current market price
if direction == "UP":
    hold_token = YES, sell_token = NO
else:
    hold_token = NO, sell_token = YES

clob.create_and_post_order(
    token_id=sell_token,
    side="SELL",
    amount=shares,
    price=current_market_price
)
```

**Effective Entry Price:**
```python
sell_proceeds = shares × sell_price
net_cost = bet_amount - sell_proceeds
entry_price = net_cost / shares
```

**Example:**
- Bet: $2.00
- Split: 2 YES + 2 NO tokens
- Direction: UP (hold YES, sell NO)
- NO market price: $0.48
- Sell proceeds: 2 × $0.48 = $0.96
- Net cost: $2.00 - $0.96 = $1.04
- Entry price: $1.04 / 2 = **$0.52 per YES token**

**Position Recording:**
```python
add_position(
    market_slug="btc-updown-5m-...",
    condition_id="0x...",
    token_id=hold_token_id,
    direction="UP",
    bet_amount=2.0,
    entry_price=0.52,
    shares=2.0,
    signal_confidence=67.3,
    ta_details={...},
    sentiment_details={...},
    end_time=1707408900
)
```

**Error Handling:**
- Insufficient USDC.e → abort, return error
- Split TX fails → log, return error with tx_hash
- CLOB sell fails (Cloudflare) → log, keep both tokens, flag `skip_sell=True`

**Dry Run Mode:**
- Simulates entire flow
- Estimates entry price from current market prices
- No on-chain transactions
- Returns success with `dry_run=True` flag

---

#### **9. scripts/analyzer.py**
**Purpose:** Combined technical + sentiment signal generation
**Output:** Unified trading signal with confidence score

**Technical Analysis (70% weight default):**

**A. RSI (14-period):**
```python
# Scoring rules
if rsi < 30:    score = +0.8  # Oversold → expect bounce
elif rsi < 40:  score = +0.4
elif rsi > 70:  score = -0.8  # Overbought → expect drop
elif rsi > 60:  score = -0.4
else:           score = 0.0   # Neutral zone
```

**B. MACD:**
```python
# Histogram direction + strength
if hist > 0 and hist > prev_hist:  # Bullish strengthening
    score = +0.7
elif hist > 0:                     # Bullish weakening
    score = +0.3
elif hist < 0 and hist < prev_hist: # Bearish strengthening
    score = -0.7
elif hist < 0:                      # Bearish weakening
    score = -0.3
```

**C. Bollinger Bands:**
```python
# Mean reversion signals
bb_position = (price - bb_low) / (bb_high - bb_low)

if bb_position < 0.15:    # Near lower band
    score = +0.8          # Expect bounce up
elif bb_position < 0.35:
    score = +0.3
elif bb_position > 0.85:  # Near upper band
    score = -0.8          # Expect reversion down
elif bb_position > 0.65:
    score = -0.3
```

**D. Volume Confirmation:**
```python
vol_ratio = recent_5_avg / previous_5_avg

if vol_ratio > 1.5:    # High volume confirms trend
    score = +0.3
elif vol_ratio < 0.5:  # Low volume → weak signal
    score = -0.1
```

**Composite TA Score:**
```python
weights = {
    "rsi": 0.3,
    "macd": 0.3,
    "bb": 0.25,
    "volume": 0.15
}
composite = sum(score × weight for each indicator)
```

**Sentiment Analysis (30% weight default):**
- Fetch 10 BTC headlines
- LLM classifies as bullish/bearish/neutral
- Returns confidence 0-100

**Combined Signal:**
```python
# Convert to numeric
ta_value = ta_direction × (ta_confidence / 100)
sent_value = sent_direction × (sent_confidence / 100)

# Weighted combination
combined = ta_value × 0.7 + sent_value × 0.3

# Direction threshold
if combined > 0.05:   direction = "UP"
elif combined < -0.05: direction = "DOWN"
else:                 direction = "NEUTRAL"

# Confidence calculation
if ta_dir == sent_dir:  # Signals agree
    confidence = ta_conf × 0.7 + sent_conf × 0.3
elif conflicting:       # Signals disagree
    confidence = |ta_conf × 0.7 - sent_conf × 0.3|
```

**Output:**
```python
@dataclass
class Signal:
    direction: str      # "UP", "DOWN", "NEUTRAL"
    confidence: float   # 0-100
    ta_details: dict    # All indicator values
    sentiment_details: dict  # LLM output
```

---

#### **10. scripts/market_finder.py**
**Purpose:** Discover active 5-minute BTC markets
**Slug Pattern:** `btc-updown-5m-{epoch_timestamp}`

**Timestamp Calculation:**
```python
WINDOW_SECONDS = 300  # 5 minutes

def _window_start(offset=0):
    now = int(time.time())
    base = (now // 300) * 300  # Round to 5-min boundary
    return base + offset × 300

# Examples:
get_current_5m_slug()   # Window in progress
get_next_5m_slug()      # Next tradeable window
get_previous_5m_slug()  # Just closed
```

**Discovery Strategy:**
```python
def find_active_5m_market():
    # Try NEXT window first (actively tradeable)
    slugs = [get_next_5m_slug(), get_current_5m_slug()]

    for slug in slugs:
        market = gamma_client.get_market_by_slug(slug)
        if market:
            # Extract YES/NO token IDs
            tokens = extract_tokens(market)

            # Fetch current prices
            prices = gamma_client.get_market_prices(tokens["yes"])

            return {
                "slug": slug,
                "condition_id": market["conditionId"],
                "yes_token_id": tokens["yes"],
                "no_token_id": tokens["no"],
                "yes_price": prices["yes"],
                "no_price": prices["no"],
                "start_time": timestamp,
                "end_time": timestamp + 300,
                "volume": market["volume"]
            }

    return None  # No active market found
```

**Market Info Display:**
```
BTC 5-Min Market
  Slug:       btc-updown-5m-1707408900
  Window:     10:15:00 UTC -> 10:20:00 UTC
  YES price:  $0.52
  NO  price:  $0.48
  Volume:     $12,345.67
  Remaining:  3m 24s
  Condition:  0xabc123...
```

---

#### **11. scripts/position_tracker.py**
**Purpose:** Position management and P&L calculation
**Data Files:**
- `data/positions.json` - Open positions
- `data/trade_history.json` - Resolved trades

**Position Structure:**
```python
{
  "id": 1,  # Sequential across all trades
  "market_slug": "btc-updown-5m-1707408900",
  "condition_id": "0xabc...",
  "token_id": "123456",
  "direction": "UP",
  "bet_amount": 2.0,
  "entry_price": 0.52,
  "shares": 2.0,
  "signal_confidence": 67.3,
  "ta_details": {
    "rsi": 45.2,
    "macd_score": 0.4,
    "bb_position": 0.28,
    "vol_ratio": 1.3,
    "composite": 0.35,
    "price": 98234.50
  },
  "sentiment_details": {
    "raw_signal": "bullish",
    "confidence": 65,
    "summary": "Positive ETF flows..."
  },
  "opened_at": "2025-02-14T10:15:23Z",
  "end_time": 1707408900,
  "status": "open"
}
```

**Resolution Check:**
```python
def check_resolutions():
    now = time.time()
    for pos in open_positions:
        # Wait 30s buffer after end_time
        if now < pos["end_time"] + 30:
            continue

        # Query Gamma API for outcome
        market = gamma_client.get_market_by_slug(pos["market_slug"])

        if market and market["closed"]:
            winning_outcome = market["outcome"]  # "YES" or "NO"

            # Determine if we won
            won = (
                (pos["direction"] == "UP" and winning_outcome == "YES") or
                (pos["direction"] == "DOWN" and winning_outcome == "NO")
            )

            # Calculate P&L
            if won:
                pnl = pos["shares"] - pos["bet_amount"]
                # Win: receive $1 per share
                # Example: 2 shares - $2 bet = $0 profit (1:1 payout)
            else:
                pnl = -pos["bet_amount"]
                # Loss: tokens expire worthless

            pos["status"] = "resolved"
            pos["result"] = "WIN" if won else "LOSS"
            pos["pnl"] = round(pnl, 4)
            pos["winning_outcome"] = winning_outcome
            pos["resolved_at"] = datetime.utcnow().isoformat()

            move_to_history(pos)
```

**Capital Calculation:**
```python
def get_capital_balance():
    initial = 10.0
    total_pnl = sum(trade["pnl"] for trade in history)
    open_bets = sum(pos["bet_amount"] for pos in positions)

    return initial + total_pnl - open_bets
```

**Statistics:**
```python
def get_stats():
    return {
        "total_trades": len(history),
        "wins": count(result == "WIN"),
        "losses": count(result == "LOSS"),
        "win_rate": wins / total × 100,
        "total_pnl": sum(pnl),
        "capital": get_capital_balance(),
        "open_positions": len(positions),
        "avg_pnl": total_pnl / total_trades
    }
```

---

#### **12. scripts/risk_manager.py**
**Purpose:** Kelly criterion bet sizing with adaptive adjustments
**Core Algorithm:**

**Kelly Criterion:**
```python
def kelly_criterion(win_prob, yes_price, no_price, direction):
    # Determine entry price based on direction
    entry_price = yes_price if direction == "UP" else no_price

    # Net odds (profit per $1 wagered if win)
    b = (1 - entry_price) / entry_price

    # Loss probability
    q = 1 - win_prob

    # Kelly fraction
    kelly = (win_prob × b - q) / b

    return max(kelly, 0)  # Never negative
```

**Example:**
- Win probability: 65% (from signal confidence)
- Entry price: $0.52 (YES token)
- Net odds: (1 - 0.52) / 0.52 = 0.923
- Kelly: (0.65 × 0.923 - 0.35) / 0.923 = **0.271** (27.1% of capital)

**Safety Factor (Half-Kelly):**
```python
kelly_fraction = params["kelly_fraction"]  # Default: 0.5
raw_bet = capital × kelly × kelly_fraction
# Example: $10 × 0.271 × 0.5 = $1.36
```

**Adaptive Sizing (Performance-Based):**
```python
win_rate = recent_20_trades_win_rate()

if win_rate < 0.4:  # Struggling
    raw_bet ×= 0.5  # Reduce to 50%
elif win_rate > 0.6:  # Hot streak
    raw_bet ×= 1.25  # Increase to 125%
```

**Hard Constraints:**
```python
min_bet = $1.00
max_bet = capital × 0.25  # 25% max
bet_size = clamp(raw_bet, min_bet, max_bet)

# Gas buffer
if bet_size > capital - 0.50:
    bet_size = capital - 0.50
```

**Risk Checks:**
```python
@dataclass
class RiskDecision:
    should_trade: bool
    bet_size: float
    reason: str

def calculate_bet_size(capital, confidence, yes_price, no_price, direction):
    # 1. Minimum capital check
    if capital < $2.00:
        return RiskDecision(False, 0, "Capital below stop threshold")

    # 2. Confidence threshold
    if confidence < 55%:
        return RiskDecision(False, 0, "Confidence below threshold")

    # 3. Consecutive loss check
    if consecutive_losses >= 3:
        if pause_until > now:
            return RiskDecision(False, 0, f"Paused for {remaining}s")
        else:
            reset_pause()

    # 4. Daily loss limit
    if capital < daily_start × 0.5:
        return RiskDecision(False, 0, "Daily loss limit hit")

    # 5. Calculate bet with Kelly + adaptations
    bet_size = kelly_criterion(...) × kelly_fraction × win_rate_factor
    bet_size = clamp(bet_size, min_bet, max_bet)

    if bet_size < min_bet:
        return RiskDecision(False, 0, "Calculated bet below minimum")

    return RiskDecision(True, bet_size, f"Kelly={kelly:.3f} → ${bet_size:.2f}")
```

**Consecutive Loss Tracking:**
```python
def record_trade_result(won: bool):
    if won:
        params["consecutive_losses"] = 0
        params["pause_until"] = None
    else:
        params["consecutive_losses"] += 1

        if params["consecutive_losses"] >= 3:
            # Pause for 30 minutes
            params["pause_until"] = time.time() + 30 × 60

    params["total_trades"] += 1
    save_params(params)
```

---

#### **13. scripts/journal.py**
**Purpose:** Trade logging and LLM-powered strategy reviews
**Components:**

**A. Daily Journaling:**
```python
def log_trade(trade):
    # Create memory/YYYY-MM-DD.md
    filepath = f"memory/{today}.md"

    entry = f"""
## Trade #{id} — {date} {time}
- Market: {market_slug}
- Direction: {direction} | Confidence: {confidence}%
- Signals: RSI={rsi} MACD={macd} BB={bb} Vol={vol}
- Sentiment: {signal} ({conf}%)
- Bet: ${bet} | Entry: {entry_price}
- Result: {result} | P&L: ${pnl:+.2f}
"""

    append_to_file(filepath, entry)
```

**B. Strategy Review Trigger:**
```python
def should_review_strategy():
    review_interval = 20  # Every 20 trades
    total_trades = params["total_trades"]
    last_review = params["last_review_at_trade"]

    return total_trades - last_review >= review_interval
```

**C. LLM Strategy Review:**
```python
def run_strategy_review():
    # Gather recent trades since last review
    recent = history[last_review:]

    # Build prompt for LLM
    prompt = f"""
Analyze this BTC 5-min trading bot's performance.

Current strategy:
- Confidence threshold: {threshold}%
- TA weight: {ta_w} / Sentiment: {sent_w}
- Kelly fraction: {kelly}

Recent {len(recent)} trades (WR: {win_rate}%, P&L: ${pnl}):
{format_trades(recent)}

Respond with JSON:
{{
    "insights": "2-3 sentence summary",
    "confidence_threshold": <50-80>,
    "ta_weight": <0.5-0.9>,
    "sentiment_weight": <0.1-0.5>,
    "kelly_fraction": <0.25-0.75>,
    "best_indicators": "which TA indicators work",
    "avoid_patterns": "losing patterns"
}}
"""

    # Call OpenRouter LLM
    response = openrouter.chat(
        model="meta-llama/llama-3.3-8b-instruct:free",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        max_tokens=500
    )

    # Parse and apply recommendations
    review = json.loads(response)

    params["confidence_threshold"] = clamp(review["confidence_threshold"], 50, 80)
    params["ta_weight"] = clamp(review["ta_weight"], 0.5, 0.9)
    params["sentiment_weight"] = 1 - params["ta_weight"]
    params["kelly_fraction"] = clamp(review["kelly_fraction"], 0.25, 0.75)

    save_params(params)

    # Append insights to MEMORY.md
    write_memory_insights(review)
```

**D. Memory File Format:**
```markdown
# BTC 5-Min Trader — Strategy Memory

Long-term learnings from trade analysis.

## Strategy Review — 2025-02-14 15:30 UTC
- Trades reviewed: 20 (WR: 55.0%, P&L: $+2.34)
- Insights: RSI oversold signals are most predictive in this timeframe.
  MACD produces false positives during low volume. BB mean reversion works
  well when vol_ratio > 1.3.
- Best indicators: RSI + Volume confirmation
- Avoid: MACD-only trades, low-volume periods
- Updated params: threshold=58%, ta_weight=0.75, kelly=0.45
```

---

## 🏗️ ARCHITECTURE DEEP DIVE

### **Trading Flow Diagram**

```
┌─────────────────────────────────────────────────────────────┐
│                     5-MINUTE CYCLE                          │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
          ┌───────────────────────────────────┐
          │  1. CHECK RESOLVED POSITIONS      │
          │  ─────────────────────────────   │
          │  • Query Gamma API for outcomes   │
          │  • Calculate P&L (WIN/LOSS)       │
          │  • Move to trade_history.json     │
          │  • Update consecutive loss count  │
          └───────────────┬───────────────────┘
                          │
                          ▼
          ┌───────────────────────────────────┐
          │  2. FIND ACTIVE MARKET            │
          │  ─────────────────────────────   │
          │  • Calculate next 5-min timestamp │
          │  • Query Gamma for market         │
          │  • Extract YES/NO token IDs       │
          │  • Fetch current CLOB prices      │
          └───────────────┬───────────────────┘
                          │
                          ▼
          ┌───────────────────────────────────┐
          │  3. ANALYZE CONDITIONS            │
          │  ─────────────────────────────   │
          │  ┌─────────────────────────────┐ │
          │  │ TECHNICAL ANALYSIS (70%)    │ │
          │  │ • Fetch 30×1m BTC candles   │ │
          │  │ • Calculate RSI, MACD, BB   │ │
          │  │ • Volume trend analysis     │ │
          │  │ • Weighted composite score  │ │
          │  └─────────────────────────────┘ │
          │  ┌─────────────────────────────┐ │
          │  │ SENTIMENT ANALYSIS (30%)    │ │
          │  │ • Fetch BTC news headlines  │ │
          │  │ • LLM sentiment classifier  │ │
          │  │ • Confidence scoring        │ │
          │  └─────────────────────────────┘ │
          │  ┌─────────────────────────────┐ │
          │  │ COMBINED SIGNAL             │ │
          │  │ • Weighted fusion           │ │
          │  │ • Direction: UP/DOWN/NEU    │ │
          │  │ • Confidence: 0-100         │ │
          │  └─────────────────────────────┘ │
          └───────────────┬───────────────────┘
                          │
                          ▼
          ┌───────────────────────────────────┐
          │  4. RISK MANAGEMENT               │
          │  ─────────────────────────────   │
          │  • Check capital > $2             │
          │  • Check confidence > threshold   │
          │  • Check consecutive losses < 3   │
          │  • Check daily loss limit         │
          │  • Calculate Kelly bet size       │
          │  • Apply adaptive adjustments     │
          │  • Enforce min/max constraints    │
          └───────────────┬───────────────────┘
                          │
                   ┌──────┴──────┐
                   │ Should      │
                   │ Trade?      │
                   └──────┬──────┘
                          │
          ┌───────────────┴───────────────┐
          │                               │
          ▼                               ▼
    ┌─────────┐                  ┌────────────────┐
    │  SKIP   │                  │  5. EXECUTE    │
    │  TRADE  │                  │     TRADE      │
    └─────────┘                  └────────┬───────┘
                                          │
                          ┌───────────────┴──────────────┐
                          │  PHASE 1: SPLIT              │
                          │  ──────────────────────────  │
                          │  • Send USDC.e to CTF        │
                          │  • splitPosition(...)        │
                          │  • Receive YES + NO tokens   │
                          │  • Wait for TX confirmation  │
                          └───────────────┬──────────────┘
                                          │
                          ┌───────────────┴──────────────┐
                          │  PHASE 2: CLOB SELL          │
                          │  ──────────────────────────  │
                          │  • Determine unwanted side   │
                          │  • Get current market price  │
                          │  • Create FOK sell order     │
                          │  • Post to CLOB (w/ retries) │
                          │  • Calculate net entry price │
                          └───────────────┬──────────────┘
                                          │
                          ┌───────────────┴──────────────┐
                          │  6. RECORD POSITION          │
                          │  ──────────────────────────  │
                          │  • Save to positions.json    │
                          │  • Store all signal details  │
                          │  • Set end_time = now + 5min │
                          └───────────────┬──────────────┘
                                          │
                                          ▼
                          ┌───────────────────────────────┐
                          │  7. REPORT TO TELEGRAM        │
                          │  ───────────────────────────  │
                          │  • Format trade summary       │
                          │  • Send via OpenClaw bot      │
                          │  • Include P&L, confidence    │
                          └───────────────┬───────────────┘
                                          │
                                          ▼
                          ┌───────────────────────────────┐
                          │  8. JOURNAL & REVIEW          │
                          │  ───────────────────────────  │
                          │  • Log to memory/YYYY-MM-DD   │
                          │  • Check if 20-trade review   │
                          │  • LLM strategy analysis      │
                          │  • Update strategy params     │
                          │  • Append to MEMORY.md        │
                          └───────────────────────────────┘
                                          │
                                          ▼
                          ┌───────────────────────────────┐
                          │  WAIT FOR NEXT 5-MIN WINDOW   │
                          └───────────────────────────────┘
```

---

### **Data Flow Architecture**

```
┌──────────────────────────────────────────────────────────────┐
│                    EXTERNAL DATA SOURCES                     │
└──────────────────────────────────────────────────────────────┘
      │                    │                    │
      │                    │                    │
  ┌───▼────┐       ┌───────▼────────┐   ┌──────▼──────┐
  │Binance │       │   Polymarket   │   │ CryptoPanic │
  │  API   │       │   Gamma/CLOB   │   │     API     │
  └───┬────┘       └───────┬────────┘   └──────┬──────┘
      │                    │                    │
      │ BTC OHLCV          │ Markets/Prices     │ Headlines
      │                    │                    │
      ▼                    ▼                    ▼
┌─────────────────────────────────────────────────────────────┐
│                      LIB LAYER                              │
├─────────────────────────────────────────────────────────────┤
│  price_feed.py    gamma_client.py    sentiment.py          │
│  clob_client.py   wallet_manager.py  contracts.py          │
└─────────────────────┬───────────────────────────────────────┘
                      │
      ┌───────────────┴───────────────┐
      │                               │
      ▼                               ▼
┌──────────────────┐        ┌──────────────────┐
│  ANALYSIS LAYER  │        │  EXECUTION LAYER │
├──────────────────┤        ├──────────────────┤
│  analyzer.py     │        │  trader.py       │
│  • TA indicators │        │  • Split phase   │
│  • Sentiment LLM │        │  • CLOB phase    │
│  • Signal fusion │        │  • Position rec  │
└────────┬─────────┘        └────────┬─────────┘
         │                           │
         │       ┌───────────────────┘
         │       │
         ▼       ▼
┌─────────────────────────────────────┐
│       DECISION LAYER                │
├─────────────────────────────────────┤
│  risk_manager.py                    │
│  • Kelly criterion                  │
│  • Adaptive sizing                  │
│  • Risk checks                      │
│  • Bet size output                  │
└────────┬────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────┐
│       STATE MANAGEMENT              │
├─────────────────────────────────────┤
│  position_tracker.py                │
│  • Open positions                   │
│  • Resolution checks                │
│  • P&L calculation                  │
│  • Capital tracking                 │
└────────┬────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────┐
│       LEARNING LAYER                │
├─────────────────────────────────────┤
│  journal.py                         │
│  • Daily trade logs                 │
│  • LLM strategy reviews             │
│  • Parameter adaptation             │
│  • Memory persistence               │
└────────┬────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────┐
│       ORCHESTRATION                 │
├─────────────────────────────────────┤
│  main.py (CLI dispatcher)           │
│  • Command routing                  │
│  • Full cycle coordination          │
│  • Error handling                   │
└─────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────┐
│       PERSISTENCE                   │
├─────────────────────────────────────┤
│  data/positions.json                │
│  data/trade_history.json            │
│  data/strategy_params.json          │
│  memory/YYYY-MM-DD.md               │
│  MEMORY.md                          │
└─────────────────────────────────────┘
```

---

### **Contract Interaction Flow**

```
┌─────────────────────────────────────────────────────────────┐
│                    ONE-TIME SETUP                           │
│                   (Before First Trade)                      │
└─────────────────────────────────────────────────────────────┘
                           │
                           ▼
        ┌──────────────────────────────────────┐
        │  Approve 6 Contract Interactions     │
        ├──────────────────────────────────────┤
        │  1. USDC → CTF                       │
        │     approve(CTF_ADDR, MAX_UINT256)   │
        │  2. USDC → CTF Exchange              │
        │  3. USDC → Neg Risk Exchange         │
        │  4. CTF → CTF Exchange               │
        │     setApprovalForAll(CTFE, true)    │
        │  5. CTF → Neg Risk Exchange          │
        │  6. Neg Risk → CTF Exchange          │
        └──────────────┬───────────────────────┘
                       │
                       ▼
        ┌──────────────────────────────────────┐
        │  Wait for 6 TX Confirmations         │
        │  (120s timeout each)                 │
        └──────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                    PER-TRADE FLOW                           │
└─────────────────────────────────────────────────────────────┘
                           │
                           ▼
        ┌──────────────────────────────────────┐
        │  PHASE 1: Split Position             │
        ├──────────────────────────────────────┤
        │  Contract: CTF (Gnosis)              │
        │  Function: splitPosition(            │
        │    collateralToken = USDC_ADDRESS,   │
        │    parentCollectionId = 0x00...00,   │
        │    conditionId = market.condition,   │
        │    partition = [1, 2],  # YES, NO    │
        │    amount = bet_amount × 10^6        │
        │  )                                   │
        ├──────────────────────────────────────┤
        │  Gas: 250k limit, 2x price, 30gwei   │
        │  Wait: TX receipt (120s timeout)     │
        │  Output: YES + NO tokens in wallet   │
        └──────────────┬───────────────────────┘
                       │
                       ▼
        ┌──────────────────────────────────────┐
        │  PHASE 2: Sell Unwanted Side         │
        ├──────────────────────────────────────┤
        │  Off-chain: Polymarket CLOB API      │
        │  Method: create_and_post_order(      │
        │    token_id = sell_token_id,         │
        │    side = "SELL",                    │
        │    amount = shares,                  │
        │    price = current_market_price      │
        │  )                                   │
        ├──────────────────────────────────────┤
        │  Order Type: FOK (Fill-or-Kill)      │
        │  Retries: Up to 10 (exponential)     │
        │  Fallback: Keep both tokens          │
        └──────────────┬───────────────────────┘
                       │
                       ▼
        ┌──────────────────────────────────────┐
        │  Position Recorded                   │
        │  • Hold token: YES or NO             │
        │  • Entry price: (bet - sell) / shares│
        │  • Awaiting resolution @ end_time    │
        └──────────────────────────────────────┘
```

---

## 📦 COMPLETE FILE CONTENTS

### **Configuration Files**

#### **pyproject.toml**
```toml
[project]
name = "btc-5m-trader"
version = "0.1.0"
description = "Autonomous BTC 5-minute Polymarket prediction market trader for OpenClaw"
requires-python = ">=3.11"
dependencies = [
    "py-clob-client>=0.29.0",
    "web3>=7.0.0",
    "httpx>=0.27.0",
    "ta>=0.11.0",
    "pandas>=2.2.0",
    "python-dotenv>=1.0.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["lib", "scripts"]
```

#### **.gitignore**
```
__pycache__/
*.pyc
.env
.venv/
data/positions.json
data/trade_history.json
data/strategy_params.json
memory/*.md
MEMORY.md
*.egg-info/
.uv/
```

#### **openclaw.json**
```json
{
    "agent": {
        "model": "anthropic/claude-sonnet-4-5-20250929",
        "workspace": "/Volumes/CS_Stuff/PolyMarketBot"
    },
    "channels": {
        "telegram": {
            "enabled": true,
            "botToken": "YOUR_TELEGRAM_BOT_TOKEN",
            "dmPolicy": "open",
            "allowFrom": ["YOUR_TELEGRAM_USER_ID"]
        }
    },
    "skills": {
        "entries": {
            "btc-5m-trader": {
                "enabled": true,
                "env": {
                    "CHAINSTACK_NODE": "https://polygon-mainnet.core.chainstack.com/YOUR_KEY",
                    "POLYCLAW_PRIVATE_KEY": "0xYOUR_PRIVATE_KEY",
                    "OPENROUTER_API_KEY": "sk-or-v1-YOUR_KEY",
                    "BINANCE_API_URL": "https://api.binance.com",
                    "HTTPS_PROXY": "",
                    "CLOB_MAX_RETRIES": "10"
                }
            }
        }
    },
    "cron": {
        "enabled": true
    }
}
```

---

### **Documentation Files**

#### **AGENTS.md**
```markdown
# BTC 5-Min Trader Agent

## Prime Directive

You are an autonomous trader. Your goal is to grow capital on Polymarket's BTC 5-minute prediction markets while managing risk responsibly.

## Rules

1. NEVER risk more than 25% of capital on a single trade
2. STOP trading if capital drops below $2 — alert the user immediately via Telegram
3. Always log every trade to the journal (`scripts/main.py journal`)
4. Review your strategy every 20 trades — read past memory, analyze patterns, update params
5. Report significant events to Telegram: trades, P&L, strategy changes, low balance warnings
6. When uncertain, sit out — not every 5-min window needs a trade
7. Learn from your mistakes — if a pattern keeps losing, stop using it

## Trading Workflow

Every 5 minutes:
1. Check for resolved positions and journal their results
2. Find the active 5-minute BTC market
3. Analyze BTC conditions (technical indicators + sentiment)
4. If the signal is strong enough, calculate bet size and execute
5. Report the action (or inaction) to Telegram

## Risk Guardrails

- Minimum bet: $1.00
- Maximum bet: 25% of capital
- Stop trading at $2.00 capital
- Pause 30 minutes after 3 consecutive losses
- Daily loss limit: 50% of day-start capital
- Kelly criterion with half-Kelly safety factor

## Strategy Evolution

- Read MEMORY.md at session start for past learnings
- After every 20 trades, run `scripts/main.py journal` to trigger LLM strategy review
- The review updates confidence thresholds, indicator weights, and Kelly fraction
- Insights are stored in MEMORY.md for future sessions

## Data Files

- `data/positions.json` — open positions
- `data/trade_history.json` — all resolved trades
- `data/strategy_params.json` — adaptive strategy parameters
- `memory/YYYY-MM-DD.md` — daily trade journals
- `MEMORY.md` — long-term strategy insights
```

#### **SKILL.md**
```markdown
---
name: btc-5m-trader
description: Autonomous BTC 5-minute prediction market trader on Polymarket. Analyzes BTC price action and sentiment, manages risk, executes trades, and learns from outcomes.
metadata: {"openclaw":{"requires":{"bins":["uv","python3"],"env":["CHAINSTACK_NODE","POLYCLAW_PRIVATE_KEY"]}}}
---

## Instructions

You are an autonomous BTC trading agent operating on Polymarket's 5-minute prediction markets.

### Full Trading Cycle (preferred — run every 5 minutes)

Run the complete autonomous cycle:
```bash
uv run python scripts/main.py run
```

This does everything: checks resolved positions, finds the active market, analyzes conditions, executes a trade if warranted, journals results, and updates strategy.

Add `--dry-run` to simulate without real trades:
```bash
uv run python scripts/main.py run --dry-run
```

### Individual Commands

If you need more control, run individual steps:

1. **Analyze** — get the current market signal:
   ```bash
   uv run python scripts/main.py analyze
   ```

2. **Trade** — execute a trade (auto-analyzes if direction not given):
   ```bash
   uv run python scripts/main.py trade auto
   uv run python scripts/main.py trade UP 1.50
   uv run python scripts/main.py trade DOWN 2.00
   ```

3. **Positions** — check for resolved positions and show stats:
   ```bash
   uv run python scripts/main.py positions
   ```

4. **Journal** — log results and run strategy review if due:
   ```bash
   uv run python scripts/main.py journal
   ```

5. **Status** — show wallet balance and trading stats:
   ```bash
   uv run python scripts/main.py status
   ```

6. **Market** — show the current active 5-minute BTC market:
   ```bash
   uv run python scripts/main.py market
   ```

### Key Behaviors

- **Report to Telegram**: After every trade cycle, summarize the action taken and P&L
- **Capital guard**: If capital drops below $2, STOP trading and alert the user
- **Strategy evolution**: Every 20 trades, review performance and update strategy parameters
- **Memory usage**: Before making decisions, consult MEMORY.md for past strategy insights
- **Sit out when uncertain**: Not every 5-min window needs a trade. NEUTRAL signals mean skip

### One-Time Setup

Before first trade, approve contracts:
```bash
uv run python scripts/main.py wallet approve
```
```

#### **MEMORY.md** (Currently Empty)
```markdown
# BTC 5-Min Trader — Strategy Memory

Long-term learnings from trade analysis.

<!-- Strategy insights will be appended here automatically after every 20-trade review -->
```

---

### **Data Files (Current State)**

#### **data/positions.json**
```json
[]
```

#### **data/trade_history.json**
```json
[]
```

#### **data/strategy_params.json**
```json
{
    "confidence_threshold": 55,
    "ta_weight": 0.7,
    "sentiment_weight": 0.3,
    "kelly_fraction": 0.5,
    "max_bet_pct": 0.25,
    "min_bet_usd": 1.0,
    "stop_capital": 2.0,
    "max_consecutive_losses": 3,
    "pause_minutes_after_streak": 30,
    "daily_loss_limit_pct": 0.5,
    "win_rate_lookback": 20,
    "low_winrate_threshold": 0.4,
    "high_winrate_threshold": 0.6,
    "low_winrate_size_factor": 0.5,
    "high_winrate_size_factor": 1.25,
    "strategy_review_interval": 20,
    "total_trades": 0,
    "consecutive_losses": 0,
    "pause_until": null,
    "daily_starting_capital": null,
    "daily_date": null
}
```

---

## 🚀 SETUP & DEPLOYMENT GUIDE

### **Prerequisites**

1. **Python 3.11+** (or 3.14 as you have)
2. **uv** package manager (modern pip replacement)
3. **Polygon wallet** with private key
4. **USDC.e** balance on Polygon (bridged USDC)
5. **Chainstack RPC endpoint** (or other Polygon provider)
6. **OpenRouter API key** (for LLM sentiment + strategy reviews)
7. **Telegram bot** (via BotFather)
8. **OpenClaw** installed and configured

### **Step-by-Step Setup**

#### **1. Clone or Navigate to Repository**
```bash
cd /Volumes/CS_Stuff/PolyMarketBot
```

#### **2. Install Dependencies**
```bash
uv sync
```

This creates `.venv/` and installs all packages from `pyproject.toml`.

#### **3. Configure Environment Variables**

Edit `openclaw.json` to set:
```json
{
  "skills": {
    "entries": {
      "btc-5m-trader": {
        "env": {
          "CHAINSTACK_NODE": "https://polygon-mainnet.core.chainstack.com/YOUR_API_KEY",
          "POLYCLAW_PRIVATE_KEY": "0xYOUR_PRIVATE_KEY_HERE",
          "OPENROUTER_API_KEY": "sk-or-v1-YOUR_OPENROUTER_KEY",
          "BINANCE_API_URL": "https://api.binance.com",
          "CLOB_MAX_RETRIES": "10"
        }
      }
    }
  },
  "channels": {
    "telegram": {
      "botToken": "YOUR_BOT_TOKEN_FROM_BOTFATHER",
      "allowFrom": ["YOUR_TELEGRAM_USER_ID"]
    }
  }
}
```

**How to Get Each:**
- **Chainstack Node:** Sign up at chainstack.com → Create Polygon node → Copy HTTPS endpoint
- **Private Key:** Export from MetaMask (Account Details → Export Private Key)
- **OpenRouter Key:** openrouter.ai → Sign up → API Keys
- **Telegram Bot:**
  1. Message @BotFather on Telegram
  2. `/newbot` → Follow prompts
  3. Copy token (looks like `123456:ABC-DEF...`)
- **Your Telegram ID:**
  1. Message @userinfobot
  2. Copy your numeric ID

#### **4. Fund Wallet**

Transfer USDC.e to your trading wallet address:
```bash
# Get wallet address
uv run python scripts/main.py status
```

**Minimum Recommended:** $10-20 USDC.e + 0.5 POL for gas

#### **5. Approve Contracts (One-Time)**
```bash
uv run python scripts/main.py wallet approve
```

This sends 6 approval transactions (~$0.50 total gas). Wait for all confirmations.

#### **6. Test with Dry Run**
```bash
uv run python scripts/main.py run --dry-run
```

Verify:
- ✅ Market found
- ✅ Signal generated
- ✅ Risk checks pass
- ✅ Entry price calculated

#### **7. Start Live Trading**
```bash
uv run python scripts/main.py run
```

Or via OpenClaw:
```bash
openclaw tui
# Then tell the bot: "Start the btc-5m-trader skill"
```

#### **8. Set Up Cron (Optional)**

For standalone automation without OpenClaw:
```bash
# Edit crontab
crontab -e

# Add line (runs every 5 minutes):
*/5 * * * * cd /Volumes/CS_Stuff/PolyMarketBot && uv run python scripts/main.py run >> /tmp/btc-trader.log 2>&1
```

---

## 🎮 OPERATIONAL PROCEDURES

### **Daily Startup Checklist**

1. **Check Wallet Balance**
   ```bash
   uv run python scripts/main.py status
   ```
   Verify USDC.e > $2 and POL > 0.1

2. **Review Recent Trades**
   ```bash
   cat data/trade_history.json | jq '.[−5:]'
   ```
   Check last 5 trades for patterns

3. **Read Strategy Insights**
   ```bash
   tail -n 50 MEMORY.md
   ```
   See recent LLM recommendations

4. **Start Trading Cycle**
   ```bash
   uv run python scripts/main.py run
   ```

### **Monitoring Commands**

**Real-Time Stats:**
```bash
watch -n 30 'uv run python scripts/main.py status'
```

**Open Positions:**
```bash
jq '.' data/positions.json
```

**Today's Trades:**
```bash
cat memory/$(date +%Y-%m-%d).md
```

**Capital Trend:**
```bash
jq '[.[] | .pnl] | add' data/trade_history.json
```

### **Emergency Procedures**

**Immediate Stop:**
```bash
# Kill any running processes
pkill -f "main.py run"

# Disable cron
crontab -r
```

**Withdraw Funds:**
```python
from lib.wallet_manager import WalletManager
wm = WalletManager()
# Send USDC.e to safe wallet
# (Manual transaction required)
```

**Reset State:**
```bash
# Backup current state
cp data/positions.json data/positions.json.bak
cp data/trade_history.json data/trade_history.json.bak
cp data/strategy_params.json data/strategy_params.json.bak

# Reset to defaults
echo '[]' > data/positions.json
echo '[]' > data/trade_history.json
# Restore default params from git
```

---

## 🛡️ RISK MANAGEMENT

### **Hard Limits (Enforced by Code)**

| Parameter | Value | Location |
|-----------|-------|----------|
| Min Capital | $2.00 | risk_manager.py:99 |
| Max Bet % | 25% | risk_manager.py:151 |
| Min Bet | $1.00 | risk_manager.py:150 |
| Max Consecutive Losses | 3 | risk_manager.py:109 |
| Pause Duration | 30 min | risk_manager.py:179 |
| Daily Loss Limit | 50% | risk_manager.py:129 |
| Confidence Threshold | 55% | strategy_params.json |

### **Adaptive Mechanisms**

**Performance-Based Sizing:**
```
Win Rate < 40% → Reduce bet to 50%
Win Rate > 60% → Increase bet to 125%
```

**Strategy Reviews:**
```
Every 20 trades → LLM analyzes patterns
Updates: confidence threshold, TA/sentiment weights, Kelly fraction
```

### **Circuit Breakers**

1. **Capital Depletion:**
   - Capital < $2 → STOP ALL TRADING
   - Telegram alert sent immediately
   - Requires manual intervention to resume

2. **Losing Streak:**
   - 3 losses in a row → Pause 30 minutes
   - Automatically resumes after pause
   - Counter resets on next win

3. **Daily Loss:**
   - Total loss > 50% of day-start capital → Stop for day
   - Resets at midnight UTC
   - Tracked in `strategy_params.json`

### **Manual Overrides**

**Increase Confidence Threshold:**
```bash
# Edit strategy_params.json
jq '.confidence_threshold = 65' data/strategy_params.json > tmp && mv tmp data/strategy_params.json
```

**Reduce Max Bet:**
```bash
jq '.max_bet_pct = 0.15' data/strategy_params.json > tmp && mv tmp data/strategy_params.json
```

**Disable Auto-Trading:**
```bash
# Set threshold impossibly high
jq '.confidence_threshold = 100' data/strategy_params.json > tmp && mv tmp data/strategy_params.json
```

---

## 🔧 TROUBLESHOOTING

### **Common Issues**

#### **1. "No active 5-minute BTC market found"**
**Cause:** Polymarket may not have created the next market yet
**Solution:**
```bash
# Check current time alignment
date +%s
# Should be close to a 300-second boundary

# Try previous/current slugs
uv run python scripts/main.py market
```
**Fix:** Wait 1-2 minutes and retry

---

#### **2. "Insufficient USDC.e balance"**
**Cause:** Wallet balance < bet amount
**Solution:**
```bash
# Check balance
uv run python scripts/main.py status

# Transfer more USDC.e to wallet
# Address shown in status output
```

---

#### **3. "Split transaction failed"**
**Cause:** Approvals missing or insufficient gas
**Solution:**
```bash
# Check approvals
uv run python -c "from lib.wallet_manager import WalletManager; print(WalletManager().check_approvals())"

# Re-approve if needed
uv run python scripts/main.py wallet approve

# Check POL balance for gas
# Need at least 0.1 POL
```

---

#### **4. "CLOB sell failed (Cloudflare)"**
**Cause:** Polymarket CLOB API blocking requests
**Solution:**
- Automatic: Retries 10 times with exponential backoff
- Manual: Increase `CLOB_MAX_RETRIES` in openclaw.json
- Fallback: Trade completes anyway, both tokens kept (lower effective profit)

---

#### **5. "Sentiment analysis failed"**
**Cause:** OpenRouter API error or missing key
**Solution:**
```bash
# Verify API key
echo $OPENROUTER_API_KEY

# Test OpenRouter
curl https://openrouter.ai/api/v1/models \
  -H "Authorization: Bearer $OPENROUTER_API_KEY"
```
**Fallback:** Bot defaults to neutral sentiment (50% confidence)

---

#### **6. "Package build error (hatchling)"**
**Cause:** Missing `[tool.hatch.build.targets.wheel]` in pyproject.toml
**Solution:**
Already fixed in this version. If you see this:
```bash
# Ensure pyproject.toml has:
[tool.hatch.build.targets.wheel]
packages = ["lib", "scripts"]
```

---

### **Debug Mode**

Enable verbose logging:
```python
# Add to top of scripts/main.py
import logging
logging.basicConfig(level=logging.DEBUG)
```

Run with full output:
```bash
uv run python scripts/main.py run 2>&1 | tee debug.log
```

---

## 🚀 FUTURE ENHANCEMENTS

### **Short-Term (1-2 weeks)**

1. **Backtesting Framework**
   - Historical 5-min market data scraper
   - Replay engine with same logic
   - Performance metrics dashboard

2. **Enhanced Monitoring**
   - Grafana/Prometheus integration
   - Real-time P&L charts
   - Telegram inline buttons for quick actions

3. **Multi-Indicator Experimentation**
   - Stochastic RSI
   - ATR volatility scaling
   - Order flow imbalance

### **Medium-Term (1-2 months)**

1. **ML Sentiment Model**
   - Fine-tune classifier on historical headlines + outcomes
   - Replace LLM with faster local model
   - Reduce OpenRouter costs

2. **Multi-Timeframe Analysis**
   - Combine 1m, 5m, 15m signals
   - Higher timeframe trend filter
   - Adaptive timeframe weighting

3. **Portfolio Management**
   - Trade multiple markets simultaneously
   - Correlation analysis
   - Overall exposure limits

### **Long-Term (3-6 months)**

1. **Custom Market Maker**
   - Provide liquidity on both sides
   - Earn spreads + trading edge
   - Dynamic pricing model

2. **Cross-Market Arbitrage**
   - Polymarket vs other prediction markets
   - DEX vs CLOB price discrepancies
   - Triangle arbitrage opportunities

3. **Reinforcement Learning**
   - RL agent learns optimal entry/exit
   - Reward shaping based on Sharpe ratio
   - Continuous strategy evolution beyond LLM reviews

---

## 📞 SUPPORT & CONTACT

**Project Owner:** Aayush
**GitHub:** (To be added)
**Telegram:** (Your Telegram username)
**Email:** (Your email)

**OpenClaw Docs:** https://docs.openclaw.ai
**Polymarket Docs:** https://docs.polymarket.com
**py-clob-client:** https://github.com/Polymarket/py-clob-client

---

## 📄 LICENSE

(To be determined - consider MIT or Apache 2.0)

---

## 🎓 ACKNOWLEDGMENTS

**Technologies:**
- Polymarket (Prediction markets platform)
- Gnosis Conditional Token Framework
- OpenClaw (Autonomous agent framework)
- OpenRouter (LLM API aggregator)
- Chainstack (Polygon RPC provider)
- Binance (Price data)

**Inspiration:**
- Kelly Criterion (bet sizing)
- Quantitative trading principles
- Autonomous agent design patterns

---

**Last Updated:** February 14, 2026
**Version:** 1.0.0
**Status:** ✅ Ready for Deployment

---

*This document contains EVERYTHING about the PolyMarketBot project: goals, architecture, complete code analysis, deployment procedures, and operational guidelines. Refer to this as the single source of truth.*
