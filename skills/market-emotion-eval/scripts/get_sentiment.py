#!/usr/bin/env python3
"""
统一情绪评估脚本 — 基于 CBOE VIX 方法论

支持任意有活跃期权市场的标的（指数/个股/ETF），
从期权链计算隐含波动率并映射为 0-100 情绪分数。

用法：
  python get_sentiment.py                     # 默认 SPX
  python get_sentiment.py AAPL --current      # AAPL 实时情绪
  python get_sentiment.py NDX --historical    # NDX 历史情绪
  python get_sentiment.py SPY --format json   # JSON 输出
"""

import math
import yfinance as yf
import pandas as pd
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import argparse
import warnings
import os
import sys
import mplfinance as mpf
import matplotlib

matplotlib.use('Agg')
warnings.filterwarnings('ignore')

script_dir = os.path.dirname(os.path.abspath(__file__))
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)

from polygon_client import (
    PolygonClient, get_risk_free_rate, get_historical_vix_ticker,
    get_leveraged_etf_config, get_historical_ohlc,
)
from vix_calculator import compute_vix
from volatility_estimator import compute_historical_rv, ESTIMATOR_LABELS


class SentimentAnalyzer:
    """基于 CBOE VIX 方法论的统一情绪分析器"""

    SENTIMENT_RANGES = [
        (0, 25, "极度恐慌", "Extreme Fear"),
        (25, 45, "恐慌", "Fear"),
        (45, 55, "中性", "Neutral"),
        (55, 75, "贪婪", "Greed"),
        (75, 100, "极度贪婪", "Extreme Greed")
    ]

    # 不同资产类别的基准 IV 中心点（无杠杆时的历史均值附近）
    # 杠杆 ETF 的 IV ≈ 底层资产 IV × 杠杆倍数（近似关系）
    BASE_IV_CENTER = {
        "index":     20,   # SPX 历史均值 ~19-20
        "equity":    25,   # 个股/行业 ETF 通常比大盘指数高
        "commodity": 25,   # 商品类通常波动较大
    }

    def __init__(self, ticker: str = "SPX", api_key: Optional[str] = None):
        self.ticker = ticker.upper()
        self.api_key = api_key
        self._polygon_client = None
        self._etf_config = get_leveraged_etf_config(self.ticker)

    @property
    def polygon_client(self) -> PolygonClient:
        if self._polygon_client is None:
            self._polygon_client = PolygonClient(ticker=self.ticker, api_key=self.api_key)
        return self._polygon_client

    @property
    def leverage(self) -> int:
        if self._etf_config:
            return self._etf_config["leverage"]
        return 1

    @property
    def asset_class(self) -> str:
        if self._etf_config:
            return self._etf_config["asset_class"]
        if self.ticker in ("SPX", "NDX", "DJX", "RUT", "OEX"):
            return "index"
        return "equity"

    def _get_iv_center(self) -> float:
        """
        根据标的的资产类别和杠杆倍数，计算 sigmoid 映射的 IV 中心点。

        杠杆 ETF 的隐含波动率大致等于底层资产 IV × 杠杆倍数，
        因此中心点也需要相应放大，才能让情绪分数在合理区间。
        """
        base = self.BASE_IV_CENTER.get(self.asset_class, 20)
        return base * self.leverage

    def _get_sigmoid_steepness(self) -> float:
        """
        sigmoid 陡度参数。中心点越大（高杠杆/高波动资产），
        陡度应相应降低，保持分数分布的区分度。
        """
        center = self._get_iv_center()
        return 3.0 / center

    def _classify_sentiment(self, score: float) -> Dict[str, str]:
        for min_val, max_val, cn_label, en_label in self.SENTIMENT_RANGES:
            if min_val <= score < max_val:
                return {"cn": cn_label, "en": en_label}
        return {"cn": "极度贪婪", "en": "Extreme Greed"}

    def vix_to_score(self, vix_value: float) -> float:
        """
        将 VIX 值映射为 0-100 情绪分数（VIX 越高 -> 分数越低 -> 越恐慌）。

        使用 sigmoid 连续映射，中心点和陡度根据标的的杠杆倍数和资产类别自动校准：
        - SPX (1x 指数): 中心 20, 陡度 0.15
        - TQQQ (3x 股票): 中心 75, 陡度 0.04
        - USO (1x 商品): 中心 25, 陡度 0.12
        - UGL (2x 商品): 中心 50, 陡度 0.06
        """
        center = self._get_iv_center()
        steepness = self._get_sigmoid_steepness()
        score = 100.0 / (1.0 + math.exp(steepness * (vix_value - center)))
        return max(0.0, min(100.0, score))

    def calculate_realtime_vix(self) -> Optional[Dict]:
        """
        使用 Polygon.io 期权链数据，按 CBOE 方法论实时计算隐含波动率。

        Returns:
            包含 VIX 值、情绪分数和计算明细的字典；失败返回 None
        """
        try:
            print(f"正在获取 {self.ticker} 期权链数据...")
            near_chain, next_chain, near_exp, next_exp = self.polygon_client.get_chains_for_vix()

            print("正在获取无风险利率...")
            R = get_risk_free_rate()
            print(f"无风险利率: {R:.4f} ({R*100:.2f}%)")

            print("正在计算隐含波动率...")
            vix_result = compute_vix(near_chain, next_chain, near_exp, next_exp, R)

            vix_value = vix_result["vix"]
            score = self.vix_to_score(vix_value)
            sentiment = self._classify_sentiment(score)

            result = {
                'ticker': self.ticker,
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'score': round(score, 2),
                'sentiment_cn': sentiment['cn'],
                'sentiment_en': sentiment['en'],
                'vix': round(vix_value, 4),
                'method': f'CBOE VIX methodology (computed from {self.ticker} options)',
                'components': {
                    'near_month': vix_result['near_month'],
                    'next_month': vix_result['next_month'],
                    'risk_free_rate': vix_result['risk_free_rate'],
                }
            }

            if self._etf_config:
                result['leverage'] = self.leverage
                result['asset_class'] = self.asset_class
                result['underlying'] = self._etf_config['underlying']
                result['calibration'] = {
                    'iv_center': self._get_iv_center(),
                    'sigmoid_steepness': round(self._get_sigmoid_steepness(), 4),
                    'note': (
                        f'{self.leverage}x 杠杆 → IV 中心点 '
                        f'{self._get_iv_center()}（基准 {self.BASE_IV_CENTER.get(self.asset_class, 20)} × {self.leverage}）'
                    ),
                }

            return result

        except Exception as e:
            print(f"❌ {self.ticker} 实时隐含波动率计算失败: {e}")
            import traceback
            traceback.print_exc()
            return None

    def calculate_fallback_vix(self) -> Optional[Dict]:
        """
        降级方案（仅限 SPX）：直接从 yfinance 读取 CBOE 官方 ^VIX 收盘价。
        """
        if self.ticker != "SPX":
            return None

        try:
            print("正在使用降级方案：读取 CBOE 官方 ^VIX...")
            vix_ticker = yf.Ticker("^VIX")
            vix_data = vix_ticker.history(period="5d")

            if vix_data.empty:
                return None

            vix_value = float(vix_data['Close'].iloc[-1])
            score = self.vix_to_score(vix_value)
            sentiment = self._classify_sentiment(score)

            return {
                'ticker': self.ticker,
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'score': round(score, 2),
                'sentiment_cn': sentiment['cn'],
                'sentiment_en': sentiment['en'],
                'vix': round(vix_value, 4),
                'method': 'CBOE VIX (read from ^VIX, fallback)',
                'components': {
                    'note': '降级模式：直接读取 CBOE 官方 VIX 收盘价，非实时计算'
                }
            }

        except Exception as e:
            print(f"❌ 降级方案也失败: {e}")
            return None

    def calculate_sentiment_score(self) -> Optional[Dict]:
        """
        计算当前情绪分数。

        优先使用 Polygon API 实时计算，SPX 失败时降级为读取 ^VIX，
        其他标的无降级。
        """
        result = self.calculate_realtime_vix()
        if result is None:
            if self.ticker == "SPX":
                print("⚠️  实时计算失败，尝试降级方案...")
                result = self.calculate_fallback_vix()
            else:
                print(f"❌ {self.ticker} 不支持降级方案，仅 SPX 可降级为读取 ^VIX")
        return result

    def calculate_historical_sentiment(
        self, days: int = 30, rv_method: str = "yang-zhang"
    ) -> Optional[List[Dict]]:
        """
        获取历史情绪数据。

        三级优先级：
        1. CBOE 官方 VIX 指数（SPX→^VIX, NDX→^VXN, DJX→^VXD）
        2. Polygon 历史期权链回溯计算（用 Contracts API + Aggregates API 还原历史期权链）
        3. 已实现波动率 (Realized Volatility) 作为最终降级

        Args:
            days: 历史天数
            rv_method: 已实现波动率估计器 ("close", "parkinson", "yang-zhang")
        """
        hist_ticker = get_historical_vix_ticker(self.ticker)

        if hist_ticker is not None:
            return self._historical_from_vix_index(hist_ticker, days)

        result = self._historical_from_polygon_vix(days)
        if result is not None:
            return result

        print("⚠️  Polygon 历史回溯失败，降级为已实现波动率估算...")
        return self._historical_from_realized_vol(days, rv_method)

    def _historical_from_vix_index(
        self, hist_ticker: str, days: int
    ) -> Optional[List[Dict]]:
        """从 CBOE 官方 VIX 指数获取历史数据。"""
        try:
            print(f"正在获取 {self.ticker} 历史波动率数据 ({hist_ticker})...")
            vix_yf = yf.Ticker(hist_ticker)
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days + 10)
            vix_data = vix_yf.history(start=start_date, end=end_date)

            if vix_data.empty:
                print(f"❌ 无法获取 {hist_ticker} 历史数据")
                return None

            vix_data.index = vix_data.index.tz_localize(None)

            result = []
            data_slice = vix_data.tail(days)

            for date, row in data_slice.iterrows():
                vix_close = float(row['Close'])
                score = self.vix_to_score(vix_close)
                sentiment = self._classify_sentiment(score)

                result.append({
                    'date': date.strftime('%Y-%m-%d'),
                    'score': round(score, 2),
                    'sentiment_cn': sentiment['cn'],
                    'sentiment_en': sentiment['en'],
                    'vix_open': round(float(row['Open']), 2),
                    'vix_high': round(float(row['High']), 2),
                    'vix_low': round(float(row['Low']), 2),
                    'vix_close': round(vix_close, 2),
                    'data_source': f'CBOE {hist_ticker}',
                })

            return result

        except Exception as e:
            print(f"❌ 获取历史数据失败: {e}")
            import traceback
            traceback.print_exc()
            return None

    def _historical_from_polygon_vix(self, days: int) -> Optional[List[Dict]]:
        """
        通过 Polygon 历史期权链回溯计算 VIX。

        对每个历史交易日，用 Contracts API (as_of) + Aggregates API 还原期权链，
        代入 CBOE VIX 公式计算隐含波动率。
        """
        try:
            print(f"正在通过 Polygon 历史期权链回溯计算 {self.ticker} VIX...")
            print(f"  预计需要 3-5 分钟（首次运行，后续有缓存会更快）")

            R = get_risk_free_rate()

            prices = get_historical_ohlc(self.ticker, days=days)
            if prices is None:
                print(f"❌ 无法获取 {self.ticker} 历史价格，无法确定交易日")
                return None

            trading_dates = [d.strftime("%Y-%m-%d") for d in prices.tail(days).index]

            result = []
            total = len(trading_dates)
            success_count = 0
            fail_count = 0

            for i, target_date in enumerate(trading_dates):
                print(f"  正在计算第 {i+1}/{total} 天 ({target_date})...", end="", flush=True)
                try:
                    near_chain, next_chain, near_exp, next_exp = (
                        self.polygon_client.get_historical_chains_for_vix(target_date)
                    )

                    as_of_dt = datetime.strptime(target_date, "%Y-%m-%d")
                    vix_result = compute_vix(
                        near_chain, next_chain, near_exp, next_exp, R,
                        as_of=as_of_dt,
                    )

                    vix_value = vix_result["vix"]
                    score = self.vix_to_score(vix_value)
                    sentiment = self._classify_sentiment(score)

                    result.append({
                        'date': target_date,
                        'score': round(score, 2),
                        'sentiment_cn': sentiment['cn'],
                        'sentiment_en': sentiment['en'],
                        'vix_open': round(vix_value, 2),
                        'vix_high': round(vix_value, 2),
                        'vix_low': round(vix_value, 2),
                        'vix_close': round(vix_value, 2),
                        'data_source': 'Polygon 历史期权链回溯',
                    })
                    success_count += 1
                    print(f" VIX={vix_value:.2f}")

                except Exception as e:
                    fail_count += 1
                    print(f" 跳过 ({e})")
                    continue

            if not result:
                print(f"❌ Polygon 回溯计算全部失败（{fail_count}/{total} 天）")
                return None

            print(f"\n✅ Polygon 回溯完成: {success_count}/{total} 天成功, {fail_count} 天跳过")
            return result

        except Exception as e:
            print(f"❌ Polygon 历史回溯失败: {e}")
            import traceback
            traceback.print_exc()
            return None

    def _historical_from_realized_vol(
        self, days: int, method: str = "yang-zhang"
    ) -> Optional[List[Dict]]:
        """从历史价格计算已实现波动率作为 VIX 替代。"""
        try:
            method_label = ESTIMATOR_LABELS.get(method, method)
            print(f"正在获取 {self.ticker} 历史价格数据...")
            print(f"  估计器: {method_label}")
            print(f"  注意: 已实现波动率是对隐含波动率的近似，非精确 VIX")

            prices = get_historical_ohlc(self.ticker, days=days)
            if prices is None:
                return None

            rv_data = compute_historical_rv(prices, window=21, method=method)
            if rv_data.empty:
                print(f"❌ {self.ticker} 波动率计算结果为空")
                return None

            data_slice = rv_data.tail(days)

            result = []
            for date, row in data_slice.iterrows():
                rv_close = float(row['rv_close'])
                score = self.vix_to_score(rv_close)
                sentiment = self._classify_sentiment(score)

                result.append({
                    'date': date.strftime('%Y-%m-%d'),
                    'score': round(score, 2),
                    'sentiment_cn': sentiment['cn'],
                    'sentiment_en': sentiment['en'],
                    'vix_open': round(float(row['rv_open']), 2),
                    'vix_high': round(float(row['rv_high']), 2),
                    'vix_low': round(float(row['rv_low']), 2),
                    'vix_close': round(rv_close, 2),
                    'data_source': f'Realized Vol ({method})',
                })

            return result

        except Exception as e:
            print(f"❌ 获取历史数据失败: {e}")
            import traceback
            traceback.print_exc()
            return None


