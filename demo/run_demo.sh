#!/usr/bin/env bash
# Offline demo: no API key, no network. Replays the recorded Savant runs from results/.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."

echo "== 1. Recorded run twins3-en (English): where do failed attempts diverge from their successful twin? =="
python3 auditor/replay.py results/twins3-en
echo
echo "== 2. Same replay with one quote corrupted: the checker must reject it =="
python3 auditor/replay.py results/twins3-en --forge | tail -1
echo
echo "== 3. Earlier run twins2 (Russian-language answer) =="
python3 auditor/replay.py results/twins2
echo
echo "== 3b. Earlier run twins1: whole-corpus map of failure behaviors =="
python3 auditor/replay.py results/twins1
echo
echo "== 4. Shield report of the recorded field-analysis run (two layers, rescan must be 0) =="
python3 - <<'PY'
import json
s = json.load(open("results/ple-field/shield.json"))
print("layer A (rules) redactions:", {k: v for k, v in s["layer_a"].items() if v})
print("layer B (detect-secrets) findings before redaction:", s["layer_b"]["initial"], s["layer_b"]["counts"])
print("rescan after redaction:", s["rescan"], "status:", s["status"])
PY
