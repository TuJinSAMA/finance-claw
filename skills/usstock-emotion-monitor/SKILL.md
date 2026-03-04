---
name: usstock-emotion-monitor
description: 美股市场情绪监控与仓位建议系统。追踪 5 个核心指标（NAAIM暴露指数、机构股票配置、CNN Fear & Greed 散户情绪、标普500远期PE、对冲基金杠杆率），综合评估市场情绪并输出仓位建议。使用场景：(1) 用户询问美股市场情绪或贪婪恐慌指标时 (2) 需要判断当前是否应该减仓或加仓时 (3) 需要监控机构/散户持仓情绪时 (4) 用户提到 NAAIM、Fear & Greed、远期PE、对冲基金杠杆率等关键词时
---

# 美股市场情绪监控

通过 5 个核心指标综合评估美股市场情绪，输出情绪评级（极度贪婪/贪婪/中性/恐慌/极度恐慌）和仓位建议。

## 快速使用

### 环境准备

```bash
pip install -r scripts/requirements.txt
export FRED_API_KEY="your_key_here"   # 在 https://fred.stlouisfed.org 免费注册
```

### 运行监控

```bash
python scripts/fetch_all.py           # 终端报告
python scripts/fetch_all.py --json    # JSON 输出
```

脚本并行采集 5 个指标数据，通常 10-30 秒完成。

## 监控指标

| 指标 | 数据源 | 更新频率 | 预警条件 |
|------|--------|----------|----------|
| NAAIM暴露指数 | NAAIM 官网 Excel | 每周 | 均值>80 且中位数>=95 |
| 机构股票配置 | FRED API (Z.1报告) | 季度 | 历史分位>=90% |
| 散户情绪 | CNN Fear & Greed | 每日 | 得分>=75 (贪婪) |
| 标普500远期PE | multpl.com | 每月 | >=22x |
| 对冲基金杠杆率 | OFR HF Monitor | 季度 | 历史分位>=85% |

## 评级逻辑

- 3+ 指标预警 → 极度贪婪（减仓信号）
- 5 指标全部预警 → 大幅减仓或对冲
- 多数指标处于低位 → 恐慌（逢低布局机会）

## 自定义与扩展

修改 `scripts/indicators/` 下各模块的阈值常量调整预警灵敏度。
修改 `scripts/engine.py` 中的 `GREED_RATINGS` / `FEAR_RATINGS` 调整评级规则。

- **阈值详情**: 参见 [references/thresholds.md](references/thresholds.md)
- **数据源 API 文档与故障排除**: 参见 [references/data_sources.md](references/data_sources.md)

## 依赖说明

所有数据源免费。唯一需要的凭证是 FRED API Key（免费注册）。
若未设置 FRED_API_KEY，机构配置指标将尝试网页抓取备选方案，或标记为数据缺失。
OFR API 完全开放，无需注册。
