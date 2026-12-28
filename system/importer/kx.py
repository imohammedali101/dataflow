"""One canonical representation for every format, with exact text and source locations.

extract(path) -> {format, state, reasons, flags, expected_units, units, spans, tables, charts}
  state   ready | needs_review | failed
  span    {u: unit number, k: kind, t: exact text, loc: locator, src: native|ocr|chart_xml, conf?}
Every page, sheet, slide or record that was expected is listed in units with a status, so nothing is dropped silently.
"""
import collections, csv, io, json, math, os, posixpath, re, subprocess, sys, tempfile, time, unicodedata, zipfile, datetime as D
from decimal import Decimal
from lxml import etree
csv.field_size_limit(50<<20)
REV='kx-11'
MAX_EXPANDED=200<<20; MAX_RATIO=200; MAX_FILE=200<<20; MAX_ROWS=300000
LEGACY=re.compile(r'(sutonny|bijoy|sulekha|satabdi|mahfuz|chandrabati).*|.*mj$',re.I)
BN=re.compile('[\u0980-\u09ff]'); BN_DEP='\u09be\u09bf\u09c0\u09c1\u09c2\u09c3\u09c7\u09c8\u09cb\u09cc\u09cd\u09d7'
class Bad(Exception): pass
XP=lambda: etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False,huge_tree=False)
def xml(b):
    if b'<!DOCTYPE' in b[:4096] or b'<!ENTITY' in b: raise Bad('unsafe_xml')
    return etree.fromstring(b,XP())
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'; C='{http://schemas.openxmlformats.org/drawingml/2006/chart}'; A='{http://schemas.openxmlformats.org/drawingml/2006/main}'

def sniff(path,name):
    n=os.path.getsize(path)
    if n==0: raise Bad('empty')
    if n>MAX_FILE: raise Bad('too_large')
    h=open(path,'rb').read(8192); ext=os.path.splitext(name)[1].lower().lstrip('.')
    if h[:1024].find(b'%PDF-')>=0: kind='pdf'
    elif h[:4]==b'PK\x03\x04': kind='zip'
    elif h[:8]==b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1': kind='xls'
    elif h[:8]==b'\x89PNG\r\n\x1a\n' or h[:3]==b'\xff\xd8\xff' or h[:4] in(b'II*\0',b'MM\0*'): kind='image'
    elif h[:2] in(b'\xff\xfe',b'\xfe\xff') and n%2==0: kind='text' # two bytes a letter, as Excel's "Unicode Text"
    elif h[:2]==b'MZ' or sum(h.count(i) for i in range(32) if i not in(9,10,11,12,13,26,27))>max(4,len(h)//100): kind='binary'
    else: kind='text' # a few stray control signs do not make a text unreadable
    if ext in('','log','text','yaml','yml','ini','cfg','conf','sql','srt','vtt','rst','tex') and kind=='text': ext='txt'
    if ext in('xls','xlsx','xlsm') : # many programs save something else under the name of an Excel file; what is inside decides
        if h[:8]==b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' and ext!='xls': 
            if 'EncryptedPackage'.encode('utf-16le') in open(path,'rb').read(): raise Bad('encrypted')
            ext='xls'
        elif kind=='zip' and ext=='xls': ext='xlsx'
        elif kind=='text' and re.search(rb'<(html|table|!doctype html|head|body)\b',h[:4096],re.I): ext='html'
        elif kind=='text' and ext=='xls': ext='csv'
    if ext in('docx','pptx') and kind=='xls' and 'EncryptedPackage'.encode('utf-16le') in open(path,'rb').read(): raise Bad('encrypted')
    want={'pdf':'pdf','xlsx':'zip','xlsm':'zip','docx':'zip','pptx':'zip','xls':'xls','png':'image','jpg':'image','jpeg':'image','tif':'image','tiff':'image','csv':'text','tsv':'text','html':'text','htm':'text','md':'text','txt':'text','json':'text'}.get(ext)
    if want is None: raise Bad('unsupported')
    if want!=kind: raise Bad('type_mismatch')
    if kind=='zip':
        try: z=zipfile.ZipFile(path); L=z.infolist()
        except zipfile.BadZipFile: raise Bad('corrupt')
        tot=sum(i.file_size for i in L)
        if any(i.filename.startswith(('/','\\')) or '..' in i.filename.replace('\\','/').split('/') for i in L): raise Bad('unsafe_archive')
        if tot>MAX_EXPANDED or len(L)>20000 or any(i.file_size>1<<20 and i.file_size>MAX_RATIO*max(1,i.compress_size) for i in L): raise Bad('too_large_expanded')
        for i in L:
            if i.filename.endswith(('.xml','.rels')) and i.file_size<50<<20: xml_check=z.read(i); 
            else: continue
            if b'<!DOCTYPE' in xml_check[:4096] or b'<!ENTITY' in xml_check: raise Bad('unsafe_xml')
        main={'xlsx':'xl/workbook.xml','xlsm':'xl/workbook.xml','docx':'word/document.xml','pptx':'ppt/presentation.xml'}[ext]
        if main not in z.namelist(): raise Bad('corrupt')
        kind={'xlsm':'xlsx'}.get(ext,ext)
    if kind=='text': kind={'tsv':'csv','htm':'html'}.get(ext,ext)
    return kind

UP=str.maketrans('0123456789+-\u2212','⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻'); DOWN=str.maketrans('0123456789+-\u2212','₀₁₂₃₄₅₆₇₈₉₊₋₋')
def raised(t,tab=UP): return t.translate(tab) if re.fullmatch(r'\s*[-+\u2212]?\d+\s*',t) else t # 10⁶ is not 106; words such as the th of 4th stay as they are
def struck(t): return f'~~{t}~~' if t.strip() else t # crossed out: 900 crossed out before 700 is not 900700
class Doc:
    def __init__(s,fmt): s.d=dict(format=fmt,rev=REV,state='ready',reasons=[],flags=[],units=[],spans=[],tables=[],charts=[],pictures=[]); s.seen=set()
    def unit(s,n,kind,label=None,**k): u=dict(n=n,kind=kind,label=label or str(n),status='ok',**k); s.d['units'].append(u); return u
    def span(s,u,k,t,loc,src='native',**x):
        if t and t.strip(): s.d['spans'].append(dict(u=u,k=k,t=t,loc=loc,src=src,**x))
    def flag(s,f):
        if f not in s.d['flags']: s.d['flags'].append(f)
    def review(s,r): s.d['state']='needs_review'; s.d['reasons'].append(r)

# ---------- quality of a text layer ----------
def text_quality(t):
    v=[c for c in t if not c.isspace()]
    if len(v)<12: return 'little_text'
    bad=sum(1 for c in v if c=='\ufffd' or unicodedata.category(c) in('Co','Cn','Cc'))
    if bad/len(v)>0.02: return 'garbled'
    if BN.search(t):
        words=re.findall('[\u0980-\u09ff\u200c\u200d]+',t); broken=sum(1 for w in words if w[0] in BN_DEP or re.search('[\u09be-\u09cc][\u09be-\u09cc]',w))
        # a damaged font map leaves stray signs glued inside words, for example 'ǂকে=ন্দ্রের'
        stray=len(re.findall(r"[\u0980-\u09ff][^\u0980-\u09ff\u200c\u200d\s.,;:!?'\"()\[\]\u2018-\u201d\u0964\u0965/%&*\-\u2013\u2014]+(?=[\u0980-\u09ff])|(?<!\S)[^\W_a-z]?[\u01c0-\u01c3=0-9](?=[\u0985-\u09b9])",t))
        if words and broken+stray>1 and (broken+stray)/len(words)>0.03: return 'broken_bangla'
    return 'ok'

BEST=os.environ.get('TESS_BEST','/models/tessbest') # the slower, more accurate Tesseract models
def reading_order(L):
    """Tesseract sometimes returns correct lines in the wrong order. On a single-column page, use top to bottom."""
    S=sorted(L,key=lambda l:(l['b'][1]+l['b'][3])/2); beside=0
    for a,b in zip(S,S[1:]):
        if min(a['b'][3],b['b'][3])-max(a['b'][1],b['b'][1])>.5*min(a['b'][3]-a['b'][1],b['b'][3]-b['b'][1]): beside+=1
    return S if beside<=.1*len(S) else L
def words(img,lang='ben+eng',psm='3'):
    """Every word the text recognition finds: text, box in pixels, confidence, place in the page."""
    with tempfile.NamedTemporaryFile(suffix='.png',delete=False) as f: img.save(f.name)
    try: o=subprocess.run(['tesseract',f.name,'-','-l',lang,'--psm',psm,*(['--tessdata-dir',BEST] if os.path.isdir(BEST) else []),'-c','tessedit_create_tsv=1'],capture_output=True,timeout=80).stdout.decode('utf8','replace')
    finally: os.unlink(f.name)
    return [(r['text'],*(int(r[c]) for c in('left','top','width','height')),float(r['conf']),(int(r['block_num']),int(r['par_num']),int(r['line_num']))) for r in csv.DictReader(io.StringIO(o),delimiter='\t',quoting=csv.QUOTE_NONE) if r['level']=='5' and (r['text'] or '').strip()]
def ocr(img): return lines_of(words(img))
def lines_of(W):
    L={}
    for t,x,y,w,h,c,k in W: e=L.setdefault(k,dict(t=[],c=[],b=[x,y,x+w,y+h])); e['t'].append(t); e['c'].append(c); b=e['b']; e['b']=[min(b[0],x),min(b[1],y),max(b[2],x+w),max(b[3],y+h)]
    return reading_order([dict(t=' '.join(e['t']),conf=round(sum(e['c'])/len(e['c']),1),b=e['b'],par=k[:2]) for k,e in L.items()])
MAXPIC=40
def picture(d,u,im,loc,big=False,**x):
    """A picture inside a document: its text, and a small copy for an AI that can see."""
    import base64
    if min(im.size)<90 or im.width*im.height<20000: return
    if len(d.d['pictures'])>=MAXPIC and not big: d.flag('more_pictures_than_read'); return
    im=im.convert('RGB'); h=hash(im.resize((16,16)).tobytes())
    if h in d.seen: return # the same logo on every page
    d.seen.add(h)
    if im.convert('L').resize((64,64)).getextrema()[1]-im.convert('L').resize((64,64)).getextrema()[0]<12: return # empty
    if not big:
        L=ocr(im.convert('L')); t='\n'.join(l['t'] for l in L if l['conf']>40)
        d.span(u,'picture',t or '(picture without readable text)',loc,'ocr',conf=round(sum(l['conf'] for l in L)/len(L),1) if L else 0,**x)
    s=im.copy(); s.thumbnail((1000,1000)); f=io.BytesIO(); s.quantize(64).save(f,'PNG',optimize=True)
    if f.tell()>400_000: f=io.BytesIO(); s.save(f,'JPEG',quality=70)
    if d.d['spans']: d.d['pictures'].append(dict(span=len(d.d['spans'])-1,data=base64.b64encode(f.getvalue()).decode())); d.flag('picture')
def paragraphs(lines):
    """Join OCR lines of one paragraph; keep every line box."""
    out=[]
    for l in lines:
        if out and out[-1]['par']==l['par']: o=out[-1]; o['t']+=' '+l['t']; o['boxes'].append(l['b']); o['confs'].append(l['conf'])
        else: out.append(dict(t=l['t'],par=l['par'],boxes=[l['b']],confs=[l['conf']]))
    return out

def pages(path):
    import pypdfium2 as P
    try: return len(P.PdfDocument(path))
    except P.PdfiumError: return 1 # the reading itself will say what is wrong
def upright(doc,i,turn=0):
    """One page as a file of its own, as it is seen: turned upright, with its visible corner at 0,0. Then all programs that read it mean the same places. Also returns the way from a place on it back to the page as it is seen."""
    import pypdfium2 as P, pypdfium2.raw as R
    new=P.PdfDocument.new(); new.import_pages(doc,[i]); pg=new[0]; l,b,r,t=pg.get_cropbox(); q=(pg.get_rotation()+turn)%360; w,h=r-l,t-b
    m={0:(1,0,0,1,-l,-b),90:(0,-1,1,0,-b,r),180:(-1,0,0,-1,r,t),270:(0,1,-1,0,t,-l)}[q]; w_,h_=(h,w) if q%180 else (w,h)
    pg.set_rotation(0); pg.set_mediabox(0,0,w_,h_); pg.set_cropbox(0,0,w_,h_); R.FPDFPage_TransFormWithClip(pg,R.FS_MATRIX(*m),None); R.FPDFPage_TransformAnnots(pg,*m); f=io.BytesIO(); new.save(f); new.close()
    def back(x): # only for pages whose text runs sideways although the page stands upright
        x0,y0,x1,y1=x; return {0:x,90:[y0,w_-x1,y1,w_-x0],180:[w_-x1,h_-y1,w_-x0,h_-y0],270:[h_-y1,x0,h_-y0,x1]}[turn%360]
    return f.getvalue(),back
def turned(tp):
    """By how many degrees must the page be turned so that most of its text runs from left to right?"""
    from pypdfium2 import raw as R
    n=tp.count_chars(); A={}
    for i in range(0,n,max(1,n//300)):
        if not chr(R.FPDFText_GetUnicode(tp.raw,i)).isspace(): a=round(math.degrees(R.FPDFText_GetCharAngle(tp.raw,i))/90)%4*90; A[a]=A.get(a,0)+1
    a=max(A,key=A.get) if A else 0; return a if A.get(a,0)>.6*sum(A.values()) else 0
def exponents(C):
    """Small digits that stand higher than the digit or letter before them are written as such: 10⁶, not 106."""
    base=None
    for c in C:
        t=c['text']
        if base is not None and t.isdigit() and t.isascii() and c['size']<.8*base['size'] and c['bottom']<base['bottom']-.12*base['size'] and c['bottom']>base['top'] and -1<=c['x0']-prev['x1']<.25*base['size']: c['text']=t.translate(UP); prev=c
        else: base=prev=c if not t.isspace() else None
def pdf(path,d,part=None):
    import pypdfium2 as P, pdfplumber
    try: doc=P.PdfDocument(path)
    except P.PdfiumError as e: raise Bad('encrypted' if 'assword' in str(e) else 'corrupt')
    part=part or (1,len(doc)); d.d['expected_units']=part[1]-part[0]+1
    if len(doc)==0: raise Bad('corrupt')
    if len(doc)>3000: raise Bad('too_many_pages')
    pl=pdfplumber.open(path); t0=time.monotonic(); LIMIT=float(os.environ.get('PART_SECONDS','90'))
    for n in range(part[0],part[1]+1):
        if n>part[0] and time.monotonic()-t0>LIMIT and part!=(1,len(doc)): d.d['upto']=n-1; d.d['expected_units']=n-part[0]; break # the rest is asked for again: a hard page must not use up the time of the others
        pg=doc[n-1]; w,h=pg.get_size(); tp=pg.get_textpage(); own=None; back=None; at=len(d.d['spans']); u=d.unit(n,'page',size=[round(w,1),round(h,1)]); drawn=len(d.d['charts'])
        odd=pg.get_rotation() or any(abs(a-b)>.01 for a,b in zip(pg.get_mediabox(),pg.get_cropbox())) or max(map(abs,pg.get_mediabox()[:2]))>.01; turn=0
        if odd or turned(tp):
            for turn in (0,90,180,270): # the page as it is seen first; then, if its text runs sideways, turned until it does not
                b,back=upright(doc,n-1,turn); own=(P.PdfDocument(b),pdfplumber.open(io.BytesIO(b))); pg=own[0][0]; tp=pg.get_textpage()
                if not turned(tp): break
            w,h=pg.get_size(); u['turned']=turn
        full=tp.get_text_range().replace('\r\n','\n').replace('\x02','').replace('\ufffe',''); pp=own[1].pages[0] if own else pl.pages[n-1]; exponents(pp.chars)
        fonts={c.get('fontname','').split('+')[-1] for c in pp.chars}; q=text_quality(full)
        if any(LEGACY.match(f) for f in fonts): q='legacy_font'
        if q=='ok':
            u['route']='text_layer'; skip=[]; items=[]; celled=0
            for ti,tb in enumerate(pp.find_tables()):
                raw=tb.extract(); rows=[[(c or '').strip() for c in r] for r in raw]; x0,y0,x1,y1=tb.bbox
                if len(rows[0])<2 or len(rows)<2 and y0>.2*h: continue
                have=sum(1 for c in pp.chars if x0<=(c['x0']+c['x1'])/2<=x1 and y0<=(c['top']+c['bottom'])/2<=y1 for k in c['text'] if not k.isspace()); got=sum(1 for r in rows for c in r for k in c if not k.isspace())
                if got<.98*have: d.flag('table_read_as_text'); continue # not every word stands in a cell: then it is read as text, where nothing is left out
                skip.append(tb.bbox); celled+=got; E=sorted({round(x,1) for c in tb.cells for x in(c[0],c[2])}); E=[x for i,x in enumerate(E) if not i or x-E[i-1]>2]
                J=[(y,x,sum(1 for q in tb.rows[y:] if q.bbox[1]<c[3]-1)) for y,r in enumerate(tb.rows) for x,c in enumerate(r.cells) if c and y+1<len(tb.rows) and c[3]>tb.rows[y+1].bbox[1]+1]
                def draw(tb=tb,rows=rows,J=J,E=E,ti=ti):
                    T=table(d,n,f'p{n}t{ti+1}',rows,lambda r,c: dict(page=n,bbox=[round(x,1) for x in tb.rows[r].bbox]),first_header=len(rows)>1,full=fill(rows,J))
                    if T: T['edge']=dict(x=E,head=not any(b[1]<tb.bbox[1]-2 and b[3]>.12*h for _,b in bl),tail=not any(b[3]>tb.bbox[3]+2 and b[1]<.9*h for _,b in bl))
                items.append((*tb.bbox,draw))
            bl,cov,tabled,beside=pdf_lines(pp,tp,h,skip); beside and d.flag('text_beside_the_page'); u['text_coverage']=round(cov,3); items+=pdf_drawings(d,n,pg,pp,tp,h,skip); before={}
            for it in sorted(items,key=lambda i:(i[1],i[0])): k=max((i+1 for i,(_,b) in enumerate(bl) if b[3]<=it[1]+4 and b[0]<it[2] and b[2]>it[0]),default=0); before.setdefault(k,[]).append(it[4]) # behind the last text that stands above it
            dark,whole=unseen(pg,h)
            if dark: d.flag('invisible_text_layer' if whole else 'hidden_text'); u['unseen']='all' if whole else 'some'
            under=lambda b: any(x0-2<=(b[0]+b[2])/2<=x1+2 and y0-2<=(b[1]+b[3])/2<=y1+2 for x0,y0,x1,y1 in dark)
            for i in range(len(bl)+1):
                for f in before.get(i,[]): f()
                if i<len(bl): t,b=bl[i]; d.span(n,'heading' if b[4] else 'text',t,dict(page=n,bbox=b[:4]),*(('ocr',) if dark and whole else ()),**({'hidden':True} if dark and not whole and under(b) else {}))
            if cov<.98 or tabled>1.02*celled+5: d.review(f'unit_{n}_text_lost') # also if more letters lie where the tables are than the tables hold
        elif q=='little_text' and not pp.images and not full.strip(): u['status']='blank'; u['route']='none'
        else:
            u['route']='ocr'; u['why']=q; s=min(200/72,5000/max(w,h)); im=pg.render(scale=s,grayscale=True).to_pil()
            try: ls=ocr(im)
            except subprocess.TimeoutExpired: ls=[]; u['status']='time_limit'; d.review(f'unit_{n}_ocr_time_limit')
            for p_ in paragraphs(ls):
                b=[min(x[0] for x in p_['boxes'])/s,min(x[1] for x in p_['boxes'])/s,max(x[2] for x in p_['boxes'])/s,max(x[3] for x in p_['boxes'])/s]
                d.span(n,'text',p_['t'],dict(page=n,bbox=[round(x,1) for x in b]),'ocr',conf=round(sum(p_['confs'])/len(p_['confs']),1))
            if u['status']=='ok': ocr_quality(d,u,ls)
        pdf_notes(d,n,pp); pp.flush_cache() if hasattr(pp,'flush_cache') else None
        if turn:
            for x in d.d['spans'][at:]+d.d['charts'][drawn:]: x['loc']['bbox']=[round(v,1) for v in back(x['loc']['bbox'])]
        if own: own[1].close(); tp.close(); pg.close(); own[0].close()
def unseen(pg,h):
    """Where text lies on the page that is written without being shown, and whether all of it is so: under a scan, that is the work of a text recognition."""
    import pypdfium2.raw as R
    out=[]; shown=0
    for o in pg.get_objects(filter=[R.FPDF_PAGEOBJ_TEXT],max_depth=4):
        if R.FPDFTextObj_GetTextRenderMode(o.raw)!=3: shown+=1; continue
        try: a,b,c,e=o.get_bounds() if hasattr(o,'get_bounds') else o.get_pos()
        except Exception: continue
        out.append((a,h-e,c,h-b))
    return out,not shown
def pdf_notes(d,n,pp):
    """Comments and filled-in form fields: they are not part of the printed text."""
    from pdfminer.pdftypes import resolve1
    try: A=pp.annots
    except Exception: return
    for a in A:
        x=a.get('data') or {}; v=x.get('V'); up=x; deep=0
        while v is None and (up:=resolve1(up.get('Parent'))) and isinstance(up,dict) and deep<9: v=resolve1(up.get('V')); deep+=1 # the value of a field that is shown in several places is stored above them
        v=v.decode('utf-16' if v[:2] in(b'\xfe\xff',b'\xff\xfe') else 'latin-1','replace') if isinstance(v,bytes) else v if isinstance(v,str) else ''
        for t in dict.fromkeys([a.get('contents') or '',v]): d.span(n,'note',str(t),dict(page=n,bbox=[round(float(a[k]),1) for k in('x0','top','x1','bottom')],note=True))
def ocr_quality(d,u,ls):
    c=[l['conf'] for l in ls]; m=sum(c)/len(c) if c else 0; u['ocr_conf']=round(m,1); d.flag('ocr')
    if not c: u['status']='no_text'; d.review(f"unit_{u['n']}_ocr_empty")
    elif m<65: u['status']='low_confidence'; d.review(f"unit_{u['n']}_ocr_low_confidence")

def pdf_drawings(d,n,pg,p,tp,h,skip):
    """Charts and pictures of a page: (left, top, right, bottom, how to write it down)."""
    import charts
    out=[]
    free=lambda o: not any(o['x0']>=b[0]-2 and o['x1']<=b[2]+2 and o['top']>=b[1]-2 and o['bottom']<=b[3]+2 for b in skip); shapes=sum(1 for o in p.rects+p.curves if free(o))+sum(1 for o in p.lines if free(o))
    if shapes>=4 and len(p.rects)+len(p.curves)+len(p.lines)<20000:
        try: o=charts.solve(*charts.from_pdf(p,tp))
        except Exception: o=None
        if o:
            def draw(loc=dict(page=n,bbox=[round(float(x),1) for x in o['box']])): d.span(n,'chart',charts.text(o),loc,'chart_estimate'); d.d['charts'].append(dict(measured=True,title=o['title'],series=o['series'],unit=n,loc=loc)); d.flag('chart_estimated')
            out.append((*[float(x) for x in o['box']],draw))
    for i in p.images:
        x0,y0,x1,y1=max(0,i['x0']),max(0,i['top']),min(float(p.width),i['x1']),min(float(p.height),i['bottom'])
        if x1-x0<60 or y1-y0<60 or (x1-x0)*(y1-y0)>.9*float(p.width*p.height): continue
        s=min(150/72,1600/max(x1-x0,y1-y0)); w,hh=pg.get_size(); im=pg.render(scale=s,crop=(x0,hh-y1,w-x1,y0)).to_pil(); out.append((x0,y0,x1,y1,lambda im=im,b=(x0,y0,x1,y1): picture(d,n,im,dict(page=n,bbox=[round(v,1) for v in b]))))
    return out
def pdf_lines(plp,tp,h,skip):
    """Paragraph blocks in content order, built from pdfium characters. Returns blocks and the share of page characters they hold."""
    from pypdfium2 import raw as R
    chars=[]; seg=[]; out_=0; W=float(plp.width)
    for i in range(tp.count_chars()):
        ch=chr(R.FPDFText_GetUnicode(tp.raw,i)); 
        if ch in '\r\n': chars.append(None); continue
        x=tp.get_charbox(i,loose=True)
        if not ch.isspace() and (x[2]<0 or x[0]>W or x[3]<0 or x[1]>h): out_+=1; continue # beside the visible page
        chars.append((ch,)+tuple(tp.get_charbox(i,loose=True))+(R.FPDFText_GetFontSize(tp.raw,i),))
    cur=None; total=0; tabled=0
    for c in chars:
        if c is None: cur=None; continue
        ch,l,b,r,t,z=c; t,b=h-t,h-b; sp=ch.isspace()
        if ch in '\x02\ufffe': # a hyphen that only divides a word at the end of its line
            if cur is not None: cur[0]+='\x02'
            continue
        total+=not sp
        if not sp and any(l>=s[0]-1 and r<=s[2]+1 and (t+b)/2>=s[1] and (t+b)/2<=s[3] for s in skip): tabled+=1; cur=None; continue
        if cur is None:
            if sp: continue
            cur=[ch,l,t,r,b]; seg.append(cur); big=(z,t,b); continue
        if sp: cur[0]+=' '; big=None; continue
        if big and ch.isdigit() and ch.isascii() and z<.8*big[0] and b<big[2]-.12*(big[2]-big[1]) and -1<=l-cur[3]<.25*(big[2]-big[1]): ch=ch.translate(UP) # 10⁶
        else: big=(z,t,b)
        H=max(cur[4]-cur[2],b-t,1)
        if l-cur[3]>2.5*H or l<cur[1]-H or abs((t+b)/2-(cur[2]+cur[4])/2)>.8*H: cur=[ch,l,t,r,b]; seg.append(cur); big=(z,t,b); continue
        cur[0]+=ch; cur[1]=min(cur[1],l); cur[2]=min(cur[2],t); cur[3]=max(cur[3],r); cur[4]=max(cur[4],b)
    lines=[[re.sub(r' +',' ',q[0]).strip(),*q[1:]] for q in seg if q[0].strip()]
    hs=sorted(q[4]-q[2] for q in lines); med=hs[len(hs)//2] if hs else 0; out=[]
    for x,l,t,r,b in lines:
        head=(b-t)>med*1.18 and len(x)<140
        if out and not head and not out[-1][1][4] and abs(out[-1][1][0]-l)<8 and -med*.4<t-out[-1][2]<med*.6 and not re.search(r'[.।!?:]$',out[-1][0]): o=out[-1]; o[0]=glue(o[0],x); o[1]=[min(o[1][0],l),o[1][1],max(o[1][2],r),b,False]; o[2]=b
        else: out.append([x,[l,t,r,b,head],b])
    kept=tabled+sum(1 for q in out for c in q[0] if not c.isspace() and c!='\x02')
    return [(x.replace('\x02','-'),[round(v,1) for v in b[:4]]+[b[4]]) for x,b,_ in out],(kept/total if total else 1),tabled,out_
def glue(a,b):
    """Two lines of one paragraph. A word that was divided at the end of a line becomes one word again; a code or a word with its own hyphen keeps it."""
    if a.endswith('\x02'): return a[:-1]+b if b[:1].islower() or BN.match(b) else a[:-1]+'-'+b
    return a+b if re.search(r'\w-$',a) and re.match(r'\w',b) else a+' '+b

GROUPED=re.compile(r'[-+]?(?:\d+|[1-9]\d{0,2}(?:,\d{2})*,\d{3}|[1-9]\d{0,2}(?:,\d{3})+)(?:\.\d+)?'); POWER=re.compile(r'[-+]?\d(?:\.\d+)?[eE][-+]\d{1,2}')
plain=lambda x: format(Decimal(x),'f') # 1E-7 is 0.0000001
def num(v):
    """Typed value from a displayed cell, or None. Never guesses: 12,34,500 and 1,234,500 are numbers, 12,50 may be a decimal comma and is not one."""
    if isinstance(v,bool): return None
    if isinstance(v,float): return plain(repr(v)).removesuffix('.0') if math.isfinite(v) else None
    if isinstance(v,(int,Decimal)): return str(v)
    s=str(v).strip().translate(str.maketrans('০১২৩৪৫৬৭৮৯\u2212','0123456789-'))
    if re.fullmatch(r'[-+]?\.\d+',s): s=s.replace('.','0.') # .5
    if GROUPED.fullmatch(s): return s.replace(',','').lstrip('+')
    return plain(s) if POWER.fullmatch(s) else None

MINUS=re.compile(r'\(\s*([\d,.]+)\s*\)|([\d,.]+)\s*-')
def below_zero(T):
    """(50) and 75- are how accountants write minus 50 and minus 75. Taken as numbers only in a column of numbers: a (1) beside names is the sign of a footnote."""
    for k in range(len(T['columns'])):
        C=[r['cells'][k] for r in T['rows'] if k<len(r['cells'])]; plain=sum(c['num'] is not None for c in C); odd=[]
        if plain<2: continue
        for c in C:
            if c['num'] is None and (m:=MINUS.fullmatch(c['raw'].strip().translate(str.maketrans('০১২৩৪৫৬৭৮৯','0123456789')))) and (n:=num(m[1] or m[2])): odd.append((c,n))
        if len(odd)<=(plain if all(Decimal(n)<=20 for _,n in odd) else 2*plain) and not all(1900<=Decimal(c['num'])<=2100 for c in C if c['num'] is not None): # not the years of a list, and not the signs of footnotes
            for c,n in odd: c['num']='0' if not Decimal(n) else '-'+n
def sides(rows):
    """Two tables beside each other on one sheet: a column without anything between them. An empty column alone proves nothing, it may be there for its looks. So both sides need two columns,
    headings that are names, names in their first column and a column of numbers; and one side must be at least twice as long as the other, by three lines or more, or both have the same headings. Returns the columns of each side."""
    w=max(map(len,rows),default=0); full=[any(str(r[k]).strip() for r in rows) for k in range(w)]; G=[]; a=None
    for k in range(w+1):
        if k<w and full[k]: a=k if a is None else a
        elif a is not None: G.append((a,k)); a=None
    if len(G)<2 or len(G)>20: return [(0,w)]
    def fit(a,b):
        R=[[str(x).strip() for x in r[a:b]] for r in rows]; R=[(i,r) for i,r in enumerate(R) if any(r)]
        if b-a<2 or len(R)<3: return None
        head=R[0][1]; body=R[1:]
        if sum(map(bool,head))<b-a or any(num(x) is not None for x in head) or sum(bool(r[0]) and num(r[0]) is None for _,r in body)<.8*len(body): return None
        if not any(2*sum(num(r[k]) is not None for _,r in body)>=max(2,sum(bool(r[k]) for _,r in body)) for k in range(1,b-a)): return None
        return R[0][0],R[-1][0],tuple(x.lower() for x in head)
    F=[fit(*g) for g in G]
    if not all(F) or len({f[0] for f in F})>1 or len({f[2] for f in F})>1 and (max(f[1] for f in F)-min(f[1] for f in F)<3 or max(f[1]-f[0] for f in F)<2*min(f[1]-f[0] for f in F)): return [(0,w)]
    return G
def headless(rows):
    """Does the first row hold values and not names? Years and counted columns (1, 2, 3) are names."""
    body=rows[1:21]; v=[num(x) for x in rows[0]]; I=[x for x in v if x is not None]
    if len(I)>1 and all(x.isdigit() for x in I) and len({int(b)-int(a) for a,b in zip(I,I[1:])})==1: return False
    return any(x is not None and not re.fullmatch('(19|20)\\d\\d',x) and body and sum(k<len(r) and num(r[k]) is not None for r in body)>=.8*len(body) for k,x in enumerate(v))
NONE={'n/a','na','n.a.','-','--','–','—','nil','none','null','?','x','tbd','unknown','নাই','নেই','প্রযোজ্য নয়'}
def parts(rows,gaps):
    """Two tables below each other on one sheet: behind an empty line stand new headings, that is words and no numbers, and numbers below them. Returns where each begins and ends."""
    names=lambda r: sum(1 for x in r if str(x).strip())>1 and not any(str(x).strip().lower() in NONE for x in r) and all(num(x) is None or re.fullmatch('(19|20)\\d\\d',str(x)) for x in r); cut=[0]; same=lambda r: [str(x).strip().lower() for x in r]; heads=[]
    first=next((r for r in rows if sum(1 for x in r if str(x).strip())>1),[]); heads.append(same(first))
    for i in sorted(gaps):
        j=i
        while j<len(rows)-1 and sum(1 for x in rows[j] if str(x).strip())==1 and not any(num(x) is not None for x in rows[j]): j+=1 # a title above it
        low=[g for g in gaps if g>j]; end=min(low) if low else len(rows)
        above=[{str(r[k]).strip().lower() for r in rows[cut[-1]+1:i]}-{''} for k in range(len(rows[j]))] if i and names(rows[j]) else []
        if above and not any(v and v in above[k] for k,v in enumerate(same(rows[j]))) and same(rows[j]) not in heads and any(num(x) is not None for r in rows[j+1:min(end,j+6)] for x in r): cut.append(i); heads.append(same(rows[j]))
    return list(zip(cut,cut[1:]+[len(rows)]))
label=lambda hdr,r: '; '.join(f'{a}: {b}' for a,b in zip(hdr,r) if str(b).strip())
def table(d,u,name,rows,loc,first_header=True,values=None,full=None,row_ids=None,hidden=()):
    """rows: what stands in the file. full: the same with the cells of joined rows filled in. values: typed values for calculations."""
    bare=first_header and headless(values or rows)
    if bare: first_header=False; d.flag('table_without_heading')
    hdr=[str(x) for x in rows[0]] if first_header else [f'col{i+1}' for i in range(len(rows[0]))]; at=len(d.d['spans']); full=full or rows
    body=rows[1:] if first_header else rows; tid=len(d.d['tables'])
    if first_header: d.span(u,'table_header',' | '.join(hdr),loc(0,None),table=tid)
    T=dict(id=tid,unit=u,name=name,columns=hdr,rows=[],bare=bare); at_={}
    for i,r in enumerate(body):
        ri=i+(1 if first_header else 0); txt=' | '.join(str(x) for x in r)
        if not txt.replace('|','').strip(): continue
        sp=len(d.d['spans']); d.span(u,'row',txt,loc(ri,None),table=tid,row=row_ids[ri] if row_ids else ri+1,labelled=label(hdr,full[ri]),**({'hidden':True} if (row_ids and row_ids[ri] in hidden) else {}))
        C=[dict(raw=str(x),num=num(y)) for x,y in zip(full[ri],(values or full)[ri])]; at_[ri]=len(T['rows'])
        if full is not rows: # up: how many rows above the cell stands that this value was taken from; 0 = in the heading. If that row is cut out, the value goes too
            for k,c in enumerate(C):
                if c['raw'].strip() and not str(r[k]).strip(): j=next((j for j in range(ri-1,-1,-1) if str(rows[j][k]).strip()==c['raw'].strip()),0); c['up']=len(T['rows'])-at_[j] if j in at_ else 0
        T['rows'].append(dict(span=sp,cells=C,**({'hidden':True} if row_ids and row_ids[ri] in hidden else {})))
    if T['rows']: below_zero(T); d.d['tables'].append(T); return T
    for x in d.d['spans'][at:]: x['k']='text'; x.pop('table') # a single line is not a table, but it is text
def fill(rows,covers):
    """A name that stands beside several rows holds for each of them. covers: (first row, column, number of rows). Numbers are not repeated: they would be counted twice."""
    out=[list(r) for r in rows]
    for r,c,n in covers:
        if num(out[r][c]) is None and str(out[r][c]).strip():
            for k in range(r+1,min(r+n,len(out))):
                if not str(out[k][c]).strip(): out[k][c]=out[r][c]
    return out
def join_tables(d):
    """A table that runs over several pages is one table."""
    T=d['tables']; X=d['spans']; keep=[]
    for t in T:
        p=keep[-1] if keep else None; a,b=(p or {}).get('edge'),t.get('edge')
        if a and b and t['unit']==p['last']+1 and p['tail'] and b['head'] and len(a['x'])==len(b['x']) and all(abs(x-y)<=3 for x,y in zip(a['x'],b['x'])) and len(p['columns'])==len(t['columns']):
            again=[x.strip().lower() for x in p['columns']]==[x.strip().lower() for x in t['columns']]; h=t['rows'][0]['span']-1; h=h if h>=0 and X[h].get('table')==t['id'] and X[h]['k']=='table_header' else None; named=False
            if h is not None and not again:
                N=[k for k in range(len(p['columns'])) if sum(r['cells'][k]['num'] is not None for r in p['rows'])>.8*len(p['rows'])]; named=any(t['columns'][k].strip() and num(t['columns'][k]) is None for k in N) # words where the table above has numbers: these are new headings
            if not named:
                if h is not None and not again:
                    X[h]['k']='row'; t['rows'].insert(0,dict(span=h,cells=[dict(raw=c,num=num(c)) for c in t['columns']]))
                    for i,r in enumerate(t['rows']):
                        for y in r['cells']:
                            if y.get('up')==0: y['up']=i # what was the heading of this page is now its first row
                n=len(p['rows'])+1
                for i,x in enumerate(X[(h if h is not None else t['rows'][0]['span']):(t['rows'][-1]['span']+1)]): x['table']=p['id']
                for r in t['rows']: n+=1; x=X[r['span']]; x['row']=n; x['labelled']=label(p['columns'],[c['raw'] for c in r['cells']])
                p['rows']+=t['rows']; p['last']=t['unit']; p['tail']=b['tail']; continue
        t['last']=t['unit']; t['tail']=(b or {}).get('tail'); keep.append(t)
    if len(keep)<len(T):
        new={t['id']:i for i,t in enumerate(keep)}
        for x in X:
            if 'table' in x: x['table']=new[x['table']]
        for t in keep: t['id']=new[t['id']]
    for t in keep:
        if t['last']>t['unit']: below_zero(t) # what one page alone could not decide
        [t.pop(k,None) for k in('edge','last','tail','bare')]
    d['tables']=keep

def rels(z,part):
    """What a part of an Office file refers to: name of the reference -> part."""
    n=posixpath.join(posixpath.dirname(part),'_rels',posixpath.basename(part)+'.rels')
    if n not in z.namelist(): return {}
    return {r.get('Id'):posixpath.normpath(posixpath.join(posixpath.dirname(part),r.get('Target'))) if not r.get('Target','').startswith('/') else r.get('Target')[1:] for r in xml(z.read(n)) if r.get('Target') and r.get('TargetMode')!='External'}
SHEET=re.compile(r"(?:'((?:[^']|'')+)'|([^\s'!(),:;+*/=-]+))!")
class Office:
    """Charts, pictures, drawn diagrams and text boxes. Each is written down where it belongs: at its sheet, slide or paragraph."""
    def __init__(s,path,d): s.z=zipfile.ZipFile(path); s.names=set(s.z.namelist()); s.d=d; s.done=set()
    def under(s,part):
        """Everything drawn on one sheet or slide."""
        out=[]; todo=[part]
        while todo:
            for t in rels(s.z,todo.pop()).values():
                if t in s.names and t not in out and re.search(r'/(drawings|charts|media|diagrams)/',t): out.append(t); todo.append(t)
        return sorted(out)
    def put(s,part,u,loc={},**x):
        if re.search(r'/charts/chart\d*\.xml$',part): s.chart(part,u,**x)
        elif re.search(r'/media/[^/]+\.(png|jpe?g|bmp|tiff?|gif)$',part,re.I): s.picture(part,u,loc,**x)
        elif re.search(r'/diagrams/data\d*\.xml$',part): s.text(part,u,loc,**x)
        elif re.search(r'\.(emf|wmf|svg)$',part,re.I): s.d.flag('images_not_read')
        s.done.add(part)
    def text(s,part,u,loc={},boxes=False,**x):
        for i,p in enumerate(xml(s.z.read(part)).iter(A+'p'),1):
            if not boxes or any(a.tag.endswith('}txBody') for a in p.iterancestors()): s.d.span(u,'text',' '.join(''.join(t.text or '' for t in p.iter(A+'t')).split()),dict(loc,part=part,paragraph=i),**x)
    def chart(s,n,u,**x):
        d=s.d; r=xml(s.z.read(n)); ti=''.join(r.xpath('.//c:chart/c:title//a:t/text()',namespaces={'c':C[1:-1],'a':A[1:-1]})) or None; S={}
        def pts(e): return [(int(p.get('idx')),p.findtext(C+'v')) for p in e.iter(C+'pt')] if e is not None else []
        for q in r.iter(C+'ser'):
            nm=''.join(v.text or '' for v in q.find(C+'tx').iter(C+'v')) if q.find(C+'tx') is not None else f'series{len(S)+1}'; cat=dict(pts(q.find(C+'cat') if q.find(C+'cat') is not None else q.find(C+'xVal'))); val=dict(pts(q.find(C+'val') if q.find(C+'val') is not None else q.find(C+'yVal')))
            while nm in S: nm+=' (2)' # two lines of one name
            S[nm]={cat.get(i,str(i+1)):v for i,v in val.items()} if len({cat.get(i,str(i+1)) for i in val})==len(val) else {f'{cat.get(i,"")} ({i+1})':v for i,v in val.items()}
        d.d['charts'].append(dict(part=n,title=ti,series=S,unit=u)); refs=sorted({(a.replace("''","'") or b) for f in r.iter(C+'f') for a,b in SHEET.findall(f.text or '')}); x=dict(x,**({'refs':refs} if refs else {})) # the sheets its values come from
        if not any(S.values()): d.flag('chart_without_data'); d.span(u,'text',ti,dict(part=n),**x); return
        for nm,v in S.items(): d.span(u,'chart',f"{ti+': ' if ti else ''}{nm}: "+'; '.join(f'{a} = {b}' for a,b in v.items()),dict(part=n,series=nm),'chart_xml',**x)
    def picture(s,n,u,loc={},**x):
        from PIL import Image
        Image.MAX_IMAGE_PIXELS=80_000_000; i=s.z.getinfo(n)
        if i.file_size>30<<20: s.d.flag('images_not_read'); return
        try: im=Image.open(io.BytesIO(s.z.read(i))); im.load()
        except Exception: s.d.flag('images_not_read'); return
        picture(s.d,u,im,dict(loc,part=n),**x)
    def rest(s,u):
        """What no sheet, slide or paragraph refers to, such as the logo of a letterhead. Nobody can say which part of the document it belongs to."""
        for n in sorted(s.names-s.done):
            if re.search(r'/(charts/chart\d*\.xml|media/[^/]+)$',n): s.put(n,u,loose=True)
def xlsx(path,d):
    import openpyxl
    from openpyxl.utils import get_column_letter as L
    V=openpyxl.load_workbook(open(path,"rb"),data_only=True); F=openpyxl.load_workbook(open(path,"rb")); d.d['expected_units']=len(V._sheets); O=Office(path,d)
    part=rels(O.z,'xl/workbook.xml'); part={s.get('name'):part.get(s.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')) for s in xml(O.z.read('xl/workbook.xml')).iter('{*}sheet')}
    for n,(v,f) in enumerate(zip(V._sheets,F._sheets),1):
        hid=v.sheet_state!='visible'; u=d.unit(n,'sheet',v.title,hidden=hid); at=len(d.d['spans'])
        if hid: d.flag('hidden_sheet')
        if hasattr(v,'_cells'): sheet(v,f,n,u,d,L)
        for p in O.under(part[v.title]) if part.get(v.title) else []:
            O.put(p,n,dict(sheet=v.title))
            if re.search(r'/drawings/drawing\d*\.xml$',p): O.text(p,n,dict(sheet=v.title),boxes=True)
        if len(d.d['spans'])==at: u['status']='blank'
    O.rest(len(V._sheets))
def sheet(v,f,n,u,d,L):
    if f.merged_cells.ranges: u['merged']=[str(x) for x in f.merged_cells.ranges]
    hr=[i for i,x in v.row_dimensions.items() if x.hidden]
    if hr: u['hidden_rows']=hr; d.flag('hidden_rows')
    # only cells that exist: a sheet whose empty rows were once coloured would otherwise be a million rows long
    old=getattr(f.parent,'_struck',None)
    if old is None: old=f.parent._struck={i for i,x in enumerate(f.parent._fonts) if x.strike}
    used=sorted(k for k,c in f._cells.items() if c.value is not None); width=max((c for _,c in used),default=0); rows,vals,ids=[],[],[]; cells={}
    for r in sorted({r for r,_ in used}):
        rr,vv=[],[]
        for c in range(1,width+1):
            g=f._cells.get((r,c)); q=v._cells.get((r,c)); x=q.value if q is not None else None; y=g.value if g is not None else None; fm=y if isinstance(y,str) and g.data_type=='f' else getattr(y,'text',None) and '='+str(y.text).lstrip('=')
            if fm and x in(None,''): d.flag('formula_without_value'); u.setdefault('uncached',[]).append(g.coordinate); s='[not calculated]'
            elif x is None: s=''
            elif isinstance(x,D.datetime): s=x.date().isoformat() if x.time()==D.time(0) else x.isoformat(' ')
            elif isinstance(x,float) and 'e' in repr(x): s=num(x) or str(x)
            else: s=str(x)
            if s: cells[g.coordinate]=[x.date().isoformat() if isinstance(x,D.datetime) and x.time()==D.time(0) else x,fm,g.number_format if g.number_format!='General' else None]
            if old and s and g is not None and g._style.fontId in old: s=struck(s); x=s; d.flag('crossed_out_text') # no longer valid: not a number to add up
            rr.append(s); vv.append(x if isinstance(x,(int,float)) and not isinstance(x,bool) else s)
        rows.append(rr); vals.append(vv); ids.append(r)
    u['cells']=cells
    for k,(a,b) in enumerate(parts(rows,{i for i in range(1,len(ids)) if ids[i]>ids[i-1]+1})) if rows else []:
        S=sides(rows[a:b]); name=v.title+(f' ({k+1})' if k else '')
        for i,(p,q) in enumerate(S):
            if len(S)==1: block(d,n,v,f,L,width,rows[a:b],vals[a:b],ids[a:b],hr,name); break
            K=[x for x in range(a,b) if any(str(y).strip() for y in rows[x][p:q])]; block(d,n,v,f,L,q,[rows[x][p:q] for x in K],[vals[x][p:q] for x in K],[ids[x] for x in K],hr,name+f' [{L(p+1)}-{L(q)}]',p)
    for (r,c),g in sorted(f._cells.items()):
        if getattr(g,'comment',None) and g.comment.text: d.span(n,'note',g.comment.text,dict(sheet=v.title,cell=g.coordinate,comment=True))
def block(d,n,v,f,L,width,rows,vals,ids,hr,name,left=0):
        h=0
        while h<len(rows)-1 and sum(1 for x in rows[h] if x)<2: d.span(n,'heading',next((x for x in rows[h] if x),''),dict(sheet=v.title,range=f'{L(left+1)}{ids[h]}')); h+=1
        at={r:i-h for i,r in enumerate(ids)}; J=[(at[m.min_row],m.min_col-1-left,sum(1 for r in range(m.min_row,min(m.max_row,ids[-1])+1) if r in at)) for m in f.merged_cells.ranges if m.max_row>m.min_row and at.get(m.min_row,-1)>0 and left<m.min_col<=width]
        table(d,n,name,rows[h:],lambda r,c: dict(sheet=v.title,range=f'{L(left+1)}{ids[h+r]}:{L(width)}{ids[h+r]}'),values=fill(vals[h:],J),full=fill(rows[h:],J),row_ids=ids[h:],hidden=hr)

def xls(path,d):
    import xlrd
    try: b=xlrd.open_workbook(path,formatting_info=True)
    except Exception: b=xlrd.open_workbook(path); d.flag('hidden_rows_unknown') # very old files
    d.d['expected_units']=b.nsheets; d.flag('xls_values_only')
    def cell(c):
        if c.ctype==xlrd.XL_CELL_NUMBER: return num(c.value) or '',c.value
        if c.ctype==xlrd.XL_CELL_DATE:
            try: t=xlrd.xldate_as_datetime(c.value,b.datemode); s=t.time().isoformat() if c.value<1 else t.date().isoformat() if t.time()==D.time(0) else t.isoformat(' ')
            except Exception: s=num(c.value) or ''
            return s,s
        s=str(bool(c.value)) if c.ctype==xlrd.XL_CELL_BOOLEAN else xlrd.error_text_from_code.get(c.value,'#ERROR') if c.ctype==xlrd.XL_CELL_ERROR else str(c.value); return s,s
    for n,s in enumerate(b.sheets(),1):
        u=d.unit(n,'sheet',s.name,hidden=s.visibility!=0); R=[[cell(c) for c in s.row(r)] for r in range(s.nrows)]; rows=[[x for x,_ in r] for r in R]
        if s.visibility: d.flag('hidden_sheet')
        w=max(map(len,rows),default=0); pad=lambda Q: [r+['']*(w-len(r)) for r in Q]; ids=[i for i,r in enumerate(rows) if any(r)]; rows=[rows[i] for i in ids]; vals=[[y for _,y in R[i]] for i in ids]; rows,vals=pad(rows),pad(vals)
        hid=[i+1 for i,x in s.rowinfo_map.items() if x.hidden]
        for i in ids if b.formatting_info else ():
            for k,c in enumerate(s.row(i)):
                if c.value!='' and b.font_list[b.xf_list[c.xf_index].font_index].struck_out: r=ids.index(i) if len(ids)<2000 else i-ids[0]; rows[r][k]=vals[r][k]=struck(rows[r][k]); d.flag('crossed_out_text')
        if hid: u['hidden_rows']=hid; d.flag('hidden_rows')
        if rows:
            for k,(p,q) in enumerate(parts(rows,{i for i in range(1,len(ids)) if ids[i]>ids[i-1]+1})):
                S=sides(rows[p:q])
                if len(S)>1:
                    from openpyxl.utils import get_column_letter as L
                    for a,b in S: K=[x for x in range(p,q) if any(str(y).strip() for y in rows[x][a:b])]; table(d,n,s.name+(f' ({k+1})' if k else '')+f' [{L(a+1)}-{L(b)}]',[rows[x][a:b] for x in K],lambda r,c,K=K,a=a,b=b: dict(sheet=s.name,range=f'{L(a+1)}{ids[K[r]]+1}:{L(b)}{ids[K[r]]+1}'),values=[vals[x][a:b] for x in K],row_ids=[ids[x]+1 for x in K],hidden=hid)
                    continue
                while p<q-1 and sum(1 for x in rows[p] if x)<2: d.span(n,'heading',next((x for x in rows[p] if x),''),dict(sheet=s.name,range=f'{ids[p]+1}:{ids[p]+1}')); p+=1
                table(d,n,s.name+(f' ({k+1})' if k else ''),rows[p:q],lambda r,c,p=p: dict(sheet=s.name,range=f'{ids[p+r]+1}:{ids[p+r]+1}'),values=vals[p:q],row_ids=[i+1 for i in ids[p:q]],hidden=hid)
        else: u['status']='blank'

def decode(path):
    b=open(path,'rb').read()
    for e in('utf-8-sig','utf-16') if b[:2] in(b'\xff\xfe',b'\xfe\xff') else ('utf-8-sig',):
        try: return b.decode(e).replace('\0',''),e
        except UnicodeDecodeError: pass
    from charset_normalizer import from_bytes
    try: return b.decode('cp1252'),'cp1252'
    except UnicodeDecodeError: m=from_bytes(b).best(); return str(m),m.encoding

def csv_(path,d):
    t,enc=decode(path); d.d['encoding']=enc; head=[l for l in t.split('\n',50)[:50] if l.strip()]; first=head[0] if head else ''
    def steady(x): n=[l.count(x) for l in head if x in l]; m=max(set(n),key=n.count) if n else 0; return n.count(m),first.count(x) # the sign that stands equally often in most lines, also when a title comes first
    dl=max(',;\t|',key=steady); rd=csv.reader(io.StringIO(t,newline=''),delimiter=dl); d.d['delimiter']=dl; rows=[]; line=[]; a=1; gaps=set()
    for r in rd:
        if any(x.strip() for x in r): rows.append(r); line.append(a)
        elif rows: gaps.add(len(rows))
        a=rd.line_num+1
    if '"' in t: # a quotation mark that is not closed, or closed by one that belongs to another row: the rows between them stand in one cell
        w=max(map(len,rows),default=0); full=lambda x: w>1 and '\n' in x and (lambda L: (w>2 or len(L)>1) and all(l.count(dl)==w-1 for l in L))(x.strip().split('\n')[1:])
        try: collections.deque(csv.reader(io.StringIO(t,newline=''),delimiter=dl,strict=True),0)
        except csv.Error: d.review('unclosed_quote')
        else:
            if any(full(x) for r in rows for x in r): d.review('unclosed_quote')
    if not rows: d.d['expected_units']=0; d.unit(1,'records',os.path.basename(path),records=0); return
    P=parts([(r+['']*max(map(len,rows)))[:max(map(len,rows))] for r in rows],gaps-{len(rows)}) if gaps and len(rows)<=20000 else [(0,len(rows))]; d.d['expected_units']=len(rows)-1; u=d.unit(1,'records',os.path.basename(path),records=len(rows)-1)
    if enc not in('utf-8-sig','utf-16'): d.flag('encoding_guessed')
    for k,(a,b) in enumerate(P): records(d,rows[a:b],line[a:b],a,'csv'+(f' ({k+1})' if k else ''))
def records(d,rows,line,o,name):
    w=max(map(len,rows)); h=0
    while w>1 and h<len(rows)-1 and sum(1 for x in rows[h] if x.strip())==1 and not any(num(x) is not None for x in rows[h]): d.span(1,'heading',next(x for x in rows[h] if x.strip()),dict(record=o+h,line=line[h])); h+=1 # titles above the table
    rows=rows[h:]; w=max(map(len,rows)); bad=[i for i,r in enumerate(rows) if len(r)!=w]
    if bad and 'uneven_rows' not in d.d['reasons']: d.review('uneven_rows')
    table(d,1,name,[(r+['']*w)[:w] for r in rows],lambda r,c: dict(record=o+h+r,line=line[h+r]))

MC='{http://schemas.openxmlformats.org/markup-compatibility/2006}'; RI='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'; M='{http://schemas.openxmlformats.org/officeDocument/2006/math}'; BOX=W+'txbxContent'; GONE={W+'del',W+'moveFrom',MC+'Fallback'}
def inside(e,top,tags):
    """Does e stand inside one of these, below top?"""
    for a in e.iterancestors():
        if a is top: return False
        if a.tag in tags: return True
    return False
SIGN={'F0B0':'°','F0B1':'±','F0A3':'≤','F0B3':'≥','F0B4':'×','F0B9':'≠','F0BB':'≈','F0A5':'∞','F06D':'μ','F057':'Ω','F044':'Δ','F061':'α','F062':'β','F067':'γ','F070':'π','F053':'Σ','F0D6':'√','F0B7':'•','F0A7':'•','F0D8':'•','F0E0':'→','F0AE':'→','F0FE':'☑','F0A8':'☐','F06F':'☐','F0FC':'✓','F0FB':'✗'} # signs from the fonts Symbol and Wingdings
def docx_(path,d):
    O=Office(path,d); z=O.z; r=xml(z.read('word/document.xml')); body=r.find(W+'body'); d.d['expected_units']=1; d.unit(1,'document'); leg=tot=0; R=rels(z,'word/document.xml'); no={'p':0,'t':0}
    styles={s.get(W+'styleId'):(s.find(W+'name').get(W+'val') if s.find(W+'name') is not None else '') for s in xml(z.read('word/styles.xml')).iter(W+'style')} if 'word/styles.xml' in z.namelist() else {}
    veil=[False,False]
    def txt(p):
        o=''; veil[0]=False
        for e in p.iter(W+'t',W+'tab',W+'br',W+'cr',W+'noBreakHyphen',M+'t',W+'sym'):
            if inside(e,p,GONE|{BOX}): continue
            if e.tag==W+'sym':
                s=SIGN.get((e.get(W+'char') or '').upper()); o+=s or ''; s or d.flag('sign_not_read'); continue
            x='-' if e.tag==W+'noBreakHyphen' else (e.text or '') if e.tag in(W+'t',M+'t') else ' '; k=e.getparent().find(W+'rPr') if e.tag==W+'t' else None
            if k is not None:
                on=lambda *T: any(k.find(W+q) is not None and k.find(W+q).get(W+'val') not in('0','false','off') for q in T); a=k.find(W+'vertAlign'); a=a.get(W+'val') if a is not None else ''
                if a in('superscript','subscript'): x=raised(x,UP if a=='superscript' else DOWN)
                if on('strike','dstrike'): x=struck(x); d.flag('crossed_out_text')
                if on('vanish') and x.strip(): veil[:]=True,True; d.flag('hidden_text')
            o+=x
        return o.replace('~~~~','')
    if r.find('.//'+W+'del') is not None or r.find('.//'+W+'ins') is not None: d.flag('tracked_changes_final_view')
    notes={}
    for kind,tag in(('footnotes','footnote'),('endnotes','endnote'),('comments','comment')):
        n=f'word/{kind}.xml'
        if n in z.namelist():
            t=xml(z.read(n)); P={p:i for i,p in enumerate(t.iter(W+'p'),1)}
            for x in t.iter(W+tag): notes[tag,x.get(W+'id')]=[(txt(p),dict(part=n,paragraph=P[p])) for p in x.iter(W+'p')]
    REF={W+'footnoteReference':'footnote',W+'endnoteReference':'endnote',W+'commentReference':'comment'}
    def hangs(e):
        """What hangs on a paragraph or table: text boxes, notes, comments, charts and pictures. It follows directly behind."""
        for x in e.iter(*REF,BOX,C+'chart',A+'blip','{*}relIds','{*}imagedata'):
            if inside(x,e,GONE-({MC+'Fallback'} if x.tag.endswith('}imagedata') else set())): continue
            if x.tag in REF:
                for t,l in notes.pop((REF[x.tag],x.get(W+'id')),[]): d.span(1,'note',t,l,att=True)
            elif x.tag==BOX:
                for i,p in enumerate(x.iter(W+'p')): d.span(1,'text',txt(p),{'box_at_paragraph':no['p'],'line':i+1},att=True)
            else:
                t=R.get(x.get(RI+'id') or x.get(RI+'embed') or x.get(RI+'dm'))
                if t in O.names: O.put(t,1,att=True)
    def kids(e,want):
        """Rows, cells and paragraphs, also inside form fields and accepted changes."""
        for x in e:
            if x.tag in want: yield x
            elif x.tag==W+'sdt':
                if x.find(W+'sdtContent') is not None: yield from kids(x.find(W+'sdtContent'),want)
            elif x.tag in(W+'customXml',W+'ins',W+'moveTo',W+'smartTag'): yield from kids(x,want)
    direct={p:i for i,p in enumerate(body.findall(W+'p'),1)}; tables={t:i for i,t in enumerate(body.findall(W+'tbl'),1)}
    for e in kids(body,(W+'p',W+'tbl',W+'altChunk')):
        if e.tag==W+'altChunk': d.flag('embedded_document_not_read')
        elif e.tag==W+'p':
            no['p']=direct.get(e,no['p']); t=txt(e); tot+=len(t); st=e.find(f'{W}pPr/{W}pStyle'); sn=styles.get(st.get(W+'val'),'') if st is not None else ''
            if any(LEGACY.match(f.get(W+'ascii') or '') for f in e.iter(W+'rFonts')): leg+=len(t)
            m=re.match(r'(?:heading|title)\s*(\d?)',sn,re.I); d.span(1,'heading' if m else 'text',t,dict(paragraph=no['p'],**({} if e in direct else {'form_field':True})),**({'level':int(m[1] or 1)} if m else {}),**({'hidden':True} if veil[0] else {})); hangs(e)
        else:
            no['t']=tables.get(e,no['t']); rows=[]; J=[]; open_={}; dark=set()
            for y,tr in enumerate(kids(e,(W+'tr',))):
                veil[1]=False; g=tr.find(f'{W}trPr/{W}gridBefore'); row=['']*int(g.get(W+'val') if g is not None else 0)
                for c in kids(tr,(W+'tc',)):
                    pr=c.find(W+'tcPr'); q=lambda t: pr.find(W+t) if pr is not None else None; k=len(row); m=q('vMerge'); w=int(q('gridSpan').get(W+'val')) if q('gridSpan') is not None else 1
                    if m is None: open_.pop(k,None)
                    elif m.get(W+'val')=='restart': open_[k]=len(J); J.append([y,k,1])
                    elif k in open_: J[open_[k]][2]=y-J[open_[k]][0]+1
                    row+=[' '.join(txt(p) for p in c.iter(W+'p') if not inside(p,c,GONE|{BOX}))]+['']*(max(1,min(w,64))-1) # a cell over several columns stands in the first of them
                rows.append(row); veil[1] and dark.add(len(rows))
            w=max(map(len,rows),default=0); rows=[x+['']*(w-len(x)) for x in rows]
            if w: table(d,1,f"table{no['t']}",rows,lambda q,c,ti=no['t'],f=e not in tables: dict(table=ti,row=q+1,**({'form_field':True} if f else {})),full=fill(rows,J),row_ids=[*range(1,len(rows)+1)],hidden=dark)
            hangs(e)
    for x in notes.values():
        for t,l in x: d.span(1,'note',t,l,loose=True)
    seen=set()
    for n in sorted(x for x in R.values() if re.search(r'word/(header|footer)\d*\.xml$',x) and x in O.names):
        for i,p in enumerate(xml(z.read(n)).iter(W+'p'),1):
            t=txt(p)
            if len(t.strip())>3 and t.strip() not in seen: seen.add(t.strip()); d.span(1,'note',t,dict(part=n,paragraph=i),loose=True)
    O.rest(1)
    if leg>0.2*max(1,tot): d.review('legacy_font')

def pptx_(path,d):
    import pptx
    pr=pptx.Presentation(path); S=list(pr.slides); d.d['expected_units']=len(S); O=Office(path,d)
    for n,s in enumerate(S,1):
        hid=s._element.get('show')=='0'; u=d.unit(n,'slide',hidden=hid); at=len(d.d['spans'])
        if hid: d.flag('hidden_slide')
        def words(p):
            t=p.text.replace('\v',' ')
            if not any(r.get('baseline') or r.get('strike','noStrike')!='noStrike' for r in p._p.iter(A+'rPr')): return t
            o=''
            for e in p._p.iterchildren(A+'r',A+'br',A+'fld'):
                x=e.findtext(A+'t') or '' if e.tag!=A+'br' else ' '; r=e.find(A+'rPr')
                if r is not None:
                    b=int(r.get('baseline') or 0); x=raised(x,UP if b>0 else DOWN) if b else x
                    if r.get('strike','noStrike')!='noStrike': x=struck(x)
                o+=x
            return o.replace('~~~~','')
        def walk(shapes):
            for sh in shapes:
                if sh.shape_type==6: walk(sh.shapes); continue
                if sh.has_text_frame:
                    k='heading' if sh.is_placeholder and sh.placeholder_format.type in(1,3) else 'text'
                    for i,p in enumerate(sh.text_frame.paragraphs,1): d.span(n,k,words(p),dict(slide=n,shape=sh.shape_id,paragraph=i))
                if getattr(sh,'has_table',False) and sh.has_table:
                    rows=[[' '.join(words(p) for p in c.text_frame.paragraphs) for c in r.cells] for r in sh.table.rows]; J=[(y,x,c.span_height) for y,r in enumerate(sh.table.rows) for x,c in enumerate(r.cells) if c.is_merge_origin and c.span_height>1]
                    table(d,n,f's{n}',rows,lambda r,c,sh=sh: dict(slide=n,shape=sh.shape_id,row=r+1),full=fill(rows,J))
        walk(s.shapes)
        for p in O.under(str(s.part.partname).lstrip('/')): O.put(p,n,dict(slide=n))
        if s.has_notes_slide and s.notes_slide.notes_text_frame is not None:
            for i,p in enumerate(s.notes_slide.notes_text_frame.paragraphs,1): d.span(n,'note',words(p),dict(slide=n,notes=True,paragraph=i))
        if len(d.d['spans'])==at: u['status']='blank'
    if any('/comments/' in n or n.startswith('ppt/comments') for n in O.names): d.flag('comments_not_read')
    O.rest(len(S) or 1)

def html(path,d):
    from bs4 import BeautifulSoup, NavigableString
    from bs4.element import PreformattedString
    t,enc=decode(path); s=BeautifulSoup(t,'lxml'); d.d['expected_units']=1; d.unit(1,'document'); no={}; count={}
    for e in s.find_all(True): count[e.name]=count.get(e.name,0)+1; no[id(e)]=count[e.name] # a place is: the third p of the file
    for e in s.find_all(['sup','sub']):
        if e.string and raised(e.string)!=e.string: e.string=raised(e.string,UP if e.name=='sup' else DOWN)
    for e in s.find_all(['s','strike','del']):
        if e.get_text(strip=True) and not e.find(['p','div','table','li']): e.insert(0,'~~'); e.append('~~')
    HIDE=re.compile(r'display\s*:\s*none|visibility\s*:\s*hidden',re.I); SKIP={'script','style','noscript','template','head','select','svg'}
    BLOCK={'html','body','address','article','aside','blockquote','center','dd','details','div','dl','dt','fieldset','figcaption','figure','footer','form','h1','h2','h3','h4','h5','h6','header','hr','legend','li','main','nav','ol','option','p','pre','section','summary','ul','caption','table','tbody','thead','tfoot','tr','td','th'}
    hidden=lambda e: HIDE.search(e.get('style') or '') or e.has_attr('hidden')
    buf=[]
    def flush(e):
        t=' '.join(''.join(buf).split()); buf.clear()
        if t: h=e.name in('h1','h2','h3','h4','h5','h6'); d.span(1,'heading' if h else 'text',t,dict(element=no[id(e)],tag=e.name),**({'level':int(e.name[1])} if h else {}))
    def grid(e):
        """A table as it is seen: wide and tall cells keep the others in their columns."""
        T=[r for r in e.find_all('tr') if r.find_parent('table') is e]; out=[]; J=[]; busy={}
        for y,r in enumerate(T):
            row={}; x=0
            for c in r.find_all(['td','th'],recursive=False):
                while busy.get(x,0)>y: x+=1
                g=lambda a: max(1,min(1000,int(re.match(r'\s*(\d+)',c.get(a) or '1')[1]))) if re.match(r'\s*\d+',c.get(a) or '1') else 1; w=min(g('colspan'),100); h=len(T)-y if (c.get('rowspan') or '').strip()=='0' else g('rowspan')
                row[x]='' if hidden(c) else ' '.join(c.get_text(' ',strip=True).split())
                if h>1: J.append((y,x,h))
                for k in range(x,x+w): busy[k]=y+h
                x+=w
            out.append(row)
        w=max((max(r)+1 for r in out if r),default=0); out=[[r.get(k,'') for k in range(max(w,max(busy,default=-1)+1))] for r in out]; return out,J
    def walk(e):
        for c in list(e.children):
            if isinstance(c,NavigableString):
                if not isinstance(c,PreformattedString): buf.append(str(c))
            elif c.name in SKIP: continue
            elif hidden(c): d.flag('hidden_text'); d.d['hidden_dropped']=d.d.get('hidden_dropped',0)+1
            elif c.name=='br': buf.append(' ')
            elif c.name=='img': buf.append(' '+c['alt']+' ') if (c.get('alt') or '').strip() else None
            elif c.name=='table' and not c.find('table'):
                flush(e)
                for q in c.find_all('caption'): walk(q); flush(q)
                rows,J=grid(c); k=[i for i,r in enumerate(rows) if any(r)]
                if k: at={o:i for i,o in enumerate(k)}; Q=[rows[i] for i in k]; table(d,1,f"table{no[id(c)]}",Q,lambda r,_,c=c,k=k: dict(element=no[id(c)],tag='table',row=k[r]+1),full=fill(Q,[(at[y],x,sum(1 for i in range(y,y+h) if i in at)) for y,x,h in J if y in at]))
            elif c.name in BLOCK: flush(e); walk(c); flush(c)
            else: walk(c)
    walk(s)
    if s.html: flush(s.html)

def md(path,d):
    t,_=decode(path); d.d['expected_units']=1; d.unit(1,'document'); L=t.split('\n'); i=0
    while i<len(L):
        l=L[i]
        if re.match(r'\s*\|.*\|\s*$',l) and i+1<len(L) and re.match(r'\s*\|[\s:|-]+\|\s*$',L[i+1]):
            j=i; rows=[]; 
            while j<len(L) and re.match(r'\s*\|.*\|\s*$',L[j]): rows.append([c.strip().replace('\\|','|') for c in re.split(r'(?<!\\)\|',L[j].strip()[1:-1])]); j+=1
            w=max(map(len,rows)); rows=[r+['']*(w-len(r)) for r in rows]; st=i+1; table(d,1,f'line{st}',[rows[0]]+rows[2:],lambda r,c,st=st: dict(line=st+(r+1 if r else 0))); i=j; continue
        m=re.match(r'(#{1,6})\s+(.*)',l)
        if m: d.span(1,'heading',m[2].strip(),dict(line=i+1),level=len(m[1]))
        elif l.strip():
            j=i; 
            while j+1<len(L) and L[j+1].strip() and not re.match(r'\s*([#|>-]|\d+\.)',L[j+1]) : j+=1
            d.span(1,'text',re.sub(r'^\s*[-*+]\s+','','\n'.join(L[i:j+1])),dict(line=i+1,end=j+1)); i=j
        i+=1
def json_(path,d):
    t,_=decode(path); d.d['expected_units']=1; d.unit(1,'document')
    class Pairs(list): pass
    def pairs(L):
        if len({k for k,_ in L})==len(L): return dict(L)
        d.flag('repeated_name'); return Pairs(L) # one name twice: both values are kept
    try: o=json.loads(t,parse_float=str,parse_int=str,object_pairs_hook=pairs)
    except ValueError: raise Bad('corrupt')
    def w(o,p):
        if isinstance(o,(dict,Pairs)):
            for k,v in o.items() if isinstance(o,dict) else o: w(v,p+'/'+k.replace('~','~0').replace('/','~1'))
        elif isinstance(o,list):
            for i,v in enumerate(o): w(v,f'{p}/{i}')
        else: d.span(1,'field','null' if o is None else str(o),dict(pointer=p or '/'),labelled=f"{' '.join(x for x in p.split('/') if x)}: {o}")
    w(o,'')
def image(path,d):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS=80_000_000
    try: im=Image.open(path); im.load()
    except Exception: raise Bad('corrupt')
    d.d['expected_units']=1; u=d.unit(1,'image',size=list(im.size),route='ocr'); ls=ocr(im.convert('L'))
    for p_ in paragraphs(ls): d.span(1,'text',p_['t'],dict(image=1,bbox=[min(x[0] for x in p_['boxes']),min(x[1] for x in p_['boxes']),max(x[2] for x in p_['boxes']),max(x[3] for x in p_['boxes'])]),'ocr',conf=round(sum(p_['confs'])/len(p_['confs']),1))
    ocr_quality(d,u,ls)
    picture(d,1,im,dict(image=1),big=True)

F=dict(pdf=pdf,xlsx=xlsx,xls=xls,csv=csv_,docx=docx_,pptx=pptx_,html=html,md=md,txt=md,json=json_,image=image)
def extract(path,name=None,part=None):
    d=read(path,name,part); return finish(d) if not part else d
def ordered(d):
    """Pieces stand in the order of the pages, sheets and slides, whatever order they were found in."""
    X=d['spans']; I=sorted(range(len(X)),key=lambda i:X[i]['u'])
    if I==list(range(len(X))): return
    new={o:n for n,o in enumerate(I)}; d['spans']=[X[i] for i in I]
    for r in [r for t in d['tables'] for r in t['rows']]+d['pictures']: r['span']=new[r['span']]
def clean(o):
    """Without values that JSON does not know, such as infinity from a broken page size."""
    if isinstance(o,float): return o if math.isfinite(o) else 0
    if isinstance(o,dict): return {k:clean(v) for k,v in o.items()}
    return [clean(x) for x in o] if isinstance(o,(list,tuple)) else o
def finish(d):
    if d['state']=='failed': return d
    join_tables(d)
    if len(d['units'])!=d['expected_units'] and d['format']!='csv': d['state']='needs_review'; d['reasons'].append('unit_count_mismatch')
    if any(s['k'] in('row','table_header') and len(s.get('labelled') or s['t'])>60000 or len(str(s['loc'].get('pointer','')))>4000 for s in d['spans']): d['state']='needs_review'; d['reasons'].append('row_too_long')
    if d['state']=='ready' and not d['spans']: d['state']='needs_review'; d['reasons'].append('no_text')
    return d
def merge(P):
    """Join the parts of one long file, in order."""
    o=P[0]
    for p in P[1:]:
        if p['state']=='failed' or o['state']=='failed': o['reasons']=(o if o['state']=='failed' else p)['reasons']; o['state']='failed'; break
        a,t=len(o['spans']),len(o['tables'])
        for s in p['spans']:
            if 'table' in s: s['table']+=t
        for x in p['pictures']: x['span']+=a
        for x in p['tables']:
            x['id']+=t
            for r in x['rows']: r['span']+=a
        for k in('spans','tables','units','charts','reasons','pictures'): o[k]+=p[k]
        o['flags']+=[f for f in p['flags'] if f not in o['flags']]; o['expected_units']+=p['expected_units']
        if p['state']=='needs_review': o['state']='needs_review'
    if o['state']=='failed': o.update(spans=[],tables=[],units=[],charts=[],pictures=[])
    return finish(o)
def read(path,name=None,part=None):
    name=name or os.path.basename(path); d=Doc('?')
    try:
        k=sniff(path,name); d.d['format']=k; F[k](path,d,part) if k=='pdf' else F[k](path,d)
        if len(d.d['spans'])>MAX_ROWS: d=Doc(k); raise Bad('too_many_rows')
        ordered(d.d)
    except Bad as e: d.d['state']='failed'; d.d['reasons']=[str(e)]
    except MemoryError: d.d['state']='failed'; d.d['reasons']=['memory_limit']
    except Exception as e: d.d['state']='failed'; d.d['reasons']=['parser_error:'+type(e).__name__]; d.d['detail']=str(e)[:200]
    return d.d

if __name__=='__main__': json.dump(extract(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else None),sys.stdout,ensure_ascii=False,default=str)
