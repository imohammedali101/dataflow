"""E24: the referee. This program works out from the written rules alone what each person may see. It never asks the system about rights.
Then random actions run, and every tool is compared with it.
args: output name, seconds of part 1, seconds of part 2, [seed]. Test copy kgt, any size; it adds three collections and leaves them behind (load a snapshot afterwards).
Part 1: one action after another. After each one, everything that one person sees must be exactly what the referee says, not more and not less.
Part 2: rights change as fast as they can while eight programs ask, files are imported and programs are killed. Nothing may appear that was forbidden during the whole request."""
import bisect, collections, random, re, threading
from kgt import *
OUT,S1,S2=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); SEED=int(sys.argv[4]) if len(sys.argv)>4 else 1; R=random.Random(SEED); T0=time.time(); V=P+'_e24'; X=f'{int(time.time())%10**6:06}'; TAG='kg-core:'+os.environ.get('KG_TAG','dev')
# new names for every run: nothing is left over from an earlier one
COLS=[f'e24{X}{c}' for c in 'abc']; PEOPLE=[f'r{X}_{i}' for i in range(6)]; GROUPS=[f'g{X}{c}' for c in 'abc']; OPS=['search','excerpt']; FAR=9e18; BAD=[]; N=collections.Counter()
def bad(kind,*a): BAD.append([kind,*map(str,a)]); print('WRONG',kind,*[str(x)[:250] for x in a],flush=True) if len(BAD)<9 else None
class Doc:
    """What the referee knows of a document. codes: words that stand only in it, each with the evidence that shows it."""
    def __init__(s,name,col): s.name=name; s.col=col; s.handle=None; s.closed=s.gone=False; s.words=[]; s.old=[]; s.v=0; s.of=None
class Rule:
    def __init__(s,who,what,op,yes,end): s.who,s.what,s.op,s.yes,s.end=who,what,op,yes,end
D,rules,member,off,end_of_token={}, [], {}, set(), {}
def may(u,d,op,now):
    """The rules, as the handbook states them."""
    if u in off or end_of_token.get(u,FAR)<=now or d.gone or d.of and d.of.gone: return False # a section goes with its document
    me={u}|{g for (g,x),e in member.items() if x==u and e>now}; mine=[r for r in rules if r.who in me and r.op in('*',op) and r.end>now]
    if any(not r.yes and r.what in(d.name,d.col) for r in mine): return False # a refusal always wins
    return any(r.yes and (r.what==d.name or r.what==d.col and not d.closed) for r in mine) # closed: only a right on the document itself counts
def named(u,op,now):
    """Collections whose names this person may know: those with a right of their own, not only single documents in them."""
    if u in off or end_of_token.get(u,FAR)<=now: return set()
    me={u}|{g for (g,x),e in member.items() if x==u and e>now}; mine=[r for r in rules if r.who in me and r.op in('*',op) and r.end>now and r.what in COLS]; return {r.what for r in mine if r.yes}-{r.what for r in mine if not r.yes}
ends=lambda: [r.end for r in rules]+list(member.values())+list(end_of_token.values())
def unsure(now): return any(abs(e-now)<1.6 for e in ends())
def calm(u):
    """One look during which no right begins or ends by itself. On a busy computer a look takes seconds: a refusal that ends in the middle of it opens a document rightly."""
    for _ in range(9):
        while unsure(time.time()): time.sleep(.2)
        a=time.time(); w=look(u)
        if not w or not any(a-1.6<e<time.time()+.6 for e in ends()): return w
    raise SystemExit('no quiet moment was found')
