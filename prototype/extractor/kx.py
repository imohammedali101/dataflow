"""THROWAWAY PROTOTYPE. One canonical representation for every format, with exact text and source locations.

extract(path) -> {format, state, reasons, flags, expected_units, units, spans, tables, charts}
  state   ready | needs_review | failed
  span    {u: unit number, k: kind, t: exact text, loc: locator, src: native|ocr|chart_xml, conf?}
Every page, sheet, slide or record that was expected is listed in units with a status, so nothing is dropped silently.
"""
import csv, io, json, os, re, subprocess, sys, tempfile, unicodedata, zipfile, datetime as D
from decimal import Decimal
from lxml import etree
REV='kx-3'
MAX_EXPANDED=200<<20; MAX_RATIO=200; MAX_FILE=200<<20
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
    elif b'\0' in h or h[:2]==b'MZ': kind='binary'
    else: kind='text'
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

class Doc:
    def __init__(s,fmt): s.d=dict(format=fmt,rev=REV,state='ready',reasons=[],flags=[],units=[],spans=[],tables=[],charts=[])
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

BEST='/store/tessbest' # the slower, more accurate Tesseract models
def reading_order(L):
    """Tesseract sometimes returns correct lines in the wrong order. On a single-column page, use top to bottom."""
    S=sorted(L,key=lambda l:(l['b'][1]+l['b'][3])/2); beside=0
    for a,b in zip(S,S[1:]):
        if min(a['b'][3],b['b'][3])-max(a['b'][1],b['b'][1])>.5*min(a['b'][3]-a['b'][1],b['b'][3]-b['b'][1]): beside+=1
    return S if beside<=.1*len(S) else L
def ocr(img,lang='ben+eng',best=True):
    """Tesseract lines with boxes in image pixels and mean word confidence."""
    with tempfile.NamedTemporaryFile(suffix='.png',delete=False) as f: img.save(f.name)
    try: o=subprocess.run(['tesseract',f.name,'-','-l',lang,'--psm','3',*(['--tessdata-dir',BEST] if best and os.path.isdir(BEST) else []),'-c','tessedit_create_tsv=1'],capture_output=True,timeout=180,env={**os.environ,'OMP_THREAD_LIMIT':os.environ.get('OCR_THREADS','2')}).stdout.decode('utf8','replace')
    finally: os.unlink(f.name)
    L={}
    for r in csv.DictReader(io.StringIO(o),delimiter='\t',quoting=csv.QUOTE_NONE):
        if r['level']!='5' or not (r['text'] or '').strip(): continue
        k=(int(r['block_num']),int(r['par_num']),int(r['line_num'])); x,y,w,h=(int(r[c]) for c in('left','top','width','height'))
        e=L.setdefault(k,dict(t=[],c=[],b=[x,y,x+w,y+h])); e['t'].append(r['text']); e['c'].append(float(r['conf'])); b=e['b']; e['b']=[min(b[0],x),min(b[1],y),max(b[2],x+w),max(b[3],y+h)]
    return reading_order([dict(t=' '.join(e['t']),conf=round(sum(e['c'])/len(e['c']),1),b=e['b'],par=k[:2]) for k,e in L.items()])

def paragraphs(lines):
    """Join OCR lines of one paragraph; keep every line box."""
    out=[]
    for l in lines:
        if out and out[-1]['par']==l['par']: o=out[-1]; o['t']+=' '+l['t']; o['boxes'].append(l['b']); o['confs'].append(l['conf'])
        else: out.append(dict(t=l['t'],par=l['par'],boxes=[l['b']],confs=[l['conf']]))
    return out

