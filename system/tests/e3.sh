#!/usr/bin/env bash
# E3 in the test tools container, with the reading service of this code. args: output name
set -euo pipefail; export MSYS_NO_PATHCONV=1; cd "$(dirname "$0")/../.."; W="$(cygpath -m "$PWD" 2>/dev/null || echo "$PWD")"
docker run --rm -e TESS_BEST=/store/tessbest -e CODE=${CODE:-importer} --network none --memory 3g -v "$W:/work" -v rfprobe_store:/store:ro rfprobe-lab:dev bash -c "
mkdir -p /originals /run/kg /tmp/f; cp -r /store/fix/. /tmp/f/
cd /work/system/${CODE:-importer}; python reader.py & sleep 4; python /work/system/tests/e3_formats.py /tmp/f /work/docs/plan/evidence/E03/${1:-formats.json}"
