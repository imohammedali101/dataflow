"""E26, second part. Is a hidden code recognisable by time? The same codes, before and after the hidden documents are erased for good, against invented codes with as many readable codes that look alike.
args: rounds. Erases the collection sealed for good: use a copy (FROM=kgt KG_PROJECT=kgr KG_PORT=8807 SNAP=snap10 bash tests/snap.sh load)."""
from kgt import *
import random,re,statistics as st
N=int(sys.argv[1]); R=random.Random(5)
NAME=f'tim{int(time.time())}'
u=user(NAME,'bulk','s1','s2','s3','s4')
def codes(cols): return {c for t, in sql(f"SELECT h.search_text FROM chunks h JOIN docs d ON d.active_version=h.version JOIN collections c ON c.id=d.collection WHERE NOT d.deleted AND NOT d.restricted AND c.name IN({cols})") for c in re.findall(r'EQ-\d+',t)}
vis=codes("'bulk','s1','s2','s3','s4'"); hid=sorted(codes("'sealed'")-vis)
D='0123456789'
def near(c):
    k=c[3:]; o={k[:i]+d+k[i+1:] for i in range(len(k)) for d in D}|{k[:i]+k[i+1:] for i in range(len(k))}|{k[:i]+d+k[i:] for i in range(len(k)+1) for d in D}; o.discard(k); return sum('EQ-'+x in vis for x in o)
L={len(h) for h in hid}; byn={}
for l in L:
    for k in range(10**(l-4),10**(l-3)):
        c=f'EQ-{k}'
        if c not in vis and c not in hid and R.random()<.4: byn.setdefault((l,near(c)),[]).append(c)
pairs=[(h,R.choice(byn[len(h),near(h)])) for h in hid if byn.get((len(h),near(h)))]; print(len(vis),'readable codes,',len(hid),'hidden,',len(pairs),'pairs; alike',sorted({near(h) for h,_ in pairs}))
def run():
    a,b=[],[]
    for i in range(N):
        for h,v in R.sample(pairs,len(pairs)):
            for q,o in R.sample([(h,a),(v,b)],2): u('search',query=q); o.append(u.ms)
    d=[]; m=st.median(a)-st.median(b); z=a+b
    for _ in range(1000): R.shuffle(z); d.append(abs(st.median(z[:len(a)])-st.median(z[len(a):])))
    return dict(n=len(a),hidden=round(st.median(a),3),invented=round(st.median(b),3),difference=round(m,3),p=sum(x>=abs(m) for x in d)/1000)
print('before',run(),run())
H=[x[0] for x in sql("SELECT d.handle FROM docs d JOIN collections c ON c.id=d.collection WHERE c.name='sealed' AND NOT d.deleted")]
for h in H: kg('delete',h)
for h in H: kg('purge',h)
sh('docker','restart',P+'-gateway-1')
while not running(): time.sleep(.3)
u('search',query='EQ-1003'); print('erased',run(),run())
