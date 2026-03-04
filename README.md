# finance-claw

OpenClaw 金融投资配置模板，包含多 agent 协作系统和专业投资分析 skills。

## 特性

- 🤖 **多 Agent 协作**: finance (财务分析), researcher (研究)
- 📊 **投资分析 Skills**:
  - `btc-bottom-fishing` - 比特币抄底模型
  - `macro-liquidity-monitor` - 宏观流动性监控
  - `market-emotion-eval` - 市场情绪评估
  - `us-stock-value-investing` - 美股价值投资分析
  - `usstock-emotion-monitor` - 美股市场情绪监控

## 快速开始

### 1. 一键安装

```bash
cd finance-claw
./SETUP.sh
```

安装脚本会：
- 复制 skills 到 `~/.openclaw/skills/`（不会覆盖已存在的 skills）
- 复制 agents 和 workspaces 配置

### 2. 配置

参考 `config/openclaw.json.template` 修改你的 `~/.openclaw/openclaw.json`，添加以下配置：

#### 配置 Main Agent

在你的 `main` agent 中添加以下配置，使其可以调用 finance 和 researcher agent：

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

#### 添加 Agents

在 `agents.list` 中添加 finance 和 researcher agent：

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

#### 配置 Telegram 账号

在 `channels.telegram.accounts` 中添加：

| 字段 | 说明 |
|------|------|
| `YOUR_TELEGRAM_BOT_TOKEN_FINANCE` | Finance Agent 的 Bot Token |
| `YOUR_TELEGRAM_BOT_TOKEN_LUUZH` | Researcher Agent 的 Bot Token |

获取 Bot Token: [@BotFather](https://t.me/BotFather)

#### 配置 API Keys

编辑 `~/.openclaw/skills/.env`，填入以下 API Key：

| API | 说明 | 注册地址 |
|-----|------|---------|
| FRED_API_KEY | 美联储经济数据 (免费) | [fred.stlouisfed.org](https://fred.stlouisfed.org/docs/api/api_key.html) |
| FMP_API_KEY | 财务数据 (免费/250次天) | [financialmodelingprep.com](https://financialmodelingprep.com/developer/docs/) |
| POLYGON_API_KEY | 市场数据 ($29/月) | [polygon.io](https://polygon.io/) |

### 3. 启动

```bash
openclaw gateway start
```

## 目录结构

```
finance-claw/
├── config/
│   └── openclaw.json.template   # 配置模板
├── skills/
│   ├── .env.example             # API Keys 模板
│   ├── btc-bottom-fishing/      # BTC 抄底模型
│   ├── macro-liquidity-monitor/ # 宏观流动性
│   ├── market-emotion-eval/     # 市场情绪
│   ├── us-stock-value-investing/# 价值投资
│   └── usstock-emotion-monitor/ # 美股情绪
├── agents/
│   ├── finance/                 # 财务 Agent
│   └── researcher/              # 研究 Agent
├── workspaces/
│   ├── finance/                 # 财务工作区
│   └── researcher/              # 研究工作区
├── SETUP.sh                     # 一键安装脚本
└── README.md
```

## 自定义

### 添加新的 Agent

1. 在 `agents/` 下创建新目录
2. 在 `workspaces/` 下创建对应工作区
3. 编辑 `openclaw.json` 添加 agent 配置

### 添加新的 Skill

1. 在 `skills/` 下添加 skill 目录
2. 编辑 `openclaw.json` 添加 skill 配置

## 许可证

MIT
