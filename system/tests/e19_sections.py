"""E19: isolated sections. A part of a document gets rights of its own; for everybody else it never existed. Own copy of the system: KG_PROJECT=kgs KG_PORT=8805. args: output name"""
from kgt import *
import re
C=[]; T0=time.time(); root='D:/sec'
def ok(n,v,i=None): C.append([n,bool(v),i]); print('ok  ' if v else 'FAIL',n,i if i is not None and (not v or isinstance(i,(int,str))) else '',f'{time.time()-T0:.0f}s',flush=True)
dc('down','-v'); dc('up','-d') # a failed run keeps its data for looking at it, so the next one starts clean
for _ in range(120):
    if running(): break
    time.sleep(.5)
V=P+'_files'; sh('docker','volume','rm',V,check=False); sh('docker','volume','create',V); kg('collection','sec'); tag=os.environ.get('KG_TAG','dev')
def tool(code): return sh('docker','run','--rm','-i','--network','none','--user','0','-v',V+':/e','rfprobe-lab:dev','python','-',inp='import os,time\nos.makedirs("/e/f",exist_ok=True); os.chdir("/e/f")\n'+PDF+code)
def scan(): return sh('docker','run','--rm','--network','none','-e','ORIGINALS=/originals','-v',P+'_data:/data','-v',P+'_originals:/originals','-v',V+':/e:ro','kg-core:'+tag,'python','scan.py','/e/f','sec',root)
MAKE='''
import openpyxl
def pdf(name,pages): PDF(name,pages); os.utime(name,(time.time()-99,)*2)
P=[["Annual report of the harbour office","The harbour handled 412 ships this year."],["Repairs to the northern pier cost 88,400 taka."],["Salaries of the directors","The director Karim earns 912,345 taka per month in total."],["The deputy Salma earns 733,210 taka, see contract HB-7781."],["Outlook","A second crane will arrive in the spring of next year."]]
'''
tool(MAKE+'''pdf("report.pdf",P)
w=openpyxl.Workbook(); s=w.active; s.title="Stock"; [s.append(r) for r in (["Item","Pieces"],["rope",40],["anchor",7])]; t=w.create_sheet("Wages"); [t.append(r) for r in (["Person","Wage"],["Karim",912345],["Salma",733210])]; w.save("book.xlsx"); os.utime("book.xlsx",(time.time()-99,)*2)
open("notes.txt","w").write("Minutes of the harbour meeting in March.\\n\\nThe canteen will be painted in light green colour.\\n\\nConfidential part begins with the accident.\\n\\nThe crane operator was injured because the brake SX-4410 failed.\\n\\nEnd of the confidential part, back to business.\\n\\nThe next meeting takes place on the first of June."); os.utime("notes.txt",(time.time()-99,)*2)''')
print(scan()); settle(); H=dict(sql('SELECT title,handle FROM docs')); u=user('reader','sec'); b=user('boss','sec'); SECRET=re.compile(r'Karim|Salma|912[,.]?345|733[,.]?210|HB-7781|SX-4410|brake|injured|Salaries|Wages|Confidential|§',re.I)
Q=['director salary per month','HB-7781','SX-4410','who was injured in the accident','wage of Salma','912,345','Karim','harbour report','crane','rope pieces','canteen','confidential']
def look(m): # everything this person can see, as text
    o=[]
    for q in Q: m('search',query=q,limit=20); o.append(m.body.decode())
    L=m('list_documents')['documents']; o.append(m.body.decode())
    for d in L:
        m('related',document=d['document']); o.append(m.body.decode()); m('table_query',document=d['document'],op='describe'); o.append(m.body.decode())
        for e in [x for q in ('harbour crane canteen rope',) for x in m('search',query=q,limit=20)['results']]: m('fetch',evidence_id=e['evidence_id'],context=10); o.append(m.body.decode())
    return o
