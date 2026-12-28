#!/bin/sh
# Passage-embedding speed by thread count. Stops the shared embedding server first so nothing else competes inside Docker.
M=${1:-qwen3-embedding-0.6b-q8_0.gguf}; P=${2:-last}
for t in 2 4 6 8; do
 docker run -d --rm --name rfprobe-bench --network rfprobe_internal --memory 1600m -v rfprobe_models:/models:ro ghcr.io/ggml-org/llama.cpp:server -m /models/$M --embedding --pooling $P --host 0.0.0.0 --port 80 -c 2048 -np 1 -b 1024 -ub 1024 -t $t >/dev/null
 docker exec rfprobe-lab-1 python -c "
import requests,time
for _ in range(60):
    try:
        if requests.get('http://rfprobe-bench/health',timeout=2).ok: break
    except Exception: pass
    time.sleep(.5)
T='Clause 7.3 of the supply agreement requires that batch records are kept for six years and that pumps are inspected monthly. '
f=lambda x: requests.post('http://rfprobe-bench/v1/embeddings',json=dict(model='m',input=x)).json()['usage']['prompt_tokens']
f('warm up'); t=time.time(); n=sum(f(str(i)+T*8) for i in range(3)); a=time.time()-t; q=[]
for i in range(6): t=time.time(); f('What is the vibration limit for pump EQ-10%d?'%i); q.append(time.time()-t)
print('threads $t','passage tok/s',round(n/a),'query ms median',round(sorted(q)[3]*1000),flush=True)"
 docker stop -t 1 rfprobe-bench >/dev/null
done
