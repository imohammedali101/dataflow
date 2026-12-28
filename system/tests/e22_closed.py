"""E22: what was closed stays closed, whatever happens before, during and after. While the owner restricts, isolates, copies, renames, restores and erases,
a reader without the right asks for every closed word without a pause and opens every old citation. One single hit fails the test.
Own copy of the system: KG_PROJECT=kgc KG_PORT=8806. args: output name"""
import os; os.environ.setdefault('KG_PROJECT','kgc'); os.environ.setdefault('KG_PORT','8806'); os.environ['KG_RATE']='100000'
from kgt import *
import threading, re
C=[]; T0=time.time(); root='D:/sec'; tag=os.environ.get('KG_TAG','dev'); V=P+'_files'; B=P+'_copy'
def ok(n,v,i=None): C.append([n,bool(v),None if v else str(i)[:600]]); print('ok  ' if v else 'FAIL',n,'' if v else str(i)[:600],f'{time.time()-T0:.0f}s',flush=True)
def wait():
    for _ in range(240):
        if running(): return
        time.sleep(.5)
    raise SystemExit('not started')
dc('down','-v',check=False); [sh('docker','volume','rm','-f',x,check=False) for x in(V,B)]; dc('up','-d'); wait(); [sh('docker','volume','create',x) for x in(V,B)]; kg('collection','sec')
def tool(code): return sh('docker','run','--rm','-i','--network','none','--user','0','-v',V+':/e','-v','kgt_files:/k:ro','rfprobe-lab:dev','python','-',inp='''import os,time,shutil
os.makedirs("/e/f",exist_ok=True); os.chdir("/e/f")
def W(n,t,ago=99): os.makedirs(os.path.dirname(n) or ".",exist_ok=True); open(n,"w",encoding="utf8").write(t); os.utime(n,(time.time()-ago,)*2)
'''+PDF+code)
def scan(): return sh('docker','run','--rm','--network','none','-e','ORIGINALS=/originals','-v',P+'_data:/data','-v',P+'_originals:/originals','-v',V+':/e:ro','kg-core:'+tag,'python','scan.py','/e/f','sec',root)
def h(name): return sql('SELECT handle FROM docs WHERE doc_key=?',root+'/'+name)[0][0]
def state(name): return sql('SELECT i.step,d.restricted,i.err FROM imports i LEFT JOIN docs d ON d.collection=i.collection AND d.doc_key=i.path WHERE i.path=?',root+'/'+name)
# ---- the reader who never stops asking
closed={}; dead={}; leaks=[]; asked=[0]; stop=[0]; pause=threading.Event(); quiet=threading.Event()
def spy(tok):
    m=MCP(tok); i=0
    while not stop[0]:
        if pause.is_set(): quiet.set(); time.sleep(.05); continue
        quiet.clear()
        for w in list(closed):
            if pause.is_set() or stop[0]: break
            t=time.time()
            try: r=m('search',query=w,limit=20)
            except Exception: m.c=None; time.sleep(.2); continue
            asked[0]+=1
            if w in closed and closed[w]<t and w.lower() in json.dumps(r.get('results',[]),ensure_ascii=False).lower(): leaks.append(['search',w,round(t-T0,1)])
        for e in list(dead):
            if pause.is_set() or stop[0]: break
            t=time.time()
            try: r=m('fetch',evidence_id=e)
            except Exception: m.c=None; time.sleep(.2); continue
            asked[0]+=1
            if e in dead and dead[e][0]<t and 'evidence' in r: leaks.append(['citation',dead[e][1],round(t-T0,1)])
        time.sleep(.02)
def cites(m,*W):
    """Evidence of passages with these words, while they can still be read."""
    return {x['evidence_id']:w for w in W for x in m('search',query=w,limit=20)['results'] if w.lower() in x['text'].lower()}
def close(ids,*W): # called right AFTER the owner's command returned: from this moment on nothing may come back
    t=time.time(); [closed.setdefault(w,t) for w in W]; [dead.setdefault(e,(t,w)) for e,w in ids.items()]
