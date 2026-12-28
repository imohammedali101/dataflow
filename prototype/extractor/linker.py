"""THROWAWAY PROTOTYPE. Connects a new document to existing ones with rules, shared terms and existing vectors. No language model.
Every link stores its evidence. Candidates come from an indexed term table, so cost does not grow with the whole collection."""
import hashlib, json, re, struct, numpy as np
from chunker import norm
CODE=re.compile(r'(?<![\w-])[A-Z]{1,6}-(?:[A-Z0-9]+-)*\d[A-Z0-9]*(?:-[A-Z0-9]+)*(?![\w-])'); DECL=re.compile(r'(?:document|doc|contract|agreement|policy|report|invoice|ref(?:erence)?|চুক্তি|নথি|প্রতিবেদন)\s*(?:no|number|id|code|নম্বর|নং)?\s*[.:#]*\s*('+CODE.pattern+')',re.I)
VER=re.compile(r'[\s_-]*(?:\(?(?:v|ver|version|rev|revision)\.?\s*\d+(?:\.\d+)*\)?|final|draft|copy|\(\d+\)|20\d\d(?:-\d\d){0,2})\b',re.I); NUM=re.compile(r'\d[\d,]*(?:\.\d+)?')
h8=lambda s: hashlib.blake2b(s.encode(),digest_size=8).digest()
P=np.random.default_rng(7).integers(1,2**61-1,size=(64,2),dtype=np.uint64)|1
def minhash(t):
    w=re.findall(r'\w+',t.lower()); S={' '.join(w[i:i+4]) for i in range(max(1,len(w)-3))}
    x=np.array([struct.unpack('<Q',h8(s))[0]>>3 for s in S],dtype=np.uint64); 
    with np.errstate(over='ignore'): return (((x[:,None]*P[None,:,0])+P[None,:,1])>>np.uint64(17)).min(0)
def features(title,d,spans):
    """declared codes, mentioned codes, text signature, number-masked sentences, table keys"""
    full=norm('\n'.join(s['t'] for s in spans)); head=norm(title+' \n '+' '.join(s['t'] for s in spans[:6]))
    name=norm(title).replace('_',' '); own=set(CODE.findall(norm(next((s['t'] for s in spans if s['k']=='heading'),''))))
    # a document declares a code when the file name or its first heading carries it, or a phrase such as 'contract no.' names it near the top
    codes=set(CODE.findall(full))|set(CODE.findall(name)); decl={m[1].upper() for m in DECL.finditer(head)}|set(CODE.findall(name))|(own if len(own)==1 else set())
    sent={}
    for s in spans:
        if s['k'] in('text','note'):
            for x in re.split(r'(?<=[।.!?])\s+',norm(s['t'])):
                n=NUM.findall(CODE.sub(' ',x))
                if n and len(x.split())>=5: sent[NUM.sub('#',CODE.sub(lambda m:m[0].replace('-','_').translate(str.maketrans('0123456789','abcdefghij')),x)).lower()]=(n,x[:240])
    cells={}
    for t in d['tables']:
        if len(t['columns'])<2: continue
        ks=[r['cells'][0]['raw'] for r in t['rows']]
        if len(set(ks))<max(2,.9*len(ks)): continue
        for r in t['rows']:
            for c,v in zip(t['columns'][1:],r['cells'][1:]):
                if v['num'] is not None and r['cells'][0]['raw'].strip(): cells[(norm(t['columns'][0]).lower(),norm(r['cells'][0]['raw']).lower(),norm(c).lower())]=v['num']
    return dict(codes=codes,decl=decl,mh=minhash(full or title),sent=sent,cells=cells,stem=VER.sub('',re.sub(r'\.\w{2,5}$','',norm(title))).strip().lower(),title=title)
def terms(f):
    T=[('C',c,c) for c in f['codes']]+[('D',c,c) for c in f['decl']]+[('T',f['stem'],f['stem'][:190])]
    T+=[('B',f'{i}|'+f['mh'][i*4:i*4+4].tobytes().hex(),'') for i in range(16)]
    T+=[('S',k,json.dumps(v,ensure_ascii=False)) for k,v in list(f['sent'].items())[:400]]+[('V','|'.join(k),json.dumps([*k,v],ensure_ascii=False)) for k,v in list(f['cells'].items())[:4000]]+[('K','|'.join(k),k[1][:190]) for k in list({(a,b) for a,b,_ in f['cells']})[:2000]]
    return T
