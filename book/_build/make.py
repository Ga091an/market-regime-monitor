from pathlib import Path
import json,csv,collections
from docx import Document
from docx.shared import Pt,Inches,RGBColor
from docx.oxml import OxmlElement as E
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH as A
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT as V
D=Document();sec=D.sections[0];sec.page_width=Inches(8.5);sec.page_height=Inches(11)
sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Inches(1)
def attr(e,k,v):e.set(qn('w:'+k),str(v))
def sub(el,tag,**props):
 x=E('w:'+tag);el.append(x)
 for k,v in props.items():attr(x,k,v)
 return x
def font(r,size,bold=False,color='152738'):
 r.font.name='Times New Roman';r.font.size=Pt(size);r.bold=bold;r.font.color.rgb=RGBColor.from_string(color)
 f=r._element.get_or_add_rPr().rFonts
 for k in list(f.attrib):
  if 'theme' in k.lower():del f.attrib[k]
 attr(f,'eastAsia','Heiti SC')
for name,sz in [('Normal',12),('Title',19),('Heading 1',16),('Heading 2',13)]:
 s=D.styles[name];font(s,sz,name!='Normal','000000');s.paragraph_format.space_before=Pt(9 if name=='Heading 2' else 0);s.paragraph_format.space_after=Pt(6);s.paragraph_format.line_spacing=1.12
 for e in s.element.xpath('./w:pPr/w:pBdr'):e.getparent().remove(e)
def text(t,sz=12,b=False,clr='152738',after=6):
 p=D.add_paragraph();font(p.add_run(t),sz,b,clr);p.paragraph_format.space_after=Pt(after);return p
def note(t):text(t,10,False,'4B6276')
def h(t):D.add_heading(t,2)
def chapter(t):
 p=D.add_heading(t,1);p.paragraph_format.page_break_before=True
def table(head,rows,widths,left=(0,),small=False):
 t=D.add_table(rows=0,cols=len(head));t.autofit=False
 for c,w in zip(t.columns,widths):c.width=Inches(w/sum(widths)*6.5)
 pr=t._tbl.tblPr;bd=sub(pr,'tblBorders')
 for k in ['top','bottom','insideH']:sub(bd,k,val='single',sz=4,color='D3DFE7')
 for i,row in enumerate([head]+rows):
  rr=t.add_row();tr=rr._tr.get_or_add_trPr();sub(tr,'cantSplit')
  if not i:sub(tr,'tblHeader')
  for j,(v,c) in enumerate(zip(row,rr.cells)):
   c.width=t.columns[j].width;c.vertical_alignment=V.CENTER
   sub(c._tc.get_or_add_tcPr(),'shd',fill='27485F' if not i else 'DBEAEF' if row[0]=='全部' else 'F0F5F8' if i%2==0 else 'FFFFFF')
   p=c.paragraphs[0];f=p.paragraph_format;f.space_before=f.space_after=Pt(1.4 if small else 3.4);f.line_spacing=Pt(12.6 if small else 15.5);f.keep_with_next=not i;p.alignment=A.LEFT if j in left else A.RIGHT
   font(p.add_run(str(v)),9.7 if small else 10.6,not i or row[0]=='全部','FFFFFF' if not i else '163348')
