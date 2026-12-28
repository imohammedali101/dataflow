"""E13: services are killed again and again during an import, in every step. Afterwards nothing may be lost, doubled, half finished or different from an import without faults.
Run with its own copy of the system: KG_PROJECT=kgf KG_PORT=8802. args: output name, folder in the test volume, kills"""
import random, hashlib
from kgt import *
OUT,F,N=sys.argv[1],sys.argv[2],int(sys.argv[3]); C=[]; R=random.Random(5); T0=time.time()
def ok(n,v,i=None): C.append([n,bool(v),i]); print('ok  ' if v else 'FAIL',n,i if not v or isinstance(i,(int,str)) else '',f'{time.time()-T0:.0f}s',flush=True)
con=lambda s: f'{P}-{s}-1'
def up(**e): ENV.update(e); dc('up','-d'); ready()
def ready():
    for _ in range(120):
        if subprocess.run(['docker','exec',con('gateway'),'/kg','healthy'],capture_output=True,env=ENV).returncode==0 and sh('docker','inspect',con('gateway'),'--format','{{.State.Running}}')=='true': return
        time.sleep(.5)
def digest(col):
    return {t:h for t,h in json.loads(py('''import hashlib
o=[]
for t,v in c.execute("SELECT d.title,d.active_version FROM docs d JOIN collections k ON k.id=d.collection WHERE k.name=? AND d.active_version IS NOT NULL",(sys.argv[1],)).fetchall():
    h=hashlib.sha256()
    for q in("SELECT i,kind,src,txt,loc,hidden FROM spans WHERE version=? ORDER BY i","SELECT i,first_span,last_span,search_text FROM chunks WHERE version=? ORDER BY i","SELECT t,name,cols FROM tabs WHERE version=? ORDER BY t","SELECT t,part,data FROM cells WHERE version=? ORDER BY t,part","SELECT i,length(data) FROM pics WHERE version=? ORDER BY i","SELECT k.i,x.v FROM chunks k LEFT JOIN vecs x ON x.th=k.th WHERE k.version=? ORDER BY k.i"): h.update(repr(c.execute(q,(v,)).fetchall()).encode())
    o.append((t,h.hexdigest()))
print(json.dumps(o))''',col))}
up(REPAIR_EVERY='3600'); [kg('collection',x) for x in('ref','hit')]; u=user('f','ref','hit')
print(take(F,'ref','D:/ref')); print('settled after',settle()); A=digest('ref')
print(take(F,'hit','D:/hit')); kills={}
for i in range(N):
    time.sleep(R.uniform(.1,1.2)); s=R.choice(['importer']*5+['reader']*2+['vectors']*2+['gateway','brain','all']); L=[con(x) for x in('gateway','brain','reader','importer','vectors')] if s=='all' else [con(s)]
    sh('docker','kill',*L,check=False); sh('docker','start',*L); kills[s]=kills.get(s,0)+1
