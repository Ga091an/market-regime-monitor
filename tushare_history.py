"""Tushare Pro daily cross-sections. Credentials stay outside the workspace."""
import argparse, json, os, subprocess, time
from pathlib import Path
import duckdb
import pandas as pd
from universe import markets
from quotes import cache
base=Path(__file__).resolve().parent
store=base/'data'/'tushare'
APIS={'US':'us_daily_adj','HK':'hk_daily_adj','CN':'daily'}
CAP={'US':8000,'HK':6000,'CN':6000}
TOKEN=Path.home()/'.config'/'tushare'/'token'

def credential():
    token=os.environ.get('TUSHARE_TOKEN') or os.environ.get('TS_TOKEN')
    if not token and TOKEN.is_file():
        if TOKEN.stat().st_mode & 0o077:raise RuntimeError('凭证文件权限过宽，请设为 600')
        token=TOKEN.read_text().strip()
    if not token:raise RuntimeError('未配置 Tushare Token，请先在终端运行 setup_tushare.command')
    return token

def calendar(code):
    return [b[0] for b in json.loads((cache/(markets[code][2]+'.json')).read_text())['bars']][-640:]

class Client:
    def __init__(self):
        self._token=credential()
        self.next=0
    def request(self,api,params,fields):
        body=json.dumps(dict(api_name=api,params=params,fields=fields,token=self._token)).encode()
        for attempt in range(4):
            time.sleep(max(0,self.next-time.monotonic()))
            self.next=time.monotonic()+.38
            r=subprocess.run(['curl','-q','-fsS','--compressed','--max-time','75',
                '-H','Content-Type: application/json','--data-binary','@-','https://api.tushare.pro'],
                input=body,capture_output=True)
            try:obj=json.loads(r.stdout)
            except ValueError:
                time.sleep(2**attempt)
                continue
            if obj.get('code')!=0:
                msg=str(obj.get('msg',''))
                if '分钟' in msg and attempt<3:
                    time.sleep(62)
                    continue
                reason=next((k for k in ['权限','积分','次数','频率','参数','Token','token','白名单'] if k in msg),'请求失败')
                raise RuntimeError(f"{api} {obj.get('code')} {reason}")
            data=obj.get('data') or {}
            df=pd.DataFrame(data.get('items',[]),columns=data.get('fields',[]))
            return df,data.get('has_more',False)
        raise RuntimeError(api+' 网络或响应格式异常')
    def pages(self,api,d,fields,limit):
        parts=[]
        offset=0
        for page in range(12):
            f,more=self.request(api,dict(trade_date=d,offset=offset,limit=limit),fields)
            if f.empty:break
            if not set(fields.split(',')).issubset(f.columns) or not (f.trade_date==d).all():
                raise RuntimeError(api+' 字段或交易日不匹配')
            parts.append(f)
            offset+=len(f)
            if not more and len(f)<limit:break
        else:raise RuntimeError(api+' 分页异常')
        if not parts:raise RuntimeError(api+' '+d+' 无数据')
        data=pd.concat(parts,ignore_index=True)
        if data.ts_code.duplicated().any():raise RuntimeError(api+' 重复证券或分页无效')
        return data
    def daily(self,code,date):
        d=date.replace('-','')
        fields='ts_code,trade_date,close,high,low,vol'
        df=self.pages(APIS[code],d,fields+('' if code=='CN' else ',adj_factor'),CAP[code])
        if code=='CN':
            factors=self.pages('adj_factor',d,'ts_code,trade_date,adj_factor',6000)
            df=df.merge(factors,on=['ts_code','trade_date'],how='left',validate='one_to_one')
        for k in ['close','high','low','vol','adj_factor']:df[k]=pd.to_numeric(df[k],errors='coerce')
        df=df[(df.vol>0)&(df.close>0)&(df.adj_factor>0)&(df.low>0)&(df.high>=df.low)].copy()
        if len(df)<{'US':3000,'HK':1200,'CN':4200}[code]:raise RuntimeError(code+' '+date+' 有效日线不足 '+str(len(df)))
        return df

def download(client,code,dates):
    folder=store/code
    folder.mkdir(parents=True,exist_ok=True)
    with duckdb.connect() as db:
        for i,date in enumerate(reversed(dates)):
            path=folder/(date+'.parquet')
            if path.exists():continue
            df=client.daily(code,date)
            tmp=path.with_suffix('.tmp')
            db.execute("COPY df TO ? (FORMAT PARQUET, COMPRESSION ZSTD)",[str(tmp)])
            tmp.replace(path)
            if i%25==0:print(code,date,len(df),'行',i+1,'/',len(dates),flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--download',action='store_true')
    parser.add_argument('--markets',nargs='+',choices=list(APIS),default=list(APIS))
    args=parser.parse_args()
    client=Client()
    allowed=[]
    for code in args.markets:
        try:
            download(client,code,calendar(code)[-1:])
            print(code,'最近交易日缓存就绪',flush=True)
            allowed.append(code)
        except RuntimeError as e:print(code,e,flush=True)
    if args.download:
        for code in allowed:download(client,code,calendar(code))
    if len(allowed)!=len(args.markets):raise SystemExit(1)

if __name__=='__main__':
    try:main()
    except RuntimeError as error:raise SystemExit(str(error))