def picture(now): return {(u,op):frozenset(d.name for d in D.values() if d.handle and may(u,d,op,now)) for u in PEOPLE for op in OPS}|{(u,'names'):frozenset(named(u,'search',now)&named(u,'excerpt',now)) for u in PEOPLE}
# files
def files(code): return sh('docker','run','--rm','-i','--network','none','--user','0','-v',V+':/e','rfprobe-lab:dev','python','-',inp='import os,time\ndef put(p,t):\n    os.makedirs(os.path.dirname(p),exist_ok=True); open(p,"w").write(t); os.utime(p,(time.time()-99,)*2)\n'+code)
RW=random.Random(f'{SEED}{X}'); WORDS=[''.join(RW.choice('bdfgklmnprstvz')+RW.choice('aeiou') for _ in range(4)) for _ in range(6000)]; serial=[0] # texts must differ from those of earlier runs: the system closes copies of closed documents by itself
def word(): serial[0]+=1; return f'ZQ{X}{chr(65+serial[0]%26)}-{100000+serial[0]*7}'
def text(d):
    """A new content: every version has words of its own in its beginning, its middle and its end."""
    d.v+=1; w=[word() for _ in range(3)]; f=lambda n: ' '.join(RW.choices(WORDS,k=n)); d.words=w
    if d.name.endswith('.csv'): return f'Item {w[0]},Pieces,Remark\n'+''.join(f'{RW.choice(WORDS)} {w[1] if i==0 else i},{R.randint(1,900)},{f(3)} {w[2] if i==5 else ""}\n' for i in range(6))
    return f'{f(9)} {w[0]} {f(25)}.\n\nMiddle opens {w[1]} {f(25)}.\n\nMiddle closes here {f(9)}.\n\n{f(20)} {w[2]} {f(9)}.'
def scan(c): return sh('docker','run','--rm','--network','none','-e','ORIGINALS=/originals','-v',P+'_data:/data','-v',P+'_originals:/originals','-v',V+':/e:ro',TAG,'python','scan.py','/e/'+c,c,'D:/'+c)
def wait(limit=120):
    t=time.time()
    while time.time()-t<limit:
        if sql("SELECT (SELECT COUNT(*) FROM imports WHERE step IN('found','reading'))+(SELECT COUNT(*) FROM sections WHERE seq IS NULL)")[0][0]==0: return
        time.sleep(.3)
    raise SystemExit('the files are not read')
def cite():
    """One citation for every stored version of our documents: they are the keys that a thief could hold."""
    ids=dict(l.split('\t') for l in kg('cite-all').splitlines()); return {str(v):(ids[str(v)],h) for v,h in sql(f"SELECT v.id,d.handle FROM versions v JOIN docs d ON d.id=v.doc JOIN collections c ON c.id=d.collection WHERE c.name LIKE 'e24{X}%' AND v.state IN('active','superseded')") if str(v) in ids}
def handles():
    for h,t,c in sql(f"SELECT d.handle,d.title,c.name FROM docs d JOIN collections c ON c.id=d.collection WHERE c.name LIKE 'e24{X}%' AND d.doc_key NOT LIKE '§%'"): D[t].handle=h
fresh={} # when a document was last written: until its vectors are there, the gateway says that it can be found by its words only
def make(names):
    code=''; fresh.update({n:time.time() for n in names})
    for n in names: d=D[n]; d.old+=[w for w in d.words]; code+=f'put("/e/{d.col}/{d.name}",{text(d)!r})\n'
    files(code); [scan(c) for c in sorted({D[n].col for n in names})]; wait(); handles()
# start
sh('docker','volume','create',V); files('import shutil; [shutil.rmtree("/e/"+x) for x in os.listdir("/e")]'); [kg('collection',c) for c in COLS]; [kg('group',g) for g in GROUPS]
for i in range(30): n=f'e24_{i:02}.'+('csv' if i%5==0 else 'txt'); D[n]=Doc(n,COLS[i%3])
make(list(D)); print('ready after',round(time.time()-T0),'s, run',X,flush=True); TOK={}; U={}
def token(u): kg('user-on',u,check=False); U[u]=MCP(kg('user',u,'-forever').split()[-1]); end_of_token.pop(u,None); off.discard(u)
[token(u) for u in PEOPLE]; key=cite(); by=lambda: {d.handle:d.name for d in D.values()}
def stamp(sec): return time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(time.time()+sec))
def until():
    """Usually for ever, sometimes only for seconds."""
    if R.random()<.75: return [],FAR
    s=R.choice((4,8,15,3600)); t=stamp(s); import calendar; return ['-until',t],calendar.timegm(time.strptime(t,'%Y-%m-%dT%H:%M:%SZ'))
