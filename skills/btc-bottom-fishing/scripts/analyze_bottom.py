#!/usr/bin/env python3
"""
Analyze BTC bottom-fishing signals and generate rating.

Reads data from fetch_data.py output and scores 6 indicators:
1. RSI oversold (daily < 30 AND weekly oversold)
2. Volume shrinkage (below 30-day average after panic selling)
3. MVRV < 1.0 (market cap below realized cap)
4. Fear & Greed extreme fear (inverted: fear_index < 25 → panic > 75)
5. Price near mining shutdown price
6. LTH accumulation signals

Trigger rules:
- 4+ indicators met → staged entry signal
- 5+ indicators met → heavy entry signal

Output: Rating (Strong/Medium/Weak) + suggested position size

Usage:
    python analyze_bottom.py output/btc_data.json
    python analyze_bottom.py output/btc_data.json --format json
"""

import argparse
import json
import sys


def score_rsi(technicals):
    """Score RSI indicator. Triggered when daily RSI < 30 AND weekly oversold."""
    daily_rsi = technicals.get("daily_rsi")
    weekly_rsi = technicals.get("weekly_rsi")

    if daily_rsi is None or weekly_rsi is None:
        return {"triggered": False, "score": 0, "reason": "RSI data unavailable"}

    daily_oversold = daily_rsi < 30
    weekly_oversold = weekly_rsi < 35  # weekly uses slightly relaxed threshold

    triggered = daily_oversold and weekly_oversold
    score = 0
    if daily_oversold:
        score += 50
    if weekly_oversold:
        score += 50

    reasons = []
    if daily_oversold:
        reasons.append(f"日线RSI={daily_rsi} < 30 ✓")
    else:
        reasons.append(f"日线RSI={daily_rsi} ≥ 30 ✗")
    if weekly_oversold:
        reasons.append(f"周线RSI={weekly_rsi} < 35 ✓")
    else:
        reasons.append(f"周线RSI={weekly_rsi} ≥ 35 ✗")

    return {"triggered": triggered, "score": score, "reason": " | ".join(reasons)}


def score_volume(technicals):
    """Score volume shrinkage. Triggered when volume < 30-day average."""
    vol_ratio = technicals.get("volume_ratio")
    if vol_ratio is None:
        return {"triggered": False, "score": 0, "reason": "Volume data unavailable"}

    triggered = vol_ratio < 1.0
    score = max(0, min(100, int((1.0 - vol_ratio) * 200))) if triggered else 0

    if triggered:
        reason = f"成交量为30日均量的{vol_ratio:.0%}，低于均值 ✓ (恐慌抛售后缩量)"
    else:
        reason = f"成交量为30日均量的{vol_ratio:.0%}，高于均值 ✗"

    return {"triggered": triggered, "score": score, "reason": reason}


def score_mvrv(mvrv_data):
    """Score MVRV ratio. Triggered when MVRV < 1.0."""
    mvrv = mvrv_data.get("mvrv")
    if mvrv is None:
        return {"triggered": False, "score": 0, "reason": "MVRV data unavailable"}

    triggered = mvrv < 1.0
    score = max(0, min(100, int((1.0 - mvrv) * 200))) if triggered else 0

    if triggered:
        reason = f"MVRV={mvrv:.4f} < 1.0 ✓ (市值低于实现市值，持有者整体亏损)"
    else:
        reason = f"MVRV={mvrv:.4f} ≥ 1.0 ✗"

    return {"triggered": triggered, "score": score, "reason": reason}


