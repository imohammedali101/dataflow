"""E28: every fault that the third independent review found, as a test that must fail if it comes back. Own copy of the system: KG_PROJECT=kgr KG_PORT=8807, filled anew each time (see all.sh): copies of what an earlier run has closed would be closed too, as they should be. args: output name"""
from kgt import *
import re,socket,threading,random
C=[]; T0=time.time(); TAG=os.environ.get('KG_TAG','dev'); IMG='kg-core:'+TAG; GW='kg-gateway:'+TAG; V=P+'_e28'; X=f'{int(T0)%1000000}'
def ok(n,v,i=None): C.append([n,bool(v),None if v else str(i)[:500]]); print('ok  ' if v else 'FAIL',n,'' if v else str(i)[:500],f'{time.time()-T0:.0f}s',flush=True)
def part(f):
    if len(sys.argv)>2 and f.__name__ not in sys.argv[2:]: return
    try: f()
    except Exception as e: ok(f.__name__+' ran',False,f'{type(e).__name__}: {e}')
    ok(f.__name__+': the system is not locked',sql('SELECT locked FROM state')[0][0] is None)
def tool(c,code): return sh('docker','run','--rm','-i','--network','none','--user','0','-v',V+':/e',IMG,'python','-',inp=f'import os,time,sys\nos.makedirs("/e/{c}",exist_ok=True); os.chdir("/e/{c}"); sys.path.insert(0,"/app")\n'+'''def W(n,t,ago=99): open(n,"w",encoding="utf8",newline="").write(t); old(n,ago)
def old(n,ago=60): os.utime(n,(time.time()-ago,)*2)
'''+code)
def scan(c): return sh('docker','run','--rm','--network','none','-e','ORIGINALS=/originals','-v',P+'_data:/data','-v',P+'_originals:/originals','-v',V+':/e:ro',IMG,'python','scan.py','/e/'+c,c,'D:/'+c)
def wait(limit=200):
    t=time.time()
    while time.time()-t<limit:
        if sql("SELECT (SELECT COUNT(*) FROM imports WHERE step IN('found','reading'))+(SELECT COUNT(*) FROM sections WHERE seq IS NULL AND doc IN(SELECT d.id FROM docs d JOIN imports i ON i.collection=d.collection AND i.path=d.doc_key WHERE i.step='done'))")[0][0]==0: time.sleep(.6); return
        time.sleep(.3)
    raise SystemExit('not settled')
def put(c,code): tool(c,code); scan(c); wait()
hd=lambda c,n: sql('SELECT handle FROM docs WHERE doc_key=?',f'D:/{c}/{n}')[0][0]
state=lambda c,n: sql("SELECT i.step,d.restricted,i.err FROM imports i LEFT JOIN docs d ON d.collection=i.collection AND d.doc_key=i.path WHERE i.path=?",f'D:/{c}/{n}')[0]
def hits(m,w): r=m('search',query=w,limit=20); return [x['title'] for x in r['results'] if w.lower() in x['text'].lower()]
def found(m,w): # as soon as the file is done and the gateway has taken it in
    t=time.time()
    while time.time()-t<10:
        if hits(m,w): return round(time.time()-t,2) or .01
        time.sleep(.1)
