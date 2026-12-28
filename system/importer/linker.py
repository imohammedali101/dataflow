"""Connects a new document to existing ones with rules, shared terms and existing vectors. No language model.
Every link stores its evidence. Candidates come from an indexed term table, so cost does not grow with the whole collection."""
import datetime, hashlib, json, re, struct, numpy as np
from chunker import norm
CODE=re.compile(r'(?<![\w-])[A-Z]{1,6}-(?:[A-Z0-9]{1,20}-){0,6}\d[A-Z0-9]{0,20}(?:-[A-Z0-9]{1,20}){0,6}(?![\w-])'); DECL=re.compile(r'(?:document|doc|contract|agreement|policy|report|invoice|ref(?:erence)?|চুক্তি|নথি|প্রতিবেদন)\s*(?:no|number|id|code|নম্বর|নং)?\s*[.:#]*\s*('+CODE.pattern+')',re.I)
NUM=re.compile(r'\d[\d,]*(?:\.\d+)?')
h8=lambda s: hashlib.blake2b(s.encode(),digest_size=8).digest()
P=np.random.default_rng(7).integers(1,2**61-1,size=(64,2),dtype=np.uint64)|1
def minhash(t):
    w=re.findall(r'\w+',t.lower()); n=max(1,len(w)-3); out=None
    for a in range(0,n,20000): # in parts, so that a very long table needs no more memory than a letter
        x=np.array([struct.unpack('<Q',h8(k))[0]>>3 for k in {' '.join(w[i:i+4]) for i in range(a,min(n,a+20000))}],dtype=np.uint64)
        with np.errstate(over='ignore'): m=(((x[:,None]*P[None,:,0])+P[None,:,1])>>np.uint64(17)).min(0)
        out=m if out is None else np.minimum(out,m)
    return out
def features(title,d,spans):
    """declared codes, mentioned codes, text signature, number-masked sentences, table keys"""
    full=norm('\n'.join(s['t'] for s in spans)); head=norm(title+' \n '+' '.join(s['t'] for s in spans[:6]))
    name=norm(title).replace('_',' '); own=set(CODE.findall(norm(next((s['t'] for s in spans if s['k']=='heading'),''))))
    # a document declares a code when the file name or its first heading carries it, or a phrase such as 'contract no.' names it near the top
    codes=set(CODE.findall(full))|set(CODE.findall(name)); decl=set(CODE.findall(name))|(own if len(own)==1 else set()) or {m[1].upper() for m in DECL.finditer(head)} # an invoice 'for contract no. 12' is not contract 12
    sent={}
    for s in spans:
        if s['k'] in('text','note'):
            for x in re.split(r'(?<=[।.!?])\s+',norm(s['t'])):
                n=NUM.findall(CODE.sub(' ',x))
                if n and len(x.split())>=5: sent.setdefault(NUM.sub('#',CODE.sub(lambda m:m[0].replace('-','_').translate(str.maketrans('0123456789','abcdefghij')),x)).lower(),{}).setdefault(tuple(map(plain,n)),x[:600])
    sent={k:(list(n),x) for k,v in sent.items() if len(v)==1 for n,x in v.items()} # a sentence that stands there with several numbers contradicts nothing
    cells={}; keys=set()
    for t in d['tables']:
        if len(t['columns'])<2: continue
        ks=[r['cells'][0]['raw'] for r in t['rows']]
        if len(set(ks))<max(2,.9*len(ks)): continue
        c0=norm(t['columns'][0]).lower(); keys|={(c0,x) for k in ks if (x:=norm(k).lower()) and not re.fullmatch(r'\d{1,4}',x)} # a running number connects nothing
        # of a very long table, the 2,000 rows whose keys have the smallest hash: two tables with the same keys then choose the same rows
        for r in t['rows'] if len(ks)<=2000 else [t['rows'][i] for i in sorted(sorted(range(len(ks)),key=lambda i:h8(norm(ks[i]).lower()))[:2000])]:
            for c,v in zip(t['columns'][1:],r['cells'][1:]):
                if v['num'] is not None and r['cells'][0]['raw'].strip(): cells[(norm(t['columns'][0]).lower(),norm(r['cells'][0]['raw']).lower(),norm(c).lower())]=v['num']
    numbers=set(); [numbers.update(whole(x)) for x in NUM.findall(CODE.sub(' ',norm(title.rsplit('.',1)[0])+' \n '+full))[:20000]]; first=next((norm(s['t']) for s in spans if s['k']=='heading'),'')
    card=dict(l=tongue(full),h=(name+' '+first)[:400].lower(),d=min(dates(' \n '.join(norm(s['t'])[:600] for s in spans[:8]))[:1],default=None),n=sorted(numbers) if len(numbers)<=400 else None,w=wording(full),k=len(keys),x=sorted(decl)[:20])
    return dict(card=card,keys=keys,codes=codes,decl=decl,lines=[s['t'] for s in spans if not s.get('hidden')],mh=minhash(full or title),sent=sent,cells=cells,stem=bare(title),title=title)
