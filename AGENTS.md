# AGENTS.md - Finance-Claw

项目：OpenClaw 金融投资分析系统配置参考模板。

## 项目说明

这是一个**配置模板项目**，不是独立运行的应用。用于展示如何将完整的金融投资分析多 Agent 系统配置迁移到 OpenClaw 实例中。

**项目目标**：让其他 Agent 理解如何在自己的 OpenClaw 环境中复用这套金融分析配置。

## 迁移步骤

### 1. 运行安装脚本

```bash
./SETUP.sh
```

此脚本会将配置复制到 `~/.openclaw` 目录：
- `skills/` → `~/.openclaw/skills/`（5个金融分析技能，**不会覆盖已存在的 skills**）
- `agents/*/` → `~/.openclaw/agents/*/agent/`（2个Agent配置：finance 和 researcher）
- `workspaces/*/` → `~/.openclaw/workspace*/`（2个工作区：finance 和 researcher）

**注意**：请手动参考 `config/openclaw.json.template` 修改你的 `~/.openclaw/openclaw.json` 配置文件。

### 2. 配置 Agent

参考 `config/openclaw.json.template` 修改你的 `~/.openclaw/openclaw.json`：

#### Main Agent 配置

在 `main` agent 中添加以下配置，使其可以调用新增的 finance 和 researcher agent：

```json
{
  "id": "main",
  "subagents": {
    "allowAgents": [
      "researcher",
      "finance"
    ]
  },
  "tools": {
    "allow": [
      "*"
    ]
  }
}
```

#### 添加 Agents 列表

在 `agents.list` 中添加：

```json
{
  "id": "researcher",
  "name": "researcher",
  "workspace": "/Users/你的用户名/.openclaw/workspace-researcher",
  "agentDir": "/Users/你的用户名/.openclaw/agents/researcher/agent"
},
{
  "id": "finance",
  "name": "finance",
  "workspace": "/Users/你的用户名/.openclaw/workspace-finance",
  "agentDir": "/Users/你的用户名/.openclaw/agents/finance/agent"
}
```

#### 添加 Bindings

在 `bindings` 中添加：

```json
{
  "agentId": "researcher",
  "match": {
    "channel": "telegram",
    "accountId": "researcher"
  }
},
{
  "agentId": "finance",
  "match": {
    "channel": "telegram",
    "accountId": "finance"
  }
}
```

#### 添加 Telegram 账号

在 `channels.telegram.accounts` 中添加：

```json
{
  "researcher": {
    "enabled": true,
    "dmPolicy": "pairing",
    "botToken": "YOUR_TELEGRAM_BOT_TOKEN_LUUZH",
    "groupPolicy": "allowlist",
    "streaming": "off"
  },
  "finance": {
    "enabled": true,
    "dmPolicy": "pairing",
    "botToken": "YOUR_TELEGRAM_BOT_TOKEN_FINANCE",
    "groupPolicy": "allowlist",
    "streaming": "off"
  }
}
```

### 3. 配置 API 密钥

编辑 `~/.openclaw/openclaw.json`，替换以下占位符：

