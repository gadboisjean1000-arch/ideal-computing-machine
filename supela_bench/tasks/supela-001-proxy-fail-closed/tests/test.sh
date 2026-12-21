#!/usr/bin/env bash
set -uo pipefail

REWARD_FILE="${REWARD_FILE:-/logs/verifier/reward.txt}"
mkdir -p "$(dirname "${REWARD_FILE}")"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if command -v pytest >/dev/null 2>&1; then
    pytest -q "${SCRIPT_DIR}/test_outputs.py"
    STATUS=$?
else
    python3 -m unittest "${SCRIPT_DIR}/test_outputs.py" -v
    STATUS=$?
fi

if [ "${STATUS}" -eq 0 ]; then
    echo "1" > "${REWARD_FILE}"
else
    echo "0" > "${REWARD_FILE}"
fi

exit "${STATUS}"