def read(path):return list(csv.DictReader(open('../'+path,encoding='utf-8-sig')))
daily=read('backtest/breadth_252.csv')
markets=['美股','港股','A股']
end=[next(r for r in reversed(daily) if r['市场']==m) for m in markets]
report=json.JSONDecoder().raw_decode(Path('../backtest/report.html').read_text().split('const db=',1)[1])[0]
rules=json.load(open('_build/rules.json'))
hdr=sec.header.paragraphs[0];font(hdr.add_run('三地市场研究文集                                          牛熊评分系统   V1.2'),9.5,False,'486779')
ft=sec.footer.paragraphs[0];ft.alignment=A.CENTER;font(ft.add_run('市场宽度与牛熊判断      /      '),9,False,'586F7C');sub(ft._p,'fldSimple',instr='PAGE')
D.core_properties.title='三地市场牛熊判断系统研究文集';D.core_properties.author='三地市场研究'
D.add_paragraph('三地市场牛熊判断系统研究文集','Title')
text('美股、港股与 A 股的指标设计、评分规则及一年回测',13,True,'22576C')
note('V1.2 研究版　　数据截至 2026 年 12 月 18 日　　各市场 252 个交易日')
h('高分之后，市场会涨得更多吗？')
text('三个市场没有给出一致答案。A 股高分时，随后一个月的平均回撤较浅，但 80 分及以上的平均收益却低于 65–79 分这一档。美股评分和随后 20 日收益几乎没有相关性。港股在这段样本里呈现弱负相关。')
text('这套系统适合用来描述行情、辨认上涨是否广泛，以及提出可检验的问题。仅凭这一年数据，尚不能把某个分数直接换算成买入概率或目标仓位。')
h('同一收盘日的三种读数')
table(['市场','基准指数','站上 MA200','评分','确认状态'],[[m,report[m]['index'],f"{float(r['MA200宽度(%)']):.2f}%",r['牛熊评分'],r['确认状态']] for m,r in zip(markets,end)],[1,1.7,1.6,1,1.2],(0,1))
note('MA200 为最近 200 个有效交易日的收盘均价。上表比例按股票家数计算。')
h('阅读路线')
table(['篇目','要回答的问题','页码'],[
['一　系统设计','为什么指数和个股要分开看？','2'],
['二　指标手册','十项指标怎样计算、分档和加总？','3–4'],
['三　确认与复算','为何低分仍是震荡？怎样逐项还原得分？','5–6'],
['四　回测方法','怎样计算收益、上涨比例与最大回撤？','7'],
['五　三地实证','七个分数区间在三种期限下表现如何？','8–10'],
['六　判断与复核','哪些结论值得保留？怎样复查原始结果？','11–12']],[1.5,4.45,.65],(0,1))
chapter('第一篇　为什么指数与市场宽度要分开看')
text('假设大盘指数上涨 1%，但每十只股票里只有三只上涨。指数记录的是组合价格的变化，市场宽度描述有多少股票在参与。同一天的两个数字可以同时成立。')
h('三个问题构成 100 分')
table(['维度','满分','数据对象','主要问题'],[['价格趋势','45','基准指数','价格离中长期均线、前高有多远？'],['市场宽度','40','合格普通股','上涨是否扩散到更多股票？'],['波动稳定性','15','基准指数','近期日收益的波动有多大？']],[1.38,.65,1.35,3.12],(0,2,3))
h('从固定名单走向逐日统计')
text('V1.0 用每地 100 只人工挑选的股票验证流程，名单偏向大盘股。V1.1 改为按市场筛选普通股并逐日储存快照。V1.2 再用历史日线回算，解决 20 日净上涨指标缺少前序记录的问题。')
text('以美股为例，2026 年 12 月 18 日原名单中有 61% 的股票站上 MA200。扩大范围并按历史行情复算后，比例为 30.46%。更换股票池和价格调整方式都会影响结果，两版读数不能拼接成连续曲线。')
h('从日线到看板')
text('各市场使用自己的交易日历。先对齐指数与个股交易日期，再清理无成交记录、处理复权，按个股的有效报价计算均线。按日期汇总家数后，系统把十项指标转成分数，再按连续交易日规则确认牛熊状态。')
text('本次取最近 640 个基准交易日作为历史输入，保留最后 300 日宽度。最先的 48 日用于均值和状态预热，最后 252 日用于展示和检验。新股只在积累足够报价后进入相应指标。')
h('三个输出各有用途')
text('评分描述当天强弱。确认状态记录持续满足条件的趋势。背离提示价格与个股参与度走向相反。三者可以同时给出不同信号，背离不额外加分。')
note('版本依据为项目中的 README.md、update.py、ts_breadth.py 与历史快照 history/v1.0.html。宏观、估值和资金流尚未计入 V1.2。')
names=['距 200 日线','200 日线变化','距 50 日线','126 日涨跌幅','距 252 日高点','MA200 宽度','MA50 宽度','20 日净上涨均值','净新高占比','年化波动率']
def scale(ids):
 rows=[]
 for i in ids:
  _,cuts,pts,_=rules[i]
  rows.append([names[i],'，'.join(map(str,cuts)),'，'.join(map(str,pts))])
 table(['指标','分界值（%）','各档得分，从低值到高值'],rows,[1.55,2.25,2.7],(0,1,2))
