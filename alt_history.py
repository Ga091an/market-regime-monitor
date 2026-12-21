from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess,json,time,threading,random,sys
from quotes import endpoint
from tushare_history import calendar,store
from breadth import prepare
import numpy as np
import duckdb,pandas as pd

def roster(code):
    d=calendar(code)
    raw,_=prepare(code,d)
    return {r['id']:r for r in raw[d[-1]] if r['kind']=='普通股'}
def symbol(ticker,source):
    ex,name=ticker.split(':')
    if source=='yahoo':
        return name.zfill(4)+'.HK' if ex=='HKEX' else name.replace('.','-')
    if ex=='HKEX':return 'hk'+name.zfill(5)
    return 'us'+name+{'NASDAQ':'.OQ','NYSE':'.N','AMEX':'.AM','CBOE':'.AM'}.get(ex,'.N')
def parse(s,source,b):
    obj=json.loads(b)
    if source=='qq':
        obj=obj['data'][s]
        key='qfqday' if obj.get('qfqday') else 'day'
        bars=obj.get(key,[])
        return key,[row[:6] for row in bars]
    from datetime import datetime
    chart=obj['chart']['result'][0]
    k=chart['indicators']['quote'][0]
    adj=chart['indicators']['adjclose'][0]['adjclose']
    return 'adjclose',[[datetime.utcfromtimestamp(t).date().isoformat(),0,adj[i],k['high'][i]*adj[i]/k['close'][i],k['low'][i]*adj[i]/k['close'][i],k['volume'][i] or 0] for i,t in enumerate(chart['timestamp']) if adj[i] and k['close'][i] and k['high'][i] and k['low'][i]]
def pull(code,source,only=None,replace_ids=None):
    dest=store/'alternate'/code
    dest.mkdir(parents=True,exist_ok=True)
    names=roster(code)
    target=calendar(code)[-1]
    symbols=sorted(names)
    stop=threading.Event()
    def one(ticker):
        path=dest/(ticker+'.json')
        if not replace_ids and path.exists() and json.loads(path.read_text())['asof']==target:return 'cached'
        if stop.is_set():return 'pause'
        s=symbol(ticker,source)
        url=endpoint(s) if source=='qq' else 'https://query1.finance.yahoo.com/v8/finance/chart/'+s+'?range=3y&interval=1d'
        r=subprocess.run(['curl','-fsSL','--compressed','--max-time','13','-A','Mozilla/5.0',url],capture_output=True)
        if any(code in r.stderr for code in [b'429',b'501',b'403']):stop.set();return 'rate'
        try:
            kind,rows=parse(s,source,r.stdout)
            rows=[v for v in rows if v[0]<=target]
            if not rows:return 'none'
            if names[ticker]['live']:
                if rows[-1][0]!=target:return 'stale'
                if abs(float(rows[-1][2])/names[ticker]['close']-1)>.035:return 'different'
            if len(set(v[0] for v in rows))!=len(rows):return 'duplicate'
            temp=path.with_suffix('.'+source+'.tmp')
            temp.write_text(json.dumps(dict(bars=rows,source=source,kind=kind,asof=target),separators=(',',':')))
            temp.replace(path)
            return 'ok'
        except Exception:return 'invalid'
        finally:time.sleep(.14)
    from collections import Counter
    todo=[s for s in symbols if not (dest/(s+'.json')).exists() or json.loads((dest/(s+'.json')).read_text())['asof']!=target]
    if replace_ids:todo=sorted(replace_ids)
    if only:todo=todo[:only]
    if code=='HK' and source=='qq':todo.reverse()
    stats=Counter()
    print(code,source,len(todo),'requested',flush=True)
    with ThreadPoolExecutor(1 if only else 3) as pool:
        for i in range(0,len(todo),75):
            stats.update(pool.map(one,todo[i:i+75]))
            print(code,i+75,stats,flush=True)
            if stop.is_set():break
if __name__=='__main__':
    pull(sys.argv[1],sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else None)

def build_bars(code,dates,raw):
    """Create local Parquet from only date-aligned validated stock histories."""
    from collections import Counter
    folder=store/'alternate'/code
    active={r['id']:r for r in raw[dates[-1]] if r['kind']=='普通股'}
    stats=Counter()
    rejected={}
    accepted=[]
    paths=[]
    out=folder/'quotes.parquet'
    temp=folder/'quotes.tmp'
    folder.mkdir(exist_ok=True,parents=True)
    with duckdb.connect() as db:
        db.execute('create temp table bars(ts_code varchar, trade_date varchar, close double, high double, low double, vol double, adj_factor double)')
        def flush():
            if accepted:
                df=pd.DataFrame.from_records(accepted,columns=['ts_code','trade_date','close','high','low','vol','adj_factor'])
                db.execute('insert into bars select * from df')
                accepted.clear()
        for ticker,meta in active.items():
            path=folder/(ticker+'.json')
            if not path.is_file():rejected[ticker]='缺失';continue
            obj=json.loads(path.read_text())
            if obj['asof']!=dates[-1]:
                rejected[ticker]='日期不符';continue
            ident=ticker.split(':')[1]
            if code=='HK': ident=ident.zfill(5)+'.HK'
            rows=[]
            overnight=False
            try:
                for day,op,c,h,l,v in obj['bars']:
                    if day<dates[0]:continue
                    c,h,l,v=map(float,(c,h,l,v))
                    if not (c>0 and h>=l>0 and v>0):continue
                    if rows and op and float(op)>0 and not .22<=float(op)/rows[-1][2]<=4.5:
                        overnight=True
                    rows.append((ident,day.replace('-',''),c,h,l,v,1.))
                if not rows:raise ValueError()
                if any(r[1]>=s[1] for r,s in zip(rows,rows[1:])):raise ValueError()
            except (ValueError,TypeError):
                rejected[ticker]='无有效序列';continue
            if meta['live'] and (rows[-1][1]!=dates[-1].replace('-','') or abs(rows[-1][2]/meta['close']-1)>.035):
                rejected[ticker]='停牌或价差';continue
            sma=meta.get('SMA200')
            ratio=sum(r[2] for r in rows[-200:])/200/sma if sma and len(rows)>=200 else None
            if ratio is not None and not .5<=ratio<=2:
                rejected[ticker]='均线跨源偏差过大';continue
            if obj['kind']=='day' and overnight and ratio is not None and abs(ratio-1)>.05:
                rejected[ticker]='原价跳变且均线不符';continue
            accepted.extend(rows)
            stats[obj['kind']]+=1
            stats['bars']+=len(rows)
            if meta['live']:stats['live']+=1
            if len(accepted)>=125000:flush()
        flush()
        if not stats['bars']:raise ValueError(code+' 无可用历史')
        db.execute('copy bars to ? (format parquet, compression zstd)',[str(temp)])
    temp.replace(out)
    stats['expected']=sum(1 for x in active.values() if x['live'])
    print(code,dict(stats),len(rejected),'excluded',flush=True)
    return out,dict(stats=stats,rejected=rejected)
