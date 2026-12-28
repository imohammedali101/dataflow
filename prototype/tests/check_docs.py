"""Checks the planning package: coverage, records, arithmetic, links, leftovers. Run from the project folder. Add --web to test external links."""
import re,os,sys,json,urllib.request
rd=lambda p: open(p,encoding='utf8').read(); D='docs/plan/'
F={n:rd(D+n) for n in('REQUIREMENTS_AND_DECISIONS.md','MASTER_DEVELOPMENT_PLAN.md','VALIDATION_AND_RELIABILITY_PLAN.md','IMPLEMENTATION_AGENT_PROMPT.md')}; F['README.md']=rd('README.md'); F['process.md']=rd('process.md')
req,mas,val=F['REQUIREMENTS_AND_DECISIONS.md'],F['MASTER_DEVELOPMENT_PLAN.md'],F['VALIDATION_AND_RELIABILITY_PLAN.md']; bad=[]; ok=[]
def chk(n,c,info=''): (ok if c else bad).append(n+(f': {info}' if info and not c else ''))
R=[f'R-{i:02d}' for i in range(1,31)]; Dn=[f'D-{i:02d}' for i in range(1,80)]; EE=(1,2,3,5,*range(8,35))
rows=lambda t,p: {m[1]:m[0] for m in re.finditer(r'^\| ('+p+r'-\d\d) \|.*$',t,re.M)}
rr=rows(req,'R'); dd=rows(req,'D'); mm=rows(mas,'R')
chk('every requirement defined',set(R)<=set(rr),set(R)-set(rr)); chk('every decision defined',set(Dn)<=set(dd),set(Dn)-set(dd)); chk('every requirement mapped to a phase and a test',set(R)<=set(mm) and all(re.search(r'\| [\dever][^|]*\| [^|]+\|$',x) for x in mm.values()),set(R)-set(mm))
used=set(re.findall(r'D-\d\d',''.join(mm.values()))); chk('decisions in the map exist',used<=set(dd),used-set(dd))
nod=[k for k,x in mm.items() if not re.search(r'D-\d\d',x)]; chk('requirements without a decision are only the record files',set(nod)<={'R-23','R-24'},nod)
chk('every decision has its present state',all(re.search(r'\| (?:\*\*)?(ADOPT|REPLACED|REJECT|DEFER|Closed)',x) for x in dd.values()),[k for k,x in dd.items() if not re.search(r'\| (?:\*\*)?(ADOPT|REPLACED|REJECT|DEFER|Closed)',x)]); chk('every decision names a test or reason',all(len([c for c in x.split('|') if c.strip()])>=6 for x in dd.values()),[k for k,x in dd.items() if len([c for c in x.split('|') if c.strip()])<6])
P=F['process.md']
for i in range(1,14):
    t=f'T{i}'; row=re.search(rf'^\| {t} .*$',P,re.M); chk(f'{t} in the process status with evidence',bool(row and f'evidence/T{i:02d}' in row[0]),row and row[0]); chk(f'{t} raw results exist',os.path.isdir(f'{D}evidence/T{i:02d}') and bool(os.listdir(f'{D}evidence/T{i:02d}'))); chk(f'{t} has a process entry',bool(re.search(rf'\b{t}\b',P.split('## Entries')[1]))); chk(f'{t} in the results table',bool(re.search(rf'^\| {t} ',val,re.M)))
for i in EE:
    t=f'E{i}'; row=re.search(rf'^\| {t} .*$',P,re.M); chk(f'{t} in the process status with evidence',bool(row and f'evidence/E{i:02d}' in row[0]),row and row[0]); chk(f'{t} raw results exist',os.path.isdir(f'{D}evidence/E{i:02d}') and bool(os.listdir(f'{D}evidence/E{i:02d}'))); chk(f'{t} in the results table',bool(re.search(rf'^\| {t} ',val,re.M)))
