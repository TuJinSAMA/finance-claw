# Data Sources

## FRED API (Federal Reserve Economic Data)

**Base URL**: https://api.stlouisfed.org/fred

**Authentication**: API key required (free registration at FRED)

**API Key Setup**:
1. Register for free API key: https://fred.stlouisfed.org/docs/api/api_key.html
2. Set environment variable: `export FRED_API_KEY=your_key_here`
3. For persistent setup, add to ~/.zshrc or ~/.bashrc

**Data Refresh Frequency**:
- Weekly data (Fed Assets, TGA): Released Wednesday
- Daily data (SOFR, Yields, Exchange Rates): Updated daily

**Rate Limits**:
- Free API key: 120 requests per minute
- Guest access: Not supported (API key required)

**Data Quality**:
- High reliability - official Federal Reserve data
- Timely - same-day updates for most series
- Revisions possible - minor adjustments to historical data

**Fetched Series**:
1. **WALCL** - Fed Total Assets (Weekly, Millions USD)
2. **WTREGEN** - Treasury General Account (Weekly, Millions USD)
3. **RRPONTSYD** - ON RRP (Daily, Billions USD)
4. **SOFR** - Secured Overnight Financing Rate (Daily, Percent)
5. **DGS2** - US 2-Year Treasury Yield (Daily, Percent)
6. **DEXJPUS** - USDJPY Exchange Rate (Daily)

**Known Issues**:
- None significant for free tier usage
- Occasional temporary outages during FRED releases

**Documentation**: https://fred.stlouisfed.org/docs/api/fred/

## Yahoo Finance (via yfinance)

**Library**: yfinance (Python wrapper for Yahoo Finance API)

**Authentication**: None required

**Data Refresh Frequency**:
- Daily updates (market days only)
- Delayed by 15-20 minutes for real-time data

**Data Quality**:
- Good reliability for major indices
- Free tier has rate limiting
- Some data may have gaps or errors

**Fetched Series**:
1. **^MOVE** - ICE BofAML MOVE Index (Daily)
2. **^JP2GB10** - Japanese 2-Year Government Bond Yield (Daily)

**Known Issues**:
- Yahoo Finance occasionally blocks requests from IP addresses
- Some obscure tickers may have incomplete data
- Real-time data requires paid subscription

**Documentation**: https://github.com/ranaroussi/yfinance

## Data Alignment

**Weekly vs Daily Data**:
- Net liquidity components: Weekly data (Fed Assets, TGA)
- ON RRP: Daily data converted to weekly average
- SOFR, Yields, Exchange Rates: Daily (latest value used)

**Date Handling**:
- Weekly data uses Wednesday as reference date
- Daily data aligned to latest available date
- Missing data points skipped gracefully

**Time Zones**:
- FRED: US Central Time (CST)
- Yahoo Finance: UTC

## Data Availability

**FRED Data**:
- Fed Assets (WALCL): Available since 2002
- TGA (WTREGEN): Available since 2003
- ON RRP (RRPONTSYD): Available since 2013
- SOFR: Available since 2018
- US 2Y Yield (DGS2): Available since 1976
- USDJPY (DEXJPUS): Available since 1971

**Yahoo Finance Data**:
- MOVE Index (^MOVE): Available since 2008
- JP 2Y Yield (^JP2GB10): Varies, generally available since the 2010s

**Gaps**:
- For periods before 2013, ON RRP data unavailable (use zero)
- For periods before 2018, SOFR unavailable (use proxy rates if needed)
