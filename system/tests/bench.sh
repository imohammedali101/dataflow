#!/usr/bin/env bash
# Shows where the time of a question goes on the large test library (project kgm). Nothing is left in the source folder.
set -euo pipefail; export MSYS_NO_PATHCONV=1; cd "$(dirname "$0")/.."; W="$(cygpath -m "$PWD" 2>/dev/null || pwd)"
docker run --rm --cpus 6 -e GOTOOLCHAIN=auto -e CGO_ENABLED=0 -e GOCACHE=/go/bc -e KG_BENCH=/data -e KG_QUESTIONS=/w/tests/data/real_questions.json -v "$W:/w:ro" -v kgm_data:/data -v kg_gocache:/go -w /w/gateway golang:1.25-bookworm sh -c "go test -run TestBench -v -o /tmp/kg.test -cpuprofile /tmp/cpu . && go tool pprof -top -nodecount=24 /tmp/cpu 2>/dev/null"
