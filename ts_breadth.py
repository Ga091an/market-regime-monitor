"""Daily breadth from local, adjusted Tushare cross-sections."""
import pandas as pd
import duckdb
from breadth import summary
from tushare_history import store

def key(code,ticker):
    sym=ticker.split(':')[-1]
    if code=='HK':return sym.zfill(5)
    if code=='CN':return sym
    return sym.upper().replace('-','.').replace('/','.')

def compute(code,dates,raw,folder=None,check=True,parquet=None):
    folder=folder or store/code
    paths=[str(folder/(d+'.parquet')) for d in dates]
    last=dates[-1]
    universe=pd.DataFrame([dict(symbol=key(code,x['id']),ticker=x['id'],kind=x['kind'],
                        exchange=x['exchange'],cap=x.get('cap'),st=x.get('st',False))
                        for x in raw[last]])
    universe=universe.drop_duplicates('symbol',keep=False)
    cal=pd.DataFrame({'trade_date':[s.replace('-','') for s in dates],'idx':range(len(dates)),'d':dates})
    norm={'US':"replace(replace(upper(ts_code),'-','.'),'/','.')",
          'HK':"lpad(split_part(ts_code,'.',1),5,'0')",
          'CN':"split_part(ts_code,'.',1)"}[code]
    with duckdb.connect(config={'threads':'4','memory_limit':'2GB'}) as db:
        db.read_parquet(str(parquet) if parquet else paths).create_view('daily_bars')
        if code=='CN':
            # Include stocks no longer listed, based on each historical daily file.
            # Ordinary SH/SZ and BJ stock codes only. Exclude CDR 689xxx.
            missing=db.execute("""
              select distinct split_part(ts_code,'.',1) as symbol from daily_bars
              where regexp_full_match(ts_code,'(60[0-9]{4}|688[0-9]{3})[.]SH|(00|30)[0-9]{4}[.]SZ|[0-9]{6}[.]BJ')
              except select symbol from universe
            """).df()
            if not missing.empty:
                missing['exchange']=missing.symbol.map(lambda s:'SSE' if s[0]=='6' else 'SZSE' if s[0] in '03' else 'BSE')
                missing['ticker']=missing.exchange+':'+missing.symbol
                missing['kind']='普通股'
                missing['st']=False
                universe=pd.concat([universe,missing],ignore_index=True)
            universe=universe[~universe.symbol.str.startswith('689')]
        ma=','.join(f'if(count(*) over w{n}={n},round(avg(c) over w{n},8),null) as SMA{n}' for n in [20,50,100,200])
        windows=','.join(f'w{n} as (partition by symbol order by idx rows between {n-1} preceding and current row)' for n in [20,50,100,200,252])
        db.execute(f"""
          create temp table features as
          with quotes as (
            select {norm} as symbol,idx,d, round(close*adj_factor,8) c, round(high*adj_factor,8) h, round(low*adj_factor,8) l
            from daily_bars join cal using(trade_date)
            where vol>0 and close>0 and adj_factor>0
          ), eligible as (
            select q.* from quotes q semi join universe using(symbol)
          )
          select *,{ma},lag(c) over w20 as prev,lag(idx) over w20 as pidx,
            count(*) over w252 as nobs,max(h) over w252 as peak,min(l) over w252 as trough
          from eligible window {windows}
        """)
        if db.execute('select 1 from features group by symbol,idx having count(*)>1 limit 1').fetchone():
            raise ValueError(code+' 代码归一化冲突')
        mas=','.join(f'count(SMA{n}) as n{n},count(*) filter (c>SMA{n}) as a{n}' for n in [20,50,100,200])
        daily=db.execute(f"""
           select d,count(*) as n,{mas},
            count(*) filter(idx=pidx+1) as nd,
            count(*) filter(idx=pidx+1 and c>prev) as up,
            count(*) filter(idx=pidx+1 and c<prev) as down,
            count(*) filter(nobs=252) as nh,
            count(*) filter(nobs=252 and h>=peak) as hi,
            count(*) filter(nobs=252 and l<=trough) as lo
           from features join universe using(symbol)
           where kind='普通股' and idx>=251 group by d order by d
        """).df()
        detail=db.execute("""select ticker as id,kind,exchange,cap,st,true as live,c as "close",
            h as high,l as low,SMA20,SMA50,SMA100,SMA200,idx=pidx+1 as validprev,
            c-prev as change,nobs=252 as age,peak as price_52_week_high,trough as price_52_week_low
            from features join universe using(symbol) where d=?""",[last]).df()
    snaps={}
    for row in daily.to_dict('records'):
        date=row.pop('d')
        snaps[date]={'groups':{'全市场':row}}
    if not check:return snaps,detail
    if list(snaps)!=dates[251:] or len(snaps)<285:raise ValueError(code+' 历史不足')
    # For illiquid listings the first 252 index sessions may not yield 252 prints.
    # Reserve 48 sessions before the visible year for AD and regime warm-up.
    snaps={d:snaps[d] for d in dates[-300:]}
    live={r['id']:r for r in raw[last] if r['live']}
    if code!='CN':detail=detail[detail.id.isin(live)].copy()
    detail['liquid']=detail.id.map(lambda k:live.get(k,{}).get('liquid',0))
    latest=summary(code,detail.to_dict('records'))
    latest['pool']=sum(r['kind']=='普通股' for r in raw[last])
    denom=sum(r['kind']=='普通股' for r in live.values())
    if latest['groups']['全市场']['n']<.95*denom:raise ValueError(code+' 当前普通股匹配低于 95%')
    if code=='CN' and latest['groups'].get('BSE',{}).get('n',0)<300:raise ValueError('北交所覆盖不足')
    snaps[last]=latest
    for day,item in snaps.items():
        g=item['groups']['全市场']
        if min(g['n200'],g['nh'],g['nd'])<.65*denom:raise ValueError(code+' '+day+' 宽度数据不足')
    return snaps,sorted(detail[detail.kind=='普通股'].id.tolist())