def sees(m,*W): return sorted({w for w in W if w.lower() in json.dumps(m('search',query=w,limit=20)['results'],ensure_ascii=False).lower()})
def sweep(m):
    """Every other way: titles, links, tables, neighbours of open passages, and the check of an answer."""
    o=[]
    for d in m('list_documents')['documents']:
        o.append(json.dumps(d,ensure_ascii=False))
        for t,a in(('related',{}),('table_query',dict(op='describe'))): m(t,document=d['document'],**a); o.append(m.body.decode())
        for x in m('search',query=d['title'],limit=20)['results']: m('fetch',evidence_id=x['evidence_id'],context=10); o.append(m.body.decode())
    a=' '.join(o).lower(); hit=[w for w in closed if w.lower() in a]
    for w in closed:
        r=m('check_answer',answer=f'The text says "{w}" and nothing else.',evidence_ids=[]); hit+=[w+' (check)' for x in r.get('claims',[]) if x['status']!='not_found' and w.lower() in x['text'].lower()]
    return sorted(set(hit))
def checked(n): x=len(leaks); ok(n+': no way in',not leaks[checked.n:] and not sweep(u),[leaks[checked.n:][:5],sweep(u)]); checked.n=x
checked.n=0
NOTE=lambda w,extra='': f'Minutes of the {w}open meeting in March.\n\nThe canteen of {w}open will be painted in light green.\n\nConfidential part about {w}shut begins.\n\nThe crane operator was injured because the brake {w}shut had failed for weeks.\n\nEnd of the confidential part, {w}open.\n\nThe next {w}open meeting takes place on the first of June.{extra}'
SEC=('from','Confidential part about','to','End of the confidential part')
names=['alder','birch','cedar','dogwood']
tool('NOTE='+repr(NOTE('@@'))+'\n'+f'[W(n+".txt",NOTE.replace("@@",n)) for n in {names!r}]\n'+'''
W("quince.txt",NOTE.replace("@@","quince")); shutil.copy2("quince.txt","quince copy.txt"); W("quotes.txt","Someone told me this at lunch.\\n\\nThe crane operator was injured because the brake quinceshut had failed for weeks.\\n\\nPlease keep it."); W("diary.txt","My diary of the week, first page.\\n\\nThe crane operator was injured because the brake quinceshut had failed for weeks.")
shutil.copy2("/k/c.xlsx","book.xlsx"); os.utime("book.xlsx",(time.time()-99,)*2)
W("r1.txt","The merger with the company larchshut is planned for the autumn of this year, and nobody else knows about it yet."); W("open1.txt","A harmless list of lunches: rice, fish, and lentils on every Thursday of the month.")
W("bad.pdf","not a pdf"); W("r2.csv","name,amount\\nmapleshut,10\\nfir,20,30\\n"); W("d1.txt","The settlement with the family hazelshut amounts to nine million, paid in four parts over the coming two years.")
W("gone.txt","The key of the vault is behind the picture of willowshut in the small room on the second floor."); W("inside.txt","An ordinary note about the ordinary elmopen lamp in the corridor of the old building.")''')
print(scan()); settle(); kg('approve',h('r2.csv')); settle(); tok=kg('user','reader').split()[-1]; kg('allow','reader','sec'); u=MCP(tok); b=user('boss','sec'); th=[threading.Thread(target=spy,args=(tok,),daemon=True) for _ in range(2)]; [x.start() for x in th]
W=[n+'shut' for n in names]; ok('before: everything can be found',len(sees(u,*W,'quinceshut','larchshut','mapleshut','hazelshut','willowshut','elmopen'))==10,[sees(u,*W,'quinceshut','larchshut','mapleshut','hazelshut','willowshut','elmopen'),kg('problems')])
# 1 every order of commands
for n,do in zip(names,(('restrict','ISO','unrestrict'),('ISO','restrict','unrestrict'),('delete','ISO','undelete'),('ISO','unrestrict'))):
    c=cites(u,n+'shut'); x=h(n+'.txt'); kg(*(('isolate',x,'Accident',*SEC) if do[0]=='ISO' else (do[0],x))); close(c,n+'shut')
    for w in do[1:]: kg(*(('isolate',x,'Accident',*SEC) if w=='ISO' else (w,x)))
    time.sleep(.3); settle(); time.sleep(.3); ok(f"{', '.join(do).replace('ISO','isolate')}: the rest is open, the section is not",sees(u,n+'open')==[n+'open'] and not sees(u,n+'shut'),[state(n+'.txt'),sees(u,n+'open'),sees(u,n+'shut')])
