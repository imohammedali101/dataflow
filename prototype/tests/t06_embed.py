"""T6: embedding quality on MIRACL reranking sets (judged relevant and hard negative passages) plus speed, one model at a time.
Pool = every judged passage of the sampled queries, so each query competes against all other queries' passages too."""
import sys,json,time,os,numpy as np,duckdb,requests
MODEL,URL,QP,PP,OUT=sys.argv[1:6]; NQ=int(sys.argv[6]) if len(sys.argv)>6 else 50; KEEP=int(sys.argv[7]) if len(sys.argv)>7 else 8
D='/models/datasets/MIRACLReranking' if os.path.exists('/models/datasets') else '/models/MIRACLReranking'; q=lambda s: duckdb.sql(s).fetchall()
def emb(T,bs=8):
    o=[]
    for i in range(0,len(T),bs):
        r=requests.post(URL+'/v1/embeddings',json=dict(input=T[i:i+bs],model='m'),timeout=300); r.raise_for_status(); o+=[x['embedding'] for x in sorted(r.json()['data'],key=lambda x:x['index'])]
    a=np.asarray(o,dtype=np.float32); return a/np.linalg.norm(a,axis=1,keepdims=True)
res=dict(model=MODEL)
# cross-language: 64 one-sentence facts per language (8 places x 8 things, one measure each); the question is always in the other language
SI=[('Rangpur','রংপুর'),('Barishal','বরিশাল'),('Sylhet','সিলেট'),('Jashore','যশোর'),('Bogura','বগুড়া'),('Cumilla','কুমিল্লা'),('Mongla','মোংলা'),('Dinajpur','দিনাজপুর')]; TI=[('cold storage','হিমাগার'),('water pump','পানির পাম্প'),('generator','জেনারেটর'),('boiler','বয়লার'),('forklift','ফর্কলিফট'),('solar panel','সৌর প্যানেল'),('weighbridge','ওজন সেতু'),('conveyor belt','কনভেয়র বেল্ট')]; AI=[('annual maintenance budget','বার্ষিক রক্ষণাবেক্ষণ বাজেট'),('daily output','দৈনিক উৎপাদন'),('insured value','বীমাকৃত মূল্য'),('running hours limit','চলার সময়সীমা')]
F=[(s,t,AI[(i+j)%4]) for i,s in enumerate(SI) for j,t in enumerate(TI)]
PE=emb([PP+f'The {t[0]} at the {s[0]} site has a recorded {a[0]} of {1000+37*i}.' for i,(s,t,a) in enumerate(F)]); PB=emb([PP+f'{s[1]} কেন্দ্রের {t[1]} এর {a[1]} {1000+37*i}।' for i,(s,t,a) in enumerate(F)])
QE=emb([QP+f'What is the {a[0]} of the {t[0]} in {s[0]}?' for s,t,a in F]); QB=emb([QP+f'{s[1]} এর {t[1]} এর {a[1]} কত?' for s,t,a in F])
for n,Qx,Px in(('en>bn',QE,PB),('bn>en',QB,PE),('en>en',QE,PE),('bn>bn',QB,PB)):
    S=Qx@Px.T; rk=[(S[i]>S[i,i]).sum()+1 for i in range(len(F))]; res[n]=dict(questions=len(F),passages=len(F),hit1=round(float(np.mean([r==1 for r in rk])),3),hit5=round(float(np.mean([r<=5 for r in rk])),3)); print(MODEL,n,res[n],flush=True)
for L in('bn','en'):
    qs=q(f"select _id,text from '{D}/{L}-queries/*.parquet' order by _id"); rel={}
    for a,b,s in q(f"select \"query-id\",\"corpus-id\",score from '{D}/{L}-qrels/*.parquet'"): rel.setdefault(a,{})[b]=s
    qs=[x for x in qs if any(s>0 for s in rel.get(x[0],{}).values())][:NQ]; ids=[x[0] for x in qs] # only questions that have an answer in the pool
    pool={}
    for i in ids: pos=[p for p,s in rel[i].items() if s>0][:3]; neg=[p for p,s in rel[i].items() if s==0][:KEEP-len(pos)]; pool.update(dict.fromkeys(pos+neg))
    txt={a:((b or '')+' '+c).strip()[:700] for a,b,c in q(f"select _id,title,text from '{D}/{L}-corpus/*.parquet'") if a in pool}; P=list(txt)
    t=time.time(); X=emb([PP+txt[p] for p in P]); tp=time.time()-t; lat=[]; V=[]
    for _,x in qs: t=time.time(); V.append(emb([QP+x])[0]); lat.append((time.time()-t)*1000)
    S=np.asarray(V)@X.T; r5=r1=mrr=n10=0; ranks=[]
    for k,i in enumerate(ids):
        g={p for p,s in rel[i].items() if s>0}; o=[P[j] for j in np.argsort(-S[k])[:10]]; hit=[p in g for p in o]; ranks.append(next((j+1 for j,h in enumerate(hit) if h),0)); r1+=hit[0]; r5+=any(hit[:5]); mrr+=next((1/(j+1) for j,h in enumerate(hit) if h),0)
    n=len(ids); chars=sum(map(len,txt.values())); res[L]=dict(queries=n,passages=len(P),hit1=round(r1/n,3),hit5=round(r5/n,3),mrr10=round(mrr/n,3),passages_per_s=round(len(P)/tp,2),chars_per_s=round(chars/tp),query_ms_p50=round(float(np.percentile(lat,50))),query_ms_p95=round(float(np.percentile(lat,95))),first_right_rank=ranks)
    print(MODEL,L,res[L],flush=True)
json.dump(res,open(OUT,'w'),indent=1)
