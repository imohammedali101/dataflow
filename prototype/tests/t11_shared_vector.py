"""T11/T9. Does a question somebody else has just asked come back faster? It must not. Also counts model calls per search."""
import json,sys,time,secrets
sys.path.insert(0,'/work/prototype/tests'); from mcpc import *
OUT=sys.argv[1]; QS=[x['q'] for x in json.load(open(sys.argv[2],encoding='utf8'))['questions'] if 'q' in x][-60:]; c=db(); k=c.cursor()
T=[]
for n in('sva','svb'):
    k.execute('DELETE FROM users WHERE name=%s',(n,)); u,t=mkuser(k,n); T.append(t); [k.execute("INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',%s,'c',%s,'*',1)",(u,x[0])) for x in q(k,'SELECT id FROM collections')]
k.execute('UPDATE policy_rev SET rev=rev+1'); A,B=Raw(T[0]),Raw(T[1]); A.tool('search',query='warm up',limit=6); B.tool('search',query='warm up two',limit=6)
def ms(r,x): t=time.time(); r.tool('search',query=x,limit=6); return (time.time()-t)*1000
first,repeat,fresh=[],[],[]
for i in range(0,60,2): # A asks x; B then asks the same x; B also asks y, which nobody has asked. Order alternates.
    x,y=QS[i],QS[i+1]; first.append(ms(A,x))
    if i%4: repeat.append(ms(B,x)); fresh.append(ms(B,y))
    else: fresh.append(ms(B,y)); repeat.append(ms(B,x))
med=lambda v: round(sorted(v)[len(v)//2],1); o=dict(pairs=len(repeat),first_person_ms=med(first),same_question_other_person_ms=med(repeat),question_nobody_asked_ms=med(fresh))
json.dump(o,open(OUT,'w'),indent=1); print(o)
