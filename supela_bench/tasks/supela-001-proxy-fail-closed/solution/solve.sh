#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${TARGET_DIR:-/app}"

python3 "${SCRIPT_DIR}/solve_local.py" "${TARGET_DIR}"
