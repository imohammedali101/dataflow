#!/usr/bin/env bash
# Keeps a copy of the test data (project kgt), so that a test that destroys documents can be repeated in seconds. args: save | load
# FROM=kgt KG_PROJECT=kgr KG_PORT=8807 bash tests/snap.sh load  fills another test copy with the data saved from kgt
set -euo pipefail; export MSYS_NO_PATHCONV=1; cd "$(dirname "$0")/.."; P=${KG_PROJECT:-kgt}
c() { docker run --rm --network none -v "$1:/a:ro" -v "$2:/b" alpine sh -c 'rm -rf /b/* && cp -a /a/. /b/'; }
bash tests/kgt.sh stop >/dev/null 2>&1
for v in data originals; do if [ "$1" = save ]; then c "${P}_$v" "${P}_${SNAP:-snap}_$v"; else c "${FROM:-$P}_${SNAP:-snap}_$v" "${P}_$v"; fi; done
bash tests/kgt.sh up -d --wait 2>&1 | tail -1
