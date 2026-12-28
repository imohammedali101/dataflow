"""THROWAWAY PROTOTYPE. Durable, resumable folder import.
found -> extracted -> uploaded -> indexed -> active | needs_review | failed | unchanged
Each step commits before the next begins; a killed run continues from the last committed step."""
import argparse, base64, hashlib, json, os, secrets, sys, time, shutil
os.environ.setdefault('OPENBLAS_NUM_THREADS','1') # one maths thread is enough here
import numpy as np, pymysql, requests
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import kx, chunker, linker, rf
ES=os.environ.get('ES_URL','http://es:9200')
def db(): return pymysql.connect(host='mysql',user='root',password=os.environ['MYSQL_PASSWORD'],database='kg',charset='utf8mb4',autocommit=False,init_command='SET SESSION wait_timeout=20') # a frozen importer loses its connection and its locks after 20 s, before a waiting access change gives up (50 s)
def handle(): return base64.b32encode(secrets.token_bytes(16)).decode().rstrip('=').lower()
class tx:
    def __init__(s,c): s.c=c
    def __enter__(s):
        try: s.c.ping(reconnect=False)
        except pymysql.MySQLError: s.c.connect()
        s.c.begin(); s.k=s.c.cursor(); return s.k
    def __exit__(s,t,v,b): s.c.rollback() if t else s.c.commit(); s.k.close()
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        while b:=f.read(1<<20): h.update(b)
    return h.hexdigest()
def discover(c,root,col):
    n=0
    for dp,_,fs in os.walk(root):
        for f in sorted(fs):
            if f.startswith('_'): continue
            p=os.path.join(dp,f); s=sha(p); key=os.path.relpath(p,root)
            with tx(c) as k:
                k.execute('SELECT sha,step,state FROM imports WHERE path=%s',(p,)); r=k.fetchone()
                if r and r[0]==s and r[1]!='retry': continue
                k.execute("REPLACE INTO imports(path,collection,sha,size,step,state,attempts) VALUES(%s,%s,%s,%s,'found','working',0)",(p,col,s,os.path.getsize(p))); n+=1
    return n
MIN_FREE=int(os.environ.get('MIN_FREE',str(1<<30)))
def store(p,s):
    d=f'/store/{s[:2]}'; os.makedirs(d,exist_ok=True); q=f'{d}/{s}'
    if not os.path.exists(q):
        if shutil.disk_usage('/store').free<os.path.getsize(p)+MIN_FREE: raise OSError(28,'low disk')
        try: shutil.copyfile(p,q+'.tmp'); os.replace(q+'.tmp',q)
        except OSError:
            if os.path.exists(q+'.tmp'): os.remove(q+'.tmp')
            raise
    return q
SEARCHING=[False] # true while somebody searched in the last 5 s; the main loop keeps it current
def do_extract(p,s):
    t=time.time()
    while SEARCHING[0] and time.time()-t<30: time.sleep(.2) # reading a file waits for people, but at most 30 s
    t=time.time(); q=store(p,s)
    if sha(q)!=s: return dict(state='failed',reasons=['changed_while_reading'],spans=[],tables=[],units=[],flags=[]),0
    return kx.safe(q,os.path.basename(p)),time.time()-t