sh('docker','volume','create',V); kg('collection','e28') if running() else sys.exit('the copy does not run')
BOOK='''
import openpyxl
def book(n,S,ago=60):
    b=openpyxl.Workbook(); b.remove(b.active)
    for name,rows in S: s=b.create_sheet(name); [s.append(r) for r in rows]
    b.save(n); old(n,ago)
A=("Stock",[["Item","Pieces"],["bolts STOCK",5],["nuts",7]]); PAY=("PAY",[["Name","Wage"],["Karim SECRET",91234],["Salma",81234]]); Z=("Plan",[["Task","Days"],["paint PLAN",3],["roof",4]]); N=("New",[["Tool","Count"],["hammer NEW",1],["saw",2]])
'''
def books(c,**k): t=BOOK; [t:=t.replace(a,b) for a,b in k.items()]; return t
@part
def undone_change(): # 1, 2, 14
    c='u'+X; kg('collection',c); p=f'The crane operator was injured because the brake zebrashut{X} had failed for several weeks in a row.'; one=' '.join(f'Clause {i} {X} says that partner{X} {i*7} pays {i*13} crore{X} to the family giraffeshut on{X} day {i}.' for i in range(60)); two=' '.join(f'Paragraph {i} describes the garden number {i*3} with its {i*11} red flowers and old trees.' for i in range(60))
    first=f'W("diary.txt","My diary of week one, a sunny week.\\n\\n"+P+"\\n\\nEnd of the week one diary, thanks.",AGO)'
    put(c,f'P={p!r}\nW("source.txt","Minutes of the meeting.\\n\\n"+P+"\\n\\nClosing words of it.")\n{first.replace("AGO","99")}\nW("rest.txt",{one!r})'); u=user('a'+X,c); n=found(u,'zebrashut'); ok(f'control: both can be found (waited {n} s)',n and hits(u,'giraffeshut'))
    put(c,f'W("diary.txt","My diary of week two. It rained on all seven days and nothing else happened at all.",50); W("rest.txt",{two!r},50)'); kg('isolate',hd(c,'source.txt'),'Acc','from','The crane operator was','to','several weeks in a row'); kg('restrict',hd(c,'rest.txt')); wait(); ok('isolated and restricted',not hits(u,'zebrashut') and not hits(u,'giraffeshut'))
    put(c,f'P={p!r}\n{first.replace("AGO","40")}\nW("rest-new.txt",{one!r}+" Thanks.",40)\nW("quote.txt","I heard this.\\n\\n"+P[:20]+"\\u200b"+P[20:]+"\\n\\nBye.",40)'); ok('a change that is undone does not bring the isolated paragraph back',not hits(u,'zebrashut'),[hits(u,'zebrashut'),state(c,'diary.txt')])
    ok('old content of a restricted document under a new name is closed',not hits(u,'giraffeshut'),state(c,'rest-new.txt')); ok('nor does an invisible character help',state(c,'quote.txt')[1]==1,state(c,'quote.txt'))
@part
def isolate_while_a_change_waits(): # 3
    c='w'+X; kg('collection',c); mk=books(c,SECRET='ibexshut',PLAN='planopenb',STOCK='stockopenb'); put(c,mk+'book("b.xlsx",[A,PAY,Z],99)'); u=user('b'+X,c); h=hd(c,'b.xlsx'); ok('control: the sheet can be found',hits(u,'ibexshut')); sh('docker','pause',P+'-importer-1')
    try: tool(c,mk+'book("b.xlsx",[N,A,PAY,Z],50)'); scan(c); kg('isolate',h,'Pay','sheet','PAY')
    finally: sh('docker','unpause',P+'-importer-1')
    wait(); ok('a page number of another version is never used',not hits(u,'ibexshut') and '91234' not in json.dumps([u('table_query',document=h,table=k,op='describe') for k in range(4)]),[hits(u,'ibexshut'),state(c,'b.xlsx')]); ok('and the owner is told',h in kg('problems') or 'b.xlsx' in kg('problems'),kg('problems')[-400:]); kg('isolate',h,'Pay','sheet','PAY'); wait(); ok('said again, the rest comes back without it',hits(u,'planopenb') and hits(u,'stockopenb') and not hits(u,'ibexshut'),[hits(u,'planopenb'),state(c,'b.xlsx')])
@part
def rights_on_linked_documents(): # 10
    c='l'+X; kg('collection',c); b=' '.join(f'Point {i} of the plan {X} concerns station number {i} and its {i*3} heavy pumps.' for i in range(30))
    put(c,f'W("Pump plan v1.txt",{b!r}+" The budget is 500 taka for each single station."); W("Pump plan v2.txt",{b!r}+" The budget is 700 taka for each single station. And a new last chapter about the pumpbeta{X} follows here with several more words.")'); settle(); a,b=hd(c,'Pump plan v1.txt'),hd(c,'Pump plan v2.txt'); u=user('c'+X,'doc:'+b); q=f'pumpbeta{X} chapter'; r=u('search',query=q); ok('control: the document is found',r.get('results'))
    for op in('excerpt','search'):
        v=user(op+X,'doc:'+b,f'doc:{a} -op {op}'); r=v('search',query=q); ok(f'only the right "{op}" on a linked document: answers go on',[x['title'] for x in r.get('results',[])][:1]==['Pump plan v2.txt'],r); ok(f'and with "{op}" alone it is not named',a not in v.body.decode() and 'v1.txt' not in v.body.decode(),v.body)
    v=user('d'+X,c); kg('deny','d'+X,'doc:'+a,'-op','search'); r=v('search',query=q); ok('one right taken away on the sister: answers go on',r.get('results') and 'v1.txt' not in v.body.decode(),r)