chapter('第二篇　价格趋势与波动稳定性')
text('记 C 为今天的指数收盘价，MA(n) 为含今天在内的最近 n 个收盘价的算术平均值。以下变化率都乘 100，按百分数分档。')
h('价格趋势的五个观察角度')
table(['指标','计算方法','如何理解'],[
['距 200 日线','C ÷ MA(200) − 1','判断指数在长期均线的哪一侧，以及偏离幅度。'],
['200 日线变化','今日 MA(200) ÷ 20 日前的 MA(200) − 1','衡量长期均线在 20 日内上升或下降的幅度。'],
['距 50 日线','C ÷ MA(50) − 1','反映中期强弱。短线反弹可能先收复这条均线。'],
['126 日涨跌幅','C ÷ 126 日前收盘价 − 1','观察约半年的累计涨跌，避免仅凭单日突破判断趋势。'],
['距 252 日高点','C ÷ 近 252 日最高收盘价 − 1','结果不大于零。等于零表示收盘触及窗口高点。']],[1.32,2,3.18],(0,1,2))
h('波动稳定性怎样得分')
text('用连续 21 个收盘价计算 20 个简单日收益率，取样本标准差（分母为 19），乘以 √252，再乘 100。年化波动率越低得分越高。价格平稳下跌也能得到稳定性分，因此需要同时看趋势。')
h('分档表　趋势 45 分，稳定性 15 分')
scale([0,1,2,3,4,9])
note('先将百分数保留四位小数，再按分界值分档。遇到分界值进入右边一档。例如年化波动率恰好 18% 得 9 分，低于 12% 得 15 分。')
chapter('第二篇　市场宽度的四项计分指标')
text('市场宽度按股票家数等权统计。分母取决于问题。新股上市 60 个交易日后可以进入 MA50 统计，但没有足够历史进入 MA200。缺少行情的股票不按下跌处理。')
h('股票参与度与涨跌方向')
table(['指标','分子与分母','经济含义'],[
['MA200 宽度','收盘严格高于自身 MA200 的家数，除以有 200 根有效报价的家数。','有多少股票处在长期均线上方。'],
['MA50 宽度','把上式的窗口改为 50 根。价格等于均线时不算站上。','观察中期上涨是否扩散。'],
['20 日净上涨均值','每天取（上涨家数 − 下跌家数）÷ 相邻两日都有有效报价的家数。再对 20 个日比例取算术平均。','平盘计入分母。正值表示这段时间上涨家数平均占优。'],
['净新高占比','（触及 252 日最高价的家数 − 触及最低价的家数）÷ 有效极值样本数。','用个股盘中高低价，含当日。两端都触及则相互抵消。']],[1.35,3.25,1.9],(0,1,2))
h('分档表　宽度 40 分')
scale([5,6,7,8])
text('四项满分依次为 15、10、8、7 分。以长期宽度为例，低于 20% 得 0 分，20% 至不足 35% 得 4 分，恰好 35% 起得 7 分，达到 80% 得满分。')
h('哪些图表只作辅助？')
text('MA20 和 MA100 宽度用相同算法。腾落线从起点零值逐日加上上涨家数减下跌家数的差。由于三地股票数量不同，应比较各自走势。绝对数值不适合跨市场排名。')
note('活跃股按 30 日均量乘当日收盘价估算成交额，门槛分别为 100 万美元、100 万港元、1,000 万元人民币。市值分组把有市值记录的前 20% 列为大盘股。分组不改变总分。')
chapter('第三篇　分数落档与牛熊确认')
text('把十项指标得分直接相加，得到 0 至 100 分。单项分值已经包含权重，无需再乘 45%、40% 或 15%。分档说明当天强弱，确认状态还要读取之前几个交易日的记录。')
table(['分数','读法','分数','读法'],[['0–19','极弱','55–64','震荡偏强'],['20–35','偏空','65–79','偏多'],['36–44','震荡偏弱','80–100','强势'],['45–54','中性','—','—']],[1.4,1.85,1.4,1.85],(0,1,2,3))
h('状态怎样改变')
table(['原状态','连续 5 个交易日每天都要满足的条件','新状态'],[
['震荡','评分 ≥ 65，指数高于 MA200，且 MA200 宽度严格超过 50%。','牛市'],
['震荡','评分 ≤ 35，指数低于 MA200，且 200 日线近 20 日变化为负。','熊市'],
['牛市','评分 < 55。等于 55 不满足退出条件。','震荡'],
['熊市','评分 > 45。等于 45 不满足退出条件。','震荡']],[1,4.45,1.05],(0,1,2))
text('初始阶段连续五日指向同一目标后才确认。目标改变时重新计数，评分缺失时重新初始化。已确认的牛市和熊市必须先回到震荡，不能一天之内直接切换到对方。')
h('实际案例　连续五天偏空，为什么仍是震荡？')
us=[r for r in daily if r['市场']=='美股'][-5:]
table(['标普 500','12 月 14 日','15 日','16 日','17 日','18 日'],[['评分']+[r['牛熊评分'] for r in us],['长期均线变化']+[f"{float(r['200 日均线近 20 日变化(%)']):+.2f}%" for r in us]],[1.55,1.2,1,1,1,1])
text('这五日指数都收在 MA200 以下，评分也都不超过 35 分。但 12 月 18 日长期均线仍比 20 日前高 0.43%。五天的均线变化均为正，转熊条件一直没有满足。')
note('背离另行观察。与 20 日前相比，若指数上涨而 MA200 宽度下降至少 5 个百分点，提示顶部背离。指数下跌而宽度上升至少 5 个百分点，提示底部背离。')
chapter('第三篇　复算 2026 年 12 月 18 日的得分')
text('每格依次列出当日指标值与对应分数。比较港股和 A 股可以看到，即使两个市场都在熊市，得分来源也可能不同。')
keys=[k for k in end[0] if k.endswith('得分')]
vals=[k.replace('得分','(%)') for k in keys];vals[5:7]=['MA200宽度(%)','MA50宽度(%)']
rows=[]
for i in range(10):
 rows.append([names[i],max(rules[i][2])]+[f"{float(r[vals[i]]):.2f}% / {r[keys[i]]}" for r in end])
