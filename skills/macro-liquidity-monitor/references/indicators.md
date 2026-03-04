# Macro Liquidity Indicators

## Net Liquidity

**Formula**: Fed Total Assets - TGA - ON RRP

**Components**:
- Fed Total Assets (WALCL): Federal Reserve's total assets, includes securities holdings, loans, and other assets
- TGA (WTREGEN): Treasury General Account, US Treasury's operating account at the Fed
- ON RRP (RRPONTSYD): Overnight Reverse Repurchase Agreements, cash parked at the Fed by institutions

**Economic Significance**:
Net liquidity represents the amount of money flowing through the financial system. When net liquidity is high, there's ample cash available for asset purchases. When it contracts, markets face funding stress.

**Normal Range**: Historically $4-8 trillion (millions of USD)

**Weekly Change**: Measures short-term liquidity tightening. Drops >5% indicate significant liquidity withdrawal.

## SOFR (Secured Overnight Financing Rate)

**Source**: Federal Reserve Bank of New York

**Definition**: Interest rate for overnight loans collateralized by US Treasury securities

**Economic Significance**:
SOFR reflects the cost of borrowing cash overnight with Treasuries as collateral. It's the replacement for LIBOR and is the benchmark for short-term dollar funding.

**Normal Range**: 4-6% in current monetary policy environment (2024-2026)

**Interpretation**:
- SOFR > 5.5%: Extremely tight short-term funding conditions, signals restrictive monetary policy
- Rising SOFR: Liquidity tightening, potential headwind for risk assets
- Falling SOFR: Easing monetary conditions, supportive for risk assets

## MOVE Index (ICE BofAML MOVE Index)

**Source**: ICE BofAML

**Definition**: Options-implied volatility index for US Treasury securities (bond market VIX)

**Economic Significance**:
MOVE measures expected future volatility in US Treasury markets. It's analogous to the VIX for equities but focuses on bond market volatility.

**Normal Range**: 60-120 index points

**Interpretation**:
- MOVE > 130: High expected bond market volatility, significant uncertainty
- Rising MOVE: Increasing stress in Treasury markets, risk-off sentiment
- Low MOVE (< 70): Stable bond markets, low volatility expectations

## USDJPY (US Dollar to Japanese Yen)

**Source**: Federal Reserve Board

**Definition**: Exchange rate: Japanese Yen per 1 US Dollar

**Economic Significance**:
USDJPY is a major currency pair reflecting relative economic strength and monetary policy divergence between the US and Japan.

**Normal Range**: 140-160 (2024-2026)

**Interpretation**:
- Rising USDJPY: Dollar strengthening vs Yen, potential USD liquidity stress
- Falling USDJPY: Dollar weakening, potential yen carry trade unwinding

## Yield Spread (US2Y - JP2Y)

**Formula**: US 2-Year Treasury Yield - Japanese 2-Year Government Bond Yield

**Components**:
- US2Y (DGS2): 2-year US Treasury yield, reflects Fed policy expectations
- JP2Y (^JP2GB10): 2-year Japanese government bond yield, reflects BOJ policy expectations

**Economic Significance**:
This spread measures the interest rate differential between the US and Japan. Large positive spreads incentivize carry trades (borrowing in Yen, investing in USD).

**Normal Range**: 3-5% (2024-2026)

**Interpretation**:
- High spread (>4.5%): Strong dollar carry trade incentive, potential yen depreciation
- Narrowing spread: Convergence in monetary policy, potential USD weakness
- Negative spread: Unusual, suggests BOJ tightening while Fed easing

## Indicator Relationships

**Liquidity and Volatility**:
- Falling net liquidity → Often leads to rising MOVE (less cash, more volatility)
- Net liquidity drops >5% → Early warning for market stress

**Rates and Currencies**:
- Higher SOFR → Rising USDJPY (dollar strength)
- Yield spread widening → USDJPY tends to rise

**Volatility and Risk Assets**:
- MOVE > 130 → Bond market stress → Equity market volatility → Risk-off environment
