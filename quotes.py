from universe import markets
from pathlib import Path
import json, subprocess, concurrent.futures, datetime, time
from zoneinfo import ZoneInfo
cache=Path(__file__).resolve().parent/'data'/'daily'
cache.mkdir(parents=True,exist_ok=True)
url='https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={},day,,,640,qfq'
def endpoint(s):return url.format(s).replace('/fqkline','/'+s[:2]+'fqkline') if s.startswith(('us','hk')) else url.format(s)
def fetch(s):
    path=cache/(s+'.json')
    try:
        r=subprocess.run(['curl','-fsSL','--retry','1','--max-time','14','-A','Mozilla/5.0',endpoint(s)],capture_output=True,check=True)
        if not r.stdout.lstrip().startswith(b'{'):
            raise ValueError('行情源未返回 JSON，暂停该市场更新')
        obj=json.loads(r.stdout)['data'][s]
        key='qfqday' if obj.get('qfqday') else 'day'
        bars=obj[key]
        bars=[b for b in bars if b[0]<=target(s)]
        if len(bars)<260 or bars[-1][0]<str(datetime.date.today()-datetime.timedelta(days=17)): raise ValueError('stale/short')
        if len(bars)>2 and (datetime.date.fromisoformat(bars[-1][0])-datetime.date.fromisoformat(bars[-2][0])).days>20:raise ValueError('gap')
        if path.exists() and bars[-1][0]<json.loads(path.read_text())['bars'][-1][0]: raise ValueError('older')
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(key=key,bars=[b[:5] for b in bars],name=obj['qt'][s][1]),ensure_ascii=False))
        tmp.replace(path)
    except Exception as e:
        print(s,str(e)[:70],flush=True)
        return s
    time.sleep(.12)
def target(symbol):
    now=datetime.datetime.now(ZoneInfo('America/New_York' if symbol.startswith('us') else 'Asia/Shanghai'))
    day=now.date()-datetime.timedelta(days=int(now.hour<17))
    while day.weekday()>4:
        day-=datetime.timedelta(days=1)
    return day.isoformat()

def latest(symbol):
    path=cache/(symbol+'.json')
    return json.loads(path.read_text())['bars'][-1][0] if path.exists() else ''

def refresh():
    failed=[]
    for _,_,index,stocks in markets.values():
        if latest(index)<target(index) and fetch(index):
            failed.append(index)
            continue
        date=latest(index)
        missing=[s for s in stocks if latest(s)<date]
        print(index,date,'待更新样本',len(missing),flush=True)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            for i in range(0,len(missing),10):
                batch=missing[i:i+10]
                errors=list(filter(None,pool.map(fetch,batch)))
                failed.extend(errors)
                if len(errors)>=5:
                    failed.extend(missing[i+10:])
                    break
                time.sleep(1)
    return failed

if __name__=='__main__':refresh()
