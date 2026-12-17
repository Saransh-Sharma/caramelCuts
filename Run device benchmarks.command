#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
for option in "$@"; do
    if [[ "$option" == "--dry-run" || "$option" == "--help" || "$option" == "-h" ]]; then
        exec /usr/bin/python3 -B -u CaramelLab/Tools/campaign.py "$@"
    fi
done
/usr/bin/python3 -B -u CaramelLab/Tools/campaign.py "$@"
if [[ -x .venv/bin/python ]]; then
    .venv/bin/python Reports/build.py
    .venv/bin/python Reports/rank.py
fi
