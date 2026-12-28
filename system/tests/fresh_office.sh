#!/usr/bin/env bash
# A small empty copy (project kgo, port 8821) with nothing but the invented company of one seed. args: seed [version of the images, default dev]. For e29 and e30.
set -euo pipefail; cd "$(dirname "$0")/.."; export MSYS_NO_PATHCONV=1 PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 KG_PROJECT=${KG_PROJECT:-kgo} KG_PORT=${KG_PORT:-8821} KG_RATE=100000 KG_TAG=${2:-dev}
docker compose -p $KG_PROJECT -f compose.yml down -v >/dev/null 2>&1 || true
bash tests/kgt.sh up -d --wait 2>&1 | tail -1; python tests/e29_agent.py fill "$1"
