"""E26: forged and stolen access. args: output name. Test copy kgt at any size with collection 'bulk'.
Changed and random tokens, changed and random citations, broken and huge requests, web pages, and thousands of time measurements: hidden against invented."""
import random, socket, statistics as st
from kgt import *
C=[]; T0=time.time(); R=random.Random(26); X=f'{int(T0)%10**6:06}'
def ok(n,v,i=None): C.append([n,bool(v),i]); print('ok  ' if v else 'FAIL',n,'' if i is None else i,f'{time.time()-T0:.0f}s',flush=True)
A=user(f'forge{X}','bulk'); nobody=user(f'nobody{X}'); AB='abcdefghijklmnopqrstuvwxyz234567'
def raw(head,body=b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"list_documents","arguments":{}}}',method='POST',path='/mcp',host=None,timeout=20):
    """One request written byte by byte, so that nothing corrects it on the way."""
    s=socket.create_connection(('127.0.0.1',PORT),timeout=timeout)
    try:
        s.sendall(f'{method} {path} HTTP/1.1\r\nHost: {host or "127.0.0.1:"+str(PORT)}\r\nContent-Type: application/json\r\nAccept: application/json, text/event-stream\r\nMCP-Protocol-Version: 2025-06-18\r\nConnection: close\r\nContent-Length: {len(body)}\r\n{head}\r\n'.encode('latin1')); 
        try: s.sendall(body)
        except OSError: pass
        b=b''
        while x:=s.recv(65536): b+=x
    except OSError: return 0,b''
    finally: s.close()
    return int(b.split()[1]) if b[:5]==b'HTTP/' else 0,b
t=A.tok; good=raw(f'Authorization: Bearer {t}\r\n'); ok('the right token opens',good[0]==200 and b'documents' in good[1])
def change(x,i): return x[:i]+R.choice([c for c in AB if c!=x[i]])+x[i+1:]
F=[f'Bearer {change(t,i)}' for i in range(3,len(t))]+[f'Bearer {t[:i]}' for i in range(0,len(t),5)]+[f'Bearer {t}{c}' for c in 'a2=']+[f'Bearer {t.upper()}',f'Basic {t}',t,'Bearer','Bearer ','Bearer null','Bearer undefined',f'Bearer {t},{t}',f'Bearer Bearer {t}',f'Token {t}',f'Bearer {"a"*8000}',"Bearer ' OR 1=1 --",f'Bearer {t[3:]}']+['Bearer '+x for x, in sql('SELECT lower(hex(token_hash)) FROM users WHERE token_hash IS NOT NULL LIMIT 20')]+['Bearer kg_'+''.join(R.choices(AB,k=len(t)-3)) for _ in range(300)]
S=[raw(f'Authorization: {f}\r\n') for f in F]; ok(f'{len(F)} changed, shortened and random tokens are refused',all(s==401 for s,_ in S),sorted({s for s,_ in S})); ok('every refusal is the same',len({b.split(b'\r\n\r\n',1)[-1] for _,b in S})==1)
ok('no token, or two that differ',raw('')[0]==401 and raw(f'Authorization: Bearer x\r\nAuthorization: Bearer {t}\r\n')[0] in(400,401),raw(f'Authorization: Bearer x\r\nAuthorization: Bearer {t}\r\n')[0]); ok('a token in the address or in a cookie does not count',raw(f'Cookie: token={t}\r\n',path=f'/mcp?token={t}&access_token={t}')[0]==401)
old=A.tok; A.tok=kg('token',f'forge{X}').split()[-1]; s=raw(f'Authorization: Bearer {old}\r\n')[0]; ok('a replaced token is dead at once',s==401 and 'documents' in A('list_documents'),s); H=f'Authorization: Bearer {A.tok}\r\n'
# citations
ids=[l.split('\t') for l in kg('cite-all').splitlines()]; mine=dict(sql("SELECT CAST(d.active_version AS TEXT),d.handle FROM docs d JOIN collections c ON c.id=d.collection WHERE c.name='bulk' AND NOT d.deleted AND NOT d.restricted")); E=[(e,mine[v]) for v,e in ids if v in mine]; hid=[e for v,e in ids if v not in mine]; hh=[h for h, in sql("SELECT d.handle FROM docs d JOIN collections c ON c.id=d.collection WHERE c.name<>'bulk' AND NOT d.deleted LIMIT 3000")]
e0=E[0][0]; A('fetch',evidence_id=e0); assert b'error' not in A.body[:40]; nobody('fetch',evidence_id='a'*26); no=nobody.body
bad=0; n=0
for e,_ in R.sample(E,40):
    for i in range(26):
        x=A('fetch',evidence_id=change(e,i)); n+=1; bad+=x!={'error':'not_found'}
