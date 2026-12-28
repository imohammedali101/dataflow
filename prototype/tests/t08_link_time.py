"""T8/T12. Time of the linking step per waiting document, without storing anything (rolled back)."""
import sys,json,time,cProfile,pstats,signal
sys.path.insert(0,'/work/prototype/extractor'); sys.path.insert(0,'/work/prototype/tests'); import linker; from mcpc import *
c=db(); c.autocommit(False); k=c.cursor(); LIM=int(sys.argv[1]) if len(sys.argv)>1 else 20
class Slow(Exception): pass
def al(*a): raise Slow()
signal.signal(signal.SIGALRM,al); T=[]
for v,did,title in q(k,"SELECT v.id,v.doc,d.title FROM imports i JOIN versions v ON v.id=i.version JOIN docs d ON d.id=v.doc WHERE i.step='uploaded'"):
    sp=[dict(k=r[1],t=r[2],u=r[3]) for r in q(k,'SELECT i,kind,txt,unit FROM spans WHERE version=%s ORDER BY i',v)]; tb=[dict(id=r[0],columns=json.loads(r[1]),rows=json.loads(r[2])) for r in q(k,'SELECT t,cols,data FROM tabs WHERE version=%s',v)]
    p=cProfile.Profile(); t=time.time(); signal.alarm(LIM); p.enable(); f=None; slow=0
    try: f=linker.features(title,dict(tables=tb),sp); L=linker.link(k,did,v,f,None)
    except Slow: slow=1; L={}
    p.disable(); signal.alarm(0); s=time.time()-t; c.rollback(); T.append(s); print(v,title[:40],'spans',len(sp),'cells',f and len(f['cells']),'codes',f and len(f['codes']),'links',len(L),'STOPPED' if slow else '',round(s,2),'s',flush=True)
    if slow or s>5: pstats.Stats(p).sort_stats('tottime').print_stats(6); 
    if slow: break
