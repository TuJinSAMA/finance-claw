"""标普500远期市盈率 - 监控估值是否接近历史峰值"""

import re
import requests
import pandas as pd
from bs4 import BeautifulSoup

MULTPL_PE_URL = "https://www.multpl.com/s-p-500-pe-ratio/table/by-month"
SHILLER_PE_URL = "https://www.multpl.com/shiller-pe/table/by-month"
WSJE_PE_URL = "https://www.wsj.com/market-data/stocks/peyields"

HISTORICAL_PEAKS = {
    "2000_dot_com": 29.0,
    "2021_post_covid": 23.0,
}

ALERT_THRESHOLD = 22.0

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}


def _fetch_from_multpl() -> dict | None:
    """从 multpl.com 获取 PE 数据"""
    try:
        resp = requests.get(MULTPL_PE_URL, headers=HEADERS, timeout=15)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "lxml")
        table = soup.find("table", id="datatable")
        if not table:
            table = soup.find("table")
        if not table:
            return None

        rows = table.find_all("tr")
        values = []
        for row in rows[1:]:
            cells = row.find_all("td")
            if len(cells) >= 2:
                try:
                    val_text = cells[1].get_text(strip=True)
                    val = float(re.sub(r"[^\d.]", "", val_text))
                    if 5 < val < 80:
                        date_text = cells[0].get_text(strip=True)
                        values.append({"date": date_text, "value": val})
                except (ValueError, IndexError):
                    continue

        if values:
            latest = values[0]["value"]
            history = pd.Series(
                [v["value"] for v in values],
                index=pd.to_datetime([v["date"] for v in values], errors="coerce"),
            ).dropna().sort_index()

            return {
                "value": latest,
                "source": "multpl.com (trailing PE)",
                "history": history,
                "date": values[0]["date"],
            }
    except Exception:
        pass
    return None


def _fetch_from_page_text() -> dict | None:
    """从 multpl.com 首页提取当前 PE 值"""
    try:
        resp = requests.get("https://www.multpl.com/s-p-500-pe-ratio", headers=HEADERS, timeout=15)
        resp.raise_for_status()
        match = re.search(r"Current\s+S&P\s+500\s+PE\s+Ratio\s+is\s+(\d+\.?\d*)", resp.text)
        if match:
            val = float(match.group(1))
            if 5 < val < 80:
                return {"value": val, "source": "multpl.com", "date": "最新"}
    except Exception:
        pass
    return None


def fetch_forward_pe() -> dict:
    """
    获取标普500市盈率。

    返回:
        {
            "name": "标普500远期PE",
            "value": float,
            "date": str,
            "source": str,
            "history": pd.Series,
            "alert": bool,
            "alert_reason": str,
        }
    """
    result = _fetch_from_multpl()
    if result is None:
        result = _fetch_from_page_text()

    if result is None:
        return {
            "name": "标普500远期PE",
            "value": None,
            "date": "N/A",
            "source": "N/A",
            "history": pd.Series(dtype=float),
            "alert": False,
            "alert_reason": "",
            "error": "无法获取标普500 PE 数据",
        }

    val = result["value"]
    alert = val >= ALERT_THRESHOLD
    reason = ""
    if alert:
        if val >= HISTORICAL_PEAKS["2000_dot_com"]:
            reason = f"PE {val:.1f}x 接近/超过2000年互联网泡沫水平 ({HISTORICAL_PEAKS['2000_dot_com']}x)"
        elif val >= HISTORICAL_PEAKS["2021_post_covid"]:
            reason = f"PE {val:.1f}x 接近/超过2021年水平 ({HISTORICAL_PEAKS['2021_post_covid']}x)"
        else:
            reason = f"PE {val:.1f}x 偏高（阈值 {ALERT_THRESHOLD}x）"

    return {
        "name": "标普500远期PE",
        "value": val,
        "date": result.get("date", "最新"),
        "source": result.get("source", ""),
        "history": result.get("history", pd.Series(dtype=float)),
        "alert": alert,
        "alert_reason": reason,
    }
