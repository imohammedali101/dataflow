"""E11: time per question through the real way in. args: output name, label, collection, questions file (json list of questions) or 'bulk', number. One person, then three at once, then twenty."""
import random, threading, urllib.request
from kgt import *
OUT,LAB,COL,QF,N=sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4],int(sys.argv[5]); Q=json.load(open(QF,encoding='utf8')); random.Random(7).shuffle(Q); dc('restart','gateway') # it remembers each person's last questions
for _ in range(600):
    if running(): break
    time.sleep(.2)
U=[user(f'speed{i}',*COL.split(',')) for i in range(20)]
def run(u,qs,o):
    for q in qs: r=u('search',query=q,limit=6,**(dict(query_in_other_language=other(q)) if OWN else {})); o.append(u.ms) if 'results' in r else o.append(99999)
OWN=os.environ.get('OWN') # as an AI does that sends its own translation: here simply some question in the other language, which costs the same time
bn=[q for q in Q if any('\u0980'<=c<='\u09ff' for c in q)]; en=[q for q in Q if q not in set(bn)]; other=lambda q: random.choice(en if q in set(bn) else bn)
R={}
def block(name,people,each,pick):
    o=[]; T=[threading.Thread(target=run,args=(U[i],[pick() for _ in range(each)],o)) for i in range(people)]; t=time.time(); [x.start() for x in T]; [x.join() for x in T]; R[name]=dict(n=len(o),mean=round(sum(o)/len(o),1),p50=pct(o,.5),p95=pct(o,.95),p99=pct(o,.99),max=round(max(o)),refused=sum(x==99999 for x in o),per_s=round(len(o)/(time.time()-t),1)); print(LAB,name,R[name],flush=True)
it=iter(Q*50); nx=lambda: next(it)
[U[0]('search',query=nx()) for _ in range(5)]
block('one person',1,N,nx); block('three at once',3,N//3,nx); block('twenty at once',20,max(3,N//20),nx)
code=iter(range(10**6)); block('codes, one person',1,40,lambda: f'EQ-{1001+next(code)*7%900}')
m=[l for l in sh('docker','stats','--no-stream','--format','{{.Name}} {{.MemUsage}}').splitlines() if l.startswith(P+'-')]; f=f'{EV}/E11/{OUT}'; A=json.load(open(f,encoding='utf8')) if os.path.exists(f) else []; A.append(dict(label=LAB,at=time.strftime('%Y-%m-%d %H:%M'),documents=sql('SELECT COUNT(*) FROM docs')[0][0] if P!='kgm' else None,times=R,memory=m)); save('E11',OUT,A); print(m)