@part
def two_editions(): # review 4: an answer that stands in only one edition was left out when the other one ranked first
    c='y'+X; kg('collection',c); com=' '.join(f'Rule {i} of the brusk{X} handbook says that every {w} must be kept in good order by the person who used it last.' for i,w in enumerate('roof wall gate pump road lamp tank fence door drain oven desk fan cable hose ladder truck crane drill saw'.split())); pad=lambda w: ' '.join(f'Note {i} on the {w} subject is kept here only for the {w} group and for nobody else at all.' for i in range(30))
    A,B=com+f'\n\nThe travel money for a night in Kelvorin{X} is 1450 taka and is paid by the office on the next day.\n\n'+pad('quarry'),com+f'\n\nThe leave for a wedding in the family{X} is six days and must be asked for two weeks before in writing.\n\n'+pad('harbour'); put(c,f'W("Brusk handbook 2024.txt",{A!r}); W("Brusk handbook 2025.txt",{B!r})'); settle(); time.sleep(.5); r=user('s'+X,c)('search',query=f'How many days of leave for a wedding in the family{X}?',more_queries=[f'How much is the travel money for a night in Kelvorin{X}?'],limit=20); T=' '.join(x['text'] for x in r['results']); ok('two questions, each answered in another edition: both answers are there','1450' in T and 'six days' in T,[x['title'] for x in r['results']])
@part
def purge_while_writing(): # 6
    c='p'+X; kg('collection',c); put(c,'W("big.csv","name,amount,remark\\n"+"".join(f"person {i},{i%97},first remark number {i}\\n" for i in range(3000)))'); h=hd(c,'big.csv'); tool(c,'W("big.csv","name,amount,remark\\n"+"".join(f"person {i} ocelotshut,{i%97},second remark number {i} ocelotshut\\n" for i in range(120000)),50)'); scan(c); x=None
    for _ in range(600):
        x=sql("SELECT id FROM versions WHERE state='writing' AND doc=(SELECT id FROM docs WHERE handle=?)",h)
        if x: break
        time.sleep(.1)
    ok('control: erased for good while the new version is written',x); kg('delete',h); kg('purge',h); left=lambda: sql("SELECT (SELECT COUNT(*) FROM spans WHERE version IN(SELECT id FROM versions WHERE doc=(SELECT id FROM docs WHERE handle=?1)))+(SELECT COUNT(*) FROM cells WHERE version IN(SELECT id FROM versions WHERE doc=(SELECT id FROM docs WHERE handle=?1)))",h)[0][0]; t=time.time()
    while time.time()-t<120 and (left() or time.time()-t<8): time.sleep(1)
    ok('nothing of the text is left',left()==0,left())
    put(c,'W("iso.txt","Opening.\\n\\nSecret bribery of minister margayshut started in May.\\n\\nThe end of the part margayend.\\n\\nClosing words here.")'); k=hd(c,'iso.txt'); kg('isolate',k,'Part','from','Secret bribery of minister margayshut started','to','The end of the part margayend'); wait(); kg('delete',k); kg('purge',k); time.sleep(4)
    ok('the words that marked an isolated section are kept nowhere',sh('docker','exec',P+'-importer-1','sh','-c','cd /data; grep -l "margayshut\\|margayend\\|bribery" rights.log kg.db* 2>/dev/null || true')=='',sh('docker','exec',P+'-importer-1','sh','-c','cd /data; grep -l "margayshut\\|margayend\\|bribery" rights.log kg.db* || true'))
