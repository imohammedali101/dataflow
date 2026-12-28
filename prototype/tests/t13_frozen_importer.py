"""T13. An importer freezes inside a transaction. How long does an access restriction wait? Uses the importer's own connection settings."""
import sys,json,time,threading
sys.path.insert(0,'/work/prototype/tests'); sys.path.insert(0,'/work/prototype/extractor'); import mcpc; from mcpc import *; import importer
c=db(); k=c.cursor(); k.execute("DELETE FROM users WHERE name='tfz'"); u,t=mkuser(k,'tfz',admin=1); k.execute('UPDATE policy_rev SET rev=rev+1'); D=[r[0] for r in q(k,"SELECT id FROM docs WHERE collection=2 AND active_version IS NOT NULL ORDER BY id LIMIT 2")]; O={}
def ask(did): t0=time.time(); r=httpx.post(GW+'/admin/policy',json=dict(action='restrict',oid=did),headers={'Authorization':f'Bearer {t}'},timeout=90); return dict(answer=r.status_code,seconds=round(time.time()-t0,2),active=q(k,'SELECT restricted FROM docs WHERE id=%s',did)[0][0])
def frozen(sql,args,conn):
    x=conn.cursor(); conn.begin(); x.execute(sql,args); return conn # and then does nothing more
def undo():
    for d in D: httpx.post(GW+'/admin/policy',json=dict(action='unrestrict',oid=d),headers={'Authorization':f'Bearer {t}'},timeout=90)
O['nothing_frozen']=ask(D[0]); undo()
h=frozen('SELECT id FROM docs WHERE id=%s FOR UPDATE',(D[0],),importer.db()); O['new_importer_other_document']=ask(D[1]); O['new_importer_same_document']=ask(D[0]); undo()
if len(sys.argv)>2:
    h2=mcpc.db(); h2.autocommit(False); frozen('UPDATE policy_rev SET rev=rev+1 WHERE id=1',(),h2); O['old_importer']=ask(D[1]); h2.rollback(); undo()
k.execute("DELETE FROM users WHERE name='tfz'"); json.dump(O,open(sys.argv[1],'w'),indent=1); print(json.dumps(O,indent=1))
