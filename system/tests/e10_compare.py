"""E10, second half: runs without network in the test tools container. Opens the stored ORIGINAL with a different reader from the one the system uses,
goes to the cited place and compares it with what the gateway quoted. args: input output
PDF text: pdfminer (system: pdfium). XLSX/PPTX: raw XML. CSV: duckdb. DOCX: raw XML. HTML: lxml. OCR: the cited box is cut out, read again at 300 dpi and compared."""
import sys,json,os,re,io,zipfile,unicodedata,collections,subprocess,difflib
from concurrent.futures import ProcessPoolExecutor
from lxml import etree
sq=lambda s: re.sub(r'\s+','',unicodedata.normalize('NFC',s)); loose=lambda s: re.sub(r'[\s|\u200c\u200d]+','',unicodedata.normalize('NFC',s))
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships','c':'http://schemas.openxmlformats.org/drawingml/2006/chart'}
X=lambda b: etree.fromstring(b,etree.XMLParser(resolve_entities=False,no_network=True))
C={}
def cached(p,f): 
    if p not in C: C[p]=f()
    return C[p]
def col(s): 
    n=0
    for ch in s: n=n*26+ord(ch)-64
    return n
def pdfbox(p,w):
    import pdfplumber
    d=cached(p,lambda: pdfplumber.open(p)); g=d.pages[w['page']-1]; b=w['bbox']; m=1.5
    return g,g.crop((max(0,b[0]-m),max(0,b[1]-m),min(g.width,b[2]+m),min(g.height,b[3]+m)))
