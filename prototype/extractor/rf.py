"""THROWAWAY PROTOTYPE. Minimal client for the pinned RAGFlow v1.1.0 HTTP API."""
import json, os, time, requests
BASE=os.environ.get('RAGFLOW_URL','http://api:9380')+'/api/v1'
class RF:
    def __init__(s,token=None): s.h=requests.Session(); s.token=token
    def call(s,m,p,ok=True,**k):
        hd={'Authorization':('Bearer ' if not k.get('raw') else '')+s.token} if s.token else {}; k.pop('raw',None)
        r=s.h.request(m,BASE+p,headers={**hd,**k.pop('headers',{})},timeout=k.pop('timeout',120),**k)
        try: j=r.json()
        except ValueError: raise RuntimeError(f'{m} {p} http {r.status_code} {r.text[:200]}')
        if ok and j.get('code') not in(0,None): raise RuntimeError(f'{m} {p} -> {json.dumps(j,ensure_ascii=False)[:400]}')
        s.last=r; return j.get('data',j) if ok else j
# With no custom delimiter RAGFlow joins neighbouring items up to the token size. A backtick delimiter cuts exactly at CUT and drops it.
CUT="\u241e\u241e"
PIPE={"components":{"File":{"downstream":["Parser:Kg"],"obj":{"component_name":"File","params":{}},"upstream":[]},
 "Parser:Kg":{"downstream":["TokenChunker:Kg"],"obj":{"component_name":"Parser","params":{"enable_vision_enhancement":False,"vlm":{"llm_id":""},"json":{},"text&code":{}}},"upstream":["File"]},
 "TokenChunker:Kg":{"downstream":["Tokenizer:Kg"],"obj":{"component_name":"TokenChunker","params":{"delimiter_mode":"delimiter","delimiters":["`"+CUT+"`"],"children_delimiters":[],"chunk_token_size":512,"overlapped_percent":0,"table_context_size":0,"image_context_size":0}},"upstream":["Parser:Kg"]},
 "Tokenizer:Kg":{"downstream":[],"obj":{"component_name":"Tokenizer","params":{"fields":"text","filename_embd_weight":0,"outputs":{},"search_method":["embedding","full_text"]}},"upstream":["TokenChunker:Kg"]}},
 "globals":{},"graph":{"nodes":[],"edges":[]},"history":[],"messages":[],"path":[],"retrieval":[],"variables":{}}
# A canvas graph must be present: without graph.nodes RAGFlow rewrites "components" into a form in which datasets see no parser
# settings, and uploads then silently use the built-in general parser instead of this pipeline.
_c=list(PIPE['components']); PIPE['graph']=dict(nodes=[dict(id=x,type={'File':'fileNode','Parser:Kg':'parserNode','TokenChunker:Kg':'chunkerNode','Tokenizer:Kg':'tokenizerNode'}[x],position=dict(x=50+i*350,y=200),sourcePosition='right',targetPosition='left',data=dict(name=x,label=PIPE['components'][x]['obj']['component_name'],form=PIPE['components'][x]['obj']['params'])) for i,x in enumerate(_c)],
 edges=[dict(id=f'xy-edge__{a}-{b}',source=a,target=b,sourceHandle='start',targetHandle='end') for a,b in zip(_c,_c[1:])])
def docling(chunks):
    """chunks: [{text, prov?}] -> Docling JSON whose text nodes become one RAGFlow chunk each."""
    T=[dict(self_ref=f'#/texts/{i}',parent={'$ref':'#/body'},children=[],label='text',text=c['text'].replace(CUT,'')+CUT,orig=c['text'],prov=c.get('prov',[])) for i,c in enumerate(chunks)]
    return dict(schema_name='DoclingDocument',version='1.7.0',name='doc',body=dict(self_ref='#/body',children=[{'$ref':t['self_ref']} for t in T],label='unspecified',name='_root_'),texts=T,groups=[],pictures=[],tables=[],key_value_items=[],form_items=[],pages={})
