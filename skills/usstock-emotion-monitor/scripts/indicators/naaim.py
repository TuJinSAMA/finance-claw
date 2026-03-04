"""NAAIM Exposure Index - 活跃投资经理的股票持仓比例"""

import io
import requests
import pandas as pd

NAAIM_PAGE_URL = "https://www.naaim.org/programs/naaim-exposure-index/"
NAAIM_FALLBACK_URL = "https://www.naaim.org/wp-content/uploads/2026/01/USE_Data-since-Inception_2026-01-07.xlsx"


def _find_excel_url() -> str:
    """从 NAAIM 页面提取最新 Excel 下载链接"""
    try:
        resp = requests.get(NAAIM_PAGE_URL, timeout=15)
        resp.raise_for_status()
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(resp.text, "lxml")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "USE_Data" in href and href.endswith(".xlsx"):
                return href
    except Exception:
        pass
    return NAAIM_FALLBACK_URL


def fetch_naaim() -> dict:
    """
    获取 NAAIM 暴露指数数据。

    返回:
        {
            "name": "NAAIM暴露指数",
            "value": float,          # 最新均值
            "median": float,         # 最新中位数
            "date": str,             # 数据日期
            "history": pd.Series,    # 历史均值序列
            "alert": bool,           # 是否预警
            "alert_reason": str,     # 预警原因
        }
    """
    url = _find_excel_url()
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()

    df = pd.read_excel(io.BytesIO(resp.content), engine="openpyxl")

    col_map = {}
    for col in df.columns:
        col_lower = str(col).lower().strip()
        if "date" in col_lower:
            col_map["date"] = col
        elif "mean" in col_lower or "average" in col_lower:
            col_map["mean"] = col
        elif "median" in col_lower or "number 4" in col_lower:
            col_map["median"] = col

    if "date" not in col_map or "mean" not in col_map:
        date_col = df.columns[0]
        mean_col = df.columns[1]
        median_col = df.columns[4] if len(df.columns) > 4 else df.columns[2]
        col_map = {"date": date_col, "mean": mean_col, "median": median_col}

    df = df.dropna(subset=[col_map["date"]])
    df[col_map["date"]] = pd.to_datetime(df[col_map["date"]], errors="coerce")
    df = df.dropna(subset=[col_map["date"]]).sort_values(col_map["date"])

    latest = df.iloc[-1]
    mean_val = float(latest[col_map["mean"]])
    median_val = float(latest.get(col_map.get("median", ""), mean_val))
    date_str = str(latest[col_map["date"]].date())

    history = df.set_index(col_map["date"])[col_map["mean"]].astype(float)

    alert = mean_val > 80 and median_val >= 95
    reason = ""
    if alert:
        reason = f"均值 {mean_val:.1f} > 80 且中位数 {median_val:.1f} 接近/触及 100"

    return {
        "name": "NAAIM暴露指数",
        "value": mean_val,
        "median": median_val,
        "date": date_str,
        "history": history,
        "alert": alert,
        "alert_reason": reason,
    }
