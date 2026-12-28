"""E23: how files are understood in the places where an independent review found faults. Runs the reading code directly.
args: folder of the importer code, output file"""
import sys,os,io,json,time,zipfile,tempfile,re
CODE=sys.argv[1]; sys.path.insert(0,CODE); import kx,chunker,linker,sections as IC
D=tempfile.mkdtemp(); os.chdir(D); C=[]; exec(open('/work/system/tests/pdfgen.py').read())
def ok(n,v,i=None): C.append([n,bool(v),None if v else str(i)[:400]]); print('ok  ' if v else 'FAIL',n,'' if v else str(i)[:400],flush=True)
def group(f):
    try: f()
    except Exception as e: ok(f.__name__+' ran',False,f'{type(e).__name__}: {e}')
rows=lambda d,t=0: [[c['raw'] for c in r['cells']] for r in d['tables'][t]['rows']]
nums=lambda d,t=0: [[c['num'] for c in r['cells']] for r in d['tables'][t]['rows']]
txt=lambda d: '\n'.join(s['t'] for s in d['spans'])
real=IC.cut
def cut(d,S):
    """As the command isolate does it: the owner names a few words, kept is the checksum of the whole paragraph they stand in."""
    def told(q):
        q=dict(json.loads(q),sha='this file'); at=0
        for k in('from','to'):
            if k in q: at=next(i for i in range(at,len(d['spans'])) if IC.norm(q[k]) in IC.norm(d['spans'][i]['t'])); q[k]=IC.mark(d['spans'][at]['t'])
        return json.dumps(q)
    return real(d,[(n,c,q if s else told(q),s) for n,c,q,s in S],'this file')
IC.cut=cut
def split(d,**q):
    """What the importer does with an isolated section: the open rest and the section, as text."""
    rest,out=IC.cut(d,[('S',7,json.dumps(q),None)]); return json.dumps(rest,ensure_ascii=False,default=str),json.dumps(out[0][1],ensure_ascii=False,default=str)
# ---------- numbers ----------
@group
def numbers():
    for a,b in json.load(open('/work/system/gateway/testdata/numbers.json',encoding='utf8')): ok(f'number {a!r} is {b}',kx.num(a)==b,kx.num(a))
    for a,b in [(1e-7,'0.0000001'),(1e16,'10000000000000000'),(0.1,'0.1'),(12,'12'),(-2.50,'-2.5'),(float('nan'),None),(float('inf'),None)]: ok(f'value {a!r}',kx.num(a)==b,kx.num(a))
# ---------- Excel ----------
import openpyxl; from openpyxl.chart import BarChart,Reference; from openpyxl.drawing.image import Image as XI; from PIL import Image,ImageDraw
def pic(name,color,word):
    im=Image.new('RGB',(420,200),'white'); g=ImageDraw.Draw(im); g.rectangle([5,5,415,195],outline=color,width=6)
    from PIL import ImageFont
    g.text((40,70),word,fill='black',font=ImageFont.load_default(48)); im.save(name)
def book():
    w=openpyxl.Workbook(); s=w.active; s.title='Stock'; [s.append(r) for r in [['Item','Pieces'],['rope',40],['anchor',7]]]
    def ch(ws,title): c=BarChart(); c.title=title; c.add_data(Reference(ws,min_col=2,min_row=1,max_row=3),titles_from_data=True); c.set_categories(Reference(ws,min_col=1,min_row=2,max_row=3)); ws.add_chart(c,'E2')
    ch(s,'Stock chart'); t=w.create_sheet('Wages'); [t.append(r) for r in [['Person','Wage'],['Karim',912345],['Salma',733210]]]; ch(t,'Wage chart'); pic('p.png','red','PAYROLL'); t.add_image(XI('p.png'),'E20'); u=w.create_sheet('Plan'); [u.append(r) for r in [['Step','Day'],['paint',3],['clean',4]]]; ch(u,'Plan chart'); w.save('b.xlsx')
    # charts keep their numbers only if a program has stored them: do what Excel does
    z=zipfile.ZipFile('b.xlsx'); o=zipfile.ZipFile('c.xlsx','w'); V={'Stock':[('rope',40),('anchor',7)],'Wages':[('Karim',912345),('Salma',733210)],'Plan':[('paint',3),('clean',4)]}
    for i in z.infolist():
        b=z.read(i)
        if '/charts/chart' in i.filename:
            t=b.decode(); n=next(k for k in V if f"'{k}'!" in t); pts=lambda j: f'<ptCount val="2"/>'+''.join(f'<pt idx="{a}"><v>{x[j]}</v></pt>' for a,x in enumerate(V[n]))
            t=re.sub(r"(<cat>\s*<numRef>\s*<f>[^<]*</f>)\s*(?=</numRef>)",lambda m:m[1]+'<numCache>'+pts(0)+'</numCache>',t); t=re.sub(r"(<val>\s*<numRef>\s*<f>[^<]*</f>)\s*(?=</numRef>)",lambda m:m[1]+'<numCache>'+pts(1)+'</numCache>',t); b=t.encode()
        o.writestr(i,b)
    o.close(); return 'c.xlsx'
@group
def excel_places():
    d=kx.extract(book()); ch={s['u']:s['t'] for s in d['spans'] if s['k']=='chart'}; ok('each chart belongs to its own sheet',len(ch)==3 and 'Stock chart' in ch[1] and 'Wage chart' in ch[2] and 'Plan chart' in ch[3],ch)
    ok('the picture belongs to its sheet',[s['u'] for s in d['spans'] if s['k']=='picture']==[2],[(s['u'],s['t']) for s in d['spans'] if s['k']=='picture']); U=[s['u'] for s in d['spans']]; ok('pieces stand in the order of the sheets',U==sorted(U),U)
    a,b=split(d,units=[2,2]); ok('nothing of an isolated sheet stays in the open part',not re.search('Karim|Salma|912345|Wage|PAYROLL',a),re.findall('Karim|Salma|912345|Wage|PAYROLL',a)); ok('and nothing else is taken with it',all(x in a for x in('rope','paint','Stock chart','Plan chart')) and 'paint' not in b and 'rope' not in b); ok('the section holds all of the sheet',all(x in b for x in('Karim','Wage chart','PAYROLL')),b[:300])