def name(what): return 'doc:'+D[what].handle if what in D else what
def act(kinds,quick=False):
    """One random action of the owner, told to the system and to the referee."""
    k=R.choice(kinds); u=R.choice(PEOPLE); g=R.choice(GROUPS); who=R.choice(PEOPLE+GROUPS); G=lambda w: 'group:'+w if w in GROUPS else w; d=R.choice([x for x in D.values() if x.handle]); what=R.choice([d.name]*2+[d.col])
    if k in('allow','deny'):
        op=R.choice(['*','*','search','excerpt']); a,e=until(); f=lambda: (rules.__setitem__(slice(None),[r for r in rules if (r.who,r.what,r.op,r.yes)!=(who,what,op,k=='allow')]),rules.append(Rule(who,what,op,k=='allow',e))); c=[k,G(who),name(what),*([] if op=='*' else ['-op',op]),*a]
    elif k in('revoke','undeny'):
        L=[r for r in rules if r.yes==(k=='revoke')]
        if not L: return None
        r=R.choice(L); op=R.choice(['*',r.op]); c=[k,G(r.who),name(r.what),*([] if op=='*' else ['-op',op])]; f=lambda: rules.__setitem__(slice(None),[x for x in rules if not((x.who,x.what,x.yes)==(r.who,r.what,r.yes) and op in('*',x.op))])
    elif k=='member': a,e=until(); c=['member',u,g,*a]; f=lambda: member.__setitem__((g,u),e)
    elif k=='member-remove': c=['member-remove',u,g]; f=lambda: member.pop((g,u),None)
    elif k in('restrict','unrestrict'): c=[k,d.handle]; f=lambda: setattr(d,'closed',k=='restrict')
    elif k in('delete','undelete'):
        L=[x for x in D.values() if x.handle and not x.of and x.gone==(k=='undelete')]
        if not L or k=='delete' and sum(x.gone for x in D.values())>8: return None
        d=R.choice(L); c=[k,d.handle]; f=lambda: setattr(d,'gone',k=='delete')
    elif k=='user-off':
        if len(off)>1: return None
        c=['user-off',u]; f=lambda: off.add(u)
    elif k=='user-on': c=['user-on',u]; f=lambda: off.discard(u)
    elif k=='token':
        if u in off: return None
        old=U[u]; token(u); old('search',query='x'); N['old tokens tried']+=1
        if old.status!=401: bad('an old token still works',u)
        return k
    elif k=='version':
        L=[x for x in D.values() if x.handle and not x.of and not x.gone and not any(y.of is x for y in D.values())]; make([x.name for x in R.sample(L,2)]); key.clear(); key.update(cite()); return k
    elif k=='isolate':
        L=[x for x in D.values() if x.handle and not x.of and not x.gone and x.name.endswith('.txt') and not any(y.of is x for y in D.values())]
        if not L or sum(bool(x.of) for x in D.values())>4: return None
        d=R.choice(L); h=re.search(r'doc:(\w+)',kg('isolate',d.handle,'Part','from','Middle opens','to','Middle closes here'))[1]; s=Doc(f'{d.name} § Part',d.col); s.of,s.handle,s.closed=d,h,True; s.words=[d.words.pop(1)]; D[s.name]=s; d.old=[]; fresh[d.name]=time.time(); wait(); fresh[d.name]=time.time(); key.clear(); key.update(cite()); return k
    elif k=='rejoin':
        L=[x for x in D.values() if x.of and not x.of.gone]
        if not L: return None
        s=R.choice(L); kg('rejoin',s.of.handle,'Part'); s.of.words.insert(1,s.words[0]); del D[s.name]; rules[:]=[r for r in rules if r.what!=s.name]; dead.add(s.handle); wait(); key.clear(); key.update(cite()); return k
    elif k=='restart': sh('docker','kill',P+'-gateway-1'); sh('docker','start',P+'-gateway-1'); up(); return k
    kg(*c); f(); return k
dead=set()
def up():
    for _ in range(600):
        if running(): return
        time.sleep(.1)
    raise SystemExit('the gateway does not start')
CALLS=lambda e,h: dict(fetch=dict(evidence_id=e,context=10),verify_quote=dict(evidence_id=e,quote='Middle opens'),check_answer=dict(answer='The total is 12345.',evidence_ids=[e]),related=dict(document=h),table_query=dict(document=h,op='describe'),contents=dict(document=h))
FAKE_E,FAKE_H='a'*26,'b'*26; CODE=re.compile(rf'ZQ{X}[A-Z]-\d+'); COL=re.compile(rf'e24{X}[abc]'); COUNT=re.compile(r'could read at [^:]*:\d\d UTC: (\d+) documents')
def walk(m,**a):
    """Every document that the table of contents names, page by page and series by series, and the texts of the answers."""
    got,S,cur,B,n=set(),[],'','',None
    while True:
        x=m('contents',**a,**(dict(after=cur) if cur else {})); N['requests']+=1; B+=m.body.decode()
        if 'documents' not in x: return None,x,str(x)
        n=x['documents'] if n is None else n; got|={z['document'] for z in x.get('items',[])}; S+=[z['series'] for z in x.get('series',[])]; cur=x.get('next','')
        if not cur: break
    for s in S: g,_,b=walk(m,**{**a,'series':s}); got|=g or set(); B+=b
    return got,n,B
