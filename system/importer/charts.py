"""Reads the values of drawn charts by measuring them: number labels on an axis give the scale, shapes give the values.
Works on shapes from a PDF. Charts that exist only as a picture were tried too and dropped: fewer than 95% of the values were right. If the scale or the shapes are not clear, it says nothing rather than guess."""
import re, statistics as st
import numpy as np
DIG=str.maketrans('০১২৩৪৫৬৭৮৯−–','0123456789--'); UNIT={'k':1e3,'K':1e3,'M':1e6,'B':1e9,'bn':1e9,'%':1,'':1}
def value(s):
    if re.search(r'(?<!\d)0,\d',s.translate(DIG)): return None # 0,25 is a quarter, not 25
    m=re.fullmatch(r'[^\w\s.-]{0,2}(-?(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?)\s?(k|K|M|B|bn|%|)',s.strip().translate(DIG).rstrip('-_|. ')); return float(m[1].replace(',',''))*UNIT[m[2]] if m else None
def fit(P):
    """Straight line through (position, value). The labels must lie on it almost exactly."""
    x,y=np.array([p[0] for p in P],float),np.array([p[1] for p in P],float); a,b=np.polyfit(x,y,1); r=np.abs(a*x+b-y).max(); return a,b,r/(y.max()-y.min() or 1)
def axes(W):
    """Number labels in one line, evenly spaced: candidates for a scale. W: [text,x0,y0,x1,y1], y grows downwards."""
    N=[(value(w[0]),w) for w in W]; N=[(v,w) for v,w in N if v is not None]; out=[]
    for key in((lambda w:w[3]),(lambda w:(w[1]+w[3])/2),(lambda w:w[1])):
        L=sorted(N,key=lambda t:key(t[1])); g=[]
        for t in L+[None]:
            h=(t[1][4]-t[1][2]) if t else 0
            if t and (not g or key(t[1])-key(g[-1][1])<=max(1.5,.35*h)): g.append(t); continue
            if len(g)>=3:
                P=sorted({((w[2]+w[4])/2,v) for v,w in g})
                for _ in range(3): # one label may be misread or belong to something else
                    if len(P)<3 or len({p[1] for p in P})<3: break
                    a,b,r=fit(P); step=[abs(q[0]-p[0]) for p,q in zip(P,P[1:])]
                    if r<.012 and min(step)>4 and max(step)<=2.2*min(step): out.append((a,b,P,[w for _,w in g])); break
                    if len(P)<4: break
                    e=[fit(P[:i]+P[i+1:])[2] for i in range(len(P))]; P.pop(int(np.argmin(e)))
            g=[t] if t else []
    return sorted(out,key=lambda o:-len(o[2]))
def words_joined(W,gap=.55):
    """Neighbouring words of one line become one label. A word may carry its base line and letter size; else its box is used."""
    out=[]; foot=lambda w:w[5] if len(w)>5 else w[4]; size=lambda w:w[6] if len(w)>5 else max(1,w[4]-w[2])
    for w in sorted(W,key=lambda w:w[1]):
        o=next((o for o in out if abs(foot(o)-foot(w))<.3*size(w) and .6<size(o)/size(w)<1.6 and -.2*size(w)<=w[1]-o[3]<gap*size(w)),None)
        if o: o[0]+=' '+w[0]; o[3]=max(o[3],w[3]); o[2]=min(o[2],w[2]); o[4]=max(o[4],w[4])
        else: out.append(list(w))
    return out
def near(c1,c2): return c1==c2 or c1 is not None and c2 is not None and len(c1)==len(c2) and max(abs(a-b) for a,b in zip(c1,c2))<.06
def nice(v,span):
    """No more digits than the measurement can carry: a thousandth of the scale."""
    import math
    k=-int(math.floor(math.log10(span/1000))) if span else 0; r=round(v,k); return ('%.*f'%(max(0,k),r)).rstrip('0').rstrip('.') if k>0 else str(int(r))