def display_current_sentiment(data: Dict, format_type: str = "table"):
    """显示当前情绪"""
    ticker = data.get('ticker', '')
    print("\n" + "="*70)
    print(f"📊 {ticker} 情绪指数 (Sentiment Index)")
    print("="*70)

    if format_type == "json":
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(f"\n标的: {ticker}")
        if data.get('underlying'):
            print(f"底层资产: {data['underlying']}")
        if data.get('leverage') and data['leverage'] > 1:
            print(f"杠杆倍数: {data['leverage']}x")
        print(f"更新时间: {data['timestamp']}")
        print(f"计算方法: {data['method']}")
        print(f"\n隐含波动率 (IV): {data['vix']:.2f}")
        print(f"情绪分数: {data['score']:.2f}/100")
        print(f"情绪分类: {data['sentiment_cn']} ({data['sentiment_en']})")

        calibration = data.get('calibration')
        if calibration:
            print(f"\n校准参数:")
            print(f"  ├─ {calibration['note']}")
            print(f"  └─ sigmoid 陡度: {calibration['sigmoid_steepness']}")

        components = data.get('components', {})
        near = components.get('near_month')
        if near:
            print(f"\n计算明细:")
            print(f"  ├─ 近月期权 ({near['expiration']}):")
            print(f"  │  ├─ 到期时间 T: {near['T']:.6f} 年")
            print(f"  │  ├─ 远期价格 F: {near['F']:.2f}")
            print(f"  │  ├─ 基准行权价 K₀: {near['K0']:.0f}")
            print(f"  │  ├─ σ: {near['sigma']:.6f}")
            print(f"  │  └─ 使用期权数: {near['num_options']}")

            next_m = components.get('next_month')
            if next_m:
                print(f"  ├─ 次月期权 ({next_m['expiration']}):")
                print(f"  │  ├─ 到期时间 T: {next_m['T']:.6f} 年")
                print(f"  │  ├─ 远期价格 F: {next_m['F']:.2f}")
                print(f"  │  ├─ 基准行权价 K₀: {next_m['K0']:.0f}")
                print(f"  │  ├─ σ: {next_m['sigma']:.6f}")
                print(f"  │  └─ 使用期权数: {next_m['num_options']}")

            R = components.get('risk_free_rate', 0)
            print(f"  └─ 无风险利率: {R:.4f} ({R*100:.2f}%)")
        else:
            note = components.get('note', '')
            if note:
                print(f"\n注意: {note}")

    print("="*70 + "\n")


