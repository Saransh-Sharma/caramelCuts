#!/bin/bash
cd "$(dirname "$0")" || exit 1
touch logs/PAUSE logs/PAUSE-SCORING
echo "The benchmark sweep will stop after the current recording or rating."