@part
def one_person_against_all(): # 7, 8, 9
    c='o'+X; kg('collection',c); put(c,f'''import json,random
R=random.Random(5)
for i in range(3): W(f"mail{{i}}.json",json.dumps(dict(subject=f"letter monstera{X} {{i}}",attachment="monstera{X} "+"".join(R.choices("ABCDEFGHabcdefgh0123456789+/",k=1000))*12000)))
W("wide.csv","name,amount,remark\\n"+"".join(f"employee number {{i}} of the branch office,{{i%97}},remark about row {{i}} and its rather long story\\n" for i in range(60000)))'''); m=user('e'+X,c); v=user('f'+X,'bulk'); start=lambda: sh('docker','inspect','-f','{{.State.StartedAt}} {{.RestartCount}}',P+'-gateway-1'); s0=start()
    T=[threading.Thread(target=lambda: MCP(m.tok)('search',query=f'monstera{X} attachment',limit=20)) for _ in range(6)]; [t.start() for t in T]; [t.join(60) for t in T]; m('search',query=f'monstera{X} attachment',limit=20); ok('one enormous value: answers stay small and the gateway goes on',start()==s0 and len(m.body)<300000,[start(),len(m.body)])
    def drop(name,a,wait): # a person who asks and hangs up
        b=json.dumps(dict(jsonrpc='2.0',id=1,method='tools/call',params=dict(name=name,arguments=a))).encode(); s=socket.create_connection(('127.0.0.1',PORT)); s.sendall(b'POST /mcp HTTP/1.1\r\nHost: 127.0.0.1\r\nAuthorization: Bearer '+m.tok.encode()+b'\r\nContent-Type: application/json\r\nAccept: application/json, text/event-stream\r\nContent-Length: '+str(len(b)).encode()+b'\r\n\r\n'+b); time.sleep(wait); s.close()
    q=lambda tag: v('search',query=f'how many people attended the meeting {tag}'); w='নদী বাড়ি টাকা চুক্তি মেরামত সেতু বিদ্যালয় প্রতিবেদন কর্মচারী হাসপাতাল জমি বৃষ্টি সরকার পরিকল্পনা যন্ত্র'.split(); stop=[0]; n=[0]
    def at():
        while not stop[0]: drop('search',dict(query=' '.join(random.choices(w,k=60))),.12); n[0]+=1; time.sleep(.08)
    q('w'); before=[]; [(q(time.time()),before.append(v.ms)) for _ in range(5)]; L=[]; T=[threading.Thread(target=at) for _ in range(4)]; [t.start() for t in T]; t=time.time()
    while time.time()-t<15: q(time.time()); L.append(v.ms); time.sleep(.3)
    stop[0]=1; [t.join() for t in T]; L.sort(); t=time.time(); line=max(1000,1.5*max(before)); after=[] # other tests may run on this computer: normal is what it was before
    while time.time()-t<30:
        r=q(time.time()); after.append([round(time.time()-t,1),round(v.ms),'briefly unavailable' in str(r.get('advice',''))])
        if v.ms<line and 'briefly unavailable' not in str(r.get('advice','')): break
        time.sleep(.5)
    ok(f'{n[0]} abandoned questions: another person still gets answers (middle {L[len(L)//2]:.0f}, longest {L[-1]:.0f} ms)',L[-1]<8000,L[-5:]); ok(f'and search by meaning is back within {time.time()-t:.1f} s (before {max(before):.0f} ms)',time.time()-t<5,after); print(after)
    h=hd(c,'wide.csv'); a=dict(document=h,op='count',filters=[dict(column='remark',op='contains',value='story')]*20,group_by='amount'); [drop('table_query',a,.3) for _ in range(6)]; t=time.time(); q('after'); a=v.ms; time.sleep(3); cpu=float(sh('docker','stats','--no-stream','--format','{{.CPUPerc}}',P+'-gateway-1').rstrip('%')); ok(f'six abandoned calculations do not go on (others {a:.0f} ms, processor {cpu:.0f}% after 3 s)',cpu<60 and a<3000)
@part
def supported_or_not(): # 11
    c='c'+X; kg('collection',c); put(c,'''W("Report 1987 pump.txt","The result of the year was -500 taka in the shop quagga.\\n\\nThe second shop quagga lost (640) taka in total.\\n\\nThe meeting quagga took place on 2026-03-31 about machine EQ-1003 and version 7.12.44.\\n\\nThe price quagga was $250 for each unit; the share was 12,50 percent.")'''); u=user('g'+X,c); I=[x['evidence_id'] for x in u('search',query='quagga shop meeting price',limit=20)['results']]
    for a in('The profit was 500 taka.','31 people died and 1003 were injured.','There were 44 cases and 12 deaths.','The price was -$250.','It has 1987 members.','The report says ‘the shop earned a very large profit’ this year.','The report says „the shop earned a very large profit“ this year.'):
        o=u('check_answer',answer=a,evidence_ids=I); ok('not supported: '+a,any(x['status']!='supported' for x in o['claims']),o)
    for a in('The result was -500 taka.','The price was $250.','The meeting was on 2026-03-31.','The machine is EQ-1003.'): o=u('check_answer',answer=a,evidence_ids=I); ok('supported: '+a,o['claims'] and all(x['status']=='supported' for x in o['claims']),o)
