#!/usr/bin/env python3
"""
Value investing analysis engine.

Reads financial data JSON (from fetch_financials.py or user-provided),
applies quantitative scoring criteria, and outputs an investment rating.

Usage:
    python analyze_value.py <financials.json> [--moat SCORE]

    --moat: Manual moat score 0-100 (if omitted, moat is scored as 50 by default
            and Claude should provide qualitative moat assessment separately)

Output: Prints analysis report and saves to output/<TICKER>_rating.json
"""

import argparse
import json
import sys
from pathlib import Path


# --- Scoring Criteria ---

def score_roe(annual_data: list, threshold: float = 15.0, min_years: int = 3) -> dict:
    """
    ROE > threshold% for min_years consecutive years = full score.
    Returns score (0-100) and details.
    """
    roe_values = [(d.get("year"), d.get("roe", 0)) for d in annual_data if d.get("roe") is not None]
    roe_values.sort(key=lambda x: x[0], reverse=True)

    if not roe_values:
        return {"score": 0, "detail": "No ROE data available", "values": []}

    above_threshold = sum(1 for _, r in roe_values if r > threshold)
    consecutive = 0
    for _, r in roe_values:
        if r > threshold:
            consecutive += 1
        else:
            break

    if consecutive >= min_years:
        score = 100
    elif consecutive >= 2:
        score = 70
    elif above_threshold >= 1:
        score = 40
    else:
        avg_roe = sum(r for _, r in roe_values) / len(roe_values)
        score = max(0, min(30, int(avg_roe / threshold * 30)))

    return {
        "score": score,
        "detail": f"ROE>{threshold}% for {consecutive}/{len(roe_values)} consecutive years (need {min_years}+)",
        "values": [{"year": y, "roe": r} for y, r in roe_values],
        "avg_roe": round(sum(r for _, r in roe_values) / len(roe_values), 2) if roe_values else 0,
    }


def score_debt_ratio(annual_data: list, threshold: float = 50.0) -> dict:
    """Debt ratio < threshold% = full score."""
    ratios = [(d.get("year"), d.get("debt_ratio", 0)) for d in annual_data if d.get("debt_ratio") is not None]
    ratios.sort(key=lambda x: x[0], reverse=True)

    if not ratios:
        return {"score": 0, "detail": "No debt ratio data available", "values": []}

    latest = ratios[0][1]
    avg = sum(r for _, r in ratios) / len(ratios)
    all_below = all(r < threshold for _, r in ratios)

    if all_below and latest < threshold * 0.6:
        score = 100
    elif all_below:
        score = 85
    elif latest < threshold:
        score = 60
    elif latest < threshold * 1.2:
        score = 30
    else:
        score = max(0, int((1 - (latest - threshold) / threshold) * 20))

    return {
        "score": score,
        "detail": f"Latest debt ratio: {latest}% (threshold: <{threshold}%), avg: {avg:.1f}%",
        "values": [{"year": y, "ratio": r} for y, r in ratios],
        "latest": latest,
        "avg": round(avg, 2),
    }


def score_fcf(annual_data: list, threshold: float = 80.0) -> dict:
    """Free cash flow > threshold% of net income = full score."""
    fcf_data = [(d.get("year"), d.get("fcf_to_net_income", 0), d.get("free_cashflow", 0), d.get("net_income", 0))
                for d in annual_data if d.get("fcf_to_net_income") is not None]
    fcf_data.sort(key=lambda x: x[0], reverse=True)

    if not fcf_data:
        return {"score": 0, "detail": "No FCF data available", "values": []}

    above = sum(1 for _, ratio, _, _ in fcf_data if ratio > threshold)
    avg_ratio = sum(r for _, r, _, _ in fcf_data) / len(fcf_data)

    if above == len(fcf_data):
        score = 100
    elif above >= len(fcf_data) * 0.6:
        score = 75
    elif avg_ratio > threshold:
        score = 60
    elif avg_ratio > threshold * 0.5:
        score = 35
    else:
        score = max(0, int(avg_ratio / threshold * 30))

    return {
        "score": score,
        "detail": f"FCF/NI>{threshold}% in {above}/{len(fcf_data)} years, avg: {avg_ratio:.1f}%",
        "values": [{"year": y, "fcf_ni_ratio": r, "fcf": f, "ni": n} for y, r, f, n in fcf_data],
        "avg_ratio": round(avg_ratio, 2),
    }


