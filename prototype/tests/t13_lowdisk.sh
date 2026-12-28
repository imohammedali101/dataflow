#!/usr/bin/env bash
# Import into an original-file store with room for only part of the files, then again with enough room.
export MSYS_NO_PATHCONV=1; L=rfprobe-lab-1; F=lowdisk3; E=/work/docs/plan/evidence/T13/lowdisk.json
docker exec $L sh -c "python /work/prototype/fixtures/gen_bulk.py /store/$F 24 93; ln -sfn /store /src"
W="$(cygpath -w "$PWD")"; docker inspect $L --format '{{range .Config.Env}}{{println .}}{{end}}' | grep -E 'PASSWORD|PYTHONUTF8' > "$1/lab.env"
q(){ docker exec $L python -c "
import sys,json,os; sys.path.insert(0,'/work/prototype/tests'); from mcpc import *
k=db().cursor(); P='/src/$F/%'; o=json.load(open('$E')) if os.path.exists('$E') and '$2'!='new' else {}
r=q(k,'SELECT i.step,i.err,COUNT(*),SUM(v.id IS NOT NULL),SUM(COALESCE(d.active_version=v.id,0)) FROM imports i LEFT JOIN versions v ON v.id=i.version LEFT JOIN docs d ON d.id=v.doc WHERE i.path LIKE %s GROUP BY 1,2',P)
o['$1']=[dict(step=a,reason=b,files=int(n),with_version=int(v or 0),active=int(x or 0)) for a,b,n,v,x in r]; json.dump(o,open('$E','w'),indent=1); print(json.dumps(o['$1']))"; }
docker run --rm --network rfprobe_internal --env-file "$(cygpath -w "$1/lab.env")" -e MIN_FREE=100000 --tmpfs /store:size=${2:-600k} -v rfprobe_store:/src -v "$W:/work:ro" rfprobe-lab:dev sh -c "python /work/prototype/extractor/importer.py /src/$F 2 --workers 1 2>&1 | tail -4; df -k /store | tail -1; cp -rn /store/. /src/"
rm -f "$1/lab.env"; q with_too_little_space new
# originals accepted by the small store were copied to the full one inside that container; now finish with room
docker exec $L python /work/prototype/extractor/importer.py /src/$F 2 --workers 1 2>&1 | tail -2
q after_space_was_freed