checked('every order of commands')
x=h('alder.txt'); [kg('unrestrict',a) for a, in sql("SELECT handle FROM docs WHERE doc_key NOT LIKE '§%'")]; settle(); ok('opening every document opens no section',not sees(u,*W),sees(u,*W))
# 2 Excel: charts and pictures of an isolated sheet
G=['Karim','Salma','912345','Wage','PAYROLL']; c=cites(u,*G); ok('the picture and the chart of the sheet were readable',len(sees(u,*G))==5,sees(u,*G)); kg('isolate',h('book.xlsx'),'Pay','sheet','2'); close(c,*G); settle(); ok('Excel: the other sheets are open again',sees(u,'anchor','paint')==['anchor','paint'],sees(u,'anchor','paint')); checked('Excel with charts and pictures')
# 3 copies, quotations and old versions that existed before
c=cites(u,'quinceshut'); ok('the text stands in four files',len(c)>=3,c); tool('W("diary.txt","My diary of the week, first page.\\n\\nNothing happened that is worth telling, it rained on all seven days of the week.")'); print(scan()); settle(); ok('the old version of the diary can still be cited',sum('evidence' in u('fetch',evidence_id=e) for e in c)==len(c))
o=kg('isolate',h('quince.txt'),'Accident',*SEC); ok('the owner is told about copies','Exact copies of the file are restricted' in o,o); settle(); close(c,'quinceshut'); ok('the diary itself stays open','rained' in json.dumps(u('search',query='it rained on all seven days')['results'])); ok('a copy and a quotation are restricted',[state(n)[0][1] for n in('quince copy.txt','quotes.txt','diary.txt')]==[1,1,0],[state(n) for n in('quince copy.txt','quotes.txt','diary.txt')]); checked('copies, quotations and old versions')
# 4 an open file is overwritten with closed content; a file that could not be read at first; a copy with a small change
c=cites(u,'larchshut'); kg('restrict',h('r1.txt')); close(c,'larchshut')
tool('shutil.copy("r1.txt","open1.txt"); os.utime("open1.txt",(time.time()-50,)*2); os.remove("bad.pdf"); t=open("r1.txt").read(); W("later.txt",t+" "); W("bad.txt",t.replace("yet.","yet!"))'); print(scan()); settle(); ok('all copies are restricted',[state(n)[0][1] for n in('open1.txt','later.txt','bad.txt')]==[1,1,1],[state(n) for n in('open1.txt','later.txt','bad.txt')]); checked('closed content under other names')
tool('W("empty.txt","")'); scan(); settle(); tool('shutil.copy("r1.txt","empty.txt"); os.utime("empty.txt",(time.time()-40,)*2)'); scan(); settle(); ok('a file that failed first and then holds closed content',state('empty.txt')[0][1]==1,state('empty.txt'))
# 5 approving a copy
c=cites(u,'mapleshut'); kg('restrict',h('r2.csv')); close(c,'mapleshut'); tool('shutil.copy("r2.csv","r2 new.csv"); os.utime("r2 new.csv",(time.time()-50,)*2)'); scan(); settle(); kg('approve',h('r2 new.csv')); time.sleep(1); settle(); ok('an approved copy of closed content is restricted',state('r2 new.csv')[0][:2]==['active',1],state('r2 new.csv')); checked('approving')
# 6 a refusal for one person
c=cites(u,'hazelshut'); tool('shutil.copy("d1.txt","d1 before.txt"); os.utime("d1 before.txt",(time.time()-50,)*2)'); scan(); settle(); o=kg('deny','reader','doc:'+h('d1.txt')); ok('a refusal names the copy that is still open','d1 before.txt' in o,o); kg('restrict',h('d1 before.txt')); c.update(cites(u,'hazelshut')); close(c,'hazelshut'); tool('shutil.copy("d1.txt","d1 after.txt"); os.utime("d1 after.txt",(time.time()-50,)*2)'); scan(); settle(); ok('a later copy is restricted',state('d1 after.txt')[0][1]==1,state('d1 after.txt')); ok('who was not refused still reads the document','hazelshut' in sees(b,'hazelshut')); checked('a refusal for one person')
# 7 erased for good
c=cites(u,'willowshut'); x=h('gone.txt'); s=sql('SELECT sha FROM imports WHERE path=?',root+'/gone.txt')[0][0]; kg('delete',x); close(c,'willowshut'); kg('purge',x); time.sleep(3); f=sh('docker','exec',P+'-importer-1','sh','-c',f'ls /originals/{s[:2]}/{s} 2>&1; grep -c willowshut /data/kg.db /data/kg.db-wal; true'); ok('the stored original is gone','No such file' in f,f); scan(); settle(); ok('the next look at the folder does not bring it back',state('gone.txt')[0][0]=='purged',state('gone.txt')); tool('shutil.copy("gone.txt","gone again.txt"); os.utime("gone again.txt",(time.time()-50,)*2)'); scan(); settle(); ok('under another name it is restricted',state('gone again.txt')[0][1]==1,state('gone again.txt')); checked('erased')
# 7b what the second independent review found: names of sections, one inside another, deleted parents
PAR=lambda *L: '\n\n'.join(L); SAY=lambda w,k: f'The secret paragraph {k} about {w}shut and the missing money of the club stands here.'; one=lambda w,k: ('from',f'The secret paragraph {k} about {w}','to',f'The secret paragraph {k} about {w}')
def kid(name,sec): return sql('SELECT d.handle FROM sections s JOIN docs d ON d.id=s.child WHERE s.name=? AND s.doc=(SELECT id FROM docs WHERE doc_key=?)',sec,root+'/'+name)[0][0]
def fails(*a): r=subprocess.run(['docker','exec',P+'-gateway-1','/kg',*a],env=ENV,capture_output=True,text=True,encoding='utf8'); return r.returncode!=0 and (r.stdout+r.stderr)
STORY=lambda w: f'The merger with the company {w}shut is planned for the autumn of this year, and nobody else knows about it yet, not even the bank. '+' '.join(f'Detail number {i} says that partner {i*7} pays {i*13} crore on day {i}.' for i in range(40))
F={'nest.txt':PAR('Opening of the nestopen paper.','Staff part of the nest begins.',SAY('finch','one'),SAY('wren','two'),'Staff part of the nest ends.','Closing of the paper.'),'names.txt':PAR('Opening of the namesopen paper.',SAY('kiwi','one'),SAY('heron','two'),'Closing.'),'parent.txt':PAR('Opening of the parentopen paper.',SAY('plover','one'),'Closing.'),'closed.txt':STORY('kestrel'),'lunch.txt':'A harmless list of lunches: rice, fish and lentils on every Thursday of the month, tea at four.','direct.txt':'The settlement with the family dunlinshut amounts to nine million, paid in four parts over two years.','erase.txt':STORY('merlin'),'part.txt':PAR('Opening of the partopen paper.',SAY('snipe','one'),'Closing.'),
 'merged.html':'<p>Confidential part begins with the plan of the vultureshut group.</p><table><tr><th>Site</th><th>Phase</th><th>Cost</th></tr><tr><td rowspan=3>Hall of ospreyshut</td><td>one</td><td>10</td></tr><tr><td>two</td><td>20</td></tr><tr><td>three</td><td>30</td></tr><tr><td>Dhaka</td><td>four</td><td>40</td></tr></table><p>Ordinary mergedopen ending.</p>','uneven.csv':'name,amount\nlapwingshut,10\nfir,20,30\nunevenopen,40\n'}
