import json,collections,sys
N=json.load(open('../docs/plan/evidence/E02/'+sys.argv[1],encoding='utf8'))[0]['none']
g=collections.defaultdict(list)
for z in N: g[z[8] or z[5]+'/'+z[9]].append(z)
q=lambda v,p: sorted(v)[int((len(v)-1)*p)]
for k,v in sorted(g.items()): print(f'{k:26}',len(v),'close min/10%/50%/90%/max',*[round(q([z[7] for z in v],p),3) for p in(0,.1,.5,.9,1)],'| unknown words',sum(bool(z[3]) for z in v),collections.Counter(w for z in v for w in z[3] or []).most_common(6))