def turn(b): return [b[0],-b[4],-b[3],-b[2],-b[1]] # a quarter turn, so that lying bars become standing bars
def solve(W,R,L,tol=1.5,ticks=()):
    """W words, R filled rectangles (x0,y0,x1,y1,colour), L lines ([(x,y)],colour), ticks: heights of horizontal grid or tick lines.
    Returns None or {title, kind, series: {name: {category: value}}, box, n}"""
    best=None; J=words_joined(W); times=next((float(m[0].replace('−','-')) for w in W if (m:=re.fullmatch(r'1e[+−-]?\d{1,2}',w[0]))),1)
    sides=[x for x in axes(W) if len(x[2])>2]; g=sides and [min(w[1] for w in sides[0][3]),max(w[3] for w in sides[0][3])]
    if any(min(w[1] for w in x[3])>g[1]+30 and [p[1] for p in x[2]]!=[p[1] for p in sides[0][2]] or max(w[3] for w in x[3])<g[0]-30 and [p[1] for p in x[2]]!=[p[1] for p in sides[0][2]] for x in sides[1:]): return None # two scales: nobody can say which one a line belongs to
    for turned in(False,True):
        w,j,r,l=(W,J,R,L) if not turned else ([turn(x) for x in W],[turn(x) for x in J],[(-x[3],-x[2],-x[1],-x[0],x[4]) for x in R],[(sorted((-y,-x) for x,y in p),c) for p,c in L])
        for ax in axes(w)[:4]:
            o=one(w,j,r,l,ax,tol,turned,ticks if not turned else (),times)
            if o and (best is None or o['n']>best['n']): best=o
        if best: break
    if not best: return None
    b=best['box']; b=best['box']=[-b[3],-b[2],-b[1],-b[0]] if turned else b; cols=best.pop('cols'); name=legend(W,R,L,cols,tol)
    best['series']={name.get(i) or ('value' if len(cols)==1 else f'series {i+1}'):v for i,v in best['series'].items()}
    top=[w for w in W if w[4]<=b[1]+tol and w[4]>=b[1]-.45*(b[3]-b[1]) and w[1]>=b[0]-20*tol and w[3]<=b[2]+20*tol and value(w[0]) is None]; T=words_joined(top); best['title']=max(T,key=lambda t:(round(t[4]-t[2]),len(t[0])))[0] if T else None
    return best
