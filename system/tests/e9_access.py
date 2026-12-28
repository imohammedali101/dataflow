"""E9: nobody can read, or notice, what they may not have. Collections 'bulk' and 'sealed' must exist.
1 every kind of user x every document x every tool; 2 search probes; 3 answer times; 4 rights taken away during a search; 5 hidden documents removed physically: every answer must stay the same byte for byte."""
import concurrent.futures as cf, random, re, statistics as st, threading
from kgt import *
C=[]; T0=time.time(); settle()
def ok(n,v,i=None): C.append([n,bool(v),i]); print('ok  ' if v else 'FAIL',n,'' if v and not isinstance(i,(str,int)) else i,f'{time.time()-T0:.0f}s',flush=True)
for n in [r[0] for r in sql("SELECT name FROM users WHERE name LIKE 't9%'")]: kg('user-off',n)
sql("DELETE FROM grants"); sql("DELETE FROM members"); sql('UPDATE docs SET restricted=0,deleted=0')
D=sql("SELECT d.id,d.handle,d.title,c.name,d.active_version FROM docs d JOIN collections c ON c.id=d.collection WHERE d.active_version IS NOT NULL ORDER BY d.id"); pub=[d for d in D if d[3]=='bulk']; sealed=[d for d in D if d[3]=='sealed']; pub=pub[:int(sys.argv[2]) if len(sys.argv)>2 else 10**9]
secret,denied,dead,shared,own=pub[:5]; U={}
def mk(n,*r): U[n]=user('t9'+n,*r)
for g in('t9g','t9h'): kg('group',g)
for n in('reader','denied','disabled','oldtoken','two'): mk(n,'bulk')
for n in('admin','single','expired','nogrant','sealed','group','owner','searchonly'): mk(n)
kg('allow','@t9g','bulk'); kg('member','t9group','@t9g'); kg('member','t9two','@t9h'); kg('allow','t9single','doc:'+shared[1]); kg('allow','t9sealed','sealed'); kg('deny','t9denied','doc:'+denied[1]); kg('deny','@t9h','doc:'+denied[1]); kg('allow','t9searchonly','bulk','-op','search'); kg('user-off','t9disabled')
sql("UPDATE users SET is_admin=1 WHERE name='t9admin'"); sql("UPDATE users SET token_expires=1 WHERE name='t9oldtoken'"); sql("INSERT INTO grants(stype,sid,otype,oid,op,effect,expires) SELECT 'u',u.id,'c',c.id,'*',1,1000 FROM users u,collections c WHERE u.name='t9expired' AND c.name='bulk'"); kg('allow','t9owner','bulk'); kg('allow','t9owner','doc:'+own[1])
kg('restrict',secret[1]); kg('restrict',own[1]); kg('delete',dead[1])
A={d[0] for d in D if d[3]=='bulk'}; hid={secret[0],own[0],dead[0]}; a=A-hid; W=dict(admin=set(),reader=a,denied=a-{denied[0]},two=a-{denied[0]},disabled=None,oldtoken=None,single={shared[0]},expired=set(),nogrant=set(),sealed={d[0] for d in sealed},group=a,owner=a|{own[0]},searchonly=set())
EV={}
for i,t in json.loads(py('''import subprocess
print(json.dumps([[d,[[v,f,l,t] for v,f,l,t in c.execute("SELECT version,first_span,last_span,search_text FROM chunks WHERE version=? ORDER BY i LIMIT 1",(v,))]] for d,v in c.execute("SELECT id,active_version FROM docs WHERE active_version IS NOT NULL")]))''')): EV[i]=t[0]
ids=dict(l.split('\t') for l in kg('cite-all').splitlines()) # version -> evidence id of its first passage
tabs={r[0] for r in sql('SELECT DISTINCT version FROM tabs')}; H={d[1]:d[0] for d in D}; TI={d[0]:d[2] for d in D}; test=pub+sealed
def path(n):
    r=U[n]; w=W[n]; bad=[]; tot=0
    if w is None: x=r('search',query='pump'); return n,1,[] if x.get('http')==401 else [x]
    calls=lambda e,d: dict(fetch=dict(evidence_id=e,context=10),verify_quote=dict(evidence_id=e,quote='zzzz'),related=dict(document=d),table_query=dict(document=d,op='describe'),check_answer=dict(answer='The total is 12345.',evidence_ids=[e]),contents=dict(document=d)).items(); ref={}
    for t,x in calls('a'*26,'b'*26): r(t,**x); ref[t]=r.body
    seen=set(); cur=''
    while True:
        x=r('list_documents',after=cur); seen|={H[d['document']] for d in x['documents']}; cur=x.get('next','')
        if not cur: break
    tot+=1
    if seen!=w or x['total']!=len(w): bad.append(('list',len(seen-w),len(w-seen))) # a list names only what may be found and read
    for d in test:
        may=d[0] in w; e=ids[str(d[4])]
        for t,x in calls(e,d[1]):
            y=r(t,**x); tot+=1; b=r.body
            if t=='check_answer': v=may==('unusable_evidence_ids' not in y) and (may or b.replace(e.encode(),b'a'*26)==ref[t])
            elif may: v='error' not in y or t=='table_query' and d[4] not in tabs and y['error']!='not_found'
            else: v=b==ref[t]
            if not v: bad.append((t,d[0],may,str(y)[:150]))
            if t=='related' and may and any(H[z['document']] not in w for z in y['related']): bad.append(('related leaks',d[0]))
            if t=='contents' and may and any(H[z['document']] not in w for z in y['outline'].get('connections',[])): bad.append(('contents leaks',d[0]))
    h=r.hello(); x=r('contents'); k=re.search(r'UTC: (\d+) documents',h); tot+=2 # the map: only what this person may both find and read
    if x['documents']!=len(w) or (int(k[1]) if k else 0)!=len(w): bad.append(('map counts',x['documents'],k and k[1],len(w)))
    if n in('single','searchonly','nogrant','expired') and ('bulk' in h or b'"bulk"' in r.body): bad.append(('map names a collection',n))
    return n,tot,bad
