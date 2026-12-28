"""E10: every citation leads to the exact place in the stored original, and an old citation stays valid after the document changes.
args: output name, passages per format; environment COLS: collections, default bulk,formats. The comparison itself is done by another program (e10_compare.py) with other readers."""
import random, tempfile, shutil
from kgt import *
OUT,N=sys.argv[1],int(sys.argv[2]); settle(); COLS=os.environ.get('COLS','bulk,formats').split(','); u=user('cite',*COLS); R=random.Random(int(sys.argv[3]) if len(sys.argv)>3 else 3); by={}
rows=sql("SELECT d.title,d.handle,v.sha,h.first_span,h.last_span,(SELECT src FROM spans s WHERE s.version=v.id AND s.i=h.first_span),h.i,v.id FROM chunks h JOIN versions v ON v.id=h.version JOIN docs d ON d.active_version=v.id JOIN collections c ON c.id=d.collection WHERE c.name IN('"+"','".join(COLS)+"') AND NOT d.deleted AND NOT d.restricted ORDER BY 1,7")
for x in rows: by.setdefault((x[0].rsplit('.',1)[-1].lower(),x[5]),[]).append(x)
pick=[]
for k,L in sorted(by.items()): R.shuffle(L); pick+=[(k,x) for x in L[:min(N,30) if k[1]=='ocr' else N]]
hs=sorted({x[1] for _,x in pick}); ids={}
for l in kg('cite-all','all').splitlines(): v,a,b,e=l.split('\t'); ids[int(v),int(a),int(b)]=e
X=[]
for (ext,src),x in pick:
    y=u('fetch',evidence_id=ids[x[7],x[3],x[4]])
    t0=time.time() # opening something reaches the gateway a moment later on a busy computer
    while 'evidence' not in y and time.time()-t0<5: time.sleep(.1); y=u('fetch',evidence_id=ids[x[7],x[3],x[4]]); late=round(time.time()-t0,1); print('late by',late,'s')
    if 'evidence' not in y: raise SystemExit(f'cannot open {x}: {y}')
    y=y['evidence']; X.append(dict(ext=ext,src=src,sha=x[2],title=x[0],text=y['text'],where=y['where'],h=x[1],a=x[3],b=x[4]))
S={}
for i in range(0,len(hs),200):
    for h,j,t in sql(f"SELECT d.handle,s.i,s.txt FROM spans s JOIN docs d ON d.active_version=s.version WHERE d.handle IN({','.join('?'*len(hs[i:i+200]))})",*hs[i:i+200]): S[h,j]=t
for x in X: x['parts']=[[S[x['h'],x['a']+i],w] for i,w in enumerate(x.pop('where'))]
tmp=HERE+'/tests/data/e10.json'; json.dump(X,open(tmp,'w',encoding='utf8'),ensure_ascii=False)
root=os.path.dirname(HERE).replace(chr(92),'/')
print(sh('docker','run','--rm','--network','none','--memory','2500m','-v',root+':/work','-v',P+'_originals:/originals:ro','-v','rfprobe_store:/store:ro',os.environ.get('LAB','rfprobe-lab:dev'),'python','/work/system/tests/e10_compare.py','/work/system/tests/data/e10.json','/work/system/tests/data/e10_out.json')); os.remove(tmp)
res=json.load(open(HERE+'/tests/data/e10_out.json',encoding='utf8')); os.remove(HERE+'/tests/data/e10_out.json')
# old version: import a file, cite it, replace it, open the old citation
def put(t):
    py("""import os,sys; sys.path.insert(0,'/app'); from scan import scan
os.makedirs('/tmp/v',exist_ok=True); open('/tmp/v/policy.md','w').write(sys.argv[1])
print(scan(c,'/tmp/v','bulk','D:/test/v'+sys.argv[2],settle=0.1))""",t,M.split()[1]); settle()
M=f'Regulation {int(time.time())} of the harbour office.'; put(f'# Leave policy\n\nStaff receive 18 days of leave per year. {M}\n'); t0=time.time(); e1=None # new words each time: a copy of something deleted would stay closed
while not e1 and time.time()-t0<10: e1=next((x for x in u('search',query='days of leave per year '+M)['results'] if x['title']=='policy.md'),None)
print('found after',round(time.time()-t0,1),'s')
put(f'# Leave policy\n\nStaff receive 21 days of leave per year. {M}\n'); t0=time.time(); z=[]
while not z and time.time()-t0<10: z=[x for x in u('search',query='days of leave per year '+M)['results'] if x['title']=='policy.md'] # between the old version and the new one a document can be missing for a moment
print('new version found after',round(time.time()-t0,1),'s'); f=u('fetch',evidence_id=e1['evidence_id'])
o=dict(old_text_kept='18 days' in f['evidence']['text'],marked_not_current=f['is_current_version'] is False,search_returns_only_new=bool(z) and all('18 days' not in x['text'] for x in z),versions=[e1['version'],z[0]['version'] if z else None])
kg('restrict',e1['document']); o['old_citation_dies_when_restricted']=u('fetch',evidence_id=e1['evidence_id']).get('error')=='not_found'; kg('delete',e1['document']); res['old_version']=o; print(o)
res['pass']=res['places']==res['correct'] and all(v is True for k,v in o.items() if k!='versions'); save('E10',OUT,res); print('pass',res['pass'])
