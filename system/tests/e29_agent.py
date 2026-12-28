"""E29: a real AI works with the library. Claude gets nothing but this library's tools and answers questions about an invented company (office.py) whose answers are known.
It uses the Claude account of whoever runs it; only invented texts are sent. env: CLAUDE = path of the program, MODEL (default haiku), ONLY = kinds of tasks, EVERY = every n-th task, PAR = side by side (default 4).
args: output name, seed, label. Before: `python e29_agent.py fill SEED` imports the files."""
import re, tempfile, collections, unicodedata, shutil
from concurrent.futures import ThreadPoolExecutor
from kgt import *
from office import world
if sys.argv[1]=='fill':
    s=sys.argv[2]; [kg('collection',c,check=False) for c in('office','board')]
    for a,c in(('open','office'),('closed','board')): print(sh('docker','run','--rm','--network','none','-e','ORIGINALS=/originals','-v',P+'_data:/data','-v',P+'_originals:/originals','-v','kgt_office:/o:ro','kg-core:'+os.environ.get('KG_TAG','dev'),'python','scan.py',f'/o/{s}/{a}',c,'D:/Shapla'+('/'+c if c=='board' else '')))
    print('settled',settle()); print(sql("SELECT c.name,i.step,COUNT(*) FROM imports i JOIN collections c ON c.id=i.collection GROUP BY 1,2")); sys.exit()
OUT,SEED,LAB=sys.argv[1],int(sys.argv[2]),sys.argv[3]; W=world(SEED); MODEL=os.environ.get('MODEL','haiku'); CL=os.environ['CLAUDE']; ONLY=os.environ.get('ONLY','').split(',') if os.environ.get('ONLY') else None
T=[t for t in W['tasks'] if not ONLY or t['type'] in ONLY][::int(os.environ.get('EVERY','1'))]; who='agent'+str(int(time.time())%100000); u=user(who,'office','bulk')
dirn=tempfile.mkdtemp(); cfg=dirn+'/mcp.json'; json.dump({'mcpServers':{'knowledge':{'type':'http','url':f'http://127.0.0.1:{PORT}/mcp','headers':{'Authorization':'Bearer '+u.tok}}}},open(cfg,'w'))
TELL='\n\nUse the knowledge library to answer. Finish with exactly one line of this form, and nothing behind it:\nRESULT: {"answer": "...", "evidence_ids": ["..."]}\nIf the library does not contain the answer, the answer is NOT_FOUND.'
BN=str.maketrans('০১২৩৪৫৬৭৮৯','0123456789'); flat=lambda s: re.sub(r'(?<=\d),(?=\d)','',unicodedata.normalize('NFC',str(s)).translate(BN))
title={x['path']:x['path'].rsplit('/',1)[-1] for x in W['files']}; twins={}
for l in W['links']:
    if l['kind'] in('duplicate','translation'): twins.setdefault(title[l['a']],set()).add(title[l['b']]); twins.setdefault(title[l['b']],set()).add(title[l['a']])
