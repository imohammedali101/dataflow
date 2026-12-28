"""Where does the right passage land (rank up to 20), by question type and mode? args: mode per_type"""
import sys,json,re; mode,N=sys.argv[1],int(sys.argv[2])
src=open('/work/prototype/tests/t07_t08_quality.py',encoding='utf8').read().split('fails=[]; import mcpc')[0].replace("'tq'",f"'tq_{mode}'")
sys.argv=['x','/store/bulk1000/_key.json','1','/dev/null','gateway']; exec(src)
import mcpc,random; mcpc.GW='http://gateway:8800' if mode=='gateway' else f'http://rfprobe-gw-{mode}:8800'
S={}; random.Random(9).shuffle(Q); out={}
for x in Q:
    t=x['type']+'/'+x['lang']; 
    if S.setdefault(t,0)>=N: continue
    S[t]+=1; h=judge(x,r.tool('search',query=x['q'],limit=20)['results']); out.setdefault(t,[]).append(h.index(True)+1 if True in h else 0)
print(mode,{t:dict(n=len(v),hit1=sum(z==1 for z in v),hit5=sum(0<z<=5 for z in v),hit20=sum(z>0 for z in v)) for t,v in sorted(out.items())})