def plain(x):
    """1,250 and 1250.00 are the same number."""
    x=x.replace(',','').rstrip('.'); return x.rstrip('0').rstrip('.') if '.' in x else x
MARK=re.compile(r'~~|\d+(?:\.\d+)?|[^\W\d_](?:[\w\u0980-\u09ff]*)|[\u0980-\u09ff]+|[-+](?=\d)|(?<=\w)[-+](?!\w)|\((?=\d)|(?<=\d)%?\)|[%$€£৳₹¥<>=≠≤≥±~^°☐☑☒✓✔✗✘•/*⁰¹²³⁴-⁹₀-₉½¼¾]')
def wording(t):
    """A sum over the words, numbers and signs of a text. Spaces, separators and the way thousands are written do not count; signs, currencies, ticks, brackets around an amount and the vowel signs of Bangla do."""
    t=t.lower().translate({0x2212:'-',0x2010:'-',0x2011:'-',0x2012:'-',0x2013:'-'}); t=re.sub(r'(?<![\d,.])[1-9]\d{0,2}(?:,\d{2,3})*,\d{3}(?![\d,])',lambda m:m[0].replace(',',''),t); t=re.sub(r'(?<![\w.,])\.(?=\d)','0.',t); t=re.sub(r'(?<=\d),(?=\d)',' , ',t)
    t=re.sub(r'(?<=\()\s+(?=[\d-])|(?<=[\d%])\s+(?=[)%])|(?<![\w)])(?<=[-+])\s+(?=\d)','',t); return hashlib.blake2b(' '.join(re.findall(r'(?<=\d) , (?=\d)|'+MARK.pattern,t)).encode(),digest_size=12).hexdigest()
def terms(f):
    T=[('C',c,c) for c in f['codes']]+[('D',c,c) for c in f['decl']]+[('T',f['stem'],f['stem'][:190])]
    T+=[('B',f'{i}|'+f['mh'][i*4:i*4+4].tobytes().hex(),'') for i in range(16)]
    T+=[('S',k,json.dumps(v,ensure_ascii=False)) for k,v in list(f['sent'].items())[:400]]+[('V','|'.join(k),json.dumps([*k,v],ensure_ascii=False)) for k,v in list(f['cells'].items())[:4000]]+[('K','|'.join(k),k[1][:190]) for k in sorted(f['keys'],key=lambda k:h8('|'.join(k)))[:2000]]
    # numbers that hardly any other document has: a translation is found by them. Of many, those with the smallest hash, so that two documents choose the same
    T+=[('N',str(n),'') for n in sorted([n for n in f['card']['n'] or () if n>31 and not 1950<=n<=2050],key=lambda n:h8(str(n)))[:24]]+[('M','card',json.dumps(f['card'],ensure_ascii=False))]
    return T