SCHEMA="""CREATE TABLE IF NOT EXISTS ft(k CHAR(1),h BINARY(8),doc INT,version INT,v TEXT,PRIMARY KEY(k,h,version),KEY(version));
CREATE TABLE IF NOT EXISTS sig(version INT PRIMARY KEY,doc INT,mh VARBINARY(512),vec MEDIUMBLOB,n INT,KEY(doc));"""
def link(cur,doc,version,f,vec,maxdf=400):
    """Insert this version's terms and write its links. Runs inside the caller's transaction."""
    cur.execute('DELETE FROM ft WHERE version=%s',(version,)); T={(k,h8(t)):v for k,t,v in terms(f)}
    cur.executemany('INSERT IGNORE INTO ft VALUES(%s,%s,%s,%s,%s)',[(k,h,doc,version,v) for (k,h),v in T.items()])
    cur.execute('REPLACE INTO sig VALUES(%s,%s,%s,%s,%s)',(version,doc,f['mh'].tobytes(),None if vec is None else vec.astype('<f4').tobytes(),len(f['codes'])))
    def look(k,keys):
        keys=list(keys); out={}
        for i in range(0,len(keys),500):
            q=keys[i:i+500]; cur.execute(f"SELECT f.h,f.doc,f.v FROM ft f JOIN docs d ON d.id=f.doc AND d.active_version=f.version AND NOT d.deleted WHERE f.k=%s AND f.h IN({','.join(['%s']*len(q))}) AND f.doc<>%s",(k,*q,doc))
            for h,o,v in cur.fetchall(): out.setdefault(h,[]).append((o,v))
        return out
    L={}
    def add(o,ty,c,why):
        if (o,ty) not in L or L[o,ty][0]<c: L[o,ty]=(round(c,3),why)
    cand={o for r in look('B',[h for k,h in T if k=='B']).values() for o,_ in r}; same=set()
    stem={o for r in look('T',[h8(f['stem'])]).values() for o,_ in r}
    if cand|stem:
        q=list(cand|stem); cur.execute(f"SELECT s.doc,s.mh,d.title FROM sig s JOIN docs d ON d.active_version=s.version WHERE s.doc IN({','.join(['%s']*len(q))})",q)
        for o,m,ti in cur.fetchall():
            j=float((np.frombuffer(m,dtype=np.uint64)==f['mh']).mean()); st=o in stem and f['stem']
            if j>=.95: add(o,'duplicate',j,dict(text_overlap=round(j,2))); same.add(o)
            elif st and j>=.3: add(o,'version_of',.5+j/2,dict(same_title=f['stem'],text_overlap=round(j,2))); same.add(o)
            elif j>=.6: add(o,'near_duplicate',j,dict(text_overlap=round(j,2))); same.add(o)
    for h,r in look('D',[h8(c) for c in f['codes']-f['decl']]).items():
        if len(r)<=maxdf: [add(o,'references',.98,dict(code=v,direction='this document cites the other')) for o,v in r]
    for h,r in look('C',[h8(c) for c in f['decl']]).items():
        if len(r)<=400: [add(o,'references',.98,dict(code=v,direction='the other document cites this')) for o,v in r if o not in same]
    sh={}
    for h,r in look('C',[h8(c) for c in f['codes']]).items():
        if len(r)<=maxdf:
            for o,v in r: sh.setdefault(o,[]).append(v)
    for o,v in sh.items():
        if (o,'references') not in L and o not in same: add(o,'shares_codes',min(.95,.6+.1*len(v)),dict(codes=sorted(v)[:10]))
    mine={h8(k):v for k,v in f['sent'].items()}
    for h,r in look('S',mine).items():
        if len(r)<=maxdf:
            for o,v in r:
                n,x=json.loads(v)
                if n!=list(mine[h][0]): add(o,'changed_value' if o in same else 'conflicts_with',.8,dict(this=mine[h][1],other=x))
    mv={h8('|'.join(k)):(k,v) for k,v in f['cells'].items()}
    for h,r in look('V',mv).items():
        if len(r)<=maxdf:
            for o,v in r:
                *k,x=json.loads(v)
                if x!=mv[h][1]: add(o,'changed_value' if o in same else 'conflicts_with',.85,dict(row=k[1],column=k[2],this=mv[h][1],other=x))
    ko={}
    for h,r in look('K',[h for k,h in T if k=='K']).items():
        for o,v in r: ko.setdefault(o,[]).append(v)
    nk=sum(1 for k,_ in T if k=='K')
    for o,v in ko.items():
        if o not in same and len(v)>=3 and len(v)/max(1,nk)>=.3: add(o,'joins_table',min(.95,.5+len(v)/nk/2),dict(shared_keys=len(v),examples=sorted(v)[:5]))
    if vec is not None:
        cur.execute('SELECT s.doc,s.vec FROM sig s JOIN docs d ON d.active_version=s.version WHERE s.doc<>%s AND s.vec IS NOT NULL',(doc,)); R=cur.fetchall()
        if R:
            M=np.frombuffer(b''.join(r[1] for r in R),dtype='<f4').reshape(len(R),-1); s=M@vec
            for i in np.argsort(-s)[:20]: # store more than is shown: the gateway keeps the first 3 the reader may see, so a hidden document never takes a visible slot
                if s[i]>=.80 and R[i][0] not in same: add(R[i][0],'similar',float(s[i]),dict(similarity=round(float(s[i]),3)))
    cur.execute('DELETE FROM links WHERE a=%s OR b=%s',(doc,doc))
    cur.executemany('INSERT IGNORE INTO links(a,b,va,vb,type,conf,why) SELECT %s,%s,%s,active_version,%s,%s,%s FROM docs WHERE id=%s',[(doc,o,version,ty,c,json.dumps(w,ensure_ascii=False),o) for (o,ty),(c,w) in L.items()])
    return L
