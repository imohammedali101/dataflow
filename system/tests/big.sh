#!/usr/bin/env bash
# Quality, forged access, citations, plans, access and the referee with 10,000 files. Needs the saved test data snap10 (after e12: SNAP=snap10 bash tests/snap.sh save). args: folder for the logs. About 45 minutes.
set -uo pipefail; cd "$(dirname "$0")/.."; export MSYS_NO_PATHCONV=1 PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 KG_RATE=100000 KEYS="$(cygpath -m "$PWD" 2>/dev/null || echo "$PWD")/tests/data/keys" COLS=bulk,s1,s2,s3,s4; L="$1"; mkdir -p "$L"
t() { local n=$1 s=$SECONDS; shift; "$@" > "$L/$n.log" 2>&1; echo "$n exit $? $((SECONDS-s))s | $(grep -a 'failed\|^pass\|^wrong' "$L/$n.log" | tail -1 | cut -c1-200)"; }
SNAP=snap10 bash tests/snap.sh load
t e2 python -u tests/e2_quality.py quality_10k.json; t e26 python -u tests/e26_forged.py forged_10k.json; t e10 python -u tests/e10_citations.py citations_10k.json 400; unset COLS
TRACE_SCANS=500 bash tests/kgt.sh up -d --wait >/dev/null 2>&1; TRACE_SCANS=500 t e27 python -u tests/e27_plans.py plans.json; bash tests/kgt.sh up -d --wait >/dev/null 2>&1
t e9 python -u tests/e9_access.py access_10k.json 250; SNAP=snap10 bash tests/snap.sh load
t e24 python -u tests/e24_referee.py referee_10k.json 900 420 77; echo done
