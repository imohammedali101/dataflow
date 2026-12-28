"""Gives every passage its place by meaning. Works through what is missing, newest and shortest documents first, and always makes way for people.
Each text is calculated alone: with an 8-bit model, texts that share a batch change each other slightly, and a hidden document must not touch anything."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import json, re, signal, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from store import *
from importer import calm, searching, log
HOUR=float(os.environ.get('REPAIR_EVERY','3600')); W=int(os.environ.get('VECTOR_WORKERS','3')); IDLE=60
def quantizer(path=os.environ.get('KG_MEAN','/app/e5-small.mean.json')):
    m=json.load(open(path)); mean=np.array(m['mean'],'f4'); k=m['scale']; return mean,lambda V: np.clip(np.rint((V-mean)*k),-127,127).astype('i1')
WORD=re.compile(r'[^\W\d_]{3,}'); BIG=200 # passages
def wanted(c,v):
    """The passages of a version that still need a vector. In a long document, table rows without a single new word (only other numbers and codes) mean nothing new: words and exact totals find them, a vector would only cost time."""
    P=c.execute("SELECT k.th,k.search_text,x.th IS NULL,(SELECT kind FROM spans s WHERE s.version=k.version AND s.i=k.first_span) FROM chunks k LEFT JOIN vecs x ON x.th=k.th AND x.model=? WHERE k.version=? ORDER BY k.i",(MODEL_ID,v)).fetchall(); seen=set(); out={}
    for i,(h,t,miss,kind) in enumerate(P):
        w=set(WORD.findall(t.lower())); new=w-seen; seen|=new
        if miss and (len(P)<=BIG or i<BIG//2 or kind!='row' or new): out[h]=t
    return list(out.items())
def whole(c,v,need):
    """A vector is only ever made from an undamaged text; otherwise the importer repairs the text first."""
    if all(th(t)==h for h,t in need): return True
    log('a stored text is damaged: its vector waits'); return False
FEW=48 # passages that are calculated and stored together
NEXT="SELECT d.id,d.active_version FROM docs d WHERE d.active_version IS NOT NULL AND d.vec_ready IS NOT d.active_version AND NOT d.deleted AND d.active_version NOT IN(SELECT value FROM json_each(?)) ORDER BY (SELECT size FROM imports i WHERE i.version=d.active_version LIMIT 1),d.id LIMIT ?"
def repair(c,E,quant,turn):
    """Every hour one part in 24 of all vectors is compared with its checksum, and a few are calculated again to see that the model still says the same."""
    D={h for h,v in c.execute('SELECT th,v FROM vecs WHERE model=?1 AND rowid_part(th)=?2',(MODEL_ID,turn)) if unseal(v) is None}; n=len(D)
    P=c.execute('SELECT k.th,k.search_text,x.v FROM chunks k JOIN vecs x ON x.th=k.th AND x.model=? WHERE k.version IN(SELECT vec_ready FROM docs WHERE vec_ready IS NOT NULL ORDER BY random() LIMIT 5) ORDER BY random() LIMIT 5',(MODEL_ID,)).fetchall()
    for h,t,v in P:
        a=quant(E.passages([t]))[0].astype('f4'); b=np.frombuffer(unseal(v) or bytes(384),'i1').astype('f4')
        if th(t)!=h: continue # the text is damaged, not the vector
        if a@b<.98*np.linalg.norm(a)*np.linalg.norm(b) or not b.any(): D.add(h)
    for h in D:
        log('a stored vector is damaged and is made again')
        with tx(c): c.execute('UPDATE docs SET vec_ready=NULL WHERE active_version IN(SELECT version FROM chunks WHERE th=?)',(h,)); c.execute('DELETE FROM vecs WHERE th=? AND model=?',(h,MODEL_ID))
    note(c,'repair_vectors',checked=c.execute('SELECT COUNT(*) FROM vecs WHERE rowid_part(th)=?',(turn,)).fetchone()[0],repaired=len(D))
def main(once=False):
    from embed import Embedder
    signal.signal(signal.SIGTERM,lambda *a: sys.exit(0)); c=connect(); E=None; used=time.time(); looked=float(os.environ.get('LOOKED') or time.time()-HOUR+120); turn=int(os.environ.get('TURN') or time.time()/3600)%24; wait={}; c.create_scalar_function('rowid_part',lambda h:h[0]%24,1,deterministic=True); mean,quant=quantizer(); ex=ThreadPoolExecutor(W); log('vectors ready')
    while True:
        signal.alarm(900)
        r=c.execute(NEXT,(json.dumps([v for v,t in wait.items() if time.time()-t<30]),FEW)).fetchall()
        if not r:
            if once: return 0
            if time.time()-looked>HOUR and one(c,'SELECT 1 FROM vecs LIMIT 1') and not searching(3):
                if E is None: E=Embedder(threads=1)
                looked=used=time.time(); turn=(turn+1)%24; repair(c,E,quant,turn); continue
            if E and time.time()-used>IDLE: os.environ['LOOKED']=str(looked); os.environ['TURN']=str(turn); os.execv(sys.executable,[sys.executable,*sys.argv]) # gives all memory back; starting again costs a second
            time.sleep(1); continue
        if E is None: E=Embedder(threads=1)
        # Most documents have one or two passages: several of them share a round, so that all workers have something to do and one flush to the disk serves them all.
        P={}; full=[]
        for did,v in r:
            need=wanted(c,v)
            if not whole(c,v,need): wait[v]=time.time(); continue
            if P and len(P)+len(need)>FEW: break
            P.update(need); full.append((did,v))
        P=list(P.items())
        def do(t):
            calm(.3)
            return E.passages([t])[0]
        for a in range(0,max(1,len(P)),FEW):
            p=P[a:a+FEW]; V=quant(np.array(list(ex.map(do,[t for _,t in p])))) if p else []; used=time.time()
            with tx(c):
                c.executemany('INSERT OR IGNORE INTO vecs VALUES(?,?,?)',[(h,MODEL_ID,seal(x.tobytes())) for (h,_),x in zip(p,V)])
                if a+FEW>=len(P): c.executemany('UPDATE docs SET vec_ready=?1 WHERE id=?2 AND active_version=?1',[(v,did) for did,v in full]) # all vectors are there: meaning search is switched on. The gateway finds similar documents itself, among those the reader may see
            signal.alarm(900)
if __name__=='__main__': sys.exit(main('--once' in sys.argv))
