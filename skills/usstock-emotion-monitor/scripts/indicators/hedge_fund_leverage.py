"""对冲基金杠杆率 - OFR Hedge Fund Monitor API"""

import requests
import pandas as pd
import numpy as np

OFR_BASE_URL = "https://data.financialresearch.gov/hf/v1"

LEVERAGE_MNEMONICS = [
    "FPF-STRATEGY_EQUITY_LEVERAGERATIO_NAVWMEAN",
    "FPF-STRATEGY_MULTI_LEVERAGERATIO_NAVWMEAN",
    "FPF-STRATEGY_MACRO_LEVERAGERATIO_NAVWMEAN",
]

ALERT_PERCENTILE = 85


def _fetch_series(mnemonic: str, start_date: str = "2010-01-01") -> pd.Series:
    """从 OFR API 获取单个时间序列"""
    url = f"{OFR_BASE_URL}/series/timeseries"
    params = {
        "mnemonic": mnemonic,
        "start_date": start_date,
        "periodicity": "Q",
        "remove_nulls": "true",
    }
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    if not data:
        return pd.Series(dtype=float)

    records = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, list) and len(item) >= 2:
                records.append({"date": item[0], "value": float(item[1])})
            elif isinstance(item, dict):
                date = item.get("date") or item.get("period")
                value = item.get("value")
                if date and value is not None:
                    records.append({"date": date, "value": float(value)})
    elif isinstance(data, dict):
        series_data = data.get("data") or data.get("observations") or []
        for item in series_data:
            date = item.get("date") or item.get("period")
            value = item.get("value")
            if date and value is not None:
                records.append({"date": date, "value": float(value)})

    if not records:
        return pd.Series(dtype=float)

    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna().sort_values("date").set_index("date")
    return df["value"]


def _try_ofrapi() -> dict | None:
    """尝试使用 ofrapi Python 库"""
    try:
        from ofrapi import hfm
        data = hfm.series_timeseries(
            mnemonic=LEVERAGE_MNEMONICS[0],
            start_date="2010-01-01",
            periodicity="Q",
        )
        if data is not None and not data.empty:
            if isinstance(data, pd.DataFrame):
                series = data.iloc[:, 0] if len(data.columns) > 0 else pd.Series(dtype=float)
            else:
                series = data
            return {"series": series, "source": "ofrapi"}
    except Exception:
        pass
    return None


def fetch_hedge_fund_leverage() -> dict:
    """
    获取对冲基金杠杆率数据。

    返回:
        {
            "name": "对冲基金杠杆率",
            "value": float,
            "date": str,
            "percentile": float,
            "history": pd.Series,
            "alert": bool,
            "alert_reason": str,
        }
    """
    all_series = []

    ofrapi_result = _try_ofrapi()
    if ofrapi_result and not ofrapi_result["series"].empty:
        all_series.append(ofrapi_result["series"])
    else:
        for mnemonic in LEVERAGE_MNEMONICS:
            try:
                s = _fetch_series(mnemonic)
                if not s.empty:
                    all_series.append(s)
            except Exception:
                continue

    if not all_series:
        return {
            "name": "对冲基金杠杆率",
            "value": None,
            "date": "N/A",
            "percentile": None,
            "history": pd.Series(dtype=float),
            "alert": False,
            "alert_reason": "",
            "error": "无法获取 OFR 对冲基金杠杆率数据",
        }

    combined = pd.concat(all_series, axis=1).mean(axis=1).dropna()
    latest_val = float(combined.iloc[-1])
    latest_date = str(combined.index[-1].date()) if hasattr(combined.index[-1], "date") else str(combined.index[-1])

    percentile = float((combined < latest_val).sum() / len(combined) * 100)

    alert = percentile >= ALERT_PERCENTILE
    reason = ""
    if alert:
        reason = f"杠杆率 {latest_val:.2f}x 处于历史 {percentile:.0f} 分位（> {ALERT_PERCENTILE}%）"

    return {
        "name": "对冲基金杠杆率",
        "value": latest_val,
        "date": latest_date,
        "percentile": percentile,
        "history": combined,
        "alert": alert,
        "alert_reason": reason,
    }