def generate_vix_kline_chart(data: List[Dict], ticker: str) -> Optional[str]:
    """
    生成 VIX K 线图（蜡烛图）并保存为 PNG。

    主图：VIX OHLC 蜡烛图
    副图：情绪分数折线 + 分类阈值参考线

    Returns:
        图片绝对路径；失败返回 None
    """
    try:
        df = pd.DataFrame(data)
        df.index = pd.DatetimeIndex(df['date'])
        ohlc = df.rename(columns={
            'vix_open': 'Open',
            'vix_high': 'High',
            'vix_low': 'Low',
            'vix_close': 'Close',
        })[['Open', 'High', 'Low', 'Close']]

        sentiment_scores = df['score']

        threshold_lines = []
        colors = ['#d32f2f', '#ff9800', '#9e9e9e', '#4caf50']
        labels = ['极度恐慌/恐慌 (25)', '恐慌/中性 (45)', '中性/贪婪 (55)', '贪婪/极度贪婪 (75)']
        for val, color, label in zip([25, 45, 55, 75], colors, labels):
            threshold_lines.append(
                mpf.make_addplot(
                    [val] * len(ohlc),
                    panel=1, color=color, linestyle='--', width=0.8,
                    secondary_y=False,
                )
            )

        score_plot = mpf.make_addplot(
            sentiment_scores, panel=1, color='#1565c0', width=1.5,
            ylabel='情绪分数', secondary_y=False,
        )

        add_plots = [score_plot] + threshold_lines

        mode = _detect_data_mode(data, ticker)
        data_source = data[0].get('data_source', '') if data else ''
        date_start = data[0]['date']
        date_end = data[-1]['date']
        if mode == "official_vix":
            hist_vix = get_historical_vix_ticker(ticker)
            title = f'{ticker} VIX K线图 ({hist_vix})  {date_start} ~ {date_end}'
        elif mode == "polygon_backtest":
            title = f'{ticker} VIX K线图 (Polygon 回溯)  {date_start} ~ {date_end}'
        else:
            title = f'{ticker} 波动率 K线图 ({data_source})  {date_start} ~ {date_end}'

        style = mpf.make_mpf_style(
            base_mpf_style='charles',
            rc={'font.size': 9},
        )

        filename = f"{ticker}_vix_kline_{datetime.now().strftime('%Y%m%d')}.png"
        save_path = os.path.join(script_dir, filename)

        y_label = 'Realized Vol (%)' if mode == "realized_vol" else 'VIX'

        mpf.plot(
            ohlc,
            type='candle',
            style=style,
            title=title,
            ylabel=y_label,
            addplot=add_plots,
            panel_ratios=(3, 2),
            figscale=1.3,
            figratio=(16, 9),
            savefig=dict(fname=save_path, dpi=150, bbox_inches='tight'),
        )

        return os.path.abspath(save_path)

    except Exception as e:
        print(f"⚠️  K线图生成失败: {e}")
        import traceback
        traceback.print_exc()
        return None


