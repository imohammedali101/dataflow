"""Collects the separate candidate lists per question (keyword, vector, vector on Bangla documents only, vector on other documents only), then compares ways to merge them.
args: collect FILE per_type | compare FILE OUT"""
import sys,json,re,collections
MODE,F=sys.argv[1],sys.argv[2]; ARG=sys.argv[3]
if MODE=='collect':
    src=open('/work/prototype/tests/t07_t08_quality.py',encoding='utf8').read().split('fails=[]; import mcpc')[0].replace("'tq'","'tq_fus'"); sys.argv=['x','/store/bulk1000/_key.json','1','/dev/null','gateway']; exec(src)
    import random,requests; from concurrent.futures import ThreadPoolExecutor
    key,ds=q(k,'SELECT d.api_key,c.rf_dataset FROM collections c JOIN domains d ON d.id=c.domain WHERE c.id=1')[0]; cnt=collections.defaultdict(lambda:[0,0])
    for rid,t in q(k,"SELECT v.rf_doc,GROUP_CONCAT(ch.search_text SEPARATOR ' ') FROM docs d JOIN versions v ON v.id=d.active_version JOIN chunks ch ON ch.version=v.id WHERE d.collection=1 GROUP BY v.id"): cnt[rid]=[len(re.findall('[\u0980-\u09ff]',t)),len(re.findall('[A-Za-z]',t))]
    BN=[r for r,(b,e) in cnt.items() if b>=e]; EN=[r for r,(b,e) in cnt.items() if b<e]; print('docs bn',len(BN),'other',len(EN))
    ch={a:(b,c_) for a,b,c_ in q(k,'SELECT ch.rf_chunk,d.title,GROUP_CONCAT(s.txt SEPARATOR "\n") FROM chunks ch JOIN docs d ON d.active_version=ch.version JOIN spans s ON s.version=ch.version AND s.i BETWEEN ch.first_span AND ch.last_span WHERE d.collection=1 GROUP BY ch.rf_chunk,d.title')}
    st_={a:b for a,b in q(k,'SELECT ch.rf_chunk,ch.search_text FROM chunks ch JOIN docs d ON d.active_version=ch.version WHERE d.collection=1')}
    def call(text,docs,mode,n=40):
        r=requests.post('http://api:9380/api/v1/datasets/search',headers={'Authorization':'Bearer '+key},timeout=60,json={'dataset_ids':[ds],'document_ids':docs,'question':text,'page':1,'page_size':n,'rerank_candidates_count':n,'knn_top_k':n,'knn_num_candidates':200,'similarity_threshold':0.0,'include_knowledge_compilation':False,'highlight':False,mode+'_only':True}).json(); assert r['code']==0,r
        return [x.get('chunk_id') or x['id'] for x in r['data']['chunks']]
    S=collections.Counter(); random.Random(21).shuffle(Q); W=[]
    for x in Q:
        t=x['type']+'/'+x['lang']
        if S[t]<int(ARG): S[t]+=1; W.append(dict(x,n_=S[t]))
    M='\u241f?\u241f'
    def one(x):
        n=norm(x['q']); L=dict(lex=call(n,BN+EN,'lexical'),vec=call(M+n,BN+EN,'vector'),bn=call(M+n,BN,'vector'),en=call(M+n,EN,'vector')); ids=sorted(set(sum(L.values(),[]))); J=dict(zip(ids,judge(x,[dict(title=ch[i][0],text=ch[i][1]) for i in ids])))
        return dict(q=x['q'],type=x['type']+'/'+x['lang'],lists=L,right=[i for i in ids if J[i]],neutral=[i for i in ids if J[i] is None],part='tune' if x['n_']%2 else 'held_out',texts={i:st_[i] for i in set(sum([l[:10] for l in L.values()],[]))})
    with ThreadPoolExecutor(3) as ex: R=list(ex.map(one,W))
    json.dump(R,open(F,'w',encoding='utf8'),ensure_ascii=False); print(len(R),dict(S)); sys.exit()
