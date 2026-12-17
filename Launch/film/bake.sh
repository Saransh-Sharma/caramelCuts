#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p ../.work
rustc --edition 2024 -O room.rs -o ../.work/room
for name in booth desk; do
    if [[ "$name" == booth ]]; then effect='gblur=sigma=14:steps=3'; else effect='gblur=sigma=0.75'; fi
    ../.work/room "$name" | "${HYPERFRAMES_FFMPEG_PATH:-ffmpeg}" -v error -y -i pipe:0 -vf "$effect" -pix_fmt yuvj444p -q:v 1 -frames:v 1 "$name.jpg"
done
