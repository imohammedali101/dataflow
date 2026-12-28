"""E21: 1,198 real questions of people about 119,755 real passages, through the real way in. A hit is a passage that a person marked as right; others may be right too, so the numbers are a lower limit.
args: output name, folder with miracl_bn.json and miracl_en.json. The test copy must be filled with e21_fill.py."""
from kgt import *
import concurrent.futures as cf
OUT,F=sys.argv[1],sys.argv[2]; U=[user(f'real{i}','wiki') for i in range(3)]; o={}
for L in('bn','en'):
    X=json.load(open(f'{F}/miracl_{L}.json',encoding='utf8')); where={p[0]:i for i,p in enumerate(X['passages'])}; rel=X['rel']; Q=X['questions']; T=[]; ms=[]
    def one(a):
        i,(qid,q)=a; u=U[i%3]; r=u('search',query=q,limit=10); W={where[p] for p in (rel[qid] if isinstance(rel,dict) else rel[i]) if p in where}; G=[]
        for e in r['results']:
            if e['title'].startswith(f'wiki {L} '): G.append({w['line'] for w in e['where']})
            else: G.append(set())
        return next((k+1 for k,g in enumerate(G) if g&W),99) if W else None,u.ms
    for j in range(3): pass
    with cf.ThreadPoolExecutor(3) as ex:
        R=[x for part in ex.map(lambda k:[one(z) for z in list(enumerate(Q))[k::3]],range(3)) for x in part]
    K=[k for k,_ in R if k]; o[L]=dict(questions=len(K),first=round(sum(k==1 for k in K)/len(K),3),in5=round(sum(k<=5 for k in K)/len(K),3),in10=round(sum(k<=10 for k in K)/len(K),3),p50=pct([m for _,m in R],.5),p95=pct([m for _,m in R],.95)); print(L,o[L],flush=True)
save('E21',OUT,o)