tool('F='+repr(F)+'\n[W(k,v) for k,v in F.items()]\nshutil.copy2("direct.txt","direct copy.txt")'); print(scan()); settle(); bob=user('bob','sec')
B7=['finch','wren','kiwi','heron','plover','kestrel','dunlin','merlin','snipe','vulture','osprey']; ok('second review: everything can be found',len(sees(u,*[w+'shut' for w in B7]))==len(B7),sees(u,*[w+'shut' for w in B7]))
c=cites(u,'finchshut','wrenshut'); x=h('nest.txt'); kg('isolate',x,'Boss',*one('finch','one')); kg('isolate',x,'Staff','from','Staff part of the nest begins','to','Staff part of the nest ends'); close(c,'finchshut','wrenshut'); settle(); kg('allow','bob','doc:'+kid('nest.txt','Staff')); ok('a section inside another stays closed for readers of the outer one',sees(bob,'finchshut','wrenshut')==['wrenshut'],sees(bob,'finchshut','wrenshut')); ok('a name cannot be used twice',fails('isolate',x,'Boss',*one('wren','two')))
c=cites(u,'kiwishut','heronshut'); x=h('names.txt'); kg('isolate',x,'Pay',*one('kiwi','one')); settle(); kg('allow','bob','doc:'+kid('names.txt','Pay')); ok('the right on a section works',sees(bob,'kiwishut')==['kiwishut']); kg('rejoin',x,'Pay'); settle(); kg('isolate',x,'Pay',*one('heron','two')); close({e:w for e,w in cites(u,'heronshut').items()}|{e:w for e,w in c.items() if w=='heronshut'},'heronshut'); settle(); ok('rights on an old section do not open a new one of the same name',not sees(bob,'heronshut') and sees(bob,'kiwishut')==['kiwishut'],sees(bob,'heronshut','kiwishut'))
c=cites(u,'plovershut'); x=h('parent.txt'); kg('isolate',x,'S',*one('plover','one')); settle(); k=kid('parent.txt','S'); kg('allow','bob','doc:'+k); ok('before deleting: the section can be read by one person',sees(bob,'plovershut')==['plovershut']); kg('delete',x); close(c,'plovershut'); ok('a deleted document takes its section with it',not sees(bob,'plovershut') and 'nobody' in kg('who',k),kg('who',k)); checked('names, nested sections, deleted parents')
# 7c tables with merged cells, workbooks with a chart elsewhere, a table that was approved
c=cites(u,'vultureshut','ospreyshut'); x=h('merged.html'); kg('isolate',x,'S','from','Confidential part begins','to','Hall of ospreyshut'); close(c,'vultureshut','ospreyshut'); settle(); q=[u('table_query',document=x,op='sum',column='col3',group_by='col1'),u('table_query',document=x,op='describe')]; ok('no cell keeps a value from an isolated row',not re.search('osprey|Site|Phase',json.dumps(q)) and q[0].get('value')=='90',q)
ok('names of sheets are shown and understood',(o:=fails('isolate',h('book.xlsx'),'Q','sheet','Nowhere')) and '1 "Stock"' in o and '3 "Plan"' in o,o)
x=h('uneven.csv'); kg('approve',x); settle(); ok('approved',sees(u,'lapwingshut')==['lapwingshut'],state('uneven.csv')); c=cites(u,'lapwingshut'); kg('isolate',x,'S','from','lapwingshut','to','lapwingshut'); close(c,'lapwingshut'); settle(); ok('an approved table can be isolated and stays approved',sees(u,'unevenopen')==['unevenopen'],state('uneven.csv')); checked('tables')
# 7d an open file is overwritten with nearly the same text; a right on the very copy; erased content in another form
c=cites(u,'kestrelshut'); kg('restrict',h('closed.txt')); close(c,'kestrelshut'); tool('t=open("closed.txt").read(); W("lunch.txt",t+" ",50)'); scan(); settle(); ok('an open file overwritten with nearly the same text is restricted',state('lunch.txt')[0][1]==1,state('lunch.txt')); ok('the owner sees why','lunch.txt' in kg('problems') and 'nearly the same content' in kg('problems'),kg('problems'))
c=cites(u,'dunlinshut'); kg('allow','bob','doc:'+h('direct copy.txt')); o=kg('restrict',h('direct.txt')); kg('restrict',h('direct copy.txt')); close(c,'dunlinshut'); o2=kg('restrict',h('direct.txt')); ok('the owner is told of a right on the very copy','direct copy.txt' in o and 'somebody has a right on the very document' in o2,[o,o2])
c=cites(u,'merlinshut','snipeshut'); x=h('erase.txt'); kg('delete',x); kg('purge',x); y=h('part.txt'); kg('isolate',y,'S',*one('snipe','one')); settle(); z=kid('part.txt','S'); close(c,'merlinshut','snipeshut'); kg('delete',z); ok('a section cannot be erased by itself',fails('purge',z)); kg('delete',y); kg('purge',y); ok('nothing works on an erased document',fails('rejoin',y,'S') and fails('isolate',y,'T',*one('snipe','one')))
tool('t=open("erase.txt").read(); W("erase again.txt",t+" \\n",50)'); scan(); settle(); ok('nearly the same content as an erased document is restricted',state('erase again.txt')[0][1]==1 and state('part.txt')[0][0]=='purged',[state('erase again.txt'),state('part.txt')]); checked('second review')
# 8 things in a folder that are not documents
tool('''W("/e/outside/passwords.txt","The outer secret is junipershut and must never be read by this system at all."); os.symlink("/e/outside/passwords.txt","link.txt"); os.symlink("/e/outside","linked"); os.mkfifo("pipe.txt")
for f,t in(("manifest.json","{}"),("kg.db","x"),("notes.txt","A backup mentions junipershut in one of its texts, which nobody may read.")): W("backup/20260101-000000/"+f,t)
W("backup/originals/ab/"+"ab"*32,"An original mentions junipershut and its long story about the winter.")'''); close({},'junipershut'); print(scan()); settle(); ok('links, pipes and backups are left alone',sql("SELECT COUNT(*) FROM imports WHERE path LIKE '%link%' OR path LIKE '%backup%' OR path LIKE '%pipe%' OR path LIKE '%abab%'")==[[0]],sql('SELECT path FROM imports')); checked('things that are not documents')
# 9 a file moves while it is being read
tool('PDF("big.pdf",[[f"Page {i+1} of the big book about cypressopen, reference BK-{i+1:05d}"] for i in range(400)])\nos.utime("big.pdf",(time.time()-50,)*2)'); scan(); seen=False
for _ in range(100):
    if state('big.pdf')[0][0]=='reading': seen=True; break
    time.sleep(.1)