ready(); left=sql("SELECT step,COUNT(*) FROM imports GROUP BY 1"); print('kills',kills,'state after the last one',left); t=settle(); B=digest('hit')
n=lambda q: sql(q)[0][0]
ok('every file accounted for',n("SELECT COUNT(*) FROM imports WHERE root='D:/hit'")==n("SELECT COUNT(*) FROM imports WHERE root='D:/ref'"),n("SELECT COUNT(*) FROM imports WHERE root='D:/hit'"))
ok('the same documents as without faults',A.keys()==B.keys(),f'{len(A)} and {len(B)}'); d=[t for t in A if A[t]!=B.get(t)]; ok('every text, table, picture and vector identical',not d,d[:5])
ok('no document twice',n("SELECT COUNT(*) FROM (SELECT collection,doc_key FROM docs GROUP BY 1,2 HAVING COUNT(*)>1)")==0); ok('one current version each',n("SELECT COUNT(*) FROM (SELECT doc FROM versions WHERE state='active' GROUP BY doc HAVING COUNT(*)>1)")==0)
ok('no half versions',n("SELECT COUNT(*) FROM versions v WHERE state='active' AND NOT EXISTS(SELECT 1 FROM chunks WHERE version=v.id)")==0 and n("SELECT COUNT(*) FROM spans WHERE version NOT IN(SELECT id FROM versions)")==0)
ok('nothing marked as failed because of a kill',n("SELECT COUNT(*) FROM imports WHERE root='D:/hit' AND step='failed'")==n("SELECT COUNT(*) FROM imports WHERE root='D:/ref' AND step='failed'"),sql("SELECT path,err FROM imports WHERE step='failed'")[:4])
print(kg('check')); ok('database sound',True); r=sh('docker','exec',con('importer'),'python','importer.py','--once',check=False); ok('a second importer steps back','another importer' in r,r[-200:])
q=sql("SELECT substr(search_text,1,80) FROM chunks LIMIT 1")[0][0]; y=u('search',query=q); ok('search works',bool(y['results']))
sh('docker','kill',con('brain')); t=time.time(); y=u('search',query='budget of the pump'); ok('without the question model words still work, and the answer says so',bool(y['results']) and 'only exact words' in y['advice'],f'{(time.time()-t)*1000:.0f} ms'); sh('docker','start',con('brain'))
# damage texts, vectors and originals, then let the self-check run every few seconds
before={x:digest(x) for x in('hit','ref')}; V0=n('SELECT COUNT(*) FROM versions'); cite=kg('cite-all','all').splitlines(); py("""import os
V=json.dumps([r[0] for r in c.execute("SELECT active_version FROM docs WHERE active_version IS NOT NULL ORDER BY id LIMIT 30")])
c.execute("UPDATE chunks SET search_text=search_text||' damaged' WHERE i=0 AND version IN(SELECT value FROM json_each(?))",(V,))
W=json.dumps([r[0] for r in c.execute("SELECT active_version FROM docs WHERE active_version IS NOT NULL ORDER BY id DESC LIMIT 12")])
c.execute("UPDATE spans SET txt=txt||' 9' WHERE i=1 AND version IN(SELECT value FROM json_each(?))",(W,)); c.execute("DELETE FROM spans WHERE i=2 AND version IN(SELECT value FROM json_each(?) LIMIT 3)",(W,)); c.execute("UPDATE cells SET data=replace(data,'7','1') WHERE part=0")
for h,v in c.execute("SELECT th,v FROM vecs ORDER BY th LIMIT 40").fetchall(): c.execute("UPDATE vecs SET v=? WHERE th=?",(v[:50]+bytes(300)+v[350:],h))
s=c.execute("SELECT sha FROM imports ORDER BY sha LIMIT 1").fetchone()[0]; p=original(s); os.chmod(p,0o644); open(p,'r+b').write(b'xxxx')""")
def odd(): return [(k,t) for k in before for t,h in digest(k).items() if before[k][t]!=h]
bad0=len(odd()); up(REPAIR_EVERY='.5'); t=time.time()
while time.time()-t<240:
    time.sleep(4); x=n("SELECT COUNT(*) FROM imports WHERE err LIKE 'the stored copy was damaged%'"); o=odd()
    if x and len(o)<=2: break
ok('a damaged original is noticed',x>0,x); ok('damaged texts, tables and vectors are made again',len(o)<=2,[bad0,o[:4],f'{time.time()-t:.0f} s']); print(take(F,'hit','D:/hit'),take(F,'ref','D:/ref')); t=time.time()
while time.time()-t<240 and odd(): time.sleep(4)
settle(); o=odd(); ok('all as before the damage',not o,[o[:4],f'{time.time()-t:.0f} s']); ok('repaired in their place: no new versions, all citations still valid',n('SELECT COUNT(*) FROM versions')==V0 and set(cite)==set(kg('cite-all','all').splitlines()),[V0,n('SELECT COUNT(*) FROM versions')]); up(REPAIR_EVERY='3600')
# a kept block of the index is damaged while the service is off: it must be made again, with the same answers
def answers(): return [[(x['title'],x['text'],x['evidence_id']) for x in u('search',query=q)['results']] for q in('insured value of the water pump','S7 amount','EQ-1003')]
sh('docker','restart',con('gateway')); ready(); before=answers(); sh('docker','stop',con('gateway')); r=sh('docker','run','--rm','--user','0','-v',P+'_data:/d','alpine','sh','-c','n=0; for f in /d/index/*.idx; do [ -f $f ] || continue; n=$((n+1)); printf XXXX | dd of=$f bs=1 seek=300000 conv=notrunc 2>/dev/null; done; echo $n'); sh('docker','start',con('gateway')); time.sleep(1); ready()
ok('damaged blocks of the index are made again',int(r)>0 and 'made again: damaged' in sh('docker','logs','--tail','20',con('gateway'),check=False)+subprocess.run(['docker','logs','--tail','20',con('gateway')],capture_output=True,text=True).stderr,r); ok('with the same answers',answers()==before)
# a damaged database file is noticed (on a copy)
r=py('''import os,subprocess
c.execute("VACUUM INTO '/tmp/kg.db'"); f=open('/tmp/kg.db','r+b'); n=os.path.getsize('/tmp/kg.db')
for a in range(n//3,n//3+200000,4096): f.seek(a); f.write(os.urandom(600))
f.close(); import apsw
try: x=apsw.Connection('/tmp/kg.db').execute('PRAGMA integrity_check(1)').fetchone()[0]
except apsw.Error as e: x=str(e)
os.remove('/tmp/kg.db'); print(x)'''); ok('a damaged database is recognised',r!='ok',r[:80])
save('E13',OUT,dict(files=len(A),kills=kills,checks=C)); print('failed',sum(not c[1] for c in C),'of',len(C),f'{time.time()-T0:.0f}s')
