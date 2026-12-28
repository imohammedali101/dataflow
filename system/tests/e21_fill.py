"""E21: puts 119,755 real Wikipedia passages (MIRACL, Bangla and English) with their real vectors into a test copy, 20 to a document. Runs in the kg-core image."""
import sys,json,glob,time; sys.path.insert(0,'/app')
import numpy as np
from store import *
import vectors
_,q=vectors.quantizer(); c=connect(); c.execute('PRAGMA synchronous=OFF'); c.execute("INSERT OR IGNORE INTO collections(name) VALUES('wiki')"); C=one(c,"SELECT id FROM collections WHERE name='wiki'")[0]; t=time.time(); n=0
for L in('bn','en'):
    P=json.load(open(f'/store/eval/miracl_{L}.json',encoding='utf8'))['passages']; F=sorted(glob.glob(f'/store/eval/mass/{L}_[0-9]*0.npy')); V=np.concatenate([np.load(f) for f in F]); assert len(V)==len(P),(L,len(V),len(P))
    for a in range(0,len(P),20):
        S=[' '.join(x[1].split()) for x in P[a:a+20]]; v=new_version(); H=[th(s) for s in S]
        with tx(c):
            d=one(c,'INSERT INTO docs(handle,collection,title,doc_key,active_version,vec_ready) VALUES(?,?,?,?,?,?) RETURNING id',(handle(),C,f'wiki {L} {a//20}.txt',f'{L}{a}',v,v))[0]; c.execute("INSERT INTO versions(id,doc,n,sha,rev,state,lang) VALUES(?,?,1,?,'x','active',?)",(v,d,f'{L}{a}','bn' if L=='bn' else 'xx'))
            c.executemany("INSERT INTO spans VALUES(?,?,1,'text','native',NULL,?,?,0)",[(v,i,s,json.dumps(dict(line=a+i))) for i,s in enumerate(S)]); c.executemany('INSERT INTO chunks VALUES(?,?,?,?,?,?)',[(v,i,i,i,s,h) for i,(s,h) in enumerate(zip(S,H))]); c.executemany('INSERT OR IGNORE INTO vecs VALUES(?,1,?)',[(h,seal(x.tobytes())) for h,x in zip(H,q(V[a:a+20]))]); n+=len(S)
c.execute('PRAGMA wal_checkpoint(TRUNCATE)'); print(n,'passages',round(time.time()-t),'s')
