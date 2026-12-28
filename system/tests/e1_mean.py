"""E1: (a) does a batch change a vector? (b) centre and scale for storing vectors in 8 bits. args: passages per source, output file"""
import sys,json,time,random,numpy as np
sys.path.insert(0,'/work/system/importer'); from embed import Embedder
n=int(sys.argv[1]); R=random.Random(1); S=[R.sample([x['text'] for x in json.load(open('/store/eval/gen.json',encoding='utf8'))],n)]+[R.sample([x[1] for x in json.load(open(f'/store/eval/miracl_{L}.json',encoding='utf8'))['passages']],n) for L in('bn','en')]; T=[x for s in S for x in s]
A=Embedder('/models/e5-small/model_int8.onnx',4); t=time.time(); V=np.array([A.passages([x])[0] for x in T]); t1=time.time()-t; B=A.passages(T[:200]); F=Embedder('/models/e5-small/model.onnx',4).passages(T[:200])
m=V.mean(0); C=V-m; k=float(127/np.abs(C).max()); k=max(k,127/(8*C.std())); q=np.clip(np.rint(C*k),-127,127); X=V@V.T; Y=V@q.T; o=0
for i in range(len(T)): a=set(np.argsort(-X[i],kind='stable')[:11])-{i}; b=set(np.argsort(-Y[i],kind='stable')[:11])-{i}; o+=len(a&b)/len(a|b) if a!=b else 1
cos=lambda a,b: round(float((a*b).sum(1).mean()),4)
json.dump(dict(model='multilingual-e5-small int8',passages=len(T),scale=round(k,3),mean=[round(float(x),6) for x in m]),open(sys.argv[2],'w'))
print(json.dumps(dict(passages=len(T),per_s_alone=round(len(T)/t1,1),alone_vs_batch=cos(V[:200],B),alone_vs_full_precision=cos(V[:200],F),batch_vs_full_precision=cos(B,F),mean_length=round(float(np.linalg.norm(m)),3),scale=round(k,2),clipped=round(float((np.abs(C*k)>127).mean()),6),same_top10_after_8_bits=round(o/len(T),4))))