tool('os.rename("big.pdf","renamed.pdf")'); print(scan()); settle(); ok('moved while it was read: one document under the new name',seen and sql("SELECT i.path,i.step,d.title FROM imports i JOIN docs d ON d.doc_key=i.path WHERE i.path LIKE '%big.pdf' OR i.path LIKE '%renamed.pdf'")==[[root+'/renamed.pdf','active','renamed.pdf']] and sees(u,'BK-00399')==['BK-00399'],[seen,sql("SELECT path,step,err FROM imports WHERE path LIKE '%.pdf'")])
# 10 going back to an old copy
def ops(img,*a,**k): return sh('docker','run','--rm','--network','none','--user','0','-v',P+'_data:/data','-v',P+'_originals:/originals','-v',B+':/to',img+':'+tag,*a,**k)
E=['elmshut','rowanshut','hollyshut','yewshut']
tool('NOTE='+repr(NOTE('elm'))+'\nW("p1.txt","The plan for the takeover of rowanshut was written down on two sheets of yellow paper."); W("p2.txt","The illness of the director is called hollyshut and is known to three people only."); W("p3.txt",NOTE); W("p4.txt","The offer of the bidder yewshut was opened too early by a clerk in the purchasing office.")'); scan(); settle(); c=cites(u,*E); ok('readable when the copy is made',len(set(c.values()))==4,c)
ops('kg-gateway','backup','/to/one'); kg('restrict',h('p1.txt')); kg('delete',h('p2.txt')); kg('isolate',h('p3.txt'),'Accident',*SEC); kg('deny','reader','doc:'+h('p4.txt')); close(c,*E); settle()
tool('[os.rename(f"p{i}.txt",f"new name {i}.txt") for i in(1,2,3,4)]; shutil.copy("new name 1.txt","another.txt"); os.utime("another.txt",(time.time()-50,)*2)'); print(scan()); settle(); checked('before going back')
pause.set(); quiet.wait(20); time.sleep(.5); dc('stop'); print(ops('kg-gateway','restore','/to/one')); ops('kg-core','chown','-R','65532:65532','/data','/originals'); pause.clear(); dc('up','-d'); wait(); time.sleep(4); settle(); ok('after going back, before the folder is looked at',not sees(u,*closed),sees(u,*closed)); print(scan()); settle(); time.sleep(1)
ok('after going back: open parts are open, closed ones closed',sees(u,'elmopen')==['elmopen'] and not sees(u,*closed),[sees(u,*closed),sql('SELECT i.path,i.step,d.restricted,d.deleted,i.err FROM imports i LEFT JOIN docs d ON d.doc_key=i.path')]); checked('going back to an old copy')
ok('the rights record agrees',subprocess.run(['docker','exec',P+'-gateway-1','/kg','check'],env=ENV,capture_output=True).returncode==0,kg('check',check=False))
# 11 tokens
c=user('temp','sec'); ok('a new person reads',sees(c,'elmopen')==['elmopen']); t=kg('token','temp').split()[-1]; c('search',query='elmopen'); ok('a replaced token stops at once',c.status==401,c.status); c=MCP(t); kg('user-off','temp'); c('search',query='elmopen'); ok('a switched-off person stops at once',c.status==401,c.status); r=subprocess.run(['docker','exec',P+'-gateway-1','/kg','token','temp'],env=ENV,capture_output=True); ok('no new token for somebody who is switched off',r.returncode!=0 and b'kg_' not in r.stdout,r.stdout)
stop[0]=1; [x.join() for x in th]; ok(f'the reader without the right asked {asked[0]} times and got nothing',asked[0]>1000 and not leaks,[asked[0],leaks[:10]]); bad=sum(not c[1] for c in C); save('E22',sys.argv[1],dict(checks=C,asked=asked[0],leaks=leaks)); print('failed',bad,'of',len(C),'asked',asked[0])
if not bad: dc('down','-v'); [sh('docker','volume','rm','-f',x,check=False) for x in(V,B)]
