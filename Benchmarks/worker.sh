#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.tools:/usr/bin:/bin:/usr/sbin:/sbin"
export PYTHONUNBUFFERED=1
# Yield GPU to the single, isolated set of native CLI timing runs.
while pgrep -f '^[^ ]*python[^ ]* -u Benchmarks/native.py' >/dev/null; do
    if test -e logs/PAUSE; then exit; fi
    sleep 5
done
if test -x Build/CaramelLab.app/Contents/MacOS/CaramelLab && ! test -f .lab/Benchmarks/package-cold/finished.json; then
    CARAMEL_LAB_HOME="$PWD/.lab" CARAMEL_MODEL_PATH="$PWD/Models/Balanced/Balanced-5" CARAMEL_JOB="package-cold" CARAMEL_MODEL="Balanced-5" CARAMEL_SUITE=cold CARAMEL_EXIT=1 \
      Build/CaramelLab.app/Contents/MacOS/CaramelLab >logs/package-smoke.log 2>&1 || echo "Check packaged app smoke log"
fi
exec /usr/bin/nice -n 10 .venv/bin/python -u Benchmarks/suite.py >>logs/sweep.log 2>&1
