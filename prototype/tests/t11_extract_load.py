"""Keeps two text-extraction workers busy, as in the first part of an import. Nothing is stored. Ends after argv[1] seconds."""
import sys,time,os,glob,random
sys.path.insert(0,'/work/prototype/extractor'); import kx
from concurrent.futures import ThreadPoolExecutor
F=[f for f in glob.glob('/store/bulk1000/**/*',recursive=True) if os.path.isfile(f) and not os.path.basename(f).startswith('_')]; random.Random(3).shuffle(F); end=time.time()+float(sys.argv[1]); n=[0]
def w(i):
    for f in F[i::2]:
        if time.time()>end: return
        kx.safe(f); n[0]+=1
with ThreadPoolExecutor(2) as e: list(e.map(w,range(2)))
print('files read',n[0])
