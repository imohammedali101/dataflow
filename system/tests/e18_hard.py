"""E18: full disk, frozen reader, damaged model files. Runs alone inside the kg-core image, with its data in memory (see e18_hard.sh). args: output file"""
import os, sys, subprocess, time, json, threading, signal, shutil, glob
sys.path.insert(0,'/app'); D='/data'; os.environ.update(KG_DATA=D,ORIGINALS=D+'/originals',READER_SOCK='/tmp/reader.sock',READER_WALL='6',REPAIR_EVERY='99999')
from store import *
C=[]; T0=time.time()
def ok(n,v,i=None): C.append([n,bool(v),i]); print('ok  ' if v else 'FAIL',n,i if i is not None else '',f'{time.time()-T0:.0f}s',flush=True)
py=lambda *a,**k: subprocess.Popen([sys.executable,*a],cwd='/app',stdout=open('/tmp/log','ab'),stderr=subprocess.STDOUT,**k)
c=connect(); c.execute("INSERT INTO collections(name) VALUES('hard')"); n=lambda q,*a: c.execute(q,a).fetchone()[0]
F='/tmp/files'; os.makedirs(F); src=[p for p in sorted(glob.glob('/store/bulk1000/record_*')) if p.endswith(('.docx','.md','.json','.pptx','.html'))][:150]; [shutil.copy(p,F) for p in src]; [os.utime(p,(time.time()-99,)*2) for p in glob.glob(F+'/*')]
r=py('reader.py'); time.sleep(4)
def fill(leave):
    free=shutil.disk_usage(D).free
    with open(D+'/filler','ab') as f:
        try:
            while free>leave: f.write(bytes(min(1<<20,free-leave))); f.flush(); free=shutil.disk_usage(D).free
        except OSError: pass
# 1 almost full before the import: nothing is read, nothing fails
s=subprocess.run([sys.executable,'scan.py',F,'hard','D:/hard'],cwd='/app',capture_output=True,text=True,env={**os.environ,'MIN_FREE':'1000'}); print(s.stdout[-200:],s.stderr[-300:]); fill(500<<20)
i=py('importer.py'); time.sleep(8); ok('almost full: files wait and none fails',n("SELECT COUNT(*) FROM imports WHERE step='found'")==150,c.execute("SELECT step,COUNT(*) FROM imports GROUP BY 1").fetchall())
# 2 completely full in the middle of the work, several times
os.remove(D+'/filler'); stop=False; full=0
def importer(): # as Docker does: started again whenever it ends
    global i
    while not stop:
        if i.poll() is not None: i=py('importer.py')
        time.sleep(.3)
t=threading.Thread(target=importer); t.start()
for _ in range(4): time.sleep(1.2); fill(0); full+=shutil.disk_usage(D).free<1<<20; time.sleep(2.5); os.remove(D+'/filler')
for _ in range(120):
    if not n("SELECT COUNT(*) FROM imports WHERE step IN('found','reading')"): break
    time.sleep(1)
ok('completely full in the middle: afterwards every file is active',n("SELECT COUNT(*) FROM imports WHERE step='active'")==150,f'full {full} times, '+str(c.execute("SELECT step,err,COUNT(*) FROM imports GROUP BY 1,2").fetchall())); ok('the database is sound',n('PRAGMA integrity_check')=='ok'); ok('no half versions',n("SELECT COUNT(*) FROM docs WHERE active_version IS NULL OR NOT EXISTS(SELECT 1 FROM chunks WHERE version=active_version)")==0)
# 3 a reader that stops moving, while other files wait
src=sorted(glob.glob('/store/bulk1000/record_*.pdf'))[:60]; F2='/tmp/more'; os.makedirs(F2); [shutil.copy(p,F2) for p in src]; [os.utime(p,(time.time()-99,)*2) for p in glob.glob(F2+'/*')]
subprocess.run([sys.executable,'scan.py',F2,'hard','D:/more'],cwd='/app',env={**os.environ,'MIN_FREE':'1000'},capture_output=True); froze=0; end=time.time()+60
while froze<2 and time.time()<end:
    for p in glob.glob('/proc/[0-9]*/stat'):
        try: x=open(p).read().rsplit(')',1)[1].split(); pid=int(p.split('/')[2])
        except OSError: continue
        if int(x[1])==r.pid and froze<2 and x[0]=='R':
            try: os.kill(pid,signal.SIGSTOP); froze+=1
            except ProcessLookupError: pass
    time.sleep(.005)
for _ in range(200):
    if not n("SELECT COUNT(*) FROM imports WHERE step IN('found','reading')"): break
    time.sleep(1)
bad=c.execute("SELECT err,COUNT(*) FROM imports WHERE path LIKE 'D:/more/%' AND step='failed' GROUP BY 1").fetchall(); good=n("SELECT COUNT(*) FROM imports WHERE path LIKE 'D:/more/%' AND step IN('active','needs_review')"); ok('frozen readers are ended, the other files go on',froze==2 and good>=58 and all(e=='time_limit' for e,_ in bad),f'froze {froze}, read {good} of {len(src)}, {bad}')
stop=True; t.join(); i.terminate(); r.terminate()
# 4 damaged models
def brain(change,port):
    M=f'/tmp/m{port}'; os.makedirs(M); [os.symlink('/models/'+d,M+'/'+d) for d in os.listdir('/models')]; change(M); p=py('brain.py',env={**os.environ,'TRANSLATORS':M,'EMBED_MODEL':M+'/e5-small/model_int8.onnx','BRAIN_PORT':str(port)}); import urllib.request
    for _ in range(40):
        time.sleep(1)
        if p.poll() is not None: return 'ended'
        try: return json.loads(urllib.request.urlopen(f'http://127.0.0.1:{port}/',timeout=3).read()),p.kill()
        except OSError: pass
    p.kill(); return 'silent'
def half(M,d,f):
    os.unlink(f'{M}/{d}'); os.makedirs(f'{M}/{d}'); [os.symlink(f'/models/{d}/{x}',f'{M}/{d}/{x}') for x in os.listdir('/models/'+d) if x!=f]; b=open(f'/models/{d}/{f}','rb').read(3<<20); open(f'{M}/{d}/{f}','wb').write(b)
x=brain(lambda M: half(M,'indic-bn-en','model.bin'),9101); ok('a damaged translator: the other one and search by meaning go on',x[0]==dict(ok=True,translators=['en']),x); x=brain(lambda M: half(M,'e5-small','model_int8.onnx'),9102); ok('a damaged question model: the program ends and says so, it does not give wrong vectors',x=='ended',x)
json.dump(dict(checks=C),open(sys.argv[1],'w'),indent=1); print('failed',sum(not a[1] for a in C),'of',len(C))
