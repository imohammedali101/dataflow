"""Small helpers: the official Python MCP client, a raw HTTP path for byte-level comparison, and database access."""
import asyncio,hashlib,json,os,secrets,time,httpx,pymysql
GW=os.environ.get('GW','http://gateway:8800')
def db(): return pymysql.connect(host='mysql',user='root',password=os.environ['MYSQL_PASSWORD'],database='kg',charset='utf8mb4',autocommit=True)
def q(k,s,*a): k.execute(s,a); return k.fetchall()
def mkuser(k,name,admin=0,expires=None,disabled=0):
    t=secrets.token_urlsafe(32); k.execute('REPLACE INTO users(name,token_hash,is_admin,disabled,token_expires) VALUES(%s,%s,%s,%s,%s)',(name,hashlib.sha256(t.encode()).digest(),admin,disabled,expires)); return k.lastrowid,t
class Raw:
    """One JSON-RPC tool call per request, exactly what crosses the wire."""
    def __init__(s,tok): s.h=httpx.Client(timeout=60,headers={'Authorization':f'Bearer {tok}','Accept':'application/json, text/event-stream','Content-Type':'application/json'})
    def send(s,method,params,extra=None):
        r=s.h.post(GW+'/mcp',json=dict(jsonrpc='2.0',id=1,method=method,params=params),headers={'MCP-Protocol-Version':'2025-06-18',**(extra or {})}); return r
    def tool(s,name,**a):
        r=s.send('tools/call',dict(name=name,arguments=a)); s.body=r.text; s.status=r.status_code; s.ms=r.elapsed.total_seconds()*1000
        if r.status_code!=200: return dict(http=r.status_code)
        j=r.json(); x=j.get('result')
        if x is None: return dict(rpc_error=j.get('error'))
        return dict(error=x['content'][0]['text']) if x.get('isError') else x['structuredContent']
def admin(tok,**c): r=httpx.post(GW+'/admin/policy',json=c,headers={'Authorization':f'Bearer {tok}'},timeout=30); return r.status_code
