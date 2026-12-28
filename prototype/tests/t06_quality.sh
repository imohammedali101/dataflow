#!/bin/sh
# Retrieval quality for one embedding model. args: name gguf pooling query_prefix passage_prefix [threads]
N=$1; C=rfprobe-q-$N; docker rm -f $C >/dev/null 2>&1; trap "docker rm -f $C >/dev/null 2>&1" EXIT
docker run -d --rm --name $C --network rfprobe_internal --memory 1400m -v rfprobe_models:/models:ro ghcr.io/ggml-org/llama.cpp:server -m /models/$2 --embedding --pooling $3 --host 0.0.0.0 --port 80 -c 2048 -np 1 -b 2048 -ub 2048 -t ${6:-2} >/dev/null
docker exec rfprobe-lab-1 sh -c "for i in \$(seq 60); do curl -sf http://$C/health >/dev/null && break; sleep 1; done"
docker exec rfprobe-lab-1 python /work/prototype/tests/t06_embed.py "$N" "http://$C" "$4" "$5" /work/docs/plan/evidence/T06/same_set_$N.json 30 4