def tess(im):
    """Several readings of the cut-out: Tesseract returns nothing for some single Bangla lines, so a second line of the same text is stacked below."""
    from PIL import Image,ImageOps
    im=ImageOps.expand(im,40,255); two=Image.new('L',(im.width,im.height*2),255); two.paste(im,(0,0)); two.paste(im,(0,im.height)); o=[]
    for x,half,a in((im,0,['--psm','6']),(im,0,['--psm','6','--tessdata-dir','/store/tessbest']),(two,1,['--psm','6','--tessdata-dir','/store/tessbest']),(im,0,['--psm','13','--tessdata-dir','/store/tessbest'])):
        b=io.BytesIO(); x.save(b,'PNG'); t=subprocess.run(['tesseract','-','-','-l','ben+eng',*a],input=b.getvalue(),capture_output=True).stdout.decode('utf8','replace').strip(); yield t[:len(t)//2] if half else t
    return
def chart(p,w):
    z=zipfile.ZipFile(p); t=X(z.read(w['part'])); o=''
    for s in t.iter('{%s}ser'%NS['c']):
        nm=''.join(s.xpath('c:tx//c:v/text()',namespaces=NS))
        if nm==w['series'] or not nm: o+=nm+' '.join(s.xpath('c:cat//c:v/text()|c:val//c:v/text()',namespaces=NS))
    return o
def drawing(t,w): return ''.join(e.text or '' for e in list(t.iter('{%s}p'%NS['a']))[w['paragraph']-1].iter('{%s}t'%NS['a']))
def original(p,ext,w,src):
    if 'series' in w and 'part' in w: return ('chart',chart(p,w))
    if w.get('part') and ext!='docx' or '/charts/' in w.get('part',''):
        t=X(zipfile.ZipFile(p).read(w['part'])); return drawing(t,w) if 'paragraph' in w else ''.join(t.xpath('.//c:chart/c:title//a:t/text()',namespaces=NS))
    if ext=='xlsx' and w.get('comment'): z=zipfile.ZipFile(p); return ('any',[''.join(c.xpath('.//m:t/text()',namespaces=NS)) for n in z.namelist() if re.search(r'/comments[^/]*\.xml$',n) for c in X(z.read(n)).iter('{%s}comment'%NS['m']) if c.get('ref')==w['cell']])
    if w.get('note') and ext=='pdf':
        import pdfplumber; from pdfminer.pdftypes import resolve1; d=cached(p,lambda: pdfplumber.open(p)); near=lambda a: all(abs(float(a[k])-v)<=1 for k,v in zip(('x0','top','x1','bottom'),w['bbox'])); o=[]
        for a in d.pages[w['page']-1].annots:
            if near(a):
                f=a.get('data') or {}; v=f.get('V')
                while not v and (f:=resolve1(f.get('Parent'))): v=resolve1(f.get('V')) # one field shown in several places keeps its value above them
                v=v or b''; o+=[a.get('contents') or '',v.decode('utf-16' if v[:2]==b'\xfe\xff' else 'latin-1') if isinstance(v,bytes) else str(getattr(v,'name',v))]
        return ('any',o)
    if ext=='pdf': return pdfbox(p,w)[1].extract_text(x_tolerance=1.5) or ''
    if ext=='csv':
        import duckdb
        def ld():
            for enc in('utf-8','latin-1'):
                try: return duckdb.sql(f"select * from read_csv('{p}',all_varchar=true,header=false,null_padding=true,parallel=false,encoding='{enc}')").fetchall()
                except Exception as e: err=e
            raise err
        R=cached(p,ld); return ''.join(str(x or '') for x in R[w['record']])
    if ext=='xlsx':
        def ld():
            z=zipfile.ZipFile(p); ss=[''.join(e.xpath('.//m:t/text()',namespaces=NS)) for e in X(z.read('xl/sharedStrings.xml')).findall('m:si',NS)] if 'xl/sharedStrings.xml' in z.namelist() else []; rel={e.get('Id'):e.get('Target') for e in X(z.read('xl/_rels/workbook.xml.rels'))}; o={}
            for s in X(z.read('xl/workbook.xml')).iter('{%s}sheet'%NS['m']):
                t=rel[s.get('{%s}id'%NS['r'])].lstrip('/'); t=t if t.startswith('xl/') else 'xl/'+t; o[s.get('name')]={e.get('r'):(ss[int(e.findtext('m:v',None,NS))] if e.get('t')=='s' and e.findtext('m:v',None,NS) else ''.join(e.xpath('.//m:t/text()',namespaces=NS)) if e.get('t')=='inlineStr' else e.findtext('m:v',None,NS) or '') for e in X(z.read(t)).iter('{%s}c'%NS['m'])}
            return o
        S=cached(p,ld)[w['sheet']]; a=re.match(r'([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?$',w['range']); lo,hi=col(a[1]),col(a[3] or a[1]); o=[]
        for ref in sorted((x for x in S if re.sub(r'\D','',x)==a[2] and lo<=col(re.sub(r'\d','',x))<=hi),key=lambda x: col(re.sub(r'\d','',x))): o.append(S[ref])
        return ('cells',o)
    if ext=='docx':
        W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'; z=cached(p,lambda: zipfile.ZipFile(p)); part=w.get('part','word/document.xml'); t=cached((p,part),lambda: X(z.read(part)))
        words=lambda e: ''.join('-' if x.tag==W+'noBreakHyphen' else x.text or '' for x in e.iter(W+'t',W+'noBreakHyphen','{http://schemas.openxmlformats.org/officeDocument/2006/math}t') if not any(q.tag in(W+'del',W+'moveFrom','{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback') or q.tag==W+'txbxContent' and e in q.iterancestors() for q in x.iterancestors()))
        if 'part' in w: return drawing(t,w) if '/word/' not in '/'+part or re.search('/(drawings|diagrams)/',part) else words(list(t.iter(W+'p'))[w['paragraph']-1])
        bd=t.find(W+'body')
        if w.get('form_field'): return ('any',[words(e) for e in bd.iter(W+'p',W+'tr') if any(q.tag==W+'sdt' for q in e.iterancestors())])
        if 'box_at_paragraph' in w: e=bd.findall(W+'p')[w['box_at_paragraph']-1]; return ('any',[words(list(x.iter(W+'p'))[w['line']-1]) for x in e.iter(W+'txbxContent') if len(list(x.iter(W+'p')))>=w['line']])
        if 'table' in w: return words(list(bd.findall(W+'tbl')[w['table']-1].iter(W+'tr'))[w['row']-1])
        return words(bd.findall(W+'p')[w['paragraph']-1])
    if ext=='pptx':
        z=cached(p,lambda: zipfile.ZipFile(p)); rel={e.get('Id'):e.get('Target') for e in X(z.read('ppt/_rels/presentation.xml.rels'))}; ids=[e.get('{%s}id'%NS['r']) for e in X(z.read('ppt/presentation.xml')).iter('{%s}sldId'%NS['p'])]; f='ppt/'+rel[ids[w['slide']-1]].lstrip('/').replace('ppt/','')
        if w.get('notes'):
            nr=next(e.get('Target') for e in X(z.read(f.replace('slides/','slides/_rels/')+'.rels')) if e.get('Type').endswith('notesSlide')); t=X(z.read('ppt/'+nr.replace('../',''))); bd=next(s for s in t.iter('{%s}sp'%NS['p']) if s.xpath('.//p:ph[@type="body"]',namespaces=NS)); return ''.join(bd.findall('.//a:p',NS)[w['paragraph']-1].itertext())
        t=X(z.read(f)); s=next(e.getparent().getparent() for e in t.iter('{%s}cNvPr'%NS['p']) if e.get('id')==str(w['shape'])); 
        if 'row' in w: return ''.join(s.findall('.//a:tr',NS)[w['row']-1].itertext())
        return ''.join(s.findall('.//a:p',NS)[w['paragraph']-1].itertext())
    if ext in('html','htm'):
        # a place is: the third p of the file
        from lxml import html as H; t=cached(p,lambda: H.fromstring(open(p,encoding='utf-8-sig').read()).getroottree().getroot()); e=[e for e in t.iter() if e.tag==w['tag']][w['element']-1]; o=list(e.iter('tr'))[w['row']-1] if 'row' in w else e
        x=''.join(o.itertext()); return ('within',x) if 'row' not in w and any(k.tag in('p','div','table','ul','ol','li','section','article','h1','h2','h3','br','img') for k in e.iterdescendants()) else x
    if ext in('md','txt'):
        L=open(p,encoding='utf-8-sig').read().split('\n'); return re.sub(r'^\s*(#+|[-*]|\d+\.)\s+','',''.join(L[w['line']-1:w.get('end',w['line'])])).replace('|','').replace('*','').replace('`','')
    if ext=='json':
        o=json.load(open(p,encoding='utf-8-sig')); 
        for x in w['pointer'].split('/')[1:]: x=x.replace('~1','/').replace('~0','~'); o=o[int(x)] if isinstance(o,list) else o[x]
        return ('json',o)
    return None
def same(txt,orig,src,ext):
    txt=txt.replace('~~','') # crossed out: a mark of the system, not of the file
    if ext=='pdf' and ' ≈ ' in txt: return all(loose(n) in loose(orig) for n in re.findall(r'(?:^|: |; )([^:;]+?) ≈ ',txt)) # a drawn chart: its labels stand there; its values are measured by E5
    if isinstance(orig,tuple) and orig[0]=='chart': return bool(orig[1]) and all(n in orig[1] for n in re.findall(r'(?<== )[\d.]+',txt))
    if isinstance(orig,tuple) and orig[0]=='any': return any(loose(o)==loose(txt) for o in orig[1])
    if isinstance(orig,tuple) and orig[0]=='within': return loose(txt) in loose(orig[1])
    if isinstance(orig,tuple) and orig[0]=='cells':
        a=[x.strip() for x in txt.split(' | ')]; b=[x for x in orig[1]]; a=[x for x in a if x!='']; b=[x for x in b if x!='']
        def eq(x,y):
            if x==y.strip(): return True
            try: return abs(float(x)-float(y))<1e-9
            except ValueError: return bool(re.match(r'\d{4}-\d\d-\d\d',x)) and y.replace('.','').isdigit() or (x in('True','False') and y in('0','1')) or x=='[not calculated]'
        return len(a)>=1 and (len(a)==len(b) or x_nc(a)) and all(eq(x,y) for x,y in zip(a,b)) if len(a)==len(b) else x_nc(a)
    if isinstance(orig,tuple): o=orig[1]; return sq('null' if o is None else str(o))==sq(txt) or (isinstance(o,(dict,list)) and all(sq(str(v)) in sq(txt) for v in (o.values() if isinstance(o,dict) else o) if not isinstance(v,(dict,list))))
    return loose(orig)==loose(txt) or (ext in('md','txt') and loose(txt) in loose(orig))
x_nc=lambda a: '[not calculated]' in a
def one(x):
    ext,src=x['ext'],x['src']; p=f"/originals/{x['sha'][:2]}/{x['sha']}"; bad=[]; ok=n=0; low=[]
    whole=''.join(sq(t) for t,_ in x['parts'])==sq(x['text'])
    for t,w in x['parts']:
        n+=1
        try:
            if src=='ocr' or '/media/' in w.get('part',''):
                if ext=='pdf': pg,cr=pdfbox(p,w); im=cr.to_image(resolution=300).original.convert('L')
                else:
                    from PIL import Image; I=Image.open(io.BytesIO(zipfile.ZipFile(p).read(w['part'])) if 'part' in w else p).convert('L'); bb=w.get('bbox') or [0,0,*I.size]; w=dict(w,bbox=bb); bb=w['bbox']; im=I.crop((bb[0]-4,bb[1]-4,bb[2]+4,bb[3]+4)); im=im.resize((im.width*2,im.height*2))
                s=0
                for z in tess(im):
                    s=max(s,difflib.SequenceMatcher(None,sq(z),sq(t)).ratio())
                    if s>=.9: break
                low.append(round(s,3)); good=whole and s>=.8; o=round(s,2)
            else: o=original(p,ext,w,src); ch=w.get('chars'); o=o[ch[0]:ch[1]] if ch and isinstance(o,str) else o; good=whole and same(t,o,src,ext)
        except Exception as e: good=False; o=repr(e)
        ok+=good
        if not good: bad.append([x['title'],w,t[:120],str(o)[:160]])
    C.clear(); return f'{ext}/{src}',n,ok,bad,low
if __name__=='__main__':
    X_=json.load(open(sys.argv[1],encoding='utf8')); T=collections.defaultdict(lambda:[0,0,0]); B=[]; L=[]
    os.environ['OMP_THREAD_LIMIT']='1'
    with ProcessPoolExecutor(7) as ex:
        for k,n,ok,bad,low in ex.map(one,X_,chunksize=4): g=T[k]; g[0]+=1; g[1]+=n; g[2]+=ok; B+=bad; L+=low
    r=dict(passages=len(X_),places=sum(g[1] for g in T.values()),correct=sum(g[2] for g in T.values()),by_format={k:dict(passages=g[0],places=g[1],correct=g[2]) for k,g in sorted(T.items())},ocr_similarity_min=min(L,default=None),problems=B[:40])
    json.dump(r,open(sys.argv[2],'w',encoding='utf8'),ensure_ascii=False,indent=1); print(json.dumps({k:v for k,v in r.items() if k!='problems'},ensure_ascii=False)); [print(b) for b in B[:12]]
