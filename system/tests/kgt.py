"""Helpers for tests, run on this computer against the test copy of the system (project kgt, port 8801): the same way in as a real AI program."""
import http.client, json, os, subprocess, sys, time
sys.stdout.reconfigure(encoding='utf8'); PORT=int(os.environ.get('KG_PORT','8801')); P=os.environ.get('KG_PROJECT','kgt'); HERE=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); EV=os.path.join(os.path.dirname(HERE),'docs','plan','evidence')
ENV={**os.environ,'KG_PROJECT':P,'KG_PORT':str(PORT),'MSYS_NO_PATHCONV':'1'}
def sh(*a,check=True,inp=None):
    r=subprocess.run(a,capture_output=True,text=True,encoding='utf8',env=ENV,input=inp)
    if check and r.returncode: raise RuntimeError(' '.join(a)[:200]+'\n'+r.stdout[-1500:]+r.stderr[-1500:])
    return r.stdout.strip()
def dc(*a,**k): return sh('docker','compose','-f',HERE+'/compose.yml',*a,**k)
def kg(*a,**k): return sh('docker','exec',P+'-gateway-1','/kg',*map(str,a),**k)
def running(): return subprocess.run(['docker','exec',P+'-gateway-1','/kg','healthy'],capture_output=True,env=ENV).returncode==0
def py(code,*a): return sh('docker','exec','-i',P+'-importer-1','python','-',*map(str,a),inp='import sys,json\nfrom store import *\nc=connect()\n'+code)
def sql(q,*a): return json.loads(py('print(json.dumps(c.execute(sys.argv[1],json.loads(sys.argv[2])).fetchall(),default=lambda b:b.hex()))',q,json.dumps(a)))
class MCP:
    def __init__(s,tok): s.tok=tok; s.c=None
    def post(s,body,head=None):
        for i in(0,1):
            try:
                if not s.c: s.c=http.client.HTTPConnection('127.0.0.1',PORT,timeout=60); s.c.connect(); s.c.sock.setsockopt(6,1,1)
                t=time.perf_counter(); s.c.request('POST','/mcp',body,{'Authorization':'Bearer '+s.tok,'Content-Type':'application/json','Accept':'application/json, text/event-stream','MCP-Protocol-Version':'2025-06-18',**(head or {})}); r=s.c.getresponse(); b=r.read(); s.ms=(time.perf_counter()-t)*1000; s.status=r.status; s.body=b; return b
            except (http.client.HTTPException,ConnectionError,OSError):
                s.c=None
                if i: raise
    def __call__(s,tool,**a):
        s.post(json.dumps(dict(jsonrpc='2.0',id=1,method='tools/call',params=dict(name=tool,arguments=a))).encode())
        if s.status!=200: return dict(http=s.status)
        x=json.loads(s.body).get('result'); return dict(error=json.loads(s.body).get('error')) if x is None else dict(error=x['content'][0]['text']) if x.get('isError') else x['structuredContent']
    def hello(s):
        """What the server tells an AI when it connects."""
        s.post(json.dumps(dict(jsonrpc='2.0',id=1,method='initialize',params=dict(protocolVersion='2025-06-18',capabilities={},clientInfo=dict(name='test',version='1')))).encode()); return json.loads(s.body)['result'].get('instructions','') if s.status==200 else ''
def user(name,*rights):
    t=kg('user',name).split()[-1]
    for r in rights: kg('allow',name,*r.split())
    return MCP(t)
def save(folder,name,o):
    os.makedirs(f'{EV}/{folder}',exist_ok=True); json.dump(o,open(f'{EV}/{folder}/{name}','w',encoding='utf8'),ensure_ascii=False,indent=1)
def pct(x,p): x=sorted(x); return round(x[min(len(x)-1,int(len(x)*p))],1) if x else None
def settle(limit=900):
    """Wait until every file is done and every document can be found by meaning."""
    t=time.time()
    while time.time()-t<limit:
        a,b=sql("SELECT (SELECT COUNT(*) FROM imports WHERE step IN('found','reading')),(SELECT COUNT(*) FROM docs WHERE active_version IS NOT NULL AND NOT deleted AND vec_ready IS NOT active_version)")[0]
        if not a and not b: return round(time.time()-t,1)
        time.sleep(1)
    raise SystemExit(f'not settled: {a} files, {b} documents without vectors')
def take(folder,col,name):
    """Import a folder of the test volume, as the owner's import command does."""
    return sh('docker','run','--rm','--network','none','-e','ORIGINALS=/originals','-v',P+'_data:/data','-v',P+'_originals:/originals','-v','rfprobe_store:/store:ro','kg-core:'+os.environ.get('KG_TAG','dev'),'python','scan.py',folder,col,name)
PDF=open(HERE+'/tests/pdfgen.py',encoding='utf8').read()+'\n' # sent along with small scripts that make test files
