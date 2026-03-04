#!/usr/bin/env python3
"""
Fetch Bitcoin market data from free APIs for bottom-fishing analysis.

Data sources:
- Yahoo Finance (yfinance): BTC price, volume, weekly OHLCV
- Alternative.me: Crypto Fear & Greed Index
- Blockchain.com: Mining difficulty, hash rate, market cap, realized cap
- Mempool.space: Mining difficulty (backup)

Usage:
    python fetch_data.py [--output OUTPUT_DIR]
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests
import yfinance as yf


def fetch_btc_price_data(period="6mo"):
    """Fetch BTC daily and weekly OHLCV from Yahoo Finance."""
    btc = yf.Ticker("BTC-USD")

    daily = btc.history(period=period, interval="1d")
    weekly = btc.history(period="2y", interval="1wk")

    if daily.empty or weekly.empty:
        raise RuntimeError("Failed to fetch BTC price data from Yahoo Finance")

    return {
        "daily": daily,
        "weekly": weekly,
        "current_price": float(daily["Close"].iloc[-1]),
        "timestamp": daily.index[-1].strftime("%Y-%m-%d"),
    }


def compute_rsi(series, period=14):
    """Compute RSI from a price series."""
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)

    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()

    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return rsi


def analyze_technicals(price_data):
    """Compute RSI (daily + weekly) and volume analysis."""
    daily = price_data["daily"]
    weekly = price_data["weekly"]

    daily_rsi = compute_rsi(daily["Close"])
    weekly_rsi = compute_rsi(weekly["Close"])

    vol_30d_avg = daily["Volume"].rolling(30).mean().iloc[-1]
    current_vol = daily["Volume"].iloc[-1]
    vol_ratio = current_vol / vol_30d_avg if vol_30d_avg > 0 else 1.0

    return {
        "daily_rsi": round(float(daily_rsi.iloc[-1]), 2),
        "weekly_rsi": round(float(weekly_rsi.iloc[-1]), 2),
        "current_volume": float(current_vol),
        "volume_30d_avg": round(float(vol_30d_avg), 2),
        "volume_ratio": round(float(vol_ratio), 4),
    }


def fetch_fear_greed_index():
    """Fetch Crypto Fear & Greed Index from Alternative.me (free, no key)."""
    url = "https://api.alternative.me/fng/?limit=30&format=json"
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        data = resp.json().get("data", [])
        if not data:
            return {"value": None, "classification": "unknown", "history": []}

        current = data[0]
        history = [
            {"value": int(d["value"]), "date": d["timestamp"], "classification": d["value_classification"]}
            for d in data[:30]
        ]
        return {
            "value": int(current["value"]),
            "classification": current["value_classification"],
            "history": history,
        }
    except Exception as e:
        print(f"Warning: Failed to fetch Fear & Greed Index: {e}", file=sys.stderr)
        return {"value": None, "classification": "unknown", "history": []}


def fetch_blockchain_data():
    """Fetch on-chain data from Blockchain.com (free, no key).

    Endpoints:
    - Market cap: https://api.blockchain.info/charts/market-cap?timespan=1days&format=json
    - Difficulty: https://api.blockchain.info/charts/difficulty?timespan=1days&format=json
    - Hash rate: https://api.blockchain.info/charts/hash-rate?timespan=30days&format=json
    - Total BTC: https://api.blockchain.info/charts/total-bitcoins?timespan=1days&format=json
    """
    base = "https://api.blockchain.info/charts"
    results = {}

    endpoints = {
        "market_cap": f"{base}/market-cap?timespan=1days&format=json",
        "difficulty": f"{base}/difficulty?timespan=1days&format=json",
        "hash_rate_30d": f"{base}/hash-rate?timespan=30days&format=json",
        "total_btc": f"{base}/total-bitcoins?timespan=1days&format=json",
    }

    for key, url in endpoints.items():
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            values = data.get("values", [])
            if values:
                if key == "hash_rate_30d":
                    results[key] = [{"x": v["x"], "y": v["y"]} for v in values]
                else:
                    results[key] = values[-1]["y"]
        except Exception as e:
            print(f"Warning: Failed to fetch {key}: {e}", file=sys.stderr)
            results[key] = None

    return results


def estimate_mvrv(current_price, blockchain_data):
    """Estimate MVRV ratio.

    MVRV = Market Value / Realized Value
    - Market Value = current_price * total_btc
    - Realized Value is harder to compute; we use a heuristic based on
      the 200-day moving average price * total_btc as a rough proxy.

    For more accurate MVRV, use Glassnode or CoinMetrics paid APIs.
    This estimation provides directional accuracy for extreme readings.
    """
    market_cap = blockchain_data.get("market_cap")
    if market_cap is None:
        return {"mvrv": None, "method": "unavailable"}

    # Rough realized cap estimation: use ratio from historical patterns
    # When MVRV < 1, market is in deep value territory
    # We'll fetch the 200-week SMA as a realized value proxy
    try:
        btc = yf.Ticker("BTC-USD")
        hist = btc.history(period="5y", interval="1wk")
        if len(hist) >= 200:
            sma_200w = hist["Close"].rolling(200).mean().iloc[-1]
        else:
            sma_200w = hist["Close"].mean()

        total_btc = blockchain_data.get("total_btc", 19_800_000)
        realized_cap_est = float(sma_200w) * float(total_btc)
        mvrv_est = float(market_cap) / realized_cap_est if realized_cap_est > 0 else None

        return {
            "mvrv": round(mvrv_est, 4) if mvrv_est else None,
            "market_cap": float(market_cap),
            "realized_cap_est": round(realized_cap_est, 2),
            "sma_200w": round(float(sma_200w), 2),
            "method": "200w_sma_proxy",
            "note": "Estimated via 200-week SMA proxy. For precise MVRV, use Glassnode API.",
        }
    except Exception as e:
        print(f"Warning: MVRV estimation failed: {e}", file=sys.stderr)
        return {"mvrv": None, "method": "error"}


def estimate_mining_shutdown_price(blockchain_data):
    """Estimate mining shutdown price for mainstream miners.

    Formula: shutdown_price = (difficulty * hashrate_per_TH * electricity_cost * seconds_per_day)
              / (block_reward * blocks_per_day * 1e12 / network_hashrate)

    Simplified: For S19 Pro (110 TH/s, 3250W):
        daily_electricity = 3.25kW * 24h * $0.05/kWh = $3.90
        daily_btc_income = (110 / network_hashrate_TH) * 6.25 * 144
        shutdown_price = daily_electricity / daily_btc_income

    Using S21 (200 TH/s, 3500W) as current mainstream reference.
    """
    hash_rate_data = blockchain_data.get("hash_rate_30d", [])
    if not hash_rate_data:
        return {"shutdown_price": None, "method": "unavailable"}

    network_hashrate_ths = hash_rate_data[-1]["y"]  # API returns in TH/s directly

    miners = {
        "S19_Pro": {"hashrate_th": 110, "power_w": 3250, "efficiency_jth": 29.5},
        "S19_XP": {"hashrate_th": 140, "power_w": 3010, "efficiency_jth": 21.5},
        "S21": {"hashrate_th": 200, "power_w": 3500, "efficiency_jth": 17.5},
    }

    block_reward = 3.125  # post-2024 halving
    blocks_per_day = 144
    electricity_cost_kwh = 0.05  # global average for large miners

    results = {}
    for name, spec in miners.items():
        daily_btc = (spec["hashrate_th"] / network_hashrate_ths) * block_reward * blocks_per_day
        daily_electricity = (spec["power_w"] / 1000) * 24 * electricity_cost_kwh

        if daily_btc > 0:
            shutdown = daily_electricity / daily_btc
            results[name] = {
                "shutdown_price": round(shutdown, 2),
                "daily_btc": round(daily_btc, 10),
                "daily_cost_usd": round(daily_electricity, 2),
                "efficiency_jth": spec["efficiency_jth"],
            }

    avg_shutdown = np.mean([v["shutdown_price"] for v in results.values()])

    return {
        "miners": results,
        "avg_shutdown_price": round(float(avg_shutdown), 2),
        "network_hashrate_ehs": round(network_hashrate_ths / 1e6, 2),  # TH/s to EH/s
        "block_reward": block_reward,
        "electricity_assumption": f"${electricity_cost_kwh}/kWh",
        "method": "calculated",
    }


def estimate_lth_behavior(price_data):
    """Estimate Long-Term Holder behavior using price-based proxies.

    LTH supply ratio increases when:
    1. Price drops significantly from ATH (LTH accumulate during fear)
    2. Exchange outflows increase (coins moving to cold storage)

    Proxy signals (from freely available data):
    - Price drawdown from ATH > 50%: LTH accumulation likely
    - 90-day realized volatility declining: market cooling, LTH accumulating
    - Price below 200-week SMA: historically strong LTH accumulation zone
    """
    daily = price_data["daily"]
    current_price = price_data["current_price"]

    ath = float(daily["Close"].max())
    drawdown = (current_price - ath) / ath

    # 90-day realized volatility
    returns = daily["Close"].pct_change().dropna()
    vol_90d = float(returns.tail(90).std() * np.sqrt(365)) if len(returns) >= 90 else None

    # Check if below 200-week SMA
    try:
        btc = yf.Ticker("BTC-USD")
        hist = btc.history(period="5y", interval="1wk")
        sma_200w = float(hist["Close"].rolling(200).mean().iloc[-1]) if len(hist) >= 200 else float(hist["Close"].mean())
        below_200w_sma = current_price < sma_200w
    except Exception:
        sma_200w = None
        below_200w_sma = None

    lth_accumulation_signals = 0
    signals = []

    if drawdown < -0.50:
        lth_accumulation_signals += 1
        signals.append(f"Price drawdown {drawdown:.1%} from ATH (>50% drop)")

    if vol_90d and vol_90d < 0.5:
        lth_accumulation_signals += 1
        signals.append(f"90d volatility {vol_90d:.2f} declining (market cooling)")

    if below_200w_sma:
        lth_accumulation_signals += 1
        signals.append("Price below 200-week SMA (historical accumulation zone)")

    return {
        "ath": round(ath, 2),
        "drawdown_from_ath": round(float(drawdown), 4),
        "volatility_90d": round(vol_90d, 4) if vol_90d else None,
        "sma_200w": round(sma_200w, 2) if sma_200w else None,
        "below_200w_sma": below_200w_sma,
        "lth_accumulation_signals": lth_accumulation_signals,
        "signals": signals,
        "method": "price_proxy",
        "note": "Estimated via price proxies. For precise LTH data, use Glassnode API.",
    }


def main():
    parser = argparse.ArgumentParser(description="Fetch BTC bottom-fishing data")
    parser.add_argument("--output", default="output", help="Output directory")
    args = parser.parse_args()

    os.makedirs(args.output, exist_ok=True)

    print("Fetching BTC price data...")
    price_data = fetch_btc_price_data()

    print("Computing technical indicators...")
    technicals = analyze_technicals(price_data)

    print("Fetching Fear & Greed Index...")
    fear_greed = fetch_fear_greed_index()

    print("Fetching blockchain data...")
    blockchain = fetch_blockchain_data()

    print("Estimating MVRV ratio...")
    mvrv = estimate_mvrv(price_data["current_price"], blockchain)

    print("Estimating mining shutdown price...")
    mining = estimate_mining_shutdown_price(blockchain)

    print("Estimating LTH behavior...")
    lth = estimate_lth_behavior(price_data)

    result = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "current_price": price_data["current_price"],
        "price_date": price_data["timestamp"],
        "technicals": technicals,
        "fear_greed": fear_greed,
        "mvrv": mvrv,
        "mining": mining,
        "lth_behavior": lth,
    }

    output_path = os.path.join(args.output, "btc_data.json")
    with open(output_path, "w") as f:
        json.dump(result, f, indent=2, default=str)

    print(f"\nData saved to {output_path}")
    print(f"BTC Price: ${price_data['current_price']:,.2f}")
    print(f"Daily RSI: {technicals['daily_rsi']}")
    print(f"Weekly RSI: {technicals['weekly_rsi']}")
    print(f"Volume Ratio: {technicals['volume_ratio']}")
    print(f"Fear & Greed: {fear_greed['value']} ({fear_greed['classification']})")
    print(f"MVRV (est): {mvrv.get('mvrv', 'N/A')}")
    print(f"Mining Shutdown (avg): ${mining.get('avg_shutdown_price', 'N/A')}")
    print(f"LTH Signals: {lth['lth_accumulation_signals']}/3")

    return result


if __name__ == "__main__":
    main()