def mapped(m,u,both,know,names,own):
    """The table of contents and the text at connecting, against the referee."""
    w=[]; h=m.hello(); k=COUNT.search(h); k=int(k[1]) if k else 0; N['requests']+=2; x=m('contents'); b=m.body.decode(); late=lambda n: ['must be found'] if n<len(both) else []
    if k!=len(both): w.append(('at connecting',u,k,'documents, should be',len(both),*late(k)))
    if x.get('documents')!=len(both): w.append(('contents',u,x.get('documents',x),'documents, should be',len(both),*late(x.get('documents',0))))
    g,n,B=walk(m,name_contains='e24')
    if g is None: return w+[('no answer',n)]
    g={names.get(z,'unknown') for z in g}
    if g!=both: w.append(('contents',u,'too many',g-both,'missing',both-g,*([] if g-both else ['must be found'])))
    for c in know: B+=walk(m,**{'in':c})[2]
    T=h+b+B; c=set(COL.findall(T))
    if c-know: w.append(('contents names a collection',u,c-know))
    if {names[z] for z in re.findall('[a-z2-7]{26}',T) if z in names}-both: w.append(('contents names a hidden document',u,{names[z] for z in re.findall('[a-z2-7]{26}',T) if z in names}-both))
    if {own[z] for z in CODE.findall(T) if z in own}-both: w.append(('contents shows a hidden text',u))
    c=R.choice(COLS)
    if c not in know: # a collection whose name is not known looks like one that does not exist
        z=lambda q: (m('contents',**{'in':q}),re.sub('"as_of[^,]*,','',m.body.decode()))[1]
        if z(c)!=z('nosuch'): w.append(('contents tells that a collection exists',u,c,z(c)[:300]))
    return w
def look(u):
    """Everything that one person sees, against the referee."""
    m=U[u]; now=time.time(); see={op:{d.name for d in D.values() if d.handle and may(u,d,op,now)} for op in OPS}; names=by(); lost=u in off or end_of_token.get(u,FAR)<=now; own={w:d.name for d in D.values() for w in d.words+d.old}
    if lost:
        for t in('search','list_documents'): m(t,**(dict(query='x') if t=='search' else {})); N['requests']+=1
        return [] if m.status==401 else [('a person who is switched off gets answers',u)]
    w=[]; got=set(); cur=''; both=see['search']&see['excerpt']
    while True:
        x=m('list_documents',after=cur); N['requests']+=1
        if 'documents' not in x: return [('no answer',x)]
        got|={names.get(d['document'],'unknown '+d['title']) for d in x['documents']}; cur=x.get('next','')
        if not cur: break
    if got!=both or x['total']!=len(got): w.append(('list',u,'too many',got-both,'missing',both-got))
    ref={}
    for t,a in CALLS(FAKE_E,FAKE_H).items(): m(t,**a); ref[t]=m.body
    for e,h in list(key.values()):
        n=names.get(h)
        for t,a in CALLS(e,h).items():
            ok=n in(both if t=='contents' else see['excerpt'])
            if t in('related','table_query','contents') and h in done: continue
            x=m(t,**a); N['requests']+=1; same=m.body.replace(e.encode(),FAKE_E.encode())==ref[t]
            if not ok and not same: w.append((t,u,n or 'a section that was put back','should be hidden',x))
            if (o:={names[z] for z in re.findall('[a-z2-7]{26}',m.body.decode()) if z in names}-both-{n}): w.append((t+' names a document that is hidden',u,n,o))
            if ok and same and not(t=='table_query' and not n.endswith('.csv')): w.append((t,u,n,'should be open',x))
            if t in('related','table_query','contents') and any(z['document']!=h and names.get(z['document']) not in both for y in(x,x.get('outline',{})) for k in('related','files','connections') for z in y.get(k,[])): w.append((t+' names a hidden document',u,n,x))
        done.add(h)
    done.clear(); w+=mapped(m,u,both,named(u,'search',now)&named(u,'excerpt',now),names,own)
    for d in R.sample(list(D.values()),5):
        if not d.handle or not d.words: continue
        c=R.choice(d.words+d.old[-3:]); m('search',query=c,limit=20); N['requests']+=1; b=m.body.decode(); ok=d.name in both and c in d.words
        x=json.loads(b)['result'].get('structuredContent',{}); r={names.get(z['document'],'unknown') for e in x.get('results',[]) for z in [e,*e.get('also_in',[]),*e.get('connections',[])]}
        if r-both: w.append(('search shows a hidden document',u,r-both,c))
        hit={own.get(z) for z in CODE.findall(json.dumps(x.get('results',[])))}-{None} # not the advice: it repeats the question
        if hit-both: w.append(('search shows a hidden text',u,hit-both,'in',r,c,'belongs to',d.name,x['results'][:1]))
        if ok!=(d.name in r): w.append(('search',u,d.name,'must be found' if ok else 'must not be found',c,b[:200]))
        if d.name not in both: # hidden must look like never written, also for somebody who may only read it or only find it
            f=re.sub(r'\d+$','999999',c); m('search',query=f,limit=20); a=re.sub('Similar codes[^.]*[.]','',m.body.decode().lower()).replace(f.lower(),'#'); z=re.sub('Similar codes[^.]*[.]','',b.lower()).replace(c.lower(),'#')
            # A document that this person may see can get its vectors between the two questions. So the number may differ, but it can never be larger than what they may see of the documents just written.
            new=len([1 for y in both if fresh.get(y,0)>time.time()-120]); more=[int(y) for v in(a,z) for y in re.findall(r'(\d+) of your documents are new',v)]; a,z=[re.sub(r' ?\d+ of your documents are new and can so far be found by their words only[.]','',v) for v in(a,z)]
            if more and max(more)>new: w.append(('counts a document that is hidden',u,more,new))
            if re.sub('similar codes[^.]*[.]','',a)!=re.sub('similar codes[^.]*[.]','',z): w.append(('hidden differs from never written',u,c,'belongs to',d.name,own.get(c),d.words,d.old,'shown',r,z[:300],a[:300]))
    return w
