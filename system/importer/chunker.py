"""Structure-aware chunks. A chunk is a contiguous range of source spans plus separate search text."""
import re, unicodedata
from itertools import accumulate
FOLD={**{ord('০')+i:str(i) for i in range(10)},**{c:None for c in(0x200c,0x200d,0xfeff,0xad)},ord('।'):' । ',ord('॥'):' । ',**{c:None for c in(2,0x200b,0x200e,0x200f,0x180e,0x34f,*range(0x202a,0x202f),*range(0x2060,0x2070))},**dict(zip(range(0xfb00,0xfb07),('ff','fi','fl','ffi','ffl','st','st'))),**{c:chr(c-0xfee0) for c in range(0xff01,0xff5f)},**{c:' ' for c in range(0x1c,0x20)},0x2010:'-',0x2012:'-',0xfe63:'-',0x2018:"'",0x2019:"'",0x201c:'"',0x201d:'"',0x2013:'-',0x2212:'-',0x2011:'-'}
SMALL={**{chr(0x2080+i):str(i) for i in range(10)},**{chr(0x2070+i):str(i) for i in(0,4,5,6,7,8,9)},'¹':'1','²':'2','³':'3'}; RAISED=re.compile('['+''.join(SMALL)+']')
def low(s):
    """m² is m2 and CO₂ is CO2, but 10⁶ stays, because it is not 106. The same in norm.go."""
    o=[]; n=0; on=False
    for c in s:
        d=SMALL.get(c)
        if d and (on or n>0 and ('₀'<=c<='₉' or n<3)): c=d; on=True; n=0
        else: on=False; n=n+1 if unicodedata.category(c)[0]=='L' else 0
        o.append(c)
    return ''.join(o)
def norm(s): s=unicodedata.normalize('NFC',s); return re.sub(r'\s+',' ',(low(s) if RAISED.search(s) else s).translate(FOLD)).strip()
def toks(s):
    b=sum(1 for c in s if '\u0980'<=c<='\u09ff'); return int(b/1.7+(len(s)-b)/3.6)+1
SENT=re.compile(r'(?<=[।!?])\s+|(?<=[a-z0-9\)]\.)\s+(?=[A-Z\u0980-\u09ff])')
def split_long(spans,limit=420):
    """Split very long blocks at sentence ends. Each part keeps its locator and exact character range."""
    out=[]; remap={}
    for i,s in enumerate(spans):
        remap[i]=len(out)
        if s['k'] in('row','table_header') or (toks(s['t'])<=limit if s['k'] in('text','note') else len(s['t'])<=8000): out.append(s); continue
        parts=[]; pos=0; cur=0; t=s['t']; cuts=[m.end() for m in SENT.finditer(t)]+[len(t)]
        B=[0,*accumulate('\u0980'<=c<='\u09ff' for c in t)] # counted once: a block of a million letters must not be counted again for every sentence
        size=lambda a,b: int((B[b]-B[a])/1.7+(b-a-B[b]+B[a])/3.6)+1
        for a,b in zip([0]+cuts,cuts):
            if size(cur,b)>limit and a>cur: parts.append((cur,a)); cur=a
            while size(cur,b)>limit*2:
                e=t.rfind(' ',cur,cur+limit*2); e=e if e>cur else cur+limit*2; parts.append((cur,e)); cur=e
        parts.append((cur,len(t)))
        for a,b in parts: out.append({**{k:v for k,v in s.items() if k!='labelled'},'t':t[a:b],'loc':{**s['loc'],'chars':[a,b]}})
    return out,remap
def chunk(d,target=330,rows=12):
    spans,remap=split_long(d['spans']); C=[]; path=[]; cur=None
    for t in d['tables']:
        for r in t['rows']: r['span']=remap[r['span']]
    for q in d.get('pictures',[]): q['span']=remap[q['span']]
    hdr={}
    def flush():
        nonlocal cur
        if cur: C.append(cur); cur=None
    for i,s in enumerate(spans):
        k=s['k']
        if k=='heading':
            flush(); lv=s.get('level',1); path=[p for p in path if p[0]<lv]+[(lv,s['t'][:160])]; 
            cur=dict(a=i,b=i,u=s['u'],kind='heading',ctx=' > '.join(p[1] for p in path[:-1]),top=path[0][1] if len(path)>1 else None,body=[s['t']],n=toks(s['t'])); continue
        if k=='table_header': flush(); hdr[s['table']]=s['t']; continue
        body=s.get('labelled') or s['t']; n=toks(body); kind='row' if k=='row' else 'text'; ctx=' > '.join(p[1] for p in path)
        if kind=='row': ctx=(ctx+' | ' if ctx else '')+'columns: '+hdr.get(s['table'],'')
        if cur and cur['u']==s['u'] and cur['b']==i-1 and cur['n']+n<=target and (cur['kind']==kind=='text' or cur['kind']=='heading' and kind=='text' or (cur['kind']==kind=='row' and cur['t']==s['table'] and len(cur['body'])<rows)): 
            cur['b']=i; cur['body'].append(body); cur['n']+=n
            if cur['kind']=='heading': cur['kind']='text'
        else: flush(); cur=dict(a=i,b=i,u=s['u'],kind=kind,ctx=ctx,top=path[0][1] if path else None,body=[body],n=n,t=s.get('table'))
    flush(); tops=set(); keep=[] # a heading that stands above later passages is not a passage of its own
    for c in reversed(C):
        if not(c['kind']=='heading' and c['body'][0][:160] in tops): keep.append(c)
        tops.add(c['top'])
    C=keep[::-1]
    seen={}
    for c in C:
        x=norm((c['ctx']+' । ' if c['ctx'] and c['kind']!='row' else (c['ctx'].split(' | columns:')[0]+' । ' if ' | columns:' in c['ctx'] else ''))+'\n'.join(c['body'])); seen[x]=seen.get(x,0)+1
        c['search']=x if seen[x]==1 else f'{x} [{seen[x]}]'
    return spans,C