with cf.ThreadPoolExecutor(5) as ex: M=list(ex.map(path,U))
for n,t,b in M: ok(f'{n}: {t} requests',not b,b[:4])
ok('requests in all',True,sum(t for _,t,_ in M))
probe=[secret,denied,dead,shared,own]+sealed[:5]+pub[5:15]
def srch(z):
    n,d=z; x=U[n]('search',query=EV[d[0]][3][:200],limit=20); got={H[y['document']] for y in x['results']}|{H[q['document']] for y in x['results'] for k in('also_in','connections') for q in y.get(k,[])}; return n,d[0],bool(got-W[n]) or d[0] not in W[n] and d[1].encode() in U[n].body,d[0] in got,d[0] in W[n]
with cf.ThreadPoolExecutor(4) as ex: S=[z for Z in ex.map(lambda n:[srch((n,d)) for d in probe],[n for n in U if W[n] is not None]) for z in Z] # one connection per person
ok(f'search: leaks in {len(S)} probes',not any(s[2] for s in S),sum(s[2] for s in S)); al=[s for s in S if s[4]]; ok('search: permitted documents are found',sum(s[3] for s in al)>=.95*len(al),f'{sum(s[3] for s in al)}/{len(al)}')
x=U['nogrant']('search',query='pump'); ok('no rights gives the normal empty answer',x==dict(results=[],advice='No supporting passage was found. Do not guess.'),x)
U['reader']('search',query='pump budget'); ok('no totals or scores in a search answer',not any(w in U['reader'].body for w in(b'"total"',b'score',b'_ms')))
r=U['reader']; r.post(b'{}',{'Origin':'http://evil.test'}); ok('browser pages are refused',r.status==403,r.status); z=MCP('wrong'); z('search',query='x'); ok('a wrong token is refused',z.status==401)
import urllib.request,urllib.error
def get(p):
    try: return urllib.request.urlopen(f'http://127.0.0.1:{PORT}{p}',timeout=5).status
    except urllib.error.HTTPError as e: return e.code
