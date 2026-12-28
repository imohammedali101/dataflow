#!/usr/bin/env bash
# Tests, compiles and packages the prototype gateway without installing Go on the host.
set -euo pipefail; export MSYS_NO_PATHCONV=1; cd "$(dirname "$0")"
docker run --rm --memory 1200m -e GOTOOLCHAIN=auto -e CGO_ENABLED=0 -e GOCACHE=/go/bc -v "$(cygpath -m "$PWD"):/src" -v rfprobe_gocache:/go -w /src golang:1.25-bookworm sh -c 'go vet . && go test . && go build -trimpath -ldflags=-s -o gateway.bin .'
docker build -q -t rfprobe-gateway:dev . ; rm -f gateway.bin
