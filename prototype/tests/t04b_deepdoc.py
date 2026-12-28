"""T4: RAGFlow's own scan reader (DeepDoc) on the same pages as Tesseract. Each page is an image-only PDF parsed by the built-in parser.
args: out pages"""
import sys,os,io,time,json,re
sys.argv=[sys.argv[0],sys.argv[1],'best_ordered',sys.argv[2]]; OUTF=sys.argv[1]
src=open('/work/prototype/tests/t04_ocr.py',encoding='utf8').read().split('jobs=[]')[0]; exec(src)
sys.path.insert(0,'/work/prototype/extractor'); sys.path.insert(0,'/work/prototype/tests'); import rf; from mcpc import *
k=db().cursor(); key=q(k,"SELECT api_key FROM domains WHERE name='locked'")[0][0]; a=rf.RF(key)
emb=q(k,'SELECT 1')and 'kg-embed@local@VLLM'
ds=a.call('POST','/datasets',json=dict(name=f'deepdoc-{int(time.time())}',embedding_model=emb,permission='me',parse_type=1,parser_id='naive',parser_config=dict(layout_recognize='DeepDOC',chunk_token_num=2048)))['id']; R={}
try:
    for kind in('en','bn','mixed'):
        for bad in(False,True):
            for i in range(int(sys.argv[3])):
                P,codes=page(kind,i); im=render(P,BF[i%len(BF)],LF[i%2],bad,i); b=io.BytesIO(); im.convert('L').save(b,'PDF',resolution=200.0)
                rid=a.call('POST',f'/datasets/{ds}/documents',files={'file':(f'{kind}{int(bad)}{i}.pdf',b.getvalue(),'application/pdf')})[0]['id']; t=time.time(); a.call('POST',f'/datasets/{ds}/documents/parse',json=dict(document_ids=[rid]))
                while True:
                    x=next(z for z in a.call('GET',f'/datasets/{ds}/documents',params=dict(page=1,page_size=100))['docs'] if z['id']==rid); s=str(x.get('ingestion_status') or '').upper()
                    if s in('COMPLETED','FAILED','STOPPED') or time.time()-t>240: break
                    time.sleep(.3)
                el=time.time()-t; C=a.call('GET',f'/datasets/{ds}/documents/{rid}/chunks',params=dict(page=1,page_size=100))['chunks'] if s=='COMPLETED' else []; o=nz(re.sub(r'@@[\d.\t-]+##','',' '.join(c['content'] for c in C))); g=nz(' '.join(P)); r=R.setdefault(f"{kind}|{'degraded' if bad else 'clean'}",[0,0,0,0,0,0,[]]); r[0]+=min(len(g),Lv.distance(g,o)); r[1]+=len(g); r[2]+=sum(c in o for c in codes); r[3]+=len(codes); r[4]+=el; r[5]+=1; r[6].append([s,o[:120],str(x.get('progress_msg',''))[-200:] if s!='COMPLETED' else ''])
            z=R[f"{kind}|{'degraded' if bad else 'clean'}"]; print(kind,bad,dict(cer=round(z[0]/z[1],4),codes=f'{z[2]}/{z[3]}',s_per_page=round(z[4]/z[5],1)),z[6][-1],flush=True)
finally: a.call('DELETE','/datasets',json=dict(ids=[ds]),ok=False)
json.dump({k_:dict(pages=v[5],cer=round(v[0]/v[1],4),codes_found=f'{v[2]}/{v[3]}' if v[3] else None,s_per_page_including_indexing=round(v[4]/v[5],1),samples=v[6]) for k_,v in R.items()},open(OUTF,'w',encoding='utf8'),ensure_ascii=False,indent=1)
