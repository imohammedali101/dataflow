"""Copies stored originals for a backup (out) or back (in). Files are named by their checksum, so a copy is made once and can always be verified."""
import hashlib, json, os, sys
A,B='/originals','/to/originals'; way=sys.argv[1]; src,dst=(A,B) if way=='out' else (B,A)
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        while b:=f.read(1<<20): h.update(b)
    return h.hexdigest()
n=bad=size=0; only=None
if way=='in' and len(sys.argv)>2: # going back: what was erased for good before the copy was made stays erased, although an older copy in the same folder still needs it
    import apsw
    c=apsw.Connection(f'file:{sys.argv.pop()}/kg.db?immutable=1',flags=apsw.SQLITE_OPEN_READONLY|apsw.SQLITE_OPEN_URI); only={r[0] for r in c.execute("SELECT sha FROM versions WHERE state<>'purged' UNION SELECT sha FROM imports WHERE sha IS NOT NULL AND step<>'purged'")}
for d,_,fs in os.walk(src):
    for f in fs:
        if len(f)!=64 or only is not None and f not in only: continue
        q=f'{dst}/{f[:2]}/{f}'
        # The copy that is already there is read and compared too: a damaged one of the same size would otherwise be found on the day it is needed.
        # The second pass (with a database copy) follows directly after the first, so there the size is enough.
        if os.path.exists(q) and os.path.getsize(q)==os.path.getsize(f'{d}/{f}') and (len(sys.argv)>2 or sha(q)==f): continue
        os.makedirs(os.path.dirname(q),exist_ok=True); h=hashlib.sha256()
        with open(f'{d}/{f}','rb') as i,open(q+'.part','wb') as o:
            while b:=i.read(1<<20): h.update(b); o.write(b)
            o.flush(); os.fsync(o.fileno())
        if h.hexdigest()!=f: os.remove(q+'.part'); bad+=1; continue
        os.replace(q+'.part',q); n+=1; size+=os.path.getsize(q)
if len(sys.argv)>2: # is every file that this copy of the database mentions really there?
    import apsw
    c=apsw.Connection(f'file:{sys.argv[2]}/kg.db?immutable=1',flags=apsw.SQLITE_OPEN_READONLY|apsw.SQLITE_OPEN_URI); W=[r[0] for r in c.execute("SELECT DISTINCT sha FROM versions WHERE state<>'purged'")]; miss=[s for s in W if not os.path.exists(f'{B}/{s[:2]}/{s}')]
    print(f'{len(W)-len(miss)} of {len(W)} originals are in the copy'); sys.exit(1 if miss else 0)
print(f'originals: {n} copied, {size>>20} MB'+(f', {bad} damaged and left out' if bad else '')); sys.exit(3 if bad and way=='in' else 0)
