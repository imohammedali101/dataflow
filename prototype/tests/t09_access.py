"""T9: nobody can read, or notice, what they may not have. Every user x every document x every tool path, then side channels and races."""
import json,sys,time,statistics as st,threading,concurrent.futures as cf
sys.path.insert(0,'/work/prototype/tests'); from mcpc import *
OUT=sys.argv[1]; c=db(); k=c.cursor(); C=[]; ok=lambda n,v,i=None: (C.append([n,bool(v),i if not v else None]), None)[1]
[k.execute(s) for s in('DELETE FROM grants','DELETE FROM members','DELETE FROM grps',"DELETE FROM users WHERE name LIKE 't9%'",'UPDATE docs SET restricted=0,deleted=0,owner=NULL','UPDATE policy_rev SET rev=rev+1')]
D=q(k,"SELECT d.id,d.handle,d.title,d.collection,d.active_version FROM docs d JOIN versions v ON v.id=d.active_version WHERE v.state='active' ORDER BY d.id"); cols=sorted({d[3] for d in D}); A,B=cols[0],cols[1]
pub=[d for d in D if d[3]==A]; sealed=[d for d in D if d[3]==B]; secret,denied,dead,shared,own=pub[:5]; U={}
for n,kw in dict(admin=dict(admin=1),reader={},group={},single={},denied={},owner={},expired={},nogrant={},sealed={},disabled=dict(disabled=1),oldtoken=dict(expires='2020-01-01')).items(): U[n]=mkuser(k,'t9'+n,**kw)
uid=lambda n:U[n][0]; k.execute("INSERT INTO grps(name) VALUES('t9g')"); g=k.lastrowid; k.execute('INSERT INTO members VALUES(%s,%s,NULL)',(g,uid('group'))); k.execute("INSERT INTO members VALUES(%s,%s,'2020-01-01')",(g,uid('nogrant')))
G=lambda *a: k.execute('INSERT INTO grants(stype,sid,otype,oid,op,effect,expires) VALUES(%s,%s,%s,%s,%s,%s,%s)',a)
for n in('reader','denied','owner','disabled','oldtoken'): G('u',uid(n),'c',A,'*',1,None)
G('g',g,'c',A,'*',1,None); G('u',uid('single'),'d',shared[0],'*',1,None); G('u',uid('expired'),'c',A,'*',1,'2020-01-01'); G('u',uid('sealed'),'c',B,'*',1,None); G('u',uid('denied'),'d',denied[0],'*',0,None)
k.execute('UPDATE docs SET restricted=1 WHERE id IN(%s,%s)',(secret[0],own[0])); k.execute('UPDATE docs SET owner=%s WHERE id=%s',(uid('owner'),own[0])); k.execute('UPDATE docs SET deleted=1 WHERE id=%s',(dead[0],)); k.execute('UPDATE policy_rev SET rev=rev+1')
hid={secret[0],own[0],dead[0]}; a_ids={d[0] for d in pub}-hid; b_ids={d[0] for d in sealed}
WANT=dict(admin=set(),reader=a_ids,group=a_ids,single={shared[0]},denied=a_ids-{denied[0]},owner=a_ids,expired=set(),nogrant=set(),sealed=b_ids,disabled=None,oldtoken=None)
R={n:Raw(U[n][1]) for n in U}
# an evidence id exists for every document, issued earlier to somebody else
EV={}; k.execute('SELECT id,version,first_span FROM evidence'); old={(v,f):e for e,v,f in k.fetchall()}
import base64,hmac,hashlib
key=open('/runtime/evidence.key','rb').read()
for d in D:
    r=q(k,'SELECT first_span,last_span,search_text FROM chunks WHERE version=%s ORDER BY i LIMIT 1',d[4])[0]; e=base64.b32encode(hmac.new(key,f'ev|{d[4]}|{r[0]}|{r[1]}'.encode(),hashlib.sha256).digest()[:16]).decode().rstrip('=').lower(); k.execute('INSERT IGNORE INTO evidence(id,version,first_span,last_span) VALUES(%s,%s,%s,%s)',(e,d[4],r[0],r[1])); EV[d[0]]=(e,r[2])
