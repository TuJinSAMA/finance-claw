#!/usr/bin/env python3
"""
CBOE VIX 计算引擎

严格遵循 CBOE VIX 白皮书方法论（无模型隐含波动率）：
https://cdn.cboe.com/resources/indices/Cboe_Volatility_Index_Mathematics_Methodology.pdf

核心公式：
  σ² = (2/T) Σ (ΔKᵢ/Kᵢ²) e^(RT) Q(Kᵢ) - (1/T)(F/K₀ - 1)²
  VIX = 100 × √[ T₁σ₁²(N_T₂-N₃₀)/(N_T₂-N_T₁) + T₂σ₂²(N₃₀-N_T₁)/(N_T₂-N_T₁) ] × N₃₆₅/N₃₀ ]
"""

import math
import numpy as np
import pandas as pd
from datetime import datetime
from typing import Dict, Optional, Tuple


MINUTES_PER_DAY = 1440
MINUTES_PER_YEAR = 525600
MINUTES_30_DAYS = 43200
MINUTES_365_DAYS = 525600


MARKET_CLOSE_MINUTES = 960  # 16:00 ET = 960 minutes from midnight


def calculate_T(
    expiration_date: str,
    settlement_time_minutes: int = 510,
    as_of: Optional[datetime] = None,
) -> float:
    """
    计算到期时间 T（以年为单位，精确到分钟）。

    CBOE 使用分钟精度：
      T = (M_current_day + M_settlement_day + M_other_days) / minutes_per_year

    Args:
        expiration_date: 到期日 YYYY-MM-DD
        settlement_time_minutes: 结算时刻距午夜的分钟数（SPX AM 结算 = 8:30 ET = 510 分钟）
        as_of: 基准时间点。None 表示当前时刻；传入历史日期时使用该日收盘时刻 (16:00 ET)

    Returns:
        T 值（年化）
    """
    if as_of is not None:
        now = as_of.replace(hour=16, minute=0, second=0, microsecond=0)
    else:
        now = datetime.now()
    exp = datetime.strptime(expiration_date, "%Y-%m-%d")

    minutes_current_day = (MINUTES_PER_DAY - now.hour * 60 - now.minute)
    minutes_settlement_day = settlement_time_minutes

    full_days = (exp.date() - now.date()).days - 1
    if full_days < 0:
        full_days = 0
    minutes_other_days = full_days * MINUTES_PER_DAY

    total_minutes = minutes_current_day + minutes_settlement_day + minutes_other_days
    T = total_minutes / MINUTES_PER_YEAR

    return max(T, 1e-10)


def calculate_forward_price(chain: pd.DataFrame, R: float, T: float) -> float:
    """
    计算远期价格 F。

    CBOE 方法：选择看涨/看跌中间价差绝对值最小的行权价，
    F = Strike + e^(RT) × (Call_mid - Put_mid)

    Args:
        chain: 期权链 DataFrame（需包含 strike, contract_type, midpoint）
        R: 无风险利率
        T: 到期时间（年化）

    Returns:
        远期价格 F
    """
    calls = chain[chain["contract_type"] == "call"].set_index("strike")
    puts = chain[chain["contract_type"] == "put"].set_index("strike")

    common_strikes = sorted(set(calls.index) & set(puts.index))
    if not common_strikes:
        raise ValueError("无法找到同时有看涨和看跌报价的行权价")

    min_diff = float("inf")
    best_strike = common_strikes[0]

    for K in common_strikes:
        call_mid = calls.loc[K, "midpoint"]
        put_mid = puts.loc[K, "midpoint"]
        if isinstance(call_mid, pd.Series):
            call_mid = call_mid.iloc[0]
        if isinstance(put_mid, pd.Series):
            put_mid = put_mid.iloc[0]

        if call_mid <= 0 or put_mid <= 0:
            continue

        diff = abs(call_mid - put_mid)
        if diff < min_diff:
            min_diff = diff
            best_strike = K

    call_mid = calls.loc[best_strike, "midpoint"]
    put_mid = puts.loc[best_strike, "midpoint"]
    if isinstance(call_mid, pd.Series):
        call_mid = call_mid.iloc[0]
    if isinstance(put_mid, pd.Series):
        put_mid = put_mid.iloc[0]

    F = best_strike + math.exp(R * T) * (call_mid - put_mid)
    return F


def determine_K0(strikes: list, F: float) -> float:
    """
    确定 K₀：低于远期价格 F 的第一个（最高的）行权价。

    Args:
        strikes: 排序后的行权价列表
        F: 远期价格

    Returns:
        K₀
    """
    K0 = strikes[0]
    for K in strikes:
        if K < F:
            K0 = K
        else:
            break
    return K0


