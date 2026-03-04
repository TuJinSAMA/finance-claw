#!/usr/bin/env python3
"""
Fetch data from FRED API.

This module fetches economic and financial data from Federal Reserve Economic Data (FRED) API.
No API key required for limited usage.

Data series fetched:
- WALCL: Fed Total Assets (Weekly, Millions USD)
- WTREGEN: TGA - Treasury General Account (Weekly, Millions USD)
- RRPONTSYD: ON RRP - Overnight Reverse Repurchase Agreements (Daily, Billions USD)
- SOFR: Secured Overnight Financing Rate (Daily, Percent)
- DGS2: US 2-Year Treasury Yield (Daily, Percent)
- DEXJPUS: USDJPY Exchange Rate (Daily)
"""

import requests
import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional


FRED_BASE_URL = "https://api.stlouisfed.org/fred"

DATA_SERIES = {
    "fed_total_assets": "WALCL",
    "tga": "WTREGEN",
    "on_rrp": "RRPONTSYD",
    "sofr": "SOFR",
    "us_2y_yield": "DGS2",
    "usdjpy": "DEXJPUS",
}


def get_fred_api_key() -> Optional[str]:
    """
    Get FRED API key from environment variable.

    Priority:
    1. Environment variable FRED_API_KEY
    2. Returns None if not set

    Returns:
        API key string or None
    """
    return os.environ.get("FRED_API_KEY")


def fetch_series(
    series_id: str, start_date: str, end_date: Optional[str] = None
) -> List[Dict]:
    """
    Fetch a FRED series data.

    Args:
        series_id: FRED series ID (e.g., "WALCL")
        start_date: Start date in YYYY-MM-DD format
        end_date: Optional end date in YYYY-MM-DD format

    Returns:
        List of dictionaries with 'date' and 'value' keys
    """
    api_key = get_fred_api_key()
    if not api_key:
        print("ERROR: FRED_API_KEY environment variable not set")
        print("Please set it with: export FRED_API_KEY=your_api_key_here")
        return []

    url = f"{FRED_BASE_URL}/series/observations"
    params = {
        "series_id": series_id,
        "observation_start": start_date,
        "api_key": api_key,
        "file_type": "json",
    }

    if end_date:
        params["observation_end"] = end_date

    try:
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()

        if "observations" not in data:
            return []

        observations = []
        for obs in data["observations"]:
            if obs["value"] != ".":
                observations.append({"date": obs["date"], "value": float(obs["value"])})

        return observations

    except requests.exceptions.RequestException as e:
        print(f"Error fetching FRED series {series_id}: {e}")
        return []


def fetch_all_data(historical_weeks: int = 12) -> Dict:
    """
    Fetch all required FRED data series.

    Args:
        historical_weeks: Number of weeks of historical data to fetch

    Returns:
        Dictionary containing all fetched data
    """
    end_date = datetime.now()
    start_date = end_date - timedelta(weeks=historical_weeks)

    start_date_str = start_date.strftime("%Y-%m-%d")
    end_date_str = end_date.strftime("%Y-%m-%d")

    print(f"Fetching FRED data from {start_date_str} to {end_date_str}")

    result = {}

    for name, series_id in [("fed_total_assets", "WALCL"), ("tga", "WTREGEN")]:
        data = fetch_series(series_id, start_date_str, end_date_str)
        if data:
            result[name] = data[-historical_weeks:]
        else:
            print(f"Warning: No data fetched for {name}")

    for name, series_id in [("on_rrp", "RRPONTSYD")]:
        data = fetch_series(series_id, start_date_str, end_date_str)
        if data:
            result[name] = data
        else:
            print(f"Warning: No data fetched for {name}")

    for name, series_id in [
        ("sofr", "SOFR"),
        ("us_2y_yield", "DGS2"),
        ("usdjpy", "DEXJPUS"),
    ]:
        data = fetch_series(series_id, start_date_str, end_date_str)
        if data:
            latest = data[-1]
            result[name] = {"latest": latest["value"], "date": latest["date"]}
        else:
            print(f"Warning: No data fetched for {name}")

    return result


def calculate_weekly_rrp_average(
    rrp_data: List[Dict], week_date: str
) -> Optional[float]:
    """
    Calculate weekly average for ON RRP data.

    Args:
        rrp_data: List of daily RRP observations
        week_date: Week ending date (YYYY-MM-DD)

    Returns:
        Weekly average value or None if no data
    """
    week_start = datetime.strptime(week_date, "%Y-%m-%d") - timedelta(days=6)
    week_start_str = week_start.strftime("%Y-%m-%d")

    weekly_values = [
        obs["value"] for obs in rrp_data if week_start_str <= obs["date"] <= week_date
    ]

    if not weekly_values:
        return None

    return sum(weekly_values) / len(weekly_values)


if __name__ == "__main__":
    data = fetch_all_data(historical_weeks=12)
    print(json.dumps(data, indent=2))
