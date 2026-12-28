"""Mixed-format synthetic corpus with a built-in answer key: facts, questions in three language forms, planted links. Deterministic by seed."""
import csv,json,os,random,sys,io
import docx,pptx,xlsxwriter,weasyprint
BASE=int(os.environ.get('BASE','1000')); OUT,N,SEED=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]) if len(sys.argv)>3 else 11; R=random.Random(SEED); os.makedirs(OUT,exist_ok=True); KEY=dict(questions=[],links=[],files=0,groups={})
bnd=lambda n: f'{n:,}'.translate(str.maketrans('0123456789','০১২৩৪৫৬৭৮৯'))
SITES=[('Rangpur','রংপুর'),('Barishal','বরিশাল'),('Sylhet','সিলেট'),('Jashore','যশোর'),('Bogura','বগুড়া'),('Cumilla','কুমিল্লা'),('Mongla','মোংলা'),('Dinajpur','দিনাজপুর')]
THING=[('cold storage','হিমাগার'),('water pump','পানির পাম্প'),('generator','জেনারেটর'),('boiler','বয়লার'),('forklift','ফর্কলিফট'),('solar panel','সৌর প্যানেল'),('weighbridge','ওজন সেতু'),('conveyor belt','কনভেয়র বেল্ট')]
ATTR=[('annual maintenance budget','বার্ষিক রক্ষণাবেক্ষণ বাজেট','BDT','টাকা',(20000,990000)),('daily output','দৈনিক উৎপাদন','kg','কেজি',(200,9800)),('insured value','বীমাকৃত মূল্য','BDT','টাকা',(100000,9900000)),('running hours limit','চলার সময়সীমা','hours','ঘণ্টা',(500,9000))]
FILL_E=['Operators record the reading at the start of every shift and report unusual noise.','Spare parts are kept in the locked cabinet beside the control room.','The supervisor signs the log each evening before handover.','Visitors must wear helmets and stay behind the yellow line.','Cleaning is carried out after the last shift on Thursday.','Any damage must be photographed before repair begins.']
FILL_B=['প্রতিটি শিফটের শুরুতে অপারেটর পাঠ লিপিবদ্ধ করেন।','খুচরা যন্ত্রাংশ তালাবদ্ধ আলমারিতে রাখা হয়।','তত্ত্বাবধায়ক প্রতিদিন সন্ধ্যায় খাতায় স্বাক্ষর করেন।','দর্শনার্থীদের হেলমেট পরা বাধ্যতামূলক।','মেরামতের আগে ক্ষতির ছবি তুলতে হবে।']
CSS="<style>@page{size:A4;margin:18mm}body{font-family:'Noto Sans Bengali','Noto Sans'}td,th{border:1px solid #333;padding:3px}table{border-collapse:collapse}</style>"
def write(name,title,paras,table=None):
    p=os.path.join(OUT,name); e=name.rsplit('.',1)[1]; h=lambda x: x.replace('&','&amp;').replace('<','&lt;')
    if e in('pdf','html'):
        b=f'<h1>{h(title)}</h1>'+''.join(f'<p>{h(x)}</p>' for x in paras)+('<table>'+''.join('<tr>'+''.join(f'<{"th" if i==0 else "td"}>{h(str(c))}</{"th" if i==0 else "td"}>' for c in r)+'</tr>' for i,r in enumerate(table))+'</table>' if table else ''); s=f'<html><head><meta charset="utf-8">{CSS}</head><body>{b}</body></html>'
        weasyprint.HTML(string=s).write_pdf(p) if e=='pdf' else open(p,'w',encoding='utf8').write(s)
    elif e=='docx':
        d=docx.Document(); d.add_heading(title,1); [d.add_paragraph(x) for x in paras]
        if table: t=d.add_table(rows=0,cols=len(table[0])); [[setattr(c,'text',str(v)) for c,v in zip(t.add_row().cells,r)] for r in table]
        d.save(p)
    elif e=='pptx':
        d=pptx.Presentation()
        for i in range(0,len(paras),3): s=d.slides.add_slide(d.slide_layouts[1]); s.shapes.title.text=title if i==0 else f'{title} ({i//3+1})'; s.placeholders[1].text='\n'.join(paras[i:i+3])
        d.save(p)
    elif e=='md': open(p,'w',encoding='utf8').write(f'# {title}\n\n'+'\n\n'.join(paras)+('\n\n'+'\n'.join('| '+' | '.join(map(str,r))+' |'+('\n|'+'---|'*len(r) if i==0 else '') for i,r in enumerate(table)) if table else '')+'\n')
    elif e=='json': json.dump(dict(title=title,notes=paras),open(p,'w',encoding='utf8'),ensure_ascii=False)
    elif e=='csv':
        with open(p,'w',newline='',encoding='utf-8-sig') as f: csv.writer(f).writerows(table)
    elif e=='xlsx':
        w=xlsxwriter.Workbook(p); s=w.add_worksheet('Data'); [s.write_row(i,0,r) for i,r in enumerate(table)]; w.close()
    KEY['files']+=1