def filter_otm_options(chain: pd.DataFrame, K0: float) -> pd.DataFrame:
    """
    筛选虚值（OTM）期权并确定每个行权价使用的报价。

    CBOE 规则：
    - Kᵢ < K₀: 使用看跌期权（OTM put）
    - Kᵢ > K₀: 使用看涨期权（OTM call）
    - Kᵢ = K₀: 使用看涨和看跌的均值
    - 从 K₀ 向两侧展开，遇到连续两个 bid=0 的期权则截断

    Args:
        chain: 完整期权链
        K0: 基准行权价

    Returns:
        筛选后的 DataFrame，包含 strike, Q（使用的期权中间价）
    """
    calls = chain[chain["contract_type"] == "call"].copy()
    puts = chain[chain["contract_type"] == "put"].copy()

    calls_by_strike = calls.set_index("strike")
    puts_by_strike = puts.set_index("strike")

    all_strikes = sorted(set(chain["strike"].unique()))

    records = []

    # K₀ 处：使用看涨和看跌均值
    K0_mid = 0
    if K0 in calls_by_strike.index and K0 in puts_by_strike.index:
        c = calls_by_strike.loc[K0]
        p = puts_by_strike.loc[K0]
        c_mid = c["midpoint"].iloc[0] if isinstance(c["midpoint"], pd.Series) else c["midpoint"]
        p_mid = p["midpoint"].iloc[0] if isinstance(p["midpoint"], pd.Series) else p["midpoint"]
        K0_mid = (c_mid + p_mid) / 2
    elif K0 in puts_by_strike.index:
        p = puts_by_strike.loc[K0]
        K0_mid = p["midpoint"].iloc[0] if isinstance(p["midpoint"], pd.Series) else p["midpoint"]
    elif K0 in calls_by_strike.index:
        c = calls_by_strike.loc[K0]
        K0_mid = c["midpoint"].iloc[0] if isinstance(c["midpoint"], pd.Series) else c["midpoint"]

    if K0_mid > 0:
        records.append({"strike": K0, "Q": K0_mid})

    # 向下展开（K < K₀）：使用看跌期权
    lower_strikes = sorted([k for k in all_strikes if k < K0], reverse=True)
    consecutive_zero = 0
    for K in lower_strikes:
        if K not in puts_by_strike.index:
            consecutive_zero += 1
            if consecutive_zero >= 2:
                break
            continue

        row = puts_by_strike.loc[K]
        bid = row["bid"].iloc[0] if isinstance(row["bid"], pd.Series) else row["bid"]
        mid = row["midpoint"].iloc[0] if isinstance(row["midpoint"], pd.Series) else row["midpoint"]

        if bid <= 0:
            consecutive_zero += 1
            if consecutive_zero >= 2:
                break
            continue

        consecutive_zero = 0
        if mid > 0:
            records.append({"strike": K, "Q": mid})

    # 向上展开（K > K₀）：使用看涨期权
    upper_strikes = sorted([k for k in all_strikes if k > K0])
    consecutive_zero = 0
    for K in upper_strikes:
        if K not in calls_by_strike.index:
            consecutive_zero += 1
            if consecutive_zero >= 2:
                break
            continue

        row = calls_by_strike.loc[K]
        bid = row["bid"].iloc[0] if isinstance(row["bid"], pd.Series) else row["bid"]
        mid = row["midpoint"].iloc[0] if isinstance(row["midpoint"], pd.Series) else row["midpoint"]

        if bid <= 0:
            consecutive_zero += 1
            if consecutive_zero >= 2:
                break
            continue

        consecutive_zero = 0
        if mid > 0:
            records.append({"strike": K, "Q": mid})

    df = pd.DataFrame(records).sort_values("strike").reset_index(drop=True)
    return df


def calculate_delta_K(strikes: list) -> Dict[float, float]:
    """
    计算每个行权价的 ΔKᵢ。

    CBOE 规则：ΔKᵢ = (Kᵢ₊₁ - Kᵢ₋₁) / 2
    边界处：ΔK = 与相邻行权价的差值

    Args:
        strikes: 排序后的行权价列表

    Returns:
        {行权价: ΔK} 字典
    """
    delta_k = {}
    n = len(strikes)

    if n == 0:
        return delta_k
    if n == 1:
        delta_k[strikes[0]] = 1.0
        return delta_k

    for i in range(n):
        if i == 0:
            delta_k[strikes[i]] = strikes[1] - strikes[0]
        elif i == n - 1:
            delta_k[strikes[i]] = strikes[-1] - strikes[-2]
        else:
            delta_k[strikes[i]] = (strikes[i + 1] - strikes[i - 1]) / 2

    return delta_k


