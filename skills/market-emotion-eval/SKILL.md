---
name: market-emotion-eval
description: "Evaluate market sentiment using CBOE VIX methodology for any underlying with an active options market. Use this skill when the user needs to: (1) Get current sentiment scores based on real-time implied volatility calculation from options chains, (2) Analyze fear and greed levels for indices (SPX, NDX, DJX), stocks (AAPL, TSLA), ETFs (SPY, QQQ), leveraged ETFs (TQQQ, UGL, UPRO), commodity ETFs (USO, GLD), or leveraged ETNs (GDXU), (3) Review historical sentiment trends, (4) Assess market mood based on CBOE VIX formula computed from options data via Polygon.io API, (5) Batch-analyze multiple tickers for cross-asset sentiment comparison. Supports any ticker with active options on Polygon.io. Automatically calibrates VIX-to-sentiment mapping based on leverage multiplier and asset class."
---

# Market Emotion Evaluation

## Overview

This skill provides unified sentiment analysis for any underlying with an active options market — indices (SPX, NDX, DJX), individual stocks (AAPL, TSLA, NVDA), ETFs (SPY, QQQ, IWM), **leveraged ETFs/ETNs** (TQQQ, UGL, GDXU, UPRO), and **commodity ETFs** (USO, GLD, SLV). Sentiment is computed using the **CBOE VIX methodology**: implied volatility is calculated from the underlying's options chain data via the official CBOE model-free formula, then mapped to a 0-100 sentiment score via sigmoid function, categorized into five levels: Extreme Fear, Fear, Neutral, Greed, and Extreme Greed.

For leveraged ETFs/ETNs, the VIX-to-sentiment mapping is **automatically calibrated** based on leverage multiplier and asset class, since a 3x leveraged ETF naturally has ~3x the implied volatility of its underlying index.

**Single entry point**: `get_sentiment.py` — pass any ticker code (or multiple tickers) to compute sentiment.

## Quick Start

### Prerequisites

Set your Polygon.io API key (required):

```bash
export POLYGON_API_KEY="your_api_key_here"
```

### Get Current Sentiment

```bash
# S&P 500 index (default)
python scripts/get_sentiment.py

# Individual stock
python scripts/get_sentiment.py AAPL --current

# ETF
python scripts/get_sentiment.py SPY --current

# Leveraged ETF (auto-calibrated for 3x leverage)
python scripts/get_sentiment.py TQQQ --current

# Commodity ETF
python scripts/get_sentiment.py USO --current

# Batch analysis — multiple tickers
python scripts/get_sentiment.py UGL GDXU TQQQ USO --current

# Batch analysis — comma-separated
python scripts/get_sentiment.py --batch UGL,GDXU,TQQQ,USO --current
```

### Get Historical Sentiment

Historical data is available for **all tickers** (three-tier priority):

```bash
# Tier 1: CBOE official VIX index
python scripts/get_sentiment.py SPX --historical --days 30
python scripts/get_sentiment.py NDX --historical --days 30

# Tier 2: Polygon historical options chain backtest
python scripts/get_sentiment.py TQQQ --historical --days 30
python scripts/get_sentiment.py USO --historical --days 30
```

### Get Both Current and Historical Data

```bash
python scripts/get_sentiment.py SPX
```

### Output in JSON Format

```bash
python scripts/get_sentiment.py AAPL --current --format json
```

### Pass API Key via Command Line

```bash
python scripts/get_sentiment.py TSLA --current --api-key YOUR_KEY
```

## How It Works

### CBOE VIX Calculation Method

Implied volatility is calculated from the underlying's options chain using the following steps:

1. **Select near-month and next-month options** (if near-month < 7 days to expiry, roll forward)
2. **Calculate forward price F** from put-call parity: `F = Strike + e^(RT) * (Call_mid - Put_mid)`
3. **Determine K0**: the first strike price below F
4. **Filter OTM options**: use puts below K0, calls above K0, average at K0; stop at two consecutive zero-bid strikes
5. **Compute sigma-squared for each month**: `sigma^2 = (2/T) * sum(dK_i / K_i^2 * e^(RT) * Q(K_i)) - (1/T) * (F/K0 - 1)^2`
6. **Time-weighted interpolation to 30 days**: `VIX = 100 * sqrt(weighted_variance * 365/30)`

### Options Chain Validation

After fetching the options chain, the system validates that each expiration month has at least 10 options with valid bid quotes. If the underlying's options market lacks sufficient liquidity, the calculation is rejected with a clear error message.

### VIX to Sentiment Score Mapping

The computed implied volatility is mapped to a 0-100 sentiment score using a sigmoid function. The mapping is **automatically calibrated** based on the ticker's leverage multiplier and asset class:

**Standard (SPX, 1x index, center=20):**

| IV Value | Sentiment Score | Classification |
|----------|----------------|----------------|
| ~10      | ~82            | Extreme Greed  |
| ~15      | ~68            | Greed          |
| ~20      | ~50            | Neutral        |
| ~25      | ~32            | Fear           |
| ~30      | ~18            | Extreme Fear   |

**Calibration for leveraged/commodity ETFs:**

| Ticker | Leverage | Asset Class | IV Center | Sigmoid Steepness |
|--------|----------|-------------|-----------|-------------------|
| SPX    | 1x       | index       | 20        | 0.15              |
| USO    | 1x       | commodity   | 25        | 0.12              |
| UGL    | 2x       | commodity   | 50        | 0.06              |
| TQQQ   | 3x       | equity      | 75        | 0.04              |
| GDXU   | 3x       | equity      | 75        | 0.04              |

The IV center = base_center × leverage. This ensures that a TQQQ IV of 75 maps to the same "Neutral" sentiment as SPX IV of 20.

### Fallback Mode (SPX Only)

When `ticker=SPX` and Polygon.io API is unavailable, the tool falls back to reading CBOE's official ^VIX closing price from Yahoo Finance. Other tickers have no fallback.

### Historical Data

Historical sentiment is available for **all tickers** via a three-tier priority system:

**Tier 1: CBOE Official VIX Index** (SPX, NDX, DJX)

| Ticker | Historical VIX | Source |
|--------|---------------|--------|
| SPX    | ^VIX          | Yahoo Finance |
| NDX    | ^VXN          | Yahoo Finance |
| DJX    | ^VXD          | Yahoo Finance |

**Tier 2: Polygon Historical Options Chain Backtest** (all other tickers with options)

For tickers without a published VIX index (TQQQ, USO, UGL, GDXU, AAPL, etc.), historical VIX is computed by reconstructing historical option chains from Polygon.io:

1. **Contracts API** (`as_of` parameter) retrieves all option contracts that existed on a given historical date
2. **Aggregates API** fetches each contract's closing price on that date
3. The reconstructed chain is fed into the **CBOE VIX formula** (same as real-time calculation)

Results are cached locally in `scripts/.cache/` to avoid redundant API calls. First run for 30 days takes ~3-5 minutes; subsequent runs return instantly from cache.

```bash
# TQQQ historical — uses Polygon backtest (Tier 2)
python scripts/get_sentiment.py TQQQ --historical --days 30

# USO historical — uses Polygon backtest (Tier 2)
python scripts/get_sentiment.py USO --historical --days 30
```

**Tier 3: Realized Volatility Estimation** (fallback when Polygon is unavailable)

If Polygon backtest fails (no API key, no options data, etc.), the system falls back to price-based realized volatility:

| Estimator   | Data Used    | Description                                     |
|-------------|-------------|--------------------------------------------------|
| close       | Close only  | Log-return standard deviation (simplest)          |
| parkinson   | High, Low   | Range-based, ~5x more efficient than close-to-close |
| yang-zhang  | OHLC        | Optimal unbiased estimator with overnight gap correction (default) |