R=json.load(open(F,encoding='utf8')); PART=sys.argv[4] if len(sys.argv)>4 else 'tune'; R=[r for r in R if r['part']==PART]
for r in R: r['lists']={n:[i for i in l if i not in set(r['neutral'])] for n,l in r['lists'].items()}
code=lambda r: bool(re.search(r'\b[A-Z]{1,6}-?\d{2,}',r['q'])); bnq=lambda s: len(re.findall('[\u0980-\u09ff]',s))>=len(re.findall('[A-Za-z]',s))
def fuse(W,K=60):
    s=collections.defaultdict(float)
    for w,l in W:
        for i,c in enumerate(l): s[c]+=w/(K+1+i)
    return sorted(s,key=lambda c:(-s[c],c))
def other(r): return r['lists']['en' if bnq(r['q']) else 'bn']
def same(r): return r['lists']['bn' if bnq(r['q']) else 'en']
V={'keyword only':lambda r:r['lists']['lex'],'vector only':lambda r:r['lists']['vec'],'A keyword+vector (now)':lambda r:fuse([(1,r['lists']['lex']),(1,r['lists']['vec'])]),'B half keyword':lambda r:fuse([(.5,r['lists']['lex']),(1,r['lists']['vec'])]),
 'C keyword+vector per language':lambda r:fuse([(1,r['lists']['lex']),(1,r['lists']['bn']),(1,r['lists']['en'])]),'D now + other language':lambda r:fuse([(1,r['lists']['lex']),(1,r['lists']['vec']),(1,other(r))]),'E now + other language x1.5':lambda r:fuse([(1,r['lists']['lex']),(1,r['lists']['vec']),(1.5,other(r))]),
 }
def slot(a,o,keep,n): return a[:keep]+[c for c in o if c not in a[:keep]][:n]+[c for c in a[keep:] if c not in [c for c in o if c not in a[:keep]][:n]]
for K in(2,5,10,20): V[f'K={K} keyword+vector']=lambda r,K=K:fuse([(1,r['lists']['lex']),(1,r['lists']['vec'])],K); V[f'K={K} half keyword']=lambda r,K=K:fuse([(.5,r['lists']['lex']),(1,r['lists']['vec'])],K); V[f'K={K} + other language, half']=lambda r,K=K:fuse([(1,r['lists']['lex']),(1,r['lists']['vec']),(.5,other(r))],K)
for K in(2,5,10): V[f'K={K} places 5-6 other language']=lambda r,K=K:slot(fuse([(1,r['lists']['lex']),(1,r['lists']['vec'])],K),other(r),4,2); V[f'K={K} place 5 other language']=lambda r,K=K:slot(fuse([(1,r['lists']['lex']),(1,r['lists']['vec'])],K),other(r),4,1)
for K in(2,5):
    base=lambda r,K=K:fuse([(1 if code(r) else .5,r['lists']['lex']),(1,r['lists']['vec'])],K)
    V[f'H K={K}, keyword half unless a code is asked']=base; V[f'I K={K}, H + places 5-6 other language']=lambda r,b=base:slot(b(r),other(r),4,2) if not code(r) else b(r); V[f'J K={K}, H + other language half']=lambda r,K=K:fuse([(1 if code(r) else .5,r['lists']['lex']),(1,r['lists']['vec']),(0 if code(r) else .5,other(r))],K)
T=sorted({r['type'] for r in R}); O={}
for n,f in V.items():
    z={}
    for t in ['all']+T:
        X=[r for r in R if t in('all',r['type'])]; h=[next((i+1 for i,c in enumerate(f(r)) if c in r['right']),0) for r in X]; z[t]=dict(n=len(X),hit1=round(sum(a==1 for a in h)/len(X),3),hit5=round(sum(0<a<=5 for a in h)/len(X),3),hit6=round(sum(0<a<=6 for a in h)/len(X),3),hit12=round(sum(0<a<=12 for a in h)/len(X),3))
    O[n]=z; print(f'{n:40}',' '.join(f"{t[:9]+t[-3:]}:{z[t]['hit1']:.2f}/{z[t]['hit5']:.2f}/{z[t]['hit6']:.2f}" for t in z))
json.dump(O,open(ARG,'w'),indent=1)
