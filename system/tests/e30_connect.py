"""E30: how good are the connections that a new document gets? Planted ones are searched for, and every connection that the system names is judged: is it true?
The truth is worked out from the invented company (office.py), not from the system. args: output name, seed, label. Needs the files of e29_agent.py fill."""
import re, collections
from kgt import *
from office import world
OUT,SEED,LAB=sys.argv[1],int(sys.argv[2]),sys.argv[3]; W=world(SEED); u=user('connect','office'); name=lambda p: p.rsplit('/',1)[-1]; F={name(x['path']):x for x in W['files'] if not x['closed']}
H=dict(sql("SELECT d.title,d.handle FROM docs d JOIN collections c ON c.id=d.collection WHERE c.name='office' AND d.active_version IS NOT NULL AND NOT d.deleted")); T={h:t for t,h in H.items()}; assert set(F)<=set(H),set(F)-set(H)
text={t:json.dumps(x['body'],ensure_ascii=False) for t,x in F.items()}; CODE=re.compile(r'(?:CT-\d{4}|INV|[A-Z]{3})-\d{2,5}'); BN=str.maketrans('০১২৩৪৫৬৭৮৯','0123456789')
codes={t:set(CODE.findall(text[t]+' '+t)) for t in F}; owns={t:set(CODE.findall(t+' '+str(F[t]['body'][0][1])+(str(F[t]['body'][1][1])[:40] if t.endswith('.docx') and re.search('[\u0980-\u09ff]',t) else ''))) for t in F}
P=collections.defaultdict(set); newer={}
for l in W['links']: P[l['kind']].add(frozenset((name(l['a']),name(l['b'])))); l.get('newer') and newer.__setitem__(frozenset((name(l['a']),name(l['b']))),name(l['newer']))
grp={t:F[t]['path'].split('/')[0] for t in F}; firm={t:{x for x in W['firms'] if x in text[t]+t} for t in F}
def true(k,a,b,d=None):
    p=frozenset((a,b)); same=p in P['duplicate']; ver=p in P['version']
    if k=='duplicate': return same
    if k in('version_of','near_duplicate','changed_copy'): return ver or same and k!='changed_copy'
    if k=='translation_of': return p in P['translation']
    if k=='references': return bool({'this document cites the other':codes[a]&owns[b],'the other document cites this':codes[b]&owns[a]}.get(d))
    if k=='shares_codes': return bool(codes[a]&codes[b])
    if k=='joins_table': return p in P['joins_table']
    if k=='conflicts_with': return p in P['conflict'] or ver
    if k=='changed_value': return ver
    if k=='shares_names': return bool(firm[a]&firm[b]) or None
    if k=='similar': return grp[a]==grp[b] or bool(firm[a]&firm[b]) or p in P['translation'] or bool(codes[a]&codes[b])
R={}; ms=[]
for t in F:
    for r in u('related',document=H[t]).get('related',[]):
        if r['document'] in T and T[r['document']] in F: R.setdefault((r['relation'],frozenset((t,T[r['document']]))),(t,T[r['document']],r))
    ms.append(u.ms)
want={'version':('version_of','changed_copy','near_duplicate'),'duplicate':('duplicate',),'references':('references','translation_of'),'translation':('translation_of',),'conflict':('conflicts_with',),'joins_table':('joins_table',)}
found={k:[sum(any((z,p) in R for z in want[k]) for p in S),len(S)] for k,S in P.items()}; found['translation (named as such)']=found.pop('translation')
bykind=collections.defaultdict(lambda:[0,0]); wrong=[]
for (k,p),(a,b,r) in R.items():
    v=true(k,a,b,(r.get('why') or {}).get('direction'))
    if v is None: continue
    bykind[k][1]+=1; bykind[k][0]+=v
    if not v: wrong.append([k,a,b,r.get('why')])
new=[0,0,0]
for p,x in newer.items():
    a,b=p; new[2]+=1; y=[r for (k,q),r in R.items() if q==p and 'newer' in (r[2].get('why') or {})]
    if y: t,o,r=y[0]; w=r['why']['newer']; new[0]+={'this':t,'other':o}.get(w)==x; new[1]+=w in('this','other') and {'this':t,'other':o}[w]!=x
o=dict(label=LAB,seed=SEED,documents=len(F),planted_found={k:f'{a}/{b}' for k,(a,b) in found.items()},named_and_true={k:dict(named=n,true=a,share=round(a/n,2)) for k,(a,n) in sorted(bykind.items())},newer_right=f'{new[0]}/{new[2]}',newer_wrong=new[1],related_ms=dict(p50=pct(ms,.5),p95=pct(ms,.95)),wrong=wrong[:40]); save('E30',OUT,o); print(json.dumps({k:v for k,v in o.items() if k!='wrong'},ensure_ascii=False,indent=1)); [print('NOT TRUE',*x) for x in wrong[:int(os.environ.get('SHOW','12'))]]
# the same connections, whatever the order in which the files come?
if os.environ.get('ORDERS'):
    import random
    def state(): return {(k,*sorted((a,b)),json.dumps(({'this':a,'other':b}.get(w.get('newer'),w.get('newer'))))) for a,b,k,w in ((a,b,k,json.loads(w)) for a,b,k,w in sql("SELECT x.title,y.title,l.type,l.why FROM links l JOIN docs x ON x.id=l.a JOIN docs y ON y.id=l.b"))}
    S=[state()]
    for i in range(int(os.environ['ORDERS'])):
        o=[r[0] for r in sql("SELECT path FROM imports")]; random.Random(i).shuffle(o); py("P=json.loads(sys.argv[1])\nwith tx(c):\n  c.execute('DELETE FROM links'); c.execute('DELETE FROM ft'); c.execute('DELETE FROM sig')\n  c.executemany(\"UPDATE imports SET step='found',prio=? WHERE path=?\",[(j-len(P)-1,p) for j,p in enumerate(P)])",json.dumps(o)); settle(); S.append(state())
    d=[sorted(S[0]^x) for x in S[1:]]; o=dict(json.load(open(f'{EV}/E30/{OUT}',encoding='utf8')),orders=len(S),links=len(S[0]),different_in_other_order=[len(x) for x in d],examples=[y for x in d for y in x][:10]); save('E30',OUT,o); print('orders',len(S),'links',len(S[0]),'different',o['different_in_other_order']); [print(' ',*x) for x in o['examples']]