def save(c,p,col,s,d,secs,root):
    title=os.path.basename(p); key=os.path.relpath(p,root)
    with tx(c) as k:
        k.execute('SELECT id,active_version FROM docs WHERE collection=%s AND doc_key=%s FOR UPDATE',(col,key)); r=k.fetchone()
        if not r: k.execute('INSERT INTO docs(handle,collection,title,doc_key) VALUES(%s,%s,%s,%s)',(handle(),col,title,key)); did=k.lastrowid
        else: did=r[0]
        k.execute('SELECT COALESCE(MAX(n),0) FROM versions WHERE doc=%s',(did,)); n=k.fetchone()[0]+1
        meta={x:d.get(x) for x in('format','rev','reasons','flags','units','charts','expected_units','encoding','hidden_dropped')}
        st='extracted' if d['state']=='ready' else d['state']
        T=' '.join(x['t'] for x in d['spans']); b=sum('\u0980'<=x<='\u09ff' for x in T); lang='bn' if b and b>=sum('a'<=x<='z' for x in T.lower()) else 'xx'
        k.execute('INSERT INTO versions(doc,n,sha,rev,state,meta,lang) VALUES(%s,%s,%s,%s,%s,%s,%s)',(did,n,s,kx.REV,st,json.dumps(meta,ensure_ascii=False),lang)); v=k.lastrowid
        if d['spans']:
            sp,ch=chunker.chunk(d)
            k.executemany('INSERT INTO spans VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)',[(v,i,x['u'],x['k'],x['src'],x.get('conf'),x['t'],json.dumps(x['loc'],ensure_ascii=False),bool(x.get('hidden'))) for i,x in enumerate(sp)])
            k.executemany('INSERT INTO chunks(version,i,first_span,last_span,search_text) VALUES(%s,%s,%s,%s,%s)',[(v,i,x['a'],x['b'],x['search']) for i,x in enumerate(ch)])
            k.executemany('INSERT INTO tabs VALUES(%s,%s,%s,%s,%s)',[(v,t['id'],t['name'][:200],json.dumps(t['columns'],ensure_ascii=False),json.dumps(t['rows'],ensure_ascii=False)) for t in d['tables']])
        k.execute('UPDATE imports SET step=%s,state=%s,err=%s,version=%s,t_extract=%s WHERE path=%s',(st,'working' if st=='extracted' else st,';'.join(d['reasons'])[:300] or None,v,secs,p))
    return v,st
LOST=float(os.environ.get('LOST','90')); POLL=float(os.environ.get('POLL','1'))
class Index:
    def __init__(s,c,col):
        with tx(c) as k: k.execute('SELECT d.api_key,c.rf_dataset FROM collections c JOIN domains d ON d.id=c.domain WHERE c.id=%s',(col,)); key,s.ds=k.fetchone()
        s.a=rf.RF(key); s.checked=False
    def upload(s,c,v):
        with tx(c) as k: k.execute('SELECT search_text FROM chunks WHERE version=%s ORDER BY i',(v,)); T=[r[0] for r in k.fetchall()]; k.execute('SELECT rf_doc FROM versions WHERE id=%s',(v,)); old=k.fetchone()[0]
        if old: return old,len(T)
        name=f'v{v}.json' # neutral name: the title never reaches the backend or its logs
        ex=s.a.call('GET',f'/datasets/{s.ds}/documents',params=dict(name=name,page=1,page_size=5),ok=False)
        docs=(ex.get('data') or {}).get('docs',[]) if ex.get('code')==0 else []
        m=[x for x in docs if x.get('name')==name]
        rid=m[0]['id'] if m else s.a.call('POST',f'/datasets/{s.ds}/documents',files={'file':(name,json.dumps(rf.docling([dict(text=t) for t in T]),ensure_ascii=False).encode(),'application/json')})[0]['id']
        x=None if s.checked else s.status({rid})[rid] # the dataset's pipeline is fixed, so the first upload of a run proves it
        if x is None or x.get('pipeline_id'): s.checked=True
        else: # RAGFlow silently falls back to its built-in parser when the pipeline does not declare the file type
            s.a.call('DELETE',f'/datasets/{s.ds}/documents',json=dict(ids=[rid]),ok=False); raise RuntimeError('wrong_pipeline')
        with tx(c) as k: k.execute("UPDATE versions SET rf_doc=%s,state='uploaded' WHERE id=%s",(rid,v)); k.execute("UPDATE imports SET step='uploaded' WHERE version=%s",(v,))
        return rid,len(T)
    def status(s,ids):
        """Ask only for the documents in hand; reading the whole list cost 0.25 s per page and grew with the dataset."""
        out={}; ids=sorted(ids)
        for i in range(0,len(ids),50):
            for x in s.a.call('GET',f'/datasets/{s.ds}/documents',params=dict(ids=ids[i:i+50],page=1,page_size=50))['docs']: out[x['id']]=x
        return out
    def chunks(s,rid):
        out=[]; pg=1
        while True:
            r=s.a.call('GET',f'/datasets/{s.ds}/documents/{rid}/chunks',params=dict(page=pg,page_size=100)); out+=r['chunks']
            if len(out)>=r['total'] or not r['chunks']: return out
            pg+=1