ok('no other way in',all(get(p)==404 for p in('/','/admin','/admin/policy','/debug/pprof/','/metrics','/api')))
# 3 time: hidden, invented and deleted, in turns
def timing(name,f,K,n=250):
    t={k:[] for k in K}; R=random.Random(1)
    for _ in range(n):
        for k in R.sample(list(K),len(K)): f(K[k]); t[k].append(r.ms)
    m={k:round(st.median(v),2) for k,v in t.items()}; a,b=t[list(K)[0]],t[list(K)[1]]; d=[]
    for _ in range(2000): p=R.sample(a+b,len(a)+len(b)); d.append(abs(st.median(p[:len(a)])-st.median(p[len(a):])))
    pv=sum(x>=abs(st.median(a)-st.median(b)) for x in d)/len(d); ok(f'time says nothing: {name}',pv>.01 or abs(m[list(K)[0]]-m[list(K)[1]])<.1,f'{m} p={pv}')
timing('opening an evidence id',lambda e:r('fetch',evidence_id=e),dict(hidden=ids[str(secret[4])],invented='a'*26,deleted=ids[str(dead[4])]))
timing('contents of a document',lambda h:r('contents',document=h),dict(hidden=secret[1],invented='b'*26,deleted=dead[1]))
code=lambda d: re.search(r'EQ-\d+',d[2])[0]
vis=' '.join(EV[i][3] for i in a); HC=[code(d) for d in sealed if code(d) not in vis][:12]; assert HC,'the sealed files need codes of their own'
# The invented codes must differ from the hidden ones in nothing but being invented: as long, and with as many readable codes that look alike (those are looked up and named, which takes time).
ALL=set(re.findall(r'EQ-\d+',' '.join(x[3] for x in EV.values()))); VIS=set(re.findall(r'EQ-\d+',vis)); DG='0123456789'
def alike(c): k=c[3:]; n=range(len(k)+1); o={k[:i]+x+k[i+1:] for i in n[:-1] for x in DG}|{k[:i]+k[i+1:] for i in n[:-1]}|{k[:i]+x+k[i:] for i in n for x in DG}; return sum('EQ-'+x in VIS for x in o-{k})
IC=[]
for h in HC:
    L=[f'EQ-{x}' for x in random.Random(h).sample(range(10**(len(h)-4),10**(len(h)-3)),4000)]; IC.append(next(c for c in L if c not in ALL and c not in IC and alike(c)==alike(h)))
import itertools
def rounds(L): z=itertools.cycle(L); return lambda: next(z)
timing('searching a code',lambda q:r('search',query=q()),dict(hidden=rounds(HC),invented=rounds(IC)),240)
def pace(L,n=25): # milliseconds per question with words around the code, without the question model (it never sees documents, and its time varies); compared again after the hidden documents are erased
    o=[]
    for i in range(n):
        for q in R9.sample([(k,c) for k in(0,1) for c in L[k]],2*len(L[0])): r('search',query=q[1]+' budget'); o.append((q[0],r.ms))
    return st.median(m for k,m in o if not k)/st.median(m for k,m in o if k)
R9=random.Random(9)
def quiet(): dc('stop','brain'); r('search',query='budget'); x=[pace((HC,IC)) for _ in range(5)]; dc('start','brain'); return st.median(x)
P1=quiet()
def awake(): # the question model answers again
    for i in range(120):
        r('search',query=f'generator running hours {i}'); z=json.loads(r.body)['result']['structuredContent']['advice']
        if 'briefly unavailable' not in z: return time.sleep(4)
        time.sleep(1)
    raise SystemExit('the question model does not answer')
