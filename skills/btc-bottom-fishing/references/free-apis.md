# 免费 API 数据源

## 目录
1. [Yahoo Finance](#1-yahoo-finance)
2. [Alternative.me](#2-alternativeme)
3. [Blockchain.com](#3-blockchaincom)
4. [备用数据源](#4-备用数据源)

## 1. Yahoo Finance (via yfinance)

**用途**: BTC 价格、成交量、K线数据
**费用**: 免费，无需 API Key
**限制**: 偶尔被限速，建议间隔 1-2 秒

```python
import yfinance as yf
btc = yf.Ticker("BTC-USD")
daily = btc.history(period="6mo", interval="1d")
weekly = btc.history(period="2y", interval="1wk")
```

**可用字段**: Open, High, Low, Close, Volume
**支持周期**: 1m, 5m, 15m, 1h, 1d, 1wk, 1mo

## 2. Alternative.me

**用途**: Crypto Fear & Greed Index
**费用**: 完全免费，无需 API Key
**限制**: 无明确限制

```
GET https://api.alternative.me/fng/?limit=30&format=json
```

**响应示例**:
```json
{
  "data": [
    {"value": "25", "value_classification": "Extreme Fear", "timestamp": "1234567890"}
  ]
}
```

**value 范围**: 0 (Extreme Fear) - 100 (Extreme Greed)

## 3. Blockchain.com

**用途**: 链上数据（市值、难度、算力、流通量）
**费用**: 免费，无需 API Key
**限制**: 合理使用，无明确 rate limit

**常用端点**:

| 端点 | URL | 返回值 |
|------|-----|--------|
| 市值 | `api.blockchain.info/charts/market-cap?timespan=1days&format=json` | USD |
| 难度 | `api.blockchain.info/charts/difficulty?timespan=1days&format=json` | Difficulty |
| 算力 | `api.blockchain.info/charts/hash-rate?timespan=30days&format=json` | TH/s × 10^6 |
| 流通量 | `api.blockchain.info/charts/total-bitcoins?timespan=1days&format=json` | BTC |

**响应格式**:
```json
{
  "values": [{"x": 1234567890, "y": 12345.67}]
}
```

## 4. 备用数据源

### Mempool.space (免费)
- 难度、区块数据
- `GET https://mempool.space/api/v1/mining/difficulty-adjustments`

### CoinGecko (免费，有限速)
- 价格、市值
- `GET https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd&include_market_cap=true`
- 限制: 10-30 次/分钟

### Glassnode (付费，有免费层)
- 精确 MVRV、LTH 数据
- 免费层: 有限的链上指标，T+24h 延迟
- `https://api.glassnode.com/v1/metrics/market/mvrv`
- 需要注册获取 API Key

### CoinMetrics (付费，有社区版)
- 精确 Realized Cap
- 社区版免费: `https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics=CapRealUSD`
