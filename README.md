# 三地市场牛熊监测 V1.2

[研究文集 PDF](book/research-v1.2.pdf)　[Word 版](book/research-v1.2.docx)　[研究资料包](book/research-v1.2.zip)

## 离线阅读

下载仓库后在浏览器中打开 HTML。GitHub 文件预览主要显示源代码。

- [日常看板](dashboard.html) 与 [三地评分](breadth_252.csv) 为 2026 年 12 月 21 日生成的快照。各地按当地交易日更新。
- [交互式回测](backtest/report.html)、[回测日看板](backtest/dashboard.html) 和 [回测输入](backtest/breadth_252.csv) 截至 2026 年 12 月 18 日，与研究文集一致。
- [分档统计](backtest/summary.csv) 与 [逐窗口结果](backtest/windows.csv) 包含 5、20、60 日收益、上涨比例和回撤。运行 python3 verify_backtest.py 即可用归档收盘价核验，不需要 API 凭证。

## 源码说明

本仓库不含私人凭证、原始证券日线、历史数据库或本机定时任务。更新程序依赖已初始化的本地行情缓存和相应数据权限。文集生成脚本使用 python-docx，在 book 目录执行 python3 _build/make.py。PDF 可由 Word 或 LibreOffice 导出。


打开 dashboard.html。上半屏显示最近收盘日。点击走势图或拖动“历史回放”，可查最近 252 个交易日的价格、宽度、牛熊评分、确认状态和十项贡献。breadth_252.csv 包含每个市场各 252 行，交易日按当地市场日历分别取值。计数和百分比均列出，百分比单位为百分点。状态回算不表示策略收益。

## 数据与限制

- A 股使用 Tushare Pro daily 和 adj_factor 的逐日截面，价格乘以当日复权因子。纳入当日有成交的沪深北普通股，包括已退市证券的过往记录（以可得日线为限）。不计 CDR。按基准最近 640 个交易日缓存，更新当日只补缺少的截面。若 Tushare 修订既往因子，需重新拉取对应日期。
- 美股和港股复权接口首次检查返回 40203，按用户选择改用免费行情。初始回算按 TradingView 当前普通股名单，使用腾讯美股、港股前复权接口（qfqday），没有该字段时采用接口返回的普通日线（day）。当前股票池回溯有幸存者偏差，不保证复原当日全部挂牌股票。普通日线可能受到分红、拆股影响。使用 Yahoo 复权行情时在页面另计。
- 美港股最新价与对照源偏差大于 3.5%、当日无有效行情、200 日均线跨源比值不在 0.5 到 2 之间、普通日线出现大幅隔夜跳变且可对照的均线偏差超 5% 等情况不纳入，详细原因见页末。对照时间、调整方法不同也可能引起偏差。各指标独立分母。最新分组来自 TradingView 及新浪。A 股按日线实际成交口径，美港近期名单先去除停牌与无成交记录。
- 最近 640 个交易日用于计算均线及 252 根有效日线的极值，留下 300 日宽度，前 48 日用于 20 日净上涨比例及 5 日状态确认预热。均线按个股有效收盘序列计算，涨跌要求相邻两日均可用。新高与新低使用日内高低价。20 日背离要求指数涨跌与 MA200 宽度相反且宽度至少改变 5 个百分点。
- 三地指数历史用腾讯行情，增量取自 TradingView。美港股回算日期后的新增记录沿用 V1.1 的每日选股器快照，价格调整、历史极值及证券范围可能有差异。缺少完整历史会拒绝发布。每日分组与历史全市场指标区分展示。
- 配置在 config.yaml，状态机在 update.py。DuckDB 表 breadth_v12 与旧版独立。data/tushare/snapshots 是逐日汇总，data/tushare/alternate 是美港股本地行情。data/tushare/enabled 和 alternate_enabled 记录下次更新启用的市场和备用源。Token 位于项目外，不可随项目打包。

## 使用与验证

原工作环境沿用 07:15、17:15 定时任务。手工更新与验证：

```sh
cd .
.venv/bin/python update.py
.venv/bin/python verify.py
```

加 --offline 可从现有缓存重算。重新构建美港股历史先用 alt_history.py US qq 和 alt_history.py HK qq 下载行情，然后运行 update.py --include=CN --alternate=US,HK --rebuild。若日后美港 Tushare 权限齐全，先运行 tushare_history.py --download，再运行 update.py --tushare 切换三地。使用 python3.9 虚拟环境及 requirements.txt，Chrome 离线测试另需 playwright。历史快照保存在 history 下。