EXT=['pdf']*8+['docx']*4+['xlsx']*3+['csv']*2+['pptx']*1+['html']*1+['md']*1+['json']*1; i=0; used=set()
while KEY['files']<N:
    i+=1; s=R.choice(SITES); t=R.choice(THING); a=R.choice(ATTR); v=R.randrange(*a[4]); u=f'EQ-{BASE+i}'; e=R.choice(EXT); lang=R.choice(['en','en','bn','mix']); other=f'EQ-{BASE+R.randrange(1,i)}' if i>5 and R.random()<.25 else None
    if e in('xlsx','csv'):
        hdr=['Asset code','Site','Item',f'{a[0]} ({a[2]})','Inspector no']; rows=[hdr]; 
        for j in range(R.randrange(4,14)): x,y=R.choice(SITES),R.choice(THING); rows.append([f'{u}-{j+1:02}',x[1] if R.random()<.3 else x[0],y[0],R.randrange(*a[4]),R.randrange(10,99)])
        name=f'register_{u}.{e}'; write(name,'',[],rows); r=R.choice(rows[1:]); KEY['questions'].append(dict(q=f'What is the {a[0]} for asset {r[0]}?',file=name,must=[str(r[3]),r[0]],lang='en',type='table')); KEY['questions'].append(dict(op='sum',file=name,column=hdr[3],value=str(sum(x[3] for x in rows[1:])),type='calc')); continue
    fe=f'The {t[0]} {u} at the {s[0]} site has {("an" if a[0][0] in "aeiou" else "a")} {a[0]} of {v:,} {a[2]}.'; fb=f'{s[1]} কেন্দ্রের {t[1]} {u} এর {a[1]} {bnd(v)} {a[3]}।'
    paras=[fb if lang=='bn' else fe]+R.sample(FILL_B if lang=='bn' else FILL_E,3)+([fb] if lang=='mix' else [])+R.sample(FILL_B if lang!='en' else FILL_E,2)
    if other: paras.append(f'See also document {other} for the related unit.' if lang!='bn' else f'সংশ্লিষ্ট ইউনিটের জন্য নথি {other} দেখুন।')
    title=f'{t[0].title()} record {u}' if lang!='bn' else f'{t[1]} নথি {u}'; name=f'record_{u}.{e}'; write(name,title,paras)
    if other: KEY['links'].append([name,other,'references'])
    KEY['groups'].setdefault('|'.join((s[0],t[0],a[0])),[]).append([name,f'{v:,}',bnd(v)])
    m=[f'{v:,}' if lang!='bn' else bnd(v)]
    Q=KEY['questions']; Q.append(dict(q=f'{a[0]} of {u}',file=name,must=m,lang='en',type='exact_id')) if lang!='bn' else Q.append(dict(q=f'{u} এর {a[1]} কত?',file=name,must=m,lang='bn',type='exact_id'))
    if (s[0],t[0],a[0]) not in used:
        used.add((s[0],t[0],a[0])); g=(s[0],t[0],a[0]); Q.append(dict(q={'en':f'How much is the {a[0]} for the {s[0]} {t[0]}?','bn':f'{s[1]} এর {t[1]} এর {a[1]} কত টাকা বা পরিমাণ?','mix':f'{s[1]} site এর {t[0]} এর {a[0]} কত?'}[lang],file=name,must=m,lang=lang,type='semantic',group='|'.join(g)))
    if R.random()<.04 and KEY['files']<N: # a revised version under another file name, one number changed
        w=v+R.randrange(10,500); n2=name.replace('.','_v2.'); write(n2,title+' v2',[x.replace(f'{v:,}',f'{w:,}').replace(bnd(v),bnd(w)) for x in paras]); KEY['links'].append([name,n2,'version_of'])
    if R.random()<.02 and KEY['files']<N: n2='copy_of_'+name; write(n2,title,paras); KEY['links'].append([name,n2,'duplicate'])
json.dump(KEY,open(f'{OUT}/_key.json','w',encoding='utf8'),ensure_ascii=False); print(KEY['files'],'files',len(KEY['questions']),'questions',len(KEY['links']),'planted links')