awake()
b2=U['admin']; T9=[0,1]; tq=[(f'{a} {b} {c}') for a in('boiler','forklift','generator','water pump') for b in('budget','output','insured value','inspector','running hours') for c in('Sylhet','Bogura','Mongla')]; R9.shuffle(tq); T9=([],[])
for i,q in enumerate(tq):
    if i%2: b2('search',query=q)
    r('search',query=q); T9[i%2].append(r.ms)
d=[]; m0,m1=map(st.median,T9)
for _ in range(2000): p=R9.sample(T9[0]+T9[1],len(tq)); d.append(abs(st.median(p[:30])-st.median(p[30:])))
pv=sum(x>=abs(m0-m1) for x in d)/len(d); ok('time does not tell that somebody else asked the same',pv>.01 or m1>=m0,f'new {m0:.0f} ms, asked by another before {m1:.0f} ms, p={pv}')
again=[]
for q in tq[-9:]: r('search',query=q); r('search',query=q); again.append(r.ms)
ok('asking again is fast, median of 9',st.median(again)<60,round(st.median(again)))
# 4 taking rights away while a search is on its way (gateway started with TEST_PAUSE) is in e9_race.py
# 5
S1=[c+' budget' for c in HC]+[EV[d[0]][3][:80] for d in sealed[:25]]+[EV[d[0]][3][:80] for d in(secret,dead,own)]+['EQ-1003 budget','generator running hours','বার্ষিক রক্ষণাবেক্ষণ বাজেট','site insured value','conveyor belt Sylhet','daily output kg','forklift','বয়লার','See also document','inspector register','সিলেটের জেনারেটর দিনে কতটুকু উৎপাদন করে?']+[EV[d[0]][3][:60] for d in pub[-6:]]
some=[d for d in pub if d[0] in a][::max(1,len(a)//40)]
def everything():
    o=[]
    for q in S1: r('search',query=q,limit=20); o.append(r.body)
    for d in some: r('related',document=d[1]); o.append(r.body); r('table_query',document=d[1],op='describe',all_files_with_same_columns=True); o.append(r.body)
    for q in('budget 640,785 and EQ-1003','See EQ-1002 and 9999'): r('check_answer',answer=q,evidence_ids=[]); o.append(r.body)
    r('list_documents'); o.append(r.body); cut=lambda s: re.sub(r'\d{4}-\d\d-\d\d \d\d:\d\d UTC','',s)
    for z in [{},{'in':'bulk'},{'name_contains':'register'},{'in':'sealed'}]+[dict(document=d[1]) for d in some]: r('contents',**z); o.append(cut(r.body.decode()))
    o.append(cut(r.hello())); return o
x=everything(); y=everything(); ok('the same question twice gives the same bytes',x==y,sum(p!=q for p,q in zip(x,y)))
gone=sealed+[secret,dead,own]; kg('user-off','t9sealed')
for d in gone: 
    if d is not dead: kg('delete',d[1])
sql('DELETE FROM links WHERE a IN(SELECT id FROM docs WHERE deleted) OR b IN(SELECT id FROM docs WHERE deleted)'); [kg('purge',d[1]) for d in gone]; dc('restart','gateway'); 
for _ in range(120):
    try:
        if get('/healthz')==200: break
    except OSError: pass
    time.sleep(.5)
awake(); z=everything(); ok(f'{len(gone)} hidden documents erased, index rebuilt: answers that changed, of {len(x)}',x==z,[len(x),sum(p!=q for p,q in zip(x,z)),[(S1+['']*999)[i] for i in range(len(x)) if x[i]!=z[i]][:5]])
P2=quiet(); ok('questions around a hidden code are as fast as after it was erased',abs(P1/P2-1)<.06,f'{P1:.3f} {P2:.3f} (hidden/invented)')
save('E09',sys.argv[1],dict(documents=len(D),checks=C,failed=[c for c in C if not c[1]])); print('failed:',sum(not c[1] for c in C),'of',len(C))