def score_fear_greed(fg_data):
    """Score social media panic. Fear & Greed < 25 maps to panic > 75.

    Alternative.me index: 0=Extreme Fear, 100=Extreme Greed
    We invert: panic_score = 100 - fear_greed_value
    Triggered when panic_score > 75 (i.e., fear_greed < 25)
    """
    value = fg_data.get("value")
    if value is None:
        return {"triggered": False, "score": 0, "reason": "Fear & Greed data unavailable"}

    panic_score = 100 - value
    triggered = panic_score > 75  # equivalent to fear_greed < 25

    score = min(100, panic_score) if triggered else 0

    if triggered:
        reason = f"恐慌指数={panic_score} > 75 ✓ (Fear&Greed={value}, {fg_data.get('classification', '')})"
    else:
        reason = f"恐慌指数={panic_score} ≤ 75 ✗ (Fear&Greed={value}, {fg_data.get('classification', '')})"

    return {"triggered": triggered, "score": score, "reason": reason}


def score_mining(mining_data, current_price):
    """Score mining shutdown proximity. Triggered when price near/below shutdown price."""
    avg_shutdown = mining_data.get("avg_shutdown_price")
    if avg_shutdown is None or current_price is None:
        return {"triggered": False, "score": 0, "reason": "Mining data unavailable"}

    ratio = current_price / avg_shutdown if avg_shutdown > 0 else float("inf")
    triggered = ratio < 1.2  # within 20% of shutdown price

    if ratio <= 1.0:
        score = 100
    elif ratio < 1.2:
        score = int((1.2 - ratio) / 0.2 * 100)
    else:
        score = 0

    miners_detail = ""
    miners = mining_data.get("miners", {})
    if miners:
        details = [f"{name}: ${info['shutdown_price']:,.0f}" for name, info in miners.items()]
        miners_detail = " (" + ", ".join(details) + ")"

    if triggered:
        reason = f"现价${current_price:,.0f} / 关机价${avg_shutdown:,.0f} = {ratio:.2f} ✓{miners_detail}"
    else:
        reason = f"现价${current_price:,.0f} / 关机价${avg_shutdown:,.0f} = {ratio:.2f} ✗{miners_detail}"

    return {"triggered": triggered, "score": score, "reason": reason}


def score_lth(lth_data):
    """Score Long-Term Holder accumulation behavior."""
    signals = lth_data.get("lth_accumulation_signals", 0)
    signal_details = lth_data.get("signals", [])

    triggered = signals >= 2  # at least 2 of 3 proxy signals
    score = min(100, signals * 35)

    if triggered:
        reason = f"LTH积累信号 {signals}/3 ✓ — " + "; ".join(signal_details)
    else:
        detail = "; ".join(signal_details) if signal_details else "无明显积累信号"
        reason = f"LTH积累信号 {signals}/3 ✗ — {detail}"

    return {"triggered": triggered, "score": score, "reason": reason}


def generate_rating(scores):
    """Generate overall bottom-fishing rating."""
    triggered_count = sum(1 for s in scores.values() if s["triggered"])
    total_score = sum(s["score"] for s in scores.values())
    avg_score = total_score / len(scores) if scores else 0

    if triggered_count >= 5:
        rating = "强"
        position = "30-50%"
        action = "重仓抄底信号 — 满足5+指标，建议分3批在1-2周内建仓"
    elif triggered_count >= 4:
        rating = "中"
        position = "15-30%"
        action = "分批建仓信号 — 满足4指标，建议分5批在2-4周内逐步建仓"
    elif triggered_count >= 3:
        rating = "弱"
        position = "5-15%"
        action = "观察建仓信号 — 满足3指标，可小仓位试探，等待更多确认"
    else:
        rating = "无"
        position = "0%"
        action = "暂不建仓 — 不满足抄底条件，继续观察"

    return {
        "rating": rating,
        "triggered_count": triggered_count,
        "total_indicators": len(scores),
        "avg_score": round(avg_score, 1),
        "suggested_position": position,
        "action": action,
    }