@part
def totals(): # 12
    c='t'+X; kg('collection',c); put(c,r'''
import openpyxl
b=openpyxl.Workbook(); s=b.active; s.title="Cost"
for r in [["Site","Amount"],["Dhaka",100],["Khulna",200],[None,None],["Site","Staff"],["Dhaka",7],["Khulna",9]]: s.append(r)
b.save("stacked.xlsx"); old("stacked.xlsx")
W("stacked.csv","Site,Amount\nDhaka,100\nKhulna,200\n\nSite,Staff\nDhaka,7\nKhulna,9\n"); W("gap.csv","Site,Amount\nDhaka,100\n\nKhulna,200\n")
W("t1.csv","Site,Amount\nDhaka,100\nKhulna,200\nTotal amount,300\n"); W("t2.csv","স্থান,টাকা\nঢাকা,১০০\nখুলনা,২০০\nমোট টাকা,৩০০\n"); W("t3.csv","No,Code,Site,Amount\n1,a,Dhaka,100\n2,b,Khulna,200\n,,Total,300\n"); W("t4.csv","Site,Amount\nDhaka,100\nKhulna,200\n,300\n")
W("quote.csv",'name,amount,remark\na,10,ok\nb,20,"urgent\nc,30,ok\nd,40,ok\n'); W("neg.csv","name,amount\na,−500\nb,100\n"); W("m.md","| a | b | c |\n|---|---|---|\n| x | 1 | 5 |\n|| 500 | 6 |\n| p\\|q | 2 | 7 |\n"); W("dup.json",'{"price": 10, "price": 20, "name": "dupkey"}')
'''); u=user('h'+X,c); f=lambda n,col,**k: u('table_query',document=hd(c,n),op='sum',column=col,**k)
    for n in('stacked.xlsx','stacked.csv'): a,b=f(n,'Amount'),f(n,'Staff',table=1); ok(f'two tables below each other are two tables: {n}',a.get('value')=='300' and b.get('value')=='16',[a,b])
    r=f('gap.csv','Amount'); ok('one table with an empty line stays one',r.get('value')=='300',r)
    for n,col in(('t1.csv','Amount'),('t2.csv','টাকা'),('t3.csv','Amount'),('t4.csv','Amount')): r=f(n,col); ok('a row with the total is not added without a word: '+n,r.get('value')=='300' or r.get('note'),r)
    ok('a quotation mark that is never closed: the owner looks at it first',state(c,'quote.csv')[0]=='needs_review',state(c,'quote.csv')); r=f('neg.csv','amount'); ok('the long minus sign is a minus',r.get('value')=='-400',r); r=f('m.md','b'); ok('markdown: empty first cell and \\| stay in their columns',r.get('value')=='503',r); ok('json: a name given twice keeps both values',all(x in str(u('search',query='dupkey price')) for x in('10','20')))
@part
def words(): # 15
    c='s'+X; kg('collection',c); put(c,f'''W("z{X}.txt","The machine EQ\\u20101777 was repaired by the \\ufb01nance o\\ufb03ce o\\ufb03cer, invest\\u200bment okapione.\\n\\nThe bag holds 10 kg of cement and 500 ml of glue, okapitwo.\\n\\nThe disease was called covid19 here, okapithree.")'''); u=user('i'+X,c)
    for q,w in(('EQ-1777','okapione'),('finance officer','okapione'),('investment','okapione'),('10kg','okapitwo'),('500ml glue','okapitwo'),('১০কেজি','okapitwo'),('COVID-19','okapithree')): r=u('search',query=q); ok(f'found: {q}',r['results'] and w in r['results'][0]['text'],[x['text'][:80] for x in r['results']][:2])
