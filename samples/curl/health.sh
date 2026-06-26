#!/usr/bin/env bash
# Usage: BASE_URL=http://localhost:8000 ./health.sh
set -euo pipefail
BASE_URL="${BASE_URL:-http://localhost:8000}"
echo "GET ${BASE_URL}/health"
curl -s "${BASE_URL}/health"
echo