assert all(sum(int(r[k]) for k in keys)==int(r['牛熊评分']) for r in end)
table(['指标','满分','美股','港股','A 股'],rows+[['全部',100,34,21,17]],[1.65,.63,1.4,1.4,1.4])
note('为便于阅读，指标仅显示两位小数。分档使用原始数据保留四位小数后的值。')
h('A 股的 17 分从哪里来')
text('趋势得 4 分。中证全指收于 4,965.43 点，距 50 日线为 −1.9861%，落在 −3% 至不足 0% 的分档。其余四项趋势指标各得 0 分。')
text('宽度得 6 分。长期宽度为 722 ÷ 5,452，即 13.24%，得 0 分。中期宽度为 1,455 ÷ 5,559，即 26.17%，也得 0 分。过去 20 日净上涨均值为 2.3696%，得 4 分。新高 20 家、新低 96 家，净新高占比为 −76 ÷ 5,420，即 −1.4022%，得 2 分。')
text('稳定性得 7 分。年化波动率为 29.7518%，落在 24% 至不足 30% 的区间。合计 4 + 6 + 7 = 17 分。港股稳定性得 11 分，占其总分的一半以上，两地评分差异不能只看涨跌家数。')
note('当日 A 股净上涨占比为 −37.55%，与过去 20 日均值为正并不矛盾。一个描述当天，另一个概括最近 20 个交易日。')
chapter('第四篇　如何检验评分的预测能力')
text('把每个收盘日视为一次观察。先用当时已知的数据确定分数，再追踪基准指数以后的表现。全程沿用原来的七档分界，不用后续收益重新挑选分数线。')
h('每个窗口如何计算')
text('假设信号日为 t，期限为 N 个当地交易日。收益率等于第 t+N 日收盘价除以第 t 日收盘价，再减 1。区间上涨比例等于正收益窗口数除以全部有效窗口数，零收益不算上涨。')
text('最大回撤从信号日收盘开始，每天用当日收盘价除以窗口内截至当天的最高收盘价，再减 1，取其中最小值。例如价格依次是 100、110、99、103，期末收益为 3%，最大回撤为 −10%，因为价格从 110 回落至 99。')
text('同一分数档内，所有窗口最大回撤的平均值称为平均回撤，其中最负的一个称为最深回撤。它们按收盘价计算，盘中实际跌幅可能更大。')
h('为什么 192 个窗口只有四段不重叠行情')
table(['观察期限','每地有效窗口','三地合计','每地最多不重叠数'],[['5 日',247,741,50],['20 日',232,696,12],['60 日',192,576,4]],[1.1,1.8,1.4,2.2])
text('样本末尾没有完整后续行情的信号直接剔除。连续两天开始的 60 日窗口共有 59 个收益日。按日期从早到晚选取时，前一个窗口到期日可作为下一个起点。表内不重叠数是最多能选出的段数，不保证统计独立。')
h('怎样读后面三页')
text('“样本”和“分段”分别列出全部窗口数及最多不重叠数。收益、上涨率和两类回撤均使用全部有效窗口计算。各列单位为百分比，空档用破折号。每个期限的“全部”行是同市场、同期限的比较基准。')
note('用收盘到收盘衡量信号后的价格变化。另以次日开盘为买入起点，保持原到期日不变，检验可成交时间的影响。未计分红再投资、滑点和交易费用。')
summaries=['20 日收益与评分几乎没有排序关系。36–44 分的平均收益达 7.40%，但最多只有 2 段不重叠观察。低于或等于 35 分的 60 日窗口没有样本。','20 日低分组的平均收益为 0.97%，中位数却为 −0.41%。少数较大涨幅会拉高平均值。65 分以上的 39 个 60 日窗口最多只能取出 1 段。','20 日表现最好的档位是 65–79 分，均值 1.99%，上涨率 63.41%。达到 80 分后均值降至 −1.99%。不能据此认定 80 分就是卖点。']
for j,m in enumerate(markets):
 info=report[m]
 chapter('第五篇　'+m+'回测　'+info['index'])
 note(info['start']+' 至 '+info['end']+'　　样本按信号日分档，分段数按档位分别计算。')
 for n in (5,20,60):
  d=info['data'][str(n)]
  text(f'未来 {n} 个交易日',11,True,'24536A',2)
  data=[]
  for row in d['rows'][:8]:
   data.append([row['label'],row['n'],row['disjoint']]+[f"{row[k]:.2f}" if row['n'] else '—' for k in ['mean','win','avgdd','worst']])
  table(['分数','样本','分段','均收益%','上涨率%','平均回撤%','最深回撤%'],data,[.86,.62,.6,1.03,1.01,1.2,1.18],small=True)
 text(summaries[j],10.5,False,'304D61',1)
