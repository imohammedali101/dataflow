"""Takes files into the system: copies each one, checks the copy and puts it on the job list. Originals are only read, never changed.
usage: scan.py FOLDER COLLECTION NAME_OF_FOLDER   (the name is the folder's address on the owner's computer; it keeps equal file names apart)"""
import hashlib, os, re, shutil, stat as st, sys, time
from store import *
SKIP=re.compile(r'^(~\$|\.~|\.)|\.(tmp|part|partial|crdownload|download|lnk|ini|db-wal|db-shm)$|^(thumbs\.db|desktop\.ini|[0-9a-f]{64}(\.damaged)?)$',re.I) # the last: stored originals in a backup of this system
MIN_FREE=int(os.environ.get('MIN_FREE',str(5<<30))); MAX=200<<20
class NotAFile(Exception): pass
def stat(p):
    """Only real files. A link could point at something the owner never meant to share."""
    s=os.lstat(p)
    if not st.S_ISREG(s.st_mode): raise NotAFile
    return s.st_size,s.st_mtime_ns//1000000
def take(p):
    """Copy and hash in one pass. If the file changes meanwhile, it is taken later."""
    a=stat(p); h=hashlib.sha256(); os.makedirs(ORIG+'/new',exist_ok=True); t=f'{ORIG}/new/{os.getpid()}'
    if a[0]>MAX: return None,a,'too_large'
    if shutil.disk_usage(ORIG).free<a[0]+MIN_FREE: raise OSError(28,'disk almost full')
    try:
        with open(os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as i,open(t,'wb') as o:
            while b:=i.read(1<<20): h.update(b); o.write(b)
            o.flush(); os.fsync(o.fileno())
        if stat(p)!=a or os.path.getsize(t)!=a[0]: return None,a,'changing'
        s=h.hexdigest(); q=original(s); os.makedirs(os.path.dirname(q),exist_ok=True)
        if not os.path.exists(q): os.chmod(t,0o444); os.replace(t,q); d=os.open(os.path.dirname(q),os.O_RDONLY); os.fsync(d); os.close(d)
        return s,a,None
    finally:
        if os.path.exists(t): os.remove(t)
KIND={**dict.fromkeys(('txt','md','csv','tsv','json','html','htm','docx','pptx','xlsx','xlsm','xls'),0),'pdf':1}
def scan(c,folder,collection,name,log=print,settle=2.0):
    """Returns counts. A file seen before with the same size and time is not opened again."""
    col=one(c,'SELECT id FROM collections WHERE name=?',(collection,))
    if not col: raise SystemExit(f'unknown collection: {collection}')
    col=col[0]; now=int(time.time()*1000); n=dict(files=0,new=0,changed=0,same=0,moved=0,waiting=0,ignored=0,missing=0); errs=[]; name=name.replace('\\','/').rstrip('/'); there=set() # nothing is written for a file that has not changed
    def bad(e): errs.append(e)
    for dp,ds,fs in os.walk(folder,onerror=bad):
        ds.sort()
        if 'manifest.json' in fs and 'kg.db' in fs: ds.clear(); log('left out, a backup of this system:',dp); continue
        for f in sorted(fs):
            if SKIP.search(f): n['ignored']+=1; continue
            p=os.path.join(dp,f); key=name+'/'+os.path.relpath(p,folder).replace('\\','/'); n['files']+=1
            try: key.encode('utf8')
            except UnicodeEncodeError: key=key.encode('utf8','replace').decode()
            there.add(key)
            r=one(c,'SELECT sha,size,mtime,gone,step FROM imports WHERE collection=? AND path=?',(col,key)); why=None; s=None
            if r and r[4]=='purged': n['same']+=1; continue # erased for good
            try:
                a=stat(p)
                if r and r[0] and (r[1],r[2])==a and not r[3]: n['same']+=1; continue
                if 0<=time.time()*1000-a[1]<settle*1000: time.sleep(settle) # just written: let the writer finish
                s,a,why=take(p)
            except NotAFile: n['files']-=1; n['ignored']+=1; there.discard(key); continue
            except OSError as e:
                if e.errno==40: n['ignored']+=1; continue
                if e.errno==28: log('Stopped: the disk is almost full. Nothing is lost; run it again when there is room.'); return dict(n,stopped='disk')
                a=(None,None); why='in_use' if e.errno in(13,16,26) else f'cannot_read_{e.errno}'
            if not s and r and one(c,'SELECT err=? FROM imports WHERE collection=? AND path=?',(why,col,key))[0]: n['waiting']+=1; continue
            with tx(c):
                if not s:
                    n['waiting']+=1; step='failed' if why=='too_large' else 'waiting'
                    if r: c.execute("UPDATE imports SET err=?,seen=?,step=CASE WHEN sha IS NULL THEN ? ELSE step END WHERE collection=? AND path=?",(why,now,step,col,key)) # an older reading stays valid until the new one is possible
                    else: c.execute("INSERT INTO imports(collection,path,root,step,err,seen,found) VALUES(?,?,?,?,?,?,?)",(col,key,name,step,why,now,now))
                    continue
                if r and r[0]==s: n['same']+=1; c.execute("UPDATE imports SET step=CASE WHEN size IS NULL AND step='failed' THEN 'found' ELSE step END,attempts=CASE WHEN size IS NULL THEN 0 ELSE attempts END,err=CASE WHEN size IS NULL THEN NULL ELSE err END,size=?,mtime=?,seen=?,gone=0 WHERE collection=? AND path=?",(*a,now,col,key)); continue
                if not r:
                    # the same content under a new name, and the old name is gone: the file was moved. It stays the same document, with its rights, history and links.
                    old=[x[0] for x in c.execute("SELECT i.path FROM imports i WHERE i.collection=? AND i.sha=? AND i.root=?",(col,s,name)) if not os.path.exists(os.path.join(folder,x[0][len(name)+1:]))]
                    if len(old)==1 and not one(c,'SELECT 1 FROM docs WHERE collection=? AND doc_key=?',(col,key)):
                        c.execute("UPDATE imports SET step=CASE step WHEN 'reading' THEN 'found' ELSE step END,path=?,size=?,mtime=?,seen=? WHERE collection=? AND path=?",(key,*a,now,col,old[0])); c.execute('UPDATE docs SET doc_key=?,title=? WHERE collection=? AND doc_key=?',(key,f,col,old[0])); c.execute("UPDATE docs SET title=?||' § '||(SELECT name FROM sections WHERE child=docs.id) WHERE id IN(SELECT child FROM sections WHERE doc=(SELECT id FROM docs WHERE collection=? AND doc_key=?))",(f,col,key)); n['moved']+=1; continue
                n['changed' if r else 'new']+=1; ext=os.path.splitext(f)[1].lower().lstrip('.')
                c.execute("INSERT INTO imports(collection,path,root,sha,size,mtime,step,prio,seen,found) VALUES(?,?,?,?,?,?,'found',?,?,?) ON CONFLICT(collection,path) DO UPDATE SET sha=excluded.sha,size=excluded.size,mtime=excluded.mtime,step='found',err=NULL,attempts=0,gone=0,prio=excluded.prio,seen=excluded.seen,found=excluded.found",(col,key,name,s,*a,KIND.get(ext,2),now,now))
    if errs: log(f'{len(errs)} folder(s) could not be opened:',errs[0])
    elif n['files']: # only after a complete look: an unplugged disk must not make every document look deleted
        lost=[(col,p) for p, in c.execute('SELECT path FROM imports WHERE root=? AND collection=? AND NOT gone',(name,col)) if p not in there]; n['missing']=len(lost)
        if lost:
            with tx(c): c.executemany('UPDATE imports SET gone=1 WHERE collection=? AND path=?',lost)
    return n
if __name__=='__main__':
    c=connect(); r=scan(c,sys.argv[1],sys.argv[2],sys.argv[3]); print('; '.join(f'{k}: {v}' for k,v in r.items() if v)); sys.exit(1 if r.get('stopped') else 0)
