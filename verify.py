"""Check published V1.1 dashboard against daily breadth records and DuckDB."""
import json,bisect
from pathlib import Path
import duckdb
root=Path(__file__).resolve().parent
doc=(root/'dashboard.html').read_text()
data=json.loads(doc.split('const db=',1)[1].split(', $=s=>',1)[0])
assert len(data['markets'])==3 and 'V1.1' in doc
assert (root/'history'/(data['generated'][:10]+'-v1.1.html')).read_text()==doc
with duckdb.connect(str(root/'data/market.duckdb'),read_only=True) as conn:
    for obj in data['markets']:
        rows=obj['rows']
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
            agg=json.loads((root/'data/full/snapshots'/market/(r['date']+'.json')).read_text())['groups']['全市场']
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
        assert conn.execute('select score, v5 from breadth_v11 where market=? and date=?',[market,end['date']]).fetchone()==(end['score'],end['v5'])
        print(market,end['date'],end['count'],end['v5'],end['floor'],end['ceiling'],end['days'])
