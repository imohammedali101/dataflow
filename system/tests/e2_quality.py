"""E2: search quality through the real way in. The same 267 kinds of questions as test T7, plus new wordings and questions without an answer.
args: output name, passes (default 1). Needs the 1,000 test files imported in collection 'bulk' and their key file."""
import collections, random, re, unicodedata
from kgt import *
FOLD={**{ord('০')+i:str(i) for i in range(10)},**{c:None for c in(0x200c,0x200d,0xfeff,0xad)}}
def norm(s): return re.sub(r'\s+',' ',unicodedata.normalize('NFC',s).translate(FOLD)).strip()
ST=dict(Rangpur='রংপুর',Barishal='বরিশাল',Sylhet='সিলেট',Jashore='যশোর',Bogura='বগুড়া',Cumilla='কুমিল্লা',Mongla='মোংলা',Dinajpur='দিনাজপুর'); TH={'cold storage':('হিমাগার','refrigerated warehouse'),'water pump':('পানির পাম্প','machine that moves water'),'generator':('জেনারেটর','backup power unit'),'boiler':('বয়লার','steam-making unit'),'forklift':('ফর্কলিফট','pallet lifting truck'),'solar panel':('সৌর প্যানেল','sunlight electricity panel'),'weighbridge':('ওজন সেতু','truck weighing scale'),'conveyor belt':('কনভেয়র বেল্ট','moving transport belt')}
AT={'annual maintenance budget':('বার্ষিক রক্ষণাবেক্ষণ বাজেট','yearly upkeep money'),'daily output':('দৈনিক উৎপাদন','production per day'),'insured value':('বীমাকৃত মূল্য','amount covered by insurance'),'running hours limit':('চলার সময়সীমা','longest time it may operate')}
# wordings that were never used while the system was being tuned
NEW_EN={'annual maintenance budget':'How much money is set aside every year to keep the {t} at {s} in working order?','daily output':'In one day, how much does the {t} in {s} deliver?','insured value':'If the {t} at {s} were destroyed, for what sum is it covered?','running hours limit':'After how many hours of operation must the {t} at {s} stop?'}
NEW_BN={'annual maintenance budget':'{s}র {t} ঠিকঠাক রাখতে প্রতি বছর কত টাকা বরাদ্দ?','daily output':'{s}র {t} দিনে কতটা উৎপাদন করে?','insured value':'{s}র {t} কত টাকার বিমা করা আছে?','running hours limit':'{s}র {t} সর্বোচ্চ কত ঘণ্টা চালানো যাবে?'}
K=json.load(open(HERE+'/tests/data/bulk_key.json',encoding='utf8')); COLS=os.environ.get('COLS','bulk').split(',') # COLS=bulk,s1,... : the same test over more files; their key files lie in the folder KEYS
for z in COLS[1:]:
    k=json.load(open(f"{os.environ['KEYS']}/{z}.json",encoding='utf8')); K['questions']+=k['questions']; [K['groups'].setdefault(a,[]).extend(b) for a,b in k['groups'].items()]
IN="collection IN(SELECT id FROM collections WHERE name IN("+','.join(f"'{c}'" for c in COLS)+"))"; G=K['groups']; stem=lambda f: re.sub(r'^copy_of_|_v2(?=\.)','',f)
def questions():
    T={t for t, in sql("SELECT title FROM docs WHERE active_version IS NOT NULL AND "+IN)}; L={}
    for t,b in sql("SELECT d.title,(SELECT group_concat(txt,' ') FROM spans s WHERE s.version=d.active_version AND s.i<9) FROM docs d WHERE d.title LIKE 'record%' AND d.active_version IS NOT NULL AND d."+IN): L[t]=('bn' if re.search('[\u0980-\u09ff]{3}',b or '') else '')+('en' if re.search('[a-z]{4}',re.sub(r'EQ-\d+|[Tt]k','',b or '')) else '')
    B=[x for x in K['questions'] if 'q' in x and x['file'] in T]; R=random.Random(4); by=collections.defaultdict(list)
    for x in B: by[x['type'],x['lang']].append(x)
    Q=[]
    for k,v in sorted(by.items()): R.shuffle(v); Q+=v[:40]
    H=collections.defaultdict(list)
    for g,M in sorted(G.items()):
        M=[m for m in M if m[0] in T]
        if not M: continue
        s,t,a=g.split('|'); l={L.get(m[0]) for m in M}; f=M[0][0]; add=lambda ty,la,q: H[ty,la].append(dict(q=q,file=f,group=g,lang=la,type=ty))
        if l=={'bn'}: add('cross_language','en>bn',f'How much is the {a} for the {s} {t}?'); add('new_wording','en>bn',NEW_EN[a].format(s=s,t=t))
        if l=={'en'}:
            add('cross_language','bn>en',f'{ST[s]} এর {TH[t][0]} এর {AT[a][0]} কত?'); add('paraphrase','en',f'What is the {AT[a][1]} of the {TH[t][1]} in {s}?')
            add('new_wording','en',NEW_EN[a].format(s=s,t=t)); add('new_wording','bn>en',NEW_BN[a].format(s=ST[s],t=TH[t][0]))
    for k,v in sorted(H.items()): R.shuffle(v); Q+=v[:40]
    Q+=[dict(q=q,lang='en',type='no_answer',sort=o) for a in AT for s,t,o in(('Khulna','boiler','other place'),('Narsingdi','generator','other place'),('Mongla','tractor','other thing'),('Sylhet','elevator','other thing')) for q in(f'What is the {a} of the {t} in {s}?',)]+[dict(q=q,lang='xx',type='no_answer',sort='other subject') for q in('Who won the football world cup in 1998?','recipe for chocolate cake','asset EQ-9999999','চাঁদে প্রথম কে হেঁটেছিলেন?','What is the capital of Peru?','How do I renew a passport?','বিরিয়ানি রান্নার নিয়ম কী?','When does the train to Khulna leave?','Which vitamins are in an orange?','ঢাকার আজকের আবহাওয়া কেমন?','Explain the theory of relativity','কোন দল বিপিএল জিতেছে?','symptoms of dengue fever','How many players are in a cricket team?','আমার ব্যাংক হিসাব কীভাবে খুলব?')]
    return Q
