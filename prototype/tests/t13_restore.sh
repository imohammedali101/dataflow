#!/usr/bin/env bash
# Restores a backup into a separate database with its own gateway, before and after replaying later restrictions.
set -e; export MSYS_NO_PATHCONV=1; P="docker exec rfprobe-lab-1 python /work/prototype/tests/t13_restore.py"
gw(){ docker rm -f rfprobe-gw-r >/dev/null 2>&1 || true; docker run -d --name rfprobe-gw-r --network rfprobe_internal --memory 128m -v rfprobe_runtime:/runtime:ro -e MYSQL_DSN="$(docker inspect rfprobe-gateway-1 --format '{{range .Config.Env}}{{println .}}{{end}}' | sed -n 's/^MYSQL_DSN=//p' | sed 's#/kg?#/kg_r?#')" rfprobe-gateway:dev >/dev/null; sleep 2; }
$P backup; $P change; $P restore; gw; $P check http://rfprobe-gw-r:8800 without_replay; $P replay; gw; $P check http://rfprobe-gw-r:8800 after_replay; $P report /work/docs/plan/evidence/T13/restore.json; docker rm -f rfprobe-gw-r >/dev/null
