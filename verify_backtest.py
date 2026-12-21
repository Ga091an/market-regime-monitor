from pathlib import Path
import csv, statistics, math
base=Path(__file__).resolve().parent
def rows(p):
    with (base/p).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
ref=rows('backtest/breadth_252.csv')
events=rows('backtest/windows.csv')
stats=rows('backtest/summary.csv')
assert len(events)==2013 and len(stats)==90
for name in ['美股','港股','A股']:
    data=[r for r in ref if r['市场']==name]
    for h in [5,20,60]:
        part=[r for r in events if r['市场']==name and int(r['期限_交易日'])==h]
        assert len(part)==252-h
        for i,r in enumerate(part):
            p=[float(x['指数收盘']) for x in data[i:i+h+1]]
            assert data[i]['交易日']==r['信号日'] and data[i+h]['交易日']==r['到期日']
            assert abs((p[-1]/p[0]-1)*100-float(r['收益率%']))<.00001
            dd=min((v/max(p[:j+1])-1)*100 for j,v in enumerate(p))
            assert abs(dd-float(r['最大回撤%']))<.00001
        for s in stats:
            if s['市场']!=name or int(s['期限_交易日'])!=h:continue
            band=s['分数区间']
            lo,hi={'全部':(0,100),'≤35':(0,35),'≥65':(65,100)}[band] if '–' not in band else map(int,band.split('–'))
            subset=[r for r in part if lo<=float(r['牛熊评分'])<=hi]
            assert len(subset)==int(s['样本数'])
            if not subset:continue
            ret=[float(r['收益率%']) for r in subset]
            down=[float(r['最大回撤%']) for r in subset]
            for key,v in [('平均收益率%',statistics.mean(ret)),('平均最大回撤%',statistics.mean(down)),('最深最大回撤%',min(down)),('上涨概率%',100*sum(r>0 for r in ret)/len(ret))]:
                assert abs(float(s[key])-v)<.000001
print('All 2013 windows and 90 summary rows validated')
