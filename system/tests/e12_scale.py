"""E12: 1,000 -> 10,000 files, with somebody asking all the time. args: output name. Needs the test copy with collection 'bulk' and the folders /store/scale/s1..s4.
Per stage: time until every file is readable and until every document is found by meaning, answer times during the import and afterwards, memory, size on disk, and that nothing was lost."""
import random, threading
from kgt import *
OUT=sys.argv[1]; STAGES=[('s1',2000),('s2',2000),('s3',2500),('s4',2500)]; Q=json.load(open(os.environ.get('QUESTIONS',HERE+'/tests/data/mixed_questions.json'),encoding='utf8')); R=random.Random(5); R.shuffle(Q); o=[]
bn=[q for q in Q if any('\u0980'<=c<='\u09ff' for c in q)]; en=[q for q in Q if q not in set(bn)]; it=iter(Q*1000); IT=threading.Lock()
def nx():
    with IT: return next(it)
def ask(u,own):
    q=nx(); r=u('search',query=q,**(dict(query_in_other_language=R.choice(en if q in set(bn) else bn)) if own else {})); return u.ms if 'results' in r else 99999
def block(us,n,own):
    o=[]; T=[threading.Thread(target=lambda u=u:[o.append(ask(u,own)) for _ in range(n)]) for u in us]; [t.start() for t in T]; [t.join() for t in T]; return dict(n=len(o),mean=round(sum(o)/len(o),1),p50=pct(o,.5),p95=pct(o,.95),p99=pct(o,.99),max=round(max(o)),failed=sum(x==99999 for x in o))
def mem(): return {l.split()[0]:' '.join(l.split()[1:]) for l in sh('docker','stats','--no-stream','--format','{{.Name}} {{.MemUsage}} {{.CPUPerc}}').splitlines() if l.startswith(P+'-')}
have=lambda: {r[0] for r in sql('SELECT name FROM collections')}; U=[user(f'scale{i}','bulk',*[s for s,_ in STAGES if s in have()]) for i in range(3)]
for s,n in STAGES:
    if s in have() and sql('SELECT COUNT(*) FROM imports i JOIN collections c ON c.id=i.collection WHERE c.name=?',s)[0][0]>=n: print(s,'was there'); continue
    if s not in have(): kg('collection',s)
    [kg('allow',f'scale{i}',s) for i in range(3)]; t=time.time(); stop=[0]; D={True:[],False:[]}
    def asker(): # one person who asks every second, in turns with and without a translation of their own
        i=0
        while not stop[0]: i+=1; D[i%2==0].append(ask(U[0],i%2==0)); time.sleep(1)
    th=threading.Thread(target=asker); th.start(); print(take(f'/store/scale/{s}',s,f'D:/test/{s}'),flush=True); copied=round(time.time()-t); text=None
    while True:
        a,b=sql("SELECT (SELECT COUNT(*) FROM imports WHERE step IN('found','reading')),(SELECT COUNT(*) FROM docs WHERE active_version IS NOT NULL AND NOT deleted AND vec_ready IS NOT active_version)")[0]
        if not a and text is None: text=round(time.time()-t)
        if not a and not b: break
        time.sleep(3)
    full=round(time.time()-t); stop[0]=1; th.join(); steps=dict(sql('SELECT step,COUNT(*) FROM imports i JOIN collections c ON c.id=i.collection WHERE c.name=? GROUP BY 1',s)); kg('delete',sql("SELECT handle FROM docs WHERE title='_key.json' AND NOT deleted")[0][0]); time.sleep(20)
    x=dict(stage=s,files=sum(steps.values()),steps=steps,copied_s=copied,readable_s=text,by_meaning_s=full,files_per_hour=round(3600*sum(steps.values())/full),during=dict(ai_translates={'n':len(D[True]),'mean':round(sum(D[True])/len(D[True]),1),'p50':pct(D[True],.5),'p95':pct(D[True],.95),'p99':pct(D[True],.99),'max':round(max(D[True]))},local={'n':len(D[False]),'mean':round(sum(D[False])/len(D[False]),1),'p50':pct(D[False],.5),'p95':pct(D[False],.95),'p99':pct(D[False],.99),'max':round(max(D[False]))}),
        documents=sql('SELECT COUNT(*) FROM docs WHERE active_version IS NOT NULL AND NOT deleted')[0][0],passages=sql('SELECT COUNT(*) FROM chunks')[0][0],after={f'{len(us)}_{k}':block(us,n,own) for us,n in((U[:1],100),(U,40)) for k,own in(('ai_translates',True),('local',False))},memory=mem(),disk=sh('docker','run','--rm','-v',P+'_data:/d:ro','alpine','du','-sm','/d').split()[0]+' MB',links=sql('SELECT COUNT(*) FROM links')[0][0]); o.append(x); save('E12',OUT,o); print(json.dumps(x,ensure_ascii=False),flush=True)
print(kg('status')); print(kg('problems'))
