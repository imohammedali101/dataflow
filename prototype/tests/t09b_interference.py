"""T9 part 2. (a) revoke while a search is paused between finding and releasing passages. (b) does a hidden document change what others see?
(b) compares every answer byte for byte with the hidden documents still in the index and after they were physically removed and the index was merged.
args: out paused_gateway_url"""
import sys,json,time,threading,requests,statistics as st,os
sys.path.insert(0,'/work/prototype/tests'); import mcpc; from mcpc import *
OUT,PG=sys.argv[1:3]; c=db(); k=c.cursor(); A=('elastic',os.environ['ELASTIC_PASSWORD']); ES='http://es:9200'; C=[]; ok=lambda n,v,i=None: C.append([n,bool(v),i])
k.execute("DELETE FROM users WHERE name IN('ta','tb','tc')"); adm=mkuser(k,'ta',admin=1); rd=mkuser(k,'tb'); one=mkuser(k,'tc'); cols=[x[0] for x in q(k,'SELECT id FROM collections ORDER BY id')]
k.execute("UPDATE docs SET restricted=0,deleted=0"); k.execute("INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',%s,'c',%s,'*',1)",(rd[0],cols[0]))
D=q(k,'SELECT d.id,d.handle,v.id,v.rf_doc,d.title FROM docs d JOIN versions v ON v.id=d.active_version WHERE d.collection=%s AND v.rf_doc IS NOT NULL ORDER BY d.id',cols[0]); first=lambda v: q(k,'SELECT search_text FROM chunks WHERE version=%s ORDER BY i LIMIT 1',v)[0][0]
k.execute('UPDATE policy_rev SET rev=rev+1'); d=D[0]; t=first(d[2])[:150]
# (a)
res=[]
for i in range(6):
    admin(adm[1],action='grant',subject='u',sid=one[0],object='d',oid=d[0],op='*',effect=1); mcpc.GW=PG; r=Raw(one[1]); box={}
    def go(): box['x']=r.tool('search',query=t); box['b']=r.body
    th=threading.Thread(target=go); t0=time.time(); th.start(); time.sleep(1.2); s=admin(adm[1],action='revoke',subject='u',sid=one[0],object='d',oid=d[0]); rev=time.time()-t0; th.join(); res.append(dict(revoked_at=round(rev,2),answered_at=round(time.time()-t0,2),results=len(box['x'].get('results',['error'])),title_in_body=d[4] in box['b'])); mcpc.GW='http://gateway:8800'
ok('a revocation during a search removes the passage from that same answer',all(x['results']==0 and not x['title_in_body'] and x['revoked_at']<x['answered_at'] for x in res),res)
admin(adm[1],action='grant',subject='u',sid=one[0],object='d',oid=d[0],op='*',effect=1); mcpc.GW=PG; ok('control: without revocation the paused search does return it',len(Raw(one[1]).tool('search',query=t)['results'])>0); mcpc.GW='http://gateway:8800'
# (b)
def run(Q):
    r=Raw(rd[1]); o=[]; ms=[]
    for x in Q: r.tool('search',query=x,limit=20); o.append(r.body); ms.append(r.ms)
    return o,round(st.median(ms),1)
def merge(): requests.post(f'{ES}/ragflow_*/_forcemerge?max_num_segments=1',auth=A,timeout=300).raise_for_status(); requests.post(f'{ES}/ragflow_*/_refresh',auth=A).raise_for_status(); time.sleep(2)
def purge(ids):
    for x in ids: requests.post(f'{ES}/ragflow_*/_delete_by_query?refresh=true&conflicts=proceed',auth=A,json=dict(query=dict(term=dict(doc_id=x)))).raise_for_status()
    merge()
def order(b): return [e['evidence_id'] for e in json.loads(b)['result']['structuredContent']['results']]
def compare(name,hidden,must):
    Q=[first(v)[:80] for _,_,v,_,_ in hidden]+['EQ-1003 budget',"generator running hours",'বার্ষিক রক্ষণাবেক্ষণ বাজেট','site insured value','conveyor belt Sylhet','daily output kg','forklift','বয়লার','See also document','inspector register']+[first(x[2])[:60] for x in D[-6:]]
    merge(); run(Q); a,ma=run(Q); a2,_=run(Q); purge([x[3] for x in hidden]); run(Q); b,mb=run(Q); ch=[i for i in range(len(Q)) if a[i]!=b[i]]; se=[i for i in ch if set(order(a[i]))!=set(order(b[i]))]
    ok(name,not ch if must else True,dict(queries=len(Q),repeat_run_differs=sum(x!=y for x,y in zip(a,a2)),changed_answers=len(ch),changed_members=len(se),changed_order_only=len(ch)-len(se),median_ms_present=ma,median_ms_absent=mb,expected_zero=must)); return len(ch)
if len(cols)>1:
    H=q(k,'SELECT d.id,d.handle,v.id,v.rf_doc,d.title FROM docs d JOIN versions v ON v.id=d.active_version WHERE d.collection=%s AND v.rf_doc IS NOT NULL LIMIT 30',cols[1]); compare('hidden documents in ANOTHER domain change nothing',H,True)
h=D[1:6]; [k.execute('UPDATE docs SET restricted=1 WHERE id=%s',(x[0],)) for x in h]; k.execute('UPDATE policy_rev SET rev=rev+1'); n=compare('hidden documents in the SAME domain (reported, not required)',h,False)
json.dump(C,open(OUT,'w',encoding='utf8'),ensure_ascii=False,indent=1,default=str); [print(*x) for x in C]