chapter('第六篇　高分能否预示更好的结果')
text('采用 Spearman 秩相关，分别对每天的评分和之后的收益率排序，再计算两列排名的相关系数。并列值取平均名次。正值表示高分对应的后续收益倾向更高，接近零说明缺乏稳定的单调关系。')
h('评分与未来收益的秩相关')
for key in ['ic','risk']:
 if key=='risk':
  h('评分与未来最大回撤的秩相关')
  text('回撤记为负数，所以正相关表示高分时回撤倾向更浅。该系数不表示回撤减少了多少个百分点。')
 table(['市场','5 日','20 日','60 日'],[[m]+[format(report[m]['data'][str(n)][key],'+.3f') for n in [5,20,60]] for m in markets],[1.7,1.6,1.6,1.6])
h('把高分和低分直接放在一起')
text('合并 65 分及以上、35 分及以下的信号，比较未来 20 日表现。下表每格均按“高分 / 低分”的顺序读取，均值按每天的观察等权计算。')
pairs=[]
for m in markets:
 a=report[m]['data']['20']['rows']
 def pair(k):return ' / '.join(format(r[k],'.2f') if k!='n' else str(r[k]) for r in [a[9],a[8]])
 pairs.append([m,pair('n'),pair('mean'),pair('win'),pair('avgdd')])
