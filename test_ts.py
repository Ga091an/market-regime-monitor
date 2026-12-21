"""Exercise the Tushare adapter with local bars in a disposable database."""
from tempfile import TemporaryDirectory
from pathlib import Path
import json
import duckdb
import pandas as pd
from ts_breadth import compute
from tushare_history import Client
from quotes import cache
from update import read
from universe import markets

def test():
    for code,symbol,ticker,ts in [('US','usAAPL.OQ','NASDAQ:AAPL','AAPL'),('HK','hk00700','HKEX:700','00700.HK'),('CN','sh600519','SSE:600519','600519.SH')]:
        f=read(symbol)[0].tail(300)
        dates=list(f.index)
        raw={dates[-1]:[{'id':ticker,'kind':'普通股','exchange':ticker.split(':')[0]}]}
        with TemporaryDirectory() as td,duckdb.connect() as db:
            df=f.reset_index().rename(columns={'c':'close','h':'high','l':'low'})
            df['ts_code']=ts
            df['trade_date']=df.date.str.replace('-','')
            df['adj_factor']=1.0
            df.loc[:149,'adj_factor']=.5
            for col in ['close','high','low']:df[col]/=df.adj_factor
            df['vol']=1
            db.execute("copy df to ? (format parquet,partition_by(date))",[td+'/test'])
            for d in dates:
                next((Path(td)/'test'/('date='+d)).glob('*.parquet')).rename(Path(td)/(d+'.parquet'))
            snaps,detail=compute(code,dates,raw,Path(td),False)
            assert len(snaps)==49
            for day,snap in snaps.items():
                window=f.loc[:day]
                g=snap['groups']['全市场']
                for n in [20,50,100,200]:
                    assert g['a'+str(n)]==int(window.c.iloc[-1]>window.c.tail(n).mean())
                assert g['hi']==int(window.h.iloc[-1]==window.h.tail(252).max())
                assert g['lo']==int(window.l.iloc[-1]==window.l.tail(252).min())
            print(code,'49 daily checks passed')
    c=Client.__new__(Client)
    c.request=lambda api,p,fields:(pd.DataFrame({'ts_code':list('ABC')[p['offset']:p['offset']+2],'trade_date':p['trade_date']}),False)
    assert len(c.pages('daily','20261218','ts_code,trade_date',2))==3
if __name__=='__main__':test()

def score_check():
    from update import score,base
    # Replay the existing archived 100-stock observations only as a regression fixture.
    old=(base/'history/v1.0.html').read_text()
    data=json.loads(old.split('const db=',1)[1].split(', $=s=>',1)[0])
    for obj in data['markets']:
        rows=obj['rows']
        market=rows[-1]['market']
        snapshots={}
        for r in rows:
            g=dict(n20=100,a20=50,n100=100,a100=50,n=int(r['count']),n200=1000000,a200=round(10000*r['v5']),
                   n50=1000000,a50=round(10000*r['v6']),nh=1000000,hi=max(0,round(10000*r['v8'])),
                   lo=max(0,-round(10000*r['v8'])),nd=1,up=0,down=0)
            snapshots[r['date']]={'groups':{'全市场':g}}
        f,_=score(market,obj['market'],obj['name'],obj['index'],read(obj['index'])[0],{'matched':100},snapshots,[])
        assert f.score.tail(252).notna().all() and f.state.tail(252).notna().all()
        assert all(f.iloc[-1]['p'+str(i)]==rows[-1]['p'+str(i)] for i in range(10) if i!=7)

if __name__=='__main__':score_check()