def pdf(path,d):
    import pypdfium2 as P, pdfplumber
    try: doc=P.PdfDocument(path)
    except P.PdfiumError as e: raise Bad('encrypted' if 'assword' in str(e) else 'corrupt')
    d.d['expected_units']=len(doc)
    if len(doc)==0: raise Bad('corrupt')
    if len(doc)>3000: raise Bad('too_many_pages')
    pl=pdfplumber.open(path)
    for n in range(1,len(doc)+1):
        pg=doc[n-1]; w,h=pg.get_size(); tp=pg.get_textpage(); full=tp.get_text_range().replace('\r\n','\n'); u=d.unit(n,'page',size=[round(w,1),round(h,1)])
        fonts={c.get('fontname','').split('+')[-1] for c in pl.pages[n-1].chars}; q=text_quality(full)
        if any(LEGACY.match(f) for f in fonts): q='legacy_font'
        if q=='ok':
            u['route']='text_layer'; skip=[]
            for ti,tb in enumerate(pl.pages[n-1].find_tables()):
                rows=[[(c or '').strip() for c in r] for r in tb.extract()]
                if len(rows)>1 and len(rows[0])>1: skip.append(tb.bbox); table(d,n,f'p{n}t{ti+1}',rows,lambda r,c,tb=tb: dict(page=n,bbox=[round(x,1) for x in (tb.rows[r].bbox)]),first_header=True)
            bl,cov=pdf_lines(pl.pages[n-1],tp,h,skip); u['text_coverage']=round(cov,3)
            for t,b in bl: d.span(n,'heading' if b[4] else 'text',t,dict(page=n,bbox=b[:4]))
            if cov<.98: d.review(f'unit_{n}_text_lost')
        elif q=='little_text' and not pl.pages[n-1].images and not full.strip(): u['status']='blank'; u['route']='none'
        else:
            u['route']='ocr'; u['why']=q; s=200/72; im=pg.render(scale=s,grayscale=True).to_pil(); ls=ocr(im)
            for p_ in paragraphs(ls): 
                b=[min(x[0] for x in p_['boxes'])/s,min(x[1] for x in p_['boxes'])/s,max(x[2] for x in p_['boxes'])/s,max(x[3] for x in p_['boxes'])/s]
                d.span(n,'text',p_['t'],dict(page=n,bbox=[round(x,1) for x in b]),'ocr',conf=round(sum(p_['confs'])/len(p_['confs']),1))
            ocr_quality(d,u,ls)
def ocr_quality(d,u,ls):
    c=[l['conf'] for l in ls]; m=sum(c)/len(c) if c else 0; u['ocr_conf']=round(m,1); d.flag('ocr')
    if not c: u['status']='no_text'; d.review(f"unit_{u['n']}_ocr_empty")
    elif m<65: u['status']='low_confidence'; d.review(f"unit_{u['n']}_ocr_low_confidence")

