"""The one database file, shared with the gateway. apsw brings a current SQLite: versions before 3.51.3 can damage a file when two programs write."""
import os, sys, time, base64, secrets, hashlib, zlib, apsw
DATA=os.environ.get('KG_DATA','/data'); ORIG=os.environ.get('ORIGINALS',DATA+'/originals'); MODEL_ID=1
assert tuple(map(int,apsw.sqlite_lib_version().split('.')))>=(3,51,3)
def connect(path=None):
    c=apsw.Connection(path or DATA+'/kg.db'); c.set_busy_timeout(15000)
    for p in('journal_mode=WAL','synchronous=FULL','cache_size=-16000','mmap_size=268435456'): c.execute('PRAGMA '+p).fetchall()
    if not path:
        f=os.environ.get('KG_SCHEMA','/app/schema.sql'); b=open(f,'rb').read(); k=zlib.crc32(b)&0x7fffffff
        if c.execute('PRAGMA user_version').fetchone()[0]!=k: c.execute(b.decode()); c.execute(f'PRAGMA user_version={k}') # only when something is new: this needs the right to write
    return trace(c)
def trace(c):
    """For tests: which statements walk through a whole table? Prints the statement, never its values."""
    lim=int(os.environ.get('TRACE_SCANS') or 0); S={}
    def f(d):
        n=d['stmt_status']['SQLITE_STMTSTATUS_FULLSCAN_STEP']+d['stmt_status']['SQLITE_STMTSTATUS_AUTOINDEX']; q=' '.join(d['sql'].split())
        if n>=lim: a=S.setdefault(q,[0,0,0]); a[0]+=1; a[1]+=n; a[2]+=d['nanoseconds']/1e6; a[0] in(1,10,100,1000,10000) and print('SCAN',a[0],'x',a[1],'steps',round(a[2]),'ms |',q[:400],flush=True)
    if lim: c.trace_v2(apsw.SQLITE_TRACE_PROFILE,f)
    return c
class tx:
    """All or nothing. The right to write is taken at the start, so nothing read inside can be out of date."""
    def __init__(s,c): s.c=c
    def __enter__(s): a=time.time(); s.c.execute('BEGIN IMMEDIATE'); s.t=time.time(); s.w=s.t-a; return s.c
    def __exit__(s,t,v,b):
        a=time.time(); s.c.execute('ROLLBACK' if t else 'COMMIT'); e=time.time()
        if e-s.t>1 or s.w>2: f=sys._getframe(1); print(time.strftime('%H:%M:%S'),f'the database was busy: waited {s.w:.1f} s, held {e-s.t:.1f} s, of which storing {e-a:.1f} s, in {f.f_code.co_name} line {f.f_lineno}',flush=True)
def one(c,q,a=()):
    r=c.execute(q,a).fetchone(); return r
def note(c,k,**o):
    """A short report for the owner, shown by: status."""
    import json,time
    with tx(c): c.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(k,json.dumps(dict(o,at=int(time.time()*1000)),ensure_ascii=False)))
def handle(): return base64.b32encode(secrets.token_bytes(16)).decode().rstrip('=').lower()
def new_version(): return secrets.randbits(62)|1
def th(t): return hashlib.blake2b(t.encode('utf8','replace'),digest_size=16).digest()
def seal(v):
    """A stored vector carries its own checksum, so that damage on the disk can never pass as a meaning."""
    return v+zlib.crc32(v).to_bytes(4,'little')
def unseal(b): return b[:-4] if len(b)==388 and zlib.crc32(b[:-4]).to_bytes(4,'little')==b[-4:] else None
def original(s): return f'{ORIG}/{s[:2]}/{s}'