def one(W,J,R,L,ax,tol,turned,ticks,times):
    a,b,P,used=ax
    if a>=0: return None # values must grow upwards
    ys=[p[0] for p in P]; lo,hi=min(ys),max(ys); H=hi-lo; span=abs(P[-1][1]-P[0][1]); right=max(w[3] for w in used); left=min(w[1] for w in used); U={tuple(w[1:5]) for w in used}; lh=st.median([w[4]-w[2] for w in used]) if not turned else st.median([w[3]-w[1] for w in used])
    off=[min(((t-y) for t in ticks),key=abs,default=99) for y in ys] # labels stand slightly beside their grid line; the lines are exact
    if len(ys)>=3 and max(off)-min(off)<.8*tol and abs(st.median(off))<.6*lh: b-=a*st.median(off)
    pos=lambda v:(v-b)/a; vals=[p[1] for p in P]; zero=pos(0) if min(vals)<=0<=max(vals) else None
    inside=lambda y: lo-.25*H<=y<=hi+.25*H
    big=[r for r in R if inside(r[1]) and inside(r[3]) and r[0]>=right-3*tol and r[2]-r[0]>1.2*tol]
    big=[r for r in big if not(r[3]-r[1]>.9*H and r[2]-r[0]>1.2*H)] # the background of the drawing
    out=None
    if len(big)>=2: # bars: rectangles that stand on one line
        edges=[round(r[3],1) for r in big]; base=max(set(edges),key=lambda e:(sum(abs(e-x)<=tol for x in edges),e)); on=[r for r in big if abs(r[3]-base)<=tol or abs(r[1]-base)<=tol and zero is not None and abs(zero-base)<.6*lh]
        w_=st.median([r[2]-r[0] for r in on]); on=[r for r in on if .6*w_<=r[2]-r[0]<=1.6*w_ and w_>r[2]-r[0]-1]; stack=[]; grown=True
        while grown: # bars that stand on other bars
            grown=False
            for r in big:
                if r not in on and r not in stack and any(abs(r[0]-q[0])<=tol and abs(r[2]-q[2])<=tol and abs(r[3]-q[1])<=tol for q in on+stack): stack.append(r); grown=True
        if len(on)>=2:
            if zero is not None and abs(zero-base)<.6*lh: b-=a*(base-zero) # the foot of the bars is exactly zero
            elif zero is not None: on=[] # rectangles that stand on nothing: not a bar chart
            val=lambda y:a*y+b
            out=[((r[0]+r[2])/2,val(r[1])-val(r[3]) if r in stack or stack else val(r[1] if abs(r[3]-base)<=tol else r[3]),r[4],r) for r in on+stack]; kind='bar'
    if not out: # lines with several corners inside the scale
        val=lambda y:a*y+b; out=[]; kind='line'
        for p,c in L:
            p=[q for q in p if inside(q[1]) and q[0]>=right-tol]
            if len(p)>=3 and max(q[1] for q in p)-min(q[1] for q in p)>2*tol and p[-1][0]-p[0][0]>.4*H and all(x[0]<y[0]+tol for x,y in zip(p,p[1:])): out+=[(x,val(y),c,(x,y,x,y)) for x,y in p]
        if turned: return None
    if len(out)<2: return None
    bx=[min(q[3][0] for q in out),min(q[3][1] for q in out),max(q[3][2] for q in out),max(q[3][3] for q in out)]; bottom=max(hi,bx[3]) if kind=='line' or zero is None else max(bx[3],zero)
    cols=[]
    for q in out:
        if not any(near(q[2],d) for d in cols): cols.append(q[2])
    if len(cols)>8: return None
    under=[w for w in J if tuple(w[1:5]) not in U and w[2]>=bottom-tol and w[2]<=bottom+max(16*tol,.3*H) and bx[0]-.5*H<(w[1]+w[3])/2<bx[2]+.5*H]
    if not under: return None
    y0=min(w[2] for w in under); under=[w for w in under if w[2]<=y0+(.8*lh if not turned else 4*tol)]; cen=lambda l:(l[1]+l[3])/2; under.sort(key=cen)
    gap=min([cen(q)-cen(p) for p,q in zip(under,under[1:])] or [1e9])
    if gap<2*tol or len({w[0] for w in under})<len(under): return None # M T W T F S S: two places with one name
    S={}; lost=0; seen=set()
    for x,v,c,_ in out:
        l=min(under,key=lambda l:abs(cen(l)-x)); d=abs(cen(l)-x); i=next(i for i,e in enumerate(cols) if near(c,e))
        if kind=='line':
            k=(i,l[0]); m=S.setdefault(i,{}).get(l[0])
            if d<=max(3*tol,.1*gap) and (m is None or d<m[1]): S[i][l[0]]=(v,d)
        elif d>.62*gap: lost+=1
        elif l[0] in S.setdefault(i,{}): return None # two shapes for one place: not understood
        else: S[i][l[0]]=(v,d)
    n=sum(map(len,S.values()))
    if n<2 or lost>.1*len(out) or kind=='line' and n<.7*len(under)*len(cols): return None
    if any(not(min(vals)-.3*span<=v<=max(vals)+.3*span) for d in S.values() for v,_ in d.values()): return None
    order=[w[0] for w in under]
    return dict(kind=kind if not turned else 'lying bar',series={i:{k:nice(d[k][0]*times,span*times) for k in order if k in d} for i,d in sorted(S.items())},cols=cols,n=n,box=[left,min(lo,bx[1]),max(bx[2],under[-1][3]),max(w[4] for w in under)])
