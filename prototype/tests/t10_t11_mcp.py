"""T10 citations and quotes. T11 speed through the official MCP client library."""
import asyncio,json,sys,time,statistics as st
sys.path.insert(0,'/work/prototype/tests'); sys.path.insert(0,'/work/prototype/extractor'); from mcpc import *
from chunker import norm
MODE,OUT=sys.argv[1],sys.argv[2]; QS=json.load(open(sys.argv[3],encoding='utf8'))['questions'] if len(sys.argv)>3 else []; QS=[x['q'] for x in QS if 'q' in x]; c=db(); k=c.cursor()
k.execute("DELETE FROM users WHERE name='tm'"); u,tok=mkuser(k,'tm'); [k.execute("INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',%s,'c',%s,'*',1)",(u,x[0])) for x in q(k,'SELECT id FROM collections')]; k.execute('UPDATE policy_rev SET rev=rev+1')
cj=lambda z: json.dumps(json.loads(json.dumps(z),parse_int=float),sort_keys=True) # 72 and 72.0 are the same place
pc=lambda v,p: round(sorted(v)[min(len(v)-1,int(len(v)*p/100))],1); S=lambda v: dict(n=len(v),p50=pc(v,50),p95=pc(v,95),max=round(max(v),1))
def cite():
    r=Raw(tok); n=dict(evidence=0,exact_in_original=0,located=0,literal=0,altered_rejected=0,digits_normalized=0,refetch_same=0,ocr_labelled=0,ocr=0); bad=[]
    for x in QS[:120]:
        for e in r.tool('search',query=x,limit=5)['results'][:3]:
            n['evidence']+=1; v=q(k,'SELECT v.id,v.sha FROM docs d JOIN versions v ON v.doc=d.id AND v.n=%s WHERE d.handle=%s',e['version'],e['document'])[0]; rows=q(k,'SELECT txt,loc FROM spans WHERE version=%s',v[0]); db_={(t,cj(json.loads(l))) for t,l in rows}
            w=[cj(z) for z in e['where']]; n['exact_in_original']+=all(any(t==a for a,_ in db_) for t in [e['text']]) or '\n'.join(t for t,l in rows if cj(json.loads(l)) in w and t in e['text'])==e['text']; n['located']+=bool(w) and all(any(z==l for _,l in db_) for z in w)
            t=e['text'].split('\n')[0][:120]; a=r.tool('verify_quote',evidence_id=e['evidence_id'],quote=t); n['literal']+=a['match']=='literal'
            i=next((i for i,ch in enumerate(t) if ch.isdigit() and ch!='9'),None); alt=(t[:i]+('৯' if ch_bn(t[i]) else '9')+t[i+1:]) if i is not None else t+' xq'; b=r.tool('verify_quote',evidence_id=e['evidence_id'],quote=alt); n['altered_rejected']+=b['match']=='not_found'
            if b['match']!='not_found': bad.append([alt,b])
            d=norm(t); g=r.tool('verify_quote',evidence_id=e['evidence_id'],quote=d); n['digits_normalized']+=g['match'] in('literal','normalized') and g['exact_source_text'] in e['text']
            f=r.tool('fetch',evidence_id=e['evidence_id']); n['refetch_same']+=f['evidence']['text']==e['text'] and f['is_current_version']
            if e['text_source']=='ocr': n['ocr']+=1; n['ocr_labelled']+=bool(e.get('notes'))
    return dict(counts=n,problems=bad[:5])
ch_bn=lambda c: '০'<=c<='৯'
async def speed():
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client as sh
    import httpx2; o={}
    async def client(qs,rec,op='search',arg=None,connect=False):
        t=time.time()
        async with httpx2.AsyncClient(headers={'Authorization':f'Bearer {tok}'},timeout=60) as hc, sh(GW+'/mcp',http_client=hc) as tr:
            async with ClientSession(tr[0],tr[1]) as s:
                await s.initialize(); rec.setdefault('connect',[]).append((time.time()-t)*1000)
                if connect: tl=await s.list_tools(); rec['tools']=[x.name for x in tl.tools]
                for x in qs:
                    t=time.time(); y=await s.call_tool('search',dict(query=x,limit=6)); rec.setdefault('search',[]).append((time.time()-t)*1000); e=y.structuredContent['results'] if getattr(y,'structuredContent',None) else y.structured_content['results']; rec.setdefault('chars',[]).append(sum(len(z['text']) for z in e))
                    if e: t=time.time(); await s.call_tool('fetch',dict(evidence_id=e[0]['evidence_id'])); rec.setdefault('fetch',[]).append((time.time()-t)*1000)
    a={}; await client(QS[:1],a,connect=True); o['first_after_start_ms']=round(a['search'][0]); o['tools']=a['tools']
    a={}; await client(QS[1:81],a); o['one_user']={x:S(a[x]) for x in('connect','search','fetch','chars')}
    b=[{} for _ in range(3)]; await asyncio.gather(*[client(QS[81+i*30:111+i*30],b[i]) for i in range(3)]); o['three_users']={x:S(sum((y[x] for y in b),[])) for x in('search','fetch')}
    rows=[json.loads(x[0])['ms'] for x in q(k,"SELECT detail FROM audit WHERE usr=%s AND tool='search' AND outcome='ok' ORDER BY id LIMIT 81",u)][1:]; o['stage_ms_one_user']={s:S([y[s] for y in rows]) for s in('Scope','Legs','Merge','Rerank','Release')}; return o
o=cite() if MODE=='cite' else asyncio.run(speed()); json.dump(o,open(OUT,'w',encoding='utf8'),ensure_ascii=False,indent=1); print(json.dumps(o,ensure_ascii=False,indent=1))
