"""机构股票配置比例 - 家庭持有股票占总资产百分比（FRED Z.1 报告）"""

import os
import pandas as pd
import numpy as np

EQUITY_PCT_SERIES = "BOGZ1FL153064476Q"


def _get_fred_api():
    """获取 fredapi 实例"""
    api_key = os.environ.get("FRED_API_KEY", "")
    if not api_key:
        return None
    from fredapi import Fred
    return Fred(api_key=api_key)


def fetch_institutional_allocation() -> dict:
    """
    获取股票配置比例（家庭直接+间接持有股票占总资产百分比）。
    数据来自 FRED Z.1 Flow of Funds 报告。

    返回:
        {
            "name": "机构股票配置",
            "value": float,
            "unit": str,
            "date": str,
            "percentile": float | None,
            "history": pd.Series,
            "alert": bool,
            "alert_reason": str,
        }
    """
    fred = _get_fred_api()
    if fred is None:
        return {
            "name": "机构股票配置",
            "value": None,
            "unit": "%",
            "date": "N/A",
            "percentile": None,
            "history": pd.Series(dtype=float),
            "alert": False,
            "alert_reason": "",
            "error": "未设置 FRED_API_KEY 环境变量（在 https://fred.stlouisfed.org 免费注册）",
        }

    try:
        ratio = fred.get_series(EQUITY_PCT_SERIES).dropna()
        if ratio.empty:
            raise ValueError("FRED 返回空数据")

        latest_val = float(ratio.iloc[-1])
        latest_date = str(ratio.index[-1].date())
        percentile = float((ratio < latest_val).sum() / len(ratio) * 100)

        peak_2007 = float(ratio["2006":"2008"].max()) if len(ratio["2006":"2008"]) > 0 else 21.0
        alert = percentile >= 90 or latest_val >= peak_2007 * 0.95

        reason = ""
        if alert:
            reason = f"配置比例 {latest_val:.1f}% 处于历史 {percentile:.0f} 分位（2007年峰值 {peak_2007:.1f}%）"

        return {
            "name": "机构股票配置",
            "value": latest_val,
            "unit": "%",
            "date": latest_date,
            "percentile": percentile,
            "history": ratio,
            "alert": alert,
            "alert_reason": reason,
        }
    except Exception as e:
        return {
            "name": "机构股票配置",
            "value": None,
            "unit": "%",
            "date": "N/A",
            "percentile": None,
            "history": pd.Series(dtype=float),
            "alert": False,
            "alert_reason": "",
            "error": f"FRED 数据获取失败: {e}",
        }
