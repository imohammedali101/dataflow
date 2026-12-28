"""T13 backup and restore. Steps: backup | change | restore | replay | check URL. The restored copy lives in its own database and folder."""
import sys,json,os,subprocess,hashlib,shutil,time,gzip
sys.path.insert(0,'/work/prototype/tests'); from mcpc import *
import mcpc
S=sys.argv[1]; B='/store/backup'; ST=B+'/state.json'; J='/runtime/policy_journal.jsonl'; PW=os.environ['MYSQL_PASSWORD']; TABLES='policy_rev users grps members domains collections docs versions spans chunks tabs evidence links grants audit imports ft'.split()
c=db(); k=c.cursor(); my=lambda *a,**kw: subprocess.run(['mysql','--skip-ssl','-hmysql','-uroot','-p'+PW,*a],check=True,stderr=subprocess.DEVNULL,**kw)
def sums(name): k.execute('CHECKSUM TABLE '+','.join(f'{name}.{t}' for t in TABLES)); return {t.split('.')[1]:v for t,v in k.fetchall()}
def sha(p): return hashlib.sha256(open(p,'rb').read()).hexdigest()
save=lambda d: json.dump(d,open(ST,'w'),indent=1); load=lambda: json.load(open(ST))
if S=='backup':
    shutil.rmtree(B,ignore_errors=True); os.makedirs(B); t=time.time(); k.execute("DELETE FROM users WHERE name LIKE 't13%'")
    U={n:mkuser(k,'t13'+n,admin=int(n=='admin')) for n in('admin','reader','leaver','fresh')}; col=q(k,'SELECT id FROM collections ORDER BY id')[0][0]
    for n in('reader','leaver'): k.execute("INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',%s,'c',%s,'*',1)",(U[n][0],col))
    k.execute('UPDATE policy_rev SET rev=rev+1'); D=q(k,'SELECT id,handle,title FROM docs WHERE collection=%s AND active_version IS NOT NULL AND NOT deleted AND NOT restricted ORDER BY id LIMIT 4',col)
    r=Raw(U['reader'][1]); 
    with gzip.open(B+'/kg.sql.gz','wb') as f: p=subprocess.run(['mysqldump','--skip-ssl','-hmysql','-uroot','-p'+PW,'--single-transaction','--routines','kg'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True); f.write(p.stdout)
    shas=[x[0] for x in q(k,'SELECT DISTINCT sha FROM versions')]; os.makedirs(B+'/originals'); [shutil.copyfile(f'/store/{s[:2]}/{s}',f'{B}/originals/{s}') for s in shas]; shutil.copyfile('/runtime/evidence.key',B+'/evidence.key')
    ev=q(k,'SELECT e.id FROM evidence e JOIN versions v ON v.id=e.version WHERE v.doc=%s LIMIT 1',D[3][0]); 
    save(dict(users=U,docs=D,col=col,sums=sums('kg'),originals=len(shas),journal_bytes=os.path.getsize(J),rev=q(k,'SELECT rev FROM policy_rev')[0][0],secs=round(time.time()-t,1),dump_mb=round(os.path.getsize(B+'/kg.sql.gz')/1e6,2))); print('backup',load()['secs'],'s',load()['dump_mb'],'MB dump',len(shas),'originals')
elif S=='change': # what an administrator does after the backup was taken
    d=load(); a=d['users']['admin'][1]; D=d['docs']; R=[admin(a,action='restrict',oid=D[0][0]),admin(a,action='delete',oid=D[1][0]),admin(a,action='revoke',subject='u',sid=d['users']['leaver'][0],object='c',oid=d['col']),admin(a,action='grant',subject='u',sid=d['users']['fresh'][0],object='d',oid=D[3][0],op='*',effect=1)]; print('changes',R)
elif S=='restore':
    d=load(); t=time.time(); my('-e','DROP DATABASE IF EXISTS kg_r; CREATE DATABASE kg_r CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_as_cs'); my('kg_r',input=gzip.open(B+'/kg.sql.gz','rb').read()); s=sums('kg_r'); d['restored_equal']=s==d['sums']; d['table_diff']=[x for x in s if s[x]!=d['sums'][x]]
    bad=[f for f in os.listdir(B+'/originals') if sha(f'{B}/originals/{f}')!=f]; d['originals_bad']=bad; k.execute('SELECT DISTINCT sha FROM kg_r.versions'); d['originals_missing']=[x[0] for x in k.fetchall() if not os.path.exists(f'{B}/originals/{x[0]}')]; d['restore_secs']=round(time.time()-t,1); save(d); print({x:d[x] for x in('restored_equal','table_diff','originals_bad','originals_missing','restore_secs')})
elif S=='replay': # apply every tightening made after the backup; never re-apply a loosening
    d=load(); n=0; last=d['rev']; k.execute('SELECT rev FROM kg_r.policy_rev'); base=k.fetchone()[0]
    for l in open(J):
        e=json.loads(l); last=max(last,e['rev'])
        if e['rev']<=base or not e['tightens']: continue
        x=e['change']; n+=1; oid=x['oid']
        if e.get('handle'): r=q(k,'SELECT id FROM kg_r.docs WHERE handle=%s',e['handle']); oid=r[0][0] if r else None
        if oid is None: continue
        if x['action']=='restrict': k.execute('UPDATE kg_r.docs SET restricted=1 WHERE id=%s',(oid,))
        elif x['action']=='delete': k.execute('UPDATE kg_r.docs SET deleted=1 WHERE id=%s',(oid,))
        elif x['action']=='revoke': k.execute('DELETE FROM kg_r.grants WHERE stype=%s AND sid=%s AND otype=%s AND oid=%s',(x['subject'],x['sid'],x['object'],oid))
        elif x['action']=='grant': k.execute('INSERT INTO kg_r.grants(stype,sid,otype,oid,op,effect) VALUES(%s,%s,%s,%s,%s,0)',(x['subject'],x['sid'],x['object'],oid,x['op']))
    k.execute('UPDATE kg_r.policy_rev SET rev=%s',(last+1,)); print('replayed',n,'tightenings; revision now',last+1)
elif S=='check':
    mcpc.GW=sys.argv[2]; exp=sys.argv[3]; d=load(); r=Raw(d['users']['reader'][1]); L=Raw(d['users']['leaver'][1]); F=Raw(d['users']['fresh'][1]); T={x['document'] for x in r.tool('list_documents')['documents']}; D=d['docs']
    o=dict(restricted_visible=D[0][1] in T,deleted_visible=D[1][1] in T,leaver_sees=len(L.tool('list_documents')['documents']),kept_visible=D[2][1] in T,later_grant_active=len(F.tool('list_documents')['documents'])); print(exp,o); d[exp]=o; save(d)
elif S=='report':
    d=load(); d.pop('users'); a=d['after_replay']; d['pass']=bool(d['restored_equal'] and not d['originals_bad'] and not d['originals_missing'] and not a['restricted_visible'] and not a['deleted_visible'] and a['leaver_sees']==0 and a['kept_visible']); json.dump(d,open(sys.argv[2],'w'),indent=1); print('PASS' if d['pass'] else 'FAIL')
