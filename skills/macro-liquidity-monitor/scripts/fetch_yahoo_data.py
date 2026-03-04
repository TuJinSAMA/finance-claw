#!/usr/bin/env python3
"""
Fetch data from Yahoo Finance using yfinance.

This module fetches financial market data from Yahoo Finance.

Data series fetched:
- ^MOVE: ICE BofAML MOVE Index (Daily)
- ^JP2GB10: Japanese 2-Year Government Bond Yield (Daily)
"""

import yfinance as yf
from datetime import datetime, timedelta
from typing import Dict, Optional


def fetch_yahoo_series(ticker: str, start_date: str, end_date: str) -> Optional[Dict]:
    """
    Fetch a Yahoo Finance series data.

    Args:
        ticker: Yahoo Finance ticker (e.g., "^MOVE")
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format

    Returns:
        Dictionary with 'latest' value and 'date', or None if error
    """
    try:
        print(
            f"Fetching Yahoo Finance data for {ticker} from {start_date} to {end_date}"
        )

        data = yf.download(ticker, start=start_date, end=end_date, progress=False)

        if data.empty:
            print(f"Warning: No data fetched for {ticker}")
            return None

        latest_close = data["Close"].iloc[-1]
        latest_date = data.index[-1].strftime("%Y-%m-%d")

        return {"latest": float(latest_close), "date": latest_date}

    except Exception as e:
        print(f"Error fetching Yahoo Finance series {ticker}: {e}")
        return None


def fetch_all_data(historical_weeks: int = 12) -> Dict:
    """
    Fetch all required Yahoo Finance data series.

    Args:
        historical_weeks: Number of weeks of historical data to fetch

    Returns:
        Dictionary containing all fetched data
    """
    end_date = datetime.now()
    start_date = end_date - timedelta(weeks=historical_weeks)

    start_date_str = start_date.strftime("%Y-%m-%d")
    end_date_str = end_date.strftime("%Y-%m-%d")

    result = {}

    move_data = fetch_yahoo_series("^MOVE", start_date_str, end_date_str)
    if move_data:
        result["move_index"] = move_data

    jp2y_data = fetch_yahoo_series("^JP2GB10", start_date_str, end_date_str)
    if jp2y_data:
        result["jp_2y_yield"] = jp2y_data

    return result


if __name__ == "__main__":
    import json

    data = fetch_all_data(historical_weeks=12)
    print(json.dumps(data, indent=2))