```bash
# Force realized volatility with Parkinson estimator
python scripts/get_sentiment.py USO --historical --days 30 --rv-method parkinson
```

**Important**: Realized volatility (Tier 3) is a backward-looking measure of actual price movement, while VIX (Tier 1 & 2) is forward-looking implied volatility from options. The two are correlated but not identical. RV tends to lag IV during market stress events. Tier 2 (Polygon backtest) provides true implied volatility and is strongly preferred over Tier 3.

## Sentiment Score Classification

The composite score (0-100) is classified into five categories:

| Score Range | Category (CN) | Category (EN)  | Description                        |
|-------------|--------------|----------------|------------------------------------|
| 0-25        | 极度恐慌      | Extreme Fear   | Market in severe distress          |
| 25-45       | 恐慌          | Fear           | Market showing fear                |
| 45-55       | 中性          | Neutral        | Market balanced                    |
| 55-75       | 贪婪          | Greed          | Market showing greed               |
| 75-100      | 极度贪婪      | Extreme Greed  | Market in euphoria                 |

## Data Source

- **Polygon.io API** (primary): Real-time options chain snapshots + historical options chain reconstruction via Contracts API (`as_of`) and Aggregates API
- **Yahoo Finance** (fallback + historical): ^VIX/^VXN/^VXD closing prices, ^IRX for risk-free rate, historical OHLC prices for realized volatility

**Environment Variables:**
- `POLYGON_API_KEY`: Required for real-time calculation and historical Polygon backtest (Polygon.io Starter plan $29/month)

**Local Cache:**
- Historical option chain data is cached in `scripts/.cache/` as JSON files
- Cache key format: `{TICKER}_{DATE}_{suffix}.json`
- Delete `.cache/` directory to force re-fetch from API

## Installation

Install required Python packages:

```bash
pip install -r scripts/requirements.txt
```

Or manually:

```bash
pip install yfinance pandas numpy requests
```

## Command-Line Options

```
usage: get_sentiment.py [-h] [--batch BATCH] [--current] [--historical]
                        [--days DAYS] [--format {table,json}] [--api-key API_KEY]
                        [ticker ...]

positional arguments:
  ticker                Ticker code(s) (default: SPX), supports multiple
                        Indices:       SPX, NDX, DJX, RUT, OEX
                        Stocks:        AAPL, TSLA, NVDA, MSFT ...
                        ETFs:          SPY, QQQ, IWM, DIA ...
                        Leveraged ETF: TQQQ(3x), UPRO(3x), UGL(2x), UCO(2x) ...
                        Commodity ETF: USO, GLD, SLV ...
                        Leveraged ETN: GDXU(3x), BOIL(2x) ...

options:
  --batch BATCH         Batch analysis, comma-separated tickers (e.g. UGL,GDXU,TQQQ,USO)
  --current             Get current sentiment (real-time IV calculation)
  --historical          Get historical sentiment (all tickers supported)
  --days DAYS           Number of days for historical data (default: 30)
  --format {table,json} Output format: table or json (default: table)
  --api-key API_KEY     Polygon.io API Key (or set POLYGON_API_KEY env var)
```

## Example Output

### Current Sentiment (Table Format)

```
======================================================================
📊 AAPL 情绪指数 (Sentiment Index)
======================================================================

标的: AAPL
更新时间: 2026-02-15 10:30:00
计算方法: CBOE VIX methodology (computed from AAPL options)

隐含波动率 (IV): 28.35
情绪分数: 22.41/100
情绪分类: 极度恐慌 (Extreme Fear)

计算明细:
  ├─ 近月期权 (2026-03-07):
  │  ├─ 到期时间 T: 0.054795 年
  │  ├─ 远期价格 F: 232.15
  │  ├─ 基准行权价 K₀: 232
  │  ├─ σ: 0.281234
  │  └─ 使用期权数: 86
  ├─ 次月期权 (2026-04-04):
  │  ├─ 到期时间 T: 0.131507 年
  │  ├─ 远期价格 F: 232.80
  │  ├─ 基准行权价 K₀: 232
  │  ├─ σ: 0.285678
  │  └─ 使用期权数: 103
  └─ 无风险利率: 0.0485 (4.85%)
======================================================================
```

