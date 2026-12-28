"""E27: no program walks through a whole table for a single file. A missing index is invisible in a small library and costs seconds per file in a large one.
Start the test copy with TRACE_SCANS=500 and a library of some thousand files, then run this. It imports the folder given (default: 81 files of all kinds). args: output name, [folder of the test volume]"""
from kgt import *
import re
ONCE=('SELECT id FROM versions v WHERE state=\'writing\'',) # at the start of the program only
t0=time.strftime('%Y-%m-%dT%H:%M:%S',time.gmtime()); kg('collection',c:=f'plan{int(time.time())%10**6}'); print(take(sys.argv[2] if len(sys.argv)>2 else '/store/bench205',c,f'D:/{c}')); s=settle(); S=[]
for p in('importer','vectors'):
    for l in subprocess.run(['docker','logs','--since',t0+'Z',f'{P}-{p}-1'],capture_output=True,text=True,encoding='utf8').stdout.splitlines():
        m=re.match(r'SCAN (\d+) x (\d+) steps (\d+) ms \| (.*)',l)
        if m and not m[4].startswith(ONCE): S.append((p,*m.groups()))
n=sql('SELECT COUNT(*) FROM docs')[0][0]; save('E27',sys.argv[1],dict(documents=n,seconds=s,scans=S)); print(n,'documents,',s,'s; statements that walk through a whole table:',len(S)); [print(*x) for x in S]; sys.exit(bool(S))
