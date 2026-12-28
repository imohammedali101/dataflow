"""THROWAWAY PROTOTYPE. Structure-aware chunks. A chunk is a contiguous range of source spans plus separate search text."""
import re, unicodedata
FOLD={**{ord('০')+i:str(i) for i in range(10)},**{c:None for c in(0x200c,0x200d,0xfeff,0xad)},ord('।'):' । ',ord('॥'):' । ',0x2018:"'",0x2019:"'",0x201c:'"',0x201d:'"',0x2013:'-',0x2212:'-',0x2011:'-'}
def norm(s): return re.sub(r'\s+',' ',unicodedata.normalize('NFC',s).translate(FOLD)).strip()
def toks(s):
    b=sum(1 for c in s if '\u0980'<=c<='\u09ff'); return int(b/1.7+(len(s)-b)/3.6)+1
SENT=re.compile(r'(?<=[।!?])\s+|(?<=[a-z0-9\)]\.)\s+(?=[A-Z\u0980-\u09ff])')
def split_long(spans,limit=420):
    """Split very long blocks at sentence ends. Each part keeps its locator and exact character range."""
    out=[]; remap={}
    for i,s in enumerate(spans):
        remap[i]=len(out)
        if s['k'] not in('text','note') or toks(s['t'])<=limit: out.append(s); continue
        parts=[]; pos=0; cur=0; t=s['t']; cuts=[m.end() for m in SENT.finditer(t)]+[len(t)]
        for a,b in zip([0]+cuts,cuts):
            if toks(t[cur:b])>limit and a>cur: parts.append((cur,a)); cur=a
            while toks(t[cur:b])>limit*2:
                e=t.rfind(' ',cur,cur+limit*2); e=e if e>cur else cur+limit*2; parts.append((cur,e)); cur=e
        parts.append((cur,len(t)))
        for a,b in parts: out.append({**s,'t':t[a:b],'loc':{**s['loc'],'chars':[a,b]}})
    return out,remap
def chunk(d,target=330,rows=12):
    spans,remap=split_long(d['spans']); C=[]; path=[]; cur=None
    for t in d['tables']:
        for r in t['rows']: r['span']=remap[r['span']]
    hdr={}
    def flush():
        nonlocal cur
        if cur: C.append(cur); cur=None
    for i,s in enumerate(spans):
        k=s['k']
        if k=='heading':
            flush(); lv=s.get('level',1); path=[p for p in path if p[0]<lv]+[(lv,s['t'][:160])]; 
            cur=dict(a=i,b=i,u=s['u'],kind='heading',ctx=' > '.join(p[1] for p in path[:-1]),body=[s['t']],n=toks(s['t'])); continue
        if k=='table_header': flush(); hdr[s['table']]=s['t']; continue
        body=s.get('labelled') or s['t']; n=toks(body); kind='row' if k=='row' else 'text'; ctx=' > '.join(p[1] for p in path)
        if kind=='row': ctx=(ctx+' | ' if ctx else '')+'columns: '+hdr.get(s['table'],'')
        if cur and cur['u']==s['u'] and cur['b']==i-1 and cur['n']+n<=target and (cur['kind']==kind=='text' or cur['kind']=='heading' and kind=='text' or (cur['kind']==kind=='row' and cur['t']==s['table'] and len(cur['body'])<rows)): 
            cur['b']=i; cur['body'].append(body); cur['n']+=n
            if cur['kind']=='heading': cur['kind']='text'
        else: flush(); cur=dict(a=i,b=i,u=s['u'],kind=kind,ctx=ctx,body=[body],n=n,t=s.get('table'))
    flush(); C=[c for c in C if not(c['kind']=='heading' and len(C)>1 and any(x['a']>c['b'] and x['ctx'].startswith(c['body'][0][:160]) for x in C))] or C
    seen={}
    for c in C:
        x=norm((c['ctx']+' । ' if c['ctx'] and c['kind']!='row' else (c['ctx'].split(' | columns:')[0]+' । ' if ' | columns:' in c['ctx'] else ''))+'\n'.join(c['body'])); seen[x]=seen.get(x,0)+1
        c['search']=x if seen[x]==1 else f'{x} [{seen[x]}]'
    return spans,C