def registers():
    SB={b:a for a,b in ST.items()}; TB={b[0]:a for a,b in TH.items()}; R={}
    for t,cols,data in sql("SELECT d.title,t.cols,x.data FROM tabs t JOIN docs d ON d.active_version=t.version JOIN cells x ON x.version=t.version AND x.t=t.t WHERE d.title LIKE 'register%'"):
        cols=json.loads(cols); vc=next((i for i,z in enumerate(cols) if any(z.startswith(a) for a in AT)),None)
        if vc is None: continue
        at=next(a for a in AT if cols[vc].startswith(a))
        for g in zip(*json.loads(data)['c']):
            if len(g)>vc: R.setdefault(f'{SB.get(g[1],g[1])}|{TB.get(g[2],g[2])}|{at}',{}).setdefault(stem(t),set()).add(norm(g[vc]))
    return R
NEWER=[0]
def judge(x,res,REG):
    """A hit comes from a right document AND contains the right value. None = set aside: a right value in a table row that does not test the language step."""
    W=[(stem(g[0]),[[g[1]],[g[2]]]) for g in G[x['group']]] if x.get('group') else [(stem(x['file']),[x['must']])]; A=REG.get(x.get('group'),{}); o=[]
    for e in res:
        T=[e['title']]+[z['title'] for z in e.get('also_in',[])]; ok=any(stem(t)==f for t in T for f,_ in W) and any(all(norm(m) in norm(e['text']) for m in ms) for _,M in W for ms in M)
        if not ok and stem(e['title']) in {f for f,_ in W} and any(z.get('why')=='older version' and stem(z['title'])==stem(e['title']) for z in e.get('also_in',[])): ok=True; NEWER[0]+=1 # the question was made from the older version, and the newer one with a changed value answers it and names the older one: that is what a person needs
        if not ok and any(v in norm(e['text']) for v in A.get(stem(e['title']),())): ok=True if '>' not in x['lang'] else None
        o.append(ok)
    return [z for z in o if z is not None]
if __name__=='__main__':
    out=sys.argv[1]; Q=questions(); REG=registers(); u=user('quality',*COLS); S=collections.defaultdict(lambda:[0,0,0,0.]); ms=collections.defaultdict(list); bad=[]; na=[0,0]
    for x in Q:
        r=u('search',query=x['q'],limit=6); res=r.get('results',[]); ms[x['type']].append(u.ms)
        if x['type']=='no_answer': na[0]+=1; na[1]+=not res or any(w in r['advice'] for w in('Probably no answer','Not in any document','In no document')); continue
        h=judge(x,res,REG); k=next((i+1 for i,z in enumerate(h) if z),99)
        for g in('all',x['type']+'/'+x['lang']): a=S[g]; a[0]+=1; a[1]+=k==1; a[2]+=k<=5; a[3]+=1/k if k<99 else 0
        if k>5: bad.append(dict(q=x['q'],type=x['type'],lang=x['lang'],want=x['file'],got=[(e['title'],e['text'][:60]) for e in res[:3]]))
    o=dict(questions=len(Q),by_type={g:dict(n=a[0],first=round(a[1]/a[0],3),in5=round(a[2]/a[0],3),mrr=round(a[3]/a[0],3)) for g,a in sorted(S.items())},no_answer=dict(n=na[0],said_so=na[1]),answered_by_a_newer_version=NEWER[0],ms={t:dict(p50=pct(v,.5),p95=pct(v,.95)) for t,v in sorted(ms.items())},failed=bad); save('E02',out,o)
    for g,a in o['by_type'].items(): print(f"{g:26}",a)
    print('no answer',o['no_answer']); print(o['ms']); [print(b['type'],b['lang'],b['q'],'|',b['want'],'|',b['got'][:2]) for b in bad[:14]]
