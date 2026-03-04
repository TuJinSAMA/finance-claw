#!/usr/bin/env python3
"""
Backtesting script for trigger conditions.

This script tests trigger conditions against historical data to validate thresholds.
"""

import json
import argparse
from datetime import datetime, timedelta
from typing import Dict, List

from fetch_fred_data import (
    fetch_all_data as fetch_fred_all_data,
    calculate_weekly_rrp_average,
)
from fetch_yahoo_data import fetch_all_data as fetch_yahoo_all_data
from fetch_data import calculate_net_liquidity, calculate_yield_spread, DEFAULT_CONFIG


def backtest_period(start_date: str, end_date: str) -> Dict:
    """
    Run backtesting for a given date range.

    Args:
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format

    Returns:
        Dictionary with backtesting results
    """
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")

    total_weeks = int((end - start).days / 7)

    print(f"Fetching data for backtesting from {start_date} to {end_date}")

    historical_weeks = total_weeks + 12

    fred_data = fetch_fred_all_data(historical_weeks=historical_weeks)
    yahoo_data = fetch_yahoo_all_data(historical_weeks=historical_weeks)

    trigger_results = {
        "net_liquidity_weekly_drop": {
            "triggered_count": 0,
            "triggered_dates": [],
            "weekly_changes": [],
        },
        "sofr_critical": {"triggered_count": 0, "triggered_dates": [], "max_sofr": 0.0},
        "move_index_critical": {
            "triggered_count": 0,
            "triggered_dates": [],
            "max_move": 0.0,
        },
    }

    fed_weeks = fred_data["fed_total_assets"]

    for i in range(len(fed_weeks) - 1):
        current_week = fed_weeks[i]
        next_week = fed_weeks[i + 1]

        current_rrp = calculate_weekly_rrp_average(
            fred_data["on_rrp"], current_week["date"]
        )
        next_rrp = calculate_weekly_rrp_average(fred_data["on_rrp"], next_week["date"])

        current_tga = next(
            item for item in fred_data["tga"] if item["date"] == current_week["date"]
        )["value"]
        next_tga = next(
            item for item in fred_data["tga"] if item["date"] == next_week["date"]
        )["value"]

        current_net_liq = calculate_net_liquidity(
            current_week["value"], current_tga, (current_rrp or 0) * 1000
        )
        next_net_liq = calculate_net_liquidity(
            next_week["value"], next_tga, (next_rrp or 0) * 1000
        )

        weekly_change = ((next_net_liq - current_net_liq) / current_net_liq) * 100
        trigger_results["net_liquidity_weekly_drop"]["weekly_changes"].append(
            weekly_change
        )

        if (
            weekly_change
            < -DEFAULT_CONFIG["triggers"]["net_liquidity_weekly_drop_threshold"]
        ):
            trigger_results["net_liquidity_weekly_drop"]["triggered_count"] += 1
            trigger_results["net_liquidity_weekly_drop"]["triggered_dates"].append(
                next_week["date"]
            )

    if (
        fred_data["sofr"]["latest"]
        > DEFAULT_CONFIG["triggers"]["sofr_critical_threshold"]
    ):
        trigger_results["sofr_critical"]["triggered_count"] += 1
        trigger_results["sofr_critical"]["triggered_dates"].append(
            fred_data["sofr"]["date"]
        )

    trigger_results["sofr_critical"]["max_sofr"] = fred_data["sofr"]["latest"]

    if yahoo_data.get("move_index"):
        move_value = yahoo_data["move_index"]["latest"]
        trigger_results["move_index_critical"]["max_move"] = move_value

        if move_value > DEFAULT_CONFIG["triggers"]["move_index_critical_threshold"]:
            trigger_results["move_index_critical"]["triggered_count"] += 1
            trigger_results["move_index_critical"]["triggered_dates"].append(
                yahoo_data["move_index"]["date"]
            )

    if trigger_results["net_liquidity_weekly_drop"]["weekly_changes"]:
        liq_changes = trigger_results["net_liquidity_weekly_drop"]["weekly_changes"]
        trigger_results["net_liquidity_weekly_drop"]["max_drop_percent"] = round(
            min(liq_changes), 2
        )
        trigger_results["net_liquidity_weekly_drop"]["avg_drop_percent"] = (
            round(
                sum([c for c in liq_changes if c < 0])
                / len([c for c in liq_changes if c < 0]),
                2,
            )
            if any(c < 0 for c in liq_changes)
            else 0.0
        )

    result = {
        "backtest_period": {
            "start_date": start_date,
            "end_date": end_date,
            "total_weeks": total_weeks,
        },
        "trigger_results": trigger_results,
        "summary": {
            "total_triggers": sum(
                t["triggered_count"] for t in trigger_results.values()
            ),
            "warnings": trigger_results["net_liquidity_weekly_drop"]["triggered_count"],
            "criticals": (
                trigger_results["sofr_critical"]["triggered_count"]
                + trigger_results["move_index_critical"]["triggered_count"]
            ),
        },
    }

    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backtest Macro Liquidity Triggers")
    parser.add_argument(
        "--start-date", type=str, required=True, help="Start date in YYYY-MM-DD format"
    )
    parser.add_argument(
        "--end-date", type=str, required=True, help="End date in YYYY-MM-DD format"
    )

    args = parser.parse_args()

    result = backtest_period(args.start_date, args.end_date)
    print(json.dumps(result, indent=2))
