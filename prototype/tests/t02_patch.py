"""T2: is the patch live, and does each leg do what it says? Talks to RAGFlow directly, inside the private network."""
import sys,json,os,requests
sys.path.insert(0,'/work/prototype/tests'); from mcpc import *
OUT=sys.argv[1]; c=db(); k=c.cursor(); H,ds=q(k,'SELECT d.api_key,c.rf_dataset FROM collections c JOIN domains d ON d.id=c.domain ORDER BY c.id LIMIT 1')[0]; docs=[x[0] for x in q(k,'SELECT v.rf_doc FROM docs d JOIN versions v ON v.id=d.active_version JOIN collections c ON c.id=d.collection WHERE c.rf_dataset=%s',ds)]; C=[]
def s(text,**k_):
    b=dict(dataset_ids=[ds],document_ids=docs,question=text,page=1,page_size=10,rerank_candidates_count=10,knn_top_k=10,knn_num_candidates=200,similarity_threshold=0.0,include_knowledge_compilation=False,**k_); r=requests.post('http://api:9380/api/v1/datasets/search',json=b,headers={'Authorization':'Bearer '+H},timeout=60).json(); return r.get('code'),[x.get('chunk_id') or x.get('id') for x in (r.get('data') or {}).get('chunks',[])],r.get('message')
ok=lambda n,v,i=None: C.append([n,bool(v),i])
a=s('pump',vector_only=True,lexical_only=True); ok('both flags together are refused, so the patch is live',a[0]!=0,a)
z='zxqv blorptang'; l=s(z,lexical_only=True); v=s(z,vector_only=True); ok('keyword leg finds nothing for invented words',l[0]==0 and l[1]==[],l); ok('vector leg still returns its nearest passages',v[0]==0 and len(v[1])==10,len(v[1]))
# a Bangla question whose answer exists only in English words, with one harmless shared word that pins the keyword filter elsewhere
R=[]
for t in ('How large is the electricity machine budget?','ঠান্ডা গুদামের যন্ত্রের খরচ কত','the lifting truck for pallets','সূর্যের আলো থেকে বিদ্যুৎ তৈরির যন্ত্র'):
    h,l,v=s(t),s(t,lexical_only=True),s(t,vector_only=True); R.append(dict(q=t,hybrid=len(h[1]),lexical=len(l[1]),vector=len(v[1]),vector_top5_missing_from_hybrid=len(set(v[1][:5])-set(h[1])),errors=[x[2] for x in(h,l,v) if x[0]!=0]))
ok('hybrid misses close passages that the vector leg returns',sum(x['vector_top5_missing_from_hybrid'] for x in R)>0,R)
other=q(k,'SELECT v.rf_doc FROM docs d JOIN versions v ON v.id=d.active_version JOIN collections c ON c.id=d.collection WHERE c.rf_dataset=%s LIMIT 1',ds)[0][0]
def docof(**k_):
    b=dict(dataset_ids=[ds],document_ids=[other],question='maintenance budget output site',page=1,page_size=20,rerank_candidates_count=20,knn_top_k=20,knn_num_candidates=200,similarity_threshold=0.0,include_knowledge_compilation=False,**k_); r=requests.post('http://api:9380/api/v1/datasets/search',json=b,headers={'Authorization':'Bearer '+H},timeout=60).json(); return {x.get('doc_id') or x.get('document_id') for x in r['data']['chunks']}
ok('the document filter holds on both legs',docof(vector_only=True)=={other} and docof(lexical_only=True)<={other},[docof(vector_only=True)=={other},len(docof(lexical_only=True))])
ok('the default call still works as before',s('pump')[0]==0)
json.dump(C,open(OUT,'w',encoding='utf8'),ensure_ascii=False,indent=1,default=str); [print(x) for x in C]
