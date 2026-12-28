"""First searches after the model server, the front-end and the gateway were restarted. args: OUT"""
import sys,json,time; sys.path.insert(0,'/work/prototype/tests'); from mcpc import *
k=db().cursor(); k.execute("DELETE FROM users WHERE name='tc'"); u,t=mkuser(k,'tc'); k.execute("INSERT INTO grants(stype,sid,otype,oid,op,effect) VALUES('u',%s,'c',1,'*',1)",(u,)); k.execute('UPDATE policy_rev SET rev=rev+1'); r=Raw(t); ms=[]; t0=time.time()
while time.time()-t0<120:
    try: x=r.tool('search',query=f'daily output of the boiler in Mongla {len(ms)}',limit=6)
    except Exception: time.sleep(.2); continue
    if 'results' in x: ms.append(round(r.ms))
    else: time.sleep(.2)
    if len(ms)==1: ready=round(time.time()-t0,1)
    if len(ms)>=6: break
o=dict(seconds_until_first_answer=ready,first_answers_ms=ms); json.dump(o,open(sys.argv[1],'w'),indent=1); print(o)
