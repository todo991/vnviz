#!/usr/bin/env bash
# Toàn bộ bộ test: Python unit, Node unit, smoke test trình duyệt.
set -euo pipefail
cd "$(dirname "$0")/.."
if ls tests/test_*.py >/dev/null 2>&1; then python3 -m unittest discover -s tests -p 'test_*.py' -q; fi
if ls tests/*.test.js >/dev/null 2>&1; then node --test tests/*.test.js > /tmp/vnviz-node-test.log 2>&1 || { cat /tmp/vnviz-node-test.log; exit 1; }; grep -E '^# (pass|fail)' /tmp/vnviz-node-test.log; fi
PORT=8799
python3 -m http.server $PORT >/dev/null 2>&1 & SRV=$!
trap 'kill $SRV' EXIT
sleep 0.6
node tests/smoke.js "http://localhost:$PORT"
python3 build_single.py >/dev/null
node tests/single.js
