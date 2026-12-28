"""T4 OCR accuracy: character error rate (CER) and code/number recall on rendered real text, clean and degraded."""
import sys,json,time,random,os,re,subprocess,tempfile,csv,io,unicodedata,duckdb
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from rapidfuzz.distance import Levenshtein as Lv
from concurrent.futures import ThreadPoolExecutor
OUT=sys.argv[1]; ENG=sys.argv[2].split(','); PAGES=int(sys.argv[3]); W=int(sys.argv[4]) if len(sys.argv)>4 else 1; BEST='/store/tessbest'
F='/usr/share/fonts/truetype/'; import glob
BF=[f for f in glob.glob(F+'**/*.ttf',recursive=True) if re.search(r'NotoSansBengali-Regular|NotoSerifBengali-Regular|Lohit-Bengali|[Mm]ukti[^B]*\.ttf|Likhan',f)][:5]; LF=[F+'noto/NotoSans-Regular.ttf',F+'noto/NotoSerif-Regular.ttf']
rnd=random.Random(5); D='/models/MIRACLReranking' if os.path.exists('/models/MIRACLReranking') else '/models/datasets/MIRACLReranking'
def passages(L,n): return [r[0].strip() for r in duckdb.sql(f"select text from '{D}/{L}-corpus/*.parquet' where length(text) between 250 and 420 order by md5(_id) limit {n}").fetchall()]
BNP,ENP=passages('bn',60),passages('en',60); BD=str.maketrans('0123456789','০১২৩৪৫৬৭৮৯')
def code(i): a=rnd.choice(['EQ','MG','PS','INV']); return f"{a}-{rnd.randrange(1000,9999)}"
def page(kind,i):
    if kind=='bn': return BNP[i*3:i*3+3],[]
    if kind=='en': return ENP[i*3:i*3+3],[]
    c=[code(i) for _ in range(4)]; n=[f'{rnd.randrange(10000,999999):,}'.translate(BD) for _ in range(4)]
    return [f'যন্ত্র নম্বর {c[k]} এর বার্ষিক রক্ষণাবেক্ষণ ব্যয় {n[k]} টাকা এবং Model {c[k][::-1][:4]} অনুমোদিত হয়েছে।' for k in range(4)]+[BNP[-1-i]],c+n
def render(P,bf,lf,bad,seed):
    im=Image.new('L',(1654,2339),255); d=ImageDraw.Draw(im); y=150; S=34
    B=ImageFont.truetype(bf,S,layout_engine=ImageFont.Layout.RAQM); L=ImageFont.truetype(lf,S,layout_engine=ImageFont.Layout.RAQM); f=lambda w: B if any('\u0980'<=c<='\u09ff' or c=='।' for c in w) else L; sp=10
    for p in P:
        x=150
        for w in p.split():
            wl=d.textlength(w,font=f(w))
            if x+wl>1500: x=150; y+=60
            d.text((x,y),w,font=f(w),fill=25,anchor='ls'); x+=wl+sp
        y+=90
    im=im.crop((0,0,1654,min(2339,y+80)))
    if bad:
        r=random.Random(seed); im=im.resize((im.width*3//4,im.height*3//4)).filter(ImageFilter.GaussianBlur(.8)).rotate(r.uniform(-1.2,1.2),fillcolor=245,resample=Image.BICUBIC); px=im.load()
        for _ in range(im.width*im.height//200): px[r.randrange(im.width),r.randrange(im.height)]=r.randrange(60,220)
    return im
def tess(im,lang,psm=3,best=False,tsv=False):
    with tempfile.NamedTemporaryFile(suffix='.png') as t:
        im.save(t.name); a=['tesseract',t.name,'-','-l',lang,'--psm',str(psm)]+(['--tessdata-dir',BEST] if best else [])+(['-c','tessedit_create_tsv=1'] if tsv else [])
        return subprocess.run(a,capture_output=True,env={**os.environ,'OMP_THREAD_LIMIT':'2'}).stdout.decode('utf8','replace')
def twopass(im,best=False):
    """Second look at doubtful words: each is read again on its own as English and as Bangla; the most confident reading wins."""
    out=[]; last=None
    for r in csv.DictReader(io.StringIO(tess(im,'ben+eng',3,best,True)),delimiter='\t',quoting=csv.QUOTE_NONE):
        if r['level']!='5' or not r['text'].strip(): continue
        w,c=r['text'],float(r['conf']); mixed=bool(re.search('[\u0980-\u09ff]',w)) and bool(re.search(r'[A-Za-z\]\[/|\\]',w))
        if c<75 or mixed:
            x,y,a,b=(int(r[k]) for k in('left','top','width','height')); cr=im.crop((max(0,x-8),max(0,y-8),x+a+8,y+b+8))
            for l in('eng','ben'):
                for q in csv.DictReader(io.StringIO(tess(cr,l,8,best,True)),delimiter='\t',quoting=csv.QUOTE_NONE):
                    if q['level']=='5' and q['text'].strip() and float(q['conf'])>c+5 and (l=='ben' or not re.search('[\u0980-\u09ff]',w) or mixed or re.fullmatch(r'[A-Z]{2,4}-?\d+|[A-Za-z]{3,}',q['text'])): w,c=q['text'],float(q['conf'])
        out.append(w)
    return ' '.join(out)
sys.path.insert(0,'/work/prototype/extractor'); import kx
E={'best_ordered':lambda im:' '.join(l['t'] for l in kx.ocr(im)),'fast_ordered':lambda im:' '.join(l['t'] for l in kx.ocr(im,best=False)),'fast':lambda im:tess(im,'ben+eng'),'fast_eng_only':lambda im:tess(im,'eng'),'best':lambda im:tess(im,'ben+eng',3,True),'fast_x1.5':lambda im:tess(im.resize((im.width*3//2,im.height*3//2),Image.LANCZOS),'ben+eng'),'fast_twopass':twopass,'best_twopass':lambda im:twopass(im,True)}
nz=lambda t: re.sub(r'\s+',' ',unicodedata.normalize('NFC',t).replace('\u200c','').replace('\u200d','')).strip()
jobs=[]
for kind in('en','bn','mixed'):
    for bad in(False,True):
        for i in range(PAGES):
            P,codes=page(kind,i); im=render(P,BF[i%len(BF)],LF[i%2],bad,i); jobs+=[(e,kind,bad,P,codes,im) for e in ENG if not(e=='fast_eng_only' and kind!='en')]
def run(j):
    e,kind,bad,P,codes,im=j; t=time.time(); o=nz(E[e](im)); s=time.time()-t; g=nz(' '.join(P)); return e,kind,bad,Lv.distance(g,o),len(g),sum(c in o for c in codes),len(codes),s
A={}
with ThreadPoolExecutor(W) as ex:
    for e,k,b,d,n,h,m,s in ex.map(run,jobs): a=A.setdefault(f"{e}|{k}|{'degraded' if b else 'clean'}",[0,0,0,0,0,0]); a[0]+=d; a[1]+=n; a[2]+=h; a[3]+=m; a[4]+=s; a[5]+=1
R={k:dict(pages=a[5],cer=round(a[0]/a[1],4),codes_found=f'{a[2]}/{a[3]}' if a[3] else None,s_per_page=round(a[4]/a[5],2)) for k,a in sorted(A.items())}
json.dump(dict(fonts=[os.path.basename(f) for f in BF],workers=W,results=R),open(OUT,'w'),indent=1)
for k,v in R.items(): print(k,v)
