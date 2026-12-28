"""T11. Search time in short blocks while an import runs. args: out label n  (appends one block; run it from a separate container)"""
import json,sys,time,os,threading
sys.path.insert(0,'/work/prototype/tests'); from mcpc import *
OUT,LAB,N,OFF=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]); QS=[x['q'] for x in json.load(open('/store/bulk1000/_key.json',encoding='utf8'))['questions'] if 'q' in x]; c=db(); k=c.cursor(); nm='tp'+str(os.getpid())+str(OFF); u,t=mkuser(k,nm)
[k.execute("INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',%s,'c',%s,'*',1)",(u,x[0])) for x in q(k,'SELECT id FROM collections')]; k.execute('UPDATE policy_rev SET rev=rev+1')
def user(qs,rec):
    r=Raw(t)
    for x in qs: a=time.time(); r.tool('search',query=x,limit=6); rec.append(round((time.time()-a)*1000))
one,three=[],[]; user(QS[OFF:OFF+N],one); T=[threading.Thread(target=user,args=(QS[OFF+N+i*(N//2):OFF+N+(i+1)*(N//2)],three)) for i in range(3)]; [x.start() for x in T]; [x.join() for x in T]
k.execute('DELETE FROM users WHERE id=%s',(u,)); k.execute('DELETE FROM grants WHERE stype="u" AND sid=%s',(u,)); o=json.load(open(OUT)) if os.path.exists(OUT) else []; o.append(dict(label=LAB,one_user=one,three_users=three)); json.dump(o,open(OUT,'w')); m=lambda v,p: sorted(v)[min(len(v)-1,int(len(v)*p))]; print(LAB,'one user',m(one,.5),m(one,.95),'three',m(three,.5),m(three,.95),flush=True)
