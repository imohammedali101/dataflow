"""E9, second half: rights are taken away while an answer is on its way, and after the last right is gone. The gateway must run with TEST_PAUSE=2500ms.
Every way of taking a right away x search, fetch, related, table_query. The change is made after the request began and before its answer leaves. args: output name"""
import threading
from kgt import *
settle(); C=[]
def ok(n,v,i=None): C.append([n,bool(v),i]); print('ok  ' if v else 'FAIL',n,'' if v else i,flush=True)
kg('group','racers',check=False); D=sql("SELECT d.handle,d.title,(SELECT substr(search_text,1,90) FROM chunks WHERE version=d.active_version AND i=0) FROM docs d JOIN collections c ON c.id=d.collection AND c.name='bulk' WHERE d.active_version IN(SELECT version FROM tabs) AND NOT d.deleted AND NOT d.restricted ORDER BY d.id LIMIT 60"); ids=dict(l.split('\t') for l in kg('cite-all').splitlines()); V=dict(sql("SELECT handle,active_version FROM docs WHERE active_version IS NOT NULL"))
u=user('racer'); n=0
ways=dict(revoke=(lambda h: kg('allow','racer','doc:'+h),lambda h: kg('revoke','racer','doc:'+h)),
 deny=(lambda h: kg('allow','racer','doc:'+h),lambda h: kg('deny','racer','doc:'+h)),
 group=(lambda h: (kg('allow','@racers','doc:'+h),kg('member','racer','racers')),lambda h: kg('member-remove','racer','racers')),
 delete=(lambda h: kg('allow','racer','doc:'+h),lambda h: kg('delete',h)),
 lock=(lambda h: kg('allow','racer','doc:'+h),lambda h: kg('lock')))
def one(w,tool,h,title,text):
    give,take=ways[w]; give(h); a=dict(search=dict(query=text),fetch=dict(evidence_id=ids[str(V[h])]),related=dict(document=h),table_query=dict(document=h,op='describe'))[tool]
    y=u(tool,**a); before=h in u.body.decode() or tool=='related' and 'error' not in y; out={}
    def ask(): t=time.time(); out['y']=u(tool,**a); out['b']=u.body.decode(); out['t']=time.time()-t
    t=threading.Thread(target=ask); t.start(); time.sleep(.12); t0=time.time(); take(h); took=time.time()-t0; t.join()
    leak=h in out['b'] or title in out['b'] or tool!='search' and 'error' not in out['y']; late=took<2.2; z=u(tool,**a); after=h in u.body.decode() or tool!='search' and 'error' not in z
    if w=='lock': kg('unlock')
    if w=='delete': kg('undelete',h)
    kg('revoke','racer','doc:'+h,check=False); kg('undeny','racer','doc:'+h,check=False); kg('member-remove','racer','racers',check=False); kg('revoke','@racers','doc:'+h,check=False)
    return before,leak,late,after
i=0
for w in ways:
    for tool in('search','fetch','related','table_query'):
        h,title,text=D[i%len(D)]; i+=1; b,leak,late,after=one(w,tool,h,title,text); ok(f'{w} during {tool}',b and not leak and not after,dict(found_before=b,leaked=leak,change_was_in_time=late,after=after))
        if not late: print('   note: the change took longer than the pause; this case shows only the state after')
x=u('list_documents'); ok('the last right is gone: nothing is left',x['total']==0,x['total'])
save('E09',sys.argv[1],dict(checks=C)); print('failed',sum(not c[1] for c in C),'of',len(C))
