#!/usr/bin/env python3
"""
Polygon.io API 客户端 — 获取期权链数据

支持指数（SPX/NDX/DJX）、个股（AAPL/TSLA）、ETF（SPY/QQQ）等任意标的。
用于 CBOE VIX 方法论计算所需的期权市场数据获取。
API Key 通过环境变量 POLYGON_API_KEY 传入。
"""

import os
import json
import time
import hashlib
import requests
import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple


INDEX_TICKER_MAP = {
    "SPX": "I:SPX",
    "NDX": "I:NDX",
    "DJX": "I:DJX",
    "RUT": "I:RUT",
    "OEX": "I:OEX",
}

HISTORICAL_VIX_MAP = {
    "SPX": "^VIX",
    "SPY": "^VIX",
    "NDX": "^VXN",
    "QQQ": "^VXN",
    "DJX": "^VXD",
    "DIA": "^VXD",
}

# 杠杆/商品 ETF/ETN 配置：杠杆倍数、资产类别、底层资产描述
LEVERAGED_ETF_CONFIG = {
    "UGL":  {"leverage": 2, "asset_class": "commodity",  "underlying": "黄金期货"},
    "GDXU": {"leverage": 3, "asset_class": "equity",     "underlying": "黄金矿业股 (GDX+GDXJ)"},
    "TQQQ": {"leverage": 3, "asset_class": "equity",     "underlying": "纳斯达克100指数"},
    "SQQQ": {"leverage": 3, "asset_class": "equity",     "underlying": "纳斯达克100指数（反向）"},
    "USO":  {"leverage": 1, "asset_class": "commodity",  "underlying": "WTI 原油期货"},
    "GLD":  {"leverage": 1, "asset_class": "commodity",  "underlying": "黄金现货"},
    "SLV":  {"leverage": 1, "asset_class": "commodity",  "underlying": "白银现货"},
    "TNA":  {"leverage": 3, "asset_class": "equity",     "underlying": "罗素2000指数"},
    "UPRO": {"leverage": 3, "asset_class": "equity",     "underlying": "标普500指数"},
    "SPXL": {"leverage": 3, "asset_class": "equity",     "underlying": "标普500指数"},
    "NUGT": {"leverage": 2, "asset_class": "equity",     "underlying": "黄金矿业股 (GDX)"},
    "JNUG": {"leverage": 2, "asset_class": "equity",     "underlying": "小型黄金矿业股 (GDXJ)"},
    "UCO":  {"leverage": 2, "asset_class": "commodity",  "underlying": "WTI 原油期货"},
    "BOIL": {"leverage": 2, "asset_class": "commodity",  "underlying": "天然气期货"},
}

MIN_OTM_OPTIONS = 10

CACHE_DIR = Path(__file__).parent / ".cache"


def _cache_path(ticker: str, target_date: str, suffix: str) -> Path:
    """生成缓存文件路径: .cache/{TICKER}_{DATE}_{suffix}.json"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / f"{ticker.upper()}_{target_date}_{suffix}.json"


def _read_cache(path: Path) -> Optional[any]:
    """读取 JSON 缓存，不存在或损坏则返回 None。"""
    if not path.exists():
        return None
    try:
        with open(path, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def _write_cache(path: Path, data) -> None:
    """写入 JSON 缓存。"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, ensure_ascii=False)


def get_leveraged_etf_config(ticker: str) -> Optional[Dict]:
    """返回杠杆/商品 ETF 的配置信息，普通标的返回 None。"""
    return LEVERAGED_ETF_CONFIG.get(ticker.upper())


def resolve_polygon_ticker(ticker: str) -> str:
    """将用户输入的标的代码映射为 Polygon API 所需的格式。"""
    upper = ticker.upper()
    return INDEX_TICKER_MAP.get(upper, upper)


def get_historical_vix_ticker(ticker: str) -> Optional[str]:
    """返回标的对应的历史 VIX 指数代码，不存在则返回 None。"""
    return HISTORICAL_VIX_MAP.get(ticker.upper())