KIN=30
def signs(R): return np.frombuffer(b''.join(R),dtype=np.uint64).reshape(-1,64)
def like(a,b): return bool((np.frombuffer(a,dtype=np.uint64)==np.frombuffer(b,dtype=np.uint64)).mean()>=.95)
MON={norm(m).lower():i for L in('january february march april may june july august september october november december','jan feb mar apr may jun jul aug sep oct nov dec','জানুয়ারি ফেব্রুয়ারি মার্চ এপ্রিল মে জুন জুলাই আগস্ট সেপ্টেম্বর অক্টোবর নভেম্বর ডিসেম্বর','জানুয়ারী ফেব্রুয়ারী') for i,m in enumerate(L.split(),1)}
def period(title):
    """Which years, months and quarters does a title name?"""
    t=norm(title).lower(); w=re.findall(r'[a-z]+\d?(?![a-z\d])|\d+|[\u0980-\u09ff]+',t.replace('_',' ')); y={x for x in w if re.fullmatch(r'(19|20)\d\d',x)}
    return y,{MON[x] for x in w if x in MON}|{int(m) for m in re.findall(r'(?:19|20)\d\d[-_ .](0[1-9]|1[0-2])(?!\d)',t)},{x for x in w if re.fullmatch('[qh][1-4]',x)}
def apart(a,b):
    """The report of January and that of February do not contradict each other."""
    return any(x and y and not x&y for x,y in zip(period(a),period(b)))
def whole(x):
    """The number that a text writes as 1,250 or 1250.00"""
    x=x.replace(',','').rstrip('.'); a,_,b=x.partition('.'); return [int(a)] if len(a)<16 and not b.strip('0') else []
def tongue(t): b=sum(map(len,re.findall('[\u0980-\u09ff]+',t))); return 'bn' if b and b>=sum(map(len,re.findall('[A-Za-z]+',t))) else 'xx'
MONTH='|'.join(sorted(MON,key=len,reverse=True)); DATE=re.compile(rf'(?<!\d)((?:19|20)\d\d)[-/._]?(0[1-9]|1[0-2])[-/._]?(0[1-9]|[12]\d|3[01])(?!\d)|(?<!\d)(\d{{1,2}})[-/.](\d{{1,2}})[-/.]((?:19|20)\d\d)(?!\d)|(?<!\d)(\d{{1,2}})(?:st|nd|rd|th|ই|শে|লা|রা|ঠা)?[ ,]+({MONTH})\.?[ ,]+((?:19|20)\d\d)|\b({MONTH})\.? (\d{{1,2}})(?:st|nd|rd|th)?,? ((?:19|20)\d\d)',re.I)
def dates(t):
    """Every full date in a text, in its order, as 2025-05-20. 5/6/2025 is the fifth of June, as it is written here."""
    o=[]
    for m in DATE.finditer(t):
        g=m.groups(); y,k,d=(g[0],g[1],g[2]) if g[0] else (g[5],g[4],g[3]) if g[5] else (g[8],MON[g[7].lower()],g[6]) if g[8] else (g[11],MON[g[9].lower()],g[10])
        try: o.append(datetime.date(int(y),int(k),int(d)).isoformat())
        except ValueError: pass
    return o
# 'old' and 'new' speak of the version only in brackets or at the end: New York is not newer than Dhaka
END=r'(?=\s*[)\]]|\s*$)'; RANK=((-1,re.compile(rf'(?<![a-z])(?:draft|obsolete|superseded|outdated|archived?|old{END})(?![a-z])|খসড়া|বাতিল|(?:পুরাতন|পুরনো){END}')),(1,re.compile(rf'(?<![a-z])(?:final|amended|revised|updated|new{END})(?![a-z])|সংশোধিত|চূড়ান্ত|হালনাগাদ|নতুন{END}')))
NAMEV=re.compile(r'(?<![a-z\d])(?:v|ver|version|rev|revision|সংস্করণ)[ ._-]*(\d+(?:\.\d+)*)(?!\d)')
def number_of(v):
    """2 and 2.0 are the same version; 220 is a voltage."""
    n=[int(x) for x in v.split('.') if len(x)<9]
    if len(n)<=v.count('.') or n[0]>99 and not 1990<=n[0]<=2100: return None
    while len(n)>1 and not n[-1]: n.pop()
    return tuple(n)
