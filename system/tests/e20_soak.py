"""E20: many hours of normal life. Three people ask all the time, new and changed files arrive every BATCH seconds (default 180), a document is restricted, tried and opened again every RIGHTS seconds (default 60), and everything is watched.
args: output name, hours. Folders /store/soak/p000, p001, ...: every second one brings changed files for the one before."""
import random, re, threading, collections
from kgt import *
OUT,H=sys.argv[1],float(sys.argv[2]); END=time.time()+H*3600; T0=time.time(); R=random.Random(20); Q=json.load(open(os.environ.get('QUESTIONS',HERE+'/tests/data/mixed_questions.json'),encoding='utf8')); R.shuffle(Q); bn=[q for q in Q if any('\u0980'<=c<='\u09ff' for c in q)]; en=[q for q in Q if q not in set(bn)]
COLS=[r[0] for r in sql('SELECT name FROM collections')]; 'soak' in COLS or kg('collection','soak'); COLS=[c for c in COLS if c not in('sealed','soak')]+['soak']; U=[user(f'soak{i}',*COLS) for i in range(4)]; outsider=user('soakout','pictures')
A=[]; E=collections.Counter(); L=[]; M=[]; F=[]; hour=lambda: int((time.time()-T0)//3600); D=dict(sql("SELECT d.handle,d.title FROM docs d JOIN collections c ON c.id=d.collection WHERE c.name='bulk' AND d.active_version IS NOT NULL AND NOT d.deleted AND NOT d.restricted")); HS=list(D); stop=lambda: time.time()>END
def safe(f):
    def g(*a):
        while not stop():
            try: f(*a)
            except Exception as e: E[f'{f.__name__}: {type(e).__name__} {str(e)[:120]}']+=1; time.sleep(5)
    return g
def note(tool,u,r):
    A.append((hour(),tool,u.ms)); 'error' in r and r['error'] not in('not_found',) and E.update([f'{tool}: {r["error"]}'[:120]]); 'http' in r and E.update([f'{tool}: http {r["http"]}'])
@safe
def person(u,seed):
    r=random.Random(seed*1000+int(time.time())); q=r.choice(Q)
    if r.random()<.15: # a new conversation: connecting, the table of contents, then a closer look
        h=u.hello(); note('connecting',u,{} if 'UTC: ' in h else dict(error='no map')); x=u('contents'); note('contents of the library',u,x); c=r.choice([p['name'] for p in x.get('collections',[])] or ['bulk'])
        y=u('contents',**{'in':c}); note('contents of a collection',u,y); d=[z['document'] for z in y.get('items',[])]+[z['example_document'] for z in y.get('series',[])]
        if d: note('contents of a document',u,u('contents',document=r.choice(d)))
        if (T:=x.get('tables_with_same_columns')): g=r.choice(T); num=[z for z in g['columns'] if re.search('BDT|budget|value|output',z)]; num and note('total over all files',u,u('table_query',document=g['example_document'],table=g['table'],op='sum',column=r.choice(num),all_files_with_same_columns=True))
    own=r.random()<.5; x=u('search',query=q,**(dict(query_in_other_language=r.choice(en if q in set(bn) else bn)) if own else {})); note('search, AI translates' if own else 'search, translated here',u,x); res=x.get('results',[])
    if res:
        e=r.choice(res)
        if r.random()<.4: note('fetch',u,u('fetch',evidence_id=e['evidence_id'],context=2))
        if r.random()<.2: note('check_answer',u,u('check_answer',answer=e['text'][:300],evidence_ids=[e['evidence_id']]))
        if r.random()<.2: note('related',u,u('related',document=e['document']))
        if r.random()<.1 and e['title'].startswith('register'): note('table_query',u,u('table_query',document=e['document'],op='sum',column=json.loads(sql("SELECT cols FROM tabs WHERE version=(SELECT active_version FROM docs WHERE handle=?)",e['document'])[0][0])[3],all_files_with_same_columns=True))
    time.sleep(r.uniform(.5,5))
@safe
def files():
    for i in range(10**6):
        p=f'/store/soak/p{i:03}'; t=time.time()
        if stop() or i>=N: return time.sleep(max(0,min(60,END-time.time())))
        s=take(p,'soak',f'D:/soak/{i//2:03}'); F.append((round(time.time()-T0),s)); 
        while time.time()-t<float(os.environ.get('BATCH','180')) and not stop(): time.sleep(1)
N=int(sh('docker','run','--rm','-v','rfprobe_store:/store:ro','alpine','sh','-c','ls /store/soak | wc -l')); done=[0]
@safe
def rights():
    h=R.choice(HS); u=U[3]; x=u('search',query=D[h].rsplit('.',1)[0].replace('_',' '),limit=20); ids=[e['evidence_id'] for e in x.get('results',[]) if e['document']==h]
    n=u('contents',**{'in':'bulk'}).get('documents'); kg('restrict',h)
    try:
        for i in ids:
            y=u('fetch',evidence_id=i)
            if y.get('error')!='not_found': L.append((time.time()-T0,'fetch',h))
        y=u('search',query=D[h].rsplit('.',1)[0].replace('_',' '),limit=20)
        if h.encode() in u.body: L.append((time.time()-T0,'search',h))
        y=u('related',document=h); y.get('error')=='not_found' or L.append((time.time()-T0,'related',h)); y=u('contents',document=h); y.get('error')=='not_found' or L.append((time.time()-T0,'contents',h)); y=u('contents',**{'in':'bulk'}); y.get('documents')==n-1 and h.encode() not in u.body or L.append((time.time()-T0,'map',h,n,y.get('documents'))); y=u('contents',name_contains=D[h].rsplit('.',1)[0]); h.encode() in u.body and L.append((time.time()-T0,'map by name',h)); h.encode() in u.hello().encode() and L.append((time.time()-T0,'connecting',h))
    finally: kg('unrestrict',h)
    z=outsider('search',query=R.choice(Q),limit=20); any(e['document'] in D for e in z.get('results',[])) and L.append((time.time()-T0,'outsider',''))
    done[0]+=1; time.sleep(float(os.environ.get('RIGHTS','60')))
@safe
def watch():
    s={}
    for l in sh('docker','stats','--no-stream','--format','{{.Name}} {{.MemUsage}} {{.CPUPerc}}').splitlines():
        p=l.split()
        if p[0].startswith(P+'-'): v=p[1]; s[p[0][len(P)+1:-2]]=[round(float(v[:-3])*(1024 if v.endswith('GiB') else 1 if v.endswith('MiB') else 0)),float(p[-1][:-1])]
    M.append((round(time.time()-T0),s)); time.sleep(50)
con=[f'{P}-{s}-1' for s in('gateway','brain','reader','importer','vectors')]; state=lambda: {c:sh('docker','inspect',c,'--format','{{.RestartCount}} {{.State.OOMKilled}} {{.State.StartedAt}}') for c in con}; S0=state()
T=[threading.Thread(target=person,args=(U[i],i),daemon=True) for i in range(3)]+[threading.Thread(target=f,daemon=True) for f in(files,rights,watch)]; [t.start() for t in T]
def report(end=False):
    o=dict(hours=round((time.time()-T0)/3600,2),requests=len(A),errors=dict(E),leaks=L,rights_changes=done[0],batches=len(F),restarts_or_kills=[c for c,s in state().items() if s!=S0[c]],
        per_hour=[dict(hour=h,**{t:dict(n=len(x),mean=round(sum(x)/len(x),1),p50=pct(x,.5),p95=pct(x,.95),p99=pct(x,.99),max=round(max(x))) for t in sorted({a[1] for a in A}) if (x:=[a[2] for a in A if a[0]==h and a[1]==t])},memory_mb={s:[min(v),round(sum(v)/len(v)),max(v)] for s in('gateway','brain','reader','importer','vectors') if (v:=[m[1][s][0] for m in M if m[0]//3600==h and s in m[1]])}) for h in range(hour()+1)])
    g=[x['memory_mb']['gateway'][1] for x in o['per_hour'] if x['memory_mb'].get('gateway')]; o['gateway_memory_last_hour_against_three_hours_before']=round(g[-1 if len(g)<9 else 7]/g[4],3) if len(g)>=8 else None # must be at most 1.05
    if end:
        o['settled_s']=settle(1800); o['steps']=sql("SELECT step,COUNT(*) FROM imports i JOIN collections c ON c.id=i.collection WHERE c.name='soak' GROUP BY 1"); o['check']=kg('check'); o['reports']=sql("SELECT k,v FROM meta WHERE k LIKE 'repair%' OR k='self_test'"); o['documents']=sql('SELECT COUNT(*) FROM docs WHERE active_version IS NOT NULL AND NOT deleted')[0][0]
    save('E20',OUT,o); return o
while not stop(): time.sleep(min(600,max(1,END-time.time()))); o=report(); print(time.strftime('%H:%M'),o['requests'],'requests, leaks',len(L),'errors',sum(E.values()),o['restarts_or_kills'],o['per_hour'][-1].get('search, AI translates'),o['per_hour'][-1]['memory_mb'],flush=True)
[t.join(120) for t in T]; o=report(True); print(json.dumps({k:v for k,v in o.items() if k!='per_hour'},ensure_ascii=False,indent=1))
