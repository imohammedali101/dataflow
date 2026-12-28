"""E1: vectors for >=100,000 real passages (MIRACL), one text at a time. Resumable. args: workers, seconds"""
import sys,json,os,time,numpy as np
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'/work/system/importer'); from embed import Embedder
W=int(sys.argv[1]); END=time.time()+float(sys.argv[2]); e=Embedder('/models/e5-small/model_int8.onnx',1); os.makedirs('/store/eval/mass',exist_ok=True); n=0; t0=time.time()
P={L:json.load(open(f'/store/eval/miracl_{L}.json',encoding='utf8'))['passages'] for L in('bn','en')}
with ThreadPoolExecutor(W) as ex:
    for i in range(0,80000,1000):
        for L in('bn','en'): # both languages grow together, so a partial result is still balanced
            f=f'/store/eval/mass/{L}_{i:06d}.npy'; T=[x[1] for x in P[L][i:i+1000]]
            if not T or os.path.exists(f): continue
            if time.time()>END: sys.exit(0)
            np.save(f+'.t.npy',np.array(list(ex.map(lambda x:e.passages([x])[0],T)))); os.replace(f+'.t.npy',f); n+=len(T); print(json.dumps(dict(done=f,rate=round(n/(time.time()-t0),1))),flush=True)
