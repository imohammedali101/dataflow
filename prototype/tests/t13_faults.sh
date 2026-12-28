#!/usr/bin/env bash
# Kills services one after another during an import, then checks that nothing was lost, doubled or half published.
export MSYS_NO_PATHCONV=1; L=rfprobe-lab-1; P="docker exec $L python /work/prototype/tests/t13_faults.py"; F=/store/faultfiles
[ -n "$RESUME" ] || docker exec $L sh -c "rm -f /store/faults.json; python /work/prototype/fixtures/gen_bulk.py $F 40 77"
imp(){ docker exec $L python /work/prototype/extractor/importer.py $F 2 --workers 1 2>&1 | tail -2; }
B=$($P count); upto(){ for i in $(seq 200); do n=$($P count 2>/dev/null || echo 0); [ "${n:-0}" -ge "$((B+$1))" ] && return; sleep 1; done; }
$P user
first(){
imp > /tmp/imp1.log & I=$!
upto 4;  echo "kill ingestor at $n"; docker kill rfprobe-ingestor-1 >/dev/null; sleep 6; docker start rfprobe-ingestor-1 >/dev/null
upto 11; echo "kill embedding server at $n"; docker kill rfprobe-embed-1 >/dev/null; sleep 6; docker start rfprobe-embed-1 >/dev/null
upto 18; echo "kill search engine at $n"; docker kill rfprobe-es-1 >/dev/null; sleep 3; docker start rfprobe-es-1 >/dev/null
wait $I; cat /tmp/imp1.log
}
[ -n "$RESUME" ] || first
$P tally after_crashes; $P retry; { imp > /tmp/imp2.log; } & I=$!; sleep 1
B=$($P count); upto 3; echo "kill database at $n"; docker kill rfprobe-mysql-1 >/dev/null; sleep 2; $P down; docker start rfprobe-mysql-1 >/dev/null
wait $I; cat /tmp/imp2.log; for i in $(seq 40); do $P count >/dev/null 2>&1 && break; sleep 2; done
$P tally after_database_crash; for r in 1 2 3; do $P retry; imp; done; $P tally after_retry
$P quiet; imp; $P tally after_quiet_failure
$P answers /store/a1.json; $P lose; imp; $P tally after_index_loss; $P answers /store/a2.json; $P compare /store/a1.json /store/a2.json
$P report /work/docs/plan/evidence/T13/faults.json
