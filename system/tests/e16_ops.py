"""E16: the owner's commands on a clean installation: setup, a watched folder with an awkward name, rights, connect, backup, restore, doctor, update, rollback. args: output name"""
import shutil, tempfile, subprocess
os_=__import__('os'); os_.environ.update(KG_PROJECT='kgo',KG_PORT='8804')
from kgt import *
D=tempfile.mkdtemp(prefix='kg ops '); F=D+"\\My files & it's $x ভাষা"; B=D+'\\copies'; S=D+'\\state'; os.makedirs(F); os.makedirs(S); C=[]; T0=time.time()
E={**os.environ,'KG_PROJECT':'kgo','KG_PORT':'8804','KG_TAG':'dev','KG_STATE':S}; E.pop('MSYS_NO_PATHCONV',None)
def ok(n,v,i=None): C.append([n,bool(v),i]); print('ok  ' if v else 'FAIL',n,i if i is not None and (not v or isinstance(i,(int,str))) else '',f'{time.time()-T0:.0f}s',flush=True)
def k(*a,e=E): r=subprocess.run('cmd /s /c "'+subprocess.list2cmdline([HERE+'\\kg.cmd',*a])+'"',capture_output=True,env=e); o=(r.stdout+r.stderr).decode('utf8','replace'); k.code=r.returncode; return o
def w(n,t): open(F+'\\'+n,'w',encoding='utf8').write(t); os.utime(F+'\\'+n,(time.time()-60,)*2)
def until(f,s=150):
    t=time.time()
    while time.time()-t<s:
        if f(): return round(time.time()-t,1)
        time.sleep(1)