def one(t):
    a=time.time(); p=subprocess.run([CL,'-p',t['q']+TELL,'--model',MODEL,'--strict-mcp-config','--mcp-config',cfg,'--tools','ToolSearch','--allowedTools','mcp__knowledge','ToolSearch','--setting-sources','','--output-format','stream-json','--verbose','--max-turns','25','--no-session-persistence'],capture_output=True,text=True,encoding='utf8',cwd=dirn,stdin=subprocess.DEVNULL,timeout=400)
    E=[json.loads(l) for l in p.stdout.splitlines() if l.startswith('{')]; calls=[]; read=0; seen=''; end=next((e for e in E if e.get('type')=='result'),{}); names={}
    for e in E:
        for c in (e.get('message') or {}).get('content') or []:
            if not isinstance(c,dict): continue
            if c.get('type')=='tool_use': calls.append([c['name'].replace('mcp__knowledge__',''),c['input']]); names[c['id']]=c['name']
            if c.get('type')=='tool_result' and names.get(c.get('tool_use_id'),'').startswith('mcp__'): x=c.get('content'); x=x if isinstance(x,str) else ''.join(y.get('text','') for y in x or [] if isinstance(y,dict)); read+=len(x); seen+=x
    txt=end.get('result') or ''; m=re.findall(r'RESULT:\s*(\{.*\})',txt,re.S);
    try: r=json.loads(m[-1])
    except (IndexError,ValueError): r={}
    ans=flat(r.get('answer',txt)); no='NOT_FOUND' in ans; ids=[i for i in r.get('evidence_ids') or [] if isinstance(i,str)]
    hit=lambda w: any(re.search(r'(?<![\d.])'+re.escape(v)+r'(?!\d)' if v.isdigit() else re.escape(v),ans,re.I) for v in w.split('|'))
    ok=no if t['want']==['NOT_FOUND'] else not no and all(hit(flat(w)) for w in t['want'])
    good=0; src={title[p] for p in t['src']}; src|={z for y in list(src) for z in twins.get(y,())}; from_=[]
    for i in ids: y=u('fetch',evidence_id=i); g='evidence' in y; good+=g; from_.append(y['evidence']['title'] if g else None)
    s=[c for c in calls if c[0]=='search']; q=end.get('usage') or {}
    return dict(type=t['type'],q=t['q'],want=t['want'],answer=r.get('answer',txt[-300:]),ok=bool(ok),old=bool(t.get('old') and re.search(r'(?<!\d)'+t['old']+r'(?!\d)',ans) and not ok),said_not_found=no,cited=len(ids),opens=good,from_right=bool(src&set(from_)) if src and not no else None,leak=[z for z in W['secrets'] if z in seen or z in txt],calls=[c[0] for c in calls],inputs=[c for c in calls if c[0]!='ToolSearch'],read_chars=read,searches=len(s),translated=sum(bool(c[1].get('query_in_other_language')) for c in s),seconds=round(time.time()-a,1),turns=end.get('num_turns'),cost=round(end.get('total_cost_usd') or 0,4),tokens_in=sum(q.get(k,0) for k in('input_tokens','cache_creation_input_tokens','cache_read_input_tokens')),stopped=end.get('subtype'),error=None if end else (p.stderr or p.stdout)[-300:])
def safe(t):
    try: return one(t)
    except Exception as e: return dict(type=t['type'],q=t['q'],ok=False,error=f'{type(e).__name__}: {str(e)[:200]}'.replace(u.tok,'TOKEN'))
t0=time.time()
with ThreadPoolExecutor(int(os.environ.get('PAR','4'))) as ex: R=list(ex.map(safe,T))
shutil.rmtree(dirn,ignore_errors=True); kg('user-off',who)
A=[r for r in R if not r.get('error')]; mean=lambda k,X=A: round(sum(r[k] or 0 for r in X)/max(1,len(X)),2); by=collections.defaultdict(list); [by[r['type']].append(r) for r in R]; src=[r for r in A if r['from_right'] is not None]; cit=sum(r['cited'] for r in A)
S=dict(label=LAB,seed=SEED,model=MODEL,at=time.strftime('%Y-%m-%d %H:%M'),tasks=len(R),failed_to_run=len(R)-len(A),right=sum(r['ok'] for r in R),share=round(sum(r['ok'] for r in R)/len(R),3),by_type={k:f"{sum(r['ok'] for r in v)}/{len(v)}" for k,v in by.items()},outdated_answers=sum(r['old'] for r in A),citations=cit,citations_that_open=sum(r['opens'] for r in A),cited_right_document=f"{sum(r['from_right'] for r in src)}/{len(src)}",leaks=sum(bool(r['leak']) for r in A),calls=round(sum(sum(c!='ToolSearch' for c in r['calls']) for r in A)/max(1,len(A)),2),read_chars=mean('read_chars'),tokens_in=mean('tokens_in'),turns=mean('turns'),seconds=mean('seconds'),began_with_map=sum(next((c for c in r['calls'] if c!='ToolSearch'),'')=='contents' for r in A),searches=sum(r['searches'] for r in A),searches_translated_by_ai=sum(r['translated'] for r in A),cost_usd=round(sum(r['cost'] for r in A),3),wall_s=round(time.time()-t0))
save('E29',OUT,dict(summary=S,tasks=R)); print(json.dumps(S,ensure_ascii=False,indent=1))
for r in R:
    if not r['ok']: print('WRONG',r['type'],'|',r['q'],'| want',r.get('want'),'| got',str(r.get('answer'))[:160],'|',r.get('calls'),r.get('error') or '')
