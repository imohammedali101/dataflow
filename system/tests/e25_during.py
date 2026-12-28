"""E25: one minute of import with somebody asking every half second: files a second, answer times. args: label, folder (s1..s4), seconds. For choosing settings such as YIELD; E12 is the full test."""
import random, threading
from kgt import *
LAB,S,N=sys.argv[1],sys.argv[2],int(sys.argv[3]); Q=json.load(open(HERE+'/tests/data/mixed_questions.json',encoding='utf8')); R=random.Random(5); R.shuffle(Q); bn=[q for q in Q if any('\u0980'<=c<='\u09ff' for c in q)]; en=[q for q in Q if q not in set(bn)]
kg('collection',S,check=False); u=user('during','bulk',S); th=threading.Thread(target=lambda:print(take(f'/store/scale/{S}',S,f'D:/test/{S}'))); D={True:[],False:[]}
st=lambda: sql("SELECT (SELECT COUNT(*) FROM imports WHERE step NOT IN('found','reading')),(SELECT COUNT(*) FROM docs WHERE vec_ready=active_version AND NOT deleted)")[0]
a=st(); th.start(); time.sleep(3); t=time.time(); a=st(); i=0
while time.time()-t<N:
    i+=1; own=i%2==0; q=R.choice(Q); r=u('search',query=q,**(dict(query_in_other_language=R.choice(en if q in set(bn) else bn)) if own else {})); D[own].append(u.ms if 'results' in r else 99999); time.sleep(.5)
b=st(); s=time.time()-t; o=dict(label=LAB,files_s=round((b[0]-a[0])/s,2),meaning_s=round((b[1]-a[1])/s,2),**{k:(pct(D[v],.5),pct(D[v],.95),round(max(D[v]))) for k,v in(('ai',True),('local',False))}); print(json.dumps(o)); f=EV+'/E25'; os.makedirs(f,exist_ok=True); open(f+'/during.jsonl','a').write(json.dumps(o)+'\n'); th.join()