table(['市场','样本数','均收益%','上涨率%','平均回撤%'],pairs,[.8,1,1.45,1.7,1.55])
text('A 股高分组比低分组平均少回撤约 2.41 个百分点，但高分组平均收益仍接近零。美股低分组只有一个窗口，100% 的上涨比例仅代表那一次上涨。港股的高分组收益和平均回撤均弱于低分组。')
note('以次日开盘为起点，20 日收益秩相关分别为美股 +0.017、港股 −0.146、A 股 +0.086。方向判断与收盘起算大致一致，美股两种结果均接近零。')
chapter('第六篇　证据边界与复核指南')
h('哪些判断有数据支持')
text('美股在高分时的短期平均回撤较浅，20 日收益却没有随评分稳定提高。港股出现弱反向关系，但少数连续行情足以左右结果。A 股的评分与三种期限的收益、回撤均呈正相关，仍需在其他牛熊周期检验。')
text('本次检验针对每日总分。确认状态包含连续五日判断，若要检验依据状态调整仓位的效果，还需要明确成交时点、仓位、现金收益和成本，并与长期持有比较。')
h('数据从哪里来')
text('基准指数日线取自腾讯行情，更新程序可用 TradingView 补充。A 股按 Tushare 日线及复权因子逐日计算，纳入当日有成交的沪深北普通股，历史记录可涵盖后来退市的证券。')
text('美港股用腾讯行情按期末普通股名单回溯，存在幸存者偏差。美股 4,694 只当日成交股中采用 4,682 只，港股 2,199 只中采用 2,177 只。部分证券仅有普通日线，分红、拆股和复权方法会影响均线。后续每日快照与初始回算的行情来源也有差异。')
h('如何复核本期数字')
table(['文件或程序','可核对的内容'],[
['config.yaml、update.py','检查分界值、十项得分、连续确认和背离条件。'],
['breadth_252.csv','按市场与交易日找回指标值、有效家数和确认状态。'],
['backtest/windows.csv','查看信号日、到期日、收益、回撤及峰谷日期。'],
['backtest/summary.csv','核对 90 行汇总，含中位数、次日开盘起算与分档比较。'],
['backtest.py、verify_backtest.py','前者从本地数据库重算，后者以导出的收盘价独立复核。']],[2.65,3.85],(0,1))
h('下一轮研究先冻结规则')
text('保留本期分档，在更长历史和未参与设计的样本中重复检验。尤其值得区分同为 70 分、但分别从 30 分回升和从 90 分回落的行情。若这种差别在不同周期都存在，再考虑加入评分变化速度。')
note('本期共核对 2,013 个窗口。统计为历史样本描述，不是未来收益保证。')
D.save('research-v1.2.docx')
