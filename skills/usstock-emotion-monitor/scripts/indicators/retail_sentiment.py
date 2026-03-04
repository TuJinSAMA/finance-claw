"""散户/市场情绪 - CNN Fear & Greed Index（替代 JPMorgan 散户净买入数据）

CNN Fear & Greed Index 综合了 7 个子指标：
- 市场动量 (S&P 500 vs 125日均线)
- 股价强度 (52周新高 vs 新低)
- 股价广度 (涨跌量比)
- 看跌/看涨期权比
- 市场波动率 (VIX)
- 垃圾债需求 (收益率利差)
- 避险需求 (股票 vs 国债回报差)
"""

import requests
import pandas as pd

CNN_FG_CURRENT_URL = "https://production.dataviz.cnn.io/index/fearandgreed/current"
CNN_FG_GRAPH_URL = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Referer": "https://edition.cnn.com/",
}

GREED_THRESHOLD = 75
EXTREME_GREED_THRESHOLD = 85


def fetch_retail_sentiment() -> dict:
    """
    获取市场情绪数据（CNN Fear & Greed Index）。
    0 = 极度恐慌, 50 = 中性, 100 = 极度贪婪

    返回:
        {
            "name": "散户情绪(CNN)",
            "value": float,          # Fear & Greed 得分 (0-100)
            "rating": str,           # CNN 原始评级
            "date": str,
            "previous_close": float,
            "previous_1_week": float,
            "previous_1_month": float,
            "history": pd.Series,
            "alert": bool,
            "alert_reason": str,
        }
    """
    try:
        resp = requests.get(CNN_FG_GRAPH_URL, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        try:
            resp = requests.get(CNN_FG_CURRENT_URL, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            return {
                "name": "散户情绪(CNN)",
                "value": None,
                "rating": None,
                "date": "N/A",
                "history": pd.Series(dtype=float),
                "alert": False,
                "alert_reason": "",
                "error": f"无法获取 CNN Fear & Greed 数据: {e}",
            }

    fg = data.get("fear_and_greed", data)
    score = float(fg.get("score", 0))
    rating = fg.get("rating", "")
    timestamp = fg.get("timestamp", "最新")
    if "T" in str(timestamp):
        timestamp = str(timestamp).split("T")[0]

    prev_close = fg.get("previous_close")
    prev_week = fg.get("previous_1_week")
    prev_month = fg.get("previous_1_month")

    history = pd.Series(dtype=float)
    hist_data = data.get("fear_and_greed_historical", {}).get("data", [])
    if hist_data:
        records = []
        for item in hist_data:
            x = item.get("x")
            y = item.get("y")
            if x is not None and y is not None:
                records.append({"date": pd.to_datetime(x, unit="ms", errors="coerce"), "value": float(y)})
        if records:
            df = pd.DataFrame(records).dropna().set_index("date").sort_index()
            history = df["value"]

    alert = score >= GREED_THRESHOLD
    reason = ""
    if score >= EXTREME_GREED_THRESHOLD:
        reason = f"CNN Fear & Greed {score:.0f}/100 (极度贪婪)"
    elif score >= GREED_THRESHOLD:
        reason = f"CNN Fear & Greed {score:.0f}/100 (贪婪)"

    rating_map = {
        "extreme fear": "极度恐慌",
        "fear": "恐慌",
        "neutral": "中性",
        "greed": "贪婪",
        "extreme greed": "极度贪婪",
    }
    rating_cn = rating_map.get(rating.lower(), rating)

    return {
        "name": "散户情绪(CNN)",
        "value": score,
        "rating": rating_cn,
        "date": timestamp,
        "previous_close": prev_close,
        "previous_1_week": prev_week,
        "previous_1_month": prev_month,
        "history": history,
        "alert": alert,
        "alert_reason": reason,
    }
