"""E1: right passages on real questions (MIRACL). Pool = every judged passage of the sampled questions. args: model file, language, questions"""
import sys,json,random,time,numpy as np
sys.path.insert(0,'/work/system/importer'); from embed import Embedder
f,L,n=sys.argv[1],sys.argv[2],int(sys.argv[3]); D=json.load(open(f'/store/eval/miracl_{L}.json',encoding='utf8')); T=dict(D['passages']); rel=D['rel']; Q=[q for q in D['questions'] if any(v>0 for v in rel.get(q[0],{}).values())]; random.Random(3).shuffle(Q); Q=Q[:n]
ids=sorted({p for q in Q for p in rel[q[0]]}); e=Embedder('/models/e5-small/'+f,2); t=time.time(); V=e.passages([T[i] for i in ids]); s=time.time()-t; S=np.array([e.question(q[1]) for q in Q])@V.T; R=[]
for k,q in enumerate(Q): g={p for p,v in rel[q[0]].items() if v>0}; o=np.argsort(-S[k],kind='stable'); R.append(next(i+1 for i,j in enumerate(o) if ids[j] in g))
h=lambda k: round(float(np.mean([r<=k for r in R])),3); o=dict(model=f,language=L,questions=len(Q),passages=len(ids),first=h(1),in5=h(5),in20=h(20),in50=h(50),mrr=round(float(np.mean([1/r for r in R])),3),passages_per_s=round(len(ids)/s,1)); print(json.dumps(o),flush=True); np.savez(f'/store/eval/q_{L}_{f}.npz',S=S)
