#!/usr/bin/env bash
# Runs E18 in a container of its own. The data folder is a small disk in memory that can really be filled.
set -euo pipefail; export MSYS_NO_PATHCONV=1; cd "$(dirname "$0")/../.."; W="$(cygpath -m "$PWD" 2>/dev/null || pwd)"; mkdir -p docs/plan/evidence/E18
docker run --rm --init --network none --user 0 --memory 3500m --tmpfs /data:size=1200m --tmpfs /tmp:size=800m -v rfprobe_store:/store:ro -v kg_models:/models:ro -v "$W/system/tests:/t:ro" -v "$W/docs/plan/evidence/E18:/out" kg-core:dev python /t/e18_hard.py /out/hard.json
