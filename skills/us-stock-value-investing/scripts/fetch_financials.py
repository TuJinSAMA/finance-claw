#!/usr/bin/env python3
"""
Fetch financial data from free APIs for value investing analysis.

Supports:
  - Financial Modeling Prep (FMP) — requires free API key from https://financialmodelingprep.com
  - SEC EDGAR — no API key needed (public data)

Usage:
    python fetch_financials.py <TICKER> [--api fmp|edgar] [--key YOUR_FMP_KEY] [--years 5]

Output: JSON file at output/<TICKER>_financials.json
"""

import argparse
import json
import os
import sys
import urllib.request
import urllib.error
from datetime import datetime

# Load .env from skill directory if exists
from pathlib import Path
_env_path = Path(__file__).parent.parent.parent / ".env"
if _env_path.exists():
    try:
        from dotenv import load_dotenv
        load_dotenv(_env_path)
    except ImportError:
        # python-dotenv not installed, try manual load
        if _env_path.exists():
            with open(_env_path) as ef:
                for line in ef:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, val = line.split('=', 1)
                        os.environ[key.strip()] = val.strip()


def fetch_fmp(ticker: str, api_key: str, years: int = 5) -> dict:
    """Fetch from Financial Modeling Prep (free tier: 250 req/day)."""
    base = "https://financialmodelingprep.com/api/v3"
    endpoints = {
        "income": f"{base}/income-statement/{ticker}?period=annual&limit={years}&apikey={api_key}",
        "balance": f"{base}/balance-sheet-statement/{ticker}?period=annual&limit={years}&apikey={api_key}",
        "cashflow": f"{base}/cash-flow-statement/{ticker}?period=annual&limit={years}&apikey={api_key}",
        "profile": f"{base}/profile/{ticker}?apikey={api_key}",
        "ratios": f"{base}/ratios/{ticker}?period=annual&limit={years}&apikey={api_key}",
    }

    data = {"ticker": ticker, "source": "fmp", "fetched_at": datetime.now().isoformat()}
    for name, url in endpoints.items():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ValueInvestingSkill/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                data[name] = json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            print(f"Warning: Failed to fetch {name}: HTTP {e.code}", file=sys.stderr)
            data[name] = []
        except Exception as e:
            print(f"Warning: Failed to fetch {name}: {e}", file=sys.stderr)
            data[name] = []

    return data