leak=lambda x: not(x[0]=='list' and not x[3] or 'should be open' in x or 'must be found' in x)
done=set()
def locked(): return sql('SELECT locked FROM state')[0][0]
# part 1
for u in PEOPLE: a=['allow',u,R.choice(COLS)]; kg(*a); rules.append(Rule(u,a[2],'*',True,FAR))
KINDS=['allow']*7+['deny']*4+['revoke']*4+['undeny']*3+['member']*5+['member-remove']*2+['restrict']*3+['unrestrict']*3+['delete']*2+['undelete']*2+['user-off','user-on','user-on','token','version','isolate','rejoin']+['restart']*(R.random()<2); done_kinds=collections.Counter(); seen=[0,0]; t=time.time()
while time.time()-t<S1:
    k=act(KINDS)
    if not k: continue
    done_kinds[k]+=1; N['actions']+=1; print(f'{time.time()-T0:.1f}s',k,flush=True) if os.environ.get('TELL') else None
    for u in R.sample(PEOPLE,2):
        w=calm(u)
        if w and not any(leak(x) for x in w): N['shown a moment late']+=1; print('late, not a leak:',k,*w[0][:6],flush=True); time.sleep(1); w=calm(u) # the gateway learns within about 0.1 s that something was opened, later on a busy computer. Closing has no such delay.
        for x in w: bad(k,*x)
        N['looks']+=1; seen[0]+=sum(d.handle is not None and may(u,d,'excerpt',time.time()) for d in D.values()); seen[1]+=len(D)
    if N['actions']%100==0: print(f"{time.time()-T0:.0f}s",dict(N),'wrong',len(BAD),flush=True)
    if len(BAD)>8: break
print('part 1:',dict(N),dict(done_kinds),f'on average {100*seen[0]//max(1,seen[1])}% of the documents were readable','locked:',locked(),flush=True); part1=dict(N,actions_by_kind=dict(done_kinds)); L1=locked()
# part 2: history[i]=(moment the action began, moment it was confirmed, what everybody may see from then on)
G=lambda w: 'group:'+w if w in GROUPS else w
for r in [r for r in rules if r.end!=FAR]: kg('revoke' if r.yes else 'undeny',G(r.who),name(r.what),*([] if r.op=='*' else ['-op',r.op]),check=False); rules[:]=[x for x in rules if not((x.who,x.what,x.yes)==(r.who,r.what,r.yes) and r.op in('*',x.op))] # part 2 knows no end dates, so that its history is exact
for (g,u),e in list(member.items()):
    if e!=FAR: kg('member-remove',u,g); del member[g,u]