def _detect_data_mode(data: List[Dict], ticker: str) -> str:
    """
    检测历史数据的来源模式。
    返回: "official_vix" | "polygon_backtest" | "realized_vol"
    """
    if not data:
        return "realized_vol"
    source = data[0].get('data_source', '')
    if 'Polygon' in source:
        return "polygon_backtest"
    hist_vix = get_historical_vix_ticker(ticker)
    if hist_vix:
        return "official_vix"
    return "realized_vol"


def display_historical_sentiment(data: List[Dict], ticker: str, format_type: str = "table"):
    """显示历史情绪数据"""
    data_source = data[0].get('data_source', '') if data else ''
    mode = _detect_data_mode(data, ticker)

    print("\n" + "="*70)
    print(f"📈 {ticker} 历史情绪指数（最近 {len(data)} 天）")
    if mode == "official_vix":
        hist_vix = get_historical_vix_ticker(ticker)
        print(f"    数据来源: {hist_vix} OHLC → 收盘价 sigmoid 映射")
    elif mode == "polygon_backtest":
        print(f"    数据来源: Polygon 历史期权链 → CBOE VIX 公式回溯计算")
    else:
        print(f"    数据来源: {data_source}")
        print(f"    注意: 已实现波动率是对隐含波动率的近似估计，非精确 VIX 值")
    print("="*70 + "\n")

    if format_type == "json":
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        df = pd.DataFrame(data)
        display_cols = ['date', 'score', 'sentiment_cn', 'sentiment_en',
                        'vix_open', 'vix_high', 'vix_low', 'vix_close']
        df = df[display_cols]
        vol_label = 'RV' if mode == "realized_vol" else 'VIX'
        df.columns = ['日期', '情绪指数', '情绪分类', '英文分类',
                       f'{vol_label}开盘', f'{vol_label}最高',
                       f'{vol_label}最低', f'{vol_label}收盘']
        df_display = df[['日期', '情绪指数', '情绪分类',
                         f'{vol_label}开盘', f'{vol_label}最高',
                         f'{vol_label}最低', f'{vol_label}收盘']]

        pd.set_option('display.max_rows', None)
        pd.set_option('display.width', None)
        pd.set_option('display.max_colwidth', None)

        print(df_display.to_string(index=False))

    chart_path = generate_vix_kline_chart(data, ticker)
    if chart_path:
        print(f"\n📊 K线图已保存: {chart_path}")

    print("\n" + "="*70 + "\n")


