---
name: btc-bottom-fishing
description: 比特币抄底模型分析工具。基于6大指标（RSI超跌、成交量萎缩、MVRV比率、恐慌指数、矿机关机价、长期持有者行为）量化评估BTC是否处于底部区间，输出抄底评级（强/中/弱）和建议仓位比例。使用场景：(1) 用户想判断当前BTC是否值得抄底 (2) 用户提供BTC市场数据进行底部分析 (3) 用户询问比特币是否超跌、是否到了买入时机 (4) 用户需要系统化的加密货币抄底决策框架 (5) 用户关注BTC链上数据和技术面的综合判断。触发关键词：比特币抄底、BTC底部、加密货币抄底、MVRV、恐慌指数、矿机关机价、BTC超跌、比特币买入时机。
---

# 比特币抄底模型

基于6大指标量化评估BTC底部信号，输出抄底评级和建仓策略。

## 分析流程

1. **获取数据** — 运行 `scripts/fetch_data.py` 从免费API获取全部数据
2. **分析评分** — 运行 `scripts/analyze_bottom.py` 计算6项指标并评级
3. **输出报告** — 抄底评级（强/中/弱/无）+ 建议仓位 + 分批策略

## Quick Start

```bash
cd scripts
pip install -r requirements.txt

# 获取数据
python fetch_data.py --output output

# 分析评分
python analyze_bottom.py output/btc_data.json

# JSON格式输出
python analyze_bottom.py output/btc_data.json --format json
```

无需任何 API Key，所有数据源均为免费。

## 6大指标

| # | 指标 | 触发条件 | 数据源 |
|---|------|---------|--------|
| 1 | RSI超跌 | 日线RSI<30 且 周线RSI<35 | Yahoo Finance |
| 2 | 成交量萎缩 | 当日量 < 30日均量 | Yahoo Finance |
| 3 | MVRV比率 | < 1.0 (市值<实现市值) | Blockchain.com + YF |
| 4 | 恐慌指数 | panic > 75 (FGI < 25) | Alternative.me |
| 5 | 矿机关机价 | 现价/关机价 < 1.2 | Blockchain.com |
| 6 | LTH行为 | ≥2/3代理信号触发 | Yahoo Finance |

## 触发规则

- **4+指标触发** → 分批建仓信号（评级：中，仓位15-30%）
- **5+指标触发** → 重仓抄底信号（评级：强，仓位30-50%）
- **3指标触发** → 观察信号（评级：弱，仓位5-15%）
- **<3指标** → 不建仓

## 输出报告模板

```
══════════════════════════════════════════════════
  比特币抄底模型分析报告
  BTC/USD: $XX,XXX
══════════════════════════════════════════════════

  抄底评级: 【强/中/弱/无】
  触发指标: N/6
  建议仓位: XX-XX%
  {操作建议}

──────────────────────────────────────────────────
  指标明细:
──────────────────────────────────────────────────
  ✅/❌ [K线技术指标] ...
  ✅/❌ [交易量] ...
  ✅/❌ [MVRV比率] ...
  ✅/❌ [恐慌指数] ...
  ✅/❌ [矿机关机价] ...
  ✅/❌ [长期持有者行为] ...

══════════════════════════════════════════════════
  建仓策略: (分批建仓具体方案)
══════════════════════════════════════════════════
```

## 数据源说明

所有数据源免费，无需API Key：

- **Yahoo Finance** (yfinance): BTC价格、成交量、K线
- **Alternative.me**: Crypto Fear & Greed Index
- **Blockchain.com**: 市值、算力、难度、流通量

MVRV 和 LTH 使用代理估算（200周SMA法）。如需精确链上数据，可接入 Glassnode 付费API。

详细API文档见 [references/free-apis.md](references/free-apis.md)。

## 指标阈值调整

不同市场环境下可微调阈值。详见 [references/indicators.md](references/indicators.md) 第7节"阈值调整指南"。

配置示例见 [assets/config.example.json](assets/config.example.json)。

## 资源索引

### scripts/
- **fetch_data.py**: 从免费API获取全部BTC数据，输出JSON
- **analyze_bottom.py**: 读取数据JSON，计算6项指标评分，输出报告
- **requirements.txt**: Python依赖

### references/
- **indicators.md**: 6大指标详细定义、历史验证、阈值调整指南
- **free-apis.md**: 免费API端点、参数、响应格式、备用数据源

### assets/
- **config.example.json**: 阈值和仓位配置示例

## 注意事项

- **免责声明**: 每份报告末尾附加风险提示，本模型不构成投资建议
- **MVRV精度**: 代理估算在极端区间方向性可靠，但绝对值可能偏差10-20%
- **数据延迟**: Fear & Greed 每日更新一次，链上数据可能有数小时延迟
- **减半周期**: 2024年减半后区块奖励为3.125 BTC，矿机关机价计算已更新
