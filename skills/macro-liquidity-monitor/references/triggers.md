# Trigger Conditions

## Trigger 1: Net Liquidity Weekly Drop > 5%

**Type**: WARNING
**Threshold**: Weekly change < -5.0%
**Alert Message**: ⚠️ 预警: 净流动性单周下降5%以上

**Interpretation**:
A 5% weekly drop in net liquidity is a significant liquidity withdrawal event. This typically occurs when the Fed is actively draining reserves through quantitative tightening (QT) or the Treasury is issuing large amounts of debt.

**Historical Context**:
Net liquidity drops >5% often precede market corrections or volatility spikes. This indicator provides early warning before broader market stress becomes apparent.

**Severity**: WARNING - Monitor closely, prepare for potential market turbulence

## Trigger 2: SOFR > 5.5%

**Type**: CRITICAL
**Threshold**: SOFR > 5.5%
**Alert Message**: 🔴 减仓信号: SOFR突破5.5%

**Interpretation**:
SOFR above 5.5% indicates extremely tight short-term funding conditions. This level suggests the Federal Reserve has raised policy rates to restrictive levels, making borrowing expensive.

**Historical Context**:
When SOFR exceeds 5.5%, risk assets (stocks, high-yield bonds, crypto) typically face headwinds as funding costs are high. This often coincides with bearish equity markets.

**Severity**: CRITICAL - Reduce risk exposure immediately

## Trigger 3: MOVE Index > 130

**Type**: CRITICAL
**Threshold**: MOVE Index > 130.0
**Alert Message**: 🔴 止损信号: MOVE指数超过130

**Interpretation**:
MOVE Index above 130 indicates high expected volatility in US Treasury markets. This reflects significant uncertainty about future interest rates, inflation, or economic policy.

**Historical Context**:
MOVE readings above 130 historically occur during market stress events (e.g., banking crises, policy uncertainty, geopolitical shocks). These periods see sharp moves in bond prices and yields.

**Severity**: CRITICAL - Stop loss on risk assets immediately

## Trigger Severity Levels

### WARNING
**Actions**:
- Monitor market conditions closely
- Review portfolio risk exposure
- Prepare contingency plans
- Avoid adding new risk positions

**Indicators**:
- Net liquidity weekly drop >5%

### CRITICAL
**Actions**:
- Reduce risk asset exposure immediately
- Implement stop losses on existing positions
- Rotate to defensive assets (cash, Treasuries)
- Minimize new risk investments

**Indicators**:
- SOFR > 5.5%
- MOVE Index > 130

## Multiple Triggers

When multiple triggers fire simultaneously:
- **2+ CRITICAL**: Immediate risk reduction, exit risk positions
- **1 CRITICAL + 1 WARNING**: Reduce risk exposure, stay defensive
- **Multiple WARNING**: Prepare for volatility, avoid new risks