def bare(title):
    """A file name without what it says about its age."""
    t=norm(re.sub(r'\.\w{2,5}$','',title)).lower().replace('_',' '); t=NAMEV.sub(lambda m:' ' if number_of(m[1]) else m[0],DATE.sub(' ',t))
    for _,p in RANK: t=p.sub(' ',t)
    return ' '.join(re.findall(r'[\w\u0980-\u09ff]+',re.sub(r'(?<!\d)(?:19|20)\d\d(?:[-/]\d\d)?(?!\d)|\(\d+\)|(?<![a-z])(?:copy|signed|version|edition)(?![a-z])',' ',t)))
def label(title):
    """What a file name says about its age: version number, date, a word such as draft."""
    t=norm(re.sub(r'\.\w{2,5}$','',title)).lower().replace('_',' '); v=NAMEV.findall(t); d=dates(t); y=period(DATE.sub(' ',CODE.sub(' ',t.upper()).lower()))[0]
    return number_of(v[-1]) if v else None, d[-1] if d else None, max(y) if y and not d else None, sum(n for n,p in RANK if p.search(t))
def other_period(a,b):
    """Reports of two months or quarters are not two versions of one document. A full date in a name is the date of a version."""
    A,B=(period(DATE.sub(' ',norm(re.sub(r'\.\w{2,5}$','',x)).lower().replace('_',' ')))[1:] for x in(a,b)); return any(x and y and not x&y for x,y in zip(A,B))
def other_day(a,b):
    """Do two names carry different dates, months or years? Then equal rows in both are no copy: each stands for its own day."""
    A,B=label(a),label(b); return apart(a,b) or bool(A[1] and B[1] and A[1]!=B[1])
def newer(a,b,da,db,ma,mb):
    """Which of two versions is the later one: this (a), the other (b), or unclear? From the name, then the date in the text, then the date of the file. Says why."""
    if other_period(a,b): return {}
    A,B=label(a),label(b); S=[]; say=lambda x,y,why: S.append(('this' if x>y else 'other',why)) if x!=y else None
    old=lambda x: x[0] or (None if x[1] or x[2] or x[3] else (1,)) # a name that says nothing at all about its age is the first version
    if (A[0] or B[0]) and old(A) and old(B): say(old(A),old(B),'version number in the name')
    if A[1] and B[1]: say(A[1],B[1],'date in the name')
    elif A[2] and B[2]: say(A[2],B[2],'year in the name')
    if not S or A[3]*B[3]<0: say(A[3],B[3],'word in the name')
    if not S:
        if da and db: say(da,db,'date in the text')
        if ma and mb and abs(ma-mb)>60000: say(ma,mb,'date of the file')
    if not S: return {}
    # a version number or a word such as draft says that one takes the place of the other; a later date does not: the receipt of February does not replace that of January
    return dict(newer=S[0][0],because=S[0][1],**({'replaces':True} if ('number' in S[0][1] or 'word' in S[0][1]) and not(A[2] and B[2] and A[2]!=B[2]) else {})) if len({x for x,_ in S})==1 else dict(newer='unclear',because='; '.join(f"{w}: {'this one' if x=='this' else 'the other one'}" for x,w in S))
GENERAL=set('report contract agreement policy document invoice meeting minutes company limited record register list form note memo letter annual monthly weekly daily supply general rules file table copy version final draft from with this that চুক্তি প্রতিবেদন নীতিমালা নথি সভা রেজিস্টার তালিকা বিল চিঠি বার্ষিক মাসিক কোম্পানি'.split())
NAMED=re.compile(r"(?<=[a-z0-9,;)'] )[A-Z][a-z]{3,}")
def topic(x,h,g,coded):
    """Do two equal sentences with other numbers speak of the same thing? The rules of two contracts always sound alike: 'delivery within 30 days'.
    It must name something: a code, or a word that stands above both documents, or a name. Two documents with codes of their own speak of different things."""
    if CODE.search(x): return True
    if coded: return False
    w={y for y in re.findall(r'[a-z]{4,}|[\u0980-\u09ff]{3,}',x.lower())}-GENERAL-set(MON); up=set(re.findall(r'[a-z]{4,}|[\u0980-\u09ff]{3,}',h))&set(re.findall(r'[a-z]{4,}|[\u0980-\u09ff]{3,}',g))
    return bool(w&up) or any(y.lower() not in MON for y in NAMED.findall(x))