| 配置项 | 说明 | 获取方式 |
|--------|------|---------|
| `YOUR_TELEGRAM_BOT_TOKEN_FINANCE` | Finance Agent的Bot Token | [@BotFather](https://t.me/BotFather) |
| `YOUR_TELEGRAM_BOT_TOKEN_LUUZH` | 另一个Bot Token | [@BotFather](https://t.me/BotFather) |
| `YOUR_GATEWAY_TOKEN` | Gateway认证Token | `openclaw devices list` 生成 |
| `YOUR_BRAVE_SEARCH_API_KEY` | Brave搜索API Key | [search.brave.com](https://search.brave.com/api) |

编辑 `~/.openclaw/skills/.env`，添加API密钥：

| API | 说明 | 注册地址 |
|-----|------|---------|
| `FRED_API_KEY` | 美联储经济数据（免费） | [fred.stlouisfed.org](https://fred.stlouisfed.org/docs/api/api_key.html) |
| `FMP_API_KEY` | 财务数据（免费250次/天） | [financialmodelingprep.com](https://financialmodelingprep.com/developer/docs/) |
| `POLYGON_API_KEY` | 市场数据（$29/月） | [polygon.io](https://polygon.io/) |

### 4. 启动 OpenClaw Gateway

```bash
openclaw gateway start
```

### 5. 验证技能已加载

```bash
openclaw skills list | grep -E "(btc-bottom|macro-liquidity|market-emotion|us-stock|usstock)"
```

应该显示5个 `✓ ready openclaw-managed` 的技能。

## 架构概览

### Agents（2个）

| Agent ID | 工作区 | 说明 |
|----------|--------|------|
| `researcher` | `~/.openclaw/workspace-researcher` | 研究Agent，负责市场研究 |
| `finance` | `~/.openclaw/workspace-finance` | 财务分析Agent，负责价值投资分析 |

### Skills（5个）

| Skill | 功能 | 触发关键词 |
|-------|------|-----------|
| `btc-bottom-fishing` | 比特币抄底模型 | 比特币抄底、MVRV、恐慌指数 |
| `macro-liquidity-monitor` | 宏观流动性监控 | 流动性、SOFR、MOVE指数 |
| `market-emotion-eval` | 市场情绪评估（VIX） | VIX、恐慌指数、期权波动率 |
| `us-stock-value-investing` | 美股价值投资分析 | 价值投资、ROE、护城河、财报分析 |
| `usstock-emotion-monitor` | 美股情绪监控 | 市场情绪、仓位建议、NAAIM |

### 技能测试

每个技能都是独立的 Python 脚本，可单独测试：

```bash
# 测试美股情绪监控
cd ~/.openclaw/skills/usstock-emotion-monitor/scripts
python fetch_all.py

# 测试价值投资分析
cd ~/.openclaw/skills/us-stock-value-investing/scripts
python fetch_financials.py AAPL --api edgar
python analyze_value.py output/AAPL_financials.json

# 测试BTC抄底模型
cd ~/.openclaw/skills/btc-bottom-fishing/scripts
python fetch_data.py
python analyze_bottom.py output/btc_data.json
```

## 代码风格指南

### 文件结构

- **Shebang**：可执行脚本使用 `#!/usr/bin/env python3`
- **模块文档字符串**：文件顶部完整文档说明用途、用法和数据来源
- **函数**：清晰的文档字符串，包含 Args 和 Returns 部分
- **入口点**：使用 `if __name__ == "__main__":`

### 导入顺序

```python
# 标准库优先
import argparse
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

# 第三方库在后
import requests
import pandas as pd
import numpy as np
```

### 类型提示

所有函数签名使用 `typing` 模块：
```python
def fetch_series(
    series_id: str, start_date: str, end_date: Optional[str] = None
) -> List[Dict]:
    """包含 Args/Returns 部分的文档字符串"""
```

### CLI 脚本

使用 `argparse` 处理命令行接口：
```python
def main():
    parser = argparse.ArgumentParser(description="脚本描述")
    parser.add_argument("ticker", help="股票代码")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--years", type=int, default=5)
    args = parser.parse_args()
```

### 错误处理

```python
try:
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    data = response.json()
except requests.exceptions.RequestException as e:
    print(f"获取数据错误: {e}", file=sys.stderr)
    return {}
```

### 环境变量

从 skill 目录的 `.env` 加载：
```python
from pathlib import Path
_env_path = Path(__file__).parent.parent.parent / ".env"
api_key = os.environ.get("FRED_API_KEY")
if not api_key:
    print("错误: FRED_API_KEY 未设置", file=sys.stderr)
```

### 输出格式化

- **JSON**：使用 `json.dumps(data, indent=2, ensure_ascii=False)`
- **文本**：使用 ASCII 边框字符（`═`、`─`、`║`、`╗`、`╝`）生成结构化报告
- **图标**：使用 Unicode 表情符号作为状态指示器（✅、❌、⚠️、ℹ️）
- **中文**：这是中文项目 - 用户可见消息使用中文

### 命名约定

- **函数**：`snake_case` - `fetch_series()`、`calculate_average()`
- **变量**：`snake_case` - `api_key`、`historical_weeks`
- **常量**：`UPPER_SNAKE_CASE` - `FRED_BASE_URL`、`DATA_SERIES`
- **类**：`PascalCase`（本项目很少使用）

### 代码组织

- **模块化函数**：每个函数只做一件事
- **辅助函数**：内部使用的前缀加下划线 `_`
- **常量**：在导入后定义在模块级别
- **主逻辑**：在 `main()` 函数中，由 `if __name__ == "__main__":` 调用

### 数据处理

```python
# 使用 pandas 处理时间序列数据
df = pd.DataFrame(records)
df["date"] = pd.to_datetime(df["date"], errors="coerce")
df = df.dropna().sort_values("date").set_index("date")

# 计算百分位数
percentile = float((combined < latest_val).sum() / len(combined) * 100)
```

### 目录结构模式

每个 skill 遵循以下结构：
```
skill-name/
├── SKILL.md              # OpenClaw技能描述（触发关键词、使用场景）
├── scripts/
│   ├── requirements.txt  # 依赖项
│   ├── fetch_*.py        # 数据获取
│   └── analyze_*.py      # 分析逻辑
└── output/               # 生成的文件
```

### 日志和消息

- **进度信息**：`print(f"正在获取数据...")`
- **警告**：`print(f"警告: {msg}", file=sys.stderr)`
- **错误**：`print(f"错误: {msg}", file=sys.stderr)`
- **结果**：输出到 stdout，错误输出到 stderr

### API 请求

```python
# 始终设置超时
response = requests.get(url, params=params, timeout=30)

# 设置 User-Agent
headers = {"User-Agent": "FinanceClaw/1.0"}
```

### 文件 I/O

```python
# 使用 Path 处理文件路径
output_dir = Path("output")
output_dir.mkdir(exist_ok=True)

# 写入 JSON 时使用 ensure_ascii=False 支持中文
with open(output_path, "w") as f:
    json.dump(data, f, indent=2, ensure_ascii=False)
```

### 注释

- 保持注释简短有意义
- 使用文档字符串记录函数
- 不为显而易见的代码添加行内注释

### 安全性

- 不要提交 `.env` 文件（使用 `.env.example`）
- 不要硬编码 API 密钥
- 使用 `print(..., file=sys.stderr)` 输出敏感信息
- 使用前验证外部数据

## 语言

这是中文项目。中文用于：
- 用户可见的消息和输出
- SKILL.md 文件中的文档
- 变量名和函数名保持英文

## 依赖项

查看每个 skill 的 `requirements.txt`：
- 通用：`requests>=2.31.0`、`pandas>=2.0.0`、`numpy>=1.24.0`
- 金融：`yfinance>=0.2.0`
- 可选：`python-dotenv` 用于 .env 加载（带回退机制）

## 需遵循的关键模式

1. **模块化设计**：数据获取与分析逻辑分离
2. **类型提示**：始终为函数参数和返回值添加
3. **错误处理**：捕获异常、打印有用消息、返回空值/None
4. **文档**：所有函数都有文档字符串，模块顶部有模块级文档字符串
5. **CLI 工具**：使用 argparse，支持文本和 JSON 输出格式
6. **幂等性**：脚本应可安全多次运行
7. **超时**：始终为网络请求指定超时（通常 30 秒）

## 相关文档

- [OpenClaw 官方文档](https://docs.openclaw.ai)
- [ClawHub 技能市场](https://clawhub.com)
- 项目内的 `workspaces/*/AGENTS.md` - 每个 Agent 的工作区说明
- 项目内的 `skills/*/SKILL.md` - 每个技能的详细说明
