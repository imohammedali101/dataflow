"""T7 search quality by mode, language and question type. T8 planted links found, and false links."""
import json,sys,time,collections
sys.path.insert(0,'/work/prototype/tests'); from mcpc import *
KEYF,COL,OUT=sys.argv[1],int(sys.argv[2]),sys.argv[3]; MODES=(sys.argv[4] if len(sys.argv)>4 else 'gateway').split(','); LIM=int(sys.argv[5]) if len(sys.argv)>5 else 10**9
K=json.load(open(KEYF,encoding='utf8')); c=db(); k=c.cursor()
T={t:(h,i) for t,h,i in q(k,'SELECT title,handle,id FROM docs WHERE collection=%s AND active_version IS NOT NULL',COL)}; k.execute("DELETE FROM users WHERE name='tq'"); u,tok=mkuser(k,'tq'); k.execute("INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',%s,'c',%s,'*',1)",(u,COL)); k.execute('UPDATE policy_rev SET rev=rev+1'); r=Raw(tok); ok_files=set(T); rep={}
Q=[x for x in K['questions'] if 'q' in x and x['file'] in ok_files]; step=max(1,len(Q)//LIM) if LIM<len(Q) else 1; Q=Q[::step]
import re,requests
sys.path.insert(0,'/work/prototype/extractor'); from chunker import norm
stem=lambda f: re.sub(r'^copy_of_|_v2(?=\.)','',f)
def judge(x,res):
    """A hit must come from a right document AND contain the right value. A revised copy with another number does not count."""
    if x.get('group'): G=K['groups'][x['group']]; W=[(stem(g[0]),[[g[1]],[g[2]]]) for g in G]
    else: W=[(stem(x['file']),[x['must']])]
    R=[any(stem(e['title'])==f and any(all(norm(m) in norm(e['text']) for m in ms) for ms in M) for f,M in W) for e in res]
    # a table row for the same place, item and measure is also a right answer; in cross-language questions it is set aside (None) because it does not test the language step
    A=REG.get(x.get('group'),{}); return [r or (None if x['type']=='cross_language' else True) if not r and any(v in norm(e['text']) for v in A.get(stem(e['title']),())) else r for r,e in zip(R,res)]
def flat(h): return [z for z in h if z is not None]
# harder questions: other language than the document, and other words than the document
ST=dict(Rangpur='রংপুর',Barishal='বরিশাল',Sylhet='সিলেট',Jashore='যশোর',Bogura='বগুড়া',Cumilla='কুমিল্লা',Mongla='মোংলা',Dinajpur='দিনাজপুর'); TH={'cold storage':('হিমাগার','refrigerated warehouse'),'water pump':('পানির পাম্প','machine that moves water'),'generator':('জেনারেটর','backup power unit'),'boiler':('বয়লার','steam-making unit'),'forklift':('ফর্কলিফট','pallet lifting truck'),'solar panel':('সৌর প্যানেল','sunlight electricity panel'),'weighbridge':('ওজন সেতু','truck weighing scale'),'conveyor belt':('কনভেয়র বেল্ট','moving transport belt')}
AT={'annual maintenance budget':('বার্ষিক রক্ষণাবেক্ষণ বাজেট','yearly upkeep money'),'daily output':('দৈনিক উৎপাদন','production per day'),'insured value':('বীমাকৃত মূল্য','amount covered by insurance'),'running hours limit':('চলার সময়সীমা','longest time it may operate')}
lang={}
for t,body in q(k,"SELECT d.title,GROUP_CONCAT(s.txt SEPARATOR ' ') FROM docs d JOIN spans s ON s.version=d.active_version WHERE d.collection=%s AND s.i<9 GROUP BY d.id",COL): lang[t]=('bn' if re.search('[\u0980-\u09ff]{3}',body or '') else '')+('en' if re.search(r'\b(The|has)\b',body or '') else '')
H=[]
for g,M in sorted(K['groups'].items()):
    M=[m for m in M if m[0] in ok_files]; 
    if not M: continue
    s_,t_,a_=g.split('|'); L={lang.get(m[0]) for m in M}; f=M[0][0]
    if L=={'bn'}: H.append(dict(q=f'How much is the {a_} for the {s_} {t_}?',file=f,group=g,lang='en>bn',type='cross_language'))
    if L=={'en'}: H.append(dict(q=f'{ST[s_]} এর {TH[t_][0]} এর {AT[a_][0]} কত?',file=f,group=g,lang='bn>en',type='cross_language')); H.append(dict(q=f'What is the {AT[a_][1]} of the {TH[t_][1]} in {s_}?',file=f,group=g,lang='en',type='paraphrase'))
import random; random.Random(4).shuffle(H); cnt_={}; H=[x for x in H if cnt_.setdefault((x['type'],x['lang']),[]).append(1) or len(cnt_[x['type'],x['lang']])<=40]; Q+=H
SB={b:a for a,b in ST.items()}; TB={b[0]:a for a,b in TH.items()}; REG={}
for t,cols,data in q(k,"SELECT d.title,t.cols,t.data FROM tabs t JOIN docs d ON d.active_version=t.version WHERE d.collection=%s AND d.title LIKE 'register%%'",COL):
    cols=[(z['name'] if isinstance(z,dict) else z) for z in json.loads(cols)]; vc=next((i for i,z in enumerate(cols) if any(z.startswith(a) for a in AT)),None)
    if vc is None: continue
    at=next(a for a in AT if cols[vc].startswith(a))
    for row in json.loads(data):
        g=[z['raw'] for z in row['cells']]
        if len(g)<=vc: continue
        si=SB.get(g[1],g[1]); it=TB.get(g[2],g[2]); REG.setdefault(f'{si}|{it}|{at}',{}).setdefault(stem(t),set()).add(norm(str(g[vc])))
fails=[]; import mcpc
for mode in MODES:
    mcpc.GW='http://gateway:8800' if mode=='gateway' else f'http://rfprobe-gw-{mode}:8800'; agg=collections.defaultdict(lambda:[0,0,0,0]); ms=[]
    for x in Q:
        y=r.tool('search',query=x['q'],limit=6); res=y.get('results',[]); ms.append(r.ms); h=flat(judge(x,res))
        for g in('all','lang:'+x['lang'],'type:'+x['type'],'fmt:'+x['file'].rsplit('.',1)[1]): a=agg[g]; a[0]+=1; a[1]+=any(h[:1]); a[2]+=any(h[:5]); a[3]+=any(h[:6])
        if not any(h[:6]) and mode=='gateway': fails.append(dict(q=x['q'],file=x['file'],type=x['type'],got=[e['title'] for e in res]))
    ms.sort(); rep[mode]=dict(slices={g:dict(n=a[0],hit1=round(a[1]/a[0],3),hit5=round(a[2]/a[0],3),hit6=round(a[3]/a[0],3)) for g,a in sorted(agg.items())},ms_p50=round(ms[len(ms)//2]),ms_p95=round(ms[int(len(ms)*.95)])); print(mode,rep[mode]['slices']['all'],rep[mode]['ms_p50'],flush=True)
mcpc.GW='http://gateway:8800'
calc=[x for x in K['questions'] if x.get('op')=='sum' and x['file'] in ok_files]; cg=0; cb=[]
for x in calc:
    y=r.tool('table_query',document=T[x['file']][0],op='sum',column=x['column']); g=y.get('value')==x['value']; cg+=g; 
    if not g: cb.append([x['file'],x['value'],y])
L={}; 
for a,b,ty,cf in q(k,'SELECT a,b,type,conf FROM links'): L.setdefault(frozenset((a,b)),set()).add(ty)
idx={t:i for t,(h,i) in T.items()}; code={re.search(r'EQ-\d+',t)[0]:t for t in T if re.search(r'EQ-\d+',t) and not re.search('_v2|copy_of',t)}
P=collections.defaultdict(lambda:[0,0]); miss=[]; planted=set()
for a,b,ty in K['links']:
    b=code.get(b,b)
    if a not in idx or b not in idx or a==b: continue
    s=frozenset((idx[a],idx[b])); planted.add((s,ty)); got=L.get(s,set()); w={'references':{'references'},'version_of':{'version_of'},'duplicate':{'duplicate'}}[ty]; P[ty][0]+=1; g=bool(got&w); P[ty][1]+=g
    if not g: miss.append([a,b,ty,sorted(got)])
cnt=collections.Counter(t for v in L.values() for t in v); fp={ty:[sum(1 for s,v in L.items() if ty in v and (s,ty) not in planted),cnt[ty]] for ty in('references','version_of','duplicate')}
fpx=[[next(t for t,i in idx.items() if i==y) for y in s if y in idx.values()] for s,v in L.items() if 'references' in v and (s,'references') not in planted][:6]
o=dict(documents=len(T),questions=len(Q),search=rep,calc=dict(n=len(calc),exact=cg,wrong=cb[:5]),links=dict(planted={a:dict(n=b[0],found=b[1]) for a,b in P.items()},unplanted_of_type=fp,all_types=dict(cnt),missed=miss[:10],unplanted_examples=fpx),failed_questions=fails[:60]); json.dump(o,open(OUT,'w',encoding='utf8'),ensure_ascii=False,indent=1)
print(json.dumps({a:b for a,b in o.items() if a!='failed_questions'},ensure_ascii=False,indent=1)); print('failed',len(fails)); [print(f) for f in fails[:12]]
