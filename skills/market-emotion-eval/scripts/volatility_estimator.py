#!/usr/bin/env python3
"""
已实现波动率估计器 — 从历史 OHLC 价格数据估算波动率

当标的没有对应的 CBOE 官方 VIX 指数（如 TQQQ、USO、UGL、GDXU）时，
使用历史价格数据计算已实现波动率 (Realized Volatility) 作为隐含波动率的替代。

提供三种估计器，精度递增：
1. Close-to-Close: 经典收盘价对数收益率标准差
2. Parkinson:      利用日内高低价，效率约为 CC 的 5 倍
3. Yang-Zhang:     综合隔夜跳空 + 日内波动 + 开收盘漂移修正，最优无偏估计

参考文献：
- Parkinson (1980) "The Extreme Value Method for Estimating the Variance of the Rate of Return"
- Yang & Zhang (2000) "Drift Independent Volatility Estimation Based on High, Low, Open, and Close Prices"
"""

import math
import numpy as np
import pandas as pd
from typing import Optional


TRADING_DAYS_PER_YEAR = 252


def close_to_close_volatility(
    prices: pd.DataFrame,
    window: int = 21,
    annualize: bool = True,
) -> pd.Series:
    """
    Close-to-Close 已实现波动率。

    最简单的估计器，仅使用收盘价。

    Args:
        prices: 含 'Close' 列的 OHLC DataFrame（DatetimeIndex）
        window: 滚动窗口天数（默认 21 ≈ 1 个月交易日）
        annualize: 是否年化

    Returns:
        滚动波动率 Series（百分比形式，如 25.0 表示 25%）
    """
    log_ret = np.log(prices['Close'] / prices['Close'].shift(1))
    vol = log_ret.rolling(window=window).std()
    if annualize:
        vol = vol * math.sqrt(TRADING_DAYS_PER_YEAR)
    return vol * 100


def parkinson_volatility(
    prices: pd.DataFrame,
    window: int = 21,
    annualize: bool = True,
) -> pd.Series:
    """
    Parkinson 已实现波动率。

    利用日内最高价和最低价，统计效率约为 Close-to-Close 的 5 倍。
    假设无漂移、连续交易（不考虑隔夜跳空）。

    公式: σ² = (1/4n·ln2) Σ (ln(H/L))²

    Args:
        prices: 含 'High', 'Low' 列的 OHLC DataFrame
        window: 滚动窗口天数
        annualize: 是否年化

    Returns:
        滚动波动率 Series（百分比形式）
    """
    log_hl = np.log(prices['High'] / prices['Low'])
    log_hl_sq = log_hl ** 2

    factor = 1.0 / (4.0 * math.log(2))
    variance = factor * log_hl_sq.rolling(window=window).mean()
    vol = np.sqrt(variance)

    if annualize:
        vol = vol * math.sqrt(TRADING_DAYS_PER_YEAR)
    return vol * 100


def yang_zhang_volatility(
    prices: pd.DataFrame,
    window: int = 21,
    annualize: bool = True,
) -> pd.Series:
    """
    Yang-Zhang 已实现波动率。

    综合三个分量：隔夜波动率 + Rogers-Satchell 日内波动率 + 开收盘漂移修正。
    在存在开盘跳空和漂移的情况下仍然是无偏、最小方差估计。

    公式:
      σ²_yz = σ²_overnight + k·σ²_close + (1-k)·σ²_rs
      k = 0.34 / (1.34 + (n+1)/(n-1))

    Args:
        prices: 含 'Open', 'High', 'Low', 'Close' 列的 OHLC DataFrame
        window: 滚动窗口天数
        annualize: 是否年化

    Returns:
        滚动波动率 Series（百分比形式）
    """
    log_oc = np.log(prices['Open'] / prices['Close'].shift(1))  # overnight
    log_co = np.log(prices['Close'] / prices['Open'])            # open-to-close

    log_ho = np.log(prices['High'] / prices['Open'])
    log_lo = np.log(prices['Low'] / prices['Open'])
    log_hc = np.log(prices['High'] / prices['Close'])
    log_lc = np.log(prices['Low'] / prices['Close'])

    # Rogers-Satchell 方差
    rs = log_ho * log_hc + log_lo * log_lc

    n = window
    k = 0.34 / (1.34 + (n + 1) / (n - 1))

    overnight_var = log_oc.rolling(window=window).var()
    close_var = log_co.rolling(window=window).var()
    rs_var = rs.rolling(window=window).mean()

    yz_var = overnight_var + k * close_var + (1 - k) * rs_var
    yz_var = yz_var.clip(lower=0)
    vol = np.sqrt(yz_var)

    if annualize:
        vol = vol * math.sqrt(TRADING_DAYS_PER_YEAR)
    return vol * 100


ESTIMATOR_MAP = {
    "close": close_to_close_volatility,
    "parkinson": parkinson_volatility,
    "yang-zhang": yang_zhang_volatility,
}

ESTIMATOR_LABELS = {
    "close": "Close-to-Close 已实现波动率",
    "parkinson": "Parkinson 已实现波动率（高低价）",
    "yang-zhang": "Yang-Zhang 已实现波动率（OHLC）",
}


def compute_historical_rv(
    prices: pd.DataFrame,
    window: int = 21,
    method: str = "yang-zhang",
) -> pd.DataFrame:
    """
    计算历史已实现波动率并附加情绪分数。

    Args:
        prices: yfinance 返回的 OHLC DataFrame（需含 Open/High/Low/Close）
        window: 滚动窗口天数
        method: 估计器名称 ("close", "parkinson", "yang-zhang")

    Returns:
        DataFrame，含列：date, rv (已实现波动率), Open/High/Low/Close (波动率 OHLC)
    """
    estimator = ESTIMATOR_MAP.get(method)
    if estimator is None:
        raise ValueError(f"未知估计器: {method}，可选: {list(ESTIMATOR_MAP.keys())}")

    rv_series = estimator(prices, window=window, annualize=True)

    # 同时用三种方法算出 OHLC 形式的波动率（用于 K 线图）
    # Open = 当日开盘时刻的滚动波动率估计（用前一日收盘替代）
    # Close = 当日收盘时刻的滚动波动率
    # High/Low = 用 Parkinson 的上下界近似
    rv_close = rv_series
    rv_open = rv_series.shift(1)

    # 简化的 High/Low 估计：在窗口内取波动率的滚动最大/最小值
    rv_high = rv_series.rolling(window=5, min_periods=1).max()
    rv_low = rv_series.rolling(window=5, min_periods=1).min()

    result = pd.DataFrame({
        'rv': rv_close,
        'rv_open': rv_open,
        'rv_high': rv_high,
        'rv_low': rv_low,
        'rv_close': rv_close,
    }, index=prices.index)

    result = result.dropna()
    return result
