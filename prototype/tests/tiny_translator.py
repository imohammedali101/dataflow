"""A translator small enough for this laptop: Mozilla's models for Firefox (17 MB each, MPL 2.0), run with numpy alone.
A transformer with 6 layers that read and 2 layers with a simple memory (SSRU) that write. The file format is that of the program Marian."""
import struct
import numpy as np, sentencepiece as sp
class Tiny:
    def __init__(s,d):
        L=open(d+'/lex.bin','rb').read(); magic,_,s.first,_,a,n=struct.unpack_from('<6Q',L); assert magic==0xF11A48D5013417F5
        s.off=np.frombuffer(L,np.uint64,a,48).astype(np.int64); s.near=np.frombuffer(L,np.uint32,n,48+8*a) # for every word piece the ones that may translate it: only among those the next one is chosen
        s.v=sp.SentencePieceProcessor(d+'/vocab.spm'); s.end=s.v.eos_id(); p=read(d+'/model.bin'); s.E=p['Wemb']; s.b=p['decoder_ff_logit_out_b'][0]
        i=np.arange(128); s.P=np.concatenate([f(np.arange(600)[:,None]*np.exp(-i*np.log(10000)/127)) for f in(np.sin,np.cos)],1).astype(np.float32)
        lin=lambda k,W,b: (p[k+W],p[k+b][0]); norm=lambda k: (p[k+'_ln_scale'][0],p[k+'_ln_bias'][0])
        att=lambda k: (*[lin(k,'W'+x,'b'+x) for x in'qkvo'],norm(k+'Wo')); ffn=lambda k: (lin(k,'W1','b1'),lin(k,'W2','b2'),norm(k+'ffn'))
        s.enc=[(att(f'encoder_l{l}_self_'),ffn(f'encoder_l{l}_ffn_')) for l in range(1,7)]
        s.dec=[(p[f'decoder_l{l}_rnn_W'],lin(f'decoder_l{l}_rnn_','Wf','bf'),norm(f'decoder_l{l}_rnn_ffn'),att(f'decoder_l{l}_context_'),ffn(f'decoder_l{l}_ffn_')) for l in(1,2)]
    def __call__(s,text,most=100):
        ids=s.v.encode(text)[:400]+[s.end]; x=s.E[ids]*16+s.P[:len(ids)]
        for a,f in s.enc: x=ffn(attend(x,*keys(x,a),a),f)
        W=np.unique(np.concatenate([np.arange(s.first)]+[s.near[s.off[i]:s.off[i+1]] for i in set(ids)])); E,B=s.E[W],s.b[W]; K=[keys(x,d[3]) for d in s.dec]; C=[np.zeros((1,256),np.float32)]*2; out=[]; e=s.P[:1]
        for t in range(1,most):
            for l,(w,(wf,bf),n,a,f) in enumerate(s.dec):
                g=1/(1+np.exp(-(e@wf+bf))); C[l]=g*C[l]+(1-g)*(e@w); e=ffn(attend(norm(e+np.maximum(C[l],0),n),*K[l],a),f)
            i=int(W[(E@e[0]+B).argmax()])
            if i==s.end or len(out)>5 and out[-3:]==[i]*3: break # it can get caught in a loop
            out.append(i); e=s.E[i:i+1]*16+s.P[t:t+1]
        return s.v.decode(out)
def norm(x,n): x=x-x.mean(1,keepdims=True); return x*(1/np.sqrt((x*x).mean(1,keepdims=True)+1e-9))*n[0]+n[1]
def ffn(x,f): (a,b),(c,d),n=f; return norm(x+np.maximum(x@a+b,0)@c+d,n)
def keys(x,a): _,(k,b),(v,c),_,_=a; return (x@k+b).reshape(-1,8,32).transpose(1,2,0),(x@v+c).reshape(-1,8,32).transpose(1,0,2)
def attend(x,K,V,a):
    (q,b),_,_,(o,c),n=a; w=(x@q+b).reshape(-1,8,32).transpose(1,0,2)@K*(1/np.sqrt(np.float32(32))); w=np.exp(w-w.max(2,keepdims=True)); w/=w.sum(2,keepdims=True); return norm(x+(w@V).transpose(1,0,2).reshape(-1,256)@o+c,n)
def read(path):
    """Tables of the model as decimal numbers. Whole numbers of 8 bits are stored turned over, with their scale behind them."""
    b=open(path,'rb').read(); _,n=struct.unpack_from('<QQ',b); o=16; H=[struct.unpack_from('<4Q',b,o+32*i) for i in range(n)]; o+=32*n; N=[]; S=[]; p={}
    for h in H: N.append(b[o:o+h[0]].rstrip(b'\0').decode()); o+=h[0]
    for h in H: S.append(struct.unpack_from(f'<{h[2]}I',b,o)); o+=4*h[2]
    o+=8+struct.unpack_from('<Q',b,o)[0]
    for (_,kind,_,size),k,d in zip(H,N,S):
        m=int(np.prod(d))
        if kind==0x404: p[k]=np.frombuffer(b,np.float32,m,o).reshape(d)
        elif kind==0x4101 and 'Quant' not in k: a=np.frombuffer(b,np.int8,m,o).astype(np.float32)/struct.unpack_from('<f',b,o+m)[0]; p[k]=a.reshape(d) if k=='Wemb' else np.ascontiguousarray(a.reshape(d[::-1]).T)
        o+=size
    return p