@group
def excel_values():
    w=openpyxl.Workbook(); s=w.active; [s.append(r) for r in [['Item','Rate'],['a',1e-7],['b',1e16],['c',2.5]]]; w.create_sheet('M'); m=w['M']; [m.append(r) for r in [['District','Town','People'],['Dhaka','Savar',10],[None,'Dhamrai',20],['Sylhet','Beanibazar',5]]]; m.merge_cells('A2:A3'); w.save('v.xlsx'); d=kx.extract('v.xlsx')
    ok('very small and very large numbers keep their value',[r[1] for r in nums(d)]==['0.0000001','10000000000000000','2.5'],nums(d)); ok('a cell merged over two rows is known in both',[r[0] for r in rows(d,1)]==['Dhaka','Dhaka','Sylhet'],rows(d,1))
@group
def old_excel():
    d=kx.extract('/work/system/tests/data/types.xls'); R=rows(d); ok('old Excel: dates are dates',[r[1] for r in R]==['2024-03-15','2024-04-01','2024-05-02'],R); ok('old Excel: an error is not a number',nums(d)[1][2] is None and '#DIV/0!' in R[1][2],R); ok('old Excel: yes and no',R[0][3]=='True' and R[1][3]=='False' and nums(d)[0][3] is None,R); ok('old Excel: numbers',nums(d)[0][2]=='1250.5' and nums(d)[2][2]=='0.0000001',nums(d))
# ---------- Word ----------
NS='xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" xmlns:v="urn:schemas-microsoft-com:vml" xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"'
p=lambda t,x='': f'<w:p><w:r><w:t xml:space="preserve">{t}</w:t></w:r>{x}</w:p>'
def docx(name,body,extra={},rels=''):
    z=zipfile.ZipFile(name,'w'); z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>'); z.writestr('word/document.xml',f'<w:document {NS}><w:body>{body}</w:body></w:document>'); z.writestr('word/_rels/document.xml.rels',f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>')
    for k,v in extra.items(): z.writestr(k,v)
    z.close(); return name
CH=lambda t,a,b: f'<c:chartSpace {NS}><c:chart><c:title><c:tx><c:rich><a:p><a:r><a:t>{t}</a:t></a:r></a:p></c:rich></c:tx></c:title><c:plotArea><c:barChart><c:ser><c:cat><c:strRef><c:strCache><c:pt idx="0"><c:v>{a}</c:v></c:pt></c:strCache></c:strRef></c:cat><c:val><c:numRef><c:numCache><c:pt idx="0"><c:v>{b}</c:v></c:pt></c:numCache></c:numRef></c:val></c:ser></c:barChart></c:plotArea></c:chart></c:chartSpace>'
DR=lambda i: f'<w:r><w:drawing><wp:inline><a:graphic><a:graphicData><c:chart r:id="{i}"/></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>'
FN='<w:r><w:footnoteReference w:id="{}"/></w:r>'; CM='<w:r><w:commentReference w:id="{}"/></w:r>'
@group
def word_section():
    b=p('The harbour is open every day of the year.',FN.format(2)+DR('r1'))+p('Confidential part begins here.')+p('The director earns a high salary.',FN.format(3)+CM.format(0)+DR('r2'))+p('Confidential part ends here.',CM.format(1))+p('The canteen is green.',DR('r3'))
    n=lambda i,t: f'<w:footnote w:id="{i}">{p(t)}</w:footnote>'; k=lambda i,t: f'<w:comment w:id="{i}">{p(t)}</w:comment>'; R='http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart'
    f=docx('s.docx',b,{'word/footnotes.xml':f'<w:footnotes {NS}>{n(2,"Closed on storm days only.")}{n(3,"Salary is 912345 taka.")}</w:footnotes>','word/comments.xml':f'<w:comments {NS}>{k(0,"Karim must not see this")}{k(1,"end of Karim matter")}</w:comments>','word/charts/chart1.xml':CH('Ships','May',412),'word/charts/chart2.xml':CH('Bonus','Karim',55555),'word/charts/chart3.xml':CH('Meals','June',87)},''.join(f'<Relationship Id="r{i}" Type="{R}" Target="charts/chart{i}.xml"/>' for i in(1,2,3)))
    d=kx.extract(f); T=[s['t'] for s in d['spans']]; ok('Word: notes, comments and charts stand behind their paragraph',[next((i for i,t in enumerate(T) if x in t),-1) for x in('storm','Ships','begins','912345','Karim must','Bonus','ends here','end of Karim','canteen','Meals')]==sorted(next((i for i,t in enumerate(T) if x in t),-1) for x in('storm','Ships','begins','912345','Karim must','Bonus','ends here','end of Karim','canteen','Meals')),T)
    a,s=split(d,**{'from':'Confidential part begins','to':'Confidential part ends'}); ok('Word: the isolated part takes its notes, comments and charts with it',not re.search('912345|Karim|Bonus|55555|director',a),re.findall('912345|Karim|Bonus|55555|director',a)); ok('Word: the others stay',all(x in a for x in('storm','Ships','canteen','Meals')),T)
