---
name: macro-liquidity-monitor
description: "Monitor macro liquidity indicators for financial markets. Use when tracking net liquidity, SOFR, MOVE index, USDJPY, and yield spreads to identify market stress signals. Automatically triggers alerts for: (1) Net liquidity weekly drop exceeding 5% (WARNING - liquidity tightening), (2) SOFR exceeding 5.5% (CRITICAL - reduce risk positions), (3) MOVE index exceeding 130 (CRITICAL - stop loss on risk assets). Use for daily monitoring of systemic liquidity conditions, backtesting historical trigger performance, and identifying risk-off market environments."
---

# Macro Liquidity Monitor

Monitor macro liquidity indicators to identify market stress and risk-off conditions.

## Quick Start

### Setup
```bash
# 1. Get FRED API key
#    Visit: https://fred.stlouisfed.org/docs/api/api_key.html

# 2. Install dependencies
cd scripts
pip install -r requirements.txt

# 3. Set API key
export FRED_API_KEY=your_api_key_here

# 4. Run monitoring
python3 fetch_data.py
```

### Backtesting
```bash
python3 backtest_triggers.py --start-date 2024-01-01 --end-date 2024-12-31
```

## Configuration

### Override Historical Weeks
```bash
python3 scripts/fetch_data.py --historical-weeks 24
```

### Specific Execution Date
```bash
python3 scripts/fetch_data.py --date 2026-02-20
```

## Indicators

| Indicator | Formula | Unit | Significance |
|-----------|----------|-------|--------------|
| Net Liquidity | Fed Assets - TGA - ON RRP | Millions USD | System cash flow |
| SOFR | Overnight rate (collateralized by Treasuries) | Percent | Short-term funding cost |
| MOVE Index | Bond market volatility index | Index points | Expected Treasury volatility |
| USDJPY | Yen per Dollar | Currency | USD strength indicator |
| Yield Spread | US2Y - JP2Y | Percent | Interest rate differential |

## Trigger Alerts

### WARNING
- **Net Liquidity Weekly Drop >5%**: "⚠️ 预警: 净流动性单周下降5%以上"
  - Action: Monitor closely, avoid new risks

### CRITICAL
- **SOFR >5.5%**: "🔴 减仓信号: SOFR突破5.5%"
  - Action: Reduce risk exposure immediately

- **MOVE Index >130**: "🔴 止损信号: MOVE指数超过130"
  - Action: Stop loss on risk assets

## Output Format

Returns structured JSON with indicators, alerts, and data status:

```json
{
  "timestamp": "2026-02-26T00:00:00Z",
  "execution_date": "2026-02-26",
  "historical_weeks": 12,
  "indicators": {...},
  "alerts": [...],
  "data_status": {...}
}
```

## Backtesting

Validate trigger thresholds against historical data to ensure they accurately identify market stress events. See [references/backtesting.md](references/backtesting.md) for a detailed guide.

## Data Sources

- **FRED API**: Fed Assets, TGA, ON RRP, SOFR, US Yields, USDJPY (free)
- **Yahoo Finance**: MOVE Index, Japanese 2Y Yield (free via yfinance)

See [references/data_sources.md](references/data_sources.md) for detailed source information.

## Resources

### scripts/
Executable Python scripts for data fetching and monitoring:

- **fetch_data.py**: Main orchestration script, runs full monitoring pipeline
- **fetch_fred_data.py**: Fetches data from FRED API
- **fetch_yahoo_data.py**: Fetches data from Yahoo Finance using yfinance
- **backtest_triggers.py**: Runs backtesting on historical data
- **requirements.txt**: Python dependencies (requests, yfinance, python-dateutil)

### references/
Documentation loaded as needed during execution:

- **indicators.md**: Detailed indicator definitions, formulas, and interpretation
- **triggers.md**: Complete trigger conditions, severity levels, and actions
- **data_sources.md**: FRED and Yahoo Finance documentation, data quality notes
- **backtesting.md**: Guide for running and interpreting backtesting results

### assets/
Configuration and templates:

- **config.example.json**: Example configuration with trigger thresholds and settings

## Alert Handling

See [references/triggers.md](references/triggers.md) for alert structure, severity-based actions, and multi-trigger response strategies.
