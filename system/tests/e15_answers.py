"""E15: check_answer finds wrong numbers, codes and quotations; pictures can be opened; search answers name conflicts and newer versions. args: output name"""
import random, re, base64
from kgt import *
settle(); C=[]; u=user('answers','bulk','pictures'); R=random.Random(2); K=json.load(open(HERE+'/tests/data/bulk_key.json',encoding='utf8'))
def ok(n,v,i=None): C.append([n,bool(v),i]); print('ok  ' if v else 'FAIL',n,i if i is not None and (not v or isinstance(i,(int,str))) else '',flush=True)
Q=[x for x in K['questions'] if x.get('type')=='exact_id']; R.shuffle(Q); n=good=caught=quote=badquote=0; miss=[]
for x in Q[:80]:
    r=u('search',query=x['q'],limit=3)['results']; e=next((e for e in r if x['must'][0] in e['text']),None)
    if not e: continue
    n+=1; v=x['must'][0]; code=re.search(r'EQ-\d+',x['file'])[0]
    y=u('check_answer',answer=f'For {code} the value is {v}.',evidence_ids=[e['evidence_id']]); good+=y['problems']==0
    if y['problems']: miss.append((x['q'],y['claims']))
    d=next(c for c in v if c.isdigit()); w=v.replace(d,str((int(d)+1)%10) if d.isascii() else chr(0x9e6+(ord(d)-0x9e6+1)%10),1); y=u('check_answer',answer=f'For {code} the value is {w}.',evidence_ids=[e['evidence_id']]); caught+=y['problems']==1
    t=e['text'].split('\n'); s=(max(t,key=len)+' ')[:90].rsplit(' ',1)[0]; quote+=u('verify_quote',evidence_id=e['evidence_id'],quote=s)['match']!='not_found'; z=s.split(); z[len(z)//2]='never'; badquote+=u('verify_quote',evidence_id=e['evidence_id'],quote=' '.join(z))['match']=='not_found'
ok('right values are supported',good==n,f'{good}/{n}'); ok('one changed digit is always noticed',caught==n,f'{caught}/{n}'); ok('true quotations pass',quote==n,f'{quote}/{n}'); ok('changed quotations fail',badquote==n,f'{badquote}/{n}'); print(miss[:3])
pics=sql("SELECT p.version,p.i,d.title FROM pics p JOIN docs d ON d.active_version=p.version JOIN collections c ON c.id=d.collection AND c.name='pictures' LIMIT 5")
if pics:
    ids={}
    for l in kg('cite-all','all').splitlines(): v,a,b,e=l.split('\t'); ids.setdefault(int(v),[]).append((int(a),int(b),e))
    v,i,t=pics[0]; e=next(e for a,b,e in ids[v] if a<=i<=b); y=u('fetch',evidence_id=e,picture=True); c=json.loads(u.body)['result']['content']; im=[x for x in c if x['type']=='image']; ok('the picture itself is returned',im and base64.b64decode(im[0]['data'])[:4] in(b'\x89PNG',b'\xff\xd8\xff\xe0'),[x['type'] for x in c]); y=u('fetch',evidence_id=e); ok('and only when asked for',all(x['type']!='image' for x in json.loads(u.body)['result']['content']))
    kg('restrict',sql("SELECT handle FROM docs WHERE active_version=?",v)[0][0]); y=u('fetch',evidence_id=e,picture=True); ok('no picture of a restricted document','error' in y); kg('unrestrict',sql("SELECT handle FROM docs WHERE active_version=?",v)[0][0])
else: ok('the test set contains pictures',False)
V=[l for l in K['links'] if l[2]=='version_of']; hit=0
for a,b,_ in V:
    r=u('search',query=re.search(r'EQ-\d+',a)[0]+' record',limit=5)['results']; hit+=any({e['title'],*[x['title'] for x in e.get('also_in',[])],*[x['title'] for x in e.get('connections',[])]}>={a,b} for e in r)
ok('older and newer versions are named together',hit>=.95*len(V),f'{hit}/{len(V)}')
L=sql("SELECT da.title,db.title,l.why FROM links l JOIN docs da ON da.id=l.a JOIN docs db ON db.id=l.b WHERE l.type='changed_value' LIMIT 12"); hit=0
for a,b,w in L: r=u('search',query=re.search(r'EQ-\d+',a)[0]+' record',limit=5)['results']; hit+=any(x['relation']=='changed_value' for e in r for x in e.get('connections',[]))
ok('changed values are shown with both numbers',hit>=.9*len(L),f'{hit}/{len(L)}')
save('E15',sys.argv[1],dict(checks=C)); print('failed',sum(not c[1] for c in C),'of',len(C))
