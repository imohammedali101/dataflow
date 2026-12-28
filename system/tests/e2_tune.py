"""E2: compare settings for the order of results inside the gateway, on one half of the questions (a) or the other (b).
args: half (a|b|all), output name, one or more settings such as Words=.5,Cover=1,Rank=1"""
from e2_quality import *
import tempfile
half,out,W=sys.argv[1],sys.argv[2],[{'Words':.3,'Cover':.25,'Rank':1,'Pool':40,'Both':True,**{k:float(v) if k not in('Pool','Both') else int(v) if k=='Pool' else v=='1' for k,v in(x.split('=') for x in a.split(',') if x)}} for a in sys.argv[3:]]
cache=os.environ.get('QCACHE',HERE+'/tests/data/questions.json')
if not os.path.exists(cache): json.dump(dict(q=questions(),reg={k:{a:sorted(b) for a,b in v.items()} for k,v in registers().items()}),open(cache,'w',encoding='utf8'),ensure_ascii=False)
D=json.load(open(cache,encoding='utf8')); Q=[q for i,q in enumerate(D['q']) if half=='all' or i%2==(half=='b')]; REG=D['reg']
user('quality','bulk'); t=tempfile.mkdtemp(); json.dump([dict(Q=q['q'],T=q.get('t','')) for q in Q],open(t+'/q.json','w',encoding='utf8')); json.dump(W,open(t+'/w.json','w'))
sh('docker','run','--rm','--user','0','--network',P+'_inside','-v',P+'_data:/data','-v',t.replace('\\','/')+':/t','kg-gateway:dev','eval','quality','/t/q.json','/t/w.json','/t/o.json'); R=json.load(open(t+'/o.json',encoding='utf8')); O=[]
for w,r in zip(W,R):
    S=collections.defaultdict(lambda:[0,0,0,0,0.]); bad=[]
    none=[]
    for x,y in zip(Q,r):
        h=y['H']; tr=y['Trace']; none.append((x['type']=='no_answer',1 if tr.get('Missing') else 0,tr.get('Close',0),tr.get('Unknown'),x['q'],x['type'],not h,tr.get('Close',0),x.get('sort'),x['lang']))
        if x['type']=='no_answer': continue
        z=judge(x,[dict(title=e['T'].split('|')[0],also_in=[dict(title=y) for y in e['T'].split('|')[1:]],text=e['X']) for e in h],REG); k=next((i+1 for i,y in enumerate(z) if y),99)
        for g in('all',x['type']+'/'+x['lang']): a=S[g]; a[0]+=1; a[1]+=k==1; a[2]+=k<=5; a[3]+=k<=10; a[4]+=1/k if k<99 else 0
        if k>5: bad.append((x['q'],x['file'],[(e['T'],e['X'][:70]) for e in h[:3]]))
    O.append(dict(weights=w,by_type={g:dict(n=a[0],first=round(a[1]/a[0],3),in5=round(a[2]/a[0],3),in10=round(a[3]/a[0],3),mrr=round(a[4]/a[0],3)) for g,a in sorted(S.items())},failed=bad,none=none))
save('E02',out,O); G=sorted(O[0]['by_type'])
print(f"{'first/in5':24}"+' '.join(f'{i:>11}' for i in range(len(O))))
for g in G: print(f'{g:24}'+' '.join(f"{o['by_type'][g]['first']:.2f}/{o['by_type'][g]['in5']:.2f}  " for o in O))
for b in O[-1]['failed'][:int(os.environ.get('SHOW','6'))]: print(b)
for th in(.3,.35,.4,.45,.5): f=lambda z: z[6] or z[1] or 0<z[2]<th; N=O[-1]['none']; print('warned below',th,'no answer',sum(f(z) for z in N if z[0]),'/',sum(z[0] for z in N),'has answer',sum(f(z) for z in N if not z[0]),'/',sum(not z[0] for z in N),collections.Counter(z[5] for z in N if not z[0] and f(z)))
