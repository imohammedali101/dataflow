#!/usr/bin/env bash
# Every functional test on the current images, in two lanes that do not disturb each other. Needs the saved test data (snap.sh save). args: folder for the logs, lanes (default: a b)
# Not included, because they need the computer for themselves: e11 (speed), e12 (10,000 files), e20 (hours).
set -uo pipefail; cd "$(dirname "$0")/.."; export MSYS_NO_PATHCONV=1 PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 LOG="$1"; mkdir -p "$LOG"; W="$(cygpath -m "$PWD/.." 2>/dev/null || echo "$PWD/..")"
t() { local n=$1 s=$SECONDS; shift; "$@" > "$LOG/$n.log" 2>&1; echo "$n exit $? $((SECONDS-s))s | $(grep -aE '^(failed|pass|[0-9]+ files)|failed [0-9]+ of' "$LOG/$n.log" | tail -1 | cut -c1-160)"; }
export TOKEN_PY="${TOKEN_PY:-python}"
a() {
  export KG_RATE=100000; bash tests/snap.sh load >/dev/null 2>&1; docker unpause kgt-gateway-1 2>/dev/null; bash tests/kgt.sh up -d --wait >/dev/null 2>&1
  t e2 timeout 900 python -u tests/e2_quality.py quality.json; t e8 timeout 600 python -u tests/e8_links_tables.py links_tables.json; t e15 timeout 600 python -u tests/e15_answers.py answers.json
  T=$(docker exec kgt-gateway-1 /kg user client | tail -1); docker exec kgt-gateway-1 /kg allow client bulk >/dev/null; KG_TOKEN=$T KG_URL=http://127.0.0.1:8801/mcp t e17 timeout 200 "$TOKEN_PY" tests/e17_client.py ../docs/plan/evidence/E17/client.json
  t e9 timeout 1500 python -u tests/e9_access.py access_1080.json 250; bash tests/snap.sh load >/dev/null 2>&1
  TEST_PAUSE=2500ms bash tests/kgt.sh up -d --wait >/dev/null 2>&1; t e9_race timeout 600 python -u tests/e9_race.py race.json; bash tests/snap.sh load >/dev/null 2>&1; bash tests/kgt.sh up -d --wait >/dev/null 2>&1
  docker exec kgt-gateway-1 /kg collection formats >/dev/null; for p in "kgt_files:/k:ro /k reading" "rfprobe_store:/store:ro /store/fix fix"; do set -- $p; docker run --rm --network none -e ORIGINALS=/originals -v kgt_data:/data -v kgt_originals:/originals -v $1 kg-core:dev python scan.py $2 formats D:/test/$3 >/dev/null; done
  t e10 timeout 1200 python -u tests/e10_citations.py citations.json 400; bash tests/snap.sh load >/dev/null 2>&1; bash tests/kgt.sh stop >/dev/null 2>&1
}
b() {
  unset KG_RATE
  t e23 docker run --rm --network none --user 0 --memory 3g -e KEEP=/keep -v kgt_files:/keep -v "$W:/work" -v kg_models:/models:ro kg-core:dev python /work/system/tests/e23_reading.py /work/system/importer /work/docs/plan/evidence/E23/reading.json
  t e32 docker run --rm --network none --user 0 --memory 2g -v "$W:/work" kg-core:dev python /work/system/tests/e32_rules.py /work/system/importer /work/docs/plan/evidence/E32/rules.json
  t e3 bash tests/e3.sh formats.json; t e18 bash tests/e18_hard.sh
  t e22 timeout 1500 python -u tests/e22_closed.py closed.json; KG_PROJECT=kgs KG_PORT=8805 t e19 timeout 900 python -u tests/e19_sections.py sections.json
  docker compose -p kge -f compose.yml down -v >/dev/null 2>&1; KG_PROJECT=kge KG_PORT=8803 KG_RATE=20 t e14 timeout 1700 python -u tests/e14_edges.py edges.json; KG_PROJECT=kge KG_PORT=8803 bash tests/kgt.sh stop >/dev/null 2>&1
  KG_PROJECT=kgr KG_PORT=8807 KG_RATE=100000 FROM=kgt bash tests/snap.sh load >/dev/null 2>&1; KG_PROJECT=kgr KG_PORT=8807 KG_RATE=100000 t e28 timeout 2400 python -u tests/e28_review.py review.json; KG_PROJECT=kgr KG_PORT=8807 bash tests/kgt.sh stop >/dev/null 2>&1
  docker compose -p kgo -f compose.yml down -v >/dev/null 2>&1 # e16 needs a clean installation
  docker run --rm --privileged alpine sh -c 'sync; echo 1 > /proc/sys/vm/drop_caches'; sleep 60 # the tests before leave gigabytes of copied files in the memory of Docker, and kg doctor rightly complains (P-048)
  t e16 timeout 1500 python -u tests/e16_ops.py ops.json
  docker compose -p kgf -f compose.yml down -v >/dev/null 2>&1; KG_PROJECT=kgf KG_PORT=8802 t e13 timeout 2400 python -u tests/e13_faults.py faults.json /store/faultfiles 60; KG_PROJECT=kgf KG_PORT=8802 bash tests/kgt.sh stop >/dev/null 2>&1
}
for l in ${2:-a b}; do $l & done; wait; echo done
