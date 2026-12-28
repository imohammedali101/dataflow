"""Turns text into vectors with multilingual-e5-small. One model file for questions and passages, so both always fit together."""
import os
os.environ['ORT_DISABLE_TELEMETRY']='1' # this library reports usage to its maker unless told not to; the containers have no way out either
import numpy as np, onnxruntime as ort
import sentencepiece as sp
ort.disable_telemetry_events()
MODEL=os.environ.get('EMBED_MODEL','/models/e5-small/model_int8.onnx'); DIM=384; MAXTOK=512
class Embedder:
    def __init__(s,path=None,threads=None):
        path=path or MODEL; s.tk=sp.SentencePieceProcessor(os.path.join(os.path.dirname(path),'sentencepiece.bpe.model')) # 55 MB; the 'tokenizers' library needs 300 MB for the same result
        o=ort.SessionOptions(); o.intra_op_num_threads=threads or int(os.environ.get('EMBED_THREADS','2')); o.inter_op_num_threads=1; o.enable_cpu_mem_arena=False; o.enable_mem_pattern=False; o.add_session_config_entry('session.intra_op.allow_spinning','0') # idle threads sleep
        s.s=ort.InferenceSession(path,o,providers=['CPUExecutionProvider']); s.names=[i.name for i in s.s.get_inputs()]
    def ids(s,x):
        return ([0]+[i+1 if i else 3 for i in s.tk.encode(x)])[:MAXTOK-1]+[2] # the model counts tokens from one further than SentencePiece
    def run(s,I):
        m=max(map(len,I)); a=np.array([[1]*len(i)+[0]*(m-len(i)) for i in I],'i8'); y=np.array([i+[1]*(m-len(i)) for i in I],'i8'); x=dict(input_ids=y,attention_mask=a,token_type_ids=y*0)
        h=s.s.run(None,{k:x[k] for k in s.names})[0]; v=(h*a[...,None]).sum(1)/a.sum(1)[:,None]; return (v/np.linalg.norm(v,axis=1,keepdims=True)).astype('f4')
    def question(s,x): return s.run([s.ids('query: '+x)])[0]
    def passages(s,T,batch_tokens=1024):
        """Texts of similar length go together. A vector never depends on what else is in the batch beyond rounding."""
        I=[s.ids('passage: '+x) for x in T]; out=np.zeros((len(T),DIM),'f4'); J=[]
        def go():
            if J: out[J]=s.run([I[j] for j in J]); J.clear()
        for j in sorted(range(len(T)),key=lambda j:len(I[j])):
            if J and (len(J)+1)*len(I[j])>batch_tokens: go()
            J.append(j)
        go(); return out