def fetch_edgar(ticker: str, years: int = 5) -> dict:
    """Fetch from SEC EDGAR (free, no key needed, 10 req/sec limit)."""
    import time

    headers = {"User-Agent": "ValueInvestingSkill/1.0 (research@example.com)"}
    data = {"ticker": ticker, "source": "edgar", "fetched_at": datetime.now().isoformat()}

    # Step 1: resolve ticker → CIK
    tickers_url = "https://efts.sec.gov/LATEST/search-index?q=%22" + ticker + "%22&dateRange=custom&startdt=2020-01-01&forms=10-K"
    try:
        lookup_url = f"https://efts.sec.gov/LATEST/search-index?q=%22{ticker}%22&forms=10-K"
        company_tickers_url = "https://www.sec.gov/files/company_tickers.json"
        req = urllib.request.Request(company_tickers_url, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            all_tickers = json.loads(resp.read().decode())

        cik = None
        for entry in all_tickers.values():
            if entry.get("ticker", "").upper() == ticker.upper():
                cik = str(entry["cik_str"]).zfill(10)
                data["company_name"] = entry.get("title", "")
                break

        if not cik:
            print(f"Error: Could not find CIK for {ticker}", file=sys.stderr)
            return data

        data["cik"] = cik
        time.sleep(0.15)

        # Step 2: fetch company facts
        facts_url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
        req = urllib.request.Request(facts_url, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            facts = json.loads(resp.read().decode())

        us_gaap = facts.get("facts", {}).get("us-gaap", {})

        key_metrics = [
            "NetIncomeLoss", "Revenues", "StockholdersEquity",
            "Assets", "Liabilities", "LongTermDebt",
            "OperatingCashFlow", "NetCashProvidedByOperatingActivities", "NetCashProvidedByUsedInOperatingActivities",
            "CapitalExpenditure", "PaymentsToAcquirePropertyPlantAndEquipment",
            "ReturnOnEquity",
        ]

        extracted = {}
        for metric in key_metrics:
            if metric in us_gaap:
                units = us_gaap[metric].get("units", {})
                usd_data = units.get("USD", units.get("USD/shares", []))
                # Handle both frame-based and end-date-based entries
                annual = []
                for e in usd_data:
                    if e.get("form") != "10-K":
                        continue
                    frame = e.get("frame")
                    end = e.get("end", "")
                    # Accept frame starting with CY or derive from end date
                    if frame and (frame.startswith("CY") or "CY" in frame):
                        annual.append(e)
                    elif end and len(end) >= 4:
                        # Include entries with end date but no frame
                        annual.append(e)
                # Deduplicate by year, preferring frame-based entries
                seen_years = {}
                for e in annual:
                    frame = e.get("frame", "")
                    end = e.get("end", "")[:4] if e.get("end") else ""
                    year = frame[2:6] if frame and (frame.startswith("CY") or "CY" in frame) else end
                    if year and year not in seen_years:
                        seen_years[year] = e
                    elif year in seen_years and frame and (frame.startswith("CY") or "CY" in frame):
                        # Prefer frame-based entry
                        seen_years[year] = e
                annual = list(seen_years.values())
                annual.sort(key=lambda x: x.get("frame", x.get("end", "")), reverse=True)
                extracted[metric] = annual[:years]

        data["facts"] = extracted

    except Exception as e:
        print(f"Error fetching EDGAR data: {e}", file=sys.stderr)

    return data


def extract_key_metrics(data: dict) -> dict:
    """Normalize raw API data into standardized metrics for analysis."""
    source = data.get("source", "")
    metrics = {"ticker": data["ticker"], "source": source, "annual_data": []}

    if source == "fmp":
        income = data.get("income", [])
        balance = data.get("balance", [])
        cashflow = data.get("cashflow", [])
        ratios = data.get("ratios", [])

        for i, inc in enumerate(income):
            year_data = {"year": inc.get("calendarYear", inc.get("date", "")[:4])}
            year_data["revenue"] = inc.get("revenue", 0)
            year_data["net_income"] = inc.get("netIncome", 0)
            year_data["gross_profit"] = inc.get("grossProfit", 0)
            year_data["operating_income"] = inc.get("operatingIncome", 0)

            if i < len(balance):
                bal = balance[i]
                equity = bal.get("totalStockholdersEquity", 0)
                total_assets = bal.get("totalAssets", 1)
                total_liabilities = bal.get("totalLiabilities", 0)
                year_data["total_equity"] = equity
                year_data["total_assets"] = total_assets
                year_data["total_liabilities"] = total_liabilities
                year_data["debt_ratio"] = round(total_liabilities / total_assets * 100, 2) if total_assets else 0
                year_data["roe"] = round(year_data["net_income"] / equity * 100, 2) if equity else 0

            if i < len(cashflow):
                cf = cashflow[i]
                ocf = cf.get("operatingCashFlow", 0)
                capex = abs(cf.get("capitalExpenditure", 0))
                year_data["operating_cashflow"] = ocf
                year_data["capex"] = capex
                year_data["free_cashflow"] = ocf - capex
                ni = year_data.get("net_income", 1)
                year_data["fcf_to_net_income"] = round((ocf - capex) / ni * 100, 2) if ni else 0

            metrics["annual_data"].append(year_data)

    elif source == "edgar":
        facts = data.get("facts", {})
        net_income_entries = facts.get("NetIncomeLoss", [])
        equity_entries = facts.get("StockholdersEquity", [])
        assets_entries = facts.get("Assets", [])
        liabilities_entries = facts.get("Liabilities", [])
        # Try multiple OCF keys
        ocf_entries = (facts.get("NetCashProvidedByUsedInOperatingActivities", []) or 
                       facts.get("NetCashProvidedByOperatingActivities", []) or
                       facts.get("OperatingCashFlow", []))
        capex_entries = facts.get("PaymentsToAcquirePropertyPlantAndEquipment", []) or facts.get("CapitalExpenditure", [])

        # Extract years from all entries
        years_data = {}
        
        def extract_year(frame, end):
            if frame and "CY" in frame:
                # Handle both CY2023 and CY2023Q4I formats
                import re
                m = re.search(r'CY(\d{4})', frame)
                if m:
                    return m.group(1)
            if end:
                return end[:4]
            return None

        # Get all unique years from net income
        for e in net_income_entries:
            year = extract_year(e.get("frame", ""), e.get("end", ""))
            if year and year not in years_data:
                years_data[year] = {"year": year}

        for year in sorted(years_data.keys(), reverse=True):
            year_data = years_data[year]

            def get_val(entries, year):
                # First try frame like CY2025Q4I
                for e in entries:
                    frame = e.get("frame", "")
                    if frame and "CY" + year in frame:
                        return e.get("val", 0)
                # Fallback: try end date
                for e in entries:
                    end = e.get("end", "")
                    if end.startswith(year):
                        return e.get("val", 0)
                return 0

            ni = get_val(net_income_entries, year)
            eq = get_val(equity_entries, year)
            assets = get_val(assets_entries, year)
            liab = get_val(liabilities_entries, year)
            ocf = get_val(ocf_entries, year)
            capex = abs(get_val(capex_entries, year))

            year_data["net_income"] = ni
            year_data["total_equity"] = eq
            year_data["total_assets"] = assets
            year_data["total_liabilities"] = liab
            year_data["roe"] = round(ni / eq * 100, 2) if eq else 0
            year_data["debt_ratio"] = round(liab / assets * 100, 2) if assets else 0
            year_data["operating_cashflow"] = ocf
            year_data["capex"] = capex
            year_data["free_cashflow"] = ocf - capex
            year_data["fcf_to_net_income"] = round((ocf - capex) / ni * 100, 2) if ni else 0

            metrics["annual_data"].append(year_data)

    profile = data.get("profile", [{}])
    if profile:
        p = profile[0] if isinstance(profile, list) else profile
        metrics["company_name"] = p.get("companyName", data.get("company_name", data["ticker"]))
        metrics["sector"] = p.get("sector", "")
        metrics["industry"] = p.get("industry", "")
        metrics["description"] = p.get("description", "")
        metrics["market_cap"] = p.get("mktCap", 0)

    return metrics


def main():
    parser = argparse.ArgumentParser(description="Fetch financial data for value investing analysis")
    parser.add_argument("ticker", help="Stock ticker symbol (e.g., AAPL)")
    parser.add_argument("--api", choices=["fmp", "edgar"], default="fmp", help="Data source (default: fmp)")
    parser.add_argument("--key", default=os.environ.get("FMP_API_KEY", ""), help="FMP API key (or set FMP_API_KEY env var)")
    parser.add_argument("--years", type=int, default=5, help="Years of data to fetch (default: 5)")
    parser.add_argument("--output", default=None, help="Output file path")
    args = parser.parse_args()

    ticker = args.ticker.upper()

    if args.api == "fmp" and not args.key:
        print("Error: FMP API key required. Use --key or set FMP_API_KEY env var.", file=sys.stderr)
        print("Get a free key at: https://financialmodelingprep.com/developer/docs/", file=sys.stderr)
        sys.exit(1)

    print(f"Fetching {args.years} years of data for {ticker} from {args.api}...")

    if args.api == "fmp":
        raw_data = fetch_fmp(ticker, args.key, args.years)
    else:
        raw_data = fetch_edgar(ticker, args.years)

    metrics = extract_key_metrics(raw_data)

    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    output_path = args.output or str(output_dir / f"{ticker}_financials.json")

    with open(output_path, "w") as f:
        json.dump(metrics, f, indent=2, ensure_ascii=False)

    print(f"Saved to {output_path}")
    print(f"Found {len(metrics.get('annual_data', []))} years of data")

    for yd in metrics.get("annual_data", []):
        print(f"  {yd.get('year')}: ROE={yd.get('roe', 'N/A')}%, Debt={yd.get('debt_ratio', 'N/A')}%, FCF/NI={yd.get('fcf_to_net_income', 'N/A')}%")


if __name__ == "__main__":
    main()