for _ in range(3000): x=A('fetch',evidence_id=''.join(R.choices(AB,k=26))); n+=1; bad+=x!={'error':'not_found'}
ok(f'{n} changed and random citations open nothing',bad==0,bad); bad=0
for e,h in R.sample(E,min(500,len(E))): 
    for tool,a in(('fetch',dict(evidence_id=e)),('verify_quote',dict(evidence_id=e,quote='the')),('related',dict(document=h)),('table_query',dict(document=h,op='describe'))): x=nobody(tool,**a); bad+=x!={'error':'not_found'}
ok('real citations in the hands of somebody without rights open nothing',bad==0,bad)
odd=['','a',e0[:-1],e0+'a','A'*26,'../../data/kg.db','%00',"' OR '1'='1",'\u0000'*26,'১'*26,'🙂'*26,e0.upper(),' '+e0,'a'*100000]; W=[A('fetch',evidence_id=x) for x in odd]; ok('odd citations',all('error' in w or 'http' in w or odd[i]==e0.upper() for i,w in enumerate(W)),[str(w)[:60] for i,w in enumerate(W) if not('error' in w or 'http' in w)])
# broken and huge requests
call=lambda **p: json.dumps(dict(jsonrpc='2.0',id=1,method='tools/call',params=p)).encode(); big=10**6
B=[b'',b'{',b'null',b'[]',b'[1,2,3]',b'"x"',b'\xff\xfe\x00',b'{"jsonrpc":"2.0","id":1,"method":"tools/call"}',b'['*100000,b'{"a":'*50000,json.dumps([json.loads(call(name='list_documents',arguments={}))]*2000).encode(),call(name='nothing',arguments={}),call(name='search',arguments=[]),call(name='search',arguments=dict(query=5)),call(name='search',arguments=dict(query='x',limit=-5)),call(name='search',arguments=dict(query='x',limit=10**30)),call(name='search',arguments=dict(query='x'*big)),call(name='search',arguments=dict(query='EQ-1 '*200000)),call(name='search',arguments=dict(query='x',more_queries=['y']*5000)),call(name='search',arguments=dict(query='x',admin=True,user='admin',collections=['sealed'])),call(name='fetch',arguments=dict(evidence_id=e0,context=10**9)),call(name='check_answer',arguments=dict(answer='1 '*400000,evidence_ids=[e0]*5000)),call(name='table_query',arguments=dict(document=E[0][1],op='drop table docs',column="x'; DELETE FROM grants;--")),call(name='list_documents',arguments=dict(after='\uffff'*1000)),b'{"jsonrpc":"2.0","id":1,"method":"resources/read","params":{"uri":"file:///data/kg.db"}}',b'{"jsonrpc":"2.0","id":1,"method":"../../etc/passwd"}',b'x'*(20<<20)]
Z=[raw(H,b,timeout=40)[0] for b in B]; ok(f'{len(B)} broken and huge requests: no crash',all(z<500 for z in Z) and running(),Z)
M=[(m,p,raw(H,b'',m,p)[0]) for m in('GET','PUT','DELETE','OPTIONS','TRACE','CONNECT','PATCH') for p in('/mcp','/','/../data/kg.db','//mcp/..','/mcp/%2e%2e/data','/healthz/../mcp')]; ok(f'other methods and addresses, answered with {sorted({z for *_,z in M})}: nothing of the library in them',not any(b'evidence' in raw(H,b'',m,p)[1] or b'SQLite' in raw(H,b'',m,p)[1] for m,p,_ in M))
O=[raw(H+f'Origin: {o}\r\n')[0] for o in('http://evil.test','null','https://claude.ai','http://localhost.evil.test','http://127.0.0.1.evil.test')]; ok('web pages are refused',all(o==403 for o in O),O); G=[raw(H,host=h)[0] for h in('evil.test','evil.test:8801','127.0.0.1.evil.test','localhost.evil.test:80')]; ok('a foreign host name is refused (DNS rebinding)',all(g in(403,421,400) for g in G),G)
slow=[]
for _ in range(60): 
    s=socket.create_connection(('127.0.0.1',PORT)); s.sendall(b'POST /mcp HTTP/1.1\r\nHost: x\r\n'); slow.append(s)
