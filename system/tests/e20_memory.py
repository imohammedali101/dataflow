"""E20, second part: does the gateway need more and more memory? Questions only, no imports, nothing else changes. args: output name, minutes, people. Restarts the gateway first."""
import random, threading
from kgt import *
OUT,MIN,N=sys.argv[1],float(sys.argv[2]),int(sys.argv[3]); Q=json.load(open(HERE+'/tests/data/mixed_questions.json',encoding='utf8')); COLS=[r[0] for r in sql('SELECT name FROM collections')]; dc('restart','gateway')
while not running(): time.sleep(.3)
U=[user(f'mem{int(time.time())%10**6}_{i}',*COLS) for i in range(N)]; END=time.time()+MIN*60; n=[0]; o=[]; T0=time.time()
bn=[q for q in Q if any('\u0980'<=c<='\u09ff' for c in q)]; en=[q for q in Q if q not in set(bn)]
def ask(u,i):
    r=random.Random(i)
    while time.time()<END:
        q=r.choice(Q); x=u('search',query=q,query_in_other_language=r.choice(en if q in set(bn) else bn)); n[0]+=1
        for e in x.get('results',[])[:2]: u('fetch',evidence_id=e['evidence_id'],context=2); u('related',document=e['document']); n[0]+=2
        if r.random()<.1: u('contents'); u('contents',document=e['document']) if x.get('results') else 0; u.hello(); n[0]+=3
        if r.random()<.03 and (t:=u('contents').get('tables_with_same_columns')): u('table_query',document=t[0]['example_document'],table=t[0]['table'],op='describe',all_files_with_same_columns=True); n[0]+=2
T=[threading.Thread(target=ask,args=(u,i)) for i,u in enumerate(U)]; [t.start() for t in T]
while time.time()<END:
    m=sh('docker','stats','--no-stream','--format','{{.MemUsage}}',P+'-gateway-1').split()[0]; o.append((round(time.time()-T0),n[0],m)); print(*o[-1],flush=True); time.sleep(20)
[t.join() for t in T]; save('E20',OUT,dict(documents=sql('SELECT COUNT(*) FROM docs WHERE active_version IS NOT NULL')[0][0],seconds_requests_memory=o))