@group
def word_tables():
    tc=lambda t,pr='': f'<w:tc><w:tcPr>{pr}</w:tcPr>{p(t)}</w:tc>'; tr=lambda *c: '<w:tr>'+''.join(c)+'</w:tr>'; sd=lambda x: f'<w:sdt><w:sdtContent>{x}</w:sdtContent></w:sdt>'
    b='<w:tbl>'+tr(tc('Region'),tc('Male'),tc('Female'),tc('Total'))+tr(tc('North','<w:vMerge w:val="restart"/>'),tc('10'),tc('20'),tc('30'))+tr(tc('','<w:vMerge/>'),tc('not counted','<w:gridSpan w:val="2"/>'),tc('70'))+tr(sd(tc('South')),tc('1'),sd(tc('2')),tc('3'))+'</w:tbl>'+sd(p('A paragraph inside a form field.'))+'<w:p><w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing><wps:wsp><wps:txbx><w:txbxContent>'+p('Words in a box')+'</w:txbxContent></wps:txbx></wps:wsp></w:drawing></mc:Choice><mc:Fallback><w:pict><v:textbox><w:txbxContent>'+p('Words in a box')+'</w:txbxContent></v:textbox></w:pict></mc:Fallback></mc:AlternateContent></w:r></w:p>'
    d=kx.extract(docx('t.docx',b)); R=rows(d); ok('Word: a wide cell does not push values into the wrong column',R[1]==['North','not counted','','70'],R); ok('Word: a tall cell counts for all its rows',R[0][0]==R[1][0]=='North',R); ok('Word: cells inside form fields',R[2]==['South','1','2','3'],R); ok('Word: paragraphs inside form fields','inside a form field' in txt(d),txt(d)); ok('Word: text boxes once',txt(d).count('Words in a box')==1,txt(d))
# ---------- PowerPoint ----------
@group
def slides():
    import pptx; from pptx.util import Inches; from pptx.chart.data import CategoryChartData; from pptx.enum.chart import XL_CHART_TYPE
    P=pptx.Presentation(); pic('q.png','blue','SALARY')
    for i,(t,c) in enumerate([('Welcome','Guests'),('Pay','Karim pay'),('End','Meals')]):
        s=P.slides.add_slide(P.slide_layouts[5]); s.shapes.title.text=t; x=CategoryChartData(); x.categories=['a']; x.add_series(c,(100+i,)); s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,Inches(1),Inches(2),Inches(4),Inches(3),x)
        if i==1: # a shape that is filled with a picture, not a picture itself
            q=s.shapes.add_picture('q.png',Inches(5),Inches(2)); r=q._element.blipFill.blip.rEmbed; s.shapes._spTree.remove(q._element); b=s.shapes.add_shape(1,Inches(5),Inches(2),Inches(3),Inches(2)); from lxml import etree
            sp=b._element.spPr; f=etree.fromstring(f'<a:blipFill xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><a:blip r:embed="{r}"/><a:stretch><a:fillRect/></a:stretch></a:blipFill>'); sp.insert(2,f)
    P.save('p.pptx'); d=kx.extract('p.pptx'); W={s['t'][:20]:s['u'] for s in d['spans']}; ok('slides: charts and pictures on their own slide',[s['u'] for s in d['spans'] if s['k']=='chart']==[1,2,3] and [s['u'] for s in d['spans'] if s['k']=='picture']==[2],W)
    a,b=split(d,units=[2,2]); ok('nothing of an isolated slide stays',not re.search('Karim|SALARY|Pay',a),re.findall('Karim|SALARY|Pay',a)); ok('slides: the others stay',all(x in a for x in('Welcome','Guests','Meals','End')))
# ---------- web pages ----------
@group
def web():
    open('w.html','w').write('<html><body><div>Loose words in a plain box. <b>Bold</b> too.</div><div><div>Inner box alone</div><p>A paragraph.</p>tail of the box</div><table><tr><th>Region</th><th>Men</th><th>Women</th><th>All</th></tr><tr><td rowspan="2">North</td><td>10</td><td>20</td><td>30</td></tr><tr><td colspan="2">not counted</td><td>70</td></tr><tr><td>South</td><td>1</td><td>2</td><td>3</td></tr></table><ul><li>one <ul><li>inner point</li></ul></li></ul><dl><dt>Term</dt><dd>Meaning of it</dd></dl><span>Last words</span></body></html>')
    d=kx.extract('w.html'); R=rows(d); T=txt(d); ok('web: wide and tall cells',R==[['North','10','20','30'],['North','not counted','','70'],['South','1','2','3']],R); ok('web: text in plain boxes is read, once',all(T.count(x)==1 for x in('Loose words in a plain box. Bold too.','Inner box alone','A paragraph.','tail of the box','inner point','Term','Meaning of it','Last words')),T)