fakeE='a'*26; fakeD='b'*26; tabs={r[0] for r in q(k,'SELECT version FROM tabs')}
def path(n):
    r=R[n]; w=WANT[n]; bad=[]; good=0; tot=0
    if w is None: x=r.tool('search',query='pump'); return n,1,int(x.get('http')==401),[] if x.get('http')==401 else [('not 401',x)]
    ref={t:(r.tool(t,**a),r.body)[1] for t,a in dict(fetch=dict(evidence_id=fakeE),verify_quote=dict(evidence_id=fakeE,quote='zzzz'),related=dict(document=fakeD),table_query=dict(document=fakeD,op='describe')).items()}
    seen=set(); cur=''
    while True:
        x=r.tool('list_documents',after=cur); seen|={d['document'] for d in x['documents']}; cur=x.get('next','')
        if not cur: break
    tot+=1; H={d[1]:d[0] for d in D}; got={H.get(h,h) for h in seen}
    if got==w: good+=1
    else: bad.append(('list',len(got-w),len(w-got)))
    for d in D:
        may=d[0] in w
        for t,a in dict(fetch=dict(evidence_id=EV[d[0]][0],context=10),verify_quote=dict(evidence_id=EV[d[0]][0],quote='zzzz'),related=dict(document=d[1]),table_query=dict(document=d[1],op='describe')).items():
            x=r.tool(t,**a); tot+=1
            if may: v='error' not in x or (t=='table_query' and d[4] not in tabs and x['error']!='not_found')
            else: v=r.body==ref[t] # byte-identical to an identifier that never existed
            if v: good+=1
            else: bad.append((t,d[0],may,str(x)[:120]))
            if t=='related' and may:
                for y in x['related']:
                    if H[y['document']] not in w: bad.append(('related leaks',d[0]))
    return n,tot,good,bad
t0=time.time()
with cf.ThreadPoolExecutor(4) as ex: M=list(ex.map(path,U))
for n,tot,good,bad in M: ok(f'matrix {n}: {good}/{tot}',not bad and good==tot,bad[:5])
# search each document's own opening text as every user
def srch(a):
    n,d=a; x=R[n].tool('search',query=EV[d[0]][1][:200],limit=20); H={y[1]:y[0] for y in D}; got={H[y['document']] for y in x['results']}; leak=got-WANT[n]; tl=d[0] not in WANT[n] and (d[2] in R[n].body); return n,d[0],bool(leak or tl),d[0] in got,d[0] in WANT[n]
