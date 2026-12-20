from pathlib import Path
import json, sys, datetime as dt, fcntl
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import duckdb, yaml
from quotes import markets, cache, endpoint, refresh

base=Path(__file__).resolve().parent
config=yaml.safe_load((base/'config.yaml').read_text())
rules=config['rules']
assert len(rules)==10 and sum(max(r[2]) for r in rules)==100

def read(symbol):
    obj=json.loads((cache/(symbol+'.json')).read_text())
    frame=pd.DataFrame(obj['bars'],columns=['date','o','c','h','l']).set_index('date').astype(float)
    assert frame.index.is_unique and frame.index.is_monotonic_increasing and (frame.c>0).all(),symbol
    return frame,obj

def calculate(code,market,name,index,stocks):
    f,_=read(index)
    now=dt.datetime.now(ZoneInfo('America/New_York' if code=='US' else 'Asia/Shanghai'))
    cutoff=now.date()-dt.timedelta(days=int(now.hour<17))
    f=f.loc[:str(cutoff)].copy()
    close=f.c
    stocks_data={}
    roster=[]
    for symbol in stocks:
        try:
            prices,obj=read(symbol)
            stocks_data[symbol]=prices.c
            roster.append([symbol,obj['name'],obj['key'],prices.index[-1]])
        except (OSError,ValueError,AssertionError):
            roster.append([symbol,'不可用','—','—'])
    x=pd.DataFrame(stocks_data).reindex(f.index)
    # 对停牌日不补价格，仅按实际报价计算窗口
    def roll(n,op):
        return x.apply(lambda col:getattr(col.dropna().rolling(n),op)()).reindex(f.index)
    hi,lo=roll(252,'max'),roll(252,'min')
    valid=hi.notna() & x.shift().notna()
    count=valid.sum(axis=1)
    def share(b):return b.astype(float).where(valid).sum(axis=1)*100/count
    ma=close.rolling(200).mean()
    short=close.rolling(50).mean()
    metrics=[(close/ma-1)*100,ma.pct_change(20,fill_method=None)*100,(close/short-1)*100,
        close.pct_change(126)*100,(close/close.rolling(252).max()-1)*100,
        share(x>roll(200,'mean')),share(x>roll(50,'mean')),
        share(np.sign(x.diff())).rolling(20).mean(),
        share((x==hi).astype(int)-(x==lo).astype(int)),close.pct_change().rolling(20).std()*100*np.sqrt(252)]
    f['ma']=ma
    f['short']=short
    f['count']=count
    for i,(metric,(_,cuts,points,_)) in enumerate(zip(metrics,rules)):
        f['v'+str(i)]=metric.round(4)
        f['p'+str(i)]=np.take(points,np.searchsorted(cuts,f['v'+str(i)],side='right'))
    f=f.dropna()
    if len(f)<250 or (f['count'].tail(269)<len(stocks)*config['minimum_coverage']).any():
        raise ValueError(market+' 样本不足，保留上次看板')
    f['score']=f[['p'+str(i) for i in range(10)]].sum(axis=1)
    state=pending='震荡'
    streak=0
    for date,r in f.iterrows():
        if state=='震荡':
            target='牛市' if r.score>=65 and r.v0>0 and r.v5>50 else '熊市' if r.score<=35 and r.v0<0 and r.v1<0 else state
        else:
            target='震荡' if (state=='牛市' and r.score<55) or (state=='熊市' and r.score>45) else state
        if target==state:streak=0
        else:
            streak=streak+1 if pending==target else 1
            if streak==5:state,streak=target,0
        pending=target
        f.loc[date,'state']=state
        f.loc[date,'pending']=target+' '+str(streak)+'/5' if streak else ''
    f['market']=code
    print(market,len(f),f.index[-1],f.iloc[-1][['c','count','score','state']].tolist())
    return f.reset_index(),dict(market=market,name=name,index=index,source=endpoint(index),roster=roster,
        stale=(now.date()-dt.date.fromisoformat(f.index[-1])).days>4)

def main():
    lock=(base/'data/run.lock').open('w')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    failed=[] if '--offline' in sys.argv else refresh()
    if any(args[2] in failed for args in markets.values()):
        raise RuntimeError('基准指数刷新失败，保留上次看板')
    frames=[]
    payload=dict(rules=rules,markets=[],generated=dt.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %Z'))
    for code,args in markets.items():
        frame,obj=calculate(code,*args)
        obj['failed']=[s for s in args[-1] if s in failed]
        frames.append(frame)
        obj['rows']=json.loads(frame.to_json(orient='records',double_precision=6,force_ascii=False))
        payload['markets'].append(obj)
    scores=pd.concat(frames,ignore_index=True)
    with duckdb.connect(str(base/'data/market.duckdb')) as db:
        db.execute('create table if not exists history as select * from scores limit 0')
        db.execute('delete from history using scores where history.market=scores.market and history.date=scores.date')
        db.execute('insert into history select * from scores')
    html=(base/'template.html').read_text().replace('/*DATA*/',json.dumps(payload,ensure_ascii=False,allow_nan=False).replace('<',r'\u003c'))
    (base/'history').mkdir(exist_ok=True)
    for path in [base/'history'/(payload['generated'][:10]+'.html'),base/'dashboard.html']:
        tmp=path.with_suffix('.tmp')
        tmp.write_text(html)
        tmp.replace(path)
if __name__=='__main__':main()
