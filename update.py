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

from collect import root, scan, refresh_index, directory, save, bjbars, cf, target
from breadth import prepare, summary
from cnlist import listing
import bisect

def refresh_full(code,index):
    refresh_index(code,index)
    date=read(index)[0].index[-1]
    if (root/(code+'-ready-'+date)).exists():return
    scan(code)
    directory(code)
    if code=='CN':
        listing()
        names=json.loads(sorted(root.glob('sina-*.json'))[-1].read_text())
        codes=[x['symbol'] for x in names if x['symbol'].startswith('bj')]
        (root/'bj').mkdir(exist_ok=True)
        missing=[s for s in codes if not (root/'bj'/s).exists() or json.loads((root/'bj'/s).read_text())[-1]['day']<date]
        with cf.ThreadPoolExecutor(3) as pool:
            for i in range(0,len(missing),20):
                if list(pool.map(bjbars,missing[i:i+20])).count(False)>6:raise RuntimeError('北交所日线缺失')

def calculate(code,market,name,index,stocks):
    f=read(index)[0]
    dates=list(f.index)
    latest=dates[-1]
    raw,coverage=prepare(code,dates)
    if coverage['matched']/coverage['total']<config['minimum_coverage']:raise ValueError('目录匹配不足')
    summary_dir=root/'snapshots'/code
    summary_dir.mkdir(parents=True,exist_ok=True)
    for d,items in raw.items():
        file=summary_dir/(d+'.json')
        if d!=latest and file.exists():continue
        agg=summary(code,items)
        if d==latest:
            if code=='CN' and agg['groups'].get('BSE',{}).get('n',0)<300:raise ValueError('北交所覆盖过低')
            if agg['groups']['全市场']['n200']<.75*agg['groups']['全市场']['n']:raise ValueError('长期宽度覆盖过低')
            save(root/(code+'-ready-'+latest),dict(date=d))
        save(file,agg)
    snapshots={d:json.loads((summary_dir/(d+'.json')).read_text()) for d in dates if (summary_dir/(d+'.json')).exists()}
    close=f.c
    ma=close.rolling(200).mean()
    short=close.rolling(50).mean()
    f['ma']=ma
    f['short']=short
    for i,v in enumerate([(close/ma-1)*100,ma.pct_change(20,fill_method=None)*100,(close/short-1)*100,
        close.pct_change(126)*100,(close/close.rolling(252).max()-1)*100]):
        f['v'+str(i)]=v
    f['v9']=close.pct_change().rolling(20).std()*100*np.sqrt(252)
    f=f.dropna().copy()
    f['market']=code
    state=None
    streak=0
    consecutive=0
    pending=None
    ad=0
    for date in f.index:
        if date not in snapshots:
            consecutive=0
            state=None
            pending=None
            streak=ad=0
            continue
        consecutive+=1
        g=snapshots[date]['groups']['全市场']
        ad+=g['up']-g['down']
        f.loc[date,['count','v5','v6','v8','ad','net','days']]=[g['n'],100*g['a200']/g['n200'],100*g['a50']/g['n50'],
            100*(g['hi']-g['lo'])/g['nh'],ad,100*(g['up']-g['down'])/g['nd'],consecutive]
    f['v7']=f.net.rolling(20).mean()
    for i,(_,cuts,points,_) in enumerate(rules):
        k='v'+str(i)
        f[k]=f[k].round(4)
        f['p'+str(i)]=f[k].map(lambda v:points[bisect.bisect_right(cuts,v)] if pd.notna(v) else np.nan)
    ps=f[['p'+str(i) for i in range(10)]]
    f['score']=ps.sum(axis=1,min_count=10)
    f['floor']=ps.sum(axis=1,min_count=9)
    f['ceiling']=f.floor+f.p7.isna()*max(rules[7][2])
    f['state']=None
    f['pending']=''
    f['signal']=''
    for i,(date,r) in enumerate(f.iterrows()):
        if i>=20 and pd.notna(f.v5.iloc[i-20]) and r.days>=21:
            diff=r.v5-f.v5.iloc[i-20]
            mom=r.c/f.c.iloc[i-20]-1
            f.loc[date,'signal']='顶部背离观察' if mom>0 and diff<=-5 else '底部背离观察' if mom<0 and diff>=5 else '未触发'
        if pd.isna(r.score):
            state=None
            streak=0
            continue
        if state in (None,'震荡'):
            target_state='牛市' if r.score>=65 and r.v0>0 and r.v5>50 else '熊市' if r.score<=35 and r.v0<0 and r.v1<0 else '震荡'
        else:
            target_state='震荡' if (state=='牛市' and r.score<55) or (state=='熊市' and r.score>45) else state
        if target_state==state:streak=0
        else:
            streak=streak+1 if pending==target_state else 1
            if streak==5:state,streak=target_state,0
        pending=target_state
        f.loc[date,'state']=state
        f.loc[date,'pending']=target_state+' '+str(streak)+'/5' if streak else ''
    print(code,latest,coverage['matched'],snapshots[latest]['groups']['全市场']['n'],f.iloc[-1][['floor','ceiling']].tolist())
    return f.reset_index(),dict(market=market,name=name,index=index,coverage=coverage,snapshot=snapshots[latest],
        codes=sorted(x['id'] for x in raw[latest] if x['live'] and x['kind']=='普通股'),
        stale=(dt.date.today()-dt.date.fromisoformat(latest)).days>4)

def main():
    lock=(base/'data/run.lock').open('w')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    frames=[]
    payload=dict(rules=rules,markets=[],generated=dt.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %Z'))
    for code,args in markets.items():
        if '--offline' not in sys.argv:refresh_full(code,args[2])
        frame,obj=calculate(code,*args)
        frames.append(frame)
        obj['rows']=json.loads(frame.to_json(orient='records',double_precision=6,force_ascii=False))
        payload['markets'].append(obj)
    scores=pd.concat(frames,ignore_index=True)
    with duckdb.connect(str(base/'data/market.duckdb')) as db:
        db.execute('begin')
        db.execute('create table if not exists breadth_v11 as select * from scores limit 0')
        db.execute('delete from breadth_v11 using scores where breadth_v11.market=scores.market and breadth_v11.date=scores.date')
        db.execute('insert into breadth_v11 select * from scores')
        db.execute('commit')
    html=(base/'template.html').read_text().replace('/*DATA*/',json.dumps(payload,ensure_ascii=False,allow_nan=False).replace('<',r'\u003c'))
    (base/'history').mkdir(exist_ok=True)
    for path in [base/'history'/(payload['generated'][:10]+'-v1.1.html'),base/'dashboard.html']:
        tmp=path.with_suffix('.tmp')
        tmp.write_text(html)
        tmp.replace(path)
if __name__=='__main__':main()