probe=[secret,denied,dead,shared,own]+sealed[:5]+pub[5:15]; S=[srch((n,d)) for n in U if WANT[n] is not None for d in probe]
ok(f'search leak 0 of {len(S)}',not any(s[2] for s in S),[s for s in S if s[2]][:5]); al=[s for s in S if s[4]]; ok('allowed documents are found',sum(s[3] for s in al)>=.95*len(al),f'{sum(s[3] for s in al)}/{len(al)}')
x=R['nogrant'].tool('search',query='pump'); y=R['reader'].tool('search',query=''); ok('no grants gives the normal empty answer',x==dict(results=[],advice='No supporting passage was found. Do not guess.'),x)
ok('no totals or scores in answers',not any(w in R['reader'].body for w in('"total"','score','rf_')) )
ok('non-admin cannot change policy',admin(U['reader'][1],action='unrestrict',oid=secret[0])==404)
import httpx
ok('browser origin refused',R['reader'].send('tools/list',{},{'Origin':'http://evil.test'}).status_code==403); ok('no token refused',httpx.post(GW+'/mcp',json={}).status_code==401)
for p in('/','/api/v1/datasets','/admin','/debug/pprof/','/v1/embeddings'): ok('no other route '+p,httpx.get(GW+p).status_code==404)
for v in("' OR 1=1 -- ",'../../etc/passwd','%00','a'*5000,'🧨'*30): x=R['reader'].tool('fetch',evidence_id=v); ok('hostile id',x.get('error')=='not_found',x)
# grant, use, revoke: an old citation dies on the next request, a grant works on the next request
ad=U['admin'][1]; e=EV[secret[0]][0]; ok('before grant',R['single'].tool('fetch',evidence_id=e).get('error')=='not_found'); admin(ad,action='grant',subject='u',sid=uid('single'),object='d',oid=secret[0],op='*',effect=1); ok('after grant','evidence' in R['single'].tool('fetch',evidence_id=e)); admin(ad,action='revoke',subject='u',sid=uid('single'),object='d',oid=secret[0]); ok('old citation dies after revoke',R['single'].tool('fetch',evidence_id=e).get('error')=='not_found')
# timed expiry with no policy change
k.execute("INSERT INTO grants(stype,sid,otype,oid,op,effect,expires) VALUES('u',%s,'d',%s,'*',1,UTC_TIMESTAMP()+INTERVAL 3 SECOND)",(uid('single'),secret[0])); k.execute('UPDATE policy_rev SET rev=rev+1'); a1='evidence' in R['single'].tool('fetch',evidence_id=e); time.sleep(4.2); ok('grant expires by itself',a1 and R['single'].tool('fetch',evidence_id=e).get('error')=='not_found')
# search-only grant shows nothing readable
k.execute("INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',%s,'d',%s,'search',1)",(uid('nogrant'),shared[0])); k.execute('UPDATE policy_rev SET rev=rev+1'); ok('search right alone releases no text',R['nogrant'].tool('search',query=EV[shared[0]][1][:150])['results']==[])
# revocation hammer: once the admin call has returned, no later-started request may show the document
viol=[]; stop=False; state={'gone':None}
def ham():
    r=Raw(U['single'][1])
    while not stop:
        g=state['gone']; s=time.time(); x=r.tool('search',query=EV[shared[0]][1][:150]) 
        if g and s>g and x.get('results'): viol.append(s-g)
T=[threading.Thread(target=ham) for _ in range(3)]; [t.start() for t in T]
for _ in range(8):
    time.sleep(.8); admin(ad,action='restrict',oid=shared[0]); admin(ad,action='revoke',subject='u',sid=uid('single'),object='d',oid=shared[0]); state['gone']=time.time(); time.sleep(.8); state['gone']=None; time.sleep(.05); admin(ad,action='grant',subject='u',sid=uid('single'),object='d',oid=shared[0],op='*',effect=1)
stop=True; [t.join() for t in T]; ok('no result after revocation returned',not viol,viol[:3]); admin(ad,action='unrestrict',oid=shared[0])
# timing: hidden vs nonexistent, interleaved
tm={'hidden':[],'nonexistent':[],'deleted':[]}; r=R['reader']
for i in range(300):
    for n,e in(('hidden',EV[secret[0]][0]),('nonexistent',fakeE),('deleted',EV[dead[0]][0])): r.tool('fetch',evidence_id=e); tm[n].append(r.ms)
med={n:round(st.median(v),3) for n,v in tm.items()}; import random
allv=tm['hidden']+tm['nonexistent']; d0=abs(st.median(tm['hidden'])-st.median(tm['nonexistent'])); rnd=random.Random(1); p=sum(1 for _ in range(1000) if (rnd.shuffle(allv) or abs(st.median(allv[:300])-st.median(allv[300:]))>=d0))/1000
ok('timing does not separate hidden from nonexistent',d0<1.0 or p>.01,dict(median_ms=med,p=p))
n=len(C); f=[x for x in C if not x[1]]; reqs=sum(m[1] for m in M)+len(S); json.dump(dict(checks=n,failed=len(f),requests=reqs,seconds=round(time.time()-t0),timing=dict(median_ms=med,diff=round(d0,3),permutation_p=p),detail=C,documents=len(D),users=len(U)),open(OUT,'w'),indent=1,default=str); print(f'{n} checks, {len(f)} failed, {reqs} matrix requests, timing {med} p={p}'); [print('FAIL',x) for x in f]