def centroid(ids,auth):
    v=[]
    for i in range(0,len(ids),200):
        r=requests.post(f'{ES}/ragflow_*/_search',auth=auth,json=dict(size=200,query=dict(ids=dict(values=ids[i:i+200])),_source=['q_*_vec']),timeout=60).json()
        v+=[next(iter(h['_source'].values())) for h in r['hits']['hits'] if h['_source']]
    if not v: return None
    m=np.asarray(v,dtype=np.float32).mean(0); return m/np.linalg.norm(m)
def publish(c,ix,v,auth,do_link=True,secs=None):
    """Verify the index holds exactly our chunks, then switch the active version in one transaction."""
    with tx(c) as k:
        k.execute('SELECT v.rf_doc,v.doc,d.title,v.meta FROM versions v JOIN docs d ON d.id=v.doc WHERE v.id=%s',(v,)); rid,did,title,meta=k.fetchone(); k.execute('SELECT i,search_text FROM chunks WHERE version=%s',(v,)); want={t.strip():i for i,t in k.fetchall()}
        k.execute('SELECT i,kind,txt,unit FROM spans WHERE version=%s ORDER BY i',(v,)); sp=[dict(k=r[1],t=r[2],u=r[3]) for r in k.fetchall()]; k.execute('SELECT t,cols,data FROM tabs WHERE version=%s',(v,)); tb=[dict(id=r[0],columns=json.loads(r[1]),rows=json.loads(r[2])) for r in k.fetchall()]
    got={x['content'].strip():x['id'] for x in ix.chunks(rid)}
    if set(got)!=set(want):
        # the index lacks or altered something: throw that copy away and send our text again, twice at most; then a person must look
        with tx(c) as k: k.execute('UPDATE imports SET attempts=attempts+1 WHERE version=%s',(v,)); k.execute('SELECT attempts FROM imports WHERE version=%s',(v,)); tries=k.fetchone()[0]
        if tries<=2 and ix.a.call('DELETE',f'/datasets/{ix.ds}/documents',json=dict(ids=[rid]),ok=False).get('data',{}).get('deleted')==1:
            with tx(c) as k: k.execute("UPDATE versions SET rf_doc=NULL,state='extracted' WHERE id=%s",(v,)); k.execute("UPDATE imports SET step='extracted' WHERE version=%s",(v,))
            return 'again'
        with tx(c) as k: k.execute("UPDATE versions SET state='needs_review' WHERE id=%s",(v,)); k.execute("UPDATE imports SET step='needs_review',state='needs_review',err=%s WHERE version=%s",(f'index_mismatch want {len(want)} got {len(got)} missing {len(set(want)-set(got))}',v))
        return 'needs_review'
    vec=centroid(list(got.values()),auth); f=linker.features(title,dict(tables=tb),sp)
    with tx(c) as k:
        k.executemany('UPDATE chunks SET rf_chunk=%s WHERE version=%s AND i=%s',[(got[t],v,i) for t,i in want.items()])
        k.execute('SELECT active_version FROM docs WHERE id=%s FOR UPDATE',(did,)); old=k.fetchone()[0]
        k.execute("UPDATE versions SET state='active' WHERE id=%s",(v,)); 
        if old and old!=v: k.execute("UPDATE versions SET state='superseded' WHERE id=%s",(old,)); k.execute('DELETE FROM ft WHERE version=%s',(old,))
        k.execute('UPDATE docs SET active_version=%s WHERE id=%s',(v,did))
        if do_link: linker.link(k,did,v,f,vec)
        k.execute("UPDATE imports SET step='active',state='active',err=NULL,attempts=0,t_index=%s WHERE version=%s",(secs,v))
        k.execute('UPDATE policy_rev SET rev=rev+1 WHERE id=1') # last, so access changes never wait for the linking above
    return 'active'
