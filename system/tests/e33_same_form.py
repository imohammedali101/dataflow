"""E33: hundreds of papers of the same form that differ only in a name, a place or an amount: payslips, letters, receipts. A question for one of them must bring that one.
args: output name, seed, weights to compare (default: those of the program). Runs in a test copy: KG_PROJECT=kgm KG_PORT=8802. Papers are made here; names and amounts depend on the seed."""
import collections, random, re, tempfile
from kgt import *
OUT,SEED,W=sys.argv[1],int(sys.argv[2]),sys.argv[3:] or ['']; COL=f'form{SEED}'; V=f'{P}_form'
MAKE='''
import json,os,random,shutil,sys
R=random.Random(int(sys.argv[1])); shutil.rmtree('/e/f',ignore_errors=True); os.makedirs('/e/f'); os.chdir('/e/f'); K=[]
F="Rafiqul Karim Salma Nasrin Tanvir Farhana Jahid Mizan Rokeya Shahid Kamrul Nadia Imran Sumon Laila Habib Tahmina Arif Rubel Shirin Mahbub Parvin Sajid Lutfor Monira Babul Selina Zakir Nargis Faisal".split()
L="Hasan Hossain Akter Islam Rahman Chowdhury Sarkar Ahmed Begum Talukder Mondal Bhuiyan Khan Miah Das Sikder Molla Khatun Biswas Haque Patwary Gazi Mridha Howlader Majumder Bepari Fakir Laskar Dewan Mir".split() # the first 20 of both lists are the same names in the two scripts
FB="রফিকুল করিম সালমা নাসরিন তানভীর ফারহানা জাহিদ মিজান রোকেয়া শহীদ কামরুল নাদিয়া ইমরান সুমন লায়লা হাবিব তাহমিনা আরিফ রুবেল শিরিন".split()
LB="হাসান হোসেন আক্তার ইসলাম রহমান চৌধুরী সরকার আহমেদ বেগম তালুকদার মণ্ডল ভূঁইয়া খান মিয়া দাস শিকদার মোল্লা খাতুন বিশ্বাস হক".split()
J=['fitter','clerk','driver','nurse','guard','welder']; S=['Rangpur','Bogura','Sylhet','Mongla','Jashore']; bn=lambda n: f'{n:,}'.translate(str.maketrans('0123456789','০১২৩৪৫৬৭৮৯'))
B=[(a,b) for a in FB for b in LB]; R.shuffle(B); taken={(F[FB.index(a)],L[LB.index(b)]) for a,b in B[:300]}; E=[(a,b) for a in F for b in L if (a,b) not in taken]; R.shuffle(E) # nobody has a paper in both languages
def put(n,t): open(n,'w',encoding='utf8').write(t); os.utime(n,(1.7e9,1.7e9))
def q(sort,lang,file,*Q): K.extend(dict(sort=sort,lang=lang,file=file,q=x) for x in Q)
for i in range(400): # payslips: a form with one line for each thing
    a,b=E[i]; n,g=R.randrange(15000,90000),R.randrange(900,9000); f=f'slip_{i:04}.txt'; put(f,f"Payslip for March 2026\\n\\nEmployee: {a} {b}\\nDesignation: {R.choice(J)}\\nSite: {R.choice(S)}\\nBasic pay: {n:,} BDT\\nProvident fund: {g:,} BDT\\nNet pay: {n-g:,} BDT\\n\\nThis payslip was made by a computer and needs no signature.\\n")
    if i%8==0: q('payslip, name','en',f,f'What is the net pay of {a} {b}?',f'{a} {b} provident fund',f'How much did {a} {b} get in March?')
    if i%8==1: q('payslip, amount','en',f,f'Whose net pay is {n-g:,} BDT?',f'who got {n-g} taka')
for i in range(300): # letters: whole sentences
    a,b=E[i+200]; d,m=R.randrange(3,30),R.randrange(5000,80000); f=f'letter_{i:04}.md'; put(f,f"# Leave and advance\\n\\nDear Sir or Madam,\\n\\n{a} {b} of the {R.choice(S)} site has asked for {d} days of leave from 4 May. An advance of {m:,} taka was approved on the same day.\\n\\nPlease inform the accounts office before the end of the month.\\n")
    if i%8==0: q('letter, name','en',f,f'How many days of leave did {a} {b} ask for?',f'advance approved for {a} {b}')
for i in range(300):
    a,b=B[i]; m=R.randrange(5000,80000); f=f'bn_{i:04}.txt'; put(f,f"বেতন বিবরণী, মার্চ ২০২৬\\n\\nকর্মচারী: {a} {b}\\nমূল বেতন: {bn(m)} টাকা\\nবাড়ি ভাড়া: {bn(m//3)} টাকা\\n\\nএই বিবরণী কম্পিউটারে তৈরি, স্বাক্ষরের প্রয়োজন নেই।\\n")
    if i%6==0: q('payslip, name','bn',f,f'{a} {b} এর মূল বেতন কত?',f'{a} {b}ের বাড়ি ভাড়া কত টাকা?')
    if i%6==1: q('payslip, amount','bn',f,f'কার মূল বেতন {bn(m)} টাকা?')
print(json.dumps(K,ensure_ascii=False))'''
sh('docker','volume','create',V); K=json.loads(sh('docker','run','--rm','-i','--network','none','--user','0','-v',V+':/e','rfprobe-lab:dev','python','-',str(SEED),inp=MAKE).splitlines()[-1])
kg('collection',COL) if [COL] not in sql('SELECT name FROM collections') else None
print(sh('docker','run','--rm','--network','none','-e','ORIGINALS=/originals','-v',P+'_data:/data','-v',P+'_originals:/originals','-v',V+':/e:ro','kg-core:'+os.environ.get('KG_TAG','dev'),'python','scan.py','/e/f',COL,f'D:/{COL}')); print('settled',settle(),'s')
u=user(COL,COL); D={}
for w in W:
    if w: # several settings inside the program
        t=tempfile.mkdtemp(); json.dump([dict(Q=k['q'],T='') for k in K],open(t+'/q.json','w',encoding='utf8')); json.dump([dict(Words=.3,Cover=.25,Rank=1,Exact=1,Pool=40,Both=True)|{a:float(b) for a,b in(y.split('=') for y in w.split(','))}],open(t+'/w.json','w'))
        sh('docker','run','--rm','--user','0','--network',P+'_inside','-v',P+'_data:/data','-v',t.replace('\\','/')+':/t','kg-gateway:dev','eval',COL,'/t/q.json','/t/w.json','/t/o.json'); H=[[h['T'].split('|')[0] for h in y['H']] for y in json.load(open(t+'/o.json',encoding='utf8'))[0]]
    else: H=[[e['title'] for e in u('search',query=k['q'],limit=10).get('results',[])] for k in K] # the real way in
    S=collections.defaultdict(lambda:[0,0,0]); bad=[]
    for k,h in zip(K,H):
        p=h.index(k['file'])+1 if k['file'] in h else 99
        for g in('all',k['lang']+', '+k['sort']): a=S[g]; a[0]+=1; a[1]+=p==1; a[2]+=p<=5
        p>1 and bad.append((p,k['q'],k['file'],h[:2]))
    D[w or 'program']=dict(result={g:dict(n=a,first=round(b/a,3),in5=round(c/a,3)) for g,(a,b,c) in sorted(S.items())},not_first=bad); print(w or 'program',{g:tuple(a) for g,a in sorted(S.items())},flush=True)
for b in bad[:8]: print(b)
save('E33',OUT,dict(seed=SEED,papers=1000,questions=len(K),settings=D))