def lines(T): return {' '.join(t.split()):None for t in map(norm,T) if t}
def around(a,b):
    """Both texts from shortly before the place where they part."""
    i=next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b))); i=0 if i<120 else a.rfind(' ',0,i-60)+1; return [('…' if i else '')+x[i:i+240] for x in(a,b)]
def unlike(c,o,mine):
    """The first place where a copy is not the same."""
    R=[t for t, in c.execute('SELECT s.txt FROM docs d JOIN spans s ON s.version=d.active_version WHERE d.id=? AND NOT s.hidden ORDER BY s.i LIMIT 4000',(o,))]
    if len(R)==4000 or len(mine)>=4000: return {}
    A,B=lines(mine),lines(R); a=[x for x in A if x not in B]; b=[x for x in B if x not in A]
    if not a and not b: return {}
    m={NUM.sub('#',x).lower():x for x in b}; x=next((x for x in a if NUM.sub('#',x).lower() in m),None); return dict(zip(('this','other'),around(x,m[NUM.sub('#',x).lower()]) if x else around((a or [''])[0],(b or [''])[0])))
def find(c,doc,version,f,maxdf=200):
    """Work out the links of a new version. Only reads; save() writes. A single importer runs at a time, so nothing changes in between.
    A term that very many documents share says nothing about two of them. It is counted per collection and without restricted documents, so that
    a document someone may not see cannot switch off a link between two that they may see."""
    T={(k,h8(t)):v for k,t,v in terms(f)}; col={}; hidden=set(); kin=[]
    def look(k,keys,every=False):
        keys=list(keys); out={}; cnt={}
        for i in range(0,len(keys),500):
            q=keys[i:i+500]
            for h,o,v,cl,hid,gone in c.execute(f"SELECT f.h,f.doc,f.v,d.collection,d.restricted,d.deleted FROM ft f JOIN docs d ON d.id=f.doc AND d.active_version=f.version WHERE f.k=? AND f.h IN({','.join('?'*len(q))}) AND f.doc<>?",(k,*q,doc)): # a deleted document is linked as well, and counts as little as a hidden one: when it is taken back, its connections are there
                out.setdefault(h,[]).append((o,v)); col[o]=cl
                if hid or gone: hidden.add(o)
                else: cnt[h,cl]=cnt.get((h,cl),0)+1
        return {h:[x for x in r if every or cnt.get((h,col[x[0]]),0)<=maxdf] for h,r in out.items()}
    L={}; cards={}; me=f['card']
    def card(o):
        if o not in cards:
            r=c.execute("SELECT d.title,f.v,i.mtime FROM docs d LEFT JOIN ft f ON f.k='M' AND f.h=? AND f.version=d.active_version LEFT JOIN imports i ON i.collection=d.collection AND i.path=d.doc_key WHERE d.id=?",(h8('card'),o)).fetchone(); cards[o]=(r[0],json.loads(r[1]) if r[1] else {},r[2])
        return cards[o]
    def coded(o): x=set(card(o)[1].get('x') or ()); return bool(x and f['decl'] and not x&f['decl']) # both have codes of their own, and none in common
    def later(o):
        t,k,m=card(o); eq=bare(f['title'])==bare(t)
        if coded(o) or not eq and not f['decl']&set(k.get('x') or ()): return {}
        w=newer(f['title'],t,me['d'],k.get('d'),f.get('when'),m); eq or w.pop('replaces',0); return w # invoice and delivery note of one contract carry its number, and neither replaces the other
    closed={}
    def add(o,ty,c,why):
        if o in hidden and (o,ty) not in L: # closed documents have no say in how many there may be, so they have a limit of their own
            k=(ty,col[o]); closed[k]=closed.get(k,0)+1
            if closed[k]>KIN: return
        if (o,ty) not in L or L[o,ty][0]<c: L[o,ty]=(round(c,3),why)
    cand={o for r in look('B',[h for k,h in T if k=='B'],True).values() for o,_ in r}; same=set(); twins=[]
    stem={o for r in look('T',[h8(f['stem'])],True).values() for o,_ in r} if f['stem'] else set()
    rows={} # a price list in which most prices are new has little text in common with the old one, but the same articles
    if stem-cand and f['keys']:
        for r in look('K',[h for k,h in T if k=='K'],True).values():
            for o,_ in r:
                if o in stem: rows[o]=rows.get(o,0)+1
    if cand|stem:
        q=json.dumps(list(cand|stem))
        for o,m in c.execute("SELECT s.doc,s.mh FROM sig s JOIN docs d ON d.id=s.doc AND d.active_version=s.version WHERE s.doc IN(SELECT value FROM json_each(?))",(q,)):
            j=float((np.frombuffer(m,dtype=np.uint64)==f['mh']).mean()); st=o in stem and f['stem']
            if j>=.95: twins.append((o,m)); kin.append(('duplicate',j,o,dict(text_overlap=round(j,2))))
            elif st and (j>=.3 or rows.get(o,0)>=max(3,.5*len(f['keys'])) and later(o).get('replaces')): kin.append(('version_of',.5+j/2,o,dict(same_title=f['stem'],text_overlap=round(j,2))))
            elif j>=.6: kin.append(('near_duplicate',j,o,dict(text_overlap=round(j,2))))
    # thousands of copies must not make millions of links: the closest are kept, again counted per collection and without restricted documents
    old=c.execute("SELECT s.doc,s.mh FROM versions v JOIN sig s ON s.version=v.id WHERE v.state<>'active' AND v.state IN('superseded','sealed','purged') AND v.doc<>? AND length(s.mh)=512",(doc,)).fetchall() # what a document said before it was changed or erased for good is closed with it: only the likeness is still known
    if old: twins+=[x for x,j in zip(old,(signs(m for _,m in old)==f['mh']).mean(1)) if j>=.95]
    f['twins']=twins; n={}; compared={}
    def few(d,o,most): k=(col[o],o in hidden); d[k]=d.get(k,0)+1; return d[k]<=most # counted for each collection, and closed documents apart: they change nothing for the others
    for ty,j,o,w in sorted(kin,key=lambda x:(-x[1],x[2])):
        same.add(o)
        if j>=.6 and card(o)[1].get('w')==me['w']!=wording(''): ty='duplicate'; w=dict(text_overlap=w['text_overlap']) # the same words and numbers, only set out in another way
        if ty!='duplicate' and (other_period(f['title'],card(o)[0]) or ty=='near_duplicate' and coded(o)): continue # the same form filled in for another month or another thing
        if ty=='duplicate' and card(o)[1].get('w')!=me['w'] and few(compared,o,200) and (x:=unlike(c,o,f['lines'])): ty='changed_copy'; w=dict(w,**x,**({'other_day':True} if other_day(f['title'],card(o)[0]) else {}))
        if ty!='duplicate' and (j>=.95 or 'same_title' in w or f['decl']&set(card(o)[1].get('x') or ())): w=dict(w,**later(o))
        k=(ty,col[o])
        if n.get(k,0)<KIN: add(o,ty,j,w); n[k]=n.get(k,0)+(o not in hidden)
    # the same document in the other language: the same numbers, and a code in common or several rare numbers
    if me['n']:
        near={}; tried={}
        for h,r in look('N',[h for k,h in T if k=='N']).items():
            for o,_ in r: near[o]=near.get(o,0)+1
        shared={o for r in look('C',[h8(x) for x in f['codes']]).values() for o,_ in r}; A=set(me['n'])
        for o in sorted((shared|{o for o,m in near.items() if m>=3})-same,key=lambda o:(-near.get(o,0),o not in shared,o)):
            if not few(tried,o,60): continue
            k=card(o)[1]; B=set(k.get('n') or ())
            if k.get('l') in(None,me['l']) or other_period(f['title'],card(o)[0]): continue
            j=len(A&B)/max(1,len(A|B))
            if len(A&B)>=3 and j>=(.6 if o in shared else .75):
                w=dict(equal_numbers=len(A&B)); x,y=sorted(A-B),sorted(B-A)
                if x or y: w.update(numbers_only_in_this=x[:5],numbers_only_in_other=y[:5])
                add(o,'translation_of',.7+j/4,w)
    for h,r in look('D',[h8(c) for c in f['codes']-f['decl']]).items():
        [add(o,'references',.98,dict(code=v,direction='this document cites the other')) for o,v in r if (o,'translation_of') not in L]
    for h,r in look('C',[h8(c) for c in f['decl']]).items():
        [add(o,'references',.98,dict(code=v,direction='the other document cites this')) for o,v in r if o not in same and (o,'translation_of') not in L]
    sh={}
    for h,r in look('C',[h8(c) for c in f['codes']]).items():
        for o,v in r: sh.setdefault(o,[]).append(v)
    for o,v in sh.items():
        if (o,'references') not in L and (o,'translation_of') not in L and o not in same: add(o,'shares_codes',min(.95,.6+.1*len(v)),dict(codes=sorted(v)[:10]))
    names={}
    def differ(o,why,conf,text=None):
        if o not in same:
            if text and not topic(text,me['h'],card(o)[1].get('h',''),coded(o)): return
            if o not in names: names[o]=apart(f['title'],c.execute('SELECT title FROM docs WHERE id=?',(o,)).fetchone()[0])
            if names[o]: return
        add(o,'changed_value' if o in same else 'conflicts_with',conf,why)
    mine={h8(k):v for k,v in f['sent'].items()}
    for h,r in look('S',mine).items():
        for o,v in r:
                n,x=json.loads(v)
                if n!=list(mine[h][0]): differ(o,dict(zip(('this','other'),around(mine[h][1],x))),.8,x)
    mv={h8('|'.join(k)):(k,v) for k,v in f['cells'].items()}
    cell={}
    for h,r in look('V',mv).items():
        for o,v in r: cell.setdefault(o,[]).append((h,json.loads(v)))
    for o,X in cell.items(): # two tables contradict each other when they speak of the same things: most of what both say is equal, or the row has a code
        D=[(k,h) for h,k in X if k[3]!=mv[h][1]]; alike=len(D)*2<=len(X)
        for k,h in D:
            if o in same or not coded(o) and (alike and len(X)>2 or re.search(r'\d{3}|-\d',k[1]) and re.search(r'[^\W\d]',k[1])): differ(o,dict(row=k[1],column=k[2],this=mv[h][1],other=k[3]),.85)
    ko={}
    for h,r in look('K',[h for k,h in T if k=='K']).items():
        for o,v in r: ko.setdefault(o,[]).append(v)
    nk=sum(1 for k,_ in T if k=='K')
    for o,v in ko.items():
        if o not in same and len(v)>=3 and (len(v)/max(1,min(nk,card(o)[1].get('k') or nk))>=.5 or len(v)/max(1,nk,card(o)[1].get('k') or 0)>=.3): add(o,'joins_table',min(.95,.5+len(v)/max(1,nk)/2),dict(shared_keys=len(v),examples=sorted(v)[:5]))
    return T,L
INS='INSERT OR IGNORE INTO links(a,b,va,vb,type,conf,why) SELECT ?,?,?,active_version,?,?,? FROM docs WHERE id=?'
def save(c,doc,version,f,T,L):
    """Runs inside the caller's transaction."""
    c.execute('DELETE FROM ft WHERE version=?',(version,)); c.executemany('INSERT OR IGNORE INTO ft VALUES(?,?,?,?,?)',[(k,h,doc,version,v) for (k,h),v in T.items()])
    c.execute('INSERT OR REPLACE INTO sig(version,doc,mh,vec,n) VALUES(?,?,?,NULL,?)',(version,doc,f['mh'].tobytes(),len(f['codes'])))
    c.execute('DELETE FROM links WHERE a=? OR b=?',(doc,doc))
    c.executemany(INS,[(doc,o,version,ty,cf,json.dumps(w,ensure_ascii=False),o) for (o,ty),(cf,w) in L.items()])
