"""Export the 252 latest exchange sessions per market with independent denominators."""
from pathlib import Path
import pandas as pd

def export(scores,base,rules):
    df=scores.groupby('market',sort=False).tail(252).copy()
    names={'market':'市场','date':'交易日','c':'指数收盘','score':'牛熊评分','state':'确认状态','pending':'待确认','signal':'宽度背离',
           'count':'成交股票数','ad':'腾落线','up':'上涨家数','down':'下跌家数','nd':'涨跌有效数',
           'hi':'52周新高家数','lo':'52周新低家数','nh':'高低点有效数','net':'净上涨占比(%)'}
    for n in [20,50,100,200]:
        names['a'+str(n)]=f'站上MA{n}家数'
        names['n'+str(n)]=f'MA{n}有效数'
        df['w'+str(n)]=(100*df['a'+str(n)]/df['n'+str(n)]).round(4)
        names['w'+str(n)]=f'MA{n}宽度(%)'
    for i,rule in enumerate(rules):
        if i not in (5,6):names['v'+str(i)]=rule[0]+'(%)'
        names['p'+str(i)]=rule[0]+'得分'
    for col in ['score','count','ad','up','down','nd','hi','lo','nh']+['p'+str(i) for i in range(10)]:
        df[col]=df[col].astype('Int64')
    df['market']=df.market.map({'US':'美股','HK':'港股','CN':'A股'})
    temp=base/'breadth_252.tmp'
    df[list(names)].rename(columns=names).to_csv(temp,encoding='utf-8-sig',index=False,float_format='%.4f')
    temp.replace(base/'breadth_252.csv')
