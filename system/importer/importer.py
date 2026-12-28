"""Turns waiting files into searchable documents. Runs all the time and needs no attention.
found -> reading -> active (words can be found) -> vectors (meaning can be found) ; or needs_review / failed, with the reason.
Every step is saved before the next begins. After a crash or power cut, unfinished files simply start again."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import fcntl, json, random, re, shutil, signal, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
import kx, chunker, linker, reader
from sections import cut, Unclear
from store import *
HOUR=float(os.environ.get('REPAIR_EVERY','3600')); WORKERS=int(os.environ.get('READERS','3')); PART=int(os.environ.get('PDF_PART','40')); PARTS=DATA+'/parts'; ACTIVE=DATA+'/active'
log=lambda *m: print(time.strftime('%H:%M:%S'),*m,flush=True)
def searching(s=.4):
    """Was a question asked within the last moment?"""
    try: return time.time()-os.stat(ACTIVE).st_mtime<s
    except OSError: return False
def free_mb(): return int(re.search(r'MemAvailable:\s+(\d+)',open('/proc/meminfo').read())[1])//1024
YIELD=float(os.environ.get('YIELD','1'))
def calm(limit=.5):
    """Work steps aside for a question, but only for a moment: with somebody asking all day long, the import must still come to an end. It also waits while the computer is short of memory."""
    t=time.time()
    while time.time()-t<limit*YIELD and searching() or time.time()-t<600 and free_mb()<int(os.environ.get('MIN_FREE_MB','400')): time.sleep(.02)
def ask(*a,**k):
    """The reading service may restart. That is never the fault of a file, so wait for it."""
    for i in range(40):
        try: return reader.ask(*a,**k)
        except reader.Gone as e:
            if i==39: raise
            if i: time.sleep(min(5,.2*i))
class Damaged(Exception): pass
def intact(s):
    h=hashlib.sha256()
    try:
        with open(original(s),'rb') as f:
            while b:=f.read(1<<20): h.update(b)
    except OSError: return False
    return h.hexdigest()==s
def fetch_again(c,s):
    """A stored original is not what it was. It is put aside; the next look at the folder brings a good copy, and what is readable stays readable meanwhile."""
    log('a stored original is damaged:',s[:12])
    try: os.replace(original(s),original(s)+'.damaged')
    except OSError: pass
    with tx(c): c.execute("UPDATE imports SET size=NULL,mtime=NULL,step=CASE WHEN step IN('found','reading') THEN 'failed' ELSE step END,err='the stored copy was damaged and is taken again from the folder' WHERE sha=?",(s,))
HARD=('time_limit','memory_limit','reader_stopped')
def read(j):
    """Read one file, long PDFs in parts. Finished parts are kept, so that an interruption costs minutes, not hours."""
    calm(); t=time.time(); s,name=j['sha'],os.path.basename(j['path'])
    if not intact(s): raise Damaged(s)
    n=ask('pages',s).get('pages',1) if name.lower().endswith('.pdf') else 1
    if n<=1: return ask('read',s,name),time.time()-t
    if n>3000: return dict(ask('read',s,name,[1,1]),state='failed',reasons=['too_many_pages'],spans=[],tables=[]),time.time()-t
    os.makedirs(PARTS,exist_ok=True); P=[]; a=1
    while a<=n:
        f=f'{PARTS}/{s}-{kx.REV}-{a}.json'
        try: P.append(json.load(open(f,encoding='utf8'))); a=P[-1].get('upto',min(n,a+PART-1))+1; continue
        except (OSError,ValueError): pass
        calm(5); b=min(n,a+PART-1); d=ask('read',s,name,[a,b])
        if d['state']=='failed' and d['reasons'][0] in HARD and b>a: b=a; d=ask('read',s,name,[a,a]) # one hard page must not cost the whole book
        if d['state']=='failed' and d['reasons'][0] in HARD: d=dict(d,format='pdf',state='needs_review',reasons=[f"unit_{a}_{d['reasons'][0]}"],units=[dict(n=a,kind='page',label=str(a),status=d['reasons'][0])],expected_units=1); b=a
        P.append(d); b=d.get('upto',b)
        if d['state']=='failed': break
        if (a,b)!=(1,n): # a file that is read at once needs no copy of its parts
            with open(f+'.new','w',encoding='utf8') as o: json.dump(d,o,ensure_ascii=False)
            os.replace(f+'.new',f)
        a=b+1
    return kx.merge(P),time.time()-t
def drop_parts(s):
    if os.path.isdir(PARTS):
        for f in os.listdir(PARTS):
            if f.startswith(s): os.remove(f'{PARTS}/{f}')
def lang(T):
    n=lambda r: sum(map(len,re.findall(r,T))); b=n('[\u0980-\u09ff]+'); return 'bn' if b and b>=n('[A-Za-z]+') else 'xx'
def signature(cols): return hashlib.blake2b('\x1f'.join(chunker.norm(c).lower() for c in cols).encode(),digest_size=16).digest()
CLOSED="""(d.restricted OR d.deleted OR EXISTS(SELECT 1 FROM sections WHERE doc=d.id) OR EXISTS(SELECT 1 FROM grants g WHERE g.otype='d' AND g.oid=d.id AND g.effect=0 AND (g.expires IS NULL OR g.expires>unixepoch('subsec')*1000)))
    AND NOT(d.deleted AND d.doc_key LIKE '§%' AND NOT EXISTS(SELECT 1 FROM sections WHERE child=d.id))""" # the last line: a section that was put back into its document is not closed any more
def closed(c,I): return bool(I) and bool(one(c,f'SELECT 1 FROM docs d WHERE d.id IN(SELECT value FROM json_each(?)) AND {CLOSED} LIMIT 1',(json.dumps(list(I)),)))
SAME='same or nearly the same content as a restricted, denied or deleted document: restricted too'
def shut(c,did,why):
    """Restrict a document that nobody has restricted by hand, and tell the owner: problems."""
    if one(c,'SELECT restricted FROM docs WHERE id=?',(did,))[0]: return
    c.execute('UPDATE docs SET restricted=1,why=? WHERE id=?',(why,did))
def hashes(X): return {th(chunker.norm(x['t'])) for x in X if len(x['t'])>=40}
def quoted(c,far,skip):
    """Which stored texts repeat a section that has just been cut out? Returns document -> versions. Only needed when the owner isolates something."""
    hit={}
    if far:
        for v,o,t in c.execute("SELECT s.version,v.doc,s.txt FROM versions v JOIN spans s ON s.version=v.id WHERE v.state IN('active','superseded') AND length(s.txt)>=40"):
            if o not in skip and th(chunker.norm(t)) in far: hit.setdefault(o,set()).add(v)
    return hit
def accept(c,did,sha,d):
    """The owner has looked at this very file and approved its reading."""
    ok=d and d['state']=='needs_review' and d['spans'] and did and one(c,'SELECT 1 FROM approved WHERE doc=? AND sha=?',(did,sha)); return dict(d,state='ready',reasons=[]) if ok else d
def publish(c,j,d,secs):
    """Store a reading and make it the current version, all in one step. Readers see the old version or the new one, never a mixture."""
    col,path=j['collection'],j['path']; title=path.rsplit('/',1)[-1]; did=(one(c,'SELECT id FROM docs WHERE collection=? AND doc_key=?',(col,path)) or (None,))[0]
    S=c.execute('SELECT name,child,spec,seq FROM sections WHERE doc=? ORDER BY name',(did or 0,)).fetchall(); parts=[]; d=accept(c,did,j['sha'],d)
    if S and d['state']=='ready':
        try: d,parts=cut(d,S,j['sha'])
        except Unclear as e: d=dict(d,state='needs_review',reasons=[f'the isolated section {e}'])
    when=(one(c,'SELECT mtime FROM imports WHERE collection=? AND path=?',(col,path)) or (None,))[0]; D=[prepare(c,did,title,d,when)]+[prepare(c,k,f'{title} § {n}',p) for k,p,_,_,n in parts]; now=int(time.time()*1000); early=[]
    ok=False
    try:
        if sum(len(x[0])+len(x[1]) for x in D)>BIG: # a large file is written in small steps that nobody sees, so that the owner can change rights meanwhile; the last step makes it current
            if not did:
                with tx(c): did=one(c,'INSERT INTO docs(handle,collection,title,doc_key) VALUES(?,?,?,?) RETURNING id',(handle(),col,title,path))[0]
            for k,p,x in zip([did]+[p[0] for p in parts],[d]+[p[1] for p in parts],D):
                v=new_version(); early.append(v)
                with tx(c): head(c,v,k,j,p,x[0],now,'writing')
                for q,R in rows(v,p,x[0],x[1]):
                    step=25 if 'cells' in q else 2000
                    for i in range(0,len(R),step):
                        with tx(c): c.executemany(q,R[i:i+step])
                        time.sleep(.005)
                h=content_sum(c,v)
                with tx(c): c.execute('INSERT INTO sums VALUES(?,?)',(v,h))
        r=finish(c,j,d,secs,D,parts,S,did,now,iter(early)); ok=r!='again'; return r
    finally:
        if early and not ok: forget(c,early)
BIG=6000
def forget(c,V):
    for v in V:
        if one(c,'SELECT state FROM versions WHERE id=?',(v,)) not in(('writing',),('purged',)): continue # purged: the owner erased the document while it was being written
        for t in('spans','chunks','tabs','cells','pics'):
            while True:
                with tx(c): k,m={'tabs':('t',500),'cells':('t,part',25)}.get(t,('i',5000)); c.execute(f"DELETE FROM {t} WHERE (version,{k}) IN(SELECT version,{k} FROM {t} WHERE version=? LIMIT {m})",(v,)); n=c.changes()
                if n<m: break
        with tx(c): c.execute('DELETE FROM sums WHERE version=?',(v,)); c.execute("DELETE FROM versions WHERE id=? AND state='writing'",(v,))
KEYS=dict(spans='i',chunks='i',tabs='t',cells='t,part',pics='i')
def content_sum(c,v):
    """One checksum over everything that is stored for a version."""
    h=hashlib.blake2b(digest_size=16)
    for t,k in KEYS.items():
        for r in c.execute(f'SELECT * FROM {t} WHERE version=? ORDER BY {k}',(v,)): h.update(repr(r).encode('utf8','surrogatepass'))
    return h.digest()
class Unequal(Exception): pass
def mend(c,j,d):
    """A stored version is damaged. It was read again from its original: only the damaged rows are replaced, and the version keeps its number, so old citations stay valid.
    If the new reading is not exactly the old one (the reading program has changed, or a part was isolated), the current version is read anew as usual, and an older one is closed."""
    v=j['mend']; q=one(c,'SELECT v.doc,v.state,v.rev,s.h FROM versions v JOIN sums s ON s.version=v.id WHERE v.id=?',(v,))
    if not q or q[1] not in('active','superseded'): return
    doc=q[0]; d=accept(c,doc,j['sha'],d)
    try:
        if d is None or d['state']!='ready' or d['rev']!=q[2] or one(c,'SELECT 1 FROM sections WHERE doc=?1 OR child=?1',(doc,)): raise Unequal
        sp,ch=chunker.chunk(d); n=0
        with tx(c):
            for (sql,R),(t,k) in zip(rows(v,d,sp,ch),KEYS.items()):
                w=len(k.split(',')); new={}; old={x[1:1+w]:x for x in c.execute(f'SELECT * FROM {t} WHERE version=?',(v,))}
                for x in R: new.setdefault(tuple(x[1:1+w]),x)
                bad=[x for x in new if old.get(x)!=tuple(new[x])]; n+=len(bad)
                c.executemany(f"DELETE FROM {t} WHERE version=? AND ({k})=({','.join('?'*w)})",[(v,*x) for x in set(bad)|set(old)-set(new)]); c.executemany(sql,[new[x] for x in bad])
            if content_sum(c,v)!=q[3]: raise Unequal
            c.execute('UPDATE docs SET vec_ready=NULL WHERE active_version=?',(v,))
        log(f'a damaged text was repaired in its place, {n} rows')
    except Unequal:
        with tx(c):
            if q[1]=='active': c.execute("UPDATE imports SET step='found',attempts=0 WHERE size IS NOT NULL AND version IN(SELECT active_version FROM docs WHERE id=?1 OR id=(SELECT doc FROM sections WHERE child=?1))",(doc,)); log('a damaged document is read anew')
            else: c.execute("UPDATE versions SET state='sealed' WHERE id=?",(v,)); log('an old version is damaged and could not be made again: it is closed')
    drop_parts(j['sha'])
def head(c,v,did,j,d,sp,now,state):
    meta={x:d.get(x) for x in('format','reasons','flags','units','charts','expected_units','encoding','hidden_dropped')}; n=one(c,'SELECT COALESCE(MAX(n),0)+1 FROM versions WHERE doc=?',(did,))[0]
    c.execute('INSERT INTO versions(id,doc,n,sha,rev,state,meta,lang,created) VALUES(?,?,?,?,?,?,?,?,?)',(v,did,n,j['sha'],d['rev'],state,json.dumps(meta,ensure_ascii=False),lang(' '.join(x['t'] for x in sp)),now)); return n
def cells(R):
    """Rows turned into columns. s: the piece of text each row belongs to; c: what the cells say; n: their numbers, "" where the text itself is the number."""
    w=max(len(r['cells']) for r in R); C=[[r['cells'][k] if k<len(r['cells']) else None for r in R] for k in range(w)]
    H=[i for i,r in enumerate(R) if r.get('hidden')]
    return json.dumps(dict(s=[r['span'] for r in R],**({'h':H} if H else {}),c=[[x and x['raw'] for x in k] for k in C],n=[[x and (x['num'] if x['num']!=x['raw'] else '') for x in k] if any(x and x['num'] is not None for x in k) else None for k in C]),ensure_ascii=False,separators=(',',':'))
def rows(v,d,sp,ch):
    return [('INSERT INTO spans VALUES(?,?,?,?,?,?,?,?,?)',[(v,i,x['u'],x['k'],x['src'],x.get('conf'),x['t'],json.dumps(x['loc'] if x['k']!='heading' else dict(x['loc'],level=x.get('level',1)),ensure_ascii=False),bool(x.get('hidden'))) for i,x in enumerate(sp)]),
        ('INSERT INTO chunks VALUES(?,?,?,?,?,?)',[(v,i,x['a'],x['b'],x['search'],th(x['search'])) for i,x in enumerate(ch)]),
        ('INSERT INTO tabs VALUES(?,?,?,?,?)',[(v,t['id'],t['name'][:200],json.dumps(t['columns'],ensure_ascii=False),signature(t['columns'])) for t in d['tables']]),
        ('INSERT INTO cells VALUES(?,?,?,?)',[(v,t['id'],i//2000,cells(t['rows'][i:i+2000])) for t in d['tables'] for i in range(0,len(t['rows']),2000)]),
        ('INSERT OR IGNORE INTO pics VALUES(?,?,?)',[(v,x['span'],base64.b64decode(x['data'])) for x in d.get('pictures',[])])]
def finish(c,j,d,secs,D,parts,S,did,now,E):
    col,path=j['collection'],j['path']; title=path.rsplit('/',1)[-1]; new={x[0] for x in S if not x[3]}; mine={p[0] for p in parts}
    hit=quoted(c,set().union(*(set(p[3])|hashes(x[0]) for p,x in zip(parts,D[1:]) if p[4] in new)),mine|{did}) if parts and new else {} # looked up while the document is still hidden; only this program publishes, so nothing can slip in
    H=hashes(d['spans']) if one(c,'SELECT 1 FROM cuts LIMIT 1') else None # for a long table this takes seconds, in which the owner must be able to change rights
    with tx(c):
        if not one(c,'SELECT 1 FROM imports WHERE collection=? AND path=? AND sha=? AND step=?',(col,path,j['sha'],'reading')): return 'again' # the file changed or moved while it was being read
        if S!=c.execute('SELECT name,child,spec,seq FROM sections WHERE doc=? ORDER BY name',(did or 0,)).fetchall(): c.execute("UPDATE imports SET step='found' WHERE collection=? AND path=?",(col,path)); return 'again' # the owner has just isolated a section
        if not did: did=one(c,'INSERT INTO docs(handle,collection,title,doc_key) VALUES(?,?,?,?) RETURNING id',(handle(),col,title,path))[0]
        v=put(c,did,j,d,D[0],now,mine|{x[1] for x in S},bool(new),next(E,None),H)
        for (k,p,q,far,n),x in zip(parts,D[1:]):
            put(c,k,j,p,x,now,None,bool(new),next(E,None)); c.execute('UPDATE docs SET title=?,restricted=1 WHERE id=?',(f'{title} § {n}',k)); c.execute('UPDATE sections SET seq=? WHERE doc=? AND name=?',(q,did,n)); c.execute('DELETE FROM cuts WHERE child=?',(k,)); c.executemany('INSERT OR IGNORE INTO cuts VALUES(?,?)',[(h,k) for h in far])
        for (k,p,q,far,n),x in zip(parts,D[1:]): # whole documents that say nearly the same as a new section, also when none of their sentences is long enough to be recognised alone
            for o in ({o for o,_ in x[2]['twins']} if n in new and x[2] else set())-mine-{did}:
                for w,st,m in c.execute("SELECT v.id,v.state,s.mh FROM versions v JOIN sig s ON s.version=v.id WHERE v.doc=? AND v.state IN('active','superseded') AND length(s.mh)=512",(o,)).fetchall():
                    if not linker.like(m,x[2]['mh'].tobytes()): continue
                    if st=='active': shut(c,o,SAME)
                    else: c.execute("UPDATE versions SET state='sealed' WHERE id=?",(w,))
        for o,V in hit.items():
            c.executemany("UPDATE versions SET state='sealed' WHERE id=? AND state='superseded'",[(x,) for x in V])
            if one(c,'SELECT active_version FROM docs WHERE id=?',(o,))[0] in V: shut(c,o,'contains text of an isolated section: restricted too')
        note=None
        if d.get('left_out'): note=f"{d['left_out']} piece(s) that belong to no page or paragraph (such as a letterhead) were left out, because one of them could belong to the isolated section"
        c.execute('UPDATE imports SET step=?,err=?,version=?,t_read=?,done=?,attempts=0 WHERE collection=? AND path=?',('active' if d['state']=='ready' else d['state'],note or ';'.join(d['reasons'])[:300] or None,v,round(secs,3),now,col,path))
    drop_parts(j['sha']); return d['state']
def prepare(c,did,title,d,when=None):
    """Everything that can be worked out before the database is held."""
    ok=d['state']=='ready'; sp,ch=chunker.chunk(d) if d['spans'] else ([],[]); f=linker.features(title,d,d['spans'] and sp) if ok else None; f and f.update(when=when); return (sp,ch,f,*(linker.find(c,did or 0,0,f) if ok else ({},{})))
def likely(c,T,old):
    """Documents that say nearly the same, or once did, without the texts that the version before was already as near to: what was readable here before stays as the owner left it."""
    m=old and T and one(c,'SELECT mh FROM sig WHERE version=?',(old,)); return {o for o,x in T if not(m and linker.like(x,m[0]))}
def put(c,did,j,d,x,now,children,seal,early,H=None):
    """Write one version. children: the documents that hold its isolated sections. seal: older versions still contain a section and must not open any more. H: the hashes of its texts, if they are known already."""
    sp,ch,f,T,L=x; ok=d['state']=='ready'; old=one(c,'SELECT active_version FROM docs WHERE id=?',(did,))[0]; state='active' if ok else d['state']; v=early or new_version()
    if early: c.execute('UPDATE versions SET state=? WHERE id=?',(state,v)); n=one(c,'SELECT n FROM versions WHERE id=?',(v,))[0]
    else:
        n=head(c,v,did,j,d,sp,now,state)
        for q,R in rows(v,d,sp,ch): c.executemany(q,R)
        c.execute('INSERT INTO sums VALUES(?,?)',(v,content_sum(c,v)))
    if ok:
        if children is not None: # not for a section itself, which is restricted anyway
            # The same content as something that was restricted, isolated or deleted must not come back under another name.
            was="SELECT 1 FROM versions WHERE doc=? AND id<>? AND state IN('active','superseded'%s)"; never=not one(c,was%",'sealed'",(did,v)); why=None; me=closed(c,[did])
            twin={x[0] for x in c.execute('SELECT doc FROM versions WHERE sha=?1 UNION SELECT doc FROM known WHERE sha=?1',(j['sha'],))}|likely(c,f['twins'],old)
            twin-=set(children)|{did}
            if never or not one(c,was%''+' AND sha=?',(did,v,j['sha'])): # new content for this document. What was readable here before stays as the owner left it; a version that was sealed was not readable
                if closed(c,twin): why=SAME
                elif (cuts:={h for h, in c.execute('SELECT h FROM cuts')}) and not cuts.isdisjoint(hashes(d['spans']) if H is None else H): why='contains text of an isolated section: restricted too'
                if why: shut(c,did,why)
            if never and me: # closed before it could be read, for example after going back to a copy: copies that came in meanwhile are closed as well
                for o in twin:
                    if not closed(c,[o]): shut(c,o,SAME)
        if seal: c.execute("UPDATE versions SET state='sealed' WHERE doc=? AND state IN('active','superseded') AND id<>?",(did,v))
        if old: c.execute("UPDATE versions SET state='superseded' WHERE id=? AND state='active'",(old,)); c.execute('DELETE FROM ft WHERE version=?',(old,))
        linker.save(c,did,v,f,T,L); have=one(c,'SELECT NOT EXISTS(SELECT 1 FROM chunks k LEFT JOIN vecs x ON x.th=k.th AND x.model=? WHERE k.version=? AND x.th IS NULL)',(MODEL_ID,v))[0]
        c.execute('UPDATE docs SET active_version=?,vec_ready=CASE WHEN ? THEN ? ELSE NULL END WHERE id=?',(v,have,v,did))
    return v
def erase(c):
    """The owner has erased a document for good: its stored originals go too, unless another document needs the same file."""
    for s, in c.execute('SELECT sha FROM erase').fetchall():
        if not one(c,"SELECT 1 FROM imports WHERE sha=?1 AND step<>'purged' UNION ALL SELECT 1 FROM versions WHERE sha=?1 AND state<>'purged' LIMIT 1",(s,)):
            drop_parts(s)
            for x in('','.damaged'):
                if os.path.exists(original(s)+x): os.remove(original(s)+x)
        with tx(c): c.execute('DELETE FROM erase WHERE sha=?',(s,))
def repeat(c,j,why):
    with tx(c): c.execute("UPDATE imports SET step=CASE WHEN attempts>=3 THEN 'failed' ELSE 'found' END,err=?,attempts=attempts+1 WHERE collection=? AND path=? AND step='reading'",(why[:300],j['collection'],j['path']))
def repair(c,turn):
    """Every hour one part in 24 of all stored originals and texts is compared with its checksum, so everything is looked at once a day. Returns the versions that must be read again."""
    bad=0; O=[r[0] for r in c.execute("SELECT DISTINCT sha FROM imports WHERE sha IS NOT NULL AND step<>'purged'") if int(r[0][:4],16)%24==turn]
    for s in O:
        if not intact(s): bad+=1; fetch_again(c,s)
    n=0; again=[]
    for v,s,h,k,t in c.execute("SELECT v.id,v.sha,s.h,d.doc_key,v.state FROM versions v JOIN sums s ON s.version=v.id JOIN docs d ON d.id=v.doc WHERE v.state IN('active','superseded') AND v.doc%24=? AND NOT d.deleted ORDER BY v.state",(turn,)).fetchall():
        n+=1; signal.alarm(900)
        if content_sum(c,v)!=h: log('a stored text is damaged and is read again'); again.append(dict(mend=v,sha=s,path=k,prio=1,attempts=0))
    note(c,'repair_texts',originals=len(O),texts=n,repaired=bad+len(again)); return again
def main(once=False):
    lock=open(DATA+'/importer.lock','w')
    try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError: log('another importer is running already'); return 3
    signal.signal(signal.SIGTERM,lambda *a: sys.exit(0)); c=connect()
    with tx(c): c.execute("UPDATE imports SET step=CASE WHEN attempts>=12 THEN 'failed' ELSE 'found' END,err=CASE WHEN attempts>=12 THEN 'the system stopped each time this file was read' ELSE err END,attempts=attempts+1 WHERE step='reading'") # a power cut is not the fault of a file
    forget(c,[x[0] for x in c.execute("SELECT id FROM versions v WHERE state='writing' OR state='purged' AND("+' OR '.join(f'EXISTS(SELECT 1 FROM {t} WHERE version=v.id)' for t in KEYS)+')')]) # large files that were being written when the system stopped
    ex=ThreadPoolExecutor(WORKERS); busy={}; long=set(); looked=time.time()-HOUR+60; turn=random.randrange(24); full=False; mends=[]; log('importer ready')
    while True:
        signal.alarm(900) # a main loop that stops for 15 minutes is ended by the system and started again by Docker
        moved=False
        room=shutil.disk_usage(DATA).free>1<<30
        if room==full: full=not room; note(c,'disk_full',waiting=full); log('the disk is almost full: imports wait' if full else 'there is room again')
        if not busy and one(c,'SELECT 1 FROM erase LIMIT 1'): erase(c)
        if time.time()-looked>HOUR and not busy and not mends: looked=time.time(); turn=(turn+1)%24; mends=repair(c,turn)
        if mends and not busy: j=mends.pop(); busy['mend',j['mend']]=(j,ex.submit(read,j)); moved=True
        if len(busy)<WORKERS+1 and room:
            # small and simple files first; at most all but one reader work on long files, so a new note never waits for a scanned book
            q="SELECT collection,path,sha,size,prio,attempts FROM imports WHERE step='found' AND (prio<1 OR ?) ORDER BY attempts>=3,prio,size LIMIT ?"; R=c.execute(q,(len(long)<max(1,WORKERS-1),WORKERS+1-len(busy))).fetchall()
            for r in R:
                j=dict(zip(('collection','path','sha','size','prio','attempts'),r)); k=(j['collection'],j['path'])
                if j['attempts']>=3 and busy or any(x['attempts']>=3 for x,_ in busy.values()): break # a file that was interrupted several times is read alone: if it brings the system down, no other file is blamed
                if k in busy or j['prio']>0 and len(long)>=max(1,WORKERS-1): continue
                with tx(c): c.execute("UPDATE imports SET step='reading' WHERE collection=? AND path=?",k)
                busy[k]=(j,ex.submit(read,j)); moved=True
                if j['prio']>0: long.add(k)
        for k,(j,f) in list(busy.items()):
            if not f.done(): continue
            del busy[k]; long.discard(k); moved=True
            if 'mend' in j:
                try: mend(c,j,f.result()[0])
                except Damaged: fetch_again(c,j['sha'])
                except reader.Gone: pass # tomorrow again
                except Exception: traceback.print_exc()
                continue
            try: d,secs=f.result(); r=publish(c,j,d,secs)
            except Damaged: fetch_again(c,j['sha'])
            except reader.Gone: repeat(c,j,'the reading service did not answer')
            except Exception as e: traceback.print_exc(); repeat(c,j,f'{type(e).__name__}: {e}')
        if once and not busy and not one(c,"SELECT 1 FROM imports WHERE step='found' LIMIT 1"): return 0
        if not moved: time.sleep(.02 if busy else .5)
if __name__=='__main__': sys.exit(main('--once' in sys.argv))
