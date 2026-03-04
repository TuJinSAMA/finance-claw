#!/bin/bash

# finance-claw 一键安装脚本
# 使用: ./SETUP.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OPENCLAW_DIR="$HOME/.openclaw"

echo "📦 finance-claw 安装脚本"
echo "========================"

# 1. 创建必要目录
echo "📁 创建目录结构..."
mkdir -p "$OPENCLAW_DIR/skills"
mkdir -p "$OPENCLAW_DIR/agents/finance"
mkdir -p "$OPENCLAW_DIR/agents/researcher"
mkdir -p "$OPENCLAW_DIR/workspace-finance"
mkdir -p "$OPENCLAW_DIR/workspace-researcher"

# 2. 复制 skills
echo "📦 复制 skills..."
for skill_dir in "$SCRIPT_DIR/skills"/*; do
    if [ -d "$skill_dir" ]; then
        skill_name=$(basename "$skill_dir")
        target_dir="$OPENCLAW_DIR/skills/$skill_name"
        if [ ! -d "$target_dir" ]; then
            cp -r "$skill_dir" "$target_dir"
            echo "  ✓ 已安装: $skill_name"
        else
            echo "  ⏭️  已存在，跳过: $skill_name"
        fi
    fi
done

if [ -f "$SCRIPT_DIR/skills/.env.example" ]; then
    if [ ! -f "$OPENCLAW_DIR/skills/.env" ]; then
        cp "$SCRIPT_DIR/skills/.env.example" "$OPENCLAW_DIR/skills/.env"
        echo "⚠️  请填写 ~/.openclaw/skills/.env 中的 API Keys"
    fi
fi

# 3. 复制 agents 配置
echo "🤖 复制 agents 配置..."
cp -r "$SCRIPT_DIR/agents/finance/agent/"* "$OPENCLAW_DIR/agents/finance/" 2>/dev/null || true
cp -r "$SCRIPT_DIR/agents/researcher/agent/"* "$OPENCLAW_DIR/agents/researcher/" 2>/dev/null || true

# 4. 复制 workspaces
echo "📂 复制 workspaces..."
cp -r "$SCRIPT_DIR/workspaces/finance/"* "$OPENCLAW_DIR/workspace-finance/"
cp -r "$SCRIPT_DIR/workspaces/researcher/"* "$OPENCLAW_DIR/workspace-researcher/"

echo ""
echo "✅ 安装完成！"
echo ""
echo "📝 下一步："
echo "   1. 参考 config/openclaw.json.template 修改你的 ~/.openclaw/openclaw.json"
echo "   2. 编辑 ~/.openclaw/skills/.env，填入你的 API Keys"
echo "   3. 运行 openclaw gateway start 启动服务"
echo ""