@part
def pdf_pages(): # 4, 5
    c='g'+X; kg('collection',c); names={'plain.pdf':{},'crop.pdf':dict(mb='0 0 812 992',crop='100 100 712 892',ox=100,oy=100),'half.pdf':dict(mb='0 0 612 1000',crop='0 100 612 892',oy=100),**{f'turn{a}.pdf':dict(rot=a) for a in(90,180,270)},**{f'side{a}.pdf':dict(side=a) for a in(90,180,270)}}
    put(c,'''def pdf(n,mb='0 0 612 792',crop=None,rot=0,ox=0,oy=0,side=0):
    s=['q']; T=lambda x,y,t,z=11: s.append(f'BT /F1 {z} Tf {x} {y} Td ({t}) Tj ET'); s.append({0:f'1 0 0 1 {ox} {oy} cm',90:'0 1 -1 0 612 0 cm .75 0 0 .75 0 0 cm',180:'-1 0 0 -1 612 792 cm',270:'0 -1 1 0 0 792 cm .75 0 0 .75 0 0 cm'}[side])
    T(72,740,'Heading of the page one'); T(72,700,'Ordinary sentence above the table alpha.'); T(200,560,'and 10'); T(233,565,'6',6); T(238,560,'units')
    for i in range(4): y=650-i*20; s.append(f'72 {y} m 372 {y} l S')
    for j in range(4): x=72+j*100; s.append(f'{x} 650 m {x} 590 l S')
    for i,r in enumerate((('Site','Year','Amount'),('Dhaka','2024','100'),('Khulna','2024','200'))):
        for j,v in enumerate(r): T(76+j*100,635-i*20,v)
    [T(72,540-i*14,f'Line {i} says the wage number {1000+i} okapi{i}.') for i in range(28)]; s.append('Q')
    b='\\n'.join(s).encode(); o=[b'<</Type/Catalog/Pages 2 0 R>>',b'<</Type/Pages/Kids[3 0 R]/Count 1>>',(f'<</Type/Page/Parent 2 0 R/MediaBox[{mb}]'+(f'/CropBox[{crop}]' if crop else '')+(f'/Rotate {rot}' if rot else '')+'/Resources<</Font<</F1 4 0 R>>>>/Contents 5 0 R>>').encode(),b'<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>',b'<</Length %d>>\\nstream\\n'%len(b)+b+b'\\nendstream']
    f=b'%PDF-1.4\\n%'+n.encode()+b'\\n'; at=[]
    for i,x in enumerate(o,1): at.append(len(f)); f+=b'%d 0 obj\\n'%i+x+b'\\nendobj\\n'
    k=len(f); f+=b'xref\\n0 6\\n0000000000 65535 f \\n'+b''.join(b'%010d 00000 n \\n'%a for a in at)+b'trailer<</Size 6/Root 1 0 R>>\\nstartxref\\n%d\\n%%%%EOF'%k; open(n,'wb').write(f); old(n)
'''+'\n'.join(f'pdf({n!r},**{a!r})' for n,a in names.items())); u=user('j'+X,c)
    for n,a in names.items():
        S=sql("SELECT s.txt,s.loc FROM spans s JOIN docs d ON d.active_version=s.version WHERE d.doc_key=? ORDER BY s.i",f'D:/{c}/{n}'); t='\n'.join(x[0] for x in S); w,h=(792,612) if a.get('rot',0)%180 else (612,792); B=[json.loads(x[1]).get('bbox') for x in S]
        ok(f'{n}: every line once, the table once, 10⁶ is not 106',all(t.count(f'okapi{i}.')==1 for i in range(28)) and t.count('Khulna')==1 and 'Heading of the page one' in t and '10⁶' in t,[state(c,n),t[:300]]); ok(f'{n}: every place lies on the page',B and all(b and -1<=b[0]<b[2]<=w+1 and -1<=b[1]<b[3]<=h+1 for b in B),B[:3]); r=u('table_query',document=hd(c,n),op='sum',column='Amount'); ok(f'{n}: the table can be calculated',r.get('value')=='300',r)
    kg('isolate',hd(c,'half.pdf'),'T','from','Ordinary sentence above the table alpha','to','and 10'); wait(); r=u('table_query',document=hd(c,'half.pdf'),op='sum',column='Amount'); ok('an isolated part of such a page takes its table with it',r.get('value') is None and 'Khulna' not in json.dumps([x[0] for x in sql("SELECT s.txt FROM spans s JOIN docs d ON d.active_version=s.version WHERE d.doc_key=?",f'D:/{c}/half.pdf')]),r)
S=lambda w,n: f'The {w}{X} paragraph number {n} speaks at length about the {w}{X} matter and nothing else at all.'
fet=lambda m,i: (lambda r: r.get('evidence',{}).get('text',''))(m('fetch',evidence_id=i))
def pages(c,**F): put(c,PDF+'\n'.join(f'PDF({n+".pdf"!r},[[p] for p in {P!r}]); old({n+".pdf"!r})' for n,P in F.items()))
def held(f): # what happens while the section has not been cut out yet
    sh('docker','stop',P+'-importer-1')
    try: return f()
    finally: sh('docker','start',P+'-importer-1'); wait()
