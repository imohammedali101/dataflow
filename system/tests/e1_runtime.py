"""E1: which runtime for the small model? Speed and agreement with the full-precision model. args: file threads"""
import sys,json,time,random,numpy as np
sys.path.insert(0,'/work/system/importer'); from embed import Embedder
f,th=sys.argv[1],int(sys.argv[2]); P=[x['text'] for x in json.load(open('/store/eval/gen.json',encoding='utf8'))]+[p[1] for L in('bn','en') for p in json.load(open(f'/store/eval/miracl_{L}.json',encoding='utf8'))['passages'][:300]]
random.Random(5).shuffle(P); P=P[:240]; e=Embedder('/models/e5-small/'+f,th); e.question('warm'); t=time.time(); V=e.passages(P); s=time.time()-t; L=[]
Q=[json.load(open(f'/store/eval/miracl_{l}.json',encoding='utf8'))['questions'][i][1] for l in('bn','en') for i in range(20)]; QV=[]
for q in Q: t=time.time(); QV.append(e.question(q)); L.append((time.time()-t)*1000)
try: R=np.load('/store/eval/ref.npz'); c=(V*R['V']).sum(1); S0=R['Q']@R['V'].T; S1=np.array(QV)@V.T; ov=np.mean([len(set(np.argsort(-a)[:10])&set(np.argsort(-b)[:10]))/10 for a,b in zip(S0,S1)]); agree=f'cosine to full precision {c.mean():.4f} min {c.min():.4f}, same top ten {ov:.3f}, same first {np.mean(S0.argmax(1)==S1.argmax(1)):.3f}'
except FileNotFoundError: np.savez('/store/eval/ref.npz',V=V,Q=np.array(QV)); agree='reference'
import resource; print(f'{f:18s} threads {th}: {len(P)/s:5.1f} passages/s, {sum(map(len,P))/s:6.0f} chars/s, question {np.median(L):5.1f} ms (95% {np.percentile(L,95):.0f}), memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024} MB, {agree}',flush=True)
