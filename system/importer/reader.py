"""Reads files. One clean process loads every tool once, then copies itself for each file, so a file costs milliseconds
instead of a program start, and still gets a process of its own with limits on memory, time and output.
This program has no network, no database and no keys. It only sees the stored originals, read-only."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_THREAD_LIMIT']='1'
import gc, json, resource, select, shutil, signal, socket, struct, sys, tempfile, time
import kx, lxml.etree, openpyxl, pdfplumber, pptx, bs4, xlrd, PIL.Image, charset_normalizer, pypdfium2 # loaded once
SOCK=os.environ.get('READER_SOCK','/run/kg/reader.sock'); ROOT=os.environ.get('ORIGINALS','/originals')
MEM=int(os.environ.get('READER_MEM',str(1<<30))); WALL=int(os.environ.get('READER_WALL','200'))
mine=lambda pid: f'/tmp/read-{pid}' # every reading keeps its own scratch files, which go with it
def child(c):
    os.setsid()
    try: open('/proc/self/oom_score_adj','w').write('1000') # if memory runs out, this file loses, not the system
    except OSError: pass
    used=int(open('/proc/self/statm').read().split()[0])*4096
    for w,n in((resource.RLIMIT_AS,used+MEM),(resource.RLIMIT_CPU,WALL),(resource.RLIMIT_FSIZE,300<<20),(resource.RLIMIT_CORE,0)): resource.setrlimit(w,(n,n))
    c.settimeout(20); n=struct.unpack('>I',c.recv(4,socket.MSG_WAITALL))[0]; q=json.loads(c.recv(n,socket.MSG_WAITALL)); c.settimeout(None)
    if not(len(q['sha'])==64 and set(q['sha'])<=set('0123456789abcdef')): os._exit(3)
    p=f"{ROOT}/{q['sha'][:2]}/{q['sha']}"; tempfile.tempdir=mine(os.getpid()); os.makedirs(tempfile.tempdir,exist_ok=True); os.environ['TMPDIR']=tempfile.tempdir
    o=dict(pages=kx.pages(p)) if q['op']=='pages' else kx.extract(p,q['name'],q.get('part'))
    try: b=json.dumps(o,ensure_ascii=False,default=str,allow_nan=False)
    except ValueError: b=json.dumps(kx.clean(o),ensure_ascii=False,default=str)
    b=b.encode('utf8','replace'); c.sendall(b'OK'+struct.pack('>Q',len(b))+b)
def serve():
    if os.path.exists(SOCK): os.unlink(SOCK)
    l=socket.socket(socket.AF_UNIX); l.bind(SOCK); os.chmod(SOCK,0o660); l.listen(64); l.setblocking(False)
    r,w=os.pipe(); os.set_blocking(w,False); os.set_blocking(r,False); signal.set_wakeup_fd(w); signal.signal(signal.SIGCHLD,lambda *a: None); signal.signal(signal.SIGTERM,lambda *a: sys.exit(0))
    gc.collect(); gc.freeze(); kids={}; print('ready',flush=True)
    while True:
        signal.alarm(60) # if this loop ever stops turning, the system ends this process and Docker starts a new one
        select.select([l,r],[],[],1)
        try: os.read(r,4096)
        except BlockingIOError: pass
        while True:
            try: pid,st=os.waitpid(-1,os.WNOHANG)
            except ChildProcessError: break
            if pid==0: break
            if pid in kids:
                c,_=kids.pop(pid); shutil.rmtree(mine(pid),ignore_errors=True)
                try: os.killpg(pid,signal.SIGKILL)
                except (ProcessLookupError,PermissionError): pass
                try:
                    if st: c.settimeout(1); c.sendall(b'NO'+(b'time_limit' if os.WIFSIGNALED(st) and os.WTERMSIG(st) in(signal.SIGXCPU,signal.SIGKILL) else b'reader_stopped_%d'%st))
                except OSError: pass
                c.close()
        for pid,(c,end) in list(kids.items()):
            if time.monotonic()>end:
                try: os.killpg(pid,signal.SIGKILL)
                except ProcessLookupError: os.kill(pid,signal.SIGKILL)
        try: c,_=l.accept()
        except BlockingIOError: continue
        pid=os.fork()
        if pid==0:
            code=1
            try: signal.set_wakeup_fd(-1); signal.signal(signal.SIGCHLD,signal.SIG_DFL); signal.signal(signal.SIGTERM,signal.SIG_DFL); l.close(); c.setblocking(True); child(c); code=0
            except MemoryError: code=9
            except BaseException as e: print('reader:',type(e).__name__,flush=True)
            finally: os._exit(code)
        kids[pid]=(c,time.monotonic()+WALL+5)
class Gone(Exception): pass # the reading service is away; that says nothing about the file
def ask(op,sha,name='',part=None,wait=None):
    """Client side, used by the importer."""
    s=socket.socket(socket.AF_UNIX); s.settimeout(wait or WALL+20)
    try:
        s.connect(SOCK); b=json.dumps(dict(op=op,sha=sha,name=name,part=part)).encode(); s.sendall(struct.pack('>I',len(b))+b); h=s.recv(2,socket.MSG_WAITALL)
        if h==b'OK':
            n=struct.unpack('>Q',s.recv(8,socket.MSG_WAITALL))[0]; o=bytearray()
            if n>1<<30: raise Gone('too much')
            while len(o)<n:
                x=s.recv(min(1<<20,n-len(o)))
                if not x: break
                o+=x
            if len(o)==n: return json.loads(o)
            why='reader_stopped'
        elif h==b'NO': why=s.recv(100).decode()
        else: raise Gone('no answer')
    except (ConnectionError,FileNotFoundError,socket.timeout) as e: raise Gone(str(e))
    finally: s.close()
    why={'reader_stopped_2304':'memory_limit'}.get(why,why)
    return dict(format='?',rev=kx.REV,state='failed',reasons=[why],flags=[],units=[],spans=[],tables=[],charts=[],pictures=[],expected_units=0)
if __name__=='__main__': serve()