def cleanup(c,ix):
    """Remove superseded index copies. Safe to repeat; the gateway already ignores them."""
    with tx(c) as k: k.execute("SELECT v.id,v.rf_doc FROM versions v JOIN docs d ON d.id=v.doc JOIN collections c ON c.id=d.collection WHERE (v.state='superseded' OR d.deleted) AND v.rf_doc IS NOT NULL AND c.rf_dataset=%s",(ix.ds,)); R=k.fetchall()
    for v,rid in R:
        ix.a.call('DELETE',f'/datasets/{ix.ds}/documents',json=dict(ids=[rid]),ok=False)
        r=requests.post(f'{ES}/ragflow_*/_count',auth=('elastic',os.environ['ELASTIC_PASSWORD']),json=dict(query=dict(term=dict(doc_id=rid))),timeout=30).json()
        if ix.status({rid}) or r.get('count')!=0: continue # native delete can fail quietly; keep the reference and retry next time
        with tx(c) as k: k.execute('UPDATE versions SET rf_doc=NULL WHERE id=%s',(v,))
def run(root,col,workers=3,batch=16,log=print,do_link=True):
    c=db(); auth=('elastic',os.environ['ELASTIC_PASSWORD'])
    with tx(c) as k:
        for q in linker.SCHEMA.split(';'):
            if q.strip(): k.execute(q)
    log('found',discover(c,root,col)); ix=Index(c,col)
    with tx(c) as k: k.execute("SELECT path,sha FROM imports WHERE step='found' AND collection=%s ORDER BY (path REGEXP 'scan|\\\\.(png|jpe?g|tiff?)$'),size",(col,)); todo=k.fetchall()
    ready=[]; inflight={}; 
    with tx(c) as k: k.execute("SELECT version FROM imports WHERE step IN('extracted','uploaded') AND collection=%s",(col,)); ready=[r[0] for r in k.fetchall()]
    if ready: log('resuming',len(ready),'part-finished files')
    ex=ThreadPoolExecutor(workers); futs={}; it=iter(todo); done=0
    def submit():
        while len(futs)<workers*3:
            try: p,s=next(it)
            except StopIteration: return
            futs[ex.submit(do_extract,p,s)]=(p,s)
    submit(); last=polled=moved=time.time(); asked=0; tries={}
    looked=0
    while futs or ready or inflight:
        if time.time()-looked>1:
            looked=time.time()
            with tx(c) as k: k.execute("SELECT at>NOW(3)-INTERVAL 5 SECOND FROM audit WHERE tool='search' ORDER BY id DESC LIMIT 1"); SEARCHING[0]=bool((k.fetchone() or [0])[0])
        for f in [f for f in futs if f.done()]:
            p,s=futs.pop(f)
            try: d,secs=f.result()
            except OSError as e: # no room: the file stays 'found' and the next run picks it up
                it=iter(()); log('paused, waiting for disk space')
                with tx(c) as k: k.execute("UPDATE imports SET err='waiting: disk space' WHERE path=%s",(p,))
                continue
            v,st=save(c,p,col,s,d,secs,root)
            if st=='extracted': ready.append(v)
        submit()
        while ready and len(inflight)<batch:
            b=ready[:batch-len(inflight)]; ready=ready[len(b):]; ids=[]
            for v in b:
                try: rid,n=ix.upload(c,v); inflight[rid]=[v,time.time(),'',time.time(),float(os.environ.get('BASE_S','60'))+5*n]; ids.append(rid)
                except Exception as e:
                    with tx(c) as k: k.execute("UPDATE imports SET attempts=attempts+1,err=%s,step=IF(attempts>=4,'failed',step),state=IF(step='failed','failed',state) WHERE version=%s",(str(e)[:290],v)); k.execute('SELECT step FROM imports WHERE version=%s',(v,)); again=k.fetchone()[0]!='failed'
                    if again: ready.append(v); time.sleep(1)
            if ids:
                st=ix.status(set(ids))
                if any(not x.get('pipeline_id') for x in st.values()): raise RuntimeError('wrong_pipeline') # stop the run; nothing was parsed or published
                need=[i for i in ids if str(st.get(i,{}).get('ingestion_status') or '').upper() not in('COMPLETED','RUNNING','CREATED','ENQUEUED')]
                if need: ix.a.call('POST',f'/datasets/{ix.ds}/documents/parse',json=dict(document_ids=need))
        if inflight and time.time()-polled>=POLL:
            polled=time.time()
            seen=ix.status(set(inflight)); now=time.time(); up=lambda x: str(x.get('ingestion_status') or '').upper()
            stuck=[i for i,x in seen.items() if up(x) in('RUNNING','STOPPING') and inflight[i][2]==up(x) and now-inflight[i][3]>inflight[i][4]] # time allowed grows with the number of passages
            busy=any(up(x)=='RUNNING' and i not in stuck for i,x in seen.items()); lost=[i for i,x in seen.items() if not busy and up(x) in('SCHEDULED','CREATED','ENQUEUED') and now-moved>LOST]
            for i in stuck: # a job whose worker died stays 'running' for ever and cannot be stopped: remove that copy and send the text again
                v=inflight.pop(i)[0]; seen.pop(i); ix.a.call('DELETE',f'/datasets/{ix.ds}/documents',json=dict(ids=[i]),ok=False); log('sent again: a document that never ended')
                with tx(c) as k: k.execute("UPDATE versions SET rf_doc=NULL,state='extracted' WHERE id=%s",(v,)); k.execute("UPDATE imports SET step='extracted',attempts=attempts+1 WHERE version=%s",(v,)); k.execute('SELECT attempts FROM imports WHERE version=%s',(v,)); n=k.fetchone()[0]
                if n<5: ready.append(v)
                else:
                    with tx(c) as k: k.execute("UPDATE imports SET step='failed',state='failed',err='index: never ended' WHERE version=%s",(v,))
            if lost: # RAGFlow's queue drops a job after 16 quick failures and leaves it 'scheduled' for ever: stop it and ask again
                ix.a.call('POST',f'/datasets/{ix.ds}/documents/stop',json=dict(document_ids=lost),ok=False); ix.a.call('POST',f'/datasets/{ix.ds}/documents/parse',json=dict(document_ids=lost),ok=False); asked+=1; log('asked again for',len(lost),'documents that never started'); moved=time.time()
                if asked>3: log('paused: the indexer does not respond; nothing is marked as failed, run again to continue'); return dict(paused='indexer')
            for rid,x in seen.items():
                r=str((x.get('ingestion_status') or '')).upper(); v,t0,was,since,_=inflight[rid]
                if r!=was: inflight[rid][2:4]=[r,time.time()]; since=moved=time.time(); asked=0
                if r=='COMPLETED':
                    inflight.pop(rid); got=publish(c,ix,v,auth,do_link,time.time()-t0); done+=got=='active'
                    if got=='again': ready.append(v)
                elif r=='FAILED' and rid not in lost and tries.get(v,0)<2: # RAGFlow does not retry when a service was away for a moment; send the text again, twice at most
                    tries[v]=tries.get(v,0)+1; inflight.pop(rid); ix.a.call('DELETE',f'/datasets/{ix.ds}/documents',json=dict(ids=[rid]),ok=False); log('sent again: indexing failed')
                    with tx(c) as k: k.execute("UPDATE versions SET rf_doc=NULL,state='extracted' WHERE id=%s",(v,)); k.execute("UPDATE imports SET step='extracted' WHERE version=%s",(v,))
                    time.sleep(2); ready.append(v)
                elif r in('FAILED','STOPPED') and rid not in lost:
                    with tx(c) as k: k.execute("UPDATE imports SET step='failed',state='failed',err=%s WHERE version=%s",(('index:'+str(x.get('progress_msg',''))[-250:]),v))
                    inflight.pop(rid)
        if not inflight: moved=time.time()
        if time.time()-last>10: log(f'active+{done} inflight {len(inflight)} ready {len(ready)} extracting {len(futs)}'); last=time.time()
        time.sleep(.15)
    cleanup(c,ix)
    with tx(c) as k: k.execute('SELECT step,COUNT(*) FROM imports WHERE collection=%s GROUP BY step',(col,)); r=dict(k.fetchall()); log(r); return r
if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('root'); a.add_argument('collection',type=int); a.add_argument('--workers',type=int,default=3); a.add_argument('--batch',type=int,default=16); x=a.parse_args(); run(x.root,x.collection,x.workers,x.batch,lambda *m: print(*m,flush=True))
