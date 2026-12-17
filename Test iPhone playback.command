#!/bin/bash
# Run once on the paired iPhone with its existing Balanced-4D library.
set -euo pipefail
cd "$(dirname "$0")"
exec /usr/bin/python3 -B -u CaramelLab/Tools/campaign.py \
    --target iphone --model Balanced-4D --installed-models --suite playback-check \
    --schedule reference --playback adaptive "$@"