G=set(re.findall(r'^\| (G-[A-Z]+) \|',val,re.M)); ug=set(re.findall(r'G-[A-Z]{3,}',mas+val+F['IMPLEMENTATION_AGENT_PROMPT.md'])); chk('every gate used is defined',ug<=G,ug-G)
for n in range(1,14): chk(f'C-{n:02d} defined',f'| C-{n:02d} |' in mas)
for n,t in F.items(): chk(f'no unfilled marks in {n}','@@' not in t.replace('@@[','').replace('`@@','') if n!='process.md' else True,re.findall('@@\\w+@@',t))
# links
for n,t in F.items():
    base='' if '/' not in n and n in('README.md','process.md') else D; heads=lambda x: {re.sub(r'[^\w\- ]','',h.lower()).strip().replace(' ','-') for h in re.findall(r'^#+ (.*)$',x,re.M)}
    for u in re.findall(r'\]\(([^)\s]+)\)',t):
        if u.startswith('http'): continue
        p,_,a=u.partition('#'); q=os.path.normpath(os.path.join(base,p)) if p else None
        chk(f'link {n} -> {u}',(q is None or os.path.exists(q)) and (not a or a.startswith('L') or a in heads(rd(q) if q else t)))
# arithmetic
def add(a,b): X=[m for m in re.finditer(r'^\| (\d+) [A-Z][^|]*\| (\d+) \| (\d+) \|$',mas,re.M) if a<=int(m[1])<=b]; return len(X),sum(int(m[2]) for m in X),sum(int(m[3]) for m in X)
for m in re.finditer(r'^\| (\d+) [A-Z][^|]*\| (\d+) \| (\d+) \|$',mas,re.M):
    e=re.search(rf'### Phase {m[1]} .*?\| Effort \| (\d+)–(\d+) days',mas,re.S); chk(f'phase {m[1]} effort agrees',(e[1],e[2])==(m[2],m[3]),(e[1],e[2],m[2],m[3]))
for w,a,b in(('built',1,8),('open',9,11)): n,lo,hi=add(a,b); chk(f'effort {w}',n==b-a+1 and f'| **{lo}** | **{hi}** |' in mas,(n,lo,hi))
for n in range(1,13): x=re.search(rf'### Phase {n} (.*?)(?=\n### |\n## )',mas,re.S); chk(f'phase {n} complete',bool(x) and all(k in x[1] for k in('Goal, prerequisites','Files','Tests','Deliverables, commands','Risks, fallback, rollback','Effort')))
for m in re.finditer(r'^\| ([\d,]+) \| ([\d,]+) \| ([\d.]+) GB \| (\d+) h \|',mas,re.M):
    n,c=int(m[1].replace(',','')),int(m[2].replace(',','')); chk(f'{n} documents: passages',c==40*n); chk(f'{n} documents: codes and vectors',abs(float(m[3])-c*(384+48)/1e9)<=.006,c*432/1e9); chk(f'{n} documents: hours',abs(int(m[4])-c/11/3600)<=.6,c/11/3600)
json.dump(dict(passed=len(ok),failed=bad),open(D+'evidence/checks/check_docs.json','w'),indent=1); 
if '--web' in sys.argv:
    from concurrent.futures import ThreadPoolExecutor as E
    U=sorted({u.rstrip('.,') for t in F.values() for u in re.findall(r'https?://[^\s)>`"|]+',t) if not re.search(r'127\.0|localhost|<',u)})
    def g(u):
        try: return u,urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 link-check'}),timeout=25).status
        except Exception as e: return u,getattr(e,'code',repr(e)[:60])
    W=list(E(8).map(g,U)); json.dump(W,open(D+'evidence/checks/web_links.json','w'),indent=1); print(len(W),'web links; not 200:',[w for w in W if w[1]!=200])
print('passed',len(ok),'failed',len(bad)); [print(' -',b) for b in bad]
