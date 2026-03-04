"""情绪评级引擎 - 综合 5 个指标生成情绪评级和仓位建议"""

from dataclasses import dataclass


@dataclass
class SentimentRating:
    level: str           # 极度贪婪 / 贪婪 / 中性 / 恐慌 / 极度恐慌
    alert_count: int     # 预警指标数
    total_count: int     # 总指标数
    position_advice: str # 仓位建议
    details: list[dict]  # 各指标详情


GREED_RATINGS = {
    0: ("中性", "市场情绪正常，维持当前仓位"),
    1: ("中性", "市场情绪正常，维持当前仓位"),
    2: ("贪婪", "市场偏乐观，适度谨慎，可考虑小幅减仓 5-10%"),
    3: ("极度贪婪", "多数指标预警，建议减仓 10-20%，关注回调风险"),
    4: ("极度贪婪", "高度预警，建议减仓 20-30%，增加防御性资产"),
    5: ("极度贪婪", "全面预警！建议大幅减仓 30-50% 或建立对冲头寸"),
}

FEAR_RATINGS = {
    0: ("中性", "市场情绪正常，维持当前仓位"),
    1: ("中性", "市场情绪正常，维持当前仓位"),
    2: ("恐慌", "市场偏悲观，可关注逢低布局机会"),
    3: ("恐慌", "市场恐慌情绪蔓延，优质资产或现买入机会"),
    4: ("极度恐慌", "极度恐慌，历史上往往是较好的入场时机"),
    5: ("极度恐慌", "全面恐慌！考虑分批加仓，逆向布局"),
}


def _check_fear_signals(indicators: list[dict]) -> int:
    """检查恐慌方向的信号数量"""
    fear_count = 0
    for ind in indicators:
        if ind.get("value") is None:
            continue
        name = ind["name"]
        val = ind["value"]

        if "NAAIM" in name and val < 30:
            fear_count += 1
        elif "CNN" in name and val <= 25:
            fear_count += 1
        elif "PE" in name and val < 15:
            fear_count += 1
        elif "杠杆" in name:
            percentile = ind.get("percentile")
            if percentile is not None and percentile <= 15:
                fear_count += 1
        elif "机构" in name:
            percentile = ind.get("percentile")
            if percentile is not None and percentile <= 15:
                fear_count += 1

    return fear_count


def evaluate(indicators: list[dict]) -> SentimentRating:
    """
    根据各指标结果生成综合情绪评级。

    参数:
        indicators: 各采集模块返回的 dict 列表

    返回:
        SentimentRating 对象
    """
    valid_indicators = [i for i in indicators if i.get("value") is not None]
    total = len(valid_indicators)
    alert_count = sum(1 for i in valid_indicators if i.get("alert", False))

    fear_count = _check_fear_signals(valid_indicators)

    if fear_count >= 2 and fear_count > alert_count:
        level, advice = FEAR_RATINGS.get(fear_count, FEAR_RATINGS[5])
    else:
        level, advice = GREED_RATINGS.get(alert_count, GREED_RATINGS[5])

    details = []
    for ind in indicators:
        val = ind.get("value")
        detail = {
            "name": ind["name"],
            "value": val,
            "unit": ind.get("unit", ""),
            "date": ind.get("date", "N/A"),
            "rating": ind.get("rating"),
            "alert": ind.get("alert", False),
            "alert_reason": ind.get("alert_reason", ""),
            "error": ind.get("error"),
        }
        details.append(detail)

    return SentimentRating(
        level=level,
        alert_count=alert_count,
        total_count=total,
        position_advice=advice,
        details=details,
    )
