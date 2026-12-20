"""Offline checks of the published snapshot and database."""
import json,bisect
from pathlib import Path
import duckdb
root=Path(__file__).resolve().parent
doc=(root/'dashboard.html').read_text()
data=json.loads(doc.split('const db=',1)[1].split(', $=s=>',1)[0])
assert len(data['markets'])==3
with duckdb.connect(str(root/'data/market.duckdb'),read_only=True) as conn:
    for obj in data['markets']:
        rows=obj['rows']
        assert len(rows)>=250
        assert len(set(s[0] for s in obj['roster']))==len(obj['roster'])
        for i,r in enumerate(rows):
            assert r['l']<=min(r['c'],r['o'])<=max(r['c'],r['o'])<=r['h']
            assert r['count']>=.85*len(obj['roster'])
            assert 0<=r['score']<=100
            assert r['score']==sum(r['p'+str(j)] for j in range(10))
            for j,(_,limits,pts,_) in enumerate(data['rules']):
                assert r['p'+str(j)]==pts[bisect.bisect_right(limits,r['v'+str(j)])]
            if i:
                assert rows[i-1]['date']<r['date']
                if r['state']!=rows[i-1]['state']:
                    assert rows[i-1]['pending']==r['state']+' 4/5'
        end=rows[-1]
        assert conn.execute('select score from history where market=? and date=?',[end['market'],end['date']]).fetchone()==(end['score'],)
        print(obj['name'],len(rows),end['date'],[rows[-1-t]['score'] for t in (0,1,5,20)],end['state'],end['pending'])