def display_batch_summary(results: List[Dict], format_type: str = "table"):
    """显示批量分析的汇总对比表"""
    print("\n" + "="*70)
    print("📊 批量情绪分析汇总")
    print("="*70)

    if format_type == "json":
        print(json.dumps(results, ensure_ascii=False, indent=2))
        print("="*70 + "\n")
        return

    rows = []
    for r in results:
        leverage_str = f"{r.get('leverage', 1)}x" if r.get('leverage', 1) > 1 else "-"
        rows.append({
            '标的': r['ticker'],
            '底层资产': r.get('underlying', '-'),
            '杠杆': leverage_str,
            'IV': f"{r['vix']:.2f}",
            '情绪分数': f"{r['score']:.1f}",
            '情绪分类': r['sentiment_cn'],
        })

    df = pd.DataFrame(rows)
    pd.set_option('display.max_colwidth', None)
    pd.set_option('display.width', None)
    print(f"\n{df.to_string(index=False)}")
    print("\n" + "="*70 + "\n")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="基于 CBOE VIX 方法论的统一情绪分析工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  %(prog)s                                      # SPX 当前+历史
  %(prog)s SPX --current                        # SPX 实时 VIX
  %(prog)s AAPL --current                       # AAPL 实时隐含波动率
  %(prog)s NDX --historical --days 30           # NDX 历史情绪（CBOE ^VXN）
  %(prog)s TQQQ --historical --days 30          # TQQQ 历史情绪（已实现波动率）
  %(prog)s USO --historical --rv-method parkinson  # USO 用 Parkinson 估计器
  %(prog)s SPY --current --format json          # SPY JSON 输出
  %(prog)s UGL GDXU TQQQ USO --current         # 批量分析多个标的
  %(prog)s --batch UGL,GDXU,TQQQ,USO           # 批量分析（逗号分隔）

