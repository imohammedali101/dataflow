"""Cuts the owner's isolated sections out of a reading. What cannot be placed with certainty never stays in the open part."""
import hashlib, json
from chunker import norm
from store import th
class Unclear(Exception): pass # its text goes on: the isolated section "NAME" ...
MOVED='is not where it was: say again where it is, with isolate'
DRAWN=('chart','picture')
def part(d,keep):
    """The document with only some of its pieces. Tables and pictures follow the pieces they belong to."""
    I=[i for i in range(len(d['spans'])) if i in keep]; new={o:n for n,o in enumerate(I)}; U={d['spans'][i]['u'] for i in I}; T=[]; again={}
    head={}
    for i,x in enumerate(d['spans']):
        if x['k']=='table_header': head[x['table']]=head.get(x['table'],False) or i in new
    for t in d['tables']:
        r=[]; bare=head.get(t['id'])==False; cols=[f'col{k+1}' for k in range(len(t['columns']))] if bare else t['columns'] # the headings stand in the other part
        for n,x in enumerate(t['rows']):
            if x['span'] not in new: continue
            gone=[k for k,c in enumerate(x['cells']) if 'up' in c and (bare if not c['up'] else t['rows'][n-c['up']]['span'] not in new)] # a name that was filled in from a row that is not here
            C=[dict(raw='',num=None) if k in gone else c for k,c in enumerate(x['cells'])]; r.append(dict(x,span=new[x['span']],cells=C))
            if bare or gone: again[x['span']]='; '.join(f"{a}: {c['raw']}" for a,c in zip(cols,C) if c['raw'].strip())
        if r: T.append(dict(t,rows=r,columns=cols))
    N={t['id']:n for n,t in enumerate(T)}; T=[dict(t,id=N[t['id']]) for t in T]; S=[dict(d['spans'][i],**({'labelled':again[i]} if i in again else {})) for i in I] # numbered anew: a gap would tell that something is missing
    for x in S:
        if 'table' in x and x['table'] in N: x['table']=N[x['table']]
        elif x['k']=='table_header': x['k']='text'; x.pop('table') # headings whose rows are all somewhere else
    P=[] if d['format']=='image' else [dict(x,span=new[x['span']]) for x in d.get('pictures',[]) if x['span'] in new] # the picture of a whole page shows every part of it
    return dict(d,spans=S,tables=T,pictures=P,charts=[],units=[{k:v for k,v in u.items() if k not in('cells','uncached','merged','hidden_rows')} for u in d['units'] if u['n'] in U])
def belongs(d,K):
    """Everything that goes with a piece of running text: its notes, comments, charts and pictures, and whatever stands at the same height of the same page."""
    X=d['spans']; K=set(K); hit=False; last=None; F=d['format']
    for i,x in enumerate(X): # hit: does the piece before, or any row of the table before, belong to it?
        if x.get('att'):
            if hit: K.add(i)
        else: t=x.get('table') if x['k'] in('row','table_header') else None; hit=i in K or hit and t is not None and t==last; last=t
    if F=='pdf':
        H={}
        for i in K:
            b=X[i]['loc'].get('bbox')
            if b: p=X[i]['u']; a=H.setdefault(p,[b[1],b[3]]); a[0]=min(a[0],b[1]); a[1]=max(a[1],b[3])
        if H:
            a,b=min(H),max(H); H={p:(H[p][0] if p==a and p in H else 0,H[p][1] if p==b and p in H else 1e9) for p in range(a,b+1)} # between its first and its last page all of the page belongs to it
            for i,x in enumerate(X):
                q=x['loc'].get('bbox'); h=H.get(x['u'])
                if h and q and (x['k'] in DRAWN or x['k'] in('row','table_header') or x['loc'].get('note')) and q[3]>h[0]+1 and q[1]<h[1]-1: K.add(i)
    elif F in('xlsx','pptx','xls'):
        U={X[i]['u'] for i in K}; K|={i for i,x in enumerate(X) if x['u'] in U and (x['k'] in DRAWN or x['k']=='note' or 'part' in x['loc'])}
    return K
def mark(t): return hashlib.sha256(norm(t).encode('utf8','replace')).digest()[:16].hex() # the same in admin.go, sum
def cut(d,S,sha):
    """sha: the file that was read. Returns what is left and, for each section, its part, its exact texts and the texts to look out for elsewhere.
    A changed file is cut again only if the section and the text just before and after it are exactly as they were; otherwise the owner must say again where it is."""
    X=d['spans']; H=['']+[th(norm(x['t'])).hex() for x in X]+['']; P=[]; out=[]
    label={u['n']:u.get('label') for u in d['units']}
    def only(t,a):
        at=[i for i in range(a,len(X)) if mark(X[i]['t'])==t]
        return at[0] if len(at)==1 else None
    for name,child,spec,seq in S:
        w=json.loads(spec)
        if seq:
            q=json.loads(seq); at=[i for i in range(len(H)-len(q)+1) if H[i:i+len(q)]==q]
            if len(at)!=1: raise Unclear(f'"{name}" {MOVED}')
            I=range(at[0],at[0]+len(q)-2)
        elif w.get('sha')!=sha: raise Unclear(f'"{name}" {MOVED}') # the owner has seen another version of this file, where a page number or a sentence may mean something else
        elif 'units' in w: I=[i for i,x in enumerate(X) if w['units'][0]<=x['u']<=w['units'][1]]
        else: i=only(w['from'],0); k=None if i is None else only(w['to'],i); I=[] if k is None else range(i,k+1)
        if not len(I): raise Unclear(f'"{name}" {MOVED}')
        a,b=min(I),max(I); K=set(range(a,b+1)); K=K if 'units' in w else belongs(d,K); K={i for i in K if not X[i].get('loose')}
        if d['format']=='xlsx': # charts elsewhere that show values of such a sheet, or of something that cannot be found
            own={label.get(X[i]['u']) for i in K}; K|={i for i,x in enumerate(X) if any(r in own or r not in label.values() for r in x.get('refs',()))}
        far={H[i+1] for i in K if len(X[i]['t'])>=40}; K|={i for i in range(len(X)) if H[i+1] in far} # the same sentence elsewhere in the file goes too
        P.append((name,child,K,json.dumps(H[a:b+3])))
    size={n:len(K) for n,_,K,_ in P}; owner={}
    for i in set().union(*(K for _,_,K,_ in P)): owner[i]=min((n for n,_,K,_ in P if i in K),key=lambda n:(size[n],n)) # one section inside another: the inner one keeps its text for itself
    for n,child,K,q in P:
        mine={i for i in K if owner[i]==n}
        if K and not mine: raise Unclear(f'"{n}" has no text of its own, because all of it belongs to another section: put it back with rejoin, or isolate something else')
        out.append((child,part(d,mine),q,[bytes.fromhex(h) for h in {H[i+1] for i in mine if len(X[i]['t'])>=40}],n))
    gone=set(owner)
    loose={i for i,x in enumerate(X) if x.get('loose')}-gone
    return dict(part(d,set(range(len(X)))-gone-loose),left_out=len(loose)),out
