"""Looks at the owner's folders again and again and takes new, changed, moved and removed files. The folders are mounted read-only.
FOLDERS is a list of [place in this container, collection, address on the owner's computer]."""
import json, os, signal, sys, time
from store import *
from scan import scan
EVERY=float(os.environ.get('LOOK_EVERY','5')); F=json.loads(os.environ['FOLDERS'])
def main():
    signal.signal(signal.SIGTERM,lambda *a: sys.exit(0)); c=connect(); said={}
    while True:
        longest=0
        for d,col,name in F:
            signal.alarm(7200); t=time.time(); why=''; r={}
            try:
                if not os.path.isdir(d) or not os.listdir(d) and one(c,'SELECT 1 FROM imports WHERE root=? AND NOT gone LIMIT 1',(name.replace('\\','/').rstrip('/'),)): why='the folder is empty or away; nothing was changed' # an unplugged disk looks like an empty folder
                else: r=scan(c,d,col,name,log=lambda *m: print(*m,flush=True)); why='the disk is almost full' if r.get('stopped') else ''
            except (Exception,SystemExit) as e: why=f'{type(e).__name__}: {e}'
            if any(r.get(k) for k in('new','changed','moved','missing')): print(time.strftime('%H:%M:%S'),name,{k:v for k,v in r.items() if v},flush=True)
            if said.get(name)!=why: note(c,'folder:'+name,problem=why); said[name]=why
            if not any(r.get(k) for k in('new','changed','moved','waiting')): longest=max(longest,time.time()-t) # copying new files does not count as looking
        time.sleep(max(EVERY,8*longest)) # at most a ninth of the time is spent looking
if __name__=='__main__': main()
