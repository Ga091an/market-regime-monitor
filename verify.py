"""Check published V1.1 dashboard against daily breadth records and DuckDB."""
import json,bisect
from pathlib import Path
import duckdb
root=Path(__file__).resolve().parent
doc=(root/'dashboard.html').read_text()
data=json.loads(doc.split('const db=',1)[1].split(', $=s=>',1)[0])
ts='V1.2' in doc
version='1.2' if ts else '1.1'
folder='data/tushare/snapshots' if ts else 'data/full/snapshots'
table='breadth_v12' if ts else 'breadth_v11'
assert len(data['markets'])==3 and 'V'+version in doc
assert (root/'history'/(data['generated'][:10]+'-v'+version+'.html')).read_text().replace('href="v1.0.html"','href="history/v1.0.html"').replace('href="../breadth_252.csv"','href="breadth_252.csv"')==doc
with duckdb.connect(str(root/'data/market.duckdb'),read_only=True) as conn:
    for obj in data['markets']:
        folder='data/tushare/snapshots' if obj.get('backfilled') else 'data/full/snapshots'
        rows=obj['rows']
        if obj.get('backfilled'):
            assert all(r['state'] is not None and r['score'] is not None for r in rows[-252:])
        assert len(rows)>=250
        end=rows[-1]
        market=end['market']
        groups=obj['snapshot']['groups']
        assert len(set(obj['codes']))==len(obj['codes'])==groups['全市场']['n']
        for key,g in groups.items():
            for n in ('20','50','100','200'):
                assert 0<=g['a'+n]<=g['n'+n]<=g['n']
            assert g['up']+g['down']<=g['nd']<=g['n']
            assert max(g['hi'],g['lo'])<=g['nh']<=g['n']
        for i,r in enumerate(rows):
            assert r['l']<=min(r['c'],r['o'])<=max(r['c'],r['o'])<=r['h']
            if i:assert rows[i-1]['date']<r['date']
            for j,(_,limits,pts,_) in enumerate(data['rules']):
                v=r['v'+str(j)]
                assert r['p'+str(j)]==(None if v is None else pts[bisect.bisect_right(limits,v)])
            if r['count'] is None:
                assert r['score'] is None and r['floor'] is None
                continue
            agg=json.loads((root/folder/market/(r['date']+'.json')).read_text())['groups']['全市场']
            assert agg['n']==r['count']
            for k,a,b in [('v5','a200','n200'),('v6','a50','n50')]:
                assert abs(r[k]-100*agg[a]/agg[b])<.000051
            assert abs(r['net']-100*(agg['up']-agg['down'])/agg['nd'])<.000001
            assert abs(r['v8']-100*(agg['hi']-agg['lo'])/agg['nh'])<.000051
            assert r['floor']==sum(r['p'+str(k)] or 0 for k in range(10))
            if r['days']<20:
                assert r['v7'] is None and r['state'] is None and r['score'] is None and r['ceiling']==r['floor']+8
            else:
                assert r['score']==r['floor']==r['ceiling']
                assert abs(r['v7']-sum(d['net'] for d in rows[i-19:i+1])/20)<.000051
        assert conn.execute(f'select score, v5 from {table} where market=? and date=?',[market,end['date']]).fetchone()==(end['score'],end['v5'])
        print(market,end['date'],end['count'],end['v5'],end['floor'],end['ceiling'],end['days'])
if ts:
    import csv
    with (root/'breadth_252.csv').open(encoding='utf-8-sig') as handle:
        export=list(csv.DictReader(handle))
    assert len(export)==756
    for j,obj in enumerate(data['markets']):
        rows=obj['rows']
        for i,r in enumerate(rows[-252:]):
            row=export[252*j+i]
            assert row['交易日']==r['date'] and row['市场']==obj['market']
            if obj['backfilled']:
                assert int(row['牛熊评分'])==r['score'] and row['确认状态']==r['state']
                assert abs(float(row['MA200宽度(%)'])-r['v5'])<.00011
                k=len(rows)-252+i
                prev=rows[k-1]['state']
                if r['state']!=prev:
                    span=rows[k-4:k+1]
                    if r['state']=='牛市':assert all(x['score']>=65 and x['v0']>0 and x['v5']>50 for x in span)
                    if r['state']=='熊市':assert all(x['score']<=35 and x['v0']<0 and x['v1']<0 for x in span)
                    if prev=='牛市':assert all(x['score']<55 for x in span)
                    if prev=='熊市':assert all(x['score']>45 for x in span)
                for n in (20,50,100,200):
                    assert 0<=r['a'+str(n)]<=r['n'+str(n)]<=r['count']
                assert r['up']+r['down']<=r['nd']<=r['count']
    print('252 × 3 historical sessions verified')