def format_report(data, scores, rating):
    """Format the analysis report."""
    lines = []
    lines.append("══════════════════════════════════════════════════")
    lines.append("  比特币抄底模型分析报告")
    lines.append(f"  BTC/USD: ${data['current_price']:,.2f}")
    lines.append(f"  数据日期: {data.get('price_date', 'N/A')}")
    lines.append("══════════════════════════════════════════════════")
    lines.append("")
    lines.append(f"  抄底评级: 【{rating['rating']}】")
    lines.append(f"  触发指标: {rating['triggered_count']}/{rating['total_indicators']}")
    lines.append(f"  建议仓位: {rating['suggested_position']}")
    lines.append(f"  {rating['action']}")
    lines.append("")
    lines.append("──────────────────────────────────────────────────")
    lines.append("  指标明细:")
    lines.append("──────────────────────────────────────────────────")

    indicator_names = {
        "rsi": "K线技术指标 (RSI超跌)",
        "volume": "交易量 (恐慌后缩量)",
        "mvrv": "MVRV比率 (<1.0)",
        "fear_greed": "社交媒体恐慌指数",
        "mining": "矿机关机价",
        "lth": "长期持有者行为",
    }

    for key, name in indicator_names.items():
        s = scores.get(key, {})
        status = "✅" if s.get("triggered") else "❌"
        lines.append(f"  {status} [{name}]")
        lines.append(f"     {s.get('reason', 'N/A')}")
        lines.append("")

    lines.append("══════════════════════════════════════════════════")
    lines.append("  建仓策略:")
    lines.append("──────────────────────────────────────────────────")

    if rating["rating"] == "强":
        lines.append("  1. 第一批 (40%仓位): 立即建仓")
        lines.append("  2. 第二批 (35%仓位): 下跌5%后加仓")
        lines.append("  3. 第三批 (25%仓位): 下跌10%后加仓")
        lines.append("  止损: 跌破前低15%止损")
    elif rating["rating"] == "中":
        lines.append("  1. 第一批 (25%仓位): 立即建仓")
        lines.append("  2. 第二批 (25%仓位): 1周后或下跌5%加仓")
        lines.append("  3. 第三批 (20%仓位): 2周后或下跌8%加仓")
        lines.append("  4. 第四批 (15%仓位): 3周后或下跌12%加仓")
        lines.append("  5. 第五批 (15%仓位): 4周后或下跌15%加仓")
        lines.append("  止损: 跌破前低20%止损")
    elif rating["rating"] == "弱":
        lines.append("  1. 试探仓 (50%仓位): 小仓位观察")
        lines.append("  2. 加仓 (50%仓位): 等待更多指标确认后加仓")
        lines.append("  止损: 跌破前低10%止损")
    else:
        lines.append("  暂不建仓，持续监控以下指标变化")

    lines.append("")
    lines.append("══════════════════════════════════════════════════")
    lines.append("  ⚠️ 免责声明: 本分析仅供研究参考，不构成投资建议。")
    lines.append("  加密货币投资风险极高，请根据自身风险承受能力决策。")
    lines.append("══════════════════════════════════════════════════")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Analyze BTC bottom-fishing signals")
    parser.add_argument("data_file", help="Path to btc_data.json from fetch_data.py")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    parser.add_argument("--output", help="Output file path (default: stdout)")
    args = parser.parse_args()

    with open(args.data_file) as f:
        data = json.load(f)

    scores = {
        "rsi": score_rsi(data.get("technicals", {})),
        "volume": score_volume(data.get("technicals", {})),
        "mvrv": score_mvrv(data.get("mvrv", {})),
        "fear_greed": score_fear_greed(data.get("fear_greed", {})),
        "mining": score_mining(data.get("mining", {}), data.get("current_price")),
        "lth": score_lth(data.get("lth_behavior", {})),
    }

    rating = generate_rating(scores)

    if args.format == "json":
        result = {
            "timestamp": data.get("timestamp"),
            "current_price": data.get("current_price"),
            "rating": rating,
            "indicators": scores,
        }
        output = json.dumps(result, indent=2, ensure_ascii=False)
    else:
        output = format_report(data, scores, rating)

    if args.output:
        with open(args.output, "w") as f:
            f.write(output)
        print(f"Report saved to {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()
