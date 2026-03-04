# Backtesting Guide

## Overview

Backtesting validates trigger conditions against historical data to ensure they accurately identify market stress events. This helps verify that thresholds are appropriate and provides confidence in alert effectiveness.

## Running Backtesting

**Command**:
```bash
python scripts/backtest_triggers.py --start-date 2024-01-01 --end-date 2024-12-31
```

**Parameters**:
- `--start-date`: Start date in YYYY-MM-DD format (required)
- `--end-date`: End date in YYYY-MM-DD format (required)

**Output**: JSON report with trigger statistics

## Interpreting Backtesting Results

### Output Structure

```json
{
  "backtest_period": {
    "start_date": "2024-01-01",
    "end_date": "2024-12-31",
    "total_weeks": 52
  },
  "trigger_results": {
    "net_liquidity_weekly_drop": {
      "triggered_count": 3,
      "triggered_dates": ["2024-03-06", "2024-09-18", "2024-10-16"],
      "max_drop_percent": -7.2,
      "avg_drop_percent": -5.8
    },
    "sofr_critical": {
      "triggered_count": 0,
      "triggered_dates": [],
      "max_sofr": 4.8
    },
    "move_index_critical": {
      "triggered_count": 1,
      "triggered_dates": ["2024-10-28"],
      "max_move": 145.3
    }
  },
  "summary": {
    "total_triggers": 4,
    "warnings": 3,
    "criticals": 1
  }
}
```

### Key Metrics

**Triggered Count**: Number of times the trigger fired during the backtest period
**Triggered Dates**: Specific dates when conditions were met
**Max/Min Values**: Extremes observed during the period
**Weekly Changes**: Historical distribution of weekly net liquidity changes

## Validating Thresholds

### Net Liquidity Threshold

**Expected Behavior**:
- Should fire during significant liquidity withdrawals
- Should not fire frequently during normal market conditions
- Typical: 2-4 alerts per year

**Good Threshold Indicators**:
- Alerts correlate with market stress events
- Not too sensitive (excessive false positives)
- Not too insensitive (missed stress events)

**Adjustment Guidance**:
- **Too frequent alerts** (>6/year): Increase threshold to 6-7%
- **Too rare alerts** (<1/year): Decrease threshold to 3-4%

### SOFR Threshold

**Expected Behavior**:
- Should fire during tight monetary policy periods
- Should correlate with a high Fed Funds Rate
- Typical: 0-2 alerts per year

**Good Threshold Indicators**:
- Alerts coincide with Fed rate hikes
- Precede market corrections
- Not triggered during normal rate environments

**Adjustment Guidance**:
- **No alerts in high-rate environment**: Decrease to 5.0%
- **Frequent alerts**: Increase to 6.0%

### MOVE Index Threshold

**Expected Behavior**:
- Should fire during high volatility periods
- Should correlate with market crises
- Typical: 1-3 alerts per year

**Good Threshold Indicators**:
- Alerts precede significant market moves
- Not triggered during calm markets
- Correlate with VIX spikes

**Adjustment Guidance**:
- **Too sensitive**: Increase to 140-150
- **Not sensitive enough**: Decrease to 110-120

## Historical Backtesting Examples

### 2024 Backtesting
**Period**: Jan 1, 2024 - Dec 31, 2024
**Expected Results**:
- Net liquidity drops: 3-4 times (QT acceleration, debt ceiling events)
- SOFR alerts: 0-1 times (rate cut cycle beginning)
- MOVE alerts: 1-2 times (banking stress, elections)

### 2023 Backtesting
**Period**: Jan 1, 2023 - Dec 31, 2023
**Expected Results**:
- Net liquidity drops: 4-5 times (aggressive QT)
- SOFR alerts: 2-3 times (rate hike cycle peak)
- MOVE alerts: 2-3 times (banking crisis in March)

## Using Backtesting Results

### Threshold Optimization
1. Run backtesting over multiple years
2. Compare trigger frequency to market events
3. Adjust thresholds for optimal balance of sensitivity and specificity
4. Re-run backtesting to validate changes

### Confidence Building
- Verify triggers fire at historically important market events
- Ensure no false alarms during stable periods
- Document edge cases for future reference

### Performance Tracking
- Track real-time trigger performance vs backtesting predictions
- Monitor for regime changes in market behavior
- Update thresholds if market structure changes
