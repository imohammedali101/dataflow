#!/bin/sh
# Embedding speed for one model, English and Bangla, alone in Docker. args: gguf pooling
M=$1; P=$2; T=${3:-4}; trap "docker rm -f rfprobe-bench >/dev/null 2>&1" EXIT; docker rm -f rfprobe-bench >/dev/null 2>&1
docker run -d --rm --name rfprobe-bench --network rfprobe_internal --memory 1600m -v rfprobe_models:/models:ro ghcr.io/ggml-org/llama.cpp:server -m /models/$M --embedding --pooling $P --host 0.0.0.0 --port 80 -c 2048 -np 1 -b 1024 -ub 1024 -t $T >/dev/null
docker exec rfprobe-lab-1 python -c "
import requests,time
for _ in range(80):
    try:
        if requests.get('http://rfprobe-bench/health',timeout=2).ok: break
    except Exception: pass
    time.sleep(.5)
E='Clause 7.3 of the supply agreement requires that batch records are kept for six years and that pumps are inspected monthly. '*6
B='চুক্তি অনুযায়ী ব্যাচ রেকর্ড ছয় বছর সংরক্ষণ করতে হবে এবং প্রতি মাসে পাম্প পরিদর্শন করতে হবে। '*6
f=lambda x: requests.post('http://rfprobe-bench/v1/embeddings',json=dict(model='m',input=x)).json()
f('warm up'); r=dict(model='$M')
for n,x in (('en',E),('bn',B)):
    t=time.time(); k=sum(f(str(i)+x)['usage']['prompt_tokens'] for i in range(3)); a=time.time()-t; r[n]=dict(tokens=k//3,tok_s=round(k/a),chars_s=round(3*len(x)/a),s_per_passage=round(a/3,2))
q=[]
for i in range(8): t=time.time(); f('What is the vibration limit for pump EQ-10%d?'%i); q.append((time.time()-t)*1000)
r['query_ms']=[round(sorted(q)[4]),round(max(q))]; r['dims']=len(f('x')['data'][0]['embedding']); print(r,flush=True)"
docker stats --no-stream --format "memory {{.MemUsage}}" rfprobe-bench
