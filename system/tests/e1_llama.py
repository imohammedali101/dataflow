"""E1: the same check for llama.cpp's server. args: threads"""
import sys,json,time,random,numpy as np,urllib.request
P=[x['text'] for x in json.load(open('/store/eval/gen.json',encoding='utf8'))]+[p[1] for L in('bn','en') for p in json.load(open(f'/store/eval/miracl_{L}.json',encoding='utf8'))['passages'][:300]]
random.Random(5).shuffle(P); P=P[:240]
def post(T): r=json.load(urllib.request.urlopen(urllib.request.Request('http://lc:80/v1/embeddings',json.dumps(dict(input=T,model='m')).encode(),{'Content-Type':'application/json'}))); return np.array([d['embedding'] for d in sorted(r['data'],key=lambda d:d['index'])],'f4')
for _ in range(60):
    try: post(['warm']); break
    except Exception: time.sleep(1)
t=time.time(); V=np.concatenate([post(['passage: '+x for x in P[i:i+8]]) for i in range(0,len(P),8)]); s=time.time()-t; L=[]; Q=[json.load(open(f'/store/eval/miracl_{l}.json',encoding='utf8'))['questions'][i][1] for l in('bn','en') for i in range(20)]; QV=[]
for q in Q: t=time.time(); QV.append(post(['query: '+q])[0]); L.append((time.time()-t)*1000)
n=lambda a: a/np.linalg.norm(a,axis=1,keepdims=True); V=n(V); QV=n(np.array(QV)); R=np.load('/store/eval/ref.npz'); c=(V*R['V']).sum(1); S0=R['Q']@R['V'].T; S1=QV@V.T; ov=np.mean([len(set(np.argsort(-a)[:10])&set(np.argsort(-b)[:10]))/10 for a,b in zip(S0,S1)])
print(f'llama.cpp q8 threads {sys.argv[1]}: {len(P)/s:5.1f} passages/s, question {np.median(L):5.1f} ms (95% {np.percentile(L,95):.0f}), cosine to full precision {c.mean():.4f} min {c.min():.4f}, same top ten {ov:.3f}, same first {np.mean(S0.argmax(1)==S1.argmax(1)):.3f}',flush=True)