def said(m): return sorted({x for s in look(m) for x in SECRET.findall(re.sub(r'\\?"advice\\?":\s*\\?"[^"]*"','',s))}|({'similar codes'} if 'Similar codes' in m('search',query='HB-7780 SX-4411')['advice'] else set())|{x['text']+' '+x['status'] for x in m('check_answer',answer='Karim earns 912,345 and the code is HB-7781, SX-4410.',evidence_ids=[])['claims'] if x['status']!='not_found'}) # advice repeats the codes of the question itself
ok('before: everything can be found',len(said(u))>8,said(u)); old=u('search',query='salary of the director Karim')['results'][0]['evidence_id']; s0=u('search',query='brake SX-4410')['results'][0]['evidence_id']
x=kg('isolate',H['report.pdf'],'Pay','pages','3-4'); ok('the document disappears at once',u('search',query='harbour ships 412')['results']==[] or all(e['title']!='report.pdf' for e in u('search',query='harbour ships 412')['results']),x)
hp=re.search(r'doc:(\w+)',x)[1]; kg('allow','boss','doc:'+hp); y=kg('isolate',H['notes.txt'],'Accident','from','Confidential part begins','to','End of the confidential part'); z=kg('isolate',H['book.xlsx'],'Wages','sheet','2'); kg('allow','boss','doc:'+re.search(r'doc:(\w+)',z)[1]); settle(); t=next((x for _ in range(20) if len(x:=[a['title'] for a in u('list_documents')['documents']])>2 or time.sleep(.5)),x); ok('the rest is back without the sections',sorted(t)==['book.xlsx','notes.txt','report.pdf'],t)
ok('the rest can still be found',any('412 ships' in e['text'] for e in u('search',query='how many ships did the harbour handle')['results']) and any('second crane' in e['text'] for e in u('search',query='second crane spring')['results']))
ok('no trace of the sections for a normal reader',said(u)==[],said(u)); ok('an old citation into the section is dead','error' in u('fetch',evidence_id=old) and 'error' in u('fetch',evidence_id=s0)); ok('and gives the same answer as an invented one',(u('fetch',evidence_id=old),u.body)[1]==(u('fetch',evidence_id='a'*26),u.body)[1])
r=b('search',query='salary of the director Karim')['results']; ok('who has the right finds the section, with the true page',any('912,345' in e['text'] and e['where'][0].get('page')==3 for e in r),r[:1]); ok('its table can be calculated',any(b('table_query',document=d['document'],op='sum',column='Wage').get('value')=='1645555' for d in b('list_documents')['documents'])); ok('but not the section without a right',not any('SX-4410' in e['text'] for e in b('search',query='SX-4410')['results']))
kg('unrestrict',H['report.pdf']); ok('lifting a restriction does not open the section',said(u)==[],said(u))
# the file changes
tool(MAKE+'P[0].append("This line about the lighthouse was added later on."); pdf("report.pdf",P)'); print(scan()); settle(); ok('a change elsewhere: new version, section still out',any('lighthouse' in e['text'] for e in u('search',query='lighthouse')['results']) and said(u)==[],said(u)); ok('the section follows',any('912,345' in e['text'] for e in b('search',query='salary of the director Karim')['results']))
tool(MAKE+'P[0].append("This line about the lighthouse was added later on."); P[3].append("The driver Rahim earns 401,500 taka and a car."); P[1].append("Zebra crossings were painted."); pdf("report.pdf",P)'); print(scan()); settle(); a=[e['text'] for q in('Rahim driver','401,500','zebra crossings') for e in u('search',query=q)['results']]; ok('a change inside the section: the new version waits, nothing leaks',not any('Rahim' in t or 'Zebra' in t for t in a) and said(u)==[],a[:3]); ok('the owner is told',"isolated section" in kg('problems'),kg('problems')); r=sh('docker','exec',P+'-gateway-1','/kg','approve',H['report.pdf'],check=False); ok('approving is refused',sql("SELECT state FROM versions WHERE doc=(SELECT id FROM docs WHERE handle=?) ORDER BY n DESC LIMIT 1",H['report.pdf'])==[['needs_review']])
kg('isolate',H['report.pdf'],'Pay','pages','3-4'); settle(); ok('after saying again where it is',any('Zebra' in e['text'] for e in u('search',query='zebra crossings')['results']) and said(u)==[] and not any('Rahim' in e['text'] for e in u('search',query='Rahim driver')['results']) and any('Rahim' in e['text'] for e in b('search',query='Rahim driver')['results']))
# copies
tool(MAKE+'''import shutil; shutil.copy("notes.txt","copy.txt"); os.utime("copy.txt",(time.time()-50,)*2); open("quote.txt","w").write("I overheard something.\\n\\nThe crane operator was injured because the brake SX-4410 failed.\\n\\nPlease tell nobody."); os.utime("quote.txt",(time.time()-50,)*2)'''); print(scan()); settle(); ok('a copy of the file, and a file that quotes the section, are restricted by themselves',said(u)==[] and sql("SELECT COUNT(*) FROM docs WHERE title IN('copy.txt','quote.txt') AND restricted=1")==[[2]],said(u))
# rights journal: a database from before the isolation learns of it again
kg('rejoin',H['notes.txt'],'Accident'); settle(); t=time.time(); back=lambda: any('SX-4410' in e['text'] for e in u('search',query='SX-4410')['results'])
while not back() and time.time()-t<10: time.sleep(.1) # the gateway loads new texts a moment after they are stored; how long is shown
ok('put back: visible again',back(),round(time.time()-t,1))
print(kg('check')); save('E19',sys.argv[1],dict(checks=C)); print('failed',sum(not c[1] for c in C),'of',len(C)); dc('down','-v') if all(c[1] for c in C) else None; sh('docker','volume','rm',V,check=False)
