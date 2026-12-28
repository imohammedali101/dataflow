"""E8: from which closeness are two documents really about the same subject? Wikipedia passages that begin with the same two words (the title of the article) count as the same subject, so the true share is a little higher. Prints the share of true pairs among the three nearest, by closeness."""
import json,glob,sys,numpy as np
m=json.load(open('/work/system/gateway/e5-small.mean.json')); mean=np.array(m['mean'],'f4'); O={}
for L in('bn','en'):
    P=json.load(open(f'/store/eval/miracl_{L}.json',encoding='utf8'))['passages']; F=sorted(glob.glob(f'/store/eval/mass/{L}_[0-9]*0.npy')); V=np.concatenate([np.load(f) for f in F]); seen=set(); K=[i for i in range(len(V)) if P[i][1] not in seen and not seen.add(P[i][1])]; V=V[K]; A=np.array([' '.join(P[i][1].lower().split()[:2]) for i in K]); X=V-mean; X/=np.linalg.norm(X,axis=1,keepdims=True); s=[];g=[]
    for i in range(0,len(X),500):
        S=X[i:i+500]@X.T; S[np.arange(len(S)),np.arange(i,i+len(S))]=-1; k=np.argpartition(-S,3,axis=1)[:,:3]; s.append(np.take_along_axis(S,k,1)); g.append(A[k]==A[i:i+500][:,None])
    s=np.concatenate(s).ravel(); g=np.concatenate(g).ravel(); O[L]={str(t):[int(((s>=t)&(s<t+.05)).sum()),round(float(g[(s>=t)&(s<t+.05)].mean()),3) if ((s>=t)&(s<t+.05)).any() else None] for t in np.arange(.4,1,.05).round(2)}; print(L,len(V),O[L])
json.dump(O,open('/work/docs/plan/evidence/E08/similar.json','w'),indent=1)
