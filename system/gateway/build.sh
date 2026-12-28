#!/usr/bin/env bash
# Tests and compiles the gateway without installing Go on this computer, then packs it into an image that holds nothing else.
set -euo pipefail; export MSYS_NO_PATHCONV=1; cd "$(dirname "$0")"
docker run --rm --memory 2g -e GOTOOLCHAIN=auto -e CGO_ENABLED=0 -e GOCACHE=/go/bc -v "$(cygpath -m "$PWD" 2>/dev/null || echo "$PWD"):/src" -v kg_gocache:/go -w /src golang:1.25-bookworm sh -c "${1:-go vet . && go test . && go build -trimpath -ldflags=-s -o kg.bin .}"
[ -n "${1:-}" ] || { docker build -q -t kg-gateway:dev -f Dockerfile . ; rm -f kg.bin; }