def compute_rating(total_score: float) -> str:
    """Map total weighted score to letter rating."""
    if total_score >= 80:
        return "A"
    elif total_score >= 60:
        return "B"
    elif total_score >= 40:
        return "C"
    else:
        return "D"


RATING_DESCRIPTIONS = {
    "A": "优秀 — 强烈建议深入研究，各项指标均表现优异，具备长期持有价值",
    "B": "良好 — 值得关注，大部分指标达标，存在一定投资价值",
    "C": "一般 — 部分指标未达标，需谨慎评估风险后再做决定",
    "D": "较差 — 不符合价值投资标准，建议回避或等待基本面改善",
}

WEIGHTS = {
    "roe": 0.30,
    "debt_ratio": 0.20,
    "fcf": 0.25,
    "moat": 0.25,
}


def analyze(financials: dict, moat_score: int = 50) -> dict:
    """Run full analysis and return rating report."""
    annual = financials.get("annual_data", [])

    roe_result = score_roe(annual)
    debt_result = score_debt_ratio(annual)
    fcf_result = score_fcf(annual)

    weighted_score = (
        roe_result["score"] * WEIGHTS["roe"]
        + debt_result["score"] * WEIGHTS["debt_ratio"]
        + fcf_result["score"] * WEIGHTS["fcf"]
        + moat_score * WEIGHTS["moat"]
    )

    rating = compute_rating(weighted_score)

    return {
        "ticker": financials.get("ticker", ""),
        "company_name": financials.get("company_name", ""),
        "sector": financials.get("sector", ""),
        "industry": financials.get("industry", ""),
        "rating": rating,
        "rating_description": RATING_DESCRIPTIONS[rating],
        "total_score": round(weighted_score, 1),
        "weights": WEIGHTS,
        "breakdown": {
            "roe": {"weight": WEIGHTS["roe"], **roe_result},
            "debt_ratio": {"weight": WEIGHTS["debt_ratio"], **debt_result},
            "fcf": {"weight": WEIGHTS["fcf"], **fcf_result},
            "moat": {"weight": WEIGHTS["moat"], "score": moat_score, "detail": "Qualitative assessment by Claude (default 50 if not provided)"},
        },
    }


def format_report(result: dict) -> str:
    """Format analysis result as human-readable report."""
    lines = []
    lines.append(f"{'='*60}")
    lines.append(f"  美股价值投资分析报告")
    lines.append(f"  {result['company_name']} ({result['ticker']})")
    if result.get("sector"):
        lines.append(f"  行业: {result['sector']} / {result.get('industry', '')}")
    lines.append(f"{'='*60}")
    lines.append("")
    lines.append(f"  投资评级: {result['rating']}  ({result['total_score']}分/100)")
    lines.append(f"  {result['rating_description']}")
    lines.append("")
    lines.append(f"{'─'*60}")
    lines.append("  评分明细:")
    lines.append(f"{'─'*60}")

    for key, label in [("roe", "ROE持续性"), ("debt_ratio", "负债率"), ("fcf", "自由现金流"), ("moat", "护城河")]:
        b = result["breakdown"][key]
        lines.append(f"  [{label}] 得分: {b['score']}/100 (权重: {b['weight']*100:.0f}%)")
        lines.append(f"    {b['detail']}")
        if "values" in b:
            for v in b["values"][:5]:
                year = v.get("year", "")
                if "roe" in v:
                    lines.append(f"      {year}: ROE = {v['roe']}%")
                elif "ratio" in v:
                    lines.append(f"      {year}: 负债率 = {v['ratio']}%")
                elif "fcf_ni_ratio" in v:
                    lines.append(f"      {year}: FCF/NI = {v['fcf_ni_ratio']}%")
        lines.append("")

    lines.append(f"{'='*60}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Value investing analysis")
    parser.add_argument("input", help="Path to financials JSON file")
    parser.add_argument("--moat", type=int, default=50, help="Moat score 0-100 (default: 50)")
    parser.add_argument("--output", default=None, help="Output file path")
    args = parser.parse_args()

    with open(args.input) as f:
        financials = json.load(f)

    result = analyze(financials, args.moat)
    report = format_report(result)
    print(report)

    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    ticker = financials.get("ticker", "UNKNOWN")
    output_path = args.output or str(output_dir / f"{ticker}_rating.json")

    with open(output_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(f"\nDetailed results saved to: {output_path}")


if __name__ == "__main__":
    main()