### Historical Data (SPX, Table Format)

```
======================================================================
📈 SPX 历史情绪指数（最近 10 天）
    数据来源: ^VIX 收盘价 → sigmoid 映射
======================================================================

        日期  情绪指数 情绪分类   VIX
2026-02-03 63.15   贪婪 16.42
2026-02-04 58.72   贪婪 17.85
2026-02-05 61.00   贪婪 17.10
...
======================================================================
```

### JSON Output

```json
{
  "ticker": "SPY",
  "timestamp": "2026-02-15 10:30:00",
  "score": 63.15,
  "sentiment_cn": "贪婪",
  "sentiment_en": "Greed",
  "vix": 16.42,
  "method": "CBOE VIX methodology (computed from SPY options)",
  "components": {
    "near_month": {
      "expiration": "2026-03-07",
      "T": 0.054795,
      "F": 598.23,
      "K0": 598,
      "sigma_squared": 0.02673,
      "sigma": 0.163521,
      "num_options": 156
    },
    "next_month": {
      "expiration": "2026-04-04",
      "T": 0.131507,
      "F": 598.51,
      "K0": 598,
      "sigma_squared": 0.02730,
      "sigma": 0.165234,
      "num_options": 173
    },
    "risk_free_rate": 0.0485
  }
}
```

## Use Cases

- Monitor sentiment for any underlying with active options before making investment decisions
- Track fear/greed cycles for indices (SPX, NDX, DJX) with historical data
- Compare implied volatility across different stocks and ETFs
- Identify market extremes for timing entry/exit points
- Integrate into automated trading systems for sentiment-based filters

## Limitations

- Requires internet connection to fetch market data
- Requires Polygon.io API key for **real-time** calculation and **historical Polygon backtest** ($29/month Starter plan)
- **Historical realized volatility (Tier 3) does NOT require API key** — uses Yahoo Finance price data
- **Only works for underlyings with active options markets on Polygon.io** — tickers without sufficient options liquidity (< 10 valid quotes) will be rejected for real-time mode
- SPX is the only ticker with a fallback mode (reads ^VIX from Yahoo Finance when API fails)
- Historical Polygon backtest (Tier 2) first run for 30 days requires ~3-5 minutes and ~9,000 API calls; cached afterward
- Realized volatility (Tier 3) is backward-looking and may lag implied volatility during market stress
- Polygon.io Starter plan provides 15-minute delayed data; Advanced plan ($199/month) for real-time
- Sentiment score is based on volatility only (does not include news, social media, etc.)

## Performance

- **Execution time**: ~10-15 seconds (real-time from Polygon API), ~3-5 seconds (Tier 1 historical/fallback)
- **Tier 2 historical**: ~3-5 minutes first run (30 days), instant from cache afterward
- **Dependencies**: yfinance, pandas, numpy, requests, mplfinance
- **Historical data**: Up to 365 days for all tickers

## Architecture

```
get_sentiment.py            Unified entry point, CLI, batch analysis, display logic
  ├── polygon_client.py     Polygon.io API client (real-time + historical options chain reconstruction + cache)
  ├── vix_calculator.py     CBOE VIX calculation engine (supports as_of for historical backtest)
  ├── volatility_estimator.py  Realized volatility estimators (Tier 3 fallback)
  ├── scripts/.cache/       Local JSON cache for historical option chain data
  └── yfinance              Fallback ^VIX (SPX only), risk-free rate (^IRX), historical price data
```
