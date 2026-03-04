# 免费财务数据 API 参考

## 目录
1. [Financial Modeling Prep (FMP)](#financial-modeling-prep-fmp) — 推荐首选
2. [SEC EDGAR](#sec-edgar) — 无需 API Key
3. [数据源选择指南](#数据源选择指南)

---

## Financial Modeling Prep (FMP)

**推荐首选**：数据结构化程度最高，直接返回计算好的财务比率。

- **注册**: https://financialmodelingprep.com/developer/docs/
- **免费额度**: 250 次请求/天，5年历史数据
- **API Key**: 注册后获取，设置环境变量 `FMP_API_KEY`

### 关键端点

| 端点 | 用途 | URL |
|------|------|-----|
| Income Statement | 利润表（营收、净利润） | `/api/v3/income-statement/{ticker}?period=annual` |
| Balance Sheet | 资产负债表（资产、负债、权益） | `/api/v3/balance-sheet-statement/{ticker}?period=annual` |
| Cash Flow | 现金流量表（经营现金流、资本支出） | `/api/v3/cash-flow-statement/{ticker}?period=annual` |
| Financial Ratios | 财务比率（ROE 等已计算好） | `/api/v3/ratios/{ticker}?period=annual` |
| Company Profile | 公司概况（行业、市值、描述） | `/api/v3/profile/{ticker}` |

### 使用方式

```bash
# 设置 API Key
export FMP_API_KEY="your_key_here"

# 获取数据
python scripts/fetch_financials.py AAPL --api fmp --years 5
```

---

## SEC EDGAR

**备选方案**：完全免费，无需注册，但数据需要更多处理。

- **文档**: https://www.sec.gov/edgar/sec-api-documentation
- **限制**: 10 请求/秒，需提供 User-Agent
- **无需 API Key**

### 关键端点

| 端点 | 用途 | URL |
|------|------|-----|
| Company Tickers | Ticker → CIK 映射 | `https://www.sec.gov/files/company_tickers.json` |
| Company Facts | XBRL 财务数据 | `https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json` |
| Company Filings | 提交的报告列表 | `https://data.sec.gov/submissions/CIK{cik}.json` |

### 使用方式

```bash
# 无需 API Key
python scripts/fetch_financials.py AAPL --api edgar --years 5
```

### EDGAR 数据字段映射

| XBRL 标签 | 含义 |
|-----------|------|
| `NetIncomeLoss` | 净利润 |
| `Revenues` | 营收 |
| `StockholdersEquity` | 股东权益 |
| `Assets` | 总资产 |
| `Liabilities` | 总负债 |
| `NetCashProvidedByOperatingActivities` | 经营性现金流 |
| `PaymentsToAcquirePropertyPlantAndEquipment` | 资本支出 |

---

## 数据源选择指南

| 场景 | 推荐 | 理由 |
|------|------|------|
| 快速分析单只股票 | FMP | 数据结构化好，一次请求获取完整比率 |
| 批量分析（>250只/天） | EDGAR | 无日请求限制 |
| 无法注册 API Key | EDGAR | 完全免费无需注册 |
| 需要最新季度数据 | FMP | EDGAR 年报数据有延迟 |
| 需要公司描述/行业分类 | FMP | Profile 端点提供丰富元数据 |

### 用户手动提供数据

如果用户直接提供财报数据（如从年报 PDF 中提取），可跳过 API 获取步骤，直接构造如下 JSON 格式供 `analyze_value.py` 使用：

```json
{
  "ticker": "AAPL",
  "company_name": "Apple Inc.",
  "sector": "Technology",
  "industry": "Consumer Electronics",
  "annual_data": [
    {
      "year": "2024",
      "revenue": 383285000000,
      "net_income": 93736000000,
      "total_equity": 56950000000,
      "total_assets": 352583000000,
      "total_liabilities": 295633000000,
      "roe": 164.61,
      "debt_ratio": 83.85,
      "operating_cashflow": 110543000000,
      "capex": 9959000000,
      "free_cashflow": 100584000000,
      "fcf_to_net_income": 107.30
    }
  ]
}
```
