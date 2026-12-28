"""E5: values measured from drawn charts against the numbers that were drawn. args: seed, charts, output, mode(pdf|png|both)"""
import sys,os,random,json,io,re,collections,time
sys.path.insert(0,'/work/system/importer'); import charts, kx, pypdfium2
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, pdfplumber; from PIL import Image
seed,n,OUT,MODE=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3],sys.argv[4]; R=random.Random(seed); D='/tmp/charts'; os.makedirs(D,exist_ok=True)
CATS=[['Rangpur','Barishal','Sylhet','Jashore','Bogura','Cumilla','Mongla'],['2019','2020','2021','2022','2023','2024','2025'],['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug'],['Q1','Q2','Q3','Q4'],['Cold storage','Water pump','Boiler','Solar panel','Forklift']]; SER=['Budget','Actual','Forecast','Plan 2026']
def make(i):
    k=R.choice(['bar','bar','grouped','stacked','barh','line','lines']); c=R.choice(CATS); c=c[:R.randint(3,len(c))]; m={'bar':1,'barh':1,'line':1}.get(k) or R.randint(2,3); top=R.choice([1,20,100,950,5400,83000,2.6e6]); sty=R.choice(['default','ggplot','seaborn-v0_8-whitegrid','bmh','fivethirtyeight','classic'])
    V={SER[j]:[round(R.uniform(.08,1)*top,2 if top<200 else 0) for _ in c] for j in range(m)}; plt.style.use('default'); plt.style.use(sty); f,a=plt.subplots(figsize=(R.uniform(4.5,8),R.uniform(3,5))); x=range(len(c))
    if k=='barh': a.barh(c,V['Budget'],color=R.choice([None,'#336699','#cc4422']))
    elif k in('line','lines'):
        for s,v in V.items(): a.plot(c,v,label=s,marker=R.choice([None,'o']))
    elif k=='stacked':
        b=[0]*len(c)
        for s,v in V.items(): a.bar(c,v,bottom=b,label=s); b=[p+q for p,q in zip(b,v)]
    else:
        w=.8/m
        for j,(s,v) in enumerate(V.items()): a.bar([y+j*w for y in x],v,w*R.choice([1,.9]),label=s)
        a.set_xticks([y+w*(m-1)/2 for y in x]); a.set_xticklabels(c)
    if m>1: a.legend()
    t=R.choice(['Annual maintenance cost','Output per site','Insured value of equipment']); a.set_title(t); 
    if R.random()<.5: a.set_ylabel(R.choice(['Tk','units','tonnes']))
    if R.random()<.4: a.grid(True,axis='y' if k!='barh' else 'x')
    f.tight_layout(); f.savefig(f'{D}/{seed}_{i}.pdf'); f.savefig(f'{D}/{seed}_{i}.png',dpi=R.choice([100,130,160])); plt.close(f); return dict(kind=k,title=t,style=sty,cats=c,series=V)
def score(o,T,tol):
    if not o: return 0,0,0
    S=o['series']; good=tot=0; exp=sum(len(v) for v in T['series'].values()); scale=max(abs(x) for v in T['series'].values() for x in v)
    for s,d in S.items():
        w=T['series'].get(s) or (list(T['series'].values())[0] if len(T['series'])==1 else None)
        for c,v in d.items():
            tot+=1
            if w and c in T['cats'] and abs(float(v)-w[T['cats'].index(c)])<=tol*max(abs(w[T['cats'].index(c)]),.25*scale): good+=1
    return good,tot,exp
A=collections.defaultdict(lambda:[0]*5); bad=[]; ms=[]
for i in range(n):
    T=make(i)
    for m in(('pdf','png') if MODE=='both' else (MODE,)):
        t=time.time()
        if m=='pdf':
            with pdfplumber.open(f'{D}/{seed}_{i}.pdf') as p: o=charts.solve(*charts.from_pdf(p.pages[0],pypdfium2.PdfDocument(f'{D}/{seed}_{i}.pdf')[0].get_textpage()))
        else:
            im=Image.open(f'{D}/{seed}_{i}.png'); o=kx.picture_chart(im)
        ms.append(time.time()-t); g,k,e=score(o,T,.02 if m=='pdf' else .05)
        for key in((m,'all'),(m,T['kind'])): a=A[key]; a[0]+=1; a[1]+=bool(o); a[2]+=g; a[3]+=k; a[4]+=e
        if o is None or g<k: bad.append((m,i,T['kind'],T['style'],T['cats'],T['series'],o and o['series']))
r={f'{a}/{b}':dict(charts=v[0],answered=v[1],values_given=v[3],right=v[2],values_drawn=v[4]) for (a,b),v in sorted(A.items())}
json.dump(dict(seed=seed,seconds_each=round(sum(ms)/len(ms),2),results=r,wrong_or_silent=[b[:4] for b in bad]),open(OUT,'w'),indent=1); [print(k,v) for k,v in r.items()]
for b in bad[:int(os.environ.get('SHOW','6'))]: print(b)