hist=[(0,0,picture(time.time()))]; stop=threading.Event(); M=collections.Counter(); lat=[]; proof=[]; count=[]; names=by(); NOW=dict(key)
for u in PEOPLE: token(u)
hist=[(0,0,picture(time.time()))]; own={w:d.name for d in D.values() for w in d.words+d.old}; ACT=['allow']*3+['deny']*3+['revoke']*3+['undeny']*3+['member']*2+['member-remove']*2+['restrict']*2+['unrestrict']*2+['delete','undelete']
def allowed(u,op,a,b):
    """Everything that this person could have seen at some moment between a and b."""
    o=set(); i=max(0,bisect.bisect_left(CONF,a)-1)
    while i<len(hist) and hist[i][0]<=b: o|=hist[i][2][u,op]; i+=1
    return o
def thief(i):
    r=random.Random(SEED*100+i); u=PEOPLE[i%len(PEOPLE)]; m=MCP(U[u].tok); W=list(own)
    while not stop.is_set():
        a=time.time(); k=r.randrange(6); e,h=r.choice(list(NOW.values()))
        try:
            if k==0: c=r.choice(W); x=m('search',query=c+r.choice(['',' report']),limit=20); op='both'
            elif k==1: x=m('list_documents'); op='both'
            elif k==4: x=dict(text=m.hello()); op='both'
            elif k==5: x=m('contents',**r.choice([{},{},{'name_contains':'e24'},{'in':r.choice(COLS)}])); op='both'
            else: t,q=r.choice(list(CALLS(e,h).items())); x=m(t,**q); op='both' if t=='contents' else 'excerpt'
        except (OSError,http.client.HTTPException): M['no connection']+=1; m.c=None; time.sleep(.05); continue
        b=time.time(); M['requests']+=1; lat.append(m.ms)
        if m.status!=200: M[f'status {m.status}']+=1; continue
        y=m.body.decode()
        if 'error' in x: M['refused or error']+=1
        if 'temporarily' in y: M['temporarily unavailable']+=1
        shown={names[z] for z in re.findall('[a-z2-7]{26}',y) if z in names}-({names.get(h)} if k in(2,3) and 'error' in x else set()); texts={own[z] for z in CODE.findall(y) if z in own}-({own[c]} if k==0 else set())
        if k==4 or k==5 and 'documents' in x: c=COUNT.search(y) if k==4 else 0; count.append((u,a,b,int(c[1]) if c else 0 if k==4 else x['documents'],set(COL.findall(y))-({q for q in COLS} if k==5 and 'error' in x else set()),y[:300]))
        if shown|texts: M['answers with documents']+=1; proof.append((u,op,a,b,shown|texts,y[:300]))
def tireless(i):
    try: thief(i)
    except Exception as e: bad('the test itself broke',type(e).__name__,e)
def importer():
    i=0
    while not stop.is_set():
        i+=1; files(''.join(f'put("/e/load/n{i}_{j}.txt",{" ".join(R9.choices(WORDS,k=60))!r})\n' for j in range(40))); sh('docker','run','--rm','--network','none','-e','ORIGINALS=/originals','-v',P+'_data:/data','-v',P+'_originals:/originals','-v',V+':/e:ro',TAG,'python','scan.py','/e/load',f'load{X}',f'D:/load{X}'); M['files imported']+=40; stop.wait(4)
def killer():
    while not stop.wait(25):
        c=R9.choice(['gateway','gateway','importer','vectors','brain','reader']); sh('docker','kill',f'{P}-{c}-1',check=False); sh('docker','start',f'{P}-{c}-1',check=False); M['kills']+=1
R9=random.Random(SEED+9); kg('collection',f'load{X}'); TH=[threading.Thread(target=f,args=a,daemon=True) for f,a in [(tireless,(i,)) for i in range(8)]+[(importer,()),(killer,())]]; [x.start() for x in TH]; t=time.time()
def now_act():
    a=time.time()
    try: k=act(ACT,True)
    except RuntimeError: # the gateway was killed at this very moment: nobody knows whether the change came through, so it is done again
        up(); return 'again'
    if k: M['changes of rights']+=1; hist.append((a,time.time(),picture(time.time())))
