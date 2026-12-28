"""E8: planted connections between documents are found, and totals over whole tables are exact. Everything goes through the real way in. args: output name"""
import collections,re
from concurrent.futures import ThreadPoolExecutor
from kgt import *
K=json.load(open(HERE+'/tests/data/bulk_key.json',encoding='utf8')); settle(); u=[user(f'links{i}','bulk') for i in range(4)]
D=dict(sql("SELECT d.title,d.handle FROM docs d JOIN collections c ON c.id=d.collection AND c.name='bulk' WHERE d.active_version IS NOT NULL AND NOT d.deleted")); H={h:t for t,h in D.items()}; L={}; ms=[]
def rel(i):
    for t in list(D)[i::4]:
        for r in u[i]('related',document=D[t])['related']: L.setdefault((frozenset((t,H[r['document']])),r['relation']),r)
        ms.append(u[i].ms)
with ThreadPoolExecutor(4) as ex: list(ex.map(rel,range(4)))
rec={}
for t in D:
    m=re.fullmatch(r'(?:record|register)_(EQ-\d+)\.\w+',t)
    if m: rec[m[1]]=t
LK=[(a,rec.get(b,b) if t=='references' else b,t) for a,b,t in K['links']]; absent=sum(b not in D for a,b,t in LK if t=='references'); LK=[x for x in LK if x[2]!='references' or x[1] in D and x[0]!=x[1]] # a reference to a code that no file has cannot be found
P=collections.defaultdict(lambda:[0,0]); miss=[]; planted={(frozenset((a,b)),t) for a,b,t in LK}
for a,b,t in LK:
    if a not in D or b not in D: miss.append((a,b,t,'not imported')); P[t][0]+=1; continue
    ok=(frozenset((a,b)),t) in L; P[t][0]+=1; P[t][1]+=ok
    if not ok: miss.append((a,b,t,[x[1] for x in L if x[0]==frozenset((a,b))]))
cnt=collections.Counter(t for _,t in L); extra=collections.Counter(t for p,t in L if (p,t) not in planted); near={p for p,t in L if t=='similar'}
C=[x for x in K['questions'] if 'op' in x]; bad=[]; tm=[]
def calc(i):
    n=0
    for x in C[i::4]:
        d=D.get(x['file']); y=u[i]('table_query',document=d,op=x['op'],column=x['column']) if d else {}; tm.append(u[i].ms); ok=y.get('value') is not None and float(y['value'])==float(x['value']); n+=ok
        if not ok: bad.append((x['file'],x['op'],x['column'],x['value'],y))
    return n
with ThreadPoolExecutor(4) as ex: good=sum(ex.map(calc,range(4)))
# one total over all files with the same columns, compared with the sum of the single totals
g=collections.defaultdict(list); many=[]
def all_files(y,d,col):
    F=list(y['files_used'])
    while len(F)<y['tables_used']:
        z=u[0]('table_query',document=d,op='sum',column=col,all_files_with_same_columns=True,files_from=len(F))['files_used']; assert z; F+=z
    assert len({(z['document'],z.get('table')) for z in F})==len(F)==y['tables_used'],(len(F),y['tables_used']); return F
for x in C:
    if x['op']=='sum' and x['file'] in D and not x['file'].startswith('copy') and '_v2' not in x['file']: g[x['column']].append(x)
for col,X in list(g.items())[:12]:
    y=u[0]('table_query',document=D[X[0]['file']],op='sum',column=col,all_files_with_same_columns=True); f=[H[z['document']] for z in all_files(y,D[X[0]['file']],col)]; one=sum(float(u[0]('table_query',document=D[t],op='sum',column=col)['value']) for t in f); many.append(dict(column=col,files=len(f),total=y['value'],sum_of_single=one,ok=abs(one-float(y['value']))<1e-6))
o=dict(documents=len(D),planted={t:dict(n=a,found=b) for t,(a,b) in P.items()},missed=miss[:20],references_to_absent_files=absent,all_types=cnt,not_planted=extra,calculations=dict(n=len(C),exact=good,wrong=bad[:5]),across_files=many,related_ms=dict(p50=pct(ms,.5),p95=pct(ms,.95)),table_ms=dict(p50=pct(tm,.5),p95=pct(tm,.95)))
save('E08',sys.argv[1],o); print({k:v for k,v in o.items() if k not in('missed','across_files')}); [print(m) for m in miss[:8]]; [print(m) for m in many[:6]]
