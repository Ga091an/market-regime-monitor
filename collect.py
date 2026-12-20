from pathlib import Path
import subprocess as sp,json,time,datetime as dt,concurrent.futures as cf
from quotes import target
base=Path(__file__).resolve().parent
root=base/'data/full'
root.mkdir(exist_ok=True,parents=True)
def get(url,body=None):
    args=['curl','--compressed','-fsSL','--max-time','75','-A','Mozilla/5.0',url]
    if body:args+=['-H','Content-Type: application/json','--data-binary',json.dumps(body)]
    return json.loads(sp.run(args,capture_output=True,check=True).stdout)
def save(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
    tmp.replace(path)
def day(t):return dt.datetime.utcfromtimestamp(t or 0).date().isoformat()
markets={'US':'america','HK':'hongkong','CN':'china'}
core='name description type typespecs exchange currency industry market_cap_basic first_bar_time is_primary'.split()
fields='time close change volume SMA20 SMA50 SMA100 SMA200 price_52_week_high price_52_week_low high low average_volume_30d_calc Perf.Y'.split()
def scan(code):
    path=root/(code+'-'+target(code.lower())+'.json')
    if path.exists():return
    cols=core+fields+[c+'[1]' for c in fields]+['time[2]']
    d=get('https://scanner.tradingview.com/'+markets[code]+'/scan',{'columns':cols,'range':[0,30000],'filter':[{'left':'type','operation':'in_range','right':['stock','dr','fund']}]})
    assert len(d['data'])==d['totalCount'] and len(d['data'])>2000
    save(path,[dict(zip(cols,v['d']),ticker=v['s']) for v in d['data']])
    print(code,d['totalCount'],flush=True)
def bjbars(s):
    path=root/'bj'/s
    if path.exists() and json.loads(path.read_text())[-1]['day']>=target('cn'):return True
    try:
        rows=get('https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData?symbol='+s+'&scale=240&ma=no&datalen=300')
        if not rows or rows[-1]['day']<'2025-01-01':raise ValueError()
        save(path,rows)
        return True
    except Exception as e:print(s,str(e)[:60],flush=True);return False
    finally:time.sleep(.4)
def refresh_index(code,index):
    from quotes import cache
    p=cache/(index+'.json')
    obj=json.loads(p.read_text())
    last=obj['bars'][-1][0]
    if last>=target(code.lower()):return
    ticker={'US':'SP:SPX','HK':'HSI:HSI','CN':'SSE:000985'}[code]
    cols=[key+suffix for suffix in ('','[1]','[2]') for key in ['time','open','close','high','low']]
    fields=get('https://scanner.tradingview.com/'+markets[code]+'/scan',{'symbols':{'tickers':[ticker]},'columns':cols})['data'][0]['d']
    bars=[[day(fields[i])]+fields[i+1:i+5] for i in (10,5,0)]
    if last<bars[0][0] or any(None in b for b in bars):
        from quotes import fetch
        if fetch(index):raise RuntimeError('指数历史缺口 '+index)
        return
    obj['bars']=(obj['bars']+[b for b in bars if last<b[0]<=target(code.lower())])[-640:]
    save(p,obj)

def directory(code):
    files={'US':{'nasdaq':'https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt','other':'https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt'},'HK':{'hk.xlsx':'https://www.hkex.com.hk/eng/services/trading/securities/securitieslists/ListOfSecurities.xlsx'}}
    for k,url in files.get(code,{}).items():
        result=sp.run(['curl','-fsSL','--max-time','60',url],capture_output=True,check=True).stdout
        assert len(result)>100000
        (root/k).write_bytes(result)