支持的标的类型:
  指数:       SPX, NDX, DJX, RUT, OEX ...
  个股:       AAPL, TSLA, NVDA, MSFT ...
  ETF:        SPY, QQQ, IWM, DIA ...
  杠杆 ETF:   TQQQ(3x), UPRO(3x), UGL(2x), UCO(2x) ...
  商品 ETF:   USO, GLD, SLV ...
  杠杆 ETN:   GDXU(3x), BOIL(2x) ...

历史数据模式（三级优先级）:
  1. SPX/NDX/DJX:  使用 CBOE 官方 VIX 指数（^VIX/^VXN/^VXD）
  2. 其他标的:      Polygon 历史期权链回溯计算（CBOE VIX 公式）
  3. 降级方案:      已实现波动率估算（从历史价格计算，Polygon 不可用时）

已实现波动率估计器 (--rv-method):
  close:       Close-to-Close（收盘价对数收益率标准差）
  parkinson:   Parkinson（高低价范围，效率 ~5x）
  yang-zhang:  Yang-Zhang（OHLC 综合，最优无偏估计，默认）

环境变量:
  POLYGON_API_KEY    Polygon.io API Key（实时计算必需）
                     SPX 在 API 不可用时可降级为读取 ^VIX
                     历史数据模式不需要 API Key
        """
    )

    parser.add_argument('ticker', nargs='*', default=['SPX'],
                        help='标的代码，支持多个（默认: SPX）')
    parser.add_argument('--batch', type=str, default=None,
                        help='批量分析，逗号分隔的标的列表（如 UGL,GDXU,TQQQ,USO）')
    parser.add_argument('--current', action='store_true',
                        help='获取当前情绪（实时计算隐含波动率）')
    parser.add_argument('--historical', action='store_true',
                        help='获取历史数据（所有标的均支持）')
    parser.add_argument('--days', type=int, default=30,
                        help='历史数据天数，默认30天')
    parser.add_argument('--rv-method', choices=['close', 'parkinson', 'yang-zhang'],
                        default='yang-zhang',
                        help='已实现波动率估计器（默认: yang-zhang，仅对无官方 VIX 的标的生效）')
    parser.add_argument('--format', choices=['table', 'json'], default='table',
                        help='输出格式：table（表格）或 json')
    parser.add_argument('--api-key', type=str, default=None,
                        help='Polygon.io API Key（也可通过 POLYGON_API_KEY 环境变量设置）')

    args = parser.parse_args()

    tickers = []
    if args.batch:
        tickers = [t.strip().upper() for t in args.batch.split(',') if t.strip()]
    else:
        tickers = [t.upper() for t in args.ticker]

    is_batch = len(tickers) > 1

    if not args.current and not args.historical:
        args.current = True
        if not is_batch:
            args.historical = True

    batch_results = []

    for ticker in tickers:
        analyzer = SentimentAnalyzer(ticker=ticker, api_key=args.api_key)
        print(f"正在分析 {ticker} 的市场情绪...\n")

        if args.current:
            current_sentiment = analyzer.calculate_sentiment_score()
            if current_sentiment:
                if not is_batch:
                    display_current_sentiment(current_sentiment, args.format)
                else:
                    display_current_sentiment(current_sentiment, args.format)
                    batch_results.append(current_sentiment)
            else:
                print(f"❌ 无法计算 {ticker} 的当前情绪指数\n")

        if args.historical and not is_batch:
            historical_sentiment = analyzer.calculate_historical_sentiment(
                args.days, rv_method=args.rv_method
            )
            if historical_sentiment:
                display_historical_sentiment(historical_sentiment, ticker, args.format)

    if is_batch and batch_results:
        display_batch_summary(batch_results, args.format)

    return 0


if __name__ == "__main__":
    exit(main())