def calculate_sigma_squared(
    otm_options: pd.DataFrame,
    K0: float,
    F: float,
    R: float,
    T: float,
) -> float:
    """
    计算单个到期月的 σ²。

    公式：σ² = (2/T) Σ (ΔKᵢ/Kᵢ²) e^(RT) Q(Kᵢ) - (1/T)(F/K₀ - 1)²

    Args:
        otm_options: 筛选后的虚值期权 DataFrame（strike, Q）
        K0: 基准行权价
        F: 远期价格
        R: 无风险利率
        T: 到期时间（年化）

    Returns:
        σ² 值
    """
    if otm_options.empty:
        raise ValueError("虚值期权列表为空，无法计算 σ²")

    strikes = sorted(otm_options["strike"].tolist())
    delta_k = calculate_delta_K(strikes)

    summation = 0.0
    for _, row in otm_options.iterrows():
        Ki = row["strike"]
        Qi = row["Q"]
        dK = delta_k.get(Ki, 0)
        summation += (dK / (Ki * Ki)) * math.exp(R * T) * Qi

    sigma_sq = (2.0 / T) * summation - (1.0 / T) * ((F / K0) - 1) ** 2

    return sigma_sq


def calculate_vix(
    sigma1_sq: float,
    sigma2_sq: float,
    T1: float,
    T2: float,
    N_T1: float,
    N_T2: float,
) -> float:
    """
    通过近月和次月 σ² 进行时间加权插值，计算最终 VIX。

    公式：
    VIX = 100 × √[ T₁σ₁²(N_T₂-N₃₀)/(N_T₂-N_T₁)
                   + T₂σ₂²(N₃₀-N_T₁)/(N_T₂-N_T₁) ] × N₃₆₅/N₃₀ ]

    Args:
        sigma1_sq: 近月 σ²
        sigma2_sq: 次月 σ²
        T1: 近月到期时间（年化）
        T2: 次月到期时间（年化）
        N_T1: 近月到期分钟数
        N_T2: 次月到期分钟数

    Returns:
        VIX 值
    """
    N_30 = MINUTES_30_DAYS
    N_365 = MINUTES_365_DAYS

    denom = N_T2 - N_T1
    if denom == 0:
        raise ValueError("近月和次月到期时间相同，无法插值")

    w1 = (N_T2 - N_30) / denom
    w2 = (N_30 - N_T1) / denom

    variance = T1 * sigma1_sq * w1 + T2 * sigma2_sq * w2
    variance = variance * (N_365 / N_30)

    if variance < 0:
        raise ValueError(f"方差为负 ({variance:.6f})，数据可能有问题")

    vix = 100.0 * math.sqrt(variance)
    return vix


def compute_vix(
    near_chain: pd.DataFrame,
    next_chain: pd.DataFrame,
    near_expiration: str,
    next_expiration: str,
    R: float,
    as_of: Optional[datetime] = None,
) -> Dict:
    """
    CBOE VIX 计算主入口。

    Args:
        near_chain: 近月期权链 DataFrame
        next_chain: 次月期权链 DataFrame
        near_expiration: 近月到期日 (YYYY-MM-DD)
        next_expiration: 次月到期日 (YYYY-MM-DD)
        R: 无风险利率
        as_of: 历史基准日期，None 表示当前时刻

    Returns:
        包含 VIX 值和所有中间计算结果的字典
    """
    T1 = calculate_T(near_expiration, as_of=as_of)
    T2 = calculate_T(next_expiration, as_of=as_of)

    N_T1 = T1 * MINUTES_PER_YEAR
    N_T2 = T2 * MINUTES_PER_YEAR

    # 近月计算
    F1 = calculate_forward_price(near_chain, R, T1)
    strikes1 = sorted(near_chain["strike"].unique())
    K0_1 = determine_K0(strikes1, F1)
    otm1 = filter_otm_options(near_chain, K0_1)
    sigma1_sq = calculate_sigma_squared(otm1, K0_1, F1, R, T1)

    # 次月计算
    F2 = calculate_forward_price(next_chain, R, T2)
    strikes2 = sorted(next_chain["strike"].unique())
    K0_2 = determine_K0(strikes2, F2)
    otm2 = filter_otm_options(next_chain, K0_2)
    sigma2_sq = calculate_sigma_squared(otm2, K0_2, F2, R, T2)

    # 时间加权插值
    vix = calculate_vix(sigma1_sq, sigma2_sq, T1, T2, N_T1, N_T2)

    return {
        "vix": round(vix, 4),
        "near_month": {
            "expiration": near_expiration,
            "T": round(T1, 6),
            "F": round(F1, 2),
            "K0": K0_1,
            "sigma_squared": round(sigma1_sq, 8),
            "sigma": round(math.sqrt(max(sigma1_sq, 0)), 6),
            "num_options": len(otm1),
        },
        "next_month": {
            "expiration": next_expiration,
            "T": round(T2, 6),
            "F": round(F2, 2),
            "K0": K0_2,
            "sigma_squared": round(sigma2_sq, 8),
            "sigma": round(math.sqrt(max(sigma2_sq, 0)), 6),
            "num_options": len(otm2),
        },
        "risk_free_rate": R,
    }
