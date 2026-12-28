#!/usr/bin/env bash
# Second half of t13_faults.sh: quiet index failure, then loss and rebuild of the whole index of one domain.
export MSYS_NO_PATHCONV=1; L=rfprobe-lab-1; P="docker exec $L python /work/prototype/tests/t13_faults.py"; F=/store/faultfiles
imp(){ docker exec $L python /work/prototype/extractor/importer.py $F 2 --workers 1 2>&1 | tail -2; }
$P quiet; imp; $P tally after_quiet_failure
$P answers /store/a1.json; $P lose; imp; $P tally after_index_loss; $P answers /store/a2.json; $P compare /store/a1.json /store/a2.json
$P report /work/docs/plan/evidence/T13/faults.json
