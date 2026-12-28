"""E11: writes a database with very many passages, made from real Wikipedia texts (halves of two texts joined, so that every text differs) and real vectors (mixed the same way).
Runs in the kg-core image. args: passages. Every tenth document belongs to a second collection that the test reader may not see."""
import sys,json,glob,os,time; sys.path.insert(0,'/app')
import numpy as np
from store import *
import vectors
N=int(sys.argv[1]); PER=50; R=np.random.default_rng(3); T={L:[p[1] for p in json.load(open(f'/store/eval/miracl_{L}.json',encoding='utf8'))['passages']] for L in('bn','en')}
V={L:np.concatenate([np.load(f) for f in sorted(glob.glob(f'/store/eval/mass/{L}_[0-9]*0.npy'))]) for L in T}; _,q=vectors.quantizer(); c=connect(); c.execute('PRAGMA synchronous=OFF'); t0=time.time(); have=one(c,'SELECT COUNT(*) FROM chunks')[0]
for n in('big','hidden'): c.execute('INSERT OR IGNORE INTO collections(name) VALUES(?)',(n,))
C=dict(c.execute('SELECT name,id FROM collections'))
for d in range(have//PER,N//PER):
    L='bn' if d%5<2 else 'en'; X=T[L]; Z=V[L]; a,b=R.integers(0,len(X),PER),R.integers(0,len(X),PER); w=[X[i].split() for i in a]; u=[X[i].split() for i in b]; S=[' '.join(x[:len(x)//2]+y[len(y)//2:]) for x,y in zip(w,u)]
    m=Z[R.integers(0,len(Z),PER)]+.6*Z[R.integers(0,len(Z),PER)]; m/=np.linalg.norm(m,axis=1,keepdims=True); m=q(m+R.normal(0,.004,m.shape)); v=new_version(); t=' '.join(w[0][:6])+f' {d}.txt'
    with tx(c):
        did=one(c,'INSERT INTO docs(handle,collection,title,doc_key,active_version,vec_ready) VALUES(?,?,?,?,?,?) RETURNING id',(handle(),C['hidden' if d%10==9 else 'big'],t,f'k{d}',v,v))[0]; c.execute("INSERT INTO versions(id,doc,n,sha,rev,state,lang) VALUES(?,?,1,?,'x','active',?)",(v,did,f'{d:064x}',L if L=='bn' else 'xx'))
        c.executemany("INSERT INTO spans VALUES(?,?,1,'text','native',NULL,?,?,0)",[(v,i,s,f'{{"line":{i+1}}}') for i,s in enumerate(S)]); H=[th(s) for s in S]
        c.executemany('INSERT INTO chunks VALUES(?,?,?,?,?,?)',[(v,i,i,i,s,h) for i,(s,h) in enumerate(zip(S,H))]); c.executemany('INSERT OR IGNORE INTO vecs VALUES(?,1,?)',[(h,seal(x.tobytes())) for h,x in zip(H,m)])
    if d%2000==0: print(d*PER,round(time.time()-t0),'s',flush=True)
c.execute('PRAGMA wal_checkpoint(TRUNCATE)'); print(one(c,'SELECT COUNT(*) FROM chunks')[0],'passages',os.path.getsize(DATA+'/kg.db')>>20,'MB',round(time.time()-t0),'s')