w('pump.txt','The pump at the river station was repaired for 48,200 taka on 2026-03-14.'); w('বেতন.txt','কর্মচারীদের মাসিক বেতন ৩২,৫০০ টাকা।'); w('plan.md','# Plan\n\nThe secret plan mentions wisteria.')
o=k('setup'); ok('setup',k.code==0 and 'Ready' in o,o[-600:]); o=k('add',F,'office'); ok('add a folder',k.code==0,o[-600:]); o=k('add',F+'\\..','office'); ok('an overlapping folder is refused',k.code!=0 and 'overlaps' in o,o[-300:])
t=until(lambda: sql("SELECT COUNT(*) FROM docs WHERE vec_ready IS NOT NULL")[0][0]==3); ok('files found by the watcher',t,f'after {t} s'); o=k('user','amina'); u=MCP(o.split()[-1]); ok('a new user sees nothing',u('list_documents')['total']==0); k('allow','amina','office'); ok('after the right was given',u('list_documents')['total']==3)
r=u('search',query='What did the pump repair cost?'); ok('search',any('48,200' in x['text'] for x in r['results']),str(r)[:300]); r=u('search',query='monthly salary of employees'); ok('Bangla document, English question',any('৩২,৫০০' in x['text'] for x in r['results'][:2]),str(r)[:300])
time.sleep(1); t0=time.time(); w('new note.txt','A brand new note about tamarind.'); t=until(lambda: any('tamarind' in x['text'] for x in u('search',query='tamarind')['results'])); ok('a new file is found without doing anything',t,f'after {t} s')
w('pump.txt','The pump at the river station was repaired for 51,000 taka on 2026-03-14.'); os.utime(F+'\\pump.txt',(time.time()-30,)*2); t=until(lambda: any('51,000' in x['text'] for x in u('search',query='pump repair cost')['results'])); ok('a changed file too',t,f'after {t} s')
o=k('connect','claud'); ok('connect refuses a name that nobody has',k.code!=0 and 'nobody has this name' in o and 'Bearer' not in o,o[-400:]); k('user','claude','-until','2031-05-01'); o=k('connect','claude'); ok('connect keeps the end date',sql("SELECT token_expires IS NOT NULL FROM users WHERE name='claude'")==[[1]],o[-300:]); ok('connect prints the line for Claude Code','claude mcp add' in o and 'Bearer kg_' in o,o[-500:]); o=k('status'); ok('status',k.code==0 and 'documents\t4' in o,o[-900:]); print(o); o=k('folders'); ok('folders',os.path.realpath(F) in o,o)
o=k('backup',F+'\\copies'); ok('a backup into a watched folder is refused',k.code!=0 and 'lies in the watched folder' in o and not os.path.exists(F+'\\copies'),o[-300:])
o=k('backup',B); ok('backup',k.code==0 and 'Complete' in o,o[-900:]); h=sql("SELECT handle FROM docs WHERE title='plan.md'")[0][0]; ok('before: the plan can be read',any('wisteria' in x['text'] for x in u('search',query='wisteria')['results'])); k('restrict',h); k('user','eve'); k('allow','eve','office'); k('revoke','eve','office')
o=k('restore',B); ok('restore',k.code==0 and 'Restored' in o,o[-900:]); ok('a restriction made after the copy still holds',u('list_documents').get('total')==3,str(u('list_documents'))[:300]); ok('search after restoring',any('51,000' in x['text'] for x in u('search',query='pump repair cost')['results']))
sh('docker','run','--rm','-v','kgo_originals:/o','alpine','sh','-c','rm -rf /o/*'); o=k('restore',B); ok('lost originals come back',k.code==0 and sql("SELECT COUNT(DISTINCT sha) FROM versions")[0][0]==int(sh('docker','run','--rm','-v','kgo_originals:/o','alpine','sh','-c','find /o -type f | wc -l')),o[-600:])
o=k('backup',B); ok('second copy only adds what is new','originals: 0 copied' in o,o[-500:])
f=next(os.path.join(d,x) for d,_,fs in os.walk(B+'\\originals') for x in fs if len(x)==64); q=open(f,'r+b'); q.write(b'#'); q.close(); o=k('backup',B); ok('a damaged original in the copy, of the same size, is noticed and replaced','originals: 1 copied' in o,o[-500:])
for x in (B,B+'\\originals',os.path.dirname(next(os.path.join(d,x) for d,_,fs in os.walk(B) for x in fs if x=='kg.db'))): o=k('add',x,'office'); ok('a backup cannot be taken in as documents: '+x[len(D):][:24],k.code!=0 and 'backup' in o,o[-300:])
f=next(os.path.join(d,x) for d,_,fs in os.walk(B) for x in fs if x=='kg.db'); q=open(f,'r+b'); q.seek(9000); q.write(b'zzzz'); q.close(); o=k('restore',B,os.path.basename(os.path.dirname(f))); ok('a damaged copy is refused',k.code!=0 and 'damaged' in o,o[-400:]); k('start')
time.sleep(3); o=k('doctor'); print(o); ok('doctor',k.code==0,o[-900:]); sh('docker','stop','kgo-brain-1'); o=k('doctor'); ok('doctor notices a stopped service',k.code!=0 and 'WRONG brain is running' in o,o[-900:]); k('stop'); o=k('start'); ok('stop and start',k.code==0,o[-300:])
o=k('forget',F); ok('forget',k.code==0,o); ok('documents stay',u('list_documents')['total']==3)
E2={**E}; E2.pop('KG_TAG'); open(S+'\\settings.env','w').write('KG_TAG=dev\n'); o=k('update',e=E2); ok('update',k.code==0 and 'Now running' in o,o[-900:]); new=open(S+'\\settings.env').read(); ok('answers after the update',u('list_documents')['total']==3); o=k('rollback',e=E2); ok('rollback',k.code==0 and 'dev' in o,o[-400:]); ok('answers after going back',u('list_documents')['total']==3)
o=k('nonsense'); ok('an unknown command is explained',k.code!=0 and 'unknown command' in o,o[-200:])
dc('down','-v'); tag=[l[7:] for l in new.splitlines() if l.startswith('KG_TAG=v')]
for t in tag: sh('docker','rmi',f'kg-gateway:{t}',f'kg-core:{t}',check=False)
shutil.rmtree(D,ignore_errors=True); save('E16',sys.argv[1],dict(checks=[[a,b,c if not b or str(c).startswith("after ") else None] for a,b,c in C])); print('failed',sum(not c[1] for c in C),'of',len(C))
