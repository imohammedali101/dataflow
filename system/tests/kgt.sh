#!/usr/bin/env bash
# Starts a test copy of the system, separate from the real one: project kgt, port 8801, its own data.
set -euo pipefail; export MSYS_NO_PATHCONV=1 KG_PROJECT=${KG_PROJECT:-kgt} KG_PORT=${KG_PORT:-8801}; cd "$(dirname "$0")/.."
docker compose -f compose.yml "$@"
