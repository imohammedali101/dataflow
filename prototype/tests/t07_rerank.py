"""Second look: re-order the first 12 merged candidates with bge-reranker-v2-m3 and measure the gain and the time. args: FILE OUT per_type"""
import sys,json,time,re,collections,requests
F,OUT,N=sys.argv[1],sys.argv[2],int(sys.argv[3]); sys.argv=['x','compare',F,'/dev/null','held_out']; src=open('/work/prototype/tests/t07_fusion.py',encoding='utf8').read().split("T=sorted({r['type']")[0]; exec(src)
from concurrent.futures import ThreadPoolExecutor
f=V['I K=5, H + places 5-6 other language']; S=collections.Counter(); ms=[]; O=collections.defaultdict(lambda:[0,0,0,0,0])
import pymysql,os
k=pymysql.connect(host='mysql',user='root',password=os.environ['MYSQL_PASSWORD'],database='kg',charset='utf8mb4').cursor()
for r in R:
    if S[r['type']]>=N or r['type'] not in('cross_language/bn>en','paraphrase/en'): continue
    S[r['type']]+=1; c=f(r)[:12]; k.execute('SELECT rf_chunk,search_text FROM chunks WHERE rf_chunk IN %s',(c,)); T=dict(k.fetchall()); t=time.time(); y=requests.post('http://rfprobe-rerank/v1/rerank',json=dict(query=r['q'],documents=[T[i] for i in c]),timeout=120).json()['results']; ms.append((time.time()-t)*1000)
    z=[c[x['index']] for x in sorted(y,key=lambda x:-x['relevance_score'])]; a=O[r['type']]; a[0]+=1
    for j,l in((1,c),(3,z)): a[j]+=l[0] in r['right']; a[j+1]+=any(i in r['right'] for i in l[:5])
ms.sort(); o=dict(questions=sum(S.values()),ms_p50=round(ms[len(ms)//2]),ms_p95=round(ms[int(len(ms)*.95)]),candidates=12,by_type={t:dict(n=a[0],hit1_before=a[1],hit5_before=a[2],hit1_after=a[3],hit5_after=a[4]) for t,a in O.items()}); json.dump(o,open(OUT,'w'),indent=1); print(json.dumps(o,indent=1))