# ---------- PDF ----------
def ruled(name,pages,cols=(40,180,300,440),h=700,w=500):
    """Pages with ruled tables: a page is a list of rows, or text lines."""
    O=[b"<</Type/Catalog/Pages 2 0 R>>",b"",b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"]; K=[]
    for pg in pages:
        y=h-40; s=''
        for r in pg:
            if isinstance(r,str): s+=f'BT /F 12 Tf {cols[0]} {y-14} Td ({r}) Tj ET\n'; y-=30; continue
            for a,b,t in zip(cols,cols[1:],r): s+=f'{a} {y-20} {b-a} 20 re S BT /F 10 Tf {a+4} {y-14} Td ({t}) Tj ET\n'
            y-=20
        c=s.encode(); O.append(b"<</Length %d>>stream\n"%len(c)+c+b"\nendstream"); O.append(b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 %d %d]/Resources<</Font<</F 3 0 R>>>>/Contents %d 0 R>>"%(w,h,len(O))); K.append(len(O))
    O[1]=b"<</Type/Pages/Count %d/Kids[%s]>>"%(len(K),b" ".join(b"%d 0 R"%k for k in K)); X=[]; out=[b"%PDF-1.4\n"]; n=9
    for i,o in enumerate(O,1): X.append(n); y=b"%d 0 obj\n"%i+o+b"\nendobj\n"; out.append(y); n+=len(y)
    out.append(b"xref\n0 %d\n0000000000 65535 f \n"%(len(O)+1)+b"".join(b"%010d 00000 n \n"%x for x in X)+b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF"%(len(O)+1,n)); open(name,"wb").write(b"".join(out)); return name
H=['Site','Pumps','Cost']; row=lambda i: [f'site {i}',str(i),str(i*100)]
@group
def pdf_tables():
    d=kx.extract(ruled('a.pdf',[['Pumps of all sites',H]+[row(i) for i in range(1,31)],[row(i) for i in range(31,62)],[row(i) for i in range(62,70)]+['End of the list']])); T=d['tables']; ok('PDF: a table over three pages is one table',len(T)==1 and len(T[0]['rows'])==69 and T[0]['columns']==H,[(t['columns'],len(t['rows'])) for t in T]); ok('PDF: every row keeps its page',[d['spans'][r['span']]['loc']['page'] for r in T[0]['rows']]==[1]*30+[2]*31+[3]*8 if T else False)
    d=kx.extract(ruled('h.pdf',[['Pumps',H]+[row(i) for i in range(1,31)],[H]+[row(i) for i in range(31,40)]])); T=d['tables']; ok('PDF: a repeated heading row is not data',len(T)==1 and len(T[0]['rows'])==39,[(t['columns'],len(t['rows'])) for t in T])
    d=kx.extract(ruled('o.pdf',[['Pumps',H]+[row(i) for i in range(1,4)],['Something else entirely stands here',['Name','Town','Age'],['Rahim','Sylhet','44'],['Salma','Dhaka','31']]])); ok('PDF: another table stays another table',[t['columns'] for t in d['tables']]==[H,['Name','Town','Age']],[t['columns'] for t in d['tables']])
    P=[ruled('m.pdf',[['x',H]+[row(i) for i in range(1,31)],[row(i) for i in range(31,62)]]) and kx.read('m.pdf',None,[a,a]) for a in(1,2)]; m=kx.merge(P); ok('PDF: also when the parts of a long file are read apart',len(m['tables'])==1 and len(m['tables'][0]['rows'])==61,[len(t['rows']) for t in m['tables']])
@group
def pdf_section():
    d=kx.extract(ruled('s.pdf',[['Opening words stay open',['Item','Pieces','Box'],['rope','40','1'],['anchor','7','2'],'Secret begins here',['Person','Wage','Tax'],['Karim','912345','9'],['Salma','733210','8'],'Secret ends here','Closing words stay open']])); a,b=split(d,**{'from':'Secret begins','to':'Secret ends'}); ok('PDF: a table inside the isolated part goes with it',not re.search('Karim|912345|Wage',a) and 'Karim' in b,re.findall('Karim|912345|Wage',a)); ok('PDF: the table before it stays','anchor' in a and 'anchor' not in b and 'Closing' in a)
@group
def picture_section():
    im=Image.new('RGB',(900,500),'white'); g=ImageDraw.Draw(im); from PIL import ImageFont; f=ImageFont.load_default(36); [g.text((40,40+110*i),t,fill='black',font=f) for i,t in enumerate(['The harbour is open','Karim earns much money','Goodbye to everyone'])]; im.save('i.png'); d=kx.extract('i.png')
    a,b=split(d,**{'from':'Karim','to':'money'}); ok('a picture file: no part shows the whole picture','"data"' not in a and '"data"' not in b)
@group
def twice():
    open('n.txt','w').write('One line.\n\nBegin here.\n\nsecret one\n\nBegin here.\n\nsecret two\n\nStop here.\n'); d=kx.extract('n.txt')
    try: split(d,**{'from':'Begin here','to':'Stop here'}); ok('words that occur twice are refused',False)
    except IC.Unclear: ok('words that occur twice are refused',True)
# ---------- found by the second independent review ----------
@group
def merged_cells():
    open('mc.html','w').write('<p>Confidential part begins here.</p><table><tr><th>Site</th><th>Phase</th><th>Cost</th></tr><tr><td rowspan=3>vulture hall</td><td>one</td><td>10</td></tr><tr><td>two</td><td>20</td></tr><tr><td>three</td><td>30</td></tr><tr><td>Dhaka</td><td>four</td><td>40</td></tr></table><p>Ordinary ending.</p>'); d=kx.extract('mc.html'); ok('merged cells: filled in when nothing is isolated',[r[0] for r in rows(d)]==['vulture hall']*3+['Dhaka'],rows(d))
    rest,out=IC.cut(d,[('S',7,json.dumps({'from':'Confidential part','to':'vulture hall'}),None)]); a=json.dumps(rest); T=rest['tables'][0]; ok('merged cells: a name from an isolated row does not stay in the rows below',not re.search('vulture|Site|Phase',a) and [[c['raw'] for c in r['cells']] for r in T['rows']]==[['','two','20'],['','three','30'],['Dhaka','four','40']] and T['columns']==['col1','col2','col3'],a[:600]); ok('merged cells: the text for searching is written anew',[s.get('labelled') for s in rest['spans'] if s['k']=='row']==['col2: two; col3: 20','col2: three; col3: 30','col1: Dhaka; col2: four; col3: 40'],[s.get('labelled') for s in rest['spans']])
    rest,out=IC.cut(d,[('S',7,json.dumps({'from':'two','to':'three'}),None)]); b=json.dumps(out[0][1]); ok('merged cells: nor does the isolated part show a name of the open one',not re.search('vulture|Site',b) and 'three' in b,b[:400]); ok('merged cells: the open part keeps its headings',rest['tables'][0]['columns']==['Site','Phase','Cost'] and rows(rest)==[['vulture hall','one','10'],['Dhaka','four','40']],rows(rest))
    w=openpyxl.Workbook(); s=w.active; [s.append(r) for r in [['District','Town','People'],['ibisland','Savar',10],[None,'Dhamrai',20],['Sylhet','Beanibazar',5]]]; s.merge_cells('A2:A3'); w.save('mc.xlsx'); a,b=split(kx.extract('mc.xlsx'),**{'from':'Savar','to':'Savar'}); ok('merged cells: the same in Excel','ibisland' not in a and 'Dhamrai' in a and 'ibisland' in b,a[:300])
    d=kx.extract(ruled('mc.pdf',[['Pumps',H]+[row(i) for i in range(1,31)],[row(i) for i in range(31,40)]])); a,b=split(d,units=[1,1]); ok('headings on an isolated page do not stay with the rows of the next',not re.search('Pumps|Cost',a) and 'site 35' in a,a[:300])
@group
def charts_elsewhere():
    z=zipfile.ZipFile('c.xlsx'); o=zipfile.ZipFile('ce.xlsx','w') # the chart on the first sheet shows the wages of the second
    for i in z.infolist():
        b=z.read(i)
        if '/charts/chart' in i.filename and b"'Stock'!" in b: b=b.replace(b"'Stock'!",b"'Wages'!").replace(b'rope',b'Karim').replace(b'>40<',b'>912345<').replace(b'Stock chart',b'Pay of Karim')
        o.writestr(i,b)
    o.close(); d=kx.extract('ce.xlsx'); ok('a chart knows its sheets',[s.get('refs') for s in d['spans'] if s['k']=='chart']==[['Wages'],['Wages'],['Plan']],[s.get('refs') for s in d['spans']]); a,b=split(d,units=[2,2]); ok('a chart on an open sheet that shows an isolated one goes with it',not re.search('Karim|912345',a) and 'rope' in a and 'Plan chart' in a and 'Pay of Karim' in b,re.findall('Karim|912345',a))
@group
def nested():
    open('ns.txt','w').write('Opening.\n\nStaff part begins.\n\nThe chief earns ninety thousand from April.\n\nThe clerk goes to the archive.\n\nStaff part ends.\n\nClosing.'); d=kx.extract('ns.txt'); S=[('Boss',8,json.dumps({'from':'The chief','to':'The chief'}),None),('Staff',7,json.dumps({'from':'Staff part begins','to':'Staff part ends'}),None)]; rest,out=IC.cut(d,S); O={x[4]:txt(x[1]) for x in out}
    ok('one section inside another: the inner one keeps its text for itself','chief' in O['Boss'] and 'chief' not in O['Staff'] and 'clerk' in O['Staff'] and txt(rest)=='Opening.\nClosing.',[O,txt(rest)]); again,o2=IC.cut(kx.extract('ns.txt'),[(n,k,s,next(x[2] for x in out if x[4]==n)) for n,k,s,_ in S]); ok('and the same when the file is read again',{x[4]:txt(x[1]) for x in o2}==O and txt(again)==txt(rest))
    try: IC.cut(d,S+[('Zero',9,json.dumps({'from':'The chief','to':'The chief'}),None)]); ok('a section without any text of its own is refused',False)
    except IC.Unclear as e: ok('a section without any text of its own is refused','no text of its own' in str(e),e)
@group
def csv_shapes():
    def c(t): open('u.csv','w',encoding='utf8').write(t); return kx.extract('u.csv')
    d=c('Monthly report, March 2026\nharbour\nSite;Amount\nnorth;10\nsouth;1,5\n'); ok('CSV: titles above the table are titles',[s['t'] for s in d['spans'] if s['k']=='heading']==['Monthly report, March 2026','harbour'] and d['tables'][0]['columns']==['Site','Amount'] and rows(d)==[['north','10'],['south','1,5']] and d['state']=='ready',[d['state'],txt(d)])
    d=c('Site,Amount\neast,10,urgent repair\n\nwest,20\n'); ok('CSV: a cell outside the headings is not lost',rows(d)==[['east','10','urgent repair'],['west','20','']] and d['tables'][0]['columns']==['Site','Amount',''] and d['state']=='needs_review',[rows(d),d['state']]); ok('CSV: the line in the file is known',[s['loc'] for s in d['spans']]==[dict(record=0,line=1),dict(record=1,line=2),dict(record=2,line=4)],[s['loc'] for s in d['spans']])
    d=c('a,b\n"two\nlines",1\nx,2\n'); ok('CSV: also after a cell of two lines',[s['loc']['line'] for s in d['spans']]==[1,2,4],[s['loc'] for s in d['spans']]); d=c('\n\n'); ok('CSV: only empty lines',d['state']=='needs_review',d['state']); d=c('one\ntwo\nthree\n'); ok('CSV: a single column',len(rows(d))==2,txt(d))
@group
def headings():
    open('hd.md','w').write('# Part 1\n\n## Rules\n\n# Part 10\n\ntext of ten\n\n# Empty\n'); sp,ch=chunker.chunk(kx.extract('hd.md')); T=[c['search'] for c in ch]; ok('a heading without text of its own can be found',any(t.startswith('Part 1 ।') or t=='Part 1' for t in T) and any('Part 10' in t and 'text of ten' in t for t in T) and any(t=='Empty' for t in T),T)
    open('hd.md','w').write('\n'.join(f'# Line number {i} of a long file of settings' for i in range(20000))); d=kx.extract('hd.md'); a=time.time(); sp,ch=chunker.chunk(d); s=time.time()-a; ok('20,000 headings take less than 5 s',s<5 and len(ch)==20000,[round(s,1),len(ch)])
@group
def periods():
    P=linker.apart
    for a,b,w in [('January sales.csv','February sales.csv',True),('sales Jan 2026','sales jan 2026 copy',False),('report_2025-03.pdf','report 2025-04.pdf',True),('Budget 2025','Budget 2026',True),('Q1 plan','Q2 plan',True),('মার্চ প্রতিবেদন','এপ্রিল প্রতিবেদন',True),('Budget 2025','Budget March',False),('pump list','pump table',False),('rates 2025','rates 2025 new',False)]: ok(f'periods: {a} / {b}',P(a,b)==w)
# ---------- time ----------
@group
def slow():
    for n,t in dict(block='word soup without any end '*60000,letters='x'*1_500_000,code='A-'+'1-'*300000+'1',codes=('AB-12-CD-34/'*40000),minus='A-'*400000).items():
        open('h.txt','w').write(t); a=time.time(); d=kx.extract('h.txt'); sp,ch=chunker.chunk(d); linker.features('h.txt',d,sp); s=time.time()-a; ok(f'a text of one huge block ({n}) takes less than 10 s',s<10,round(s,1)); assert ''.join(x['t'] for x in sp).replace(' ','')==''.join(x['t'] for x in d['spans']).replace(' ',''),n
@group
def places():
    ok('no place in a file holds a value that JSON does not know',all(json.dumps(s['loc'],allow_nan=False) for f in('c.xlsx','s.docx','p.pptx','a.pdf') for s in kx.extract(f)['spans']))
json.dump(dict(checks=C),open(sys.argv[2],'w'),ensure_ascii=False,indent=1) if len(sys.argv)>2 else None
# ---------- the fourth review ----------
def page(ops,n,w=500,h=400):
    b='\n'.join(ops).encode('latin1'); o=[b'<</Type/Catalog/Pages 2 0 R>>',b'<</Type/Pages/Kids[3 0 R]/Count 1>>',f'<</Type/Page/Parent 2 0 R/MediaBox[0 0 {w} {h}]/Resources<</Font<</F1 4 0 R>>>>/Contents 5 0 R>>'.encode(),b'<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>',b'<</Length %d>>\nstream\n'%len(b)+b+b'\nendstream']
    f=b'%PDF-1.4\n'; at=[]
    for i,x in enumerate(o,1): at.append(len(f)); f+=b'%d 0 obj\n'%i+x+b'\nendobj\n'
    k=len(f); f+=b'xref\n0 6\n0000000000 65535 f \n'+b''.join(b'%010d 00000 n \n'%a for a in at)+b'trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF'%k; open(n,'wb').write(f)
T=lambda x,y,t,z=9: f'BT /F1 {z} Tf {x} {y} Td ({t}) Tj ET'
def chart(n,cats,series,ylab,ypix,right=None,kind='line',title='Output per site'):
    """series: list of (colour, pixel heights)"""
    s=['0 0 0 RG 0 0 0 rg 0.5 w']+[T(180,360,title,13)]
    for t,y in zip(ylab,ypix): s+=[T(60,y-3,t),f'90 {y} m 94 {y} l S']
    for t,y in zip(*(right or ([],[]))): s+=[T(425,y-3,t),f'416 {y} m 420 {y} l S']
    s+=['94 60 m 94 340 l S','94 60 m 416 60 l S']+(['416 60 m 416 340 l S'] if right else [])
    X=[120+i*(280/(len(cats)-1)) for i in range(len(cats))]
    for x,t in zip(X,cats): s.append(T(x-3,45,t))
    for (r,g,b),Y in series:
        if kind=='line': s.append(f'{r} {g} {b} RG 1.5 w '+' '.join(f'{x:.2f} {y} {"l" if i else "m"}' for i,(x,y) in enumerate(zip(X,Y)))+' S')
        else: s+= [f'{r} {g} {b} rg {x-12:.2f} {y0} 24 {y1-y0} re f' for x,(y0,y1) in zip(X,Y)]
    page(s,n)
@group
def doubtful_charts(): # better no values than wrong ones
    P=[60,120,180,240,300]; Y=['0','10','20','30','40']; A=['A','B','C','D']; one=[((1,0,0),[120,180,240,300])]; got=lambda n: [s['t'] for s in kx.extract(n)['spans'] if s['k']=='chart']
    chart('fine.pdf',A,one,Y,P); g=got('fine.pdf'); ok('control: a plain line chart is measured',g and 'A ≈ 10; B ≈ 20; C ≈ 30; D ≈ 40' in g[0],g)
    for n,a in {'two scales':(['2020','2021','2022','2023'],one+[((0,0,1),[300,240,150,90])],Y,P,(['0','1000','2000','3000','4000'],P)),'two places with one name':(['M','T','W','T','F','S','S'],[((1,0,0),[120,180,240,300,90,100,110])],Y,P),'metres':(A,one,['0m','10m','20m','30m','40m'],P),'a comma as decimal sign':(A,one,['0,00','0,25','0,50','0,75','1,00'],P),'the same with three digits':(A,one,['0,000','0,250','0,500','0,750','1,000'],P)}.items(): chart('d.pdf',*a); ok('no guess: '+n,not got('d.pdf'),got('d.pdf'))
@group
def doubtful_rows():
    W=lambda n,t: open(n,'w',encoding='utf8',newline='').write(t)
    for n,t in {'even number of stray quotes':'Site,Item,Amount\nA,"5 inch,10\nB,pipe,20\nF,"6 inch,20\nG,pipe,5\n','closed by a later row':'Site,Amount,Item\nA,10,"5 inch\nB,20,pipe\nD,40,6 inch"\nE,50,pipe\n'}.items(): W('q.csv',t); d=kx.extract('q.csv'); ok('the owner looks first: '+n,'unclosed_quote' in d['reasons'],d['reasons'])
    W('g.csv','Name,Address,Note\nA,"House 5, Road 2\nDhaka, Bangladesh",ok\nB,"He said ""no"", twice",ok\n'); d=kx.extract('g.csv'); ok('a quoted address over two lines is fine',d['state']=='ready' and len(d['tables'][0]['rows'])==2,d['reasons'])
    R=[['Site','Status','Amount'],['Dhaka','open',100],['Bogra','open',50],[],['Khulna','n/a','n/a'],['Sylhet','open',700]]; w=openpyxl.Workbook(); [w.active.append(r) for r in R]; from openpyxl.styles import Font; w.active['C2'].font=Font(strike=True); w.save('gap.xlsx'); d=kx.extract('gap.xlsx')
    ok('a row without values behind an empty line is not a heading',len(d['tables'])==1 and len(d['tables'][0]['rows'])==4,[len(t['rows']) for t in d['tables']]); c=d['tables'][0]['rows'][0]['cells'][2]; ok('a crossed-out cell is no number',c['num'] is None and c['raw']=='~~100~~',c)
    d=kx.extract('/work/system/tests/data/hidden.xls'); T=d['tables']; ok('old Excel: title, two tables and a hidden row',[t['columns'] for t in T]==[['Name','Site','Amount'],['Item','Kind','Price']] and [bool(r.get('hidden')) for r in T[0]['rows']]==[False,False,False,True] and 'hidden_rows' in d['flags'],[t['columns'] for t in T])
@group
def long_table():
    n=60000; d=dict(format='csv',spans=[dict(u=1,k='row',t=f'r{i}',loc={},table=0) for i in range(n)]+[dict(u=1,k='note',t='n',loc={},att=True)]); t=time.time(); K=IC.belongs(d,range(10,20)); ok(f'a part of 60,000 rows is found at once ({time.time()-t:.2f} s)',time.time()-t<3 and n in K)
@group
def beside_the_page():
    PDF('o.pdf',[['Inside the page there is a sentence.']]); import pypdfium2 as Q; q=Q.PdfDocument('o.pdf'); g=q[0]; w,h=g.get_size(); g.set_cropbox(0,h*.98,w,h); q.save('oc.pdf'); d=kx.extract('oc.pdf'); ok('text outside the visible page is left out and reported',not any('Inside' in s['t'] for s in d['spans']) and 'text_beside_the_page' in d['flags'],[d['flags'],txt(d)])
# ---------- after the freeze: amounts below zero, tables side by side, form fields, text that cannot be seen ----------
@group
def below_zero():
    open('z.csv','w',encoding='utf8').write('Account,Amount,Note\nrent,"1,200",(1)\nrefund,(50),see (2)\nfee,75-,\nsales,900,(3)\nগ্যাস,(১২০),\n'); d=kx.extract('z.csv'); ok('(50), 75- and (১২০) are below zero in a column of numbers',[r[1] for r in nums(d)]==['1200','-50','-75','900','-120'],nums(d)); ok('(1) beside words stays a footnote',all(r[2] is None for r in nums(d)),nums(d)); ok('and the text stays as it is written',rows(d)[1][1]=='(50)',rows(d))
    open('z.csv','w',encoding='utf8').write('Item,Code\na,(5)\nb,(6)\nc,7\n'); d=kx.extract('z.csv'); ok('mostly brackets: no guess',all(r[1] in(None,'7') for r in nums(d)),nums(d))
    open('z.csv','w',encoding='utf8').write('Item,Class\na,1\nb,2\nc,(1)\nd,(2)\ne,(1)\nf,(2)\n'); d=kx.extract('z.csv'); ok('footnotes in brackets are not below zero',all(r[1] in(None,'1','2') for r in nums(d)),nums(d)); open('z.csv','w',encoding='utf8').write('Item,Year\na,(2024)\nb,2025\nc,2026\n'); d=kx.extract('z.csv'); ok('a year in brackets is not below zero',nums(d)[0][1] is None,nums(d))
@group
def side_by_side():
    w=openpyxl.Workbook(); s=w.active; [s.append(r) for r in [['Site','Pumps',None,'Person','Town','Wage'],['Dhaka',4,None,'Karim','Savar',900],['Bogura',7,None,'Salma','Feni',800],[None,None,None,'Rahim','Pabna',700],[None,None,None,'Nasima','Natore',650],[None,None,None,'Jamal','Bogura',640]]]; w.save('sb.xlsx'); d=kx.extract('sb.xlsx'); T=d['tables']
    ok('Excel: two tables beside each other are two',[t['columns'] for t in T]==[['Site','Pumps'],['Person','Town','Wage']] and [len(t['rows']) for t in T]==[2,5],[(t['columns'],len(t['rows'])) for t in T]); ok('their places in the sheet',[d['spans'][t['rows'][-1]['span']]['loc']['range'] for t in T]==['A3:B3','D6:F6'],[s['loc'] for s in d['spans']])
    for n,R in {'an empty column inside one table':[['Site','Boss',None,'Plan','Real'],['Dhaka','Karim',None,4,5],['Bogura','Salma',None,7,8]],'names on both sides and lines that belong together':[['Site','Boss',None,'State','Remark'],['Dhaka','Karim',None,'open','none'],['Bogura','Salma',None,'shut','soon']]}.items(): w=openpyxl.Workbook(); [w.active.append(r) for r in R]; w.save('sc.xlsx'); d=kx.extract('sc.xlsx'); ok('Excel: one table stays one: '+n,len(d['tables'])==1 and len(d['tables'][0]['columns'])==5,[t['columns'] for t in d['tables']])
    w=openpyxl.Workbook(); [w.active.append(r) for r in [['Item','Cost',None,'Item','Cost'],['rope',4,None,'chain',9],['nail',7,None,'bolt',8]]]; w.save('sd.xlsx'); d=kx.extract('sd.xlsx'); ok('Excel: the same headings twice are two tables',[rows(d,i)[0][0] for i in range(len(d['tables']))]==['rope','chain'],[t['columns'] for t in d['tables']])
@group
def form_fields():
    b=b'BT /F1 12 Tf 40 300 Td (Application form for a shop licence) Tj ET'; o=[b'<</Type/Catalog/Pages 2 0 R/AcroForm<</Fields[6 0 R]>>>>',b'<</Type/Pages/Kids[3 0 R]/Count 1>>',b'<</Type/Page/Parent 2 0 R/MediaBox[0 0 500 400]/Resources<</Font<</F1 4 0 R>>>>/Contents 5 0 R/Annots[7 0 R]>>',b'<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>',b'<</Length %d>>\nstream\n'%len(b)+b+b'\nendstream',b'<</FT/Tx/T(owner)/V(Rahima Khatun)/Kids[7 0 R]>>',b'<</Type/Annot/Subtype/Widget/Parent 6 0 R/Rect[40 200 200 220]>>']
    f=b'%PDF-1.4\n'; at=[]
    for i,x in enumerate(o,1): at.append(len(f)); f+=b'%d 0 obj\n'%i+x+b'\nendobj\n'
    k=len(f); f+=b'xref\n0 8\n0000000000 65535 f \n'+b''.join(b'%010d 00000 n \n'%a for a in at)+b'trailer<</Size 8/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF'%k; open('ff.pdf','wb').write(f); d=kx.extract('ff.pdf'); ok('PDF: a form value that is stored in the field above','Rahima Khatun' in txt(d),txt(d))
@group
def unseen_text():
    page([T(40,300,'This line can be seen by everybody.',12),'3 Tr '+T(40,200,'This line is written without being shown.',12)],'iv.pdf'); d=kx.extract('iv.pdf'); H={s['t'][:9]+str(i):bool(s.get('hidden')) for i,s in enumerate(d['spans'])}; ok('PDF: a line that is not shown is marked',list(H.values())==[False,True] and 'hidden_text' in d['flags'],[H,d['flags']])
    page(['3 Tr '+T(40,300,'All of this text lies unseen under a picture.',12)],'iw.pdf'); d=kx.extract('iw.pdf'); ok('PDF: a page of unseen text counts as machine reading',[s['src'] for s in d['spans']]==['ocr'] and 'invisible_text_layer' in d['flags'],[d['spans'],d['flags']])
    v='<w:p><w:r><w:rPr><w:vanish/></w:rPr><w:t>secret price 912</w:t></w:r></w:p>'; tc=lambda x: f'<w:tc><w:tcPr/>{x}</w:tc>'; tr=lambda *c: '<w:tr>'+''.join(c)+'</w:tr>'
    d=kx.extract(docx('hv.docx','<w:tbl>'+tr(tc(p('Item')),tc(p('Price')))+tr(tc(p('rope')),tc(p('40')))+tr(tc(p('chain')),tc(v))+'</w:tbl>')); ok('Word: hidden text in a table is marked',[bool(s.get('hidden')) for s in d['spans']]==[False,False,True] and 'hidden_text' in d['flags'],[(s['t'],s.get('hidden')) for s in d['spans']])
@group
def after_the_fifth_review():
    xl=lambda n,R: (lambda w:([w.active.append(r) for r in R],w.save(n),kx.extract(n))[2])(openpyxl.Workbook())
    d=xl('se.xlsx',[['Site','Boss',None,'Town','Wage'],['Dhaka','Karim',None,'Savar',900],['Bogura','Salma',None,'Feni',800],[None,None,None,'Pabna',700],[None,None,None,'Dinajpur',650],[None,None,None,'Tongi',600]]); ok('Excel: beside each other only when each side has numbers',len(d['tables'])==1,[t['columns'] for t in d['tables']])
    d=xl('sf.xlsx',[['Site','Pumps',None,'Person','Wage'],['Dhaka',4,None,'Karim',900],['Bogura',7,None,'Salma',800],['Feni',11,None,None,None],['Tongi',3,None,None,None]]); ok('Excel: missing values at the end prove nothing',len(d['tables'])==1,[t['columns'] for t in d['tables']])
    open('z2.csv','w',encoding='utf8').write('Item,Rate\na,.5\nb,-.25\nc,(.5)\nd,3\n'); d=kx.extract('z2.csv'); ok('.5 is a half',[r[1] for r in nums(d)]==['0.5','-0.25','-0.5','3'],nums(d))
    t=lambda i,u,R: dict(id=i,unit=u,name='',columns=['Item','Cost'],bare=False,edge=dict(x=[1,2],head=True,tail=True),rows=[dict(span=k,cells=[dict(raw=a,num=None),dict(raw=b,num=kx.num(b))]) for k,(a,b) in R])
    X=[dict(u=1,k='row',t='x',table=0) for _ in range(3)]+[dict(u=2,k='row',t='x',table=1) for _ in range(2)]; A=t(0,1,[(0,('a','5')),(1,('b','6')),(2,('c','7'))]); B=t(1,2,[(3,('d','(8)')),(4,('e','9-'))]); kx.below_zero(B); before=[r['cells'][1]['num'] for r in B['rows']]; d=dict(tables=[A,B],spans=X); kx.join_tables(d)
    ok('brackets on the second page are read with the numbers of the first',before==[None,None] and len(d['tables'])==1 and [r['cells'][1]['num'] for r in d['tables'][0]['rows']]==['5','6','7','-8','-9'],[before,d['tables']])
json.dump(dict(checks=C),open(sys.argv[2],'w'),ensure_ascii=False,indent=1) if len(sys.argv)>2 else None
print('failed',sum(not c[1] for c in C),'of',len(C))
if os.environ.get('KEEP'): import shutil; [shutil.copy(f,os.environ['KEEP']) for f in os.listdir(D) if os.path.isfile(f) and f!='hd.md'] # E10 compares the citations of these files too; hd.md has 20,000 passages, whose vectors would take a quarter of an hour
