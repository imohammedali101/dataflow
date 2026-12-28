"""T10 independent check: open the stored ORIGINAL with a different reader from the extractor's, go to the cited place, and compare with what the gateway quoted.
PDF text: pdfminer (extractor: pdfium). XLSX/PPTX: raw XML. CSV: duckdb. DOCX: python-docx (extractor: raw XML). HTML: lxml xpath (extractor: BeautifulSoup). OCR: the cited box is cut out, read again at 300 dpi and compared.
args: out per_format   then: old-version check through a real re-import"""
import sys,json,os,re,io,zipfile,unicodedata,collections,random,base64,hmac,hashlib,subprocess,difflib,shutil
sys.path.insert(0,'/work/prototype/tests'); from mcpc import *
from lxml import etree
OUT,N=sys.argv[1],int(sys.argv[2]); c=db(); k=c.cursor(); key=open('/runtime/evidence.key','rb').read()
k.execute("DELETE FROM users WHERE name='tv'"); u,tok=mkuser(k,'tv'); [k.execute("INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',%s,'c',%s,'*',1)",(u,x[0])) for x in q(k,'SELECT id FROM collections')]; k.execute('UPDATE policy_rev SET rev=rev+1'); r=Raw(tok)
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
        b=io.BytesIO(); x.save(b,'PNG'); t=subprocess.run(['tesseract','-','-','-l','ben+eng',*a],input=b.getvalue(),capture_output=True).stdout.decode('utf8','replace').strip(); o.append(t[:len(t)//2] if half else t)
    return o
def chart(p,w):
    z=zipfile.ZipFile(p); t=X(z.read(w['part'])); o=''
    for s in t.iter('{%s}ser'%NS['c']):
        nm=''.join(s.xpath('c:tx//c:v/text()',namespaces=NS))
        if nm==w['series'] or not nm: o+=nm+' '.join(s.xpath('c:cat//c:v/text()|c:val//c:v/text()',namespaces=NS))
    return o
def original(p,ext,w,src):
    if src=='chart_xml': return chart(p,w)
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
        import docx; d=cached(p,lambda: docx.Document(p))
        if 'part' in w: t=X(zipfile.ZipFile(p).read(w['part'])); W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'; return ''.join(list(t.iter(W+'p'))[w['paragraph']-1].itertext())
        if 'table' in w: return ''.join(x.text for x in d.tables[w['table']-1].rows[w['row']-1].cells)
        W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'; return ''.join(x.text or '' for x in d.paragraphs[w['paragraph']-1]._p.iter(W+'t'))
    if ext=='pptx':
        z=cached(p,lambda: zipfile.ZipFile(p)); rel={e.get('Id'):e.get('Target') for e in X(z.read('ppt/_rels/presentation.xml.rels'))}; ids=[e.get('{%s}id'%NS['r']) for e in X(z.read('ppt/presentation.xml')).iter('{%s}sldId'%NS['p'])]; f='ppt/'+rel[ids[w['slide']-1]].lstrip('/').replace('ppt/','')
        if w.get('notes'):
            nr=next(e.get('Target') for e in X(z.read(f.replace('slides/','slides/_rels/')+'.rels')) if e.get('Type').endswith('notesSlide')); t=X(z.read('ppt/'+nr.replace('../',''))); bd=next(s for s in t.iter('{%s}sp'%NS['p']) if s.xpath('.//p:ph[@type="body"]',namespaces=NS)); return ''.join(bd.findall('.//a:p',NS)[w['paragraph']-1].itertext())
        t=X(z.read(f)); s=next(e.getparent().getparent() for e in t.iter('{%s}cNvPr'%NS['p']) if e.get('id')==str(w['shape'])); 
        if 'row' in w: return ''.join(s.findall('.//a:tr',NS)[w['row']-1].itertext())
        return ''.join(s.findall('.//a:p',NS)[w['paragraph']-1].itertext())
    if ext in('html','htm'):
        from lxml import html as H; t=cached(p,lambda: H.fromstring(open(p,encoding='utf-8-sig').read())); T=['h1','h2','h3','h4','h5','h6','p','li','pre','blockquote','table']
        E=[e for e in t.iter(*T) if not((e.tag!='table' and any(x.tag=='table' for x in e.iterancestors())) or any(x.tag in('li','blockquote') for x in e.iterancestors()))]; e=E[w['element']-1]
        return ''.join(e.xpath('.//tr')[w['row']-1].itertext()) if 'row' in w else ''.join(e.itertext())
    if ext=='md':
        L=open(p,encoding='utf-8-sig').read().split('\n'); return re.sub(r'^\s*(#+|[-*]|\d+\.)\s+','',''.join(L[w['line']-1:w.get('end',w['line'])])).replace('|','').replace('*','').replace('`','')
    if ext=='json':
        o=json.load(open(p,encoding='utf-8-sig')); 
        for x in w['pointer'].split('/')[1:]: x=x.replace('~1','/').replace('~0','~'); o=o[int(x)] if isinstance(o,list) else o[x]
        return ('json',o)
    return None
def same(txt,orig,src,ext):
    if src=='chart_xml': return all(n in orig for n in re.findall(r'(?<== )[\d.]+',txt))
    if isinstance(orig,tuple) and orig[0]=='cells':
        a=[x.strip() for x in txt.split(' | ')]; b=[x for x in orig[1]]; a=[x for x in a if x!='']; b=[x for x in b if x!='']
        def eq(x,y):
            if x==y.strip(): return True
            try: return abs(float(x)-float(y))<1e-9
            except ValueError: return bool(re.match(r'\d{4}-\d\d-\d\d',x)) and y.replace('.','').isdigit() or (x in('True','False') and y in('0','1')) or x=='[not calculated]'
        return len(a)>=1 and (len(a)==len(b) or x_nc(a)) and all(eq(x,y) for x,y in zip(a,b)) if len(a)==len(b) else x_nc(a)
    if isinstance(orig,tuple): o=orig[1]; return sq(str(o))==sq(txt) or (isinstance(o,(dict,list)) and all(sq(str(v)) in sq(txt) for v in (o.values() if isinstance(o,dict) else o) if not isinstance(v,(dict,list))))
    return loose(orig)==loose(txt) or (ext=='md' and loose(txt) in loose(orig))
x_nc=lambda a: '[not calculated]' in a
rnd=random.Random(3); T=collections.defaultdict(lambda:[0,0]); bad=[]; ocr=[]
rows=q(k,"SELECT d.title,v.id,v.sha,ch.first_span,ch.last_span,s.src FROM chunks ch JOIN versions v ON v.id=ch.version JOIN docs d ON d.active_version=v.id JOIN spans s ON s.version=v.id AND s.i=ch.first_span WHERE NOT d.deleted AND NOT d.restricted"); by=collections.defaultdict(list)
for x in rows: by[x[0].rsplit('.',1)[1].lower(),x[5]].append(x)
for (ext,src),L in sorted(by.items()):
    rnd.shuffle(L)
    for title,v,sha,a,b,_ in L[:(min(N,12) if src=='ocr' else N)]:
        e=base64.b32encode(hmac.new(key,f'ev|{v}|{a}|{b}'.encode(),hashlib.sha256).digest()[:16]).decode().rstrip('=').lower(); k.execute('INSERT IGNORE INTO evidence(id,version,first_span,last_span) VALUES(%s,%s,%s,%s)',(e,v,a,b)); y=r.tool('fetch',evidence_id=e)['evidence']; p=f'/store/{sha[:2]}/{sha}'
        parts=[(q(k,'SELECT txt FROM spans WHERE version=%s AND i=%s',v,a+i)[0][0],w) for i,w in enumerate(y['where'])]; whole=''.join(sq(t) for t,_ in parts)==sq(y['text'])
        for t,w in parts:
            g=T[f'{ext}/{src}']; g[0]+=1
            try:
                if src=='ocr':
                    if ext=='pdf': pg,cr=pdfbox(p,w); im=cr.to_image(resolution=300).original.convert('L')
                    else:
                        from PIL import Image; I=Image.open(p).convert('L'); bb=w['bbox']; im=I.crop((bb[0]-4,bb[1]-4,bb[2]+4,bb[3]+4)); im=im.resize((im.width*2,im.height*2))
                    s=max(difflib.SequenceMatcher(None,sq(z),sq(t)).ratio() for z in tess(im)); ocr.append(round(s,3)); good=s>=.8; o=round(s,2)
                else: o=original(p,ext,w,src); ch=w.get('chars'); o=o[ch[0]:ch[1]] if ch and isinstance(o,str) else o; good=whole and same(t,o,src,ext)
            except Exception as ex: good=False; o=repr(ex)
            g[1]+=good
            if not good: bad.append([title,w,t[:120],str(o)[:160]])
res=dict(checked=sum(a for a,_ in T.values()),correct=sum(b for _,b in T.values()),by_format={a:dict(n=b[0],correct=b[1]) for a,b in sorted(T.items())},ocr_similarity_min=min(ocr,default=None),problems=bad[:40])
# old version: import a file, cite it, replace it at the same path, import again, open the old citation
D='/store/vtest'; shutil.rmtree(D,ignore_errors=True); os.makedirs(D); F=D+'/policy.md'; col1=q(k,'SELECT MIN(id) FROM collections')[0][0]; imp=lambda: subprocess.run([sys.executable,'/work/prototype/extractor/importer.py',D,str(col1),'--workers','1'],capture_output=True,text=True).stdout.strip().split('\n')[-1]
open(F,'w').write('# Leave policy\n\nStaff receive 18 days of leave per year.\n'); a=imp(); y=r.tool('search',query='days of leave per year',limit=5)['results']; e1=next(x for x in y if x['title']=='policy.md'); open(F,'w').write('# Leave policy\n\nStaff receive 21 days of leave per year.\n'); b=imp()
f=r.tool('fetch',evidence_id=e1['evidence_id']); z=[x for x in r.tool('search',query='days of leave per year',limit=5)['results'] if x['title']=='policy.md']
res['old_version']=dict(old_text_kept='18 days' in f['evidence']['text'],marked_not_current=f['is_current_version'] is False,search_returns_only_new=bool(z) and all('21 days' in x['text'] or '18' not in x['text'] for x in z),versions=[e1['version'],z[0]['version'] if z else None]); k.execute('UPDATE docs SET restricted=1 WHERE title=%s',('policy.md',)); k.execute('UPDATE policy_rev SET rev=rev+1'); res['old_version']['old_citation_dies_when_restricted']=r.tool('fetch',evidence_id=e1['evidence_id']).get('error')=='not_found'
json.dump(res,open(OUT,'w',encoding='utf8'),ensure_ascii=False,indent=1,default=str); print(json.dumps({a:b for a,b in res.items() if a!='problems'},ensure_ascii=False,indent=1)); [print(x) for x in bad[:15]]