@part
def sections_of_one_document(): # review 4: a section inside a section, and a name that is used again
    c='n'+X; kg('collection',c); pages(c,nest=[S(w,i) for i,w in enumerate(('aaplum','bbquince','ccmedlar','ddsorrel'),1)],again=[S(w,i) for i,w in enumerate(('ggwillow','hhbirch','iimaple'),1)]); n,g=hd(c,'nest.pdf'),hd(c,'again.pdf'); child=lambda h,s: sql('SELECT handle FROM docs WHERE doc_key=?',f'§{h}/{s}')[0][0]; ev=lambda m,w: next((x['evidence_id'] for x in m('search',query=w+X,limit=20)['results'] if w+X in x['text']),None)
    kg('isolate',n,'outer','pages','2-4'); wait(); o=user('l'+X,'doc:'+child(n,'outer')); e=ev(o,'ccmedlar'); ok('control: the section can be read',e)
    r=held(lambda: (kg('isolate',n,'inner','pages','3-3'),time.sleep(1),(ev(o,'ccmedlar'),fet(o,e)))[-1]); ok('a section inside it is hidden at once',r==(None,''),r); time.sleep(1); ok('and after the cut, also from old citations; the rest is back',not ev(o,'ccmedlar') and not fet(o,e) and ev(o,'bbquince'),[ev(o,'ccmedlar'),fet(o,e),ev(o,'bbquince')])
    kg('isolate',g,'part','pages','1-1'); wait(); h=child(g,'part'); a=user('m'+X,'doc:'+h); e=ev(a,'ggwillow'); ok('control: page 1 can be read',e); kg('rejoin',g,'part'); wait(); kg('restrict',g)
    r=held(lambda: (kg('isolate',g,'part','pages','3-3'),globals().__setitem__('b2',user('n'+X,'doc:'+h)),time.sleep(1),(ev(b2,'ggwillow'),fet(b2,e)))[-1]); ok('a name used again does not show the old part',r==(None,''),r); time.sleep(1); ok('nor later; the new part can be read',not ev(b2,'ggwillow') and not fet(b2,e) and ev(b2,'iimaple'),[ev(b2,'ggwillow'),fet(b2,e),ev(b2,'iimaple')])
@part
def copy_of_a_section(): # review 4
    c='q'+X; kg('collection',c); R=[[f'emp{chr(97+i)}{chr(97+i//3)}{X}',1000+i*37] for i in range(26)]
    put(c,f"""import openpyxl
rows={R!r}; wb=openpyxl.Workbook(); a=wb.active; a.title='General'; a.append(['Topic','Remark']); [a.append([f'gen{{i}}yolt',f'remark {{i}}']) for i in range(10)]
b=wb.create_sheet('PAY'); b.append(['Kaname','Kapay']); [b.append(r) for r in rows]; d=wb.create_sheet('RATE'); d.append(['Rname','Rval']); [d.append([f'rate{{i}}zub',i*3]) for i in range(5)]
e=wb.create_sheet('SUM'); e.append(['Sname','Sval']); e.append(['ofpay','=PAY!B2']); e.append(['ofrate','=RATE!B2']); wb.save('book.xlsx'); old('book.xlsx')
W('paycopy.csv','Kaname,Kapay\\n'+''.join(f'{{x}},{{y}}\\n' for x,y in rows))"""); u=user('o'+X,c); w='empca'+X; w=R[2][0]; ok('control',found(u,w)); h=hd(c,'book.xlsx'); ok('formulas that use the sheet are named',re.search('ATTENTION.*SUM',kg('isolate',h,'pay','sheet','PAY'))); wait(); ok('a file that holds the same rows is closed too',not hits(u,w),[hits(u,w),state(c,'paycopy.csv')]); ok('a second part: the owner is told that formulas could not be looked at','ATTENTION' in kg('isolate',h,'rate','sheet','RATE')); wait()
@part
def named_only_if_found(): # review 4
    c='r'+X; kg('collection',c); b=' '.join(f'Point {i} of the scheme {X} concerns harbour number {i} and its {i*3} heavy cranes.' for i in range(30)); put(c,f'W("Scheme v1.txt",{b!r}+" One."); W("Scheme v2.txt",{b!r}+" Two."); W("t1.csv","Site,Amount{X}\\nDhaka,10\\nKhulna,20\\n"); W("t2.csv","Site,Amount{X}\\nBogra,30\\nSylhet,40\\n")'); a,b,t1,t2=(hd(c,n) for n in('Scheme v1.txt','Scheme v2.txt','t1.csv','t2.csv')); v=user('p'+X,'doc:'+a,f'doc:{b} -op excerpt','doc:'+t1,f'doc:{t2} -op excerpt'); w=user('q'+X,c)
    ok('control: both are named with all rights',w('related',document=a)['related'] and w('table_query',document=t1,op='sum',column='Amount'+X,all_files_with_same_columns=True).get('value')=='100'); r=v('related',document=a); ok('related does not name what may not be searched',b not in json.dumps(r) and 'error' not in r,r); r=v('table_query',document=t1,op='sum',column='Amount'+X,all_files_with_same_columns=True); ok('nor does a calculation over all files',t2 not in json.dumps(r) and r.get('value')=='30',r)
