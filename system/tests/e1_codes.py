"""E1: do the compact codes find the same passages as an exact comparison? Real passages (MIRACL, Bangla and English) and real questions of people, the same steps as the gateway:
one bit per direction for a first look, then the vectors in 8 bits. args: output file. Runs in the kg-core image."""
import sys,json,glob,time,numpy as np
sys.path.insert(0,'/work/system/importer'); from embed import Embedder
m=json.load(open('/work/system/gateway/e5-small.mean.json')); mean=np.array(m['mean'],'f4'); E=Embedder(threads=6); o={}; t=time.time(); V={}; Q={}
for L in('bn','en'):
    X=json.load(open(f'/store/eval/miracl_{L}.json',encoding='utf8')); V[L]=np.concatenate([np.load(f) for f in sorted(glob.glob(f'/store/eval/mass/{L}_[0-9]*0.npy'))]); assert len(V[L])==len(X['passages']); Q[L]=np.array([E.question(q) for _,q in X['questions']])
A=np.concatenate([V['bn'],V['en']]); I=np.clip(np.rint((A-mean)*m['scale']),-127,127).astype('i1'); S=np.packbits(I>0,axis=1).view(np.uint64); F=I.astype('f4'); print(len(A),'passages, questions',{k:len(v) for k,v in Q.items()},round(time.time()-t),'s',flush=True)
_,one,copy=np.unique(I,axis=0,return_index=True,return_inverse=True); same=one[copy.ravel()]; print(len(A)-len(one),'passages have the same vector as another one',flush=True) # equal passages are one passage
def top(x,k): return set(np.argsort(-x,kind='stable')[:k].tolist())
for name,q,sel in(('Bangla questions, Bangla passages',Q['bn'],slice(0,len(V['bn']))),('English questions, English passages',Q['en'],slice(len(V['bn']),None)),('all questions, all passages',np.concatenate([Q['bn'],Q['en']]),slice(None))):
    keep=np.arange(len(A))[sel]; keep=keep[same[keep]==keep]; f,s,a=F[keep],S[keep],A[keep]; r={}; exact=[]; full=0
    for x in q: y=f@np.rint(x*4096); e=top(y,10); exact.append((e,y)); full+=len(e&top(a@x,10))/10
    for look in(500,1000,3000,6000):
        n=0; whole=0; first=0; far=0
        for x,(e,y) in zip(q,exact):
            h=np.bitwise_count(s^np.packbits(x-mean>0).view(np.uint64)).sum(1); lim=np.partition(h,look-1)[look-1]; c=np.flatnonzero(h<=lim); g=set(c[np.argsort(-y[c],kind='stable')[:10]].tolist()); n+=len(g&e)/10; whole+=g==e; first+=int(np.argmax(y)) in g
        r[look]=dict(of_the_exact_top_ten=round(n/len(q),4),all_ten=round(whole/len(q),4),the_first=round(first/len(q),4))
    o[name]=dict(passages=len(f),questions=len(q),look=r,eight_bits_against_full_precision=round(full/len(q),4)); print(name,json.dumps(o[name]),round(time.time()-t),'s',flush=True)
json.dump(o,open(sys.argv[1],'w'),indent=1)
