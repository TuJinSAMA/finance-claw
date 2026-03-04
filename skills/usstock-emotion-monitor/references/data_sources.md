# 数据源参考

## 目录
1. [NAAIM 暴露指数](#1-naaim-暴露指数)
2. [机构股票配置 (FRED)](#2-机构股票配置-fred)
3. [散户情绪 (CNN Fear & Greed)](#3-散户情绪-cnn-fear--greed)
4. [标普500远期PE](#4-标普500远期pe)
5. [对冲基金杠杆率 (OFR)](#5-对冲基金杠杆率-ofr)
6. [故障排除](#故障排除)

---

## 1. NAAIM 暴露指数

- **官网**: https://naaim.org/programs/naaim-exposure-index/
- **数据格式**: Excel (.xlsx)，包含历史全量数据
- **更新频率**: 每周三
- **获取方式**: 从页面解析 Excel 下载链接，直接下载
- **费用**: 免费
- **备选**: Nasdaq Data Link (`NAAIM/NAAIM`)，需免费 API Key

## 2. 机构股票配置 (FRED)

- **API**: https://fred.stlouisfed.org/docs/api/fred/
- **Python 库**: `fredapi` (`pip install fredapi`)
- **Series ID**:
  - `BOGZ1FL153064476Q` - 家庭直接+间接持有股票占总资产百分比
- **更新频率**: 季度
- **费用**: 免费（需在 https://fred.stlouisfed.org/docs/api/api_key.html 注册 API Key）
- **环境变量**: `FRED_API_KEY`
- **备选**: State Street 官网月度报告网页抓取

## 3. 散户情绪 (CNN Fear & Greed)

- **API**: https://production.dataviz.cnn.io/index/fearandgreed/graphdata
- **备选**: https://production.dataviz.cnn.io/index/fearandgreed/current
- **认证**: 无需注册，需设置 Referer 头为 `https://edition.cnn.com/`
- **更新频率**: 每日
- **费用**: 免费
- **返回字段**: score (0-100), rating, previous_close, previous_1_week, previous_1_month
- **graphdata 端点额外返回**: 历史数据、7 个子指标详情

## 4. 标普500远期PE

- **主数据源**: multpl.com
  - URL: https://www.multpl.com/s-p-500-pe-ratio/table/by-month
  - 获取方式: BeautifulSoup 解析 HTML 表格
- **备选**: multpl.com 首页正则匹配
  - URL: https://www.multpl.com/s-p-500-pe-ratio
- **费用**: 免费

## 5. 对冲基金杠杆率 (OFR)

- **API**: https://data.financialresearch.gov/hf/v1
- **Python 库**: `ofrapi` (`pip install ofrapi`)
- **认证**: 无需注册，无需 API Key
- **关键 Mnemonic**:
  - `FPF-STRATEGY_EQUITY_LEVERAGERATIO_NAVWMEAN` - 股票策略杠杆率
  - `FPF-STRATEGY_MULTI_LEVERAGERATIO_NAVWMEAN` - 多策略杠杆率
  - `FPF-STRATEGY_MACRO_LEVERAGERATIO_NAVWMEAN` - 宏观策略杠杆率
- **更新频率**: 季度
- **API 示例**:
  ```
  GET /series/timeseries?mnemonic=FPF-STRATEGY_EQUITY_LEVERAGERATIO_NAVWMEAN&start_date=2010-01-01&periodicity=quarterly
  ```

## 故障排除

### NAAIM Excel 下载失败
Excel 下载链接包含日期，会随更新变化。脚本会自动从页面解析最新链接。
如仍失败，手动访问 https://naaim.org/programs/naaim-exposure-index/ 获取。

### FRED API 返回空数据
1. 确认 `FRED_API_KEY` 环境变量已设置
2. Series ID 可能已更新，在 https://fred.stlouisfed.org 搜索 "equity percentage total assets household"

### CNN Fear & Greed API 返回 418
确保请求头包含 `Referer: https://edition.cnn.com/`。脚本已内置此头。

### OFR API 无响应
OFR API 偶尔维护。可稍后重试，或检查 https://www.financialresearch.gov/hedge-fund-monitor/