@part
def long_table(): # review 4: one command of the owner stopped all imports for ten minutes
    c='x'+X; kg('collection',c); put(c,f'W("long.csv","name,amount,remark\\n"+"".join(f"person {{i}} {X},{{i%97}},remark number {{i}} of {X}\\n" for i in range(40000)))'); t=time.time(); kg('isolate',hd(c,'long.csv'),'Some','from','person 20 '+X,'to','person 25 '+X); tool(c,'W("tiny.txt","One small sentence.")'); scan(c); tiny=None
    while time.time()-t<150 and (tiny is None or sql('SELECT COUNT(*) FROM sections WHERE seq IS NULL AND doc=(SELECT id FROM docs WHERE doc_key=?)',f'D:/{c}/long.csv')[0][0]):
        if tiny is None and state(c,'tiny.txt')[0]=='active': tiny=round(time.time()-t)
        time.sleep(1)
    ok(f'a part of a table with 40,000 rows is cut in {time.time()-t:.0f} s, a small file waits {tiny} s',time.time()-t<100 and tiny is not None); wait(); r=user('r'+X,c)('table_query',document=hd(c,'long.csv'),op='count'); ok('and exactly this part is missing',r.get('value')=='39994',r)
@part
def erased_and_backup(): # review 4
    c='k'+X; kg('collection',c); put(c,f'W("gone.txt","The word is grelmont{X}."); W("stays.txt","The word is hosqvale{X}.")'); h=hd(c,'gone.txt'); sha=sql('SELECT sha FROM versions WHERE doc=(SELECT id FROM docs WHERE handle=?)',h)[0][0]; f=f'/originals/{sha[:2]}/{sha}'; OPS=HERE.replace(chr(92),'/')+'/ops:/ops:ro'; bk,em=P+'_e28_bk',P+'_e28_empty'; run=lambda *a: subprocess.run(['docker','run','--rm','--network','none','--user','0',*a],env=ENV,capture_output=True,text=True,encoding='utf8'); out=lambda *a: run('-v',P+'_originals:/originals:ro','-v',bk+':/to','-v',OPS,IMG,'python','/ops/originals.py','out',*a)
    out(); kg('delete',h); kg('purge',h); time.sleep(3); ok('the stored original is gone',run('-v',P+'_originals:/originals:ro',IMG,'ls',f).returncode); out(); r=run('-v',P+'_data:/data','-v',bk+':/to',GW,'backup','/to/n'); r2=out('/to/n'); ok('a backup after erasing is complete',r.returncode==0 and r2.returncode==0,r.stderr+r2.stdout); r=run('-v',em+':/originals','-v',bk+':/to:ro','-v',OPS,IMG,'python','/ops/originals.py','in','/to/n'); s2=sql('SELECT sha FROM versions WHERE doc=(SELECT id FROM docs WHERE handle=?)',hd(c,'stays.txt'))[0][0]
    ok('going back does not bring the erased original back',r.returncode==0 and run('-v',em+':/originals',IMG,'ls',f).returncode and not run('-v',em+':/originals',IMG,'ls',f'/originals/{s2[:2]}/{s2}').returncode,r.stdout+r.stderr); [sh('docker','volume','rm',v,check=False) for v in(bk,em)]
@part
def restored_before_isolate(): # 3, last of all because it goes back in time
    c='z'+X; kg('collection',c); mk=books(c,SECRET='kuduxshut',PLAN='planopenz',STOCK='stockopenz'); put(c,mk+'book("wc.xlsx",[A,PAY,Z],99)'); u=user('k'+X,c); run=lambda *a: sh('docker','run','--rm','--network','none','--user','0','-v',P+'_data:/data','-v',P+'_originals:/originals','-v',P+'_backups:/backups',*a); run(GW,'backup','/backups/e28'+X); ok('control',hits(u,'kuduxshut'))
    kg('isolate',hd(c,'wc.xlsx'),'Pay','sheet','PAY'); wait(); put(c,mk+'book("wc.xlsx",[N,A,PAY,Z],50)'); ok('a sheet in front of it: still closed',not hits(u,'kuduxshut')); dc('stop'); run(GW,'restore','/backups/e28'+X); run(IMG,'chown','-R','65532:65532','/data','/originals'); dc('up','-d')
    for _ in range(300):
        if running(): break
        time.sleep(.3)
    scan(c); wait(); ok('after going back to a copy from before: closed',not hits(u,'kuduxshut'),state(c,'wc.xlsx'))
B=[c for c in C if not c[1]]; save('E28',sys.argv[1],dict(tests=len(C),failed=B,seconds=round(time.time()-T0),all=C)); print('failed',len(B),'of',len(C)); sys.exit(bool(B))
