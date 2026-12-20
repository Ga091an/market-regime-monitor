from collect import *
import numpy as np,pandas as pd,re,csv,openpyxl
from collections import Counter

def compare(code,stocks):
    if code=='CN':
        ref={x['code'] for x in json.loads(sorted(root.glob('sina-*.json'))[-1].read_text())}
        src='新浪沪深北 A 股'
    elif code=='HK':
        w=openpyxl.load_workbook(root/'hk.xlsx',read_only=True).active
        w.reset_dimensions()
        ref={str(int(r[0])) for r in w.iter_rows(min_row=4,max_col=4,values_only=True) if r[2]=='Equity' and r[3] in ['Equity Securities (Main Board)','Equity Securities (GEM)'] and int(r[0])<80000}
        src='港交所主板及 GEM 股本证券（排除人民币柜台）'
    else:
        ref=set()
        for filename in ['nasdaq','other']:
            with (root/filename).open(encoding='utf-8-sig') as file:
                for r in csv.DictReader(file,delimiter='|'):
                    if r['Test Issue']=='N' and r['ETF']=='N' and re.search(r'common (stock|shares?)|ordinary shares?',r['Security Name'],re.I) and not re.search(r'warrants?|units? (each|consisting)|preferred|depositary|rights? (to|expiring)',r['Security Name'],re.I):
                        ref.add((r.get('Symbol') or r['ACT Symbol']).replace('/','.'))
        src='Nasdaq 全美目录（按英文名称识别普通股，近似对照）'
    missing=sorted(ref-stocks)
    return dict(src=src,total=len(ref),matched=len(ref)-len(missing),missing=missing)

def prepare(code,dates):
    records=json.loads(sorted(root.glob(code+'-*.json'))[-1].read_text())
    ref=set()
    bydate={d:[] for d in dates[-2:]}
    cn={}
    if code=='CN':
        cn={r['code']:r for r in json.loads(sorted(root.glob('sina-*.json'))[-1].read_text())}
    for r in records:
        if r['exchange']=='OTC':continue
        s=r['name']
        if code=='CN' and (s not in cn or not s.startswith(('0','3','6'))):continue
        if code=='HK' and r['currency']!='HKD':continue
        if r['type']=='dr':kind='存托凭证'
        elif r['industry']=='Real Estate Investment Trusts' and r['type'] in ('stock','fund'):kind='REIT'
        elif r['type']!='stock' or 'common' not in r['typespecs']:continue
        elif code=='US' and re.search(r'\bacquisition\b|\bspac\b|blank check',r['description'],re.I):kind='疑似 SPAC'
        else:kind='普通股'
        ref.add(s)
        for suffix,prev in [('', 'time[1]'),('[1]','time[2]')]:
            x={k:r[k+suffix] for k in fields}
            d=day(x['time'])
            if d not in bydate and suffix:continue
            if d not in bydate and d>dates[-1]:continue
            if not suffix and d<dates[-1]:
                # Stale listings remain in the roster but never in a daily denominator.
                bydate[dates[-1]].append(dict(id=r['ticker'],kind=kind,exchange=r['exchange'],live=False))
            if d not in bydate:continue
            if suffix and d==dates[-1]:continue
            if suffix and r['time']==x['time']:continue
            prior=dates[dates.index(d)-1]
            live=bool(x['volume'] and x['volume']>0 and x['close'] and x['close']>0)
            if code=='CN' and d==dates[-1] and not cn[s]['volume']:live=False
            row=dict(id=r['ticker'],kind=kind,exchange=r['exchange'],live=live,
                cap=r['market_cap_basic'],st=code=='CN' and 'ST' in cn[s]['name'].upper(),
                age=day(r['first_bar_time'])<=dates[dates.index(d)-251],
                validprev=day(r[prev])==prior,
                liquid=(x['average_volume_30d_calc'] or 0)*(x['close'] or 0))
            row.update(x)
            bydate[d].append(row)
    if code=='CN':
        for s,info in cn.items():
            if not info['symbol'].startswith('bj'):continue
            path=root/'bj'/info['symbol']
            if not path.exists():continue
            ref.add(s)
            df=pd.DataFrame(json.loads(path.read_text())).set_index('day').astype(float)
            df=df[df.volume>0]
            for d,items in bydate.items():
                entry=dict(id='BSE:'+s,kind='普通股',exchange='BSE',live=False,st='ST' in info['name'].upper(),cap=info['mktcap']*10000)
                items.append(entry)
                if d not in df.index:continue
                p=df.loc[:d].tail(252)
                entry.update(live=True,validprev=len(p)>1 and p.index[-2]==dates[dates.index(d)-1],age=len(p)==252,
                    close=p.close.iloc[-1],change=p.close.pct_change().iloc[-1],volume=p.volume.iloc[-1],liquid=p.volume.tail(30).mean()*p.close.iloc[-1] if len(p)>=30 else 0,
                    high=p.high.iloc[-1],low=p.low.iloc[-1],price_52_week_high=p.high.max(),price_52_week_low=p.low.min())
                for n in [20,50,100,200]:
                    if len(p)>=n:entry['SMA'+str(n)]=p.close.tail(n).mean()
    return bydate,compare(code,ref)

def aggregate(f):
    out={'n':len(f)}
    for n in ['20','50','100','200']:
        a=f['SMA'+n].dropna()
        out['n'+n]=len(a)
        out['a'+n]=int((f.loc[a.index,'close']>a).sum())
    f1=f[f.validprev.eq(True)&f.change.notna()]
    out.update(nd=len(f1),up=int((f1.change>0).sum()),down=int((f1.change<0).sum()))
    f2=f[f.age.eq(True)].dropna(subset=['price_52_week_high','price_52_week_low','high','low'])
    out.update(nh=len(f2),hi=int((f2.high>=f2.price_52_week_high).sum()),lo=int((f2.low<=f2.price_52_week_low).sum()))
    return out

def summary(code,items):
    allrows=pd.DataFrame(items)
    assert not allrows.id.duplicated().any()
    f=allrows[allrows.live].copy()
    main=f[f.kind=='普通股']
    assert len(main)>{'US':3500,'HK':1500,'CN':4800}[code],(code,len(main))
    limit={'US':1e6,'CN':1e7,'HK':1e6}[code]
    rank=main.cap.rank(ascending=False,method='first')
    groups={'全市场':main,'活跃股':main[main.liquid>=limit],'大盘 20%':main[rank<=rank.max()*.2],'中小盘 80%':main[rank>rank.max()*.2]}
    for exchange,data in main.groupby('exchange'):groups[exchange]=data
    if code=='CN':groups['ST']=main[main.st.eq(True)]
    for k in ('REIT','存托凭证','疑似 SPAC'):
        part=f[f.kind==k]
        if len(part):groups[k]=part
    return dict(groups={k:aggregate(v) for k,v in groups.items()},pool=int((allrows.kind=='普通股').sum()),liquid=limit)
