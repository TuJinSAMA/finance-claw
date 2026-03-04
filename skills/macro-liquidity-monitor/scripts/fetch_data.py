#!/usr/bin/env python3
"""
Main orchestration script for macro liquidity monitoring.

This script fetches data from FRED and Yahoo Finance, calculates indicators,
evaluates trigger conditions, and returns structured JSON output.

Usage:
    python scripts/fetch_data.py [--historical-weeks N] [--date YYYY-MM-DD]
"""

import json
import sys
import argparse
from datetime import datetime
from typing import Dict, List

from fetch_fred_data import (
    fetch_all_data as fetch_fred_all_data,
    calculate_weekly_rrp_average,
)
from fetch_yahoo_data import fetch_all_data as fetch_yahoo_all_data


DEFAULT_CONFIG = {
    "historical_weeks": 12,
    "triggers": {
        "net_liquidity_weekly_drop_threshold": 5.0,
        "sofr_critical_threshold": 5.5,
        "move_index_critical_threshold": 130.0,
    },
}


def calculate_net_liquidity(fed_assets: float, tga: float, on_rrp: float) -> float:
    """Calculate net liquidity: Fed Assets - TGA - ON RRP."""
    return fed_assets - tga - on_rrp


def calculate_yield_spread(us_2y: float, jp_2y: float) -> float:
    """Calculate US2Y-JP2Y yield spread."""
    return us_2y - jp_2y


def evaluate_triggers(indicators: Dict, config: Dict) -> List[Dict]:
    """Evaluate all trigger conditions."""
    alerts = []
    triggers = config["triggers"]

    net_liq_change = indicators["net_liquidity"]["weekly_change_percent"]
    if net_liq_change < -triggers["net_liquidity_weekly_drop_threshold"]:
        alerts.append(
            {
                "trigger": "net_liquidity_weekly_drop",
                "severity": "warning",
                "message": "⚠️ 预警: 净流动性单周下降5%以上",
                "current_value": round(net_liq_change, 2),
                "threshold": -triggers["net_liquidity_weekly_drop_threshold"],
                "details": f"Net liquidity dropped {abs(net_liq_change):.2f}% this week (current: ${indicators['net_liquidity']['current_value']:.0f}M)",
            }
        )

    sofr = indicators["sofr"]["current_value"]
    if sofr > triggers["sofr_critical_threshold"]:
        alerts.append(
            {
                "trigger": "sofr_critical",
                "severity": "critical",
                "message": "🔴 减仓信号: SOFR突破5.5%",
                "current_value": round(sofr, 2),
                "threshold": triggers["sofr_critical_threshold"],
            }
        )

    move = indicators["move_index"]["current_value"]
    if move > triggers["move_index_critical_threshold"]:
        alerts.append(
            {
                "trigger": "move_index_critical",
                "severity": "critical",
                "message": "🔴 止损信号: MOVE指数超过130",
                "current_value": round(move, 2),
                "threshold": triggers["move_index_critical_threshold"],
            }
        )

    return alerts


def main(historical_weeks: int = 12, execution_date: str = None):
    """Main execution function."""
    if execution_date:
        exec_date = datetime.strptime(execution_date, "%Y-%m-%d")
    else:
        exec_date = datetime.now()

    timestamp = exec_date.strftime("%Y-%m-%dT%H:%M:%SZ")

    fred_data = fetch_fred_all_data(historical_weeks=historical_weeks)
    yahoo_data = fetch_yahoo_all_data(historical_weeks=historical_weeks)

    latest_fed_week = fred_data["fed_total_assets"][-1]["date"]
    weekly_rrp_avg = calculate_weekly_rrp_average(fred_data["on_rrp"], latest_fed_week)

    current_fed_assets = fred_data["fed_total_assets"][-1]["value"]
    current_tga = fred_data["tga"][-1]["value"]
    current_rrp = weekly_rrp_avg * 1000 if weekly_rrp_avg else 0

    current_net_liq = calculate_net_liquidity(
        current_fed_assets, current_tga, current_rrp
    )

    if len(fred_data["fed_total_assets"]) >= 2:
        prev_week = fred_data["fed_total_assets"][-2]
        prev_rrp = calculate_weekly_rrp_average(fred_data["on_rrp"], prev_week["date"])
        prev_tga = fred_data["tga"][-2]["value"]
        prev_fed_assets = prev_week["value"]
        prev_rrp_millions = prev_rrp * 1000 if prev_rrp else 0

        prev_net_liq = calculate_net_liquidity(
            prev_fed_assets, prev_tga, prev_rrp_millions
        )
        weekly_change_percent = ((current_net_liq - prev_net_liq) / prev_net_liq) * 100
    else:
        weekly_change_percent = 0.0

    us_2y = fred_data["us_2y_yield"]["latest"]
    jp_2y = (
        yahoo_data["jp_2y_yield"]["latest"] if yahoo_data.get("jp_2y_yield") else 0.0
    )
    yield_spread = calculate_yield_spread(us_2y, jp_2y)

    indicators = {
        "net_liquidity": {
            "current_value": round(current_net_liq, 2),
            "unit": "millions_usd",
            "weekly_change_percent": round(weekly_change_percent, 2),
        },
        "sofr": {
            "current_value": round(fred_data["sofr"]["latest"], 2),
            "unit": "percent",
        },
        "move_index": {
            "current_value": round(yahoo_data["move_index"]["latest"], 2),
            "unit": "index_points",
        },
        "usdjpy": {
            "current_value": round(fred_data["usdjpy"]["latest"], 2),
            "unit": "yen_per_dollar",
        },
        "yield_spread_us2y_jp2y": {
            "current_value": round(yield_spread, 2),
            "unit": "percent",
        },
    }

    alerts = evaluate_triggers(indicators, DEFAULT_CONFIG)

    result = {
        "timestamp": timestamp,
        "execution_date": exec_date.strftime("%Y-%m-%d"),
        "historical_weeks": historical_weeks,
        "indicators": indicators,
        "alerts": alerts,
        "data_status": {
            "fred": "success",
            "yahoo_finance": "success",
            "last_update": exec_date.strftime("%Y-%m-%d"),
        },
    }

    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Macro Liquidity Monitor")
    parser.add_argument(
        "--historical-weeks",
        type=int,
        default=12,
        help="Number of weeks of historical data (default: 12)",
    )
    parser.add_argument(
        "--date",
        type=str,
        default=None,
        help="Execution date in YYYY-MM-DD format (default: today)",
    )

    args = parser.parse_args()

    result = main(historical_weeks=args.historical_weeks, execution_date=args.date)
    print(json.dumps(result, indent=2))
