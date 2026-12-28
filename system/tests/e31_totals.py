"""E31: totals over hundreds of files, and the table of contents, with 10,000 files. args: output name, label. env IMPORT=1: while new files come in."""
import threading, collections
from kgt import *
OUT,LAB=sys.argv[1:3]; N=int(os.environ.get('N','25')); cols=['bulk','s1','s2','s3','s4']; have={r[0] for r in sql('SELECT name FROM collections')}; who='totals'+str(int(time.time())%9999); u=user(who,*[c for c in cols if c in have])
sig=sql("SELECT hex(t.sig),MIN(t.cols),COUNT(*),MIN(d.handle) FROM tabs t JOIN docs d ON d.active_version=t.version JOIN collections c ON c.id=d.collection WHERE c.name IN('bulk','s1','s2','s3','s4') AND NOT d.deleted GROUP BY t.sig ORDER BY 3 DESC LIMIT 1")[0]; C=json.loads(sig[1]); col=next(c for c in C[::-1] if '(' in c or 'budget' in c); print(sig[2],'tables',C,'->',col)
stop=threading.Event(); n0=sql('SELECT COUNT(*) FROM versions')[0][0]
if os.environ.get('IMPORT'):
    py("with tx(c): c.execute(\"UPDATE imports SET step='found' WHERE (collection,path) IN(SELECT collection,path FROM imports WHERE step='active' AND path LIKE '%record_%' LIMIT 600)\"); print(c.changes())"); time.sleep(3)
R=collections.defaultdict(list); S=collections.defaultdict(int); V=set(); bad=[]
def go(k,t,**a):
    y=u(t,**a); 
    if 'error' in y or 'http' in y: bad.append((k,str(y)[:200])); return
    R[k].append(u.ms); S[k]=max(S[k],len(json.dumps(y,ensure_ascii=False).encode())); return y
for i in range(N):
    y=go('sum over all files','table_query',document=sig[3],op='sum',column=col,all_files_with_same_columns=True); y and V.add(y['value']); go('largest, by group','table_query',document=sig[3],op='sum',column=col,group_by=C[0] if C[0]!=col else C[1],all_files_with_same_columns=True)
    if LAB!='old': go('contents','contents'); go('contents of one collection','contents',**{'in':'s1' if 's1' in have else 'bulk'}); go('contents of a document','contents',document=sig[3])
o=dict(label=LAB,importing=bool(os.environ.get('IMPORT')),documents=sql('SELECT COUNT(*) FROM docs WHERE active_version IS NOT NULL')[0][0],tables=sig[2],values=sorted(V),ms={k:dict(n=len(v),p50=pct(v,.5),p95=pct(v,.95),max=round(max(v),1)) for k,v in R.items()},largest_answer_bytes=dict(S),errors=len(bad),examples=bad[:3],imported_meanwhile=sql('SELECT COUNT(*) FROM versions')[0][0]-n0); save('E31',OUT,o); print(json.dumps(o,indent=1)); kg('user-off',who)