def pdf_lines(plp,tp,h,skip):
    """Paragraph blocks in content order, built from pdfium characters. Returns blocks and the share of page characters they hold."""
    from pypdfium2 import raw as R
    chars=[]; seg=[]
    for i in range(tp.count_chars()):
        ch=chr(R.FPDFText_GetUnicode(tp.raw,i)); 
        if ch in '\r\n': chars.append(None); continue
        chars.append((ch,)+tuple(tp.get_charbox(i,loose=True)))
    cur=None; total=0; tabled=0
    for c in chars:
        if c is None: cur=None; continue
        ch,l,b,r,t=c; t,b=h-t,h-b; sp=ch.isspace(); total+=not sp
        if not sp and any(l>=s[0]-1 and r<=s[2]+1 and (t+b)/2>=s[1] and (t+b)/2<=s[3] for s in skip): tabled+=1; cur=None; continue
        if cur is None:
            if sp: continue
            cur=[ch,l,t,r,b]; seg.append(cur); continue
        if sp: cur[0]+=' '; continue
        H=max(cur[4]-cur[2],b-t,1)
        if l-cur[3]>2.5*H or l<cur[1]-H or abs((t+b)/2-(cur[2]+cur[4])/2)>.8*H: cur=[ch,l,t,r,b]; seg.append(cur); continue
        cur[0]+=ch; cur[1]=min(cur[1],l); cur[2]=min(cur[2],t); cur[3]=max(cur[3],r); cur[4]=max(cur[4],b)
    lines=[[re.sub(r' +',' ',q[0]).strip(),*q[1:]] for q in seg if q[0].strip()]
    hs=sorted(q[4]-q[2] for q in lines); med=hs[len(hs)//2] if hs else 0; out=[]
    for x,l,t,r,b in lines:
        head=(b-t)>med*1.18 and len(x)<140
        if out and not head and not out[-1][1][4] and abs(out[-1][1][0]-l)<8 and -med*.4<t-out[-1][2]<med*.6 and not re.search(r'[.।!?:]$',out[-1][0]): o=out[-1]; o[0]+=' '+x; o[1]=[min(o[1][0],l),o[1][1],max(o[1][2],r),b,False]; o[2]=b
        else: out.append([x,[l,t,r,b,head],b])
    kept=tabled+sum(1 for q in out for c in q[0] if not c.isspace())
    return [(x,[round(v,1) for v in b[:4]]+[b[4]]) for x,b,_ in out],(kept/total if total else 1)

def num(v):
    """Typed value from a displayed cell, or None. Never guesses a decimal comma."""
    if isinstance(v,bool): return None
    if isinstance(v,(int,float,Decimal)): return str(Decimal(repr(v)) if isinstance(v,float) else v)
    s=str(v).strip().translate(str.maketrans('০১২৩৪৫৬৭৮৯','0123456789'))
    return s.replace(',','') if re.fullmatch(r'[-+]?(\d{1,3}(,\d{2,3})*|\d+)(\.\d+)?',s) else None

def table(d,u,name,rows,loc,first_header=True,values=None,row_ids=None,hidden=()):
    hdr=[str(x) for x in rows[0]] if first_header else [f'col{i+1}' for i in range(len(rows[0]))]
    body=rows[1:] if first_header else rows; tid=len(d.d['tables'])
    if first_header: d.span(u,'table_header',' | '.join(hdr),loc(0,None),table=tid)
    T=dict(id=tid,unit=u,name=name,columns=hdr,rows=[])
    for i,r in enumerate(body):
        ri=i+(1 if first_header else 0); txt=' | '.join(str(x) for x in r)
        if not txt.replace('|','').strip(): continue
        sp=len(d.d['spans']); d.span(u,'row',txt,loc(ri,None),table=tid,row=row_ids[ri] if row_ids else ri+1,labelled='; '.join(f'{a}: {b}' for a,b in zip(hdr,r) if str(b).strip()),**({'hidden':True} if (row_ids and row_ids[ri] in hidden) else {}))
        T['rows'].append(dict(span=sp,cells=[dict(raw=str(x),num=num(x)) for x in (values[ri] if values else r)]))
    d.d['tables'].append(T)

def office_charts(path,d,unit_of):
    z=zipfile.ZipFile(path)
    for n in sorted(z.namelist()):
        if not re.search(r'/charts/chart\d*\.xml$',n): continue
        r=xml(z.read(n)); ti=''.join(r.xpath('.//c:chart/c:title//a:t/text()',namespaces={'c':C[1:-1],'a':A[1:-1]})) or None; S={}
        def pts(e): return [(int(p.get('idx')),p.findtext(C+'v')) for p in e.iter(C+'pt')] if e is not None else []
        for s in r.iter(C+'ser'):
            nm=''.join(v.text or '' for v in s.find(C+'tx').iter(C+'v')) if s.find(C+'tx') is not None else f'series{len(S)+1}'; cat=dict(pts(s.find(C+'cat'))); val=dict(pts(s.find(C+'val') if s.find(C+'val') is not None else s.find(C+'yVal')))
            S[nm]={cat.get(i,str(i+1)):v for i,v in val.items()}
        u=unit_of(z,n); d.d['charts'].append(dict(part=n,title=ti,series=S,unit=u))
        if not any(S.values()): d.flag('chart_without_data'); continue
        for nm,v in S.items(): d.span(u,'chart',f"{ti+': ' if ti else ''}{nm}: "+'; '.join(f'{a} = {b}' for a,b in v.items()),dict(part=n,series=nm),'chart_xml')

def xlsx(path,d):
    import openpyxl
    from openpyxl.utils import get_column_letter as L
    V=openpyxl.load_workbook(open(path,"rb"),data_only=True); F=openpyxl.load_workbook(open(path,"rb")); d.d['expected_units']=len(V.worksheets); names={}
    for n,(v,f) in enumerate(zip(V.worksheets,F.worksheets),1):
        names[v.title]=n; hid=v.sheet_state!='visible'; u=d.unit(n,'sheet',v.title,hidden=hid)
        if hid: d.flag('hidden_sheet')
        if f.merged_cells.ranges: u['merged']=[str(x) for x in f.merged_cells.ranges]
        hr=[i for i,x in v.row_dimensions.items() if x.hidden]; 
        if hr: u['hidden_rows']=hr; d.flag('hidden_rows')
        rows,vals,ids=[],[],[]; cells={}
        for vr,fr in zip(v.iter_rows(),f.iter_rows()):
            if all(c.value is None for c in fr): continue
            rr,vv=[],[]
            for c,g in zip(vr,fr):
                x=c.value; fm=g.value if isinstance(g.value,str) and g.value.startswith('=') else None
                if fm and x in(None,''): d.flag('formula_without_value'); u.setdefault('uncached',[]).append(c.coordinate); s='[not calculated]'
                elif x is None: s=''
                elif isinstance(x,D.datetime): s=x.date().isoformat() if x.time()==D.time(0) else x.isoformat(' ')
                else: s=str(x)
                if s: cells[c.coordinate]=[x.date().isoformat() if isinstance(x,D.datetime) and x.time()==D.time(0) else x,fm,g.number_format if g.number_format!='General' else None]
                rr.append(s); vv.append(x if isinstance(x,(int,float)) and not isinstance(x,bool) else s)
            rows.append(rr); vals.append(vv); ids.append(vr[0].row)
        u['cells']=cells
        if not rows: u['status']='blank'; continue
        h=0
        while h<len(rows)-1 and sum(1 for x in rows[h] if x)<2: d.span(n,'heading',next((x for x in rows[h] if x),''),dict(sheet=v.title,range=f'A{ids[h]}')); h+=1
        table(d,n,v.title,rows[h:],lambda r,c: dict(sheet=v.title,range=f'A{ids[h+r]}:{L(v.max_column)}{ids[h+r]}'),values=vals[h:],row_ids=ids[h:],hidden=hr)
    def uo(z,n):
        for nm,i in names.items(): 
            rel=f'xl/worksheets/_rels/sheet{i}.xml.rels'
            if rel in z.namelist() and b'drawing' in z.read(rel): return i
        return 1
    office_charts(path,d,uo)

def xls(path,d):
    import xlrd
    b=xlrd.open_workbook(path); d.d['expected_units']=b.nsheets; d.flag('xls_values_only')
    for n,s in enumerate(b.sheets(),1):
        d.unit(n,'sheet',s.name); rows=[[str(int(c)) if isinstance(c,float) and c==int(c) else str(c) for c in s.row_values(r)] for r in range(s.nrows)]
        if len(rows)>1: table(d,n,s.name,rows,lambda r,c: dict(sheet=s.name,range=f'{r+1}:{r+1}'))

def decode(path):
    b=open(path,'rb').read()
    for e in('utf-8-sig','utf-16') if b[:2] in(b'\xff\xfe',b'\xfe\xff') else ('utf-8-sig',):
        try: return b.decode(e),e
        except UnicodeDecodeError: pass
    from charset_normalizer import from_bytes
    try: return b.decode('cp1252'),'cp1252'
    except UnicodeDecodeError: m=from_bytes(b).best(); return str(m),m.encoding

def csv_(path,d):
    t,enc=decode(path); d.d['encoding']=enc; first=t.split('\n',1)[0]; dl=max(',;\t|',key=first.count); rows=list(csv.reader(io.StringIO(t,newline=''),delimiter=dl)); d.d['delimiter']=dl
    rows=[r for r in rows if r]; w=len(rows[0]); bad=[i for i,r in enumerate(rows) if len(r)!=w]; d.d['expected_units']=len(rows)-1; u=d.unit(1,'records',os.path.basename(path),records=len(rows)-1)
    if bad: d.review('uneven_rows')
    if enc not in('utf-8-sig','utf-16'): d.flag('encoding_guessed')
    table(d,1,'csv',[(r+['']*w)[:w] for r in rows],lambda r,c: dict(record=r))

def docx_(path,d):
    z=zipfile.ZipFile(path); r=xml(z.read('word/document.xml')); body=r.find(W+'body'); d.d['expected_units']=1; d.unit(1,'document'); pi=ti=0; leg=0; tot=0
    styles={s.get(W+'styleId'):(s.find(W+'name').get(W+'val') if s.find(W+'name') is not None else '') for s in xml(z.read('word/styles.xml')).iter(W+'style')} if 'word/styles.xml' in z.namelist() else {}
    def txt(p): 
        o=''
        for e in p.iter(W+'t',W+'tab',W+'br'):
            if any(a.tag==W+'del' for a in e.iterancestors()): continue
            o+=e.text or '' if e.tag==W+'t' else ' '
        return o
    if r.find('.//'+W+'del') is not None or r.find('.//'+W+'ins') is not None: d.flag('tracked_changes_final_view')
    for e in body:
        if e.tag==W+'p':
            pi+=1; t=txt(e); tot+=len(t); st=e.find(f'{W}pPr/{W}pStyle'); sn=styles.get(st.get(W+'val'),'') if st is not None else ''
            if any(LEGACY.match(f.get(W+'ascii') or '') for f in e.iter(W+'rFonts')): leg+=len(t)
            m=re.match(r'(?:heading|title)\s*(\d?)',sn,re.I); d.span(1,'heading' if m else 'text',t,dict(paragraph=pi),**({'level':int(m[1] or 1)} if m else {}))
        elif e.tag==W+'tbl':
            ti+=1; rows=[[' '.join(txt(p) for p in c.iter(W+'p')) for c in tr.findall(W+'tc')] for tr in e.findall(W+'tr')]; w=max(map(len,rows)); table(d,1,f'table{ti}',[x+['']*(w-len(x)) for x in rows],lambda q,c,ti=ti: dict(table=ti,row=q+1))
    for part in('word/footnotes.xml','word/endnotes.xml','word/comments.xml'):
        if part in z.namelist():
            for i,p in enumerate(xml(z.read(part)).iter(W+'p')): d.span(1,'note',txt(p),dict(part=part,paragraph=i+1))
    office_charts(path,d,lambda z,n:1)
    if leg>0.2*max(1,tot): d.review('legacy_font')
    if any(n.startswith('word/media/') for n in z.namelist()): d.flag('images_not_read')

def pptx_(path,d):
    import pptx
    pr=pptx.Presentation(path); S=list(pr.slides); d.d['expected_units']=len(S); part={}
    for n,s in enumerate(S,1):
        hid=s._element.get('show')=='0'; u=d.unit(n,'slide',hidden=hid); 
        if hid: d.flag('hidden_slide')
        def walk(shapes):
            for sh in shapes:
                if sh.shape_type==6: walk(sh.shapes); continue
                if sh.has_text_frame:
                    k='heading' if sh.is_placeholder and sh.placeholder_format.type in(1,3) else 'text'
                    for i,p in enumerate(sh.text_frame.paragraphs,1): d.span(n,k,''.join(r.text for r in p.runs),dict(slide=n,shape=sh.shape_id,paragraph=i))
                if getattr(sh,'has_table',False) and sh.has_table: table(d,n,f's{n}',[[c.text for c in r.cells] for r in sh.table.rows],lambda r,c,sh=sh: dict(slide=n,shape=sh.shape_id,row=r+1))
                if getattr(sh,'has_chart',False) and sh.has_chart: part[str(sh.chart.part.partname).lstrip('/')]=n
                if sh.shape_type==13: d.flag('images_not_read')
        walk(s.shapes)
        if s.has_notes_slide:
            for i,p in enumerate(s.notes_slide.notes_text_frame.paragraphs,1): d.span(n,'note',p.text,dict(slide=n,notes=True,paragraph=i))
    office_charts(path,d,lambda z,n: part.get(n,1))

def html(path,d):
    from bs4 import BeautifulSoup
    t,enc=decode(path); s=BeautifulSoup(t,'lxml'); d.d['expected_units']=1; d.unit(1,'document'); 
    for x in s(['script','style','noscript','template']): x.decompose()
    n=0
    for e in s.find_all(['h1','h2','h3','h4','h5','h6','p','li','pre','blockquote','table']):
        if e.name!='table' and e.find_parent('table') or e.find_parent(['li','blockquote']) : continue
        n+=1; hid=any(re.search(r'display\s*:\s*none|visibility\s*:\s*hidden',x.get('style') or '') or x.has_attr('hidden') for x in [e,*e.parents] if hasattr(x,'get') and x.name!='[document]')
        loc=dict(element=n,tag=e.name)
        if hid: d.flag('hidden_text'); d.d.setdefault('hidden_dropped',0); d.d['hidden_dropped']+=1; continue
        if e.name=='table':
            rows=[[c.get_text(' ',strip=True) for c in r.find_all(['td','th'])] for r in e.find_all('tr')]; rows=[r for r in rows if r]; w=max(map(len,rows),default=0)
            if len(rows)>1: table(d,1,f'table{n}',[r+['']*(w-len(r)) for r in rows],lambda r,c,n=n: dict(element=n,row=r+1))
        else: d.span(1,'heading' if e.name[0]=='h' else 'text',e.get_text(' ',strip=True),loc,**({'level':int(e.name[1])} if e.name[0]=='h' else {}))

def md(path,d):
    t,_=decode(path); d.d['expected_units']=1; d.unit(1,'document'); L=t.split('\n'); i=0
    while i<len(L):
        l=L[i]
        if re.match(r'\s*\|.*\|\s*$',l) and i+1<len(L) and re.match(r'\s*\|[\s:|-]+\|\s*$',L[i+1]):
            j=i; rows=[]; 
            while j<len(L) and re.match(r'\s*\|.*\|\s*$',L[j]): rows.append([c.strip() for c in L[j].strip().strip('|').split('|')]); j+=1
            st=i+1; table(d,1,f'line{st}',[rows[0]]+rows[2:],lambda r,c,st=st: dict(line=st+(r+1 if r else 0))); i=j; continue
        m=re.match(r'(#{1,6})\s+(.*)',l)
        if m: d.span(1,'heading',m[2].strip(),dict(line=i+1),level=len(m[1]))
        elif l.strip():
            j=i; 
            while j+1<len(L) and L[j+1].strip() and not re.match(r'\s*([#|>-]|\d+\.)',L[j+1]) : j+=1
            d.span(1,'text',re.sub(r'^\s*[-*+]\s+','','\n'.join(L[i:j+1])),dict(line=i+1,end=j+1)); i=j
        i+=1
def json_(path,d):
    t,_=decode(path); d.d['expected_units']=1; d.unit(1,'document')
    try: o=json.loads(t,parse_float=str,parse_int=str)
    except ValueError: raise Bad('corrupt')
    def w(o,p):
        if isinstance(o,dict):
            for k,v in o.items(): w(v,p+'/'+k.replace('~','~0').replace('/','~1'))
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

F=dict(pdf=pdf,xlsx=xlsx,xls=xls,csv=csv_,docx=docx_,pptx=pptx_,html=html,md=md,txt=md,json=json_,image=image)
def extract(path,name=None):
    name=name or os.path.basename(path); d=Doc('?')
    try:
        k=sniff(path,name); d.d['format']=k; F[k](path,d)
        if len(d.d['units'])!=d.d['expected_units'] and k!='csv': d.review('unit_count_mismatch')
        if d.d['state']=='ready' and not d.d['spans']: d.review('no_text')
    except Bad as e: d.d['state']='failed'; d.d['reasons']=[str(e)]
    except MemoryError: d.d['state']='failed'; d.d['reasons']=['memory_limit']
    except Exception as e: d.d['state']='failed'; d.d['reasons']=['parser_error:'+type(e).__name__]; d.d['detail']=str(e)[:200]
    return d.d

def safe(path,name=None,mem=1<<30,cpu=170,wall=200):
    """Run one file in its own process with memory, CPU and time limits. A parser crash cannot take the importer down."""
    # The child sets its own limits before it opens the file. A preexec_fn here froze the importer: fork inside a threaded program deadlocks with numpy's maths threads.
    try:
        r=subprocess.run([sys.executable,__file__,path,name or os.path.basename(path)],capture_output=True,timeout=wall,env={'KX_MEM':str(mem),'KX_CPU':str(cpu),'PATH':os.environ['PATH'],'PYTHONUTF8':'1','OCR_THREADS':os.environ.get('OCR_THREADS','2'),'HOME':'/tmp'})
        if r.returncode==0: return json.loads(r.stdout)
        why=f'parser_exit_{r.returncode}'
    except subprocess.TimeoutExpired: why='time_limit'
    return dict(format='?',rev=REV,state='failed',reasons=[why],flags=[],units=[],spans=[],tables=[],charts=[])
if __name__=='__main__':
    if 'KX_MEM' in os.environ:
        import resource
        for w,n in((resource.RLIMIT_AS,int(os.environ['KX_MEM'])),(resource.RLIMIT_CPU,int(os.environ['KX_CPU'])),(resource.RLIMIT_FSIZE,300<<20)): resource.setrlimit(w,(n,n))
    json.dump(extract(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else None),sys.stdout,ensure_ascii=False,default=str)
