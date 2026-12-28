"""E34: questions that hold an amount which only one or two of 10,000 files contain. The files with that amount must come first, also inside filler sentences that stand in thousands of files.
args: output name, seed, number of passages. Each gives three questions: 4, 8 and 14 words cut out of the passage. Compares the present weights with those before this rule."""
import collections, random, re, tempfile
from kgt import *
OUT,R,COUNT=sys.argv[1],random.Random(int(sys.argv[2])),int(sys.argv[3]); F=str.maketrans('০১২৩৪৫৬৭৮৯','0123456789'); N=re.compile(r'(?<![\w.,-])\d{1,3}(?:,\d{2,3})+(?:\.\d+)?(?![\w-])|(?<![\w.,-])\d{4,}(?![\w-])'); nums=lambda s:[m.replace(',','') for m in N.findall(s.translate(F))]
user('numbers',*[r[0] for r in sql('SELECT name FROM collections')]); rows=sql("SELECT d.title,k.search_text FROM docs d JOIN chunks k ON k.version=d.active_version WHERE NOT d.deleted AND NOT d.restricted ORDER BY d.id,k.i"); df=collections.defaultdict(set)
for t,x in rows: [df[m].add(t) for m in nums(x)]
R.shuffle(rows); Q=[]; I=[]
for t,x in rows:
    if len(Q)>=3*COUNT: break
    w=x.split(); at=[k for k,a in enumerate(w) if (m:=nums(a)) and len(df[m[0]])<=2]
    if not t.startswith(('record_','copy_')) or not at: continue
    k=R.choice(at); l='Bangla' if re.search('[ঀ-৿]',x) else 'English'
    for size in(4,8,14): a=max(0,min(k-R.randrange(size),len(w)-size)); Q.append(dict(Q=' '.join(w[a:a+size]),T='')); I.append((t,nums(w[k])[0],f'{l}, {size:2} words'))
W=[dict(Words=.3,Cover=.25,Rank=1,Pool=40,Both=True,**x) for x in(dict(Exact=0,Names=0),dict(Exact=1,Names=.5))]; t=tempfile.mkdtemp(); json.dump(Q,open(t+'/q.json','w',encoding='utf8')); json.dump(W,open(t+'/w.json','w')); user('numbers')('search',query='is the model awake')
sh('docker','run','--rm','--user','0','--network',P+'_inside','-v',P+'_data:/data','-v',t.replace('\\','/')+':/t','kg-gateway:dev','eval','numbers','/t/q.json','/t/w.json','/t/o.json'); o={}
for name,r in zip(('before','now'),json.load(open(t+'/o.json',encoding='utf8'))):
    S=collections.defaultdict(lambda:[0,0,0]); bad=[]
    for q,(title,num,g0),y in zip(Q,I,r):
        p=next((j+1 for j,h in enumerate(y['H']) if title in h['T'].split('|') or num in nums(h['X'])),99)
        for g in('all',g0): a=S[g]; a[0]+=1; a[1]+=p==1; a[2]+=p<=5
        p>1 and bad.append((p,q['Q'],title,[h['T'][:40] for h in y['H'][:2]]))
    o[name]=dict(result={g:dict(n=a,first=round(b/a,3),in5=round(c/a,3)) for g,(a,b,c) in sorted(S.items())},not_first=bad); print(name,o[name]['result'])
save('E34',OUT,dict(seed=int(sys.argv[2]),documents=len({t for t,_ in rows}),**o))
