#!/usr/bin/env bash
# Writes down the exact state of the code and the images, so that every result can be assigned to it. args: output file
set -euo pipefail; cd "$(dirname "$0")/.."; export MSYS_NO_PATHCONV=1
{ docker image inspect kg-gateway:dev kg-core:dev --format '{{index .RepoTags 0}} {{.Id}}'
  find gateway importer ops kg.ps1 kg.cmd compose.yml -type f ! -path '*__pycache__*' ! -name '*.bin' ! -name '*.exe' | LC_ALL=C sort | while read -r f; do sha256sum "$f"; done; } > "$1"; sha256sum < "$1"
