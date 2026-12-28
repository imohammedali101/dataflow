"""T12 bulk import with a hard kill in the middle, then full accounting: every file, chunk, index entry and version is counted.
args: folder collection out [kill_after_active]"""
import sys,os,json,time,subprocess,signal,requests
sys.path.insert(0,'/work/prototype/tests'); from mcpc import *
ROOT,COL,OUT=sys.argv[1],int(sys.argv[2]),sys.argv[3]; KILL=int(sys.argv[4]) if len(sys.argv)>4 else 0; W=os.environ.get('WORKERS','2'); c=db(); k=c.cursor(); ES='http://es:9200'; A=('elastic',os.environ['ELASTIC_PASSWORD'])
act=lambda: q(k,"SELECT COUNT(*) FROM imports WHERE collection=%s AND step='active'",COL)[0][0]
def go(): return subprocess.Popen([sys.executable,'/work/prototype/extractor/importer.py',ROOT,str(COL),'--workers',W,'--batch','16'],stdout=open(OUT+'.log','a'),stderr=subprocess.STDOUT,start_new_session=True)
t0=time.time(); p=go(); killed=None; line={}
while p.poll() is None:
    time.sleep(1); n=act()
    for m in(20,100,250,500,750,1000):
        if n>=m and m not in line: line[m]=round(time.time()-t0); print(m,'active after',line[m],'s',flush=True)
    if KILL and killed is None and act()>=KILL: os.killpg(p.pid,signal.SIGKILL); p.wait(); killed=dict(at_active=act(),at_s=round(time.time()-t0),states=dict(q(k,'SELECT step,COUNT(*) FROM imports WHERE collection=%s GROUP BY step',COL))); print('killed',killed,flush=True); time.sleep(2); p=go()
secs=time.time()-t0; files=[f for d,_,fs in os.walk(ROOT) for f in fs if not f.startswith('_')]; st=dict(q(k,'SELECT step,COUNT(*) FROM imports WHERE collection=%s GROUP BY step',COL))
one=lambda s,*a: q(k,s,*a)[0][0]; J='FROM docs d JOIN versions v ON v.id=d.active_version WHERE d.collection=%s'
ds=one('SELECT rf_dataset FROM collections WHERE id=%s',COL); requests.post(f'{ES}/ragflow_*/_refresh',auth=A); n_es=requests.post(f'{ES}/ragflow_*/_count',auth=A,json=dict(query=dict(term=dict(kb_id=ds)))).json()['count']
n_ch=one(f'SELECT COUNT(*) FROM chunks WHERE version IN(SELECT v.id {J})',COL); sz=requests.get(f'{ES}/_cat/indices/ragflow_*?format=json&bytes=b',auth=A).json()
R=dict(files=len(files),states=st,accounted=sum(st.values())==len(files),seconds=round(secs),files_per_hour=round(len(files)/secs*3600),killed=killed,
 active_docs=one(f'SELECT COUNT(*) {J}',COL),seconds_to_active=line,docs_with_two_active=one("SELECT COUNT(*) FROM (SELECT v.doc FROM versions v JOIN docs d ON d.id=v.doc WHERE d.collection=%s AND v.state='active' GROUP BY 1 HAVING COUNT(*)>1) x",COL),versions=one('SELECT COUNT(*) FROM versions v JOIN docs d ON d.id=v.doc WHERE d.collection=%s',COL),duplicate_versions=one('SELECT COUNT(*) FROM (SELECT v.doc,v.sha FROM versions v JOIN docs d ON d.id=v.doc WHERE d.collection=%s GROUP BY 1,2 HAVING COUNT(*)>1) x',COL),
 chunks=n_ch,index_entries=n_es,index_matches=n_ch==n_es,chunks_without_index_id=one(f'SELECT COUNT(*) FROM chunks WHERE rf_chunk IS NULL AND version IN(SELECT v.id {J})',COL),links=dict(q(k,'SELECT type,COUNT(*) FROM links GROUP BY type')),
 extract_s=dict(p50=None),index_bytes={x['index'][:12]:int(x['store.size']) for x in sz},problems=q(k,"SELECT path,step,err FROM imports WHERE collection=%s AND step<>'active' LIMIT 20",COL))
v=sorted(x[0] for x in q(k,'SELECT t_extract FROM imports WHERE collection=%s AND t_extract IS NOT NULL',COL)); R['extract_s']=dict(p50=round(v[len(v)//2],2),p95=round(v[int(len(v)*.95)],2),max=round(v[-1],2)) if v else {}
bf={}; [bf.setdefault(os.path.splitext(a)[1],[]).append(b) for a,b in q(k,'SELECT path,t_extract FROM imports WHERE collection=%s AND t_extract IS NOT NULL',COL)]; R['extract_mean_s_by_format']={a:round(sum(b)/len(b),2) for a,b in sorted(bf.items())}
R['pass']=bool(R['accounted'] and R['index_matches'] and not R['duplicate_versions'] and not R['docs_with_two_active'] and not R['chunks_without_index_id'] and st.get('active',0)>=.95*len(files)); json.dump(R,open(OUT,'w'),indent=1,default=str); print(json.dumps(R,indent=1,default=str))
