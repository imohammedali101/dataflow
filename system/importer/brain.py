"""Answers one kind of request for the gateway: the vector of a question, and its translation (Bangla to English or back) if the caller gave none.
Sees questions only, never documents. Always loaded, so that a question costs milliseconds."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import json, re, signal, tempfile, threading, time, unicodedata
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from embed import Embedder
import ctranslate2, sentencepiece as sp
class Indic:
    """IndicTrans2, distilled 200M (MIT). It reads and writes Bangla in Devanagari letters, which sit exactly 0x80 lower."""
    def __init__(s,d,src,dst,threads,pieces=None,beam=2):
        s.beam=beam; s.few=bool(pieces) # the model knows 122,672 word pieces of 22 languages; choosing only among the 23,000 that occur in Bangla text saves a third of the time
        if pieces:
            w=tempfile.mkdtemp(); V=json.load(open(d+'/target_vocabulary.json',encoding='utf8')); S=set(open(pieces,encoding='utf8').read().split('\n')); [os.symlink(f'{d}/{f}',f'{w}/{f}') for f in os.listdir(d)]
            keep=sorted(t for t in V if t in S or t in('<unk>','</s>') or len(t.strip('\u2581'))==1 and ('\u0900'<=t[-1]<='\u097f' or t[-1]<'\x7f')); open(w+'/vmap.txt','w',encoding='utf8').write('\t'+' '.join(keep)+'\n')
        s.m=ctranslate2.Translator(w if pieces else d,device='cpu',compute_type='int8',inter_threads=int(os.environ.get('BRAIN_INTER','3')),intra_threads=threads); s.a=sp.SentencePieceProcessor(d+'/model.SRC'); s.tag=[src,dst]; s.bn=dst=='ben_Beng'
    def __call__(s,x):
        x=SAME.sub(r'\1\1\1',x[:400]); x=PURE.sub(' ',unicodedata.normalize('NFC',x).translate(DIG)); x=re.sub(r'([।?!,;:()"])',r' \1 ',x); x=' '.join(''.join(chr(ord(c)-0x80) if '\u0980'<=c<='\u09ff' else c for c in x).split())
        r=s.m.translate_batch([s.tag+s.a.encode(x,out_type=str)+['</s>']],beam_size=s.beam,max_decoding_length=min(100,20+3*len(x.split())),repetition_penalty=1.2,use_vmap=s.few); y=''.join(r[0].hypotheses[0]).replace('\u2581',' ').strip()
        return ''.join(chr(ord(c)+0x80) if '\u0900'<=c<='\u097f' and c not in '।॥' else c for c in y) if s.bn else y
def translators(threads=int(os.environ.get('BRAIN_THREADS','1'))): # more threads for one translation do not help; three side by side do
    b=os.environ.get('TRANSLATORS','/models'); 
    def f(d,*t,**k):
        try: return Indic(f'{b}/{d}',*t,threads,**k)
        except Exception as e: print('no translator',d,type(e).__name__,flush=True) # search goes on without it
    return dict(bn=f('indic-bn-en','ben_Beng','eng_Latn',beam=1),en=f('indic-en-bn','eng_Latn','ben_Beng',pieces=os.path.join(os.path.dirname(os.path.abspath(__file__)),'en-bn.pieces.txt'))) # one candidate is as good as two into English, but not into Bangla (test E2)
DIG=str.maketrans('০১২৩৪৫৬৭৮৯','0123456789')
SAME=re.compile(r'(\S)\1{3,}') # a line of dashes would keep the translator busy for seconds
PURE=re.compile(r'(?=\S*[A-Za-z])(?=\S*\d)[-/A-Za-z0-9.,]+') # codes are never given to the translator: it changes digits
CODE=re.compile(r'[A-Za-z]*[-/A-Za-z0-9.,]*\d[-/A-Za-z0-9.,]*'); WORD=re.compile(r'[A-Za-z][A-Za-z-]+')
def names(q,t,extra=()):
    """Codes and numbers must survive a translation exactly, and so must English words inside a Bangla question. What the model lost is put back, and the owner's own words are added."""
    q=q.translate(DIG); bn=any('\u0980'<=c<='\u09ff' for c in q); keep=CODE.findall(q)+(WORD.findall(q) if bn else []); low=t.translate(DIG).lower(); return ' '.join([t]+[k for k in dict.fromkeys([x.strip('.,') for x in keep]+list(extra)) if k and k.lower() not in low])
def main():
    E=Embedder(threads=2); T=translators(); last=[0.]
    def touch(): E.question('warm'); [t(x) for t,x in((T['bn'],'এই পরীক্ষার ফলাফল কী ছিল?'),(T['en'],'What was the result of this test?')) if t]
    def keep():
        # Windows compresses memory that nobody uses for a while, and the next question would wait for it
        while True:
            time.sleep(45)
            if time.monotonic()-last[0]>45 and gate.acquire(blocking=False):
                try: touch()
                finally: gate.release()
    touch(); side=ThreadPoolExecutor(4)
    gate=threading.Semaphore(int(os.environ.get('BRAIN_TOGETHER','3'))); threading.Thread(target=keep,daemon=True).start()
    class H(BaseHTTPRequestHandler):
        protocol_version='HTTP/1.1'
        def log_message(s,*a): pass # questions are private: nothing is written down
        def reply(s,o,code=200): b=json.dumps(o,ensure_ascii=False).encode(); s.send_response(code); s.send_header('Content-Length',str(len(b))); s.end_headers(); s.wfile.write(b)
        def do_GET(s): s.reply(dict(ok=True,translators=[k for k,v in T.items() if v]))
        def do_POST(s):
            try:
                q=json.loads(s.rfile.read(min(int(s.headers['Content-Length']),1<<16))); x,t=str(q['q'])[:1500],str(q.get('t') or '')[:1500] # the model reads no more than 512 word pieces anyway
                if not gate.acquire(timeout=3.5): return s.reply(dict(error='busy'),503) # the gateway waits no longer than four seconds: work that nobody waits for is not begun
                try:
                    last[0]=time.monotonic()
                    v=side.submit(E.question,x); o=dict(t=t) # the question itself is worked out beside its translation
                    tr=T['bn' if sum('\u0980'<=c<='\u09ff' for c in x)>=sum('a'<=c<='z' for c in x.lower()) else 'en']
                    if not t and q.get('translate') and tr: o['t']=names(x,tr(x),[str(w)[:100] for w in q.get('words') or []][:20])
                    if o['t']: o['tv']=E.question(o['t']).tolist()
                    o['v']=v.result().tolist()
                finally: gate.release()
                s.reply(o)
            except Exception as e: s.reply(dict(error=type(e).__name__),500)
    class S(ThreadingHTTPServer): daemon_threads=True; request_queue_size=64; disable_nagle_algorithm=True
    H.wbufsize=-1; H.disable_nagle_algorithm=True
    signal.signal(signal.SIGTERM,lambda *a: os._exit(0)); print('brain ready',flush=True); S(('0.0.0.0',int(os.environ.get('BRAIN_PORT','9000'))),H).serve_forever()
if __name__=='__main__': main()
