"""Create RAGFlow accounts (one per security domain), a local embedding provider, the ingest pipeline and datasets, then register them in kg."""
import json,os,sys,time,hashlib,secrets,pymysql
sys.path.insert(0,'/work/prototype/extractor'); import rf
PW=os.environ['RF_PASSWORD']; EMB=os.environ.get('EMB_URL','http://embedgw/v1'); MODEL=os.environ.get('EMB_MODEL','kg-embed')
def account(name):
    mail=f'{name}@example.test'; a=rf.RF(); a.call('POST','/users',ok=False,json=dict(email=mail,nickname=name,password=PW)); r=a.h.post(rf.BASE+'/auth/login',json=dict(email=mail,password=PW),timeout=60); print('login',name,r.json().get('code'),r.json().get('message'))
    a.token=r.headers.get('Authorization') or r.json()['data'].get('access_token'); a.raw=True; return a
def provider(a):
    print('provider',a.call('PUT','/providers',ok=False,json=dict(provider_name='VLLM')))
    print('instance',a.call('POST','/providers/VLLM/instances',ok=False,json=dict(instance_name='local',api_key='none',base_url=EMB)))
    print('model',a.call('POST','/providers/VLLM/instances/local/models',ok=False,json=dict(model_name=MODEL,model_type=['embedding'],max_tokens=2000)))
    return f'{MODEL}@local@VLLM'
def pipeline(a):
    r=a.call('POST','/agents',json=dict(title='kg-import',canvas_category='dataflow_canvas',dsl=rf.PIPE)); v=a.call('POST',f"/agents/{r['id']}/publish",json=dict(title='kg-import-1',dsl=rf.PIPE)); assert 'obj' in v['dsl']['components']['Parser:Kg'],'pipeline shape was rewritten'
    print('pipeline',r['id'],'version',v['id']); return r['id'],v['id']
def dataset(a,name,emb,pid): r=a.call('POST','/datasets',json=dict(name=name,embedding_model=emb,parse_type=2,pipeline_id=pid[0],pipeline_version_id=pid[1],permission='me',parser_config={'Parser:Kg':{'json':{},'text&code':{}}})); print('dataset',name,r['id']); return r['id']
def key(a): r=a.call('POST','/system/tokens',json=dict(name='kg')); return r.get('token') or r.get('api_key') or r['key']
if __name__=='__main__':
    c=pymysql.connect(host='mysql',user='root',password=os.environ['MYSQL_PASSWORD'],charset='utf8mb4',autocommit=True); k=c.cursor()
    for q in open('/work/prototype/gateway/schema.sql',encoding='utf8').read().split(';'):
        q='\n'.join(l for l in q.split('\n') if not l.startswith('--')).strip()
        if q: k.execute(q)
    if not os.path.exists('/runtime/evidence.key'): open('/runtime/evidence.key','wb').write(secrets.token_bytes(32)); os.chmod('/runtime/evidence.key',0o644)
    j='/runtime/policy_journal.jsonl'; open(j,'a').close(); os.chown(j,65532,65532); os.chmod(j,0o600)
    for dom,cols in json.loads(sys.argv[1]).items():
        a=account(dom); emb=provider(a); pid=pipeline(a); t=key(a)
        k.execute('INSERT INTO domains(name,api_key) VALUES(%s,%s) ON DUPLICATE KEY UPDATE api_key=VALUES(api_key)',(dom,t)); k.execute('SELECT id FROM domains WHERE name=%s',(dom,)); did=k.fetchone()[0]
        for x in cols: k.execute('INSERT INTO collections(name,domain,rf_dataset) VALUES(%s,%s,%s)',(x,did,dataset(a,x,emb,pid)))
    k.execute('SELECT id,name,domain FROM collections'); print(k.fetchall())
