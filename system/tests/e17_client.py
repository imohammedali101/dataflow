"""E17: the official MCP client library (Python) connects like any AI program: lists the tools, searches, opens a citation, calculates a total and checks an answer. env: KG_TOKEN KG_URL. args: output file"""
import asyncio, json, os, sys
from importlib.metadata import version
from mcp import ClientSession
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client
sys.stdout.reconfigure(encoding='utf8'); at=lambda x,*n: next((getattr(x,k) for k in n if getattr(x,k,None) is not None),None)
async def main():
    async with streamable_http_client(os.environ['KG_URL'],http_client=create_mcp_http_client(headers={'Authorization':'Bearer '+os.environ['KG_TOKEN']})) as s, ClientSession(s[0],s[1]) as c:
        i=await c.initialize(); m=i.instructions or ''; T=(await c.list_tools()).tools; o=dict(client='python mcp '+version('mcp'),server=at(i,'server_info','serverInfo').name,protocol=str(at(i,'protocol_version','protocolVersion')),tools=[t.name for t in T],schemas=all(at(t,'input_schema','inputSchema') and at(t,'output_schema','outputSchema') for t in T))
        async def call(n,**a):
            x=await c.call_tool(n,a); assert not at(x,'is_error','isError'),x; return at(x,'structured_content','structuredContent')
        e=(await call('search',query='annual maintenance budget of EQ-1001'))['results'][0]; o['search']=[e['title'],e['text'][:120],e['where'][:1]]
        f=await call('fetch',evidence_id=e['evidence_id'],context=1); o['same_text_in_fetch']=e['text'] in f['evidence']['text']
        k=await call('check_answer',answer='The budget of EQ-1001 is 640,785 BDT, not 640,786.',evidence_ids=[e['evidence_id']]); o['check']=[(z['text'],z['status']) for z in k['claims']]
        m2=await call('contents'); o['map_at_connecting']=[len(m),f"{m2['documents']} documents" in m]; g=[x for x in m2['collections'] if x['name']=='bulk']; o['contents']=g[0]['kinds'] if g else None
        d=[]; cur=''
        while not d: L=await call('list_documents',after=cur); o['documents']=L['total']; d=[z for z in L['documents'] if z['title']=='register_EQ-1002.csv']; cur=L.get('next') or ('' if d else sys.exit('register not found'))
        t=await call('table_query',document=d[0]['document'],op='sum',column='annual maintenance budget (BDT)'); o['total']=t['value']
        o['pass']=o['map_at_connecting'][1] and len(m)<2000 and bool(o['contents']) and o['same_text_in_fetch'] and o['total']=='1902751' and any(s!='supported' for _,s in o['check']) and any(s=='supported' for _,s in o['check'])
        json.dump(o,open(sys.argv[1],'w',encoding='utf8'),ensure_ascii=False,indent=1); print(json.dumps(o,ensure_ascii=False,indent=1))
asyncio.run(main())
