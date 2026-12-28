"""T13 faults, driven by t13_faults.sh. Steps: count | quiet | answers FILE | lose | compare A B | down | report"""
import sys,json,time,os,requests
sys.path.insert(0,'/work/prototype/tests'); sys.path.insert(0,'/work/prototype/extractor'); from mcpc import *
S=sys.argv[1]; COL=2; ST='/store/faults.json'; A=('elastic',os.environ['ELASTIC_PASSWORD']); ES='http://es:9200'
def st(**k_): d=json.load(open(ST)) if os.path.exists(ST) else {}; d.update(k_); json.dump(d,open(ST,'w'),indent=1,default=str); return d
if S=='down': # policy store unreachable: every tool must refuse
    t=open('/store/faults_token').read(); r=Raw(t); o={}
    for n,a in dict(search=dict(query='pump'),list_documents={},fetch=dict(evidence_id='a'*26),related=dict(document='a'*26)).items():
        try: x=r.tool(n,**a); o[n]=x
        except Exception as e: o[n]=type(e).__name__
    st(policy_store_down=o,policy_store_down_ok=all(not(isinstance(x,dict) and ('results' in x or 'documents' in x or 'evidence' in x)) for x in o.values())); print(o); sys.exit()
c=db(); k=c.cursor()
if S=='user': u,t=mkuser(k,'tf'); k.execute("INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',%s,'c',%s,'*',1)",(u,COL)); k.execute('UPDATE policy_rev SET rev=rev+1'); open('/store/faults_token','w').write(t)
if S=='count': print(q(k,"SELECT COUNT(*) FROM imports WHERE collection=%s AND step='active'",COL)[0][0])
if S=='tally':
    ds=q(k,'SELECT rf_dataset FROM collections WHERE id=%s',COL)[0][0]; requests.post(f'{ES}/ragflow_*/_refresh',auth=A); n=requests.post(f'{ES}/ragflow_*/_count',auth=A,json=dict(query=dict(term=dict(kb_id=ds)))).json()['count']; J='FROM docs d JOIN versions v ON v.id=d.active_version WHERE d.collection=%s AND NOT d.deleted'
    o=dict(states=dict(q(k,'SELECT step,COUNT(*) FROM imports WHERE collection=%s GROUP BY step',COL)),errors=[x[0] for x in q(k,'SELECT DISTINCT err FROM imports WHERE collection=%s AND err IS NOT NULL LIMIT 8',COL)],chunks=q(k,f'SELECT COUNT(*) FROM chunks WHERE version IN(SELECT v.id {J})',COL)[0][0],index_entries=n,versions=q(k,'SELECT COUNT(*) FROM versions v JOIN docs d ON d.id=v.doc WHERE d.collection=%s',COL)[0][0],documents=q(k,'SELECT COUNT(*) FROM docs WHERE collection=%s',COL)[0][0]); st(**{sys.argv[2]:o}); print(sys.argv[2],o)
if S=='retry': k.execute("UPDATE versions v JOIN imports i ON i.version=v.id SET v.state='extracted',v.rf_doc=NULL,i.step='extracted',i.state='working',i.attempts=0 WHERE i.collection=%s AND i.step='failed' AND i.err LIKE 'index:%%'",(COL,)); print('retry',k.rowcount)
if S=='quiet':
    import importer; cc=importer.db(); ix=importer.Index(cc,COL); v,rid,rf_,doc=q(k,"SELECT v.id,v.rf_doc,ch.rf_chunk,v.doc FROM docs d JOIN versions v ON v.id=d.active_version JOIN chunks ch ON ch.version=v.id WHERE d.collection=%s ORDER BY v.id LIMIT 1",COL)[0]
    requests.post(f'{ES}/ragflow_*/_delete_by_query?refresh=true',auth=A,json=dict(query=dict(ids=dict(values=[rf_])))).raise_for_status(); r1=importer.publish(cc,ix,v,A); st(missing_index_chunk=r1,missing_index_chunk_ok=r1!='active'); print('one chunk removed quietly ->',r1)
    k.execute("UPDATE imports SET step='extracted',state='working' WHERE version=%s",(v,))
if S=='answers':
    r=Raw(open('/store/faults_token').read()); T=[x[0] for x in q(k,"SELECT ch.search_text FROM chunks ch JOIN docs d ON d.active_version=ch.version WHERE d.collection=%s ORDER BY MD5(ch.search_text) LIMIT 40",COL)]; json.dump([[e['evidence_id'] for e in r.tool('search',query=t[:90],limit=5)['results']] for t in T],open(sys.argv[2],'w')); print('answers saved',len(T))
if S=='lose':
    ds=q(k,'SELECT rf_dataset FROM collections WHERE id=%s',COL)[0][0]; n=requests.post(f'{ES}/ragflow_*/_delete_by_query?refresh=true&conflicts=proceed',auth=A,json=dict(query=dict(term=dict(kb_id=ds)))).json()['deleted']; requests.post(f'{ES}/ragflow_*/_forcemerge?max_num_segments=1',auth=A,timeout=300); k.execute("UPDATE versions v JOIN docs d ON d.active_version=v.id SET v.rf_doc=NULL WHERE d.collection=%s",(COL,)); k.execute("UPDATE imports SET step='extracted',state='working' WHERE collection=%s AND step='active'",(COL,)); k.execute('UPDATE policy_rev SET rev=rev+1'); print('index entries deleted',n)
if S=='compare':
    a,b=(json.load(open(x)) for x in sys.argv[2:4]); st(rebuild=dict(questions=len(a),same_members=sum(set(x)==set(y) for x,y in zip(a,b)),same_order=sum(x==y for x,y in zip(a,b)),same_first=sum(x[:1]==y[:1] for x,y in zip(a,b)))); print(st()['rebuild'])
if S=='report': json.dump(st(),open(sys.argv[2],'w'),indent=1,default=str); print(json.dumps(st(),indent=1,default=str)[:3000])
