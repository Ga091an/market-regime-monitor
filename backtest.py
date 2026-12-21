"""V1.2 event study. No signal optimisation. Run after update.py and verify.py."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import duckdb
base=Path(__file__).resolve().parent
out=base/'backtest'
out.mkdir(exist_ok=True)
markets={'US':'美股','HK':'港股','CN':'A股'}
bands=['0–19','20–35','36–44','45–54','55–64','65–79','80–100']
bounds=[19,35,44,54,64,79,100]
groups=bands+['全部','≤35','≥65']
horizons=[5,20,60]

def spearman(a,b):
    return float(pd.Series(a).rank().corr(pd.Series(b).rank()))
def count_disjoint(idx,h):
    end=-1
    n=0
    for j in idx:
        if j>=end:n+=1;end=j+h
    return n
def summarize(a,h,label):
    if not len(a):return dict(label=label,n=0,disjoint=0)
    return dict(label=label,n=len(a),disjoint=count_disjoint(a.index,h),
        mean=a.ret.mean(),median=a.ret.median(),win=(a.ret>0).mean()*100,
        avgdd=a.dd.mean(),worst=a.dd.min(),openret=a.openret.mean(),
        worstdate=a.loc[a.dd.idxmin(),'date'],first=a.date.iloc[0],last=a.date.iloc[-1])
def study(df,h):
    c=df.c.to_numpy()
    windows=np.lib.stride_tricks.sliding_window_view(c,h+1)
    obs=df.iloc[:-h][['date','score']].copy()
    obs['end']=df.date.to_numpy()[h:]
    obs['band']=np.array(bands)[np.searchsorted(bounds,obs.score)]
    obs['ret']=100*(windows[:,-1]/windows[:,0]-1)
    obs['openret']=100*(windows[:,-1]/df.o.to_numpy()[1:len(obs)+1]-1)
    obs['dd']=100*(windows/np.maximum.accumulate(windows,axis=1)-1).min(axis=1)
    peak=np.maximum.accumulate(windows,axis=1)
    trough=np.argmin(windows/peak,axis=1)
    obs['trough']=[df.date.iloc[j+t] for j,t in enumerate(trough)]
    obs['peak']=[df.date.iloc[j+np.argmax(windows[j,:t+1])] for j,t in enumerate(trough)]
    masks=[obs.band==b for b in bands]+[obs.score>=0,obs.score<=35,obs.score>=65]
    stats=[summarize(obs.loc[mask],h,l) for l,mask in zip(groups,masks)]
    for s in stats:
        if s['n']:s['excess']=s['mean']-stats[7]['mean']
    assert sum(s['n'] for s in stats[:7])==252-h
    assert stats[7]['disjoint']==251//h
    return obs,dict(rows=stats,ic=spearman(obs.score,obs.ret),risk=spearman(obs.score,obs.dd),openic=spearman(obs.score,obs.openret),until=obs.date.iloc[-1])
def main():
    html=(base/'dashboard.html').read_text()
    published=json.loads(html.split('const db=',1)[1].split(', $=s=>',1)[0])
    import shutil
    shutil.copyfile(base/'breadth_252.csv',out/'breadth_252.csv')
    (out/'dashboard.html').write_text(html.replace('href="history/v1.0.html"','href="../history/v1.0.html"'))
    reports={};summaries=[];details=[]
    with duckdb.connect(str(base/'data/market.duckdb'),read_only=True) as db:
        for code,m in markets.items():
            obj=next(p for p in published['markets'] if p['market']==m)
            df=db.execute('select date,score,c,o from breadth_v12 where market=? order by date desc limit 252',[code]).df().iloc[::-1].reset_index(drop=True)
            assert len(df)==df.date.nunique()==252 and df.notna().all().all() and df.score.between(0,100).all()
            assert [(r.date,r.score,round(r.c,5)) for r in df.itertuples()]==[(r['date'],r['score'],round(r['c'],5)) for r in obj['rows'][-252:]]
            entry=reports[m]=dict(index=obj['name'],start=df.date.iloc[0],end=df.date.iloc[-1],score=int(df.score.iloc[-1]),data={})
            for h in horizons:
                obs,report=study(df,h)
                entry['data'][h]=report
                summaries.extend(dict(market=m,h=h,**s) for s in report['rows'])
                details.append(obs.assign(market=m,h=h))
                print(m,h,'IC',round(report['ic'],3),'DD',round(report['risk'],3),'open',round(report['openic'],3),[(s['label'],s['n'],s['disjoint'],*(round(s[k],2) for k in ['mean','win','avgdd','worst','openret'] if k in s)) for s in report['rows'][7:]])
    df=pd.DataFrame(summaries)
    names=dict(market='市场',h='期限_交易日',label='分数区间',n='样本数',disjoint='最多不重叠窗口数',mean='平均收益率%',median='收益率中位数%',win='上涨概率%',avgdd='平均最大回撤%',worst='最深最大回撤%',openret='次日开盘起平均收益率%',worstdate='最深回撤窗口信号日',first='首个信号日',last='末个信号日',excess='较全部均值_百分点')
    df.rename(columns=names).to_csv(out/'summary.csv',encoding='utf-8-sig',index=False,float_format='%.6f')
    pd.concat(details)[['market','date','score','band','h','end','ret','openret','dd','peak','trough']].rename(columns=dict(market='市场',date='信号日',score='牛熊评分',band='分数区间',h='期限_交易日',end='到期日',ret='收益率%',openret='次日开盘起收益率%',dd='最大回撤%',peak='回撤峰值日',trough='回撤谷底日')).to_csv(out/'windows.csv',encoding='utf-8-sig',index=False,float_format='%.8f')
    template=base/'backtest_template.html'
    if template.exists():
        (out/'report.html').write_text(template.read_text().replace('/*DATA*/',json.dumps(reports,ensure_ascii=False,allow_nan=False)))
if __name__=='__main__':main()