class PolygonClient:
    """Polygon.io 期权数据客户端"""

    BASE_URL = "https://api.polygon.io"

    def __init__(self, ticker: str = "SPX", api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("POLYGON_API_KEY", "")
        if not self.api_key:
            raise ValueError(
                "POLYGON_API_KEY 未设置。请设置环境变量或传入 api_key 参数。"
            )

        self.raw_ticker = ticker.upper()
        self.underlying_ticker = resolve_polygon_ticker(self.raw_ticker)

        self.session = requests.Session()
        self.session.params = {"apiKey": self.api_key}

    def get_option_expirations(self) -> List[str]:
        """
        获取标的期权所有可用到期日。

        Returns:
            排序后的到期日列表 (YYYY-MM-DD 格式)
        """
        url = f"{self.BASE_URL}/v3/reference/options/contracts"
        today = datetime.now().strftime("%Y-%m-%d")
        max_date = (datetime.now() + timedelta(days=60)).strftime("%Y-%m-%d")

        params = {
            "underlying_ticker": self.underlying_ticker,
            "expiration_date.gte": today,
            "expiration_date.lte": max_date,
            "limit": 1000,
            "contract_type": "call",
        }

        expirations = set()
        resp = self.session.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

        for contract in data.get("results", []):
            exp = contract.get("expiration_date")
            if exp:
                expirations.add(exp)

        while data.get("next_url"):
            resp = self.session.get(data["next_url"])
            resp.raise_for_status()
            data = resp.json()
            for contract in data.get("results", []):
                exp = contract.get("expiration_date")
                if exp:
                    expirations.add(exp)

        if not expirations:
            raise ValueError(
                f"未找到 {self.raw_ticker} ({self.underlying_ticker}) 的期权数据。"
                f"请确认该标的在 Polygon.io 上有活跃的期权市场。"
            )

        return sorted(expirations)

    def get_option_chain(self, expiration_date: str) -> pd.DataFrame:
        """
        获取指定到期日的完整期权链快照。

        Args:
            expiration_date: 到期日 (YYYY-MM-DD)

        Returns:
            DataFrame，包含列：
            strike, contract_type, bid, ask, midpoint, open_interest
        """
        url = f"{self.BASE_URL}/v3/snapshot/options/{self.underlying_ticker}"
        params = {
            "expiration_date": expiration_date,
            "limit": 250,
        }

        all_results = []
        resp = self.session.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()
        all_results.extend(data.get("results", []))

        while data.get("next_url"):
            resp = self.session.get(data["next_url"])
            resp.raise_for_status()
            data = resp.json()
            all_results.extend(data.get("results", []))

        if not all_results:
            return pd.DataFrame()

        print(f"获取到 {len(all_results)} 个期权合约 ({expiration_date})")

        records = []
        for item in all_results:
            details = item.get("details", {})
            quote = item.get("last_quote", {})

            bid = quote.get("bid", 0) or 0
            ask = quote.get("ask", 0) or 0
            midpoint = quote.get("midpoint", 0) or 0
            if midpoint == 0 and bid > 0 and ask > 0:
                midpoint = (bid + ask) / 2

            records.append(
                {
                    "strike": details.get("strike_price", 0),
                    "contract_type": details.get("contract_type", ""),
                    "bid": bid,
                    "ask": ask,
                    "midpoint": midpoint,
                    "open_interest": item.get("open_interest", 0),
                }
            )

        df = pd.DataFrame(records)
        df = df.sort_values("strike").reset_index(drop=True)
        valid_count = len(df[df["bid"] > 0])
        print(f"  有效报价（bid > 0）: {valid_count}/{len(df)}")
        return df

    def _select_vix_expirations(
        self, expirations: List[str]
    ) -> Tuple[str, int, str, int]:
        """
        按 CBOE VIX 方法论选择近月/次月到期日。

        CBOE 规则：
        - 近月到期日应在 23-37 天范围内（跨越 30 天标记的两侧）
        - 若最近的到期日 < 23 天，则顺延
        - 次月为近月之后的下一个到期日
        - 两个到期日应分别位于 30 天标记的两侧（近月 < 30 天，次月 > 30 天）

        如果找不到严格符合条件的到期日，退化为选择最接近 30 天的两个
        相邻到期日（一个 ≤30 天，一个 >30 天）。

        Returns:
            (近月到期日, 近月天数, 次月到期日, 次月天数)
        """
        today = datetime.now().date()
        valid_exps = []
        for exp_str in expirations:
            exp_date = datetime.strptime(exp_str, "%Y-%m-%d").date()
            days_to_exp = (exp_date - today).days
            if days_to_exp > 0:
                valid_exps.append((exp_str, days_to_exp))

        if len(valid_exps) < 2:
            raise ValueError(f"{self.raw_ticker} 有效到期日不足 2 个")

        # 策略 1：找跨越 30 天标记的一对（near ≤ 30, next > 30）
        below_30 = [(e, d) for e, d in valid_exps if d <= 30 and d >= 23]
        above_30 = [(e, d) for e, d in valid_exps if d > 30]

        if below_30 and above_30:
            near_exp, near_days = below_30[-1]  # 最接近 30 天的
            next_exp, next_days = above_30[0]   # 刚超过 30 天的
            return near_exp, near_days, next_exp, next_days

        # 策略 2：放宽近月下限到 7 天，仍要求跨越 30 天
        below_30_relaxed = [(e, d) for e, d in valid_exps if d <= 30 and d >= 7]
        if below_30_relaxed and above_30:
            near_exp, near_days = below_30_relaxed[-1]
            next_exp, next_days = above_30[0]
            return near_exp, near_days, next_exp, next_days

        # 策略 3：无法跨越 30 天，选择最接近 30 天的两个相邻到期日
        best_pair = None
        best_score = float("inf")
        for i in range(len(valid_exps) - 1):
            e1, d1 = valid_exps[i]
            e2, d2 = valid_exps[i + 1]
            if d1 < 7:
                continue
            score = abs(d1 - 30) + abs(d2 - 30)
            if score < best_score:
                best_score = score
                best_pair = (e1, d1, e2, d2)

        if best_pair:
            return best_pair

        # 最终退化：跳过 < 7 天的，取前两个
        fallback = [(e, d) for e, d in valid_exps if d >= 7]
        if len(fallback) >= 2:
            return fallback[0][0], fallback[0][1], fallback[1][0], fallback[1][1]

        raise ValueError(
            f"{self.raw_ticker} 无法找到合适的近月/次月到期日对。"
            f"可用到期日: {[f'{e}({d}天)' for e, d in valid_exps[:10]]}"
        )

    def get_chains_for_vix(self) -> Tuple[pd.DataFrame, pd.DataFrame, str, str]:
        """
        获取 VIX 计算所需的近月和次月期权链。

        按 CBOE VIX 方法论自动选择合适的近月/次月到期日：
        优先选择跨越 30 天标记的一对到期日（近月 23-30 天，次月 >30 天）。

        Returns:
            (近月期权链, 次月期权链, 近月到期日, 次月到期日)

        Raises:
            ValueError: 到期日不足或期权链流动性不足
        """
        expirations = self.get_option_expirations()
        if len(expirations) < 2:
            raise ValueError(
                f"{self.raw_ticker} 可用到期日不足，需要至少 2 个，当前: {expirations}"
            )

        near_exp, near_days, next_exp, next_days = self._select_vix_expirations(
            expirations
        )

        print(f"标的: {self.raw_ticker} ({self.underlying_ticker})")
        print(f"近月到期日: {near_exp} ({near_days}天)")
        print(f"次月到期日: {next_exp} ({next_days}天)")

        near_chain = self.get_option_chain(near_exp)
        next_chain = self.get_option_chain(next_exp)

        self._validate_chain(near_chain, near_exp, "近月")
        self._validate_chain(next_chain, next_exp, "次月")

        return near_chain, next_chain, near_exp, next_exp

    def _validate_chain(self, chain: pd.DataFrame, expiration: str, label: str):
        """验证期权链数据质量，流动性不足则报错。"""
        if chain.empty:
            raise ValueError(
                f"{self.raw_ticker} {label}期权链 ({expiration}) 为空，"
                f"该标的可能没有足够活跃的期权市场。"
            )

        valid_calls = chain[(chain["contract_type"] == "call") & (chain["bid"] > 0)]
        valid_puts = chain[(chain["contract_type"] == "put") & (chain["bid"] > 0)]
        total_valid = len(valid_calls) + len(valid_puts)

        if total_valid < MIN_OTM_OPTIONS:
            total_contracts = len(chain)
            if total_contracts > 0 and total_valid == 0:
                exp_date = datetime.strptime(expiration, "%Y-%m-%d").date()
                days_to_exp = (exp_date - datetime.now().date()).days
                reasons = [
                    f"{self.raw_ticker} {label}期权链 ({expiration}, {days_to_exp}天后到期) "
                    f"共 {total_contracts} 个合约，但 bid/ask 全部为 0。",
                    "可能原因：",
                    "  1. 当前处于美股非交易时间（美东 9:30-16:00），期权市场未开盘",
                    "  2. Polygon API 套餐不支持该标的的实时期权快照数据",
                    f"  3. 该到期日 ({expiration}) 的期权流动性极差，无做市商报价",
                    "建议：在美股交易时间内重试，或使用 --historical 获取历史数据。",
                ]
                raise ValueError("\n".join(reasons))
            raise ValueError(
                f"{self.raw_ticker} {label}期权链 ({expiration}) 流动性不足："
                f"有效报价仅 {total_valid} 条（需要至少 {MIN_OTM_OPTIONS} 条）。"
                f"该标的的期权市场可能不够活跃。"
            )

    # ------------------------------------------------------------------
    # 历史期权链获取方法（用于 VIX 回溯计算）
    # ------------------------------------------------------------------

    def get_historical_contracts(
        self, target_date: str, min_dte: int = 7, max_dte: int = 60
    ) -> List[Dict]:
        """
        通过 Contracts API (as_of) 获取历史某天存在的所有期权合约。

        Args:
            target_date: 目标日期 YYYY-MM-DD
            min_dte: 最小剩余天数（过滤掉即将到期的）
            max_dte: 最大剩余天数（过滤掉过远的）

        Returns:
            合约列表，每个元素含 ticker, strike_price, expiration_date, contract_type
        """
        cache_key = f"contracts_dte{min_dte}-{max_dte}"
        cache_file = _cache_path(self.raw_ticker, target_date, cache_key)
        cached = _read_cache(cache_file)
        if cached is not None:
            return cached

        target_dt = datetime.strptime(target_date, "%Y-%m-%d").date()
        exp_min = (target_dt + timedelta(days=min_dte)).strftime("%Y-%m-%d")
        exp_max = (target_dt + timedelta(days=max_dte)).strftime("%Y-%m-%d")

        url = f"{self.BASE_URL}/v3/reference/options/contracts"
        params = {
            "underlying_ticker": self.underlying_ticker,
            "as_of": target_date,
            "expiration_date.gte": exp_min,
            "expiration_date.lte": exp_max,
            "limit": 1000,
        }

        contracts = []
        resp = self.session.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

        for c in data.get("results", []):
            contracts.append({
                "ticker": c["ticker"],
                "strike_price": c["strike_price"],
                "expiration_date": c["expiration_date"],
                "contract_type": c["contract_type"],
            })

        while data.get("next_url"):
            resp = self.session.get(data["next_url"])
            resp.raise_for_status()
            data = resp.json()
            for c in data.get("results", []):
                contracts.append({
                    "ticker": c["ticker"],
                    "strike_price": c["strike_price"],
                    "expiration_date": c["expiration_date"],
                    "contract_type": c["contract_type"],
                })

        _write_cache(cache_file, contracts)
        return contracts

    def _fetch_contract_close(self, option_ticker: str, target_date: str) -> Optional[float]:
        """获取单个期权合约在目标日期的收盘价。"""
        url = (
            f"{self.BASE_URL}/v2/aggs/ticker/{option_ticker}"
            f"/range/1/day/{target_date}/{target_date}"
        )
        try:
            resp = self.session.get(url)
            resp.raise_for_status()
            data = resp.json()
            results = data.get("results", [])
            if results:
                return results[0].get("c")
        except requests.exceptions.HTTPError:
            pass
        return None

    def get_historical_option_chain(
        self, target_date: str, expiration_date: str,
        progress_callback=None,
    ) -> pd.DataFrame:
        """
        还原历史某天某个到期日的完整期权链。

        先用 Contracts API 查出合约列表，再用 Aggregates API 批量获取收盘价，
        拼装成与 get_option_chain() 相同格式的 DataFrame。

        Args:
            target_date: 目标交易日 YYYY-MM-DD
            expiration_date: 期权到期日 YYYY-MM-DD
            progress_callback: 可选的进度回调 fn(done, total)

        Returns:
            DataFrame (strike, contract_type, bid, ask, midpoint, open_interest)
        """
        cache_file = _cache_path(
            self.raw_ticker, target_date, f"chain_{expiration_date}"
        )
        cached = _read_cache(cache_file)
        if cached is not None:
            df = pd.DataFrame(cached)
            if not df.empty:
                return df.sort_values("strike").reset_index(drop=True)
            return df

        target_dt = datetime.strptime(target_date, "%Y-%m-%d").date()
        exp_dt = datetime.strptime(expiration_date, "%Y-%m-%d").date()
        dte = (exp_dt - target_dt).days
        if dte <= 0:
            return pd.DataFrame()

        contracts = self.get_historical_contracts(
            target_date, min_dte=dte, max_dte=dte
        )
        exp_contracts = [
            c for c in contracts if c["expiration_date"] == expiration_date
        ]

        if not exp_contracts:
            return pd.DataFrame()

        records = []
        total = len(exp_contracts)
        for i, c in enumerate(exp_contracts):
            close = self._fetch_contract_close(c["ticker"], target_date)
            if close is not None and close > 0:
                records.append({
                    "strike": c["strike_price"],
                    "contract_type": c["contract_type"],
                    "bid": close,
                    "ask": close,
                    "midpoint": close,
                    "open_interest": 0,
                })
            if progress_callback and (i + 1) % 50 == 0:
                progress_callback(i + 1, total)
            if (i + 1) % 5 == 0:
                time.sleep(0.05)

        _write_cache(cache_file, records)

        if not records:
            return pd.DataFrame()

        df = pd.DataFrame(records)
        df = df.sort_values("strike").reset_index(drop=True)
        return df

    def _select_historical_vix_expirations(
        self, contracts: List[Dict], target_date: str
    ) -> Tuple[str, int, str, int]:
        """
        从历史合约列表中按 CBOE 规则选择近月/次月到期日。
        逻辑与 _select_vix_expirations 相同，但基于 target_date 而非 today。
        """
        target_dt = datetime.strptime(target_date, "%Y-%m-%d").date()
        exp_set = sorted(set(c["expiration_date"] for c in contracts))

        valid_exps = []
        for exp_str in exp_set:
            exp_date = datetime.strptime(exp_str, "%Y-%m-%d").date()
            days_to_exp = (exp_date - target_dt).days
            if days_to_exp > 0:
                valid_exps.append((exp_str, days_to_exp))

        if len(valid_exps) < 2:
            raise ValueError(
                f"{self.raw_ticker} 在 {target_date} 的有效到期日不足 2 个"
            )

        below_30 = [(e, d) for e, d in valid_exps if 23 <= d <= 30]
        above_30 = [(e, d) for e, d in valid_exps if d > 30]

        if below_30 and above_30:
            near_exp, near_days = below_30[-1]
            next_exp, next_days = above_30[0]
            return near_exp, near_days, next_exp, next_days

        below_30_relaxed = [(e, d) for e, d in valid_exps if 7 <= d <= 30]
        if below_30_relaxed and above_30:
            near_exp, near_days = below_30_relaxed[-1]
            next_exp, next_days = above_30[0]
            return near_exp, near_days, next_exp, next_days

        best_pair = None
        best_score = float("inf")
        for i in range(len(valid_exps) - 1):
            e1, d1 = valid_exps[i]
            e2, d2 = valid_exps[i + 1]
            if d1 < 7:
                continue
            score = abs(d1 - 30) + abs(d2 - 30)
            if score < best_score:
                best_score = score
                best_pair = (e1, d1, e2, d2)

        if best_pair:
            return best_pair

        fallback = [(e, d) for e, d in valid_exps if d >= 7]
        if len(fallback) >= 2:
            return fallback[0][0], fallback[0][1], fallback[1][0], fallback[1][1]

        raise ValueError(
            f"{self.raw_ticker} 在 {target_date} 无法找到合适的近月/次月到期日对。"
            f"可用到期日: {[f'{e}({d}天)' for e, d in valid_exps[:10]]}"
        )

    def get_historical_chains_for_vix(
        self, target_date: str, progress_callback=None,
    ) -> Tuple[pd.DataFrame, pd.DataFrame, str, str]:
        """
        获取历史某天 VIX 计算所需的近月和次月期权链。

        组合 Contracts API (as_of) + Aggregates API 还原历史期权链，
        自动选择近月/次月到期日。

        Args:
            target_date: 目标交易日 YYYY-MM-DD
            progress_callback: 可选的进度回调

        Returns:
            (近月期权链, 次月期权链, 近月到期日, 次月到期日)
        """
        contracts = self.get_historical_contracts(target_date)
        if not contracts:
            raise ValueError(
                f"{self.raw_ticker} 在 {target_date} 没有找到任何期权合约数据"
            )

        near_exp, near_days, next_exp, next_days = (
            self._select_historical_vix_expirations(contracts, target_date)
        )

        near_chain = self.get_historical_option_chain(
            target_date, near_exp, progress_callback
        )
        next_chain = self.get_historical_option_chain(
            target_date, next_exp, progress_callback
        )

        if near_chain.empty:
            raise ValueError(
                f"{self.raw_ticker} 近月期权链 ({near_exp}) 在 {target_date} 无收盘价数据"
            )
        if next_chain.empty:
            raise ValueError(
                f"{self.raw_ticker} 次月期权链 ({next_exp}) 在 {target_date} 无收盘价数据"
            )

        return near_chain, next_chain, near_exp, next_exp


def get_risk_free_rate() -> float:
    """
    获取无风险利率（13 周美国国债利率）。

    使用 yfinance 获取 ^IRX（CBOE 13 Week Treasury Bill），
    返回年化利率（小数形式，如 0.05 表示 5%）。
    """
    try:
        irx = yf.Ticker("^IRX")
        hist = irx.history(period="5d")
        if hist.empty:
            print("⚠️  无法获取国债利率，使用默认值 0.05")
            return 0.05
        rate = hist["Close"].iloc[-1] / 100.0
        return rate
    except Exception as e:
        print(f"⚠️  获取国债利率失败: {e}，使用默认值 0.05")
        return 0.05


def get_historical_ohlc(ticker: str, days: int = 90) -> Optional[pd.DataFrame]:
    """
    通过 yfinance 获取标的的历史 OHLC 价格数据。

    已实现波动率计算需要额外的前置窗口（默认 21 天），
    因此实际获取 days + 60 天的数据以确保输出覆盖请求的天数。

    Args:
        ticker: 标的代码（如 TQQQ, USO, UGL）
        days: 需要的历史天数

    Returns:
        含 Open/High/Low/Close 列的 DataFrame（DatetimeIndex），失败返回 None
    """
    try:
        yf_ticker = ticker.upper()
        if yf_ticker in INDEX_TICKER_MAP:
            yf_map = {"SPX": "^GSPC", "NDX": "^NDX", "DJX": "^DJI", "RUT": "^RUT"}
            yf_ticker = yf_map.get(yf_ticker, yf_ticker)

        t = yf.Ticker(yf_ticker)
        end = datetime.now()
        start = end - timedelta(days=days + 60)
        hist = t.history(start=start, end=end)

        if hist.empty:
            print(f"⚠️  无法获取 {ticker} 的历史价格数据")
            return None

        hist.index = hist.index.tz_localize(None)
        return hist[['Open', 'High', 'Low', 'Close']]

    except Exception as e:
        print(f"⚠️  获取 {ticker} 历史价格失败: {e}")
        return None
