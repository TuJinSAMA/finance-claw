#!/usr/bin/env python3
"""
美股市场情绪监控 - 主入口脚本

用法:
    python fetch_all.py              # 采集所有指标并生成报告
    python fetch_all.py --json       # 输出 JSON 格式
    FRED_API_KEY=xxx python fetch_all.py  # 设置 FRED API Key
"""

import sys
import json
import argparse
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))

from indicators import (
    fetch_naaim,
    fetch_institutional_allocation,
    fetch_retail_sentiment,
    fetch_forward_pe,
    fetch_hedge_fund_leverage,
)
from engine import evaluate


FETCHERS = [
    ("NAAIM暴露指数", fetch_naaim),
    ("机构股票配置", fetch_institutional_allocation),
    ("散户情绪(CNN)", fetch_retail_sentiment),
    ("标普500远期PE", fetch_forward_pe),
    ("对冲基金杠杆率", fetch_hedge_fund_leverage),
]


def collect_indicators() -> list[dict]:
    """并行采集所有指标"""
    results = []
    with ThreadPoolExecutor(max_workers=5) as executor:
        future_map = {}
        for name, fetcher in FETCHERS:
            future = executor.submit(fetcher)
            future_map[future] = name

        for future in as_completed(future_map):
            name = future_map[future]
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                results.append({
                    "name": name,
                    "value": None,
                    "alert": False,
                    "alert_reason": "",
                    "error": str(e),
                })

    order = [name for name, _ in FETCHERS]
    results.sort(key=lambda x: order.index(x["name"]) if x["name"] in order else 99)
    return results


def _format_value(detail: dict) -> str:
    """格式化指标数值"""
    val = detail.get("value")
    if val is None:
        return "N/A"
    unit = detail.get("unit", "")
    if unit == "%":
        return f"{val:.1f}%"
    if "PE" in detail["name"]:
        return f"{val:.1f}x"
    if "杠杆" in detail["name"]:
        return f"{val:.2f}x"
    if "CNN" in detail["name"]:
        rating = detail.get("rating", "")
        return f"{val:.0f}/100"
    return f"{val:.1f}"


def _status_icon(detail: dict) -> str:
    """状态图标"""
    if detail.get("error"):
        return "❓"
    if detail.get("alert"):
        return "⚠️"
    return "✅"


def print_report(rating, now: str):
    """打印终端报告"""
    w = 56

    print()
    print("╔" + "═" * w + "╗")
    title = f"美股市场情绪监控报告 {now}"
    print("║" + title.center(w) + "║")
    print("╠" + "═" * w + "╣")

    for d in rating.details:
        icon = _status_icon(d)
        val_str = _format_value(d)
        name = d["name"]

        if d.get("alert"):
            reason_short = d.get("alert_reason", "预警")
            if len(reason_short) > 18:
                reason_short = reason_short[:18] + "…"
            status = f"{icon} 预警"
        elif d.get("error"):
            status = f"{icon} 数据缺失"
        else:
            status = f"{icon} 正常"

        line = f" {name:<14} │ {val_str:>8} │ {status}"
        padding = w - _display_width(line)
        if padding < 0:
            padding = 0
        print("║" + line + " " * padding + "║")

    print("╠" + "═" * w + "╣")

    alert_line = f" 预警指标: {rating.alert_count}/{rating.total_count}"
    print("║" + alert_line + " " * (w - _display_width(alert_line)) + "║")

    level_line = f" 情绪评级: {rating.level}"
    print("║" + level_line + " " * (w - _display_width(level_line)) + "║")

    advice_line = f" 仓位建议: {rating.position_advice}"
    if _display_width(advice_line) > w:
        parts = _wrap_text(rating.position_advice, w - 12)
        first = f" 仓位建议: {parts[0]}"
        print("║" + first + " " * (w - _display_width(first)) + "║")
        for part in parts[1:]:
            cont = f"           {part}"
            print("║" + cont + " " * (w - _display_width(cont)) + "║")
    else:
        print("║" + advice_line + " " * (w - _display_width(advice_line)) + "║")

    print("╚" + "═" * w + "╝")

    has_alerts = [d for d in rating.details if d.get("alert")]
    if has_alerts:
        print("\n预警详情:")
        for d in has_alerts:
            print(f"  • {d['name']}: {d.get('alert_reason', '')}")

    has_errors = [d for d in rating.details if d.get("error")]
    if has_errors:
        print("\n数据获取异常:")
        for d in has_errors:
            print(f"  • {d['name']}: {d['error']}")

    print()


def _display_width(s: str) -> int:
    """计算字符串显示宽度（中文字符占2格）"""
    width = 0
    for ch in s:
        if ord(ch) > 0x7F:
            width += 2
        else:
            width += 1
    return width


def _wrap_text(text: str, max_width: int) -> list[str]:
    """按显示宽度换行"""
    parts = []
    current = ""
    current_width = 0
    for ch in text:
        ch_width = 2 if ord(ch) > 0x7F else 1
        if current_width + ch_width > max_width:
            parts.append(current)
            current = ch
            current_width = ch_width
        else:
            current += ch
            current_width += ch_width
    if current:
        parts.append(current)
    return parts


def to_json(rating) -> dict:
    """转为 JSON 可序列化的 dict"""
    return {
        "timestamp": datetime.now().isoformat(),
        "level": rating.level,
        "alert_count": rating.alert_count,
        "total_count": rating.total_count,
        "position_advice": rating.position_advice,
        "indicators": [
            {
                "name": d["name"],
                "value": d["value"],
                "alert": d["alert"],
                "alert_reason": d.get("alert_reason", ""),
                "error": d.get("error"),
            }
            for d in rating.details
        ],
    }


def main():
    parser = argparse.ArgumentParser(description="美股市场情绪监控")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式")
    args = parser.parse_args()

    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    if not args.json:
        print(f"\n正在采集市场情绪数据... ({now})")

    indicators = collect_indicators()
    rating = evaluate(indicators)

    if args.json:
        print(json.dumps(to_json(rating), ensure_ascii=False, indent=2))
    else:
        print_report(rating, now)


if __name__ == "__main__":
    main()