def legend(W,R,L,cols,tol):
    """A small patch or line of the same colour with words right beside it."""
    J=words_joined(W); out={}
    for i,c in enumerate(cols):
        S=[(r[0],r[1],r[2],r[3]) for r in R if near(r[4],c) and r[2]-r[0]<45*tol and r[3]-r[1]<14*tol]+[(min(q[0] for q in p),min(q[1] for q in p),max(q[0] for q in p),max(q[1] for q in p)) for p,d in L if near(c,d) and max(q[0] for q in p)-min(q[0] for q in p)<45*tol]
        for s in S:
            m=[w for w in J if 0<w[1]-s[2]<14*tol and abs((w[2]+w[4])/2-(s[1]+s[3])/2)<4*tol and value(w[0]) is None]
            if m: out.setdefault(i,min(m,key=lambda w:w[1])[0])
    return out if len(set(out.values()))==len(out) else {}
def col(c):
    if c is None: return None
    c=tuple(float(x) for x in(c if isinstance(c,(tuple,list)) else (c,)) if isinstance(x,(int,float)))
    if len(c)==1: return c*3
    if len(c)==4: return tuple((1-x)*(1-c[3]) for x in c[:3])
    return c if len(c)==3 else None
def pdf_words(tp,h):
    """Words with the exact outline of their visible characters."""
    from pypdfium2 import raw as X
    out=[]; cur=None
    for i in range(tp.count_chars()):
        ch=chr(X.FPDFText_GetUnicode(tp.raw,i))
        if ch.isspace() or ch=='\0': cur=None; continue
        l,b,r,t=tp.get_charbox(i); t,b=h-t,h-b; _,lb,_,lt=tp.get_charbox(i,loose=True); s=abs(lt-lb) or 1
        if cur and l-cur[3]<.35*s and l>=cur[1]-1 and abs(cur[5]-lb)<.2*s: cur[0]+=ch; cur[2]=min(cur[2],t); cur[3]=max(cur[3],r); cur[4]=max(cur[4],b)
        else: cur=[ch,l,t,r,b,lb,s]; out.append(cur)
    return [w[:5]+[w[5],w[6]] for w in out]
def from_pdf(pg,tp):
    """Words, rectangles, lines and grid heights of one page: pg from pdfplumber, tp the text page from pdfium."""
    W=pdf_words(tp,float(pg.height)); R=[]; L=[]
    white=lambda c: c is None or min(c)>.97
    for r in pg.rects:
        c=col(r.get('non_stroking_color'))
        if r.get('fill') and not white(c): R.append((r['x0'],r['top'],r['x1'],r['bottom'],c))
    for q in pg.curves:
        p=q.get('pts') or []; X=[x for x,_ in p]; Y=[y for _,y in p]
        if len(p)>=4 and q.get('fill') and not white(col(q.get('non_stroking_color'))) and all(min(abs(x-min(X)),abs(x-max(X)))<.3 and min(abs(y-min(Y)),abs(y-max(Y)))<.3 for x,y in p): R.append((min(X),min(Y),max(X),max(Y),col(q.get('non_stroking_color'))))
        elif len(p)>=3 and q.get('stroke') and not q.get('fill'): L.append((p,col(q.get('stroking_color'))))
    seg={}
    for l in pg.lines: # some programs draw a curve as many single lines
        c=col(l.get('stroking_color')); 
        p=l.get('pts') or [(l['x0'],l['top']),(l['x1'],l['bottom'])]; seg.setdefault((c,round(l.get('linewidth') or 0,1)),[]).append(sorted(p))
    for (c,_),S in seg.items():
        S.sort(); chain=[]
        for s in S:
            if abs(s[0][0]-s[-1][0])<.2 and abs(s[0][1]-s[-1][1])>2: continue
            if chain and abs(chain[-1][0]-s[0][0])<.6 and abs(chain[-1][1]-s[0][1])<.6: chain.append(s[-1]); continue
            if len(chain)>=2: L.append((chain,c))
            chain=[s[0],s[-1]]
        if len(chain)>=2: L.append((chain,c))
    ticks=sorted({round(float(l['top']),1) for l in pg.lines if abs(l['top']-l['bottom'])<.3})
    return W,R,L,1.5,ticks
def text(o): return f"{(o['title']+': ') if o['title'] else ''}"+'\n'.join(f"{s}: "+'; '.join(f'{k} ≈ {v}' for k,v in d.items()) for s,d in o['series'].items())
