#!/usr/bin/env bash
# Run the agent fan-out across several concurrency levels and print each result block.
# Usage: ./run_sweep.sh <base_url> <api_key>
set -euo pipefail
BASE_URL="${1:?usage: run_sweep.sh <base_url> <api_key>}"
API_KEY="${2:?usage: run_sweep.sh <base_url> <api_key>}"
MODEL="${3:-Qwen/Qwen2.5-7B-Instruct}"
HERE="$(cd "$(dirname "$0")" && pwd)"

for C in 8 32 64 128; do
  echo "######## concurrency $C ########"
  python "$HERE/hermes_fanout.py" \
    --base-url "$BASE_URL" --api-key "$API_KEY" --model "$MODEL" \
    --concurrency "$C"
done
