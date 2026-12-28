"""E3: every format against known answers, read by the warm readers. Exact text for native routes, character error rate for OCR."""
import json,os,sys,time
sys.path.insert(0,'/work/system/importer'); import reader,hashlib,shutil; from chunker import norm,chunk
from concurrent.futures import ThreadPoolExecutor
from rapidfuzz.distance import Levenshtein as Lv
F=sys.argv[1]; OUT=sys.argv[2]; T=json.load(open(f'{F}/_truth.json',encoding='utf8')); R={}
def cer(want,hay):
    """best character error rate of want against any window of the page text"""
    from rapidfuzz import fuzz
    a=fuzz.partial_ratio_alignment(want,hay); s=hay[max(0,a.dest_start-3):a.dest_end+3] if a else ''
    return min(Lv.distance(want,s[i:len(s)-j])/len(want) for i in range(0,7) for j in range(0,7)) if s else 1.0
def read(n):
    s=hashlib.sha256(open(f'{F}/{n}','rb').read()).hexdigest(); q=f'/originals/{s[:2]}/{s}'; os.makedirs(os.path.dirname(q),exist_ok=True); shutil.copyfile(f'{F}/{n}',q); t=time.time(); d=reader.ask('read',s,n); d['read_s']=time.time()-t; return d
def one(n):
    w=T[n]; t0=time.time(); d=read(n); C=[]; ok=lambda name,v,info=None: C.append([name,bool(v),info])
    S=d['spans']; full={}; 
    for s in S: full.setdefault(s['u'],[]).append(s['t'])
    alltext=norm('\n'.join(s['t'] for s in S)); page=lambda u: norm('\n'.join(full.get(u,[]))) if u else alltext
    if 'expect_state' in w: ok('state',d['state']==w['expect_state'],d['state']); ok('reason',any(w['reason'] in r for r in d['reasons']),d['reasons']); 
    else:
        ok('state',d['state']=='ready',[d['state'],d['reasons'],d.get('detail')])
        if w.get('units'): ok('units',d['expected_units']==w['units'],d['expected_units'])
        for u,x in w.get('text',[]):
            if w.get('ocr') or u in w.get('ocr_pages',[]): e=cer(norm(x),page(u)); ok('ocr_text',e<=.05,round(e,4))
            else: ok('text',norm(x) in page(u),x[:60] if norm(x) not in page(u) else None); ok('raw_exact',any(x in s['t'] for s in S),None)
        for a,b in w.get('cells',[]): ok('table_row',any(s['k']=='row' and a in s['t'] and b in s['t'] for s in S),[a,b])
        for h in w.get('headings',[]): ok('heading',any(s['k']=='heading' and s['t']==h for s in S),h)
        for x in w.get('absent',[]): ok('absent',x not in alltext,x)
        for x in w.get('flags',[]): ok('flag',x in d['flags'],d['flags'])
        if 'order' in w: p=[alltext.find(norm(x)) for x in w['order']]; ok('reading_order',p==sorted(p) and -1 not in p,p)
        sh={u['label']:u for u in d['units']}
        for a,(v,fm) in w.get('xcells',{}).items(): s_,c=a.split('!'); g=sh[s_]['cells'].get(c); ok('cell',g and str(g[0])==str(v) and (fm is None or g[1]==fm),[a,g])
        for a in w.get('uncached',[]): s_,c=a.split('!'); ok('uncached_flagged',c in sh[s_].get('uncached',[]) and 'formula_without_value' in d['flags'])
        for a in w.get('merged',[]): s_,c=a.split('!'); ok('merged',c in sh[s_].get('merged',[]))
        for a in w.get('hidden_rows',[]): s_,c=a.split('!'); ok('hidden_row',int(c) in sh[s_].get('hidden_rows',[]) and any(s.get('hidden') for s in S))
        for a in w.get('hidden_sheets',[]): ok('hidden_sheet',sh[a]['hidden'])
        for u in w.get('hidden_units',[]): ok('hidden_slide',d['units'][u-1].get('hidden'))
        if 'chart' in w:
            g=d['charts'][0] if d['charts'] else {}; ok('chart_title',g.get('title')==w['chart']['title'],g.get('title'))
            for k,v in w['chart']['series'].items(): ok('chart_values',{a:float(b) for a,b in g.get('series',{}).get(k,{}).items()}==v,g.get('series',{}).get(k))
        for r,c in w.get('rows',{}).items(): ok('record',any(s['k']=='row' and s['loc'].get('record')==int(r) and s['t']==' | '.join(c) for s in S),c)
        for q,v in w.get('pointers',{}).items(): ok('pointer',any(s['loc'].get('pointer')==q and s['t']==v for s in S),q)
        ok('every_span_located',all(s['loc'] for s in S)); sp,ch=chunk(d); cov={i for c in ch for i in range(c['a'],c['b']+1)}; miss=[i for i,s in enumerate(sp) if i not in cov and s['k'] not in('heading','table_header')]; ok('chunks_cover_all',not miss,miss[:5])
    return n,dict(seconds=round(d['read_s'],3),state=d['state'],reasons=d['reasons'],flags=d['flags'],route=[u.get('route') for u in d['units']],checks=C)
with ThreadPoolExecutor(3) as ex: R=dict(ex.map(one,T))
n=sum(len(r['checks']) for r in R.values()); bad=[(f,c) for f,r in R.items() for c in r['checks'] if not c[1]]
json.dump(dict(files=len(R),checks=n,failed=len(bad),failures=bad,detail=R),open(OUT,'w',encoding='utf8'),ensure_ascii=False,indent=1)
print(f'{len(R)} files, {n} checks, {len(bad)} failed'); [print('FAIL',f,c) for f,c in bad]
for f,r in R.items(): print(f"{f:28} {r['seconds']:7.3f}s {r['state']:13} {','.join(map(str,set(r['route'])))} {r['flags']}")