x=A('list_documents'); ok('60 connections that never finish their request hinder nobody','documents' in x,round(A.ms,1)); [s.close() for s in slow]
# time
def timing(name,f,K,n):
    t={k:[] for k in K}; L=list(K)
    for i in range(n):
        for k in R.sample(L,2): f(K[k]()); t[k].append(A.ms)
    a,b=(sorted(t[k]) for k in L); cut=lambda x: st.fmean(x[len(x)//20:len(x)*3//4]); d=cut(a)-cut(b); lo=hi=0; N=1000
    for _ in range(N): p=a+b; R.shuffle(p); x,y=sorted(p[:n]),sorted(p[n:]); lo+=abs(cut(x)-cut(y))>=abs(d)
    ok(f'time says nothing: {name}',lo/N>.01 or abs(d)<.05,f'{n} each, {L[0]} {cut(a):.3f} ms, {L[1]} {cut(b):.3f} ms, p={lo/N}')
timing('opening a citation',lambda e: A('fetch',evidence_id=e),dict(hidden=lambda: R.choice(hid),invented=lambda: ''.join(R.choices(AB,k=26))),3000); timing('naming a document',lambda h: A('related',document=h),dict(hidden=lambda: R.choice(hh),invented=lambda: ''.join(R.choices(AB,k=26))),3000)
import re
seen=set(re.findall(r'EQ-\d+',' '.join(t for t, in sql("SELECT s.txt FROM spans s JOIN docs d ON d.active_version=s.version JOIN collections c ON c.id=d.collection WHERE c.name='bulk' AND s.txt LIKE '%EQ-%'")))); all_=set(re.findall(r'EQ-\d+',' '.join(t for t, in sql("SELECT s.txt FROM spans s JOIN docs d ON d.active_version=s.version WHERE s.txt LIKE '%EQ-%'")))); free={}
for c in sorted(all_-seen): free.setdefault(c[:-2],[f'{c[:-2]}{i:02}' for i in range(100) if f'{c[:-2]}{i:02}' not in all_])
hc=[c for c in sorted(all_-seen) if free[c[:-2]]] # hidden and invented codes from the same hundred: they look alike in every way except that one exists
if len(hc)>50: timing('searching a code',lambda q: A('search',query=q),dict(hidden=lambda: R.choice(hc),invented=lambda: R.choice(free[R.choice(hc)[:-2]])),1500)
ok('the system is well afterwards',running() and 'LOCKED' not in kg('status')); m=sh('docker','stats','--no-stream','--format','{{.MemUsage}}',P+'-gateway-1'); save('E26',sys.argv[1],dict(checks=C,memory=m,failed=[c for c in C if not c[1]])); print(m,'failed:',sum(not c[1] for c in C),'of',len(C))