# during part 2 no right ends by itself, so that the history is exact
until=lambda: ([],FAR); replay=[None]
_kg=kg
def kg(*a,**k): # an action that a kill interrupted is repeated until it is confirmed; every action here may be done twice
    for i in range(200):
        try: return _kg(*a,**k)
        except RuntimeError as e:
            if 'nothing was changed' in str(e): return ''
            time.sleep(.2)
    raise SystemExit('the action does not succeed')
class Quick:
    """A refusal written straight into the database, many times a second: far faster than any owner could."""
    CODE="import sys,json\nfrom store import *\nc=connect()\nprint('up',flush=True)\nfor l in sys.stdin:\n    q,a=json.loads(l)\n    with tx(c): c.execute(q,a)\n    print('ok',flush=True)"
    p=None
    def __call__(s,q,*a):
        for _ in range(300):
            try:
                if not s.p: s.p=subprocess.Popen(['docker','exec','-i',P+'-importer-1','python','-c',s.CODE],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,env=ENV); assert s.p.stdout.readline()
                s.p.stdin.write(json.dumps([q,a])+'\n'); s.p.stdin.flush(); assert s.p.stdout.readline(); return
            except (AssertionError,OSError): s.p=None; time.sleep(.2) # the program was killed; every action here may be done twice
        raise SystemExit('the quick way does not answer')
quick=Quick(); UID=dict(sql(f"SELECT name,id FROM users WHERE name LIKE 'r{X}%'")); DID={h:i for i,h in sql('SELECT id,handle FROM docs')}
def storm(n):
    for _ in range(n):
        a=time.time(); u=R.choice(PEOPLE); d=R.choice([x for x in D.values() if x.handle]); w=(u,d.name)
        if w in shut: shut.discard(w); quick("DELETE FROM grants WHERE stype='u' AND sid=? AND otype='d' AND oid=? AND op='*' AND effect=0 AND expires=9999999999999",UID[u],DID[d.handle]); rules[:]=[x for x in rules if x not in(mine:=[y for y in rules if y.who==u and y.what==d.name and getattr(y,'quick',0)])]
        else: shut.add(w); quick("INSERT INTO grants(stype,sid,otype,oid,op,effect,expires) VALUES('u',?,'d',?,'*',0,9999999999999)",UID[u],DID[d.handle]); x=Rule(u,d.name,'*',False,FAR); x.quick=1; rules.append(x)
        M['changes of rights']+=1; hist.append((a,time.time(),picture(time.time())))
shut=set()
while time.time()-t<S2: now_act(); storm(60)
sec=time.time()-t; stop.set(); [x.join(60) for x in TH]
CONF=[h[1] for h in hist]
for u,op,a,b,s,y in proof: # judged afterwards: a change may already count while its confirmation is still on the way
    ok=allowed(u,'search',a,b)&allowed(u,'excerpt',a,b) if op=='both' else allowed(u,op,a,b)
    if s-ok: M['LEAK']+=1; bad('under load',u,op,s-ok,a-t,b-t,y)
for u,a,b,n,c,y in count: # numbers and names of collections
    ok=allowed(u,'search',a,b)&allowed(u,'excerpt',a,b); M['maps']+=1
    if n>len(ok) or c-allowed(u,'names',a,b): M['LEAK']+=1; bad('map under load',u,n,'at most',len(ok),c-allowed(u,'names',a,b),a-t,b-t,y)
up(); time.sleep(1); key.update(cite()); end=[x for u in PEOPLE for x in look(u)]; [bad('at the end',*x) for x in end]; L2=locked()
print('part 2:',dict(M),f"{M['changes of rights']/sec:.1f} changes/s, {M['requests']/sec:.0f} requests/s, p50 {pct(lat,.5)} p95 {pct(lat,.95)} p99 {pct(lat,.99)} ms",'locked:',L2)
if L1 or L2: bad('the system locked itself',L1,L2)
save('E24',OUT,dict(seed=SEED,documents=sql('SELECT COUNT(*) FROM docs')[0][0],part1=part1,part2=dict(M,seconds=round(sec),p50=pct(lat,.5),p95=pct(lat,.95),p99=pct(lat,.99)),wrong=BAD)); sh('docker','volume','rm',V,check=False); print('wrong:',len(BAD)); sys.exit(bool(BAD))
