#!/bin/bash
# Recreate the verified baseline on an Apple Silicon Mac.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p .cache .tools Models/Original logs Reports AudioComparisons Benchmarks/{Mac,iPhone,iPad}
export UV_CACHE_DIR="$PWD/.cache/uv" UV_PYTHON_INSTALL_DIR="$PWD/.tools/python"
if ! test -x .tools/uv; then
    curl -fsSL --retry 3 https://github.com/astral-sh/uv/releases/download/0.13.17/uv-aarch64-apple-darwin.tar.gz | tar -xz --strip-components=1 -C .tools
fi
if ! test -x .venv/bin/python; then .tools/uv venv --python 3.12 .venv; fi
.tools/uv pip install --python .venv/bin/python -r Conversion/requirements.lock
ln -sfn "$(.venv/bin/python -c 'import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())')" .tools/ffmpeg
if [ ! -d upstream ]; then
    git clone https://github.com/naklecha/caramel-2.git upstream
    git -C upstream checkout --detach f44268ee688ffb1d857c65905e0e35a5e5dd30f8
fi
test "$(git -C upstream rev-parse HEAD)" = f44268ee688ffb1d857c65905e0e35a5e5dd30f8
git -C upstream diff --quiet HEAD -- caramel.py
rev=c9d3330b16626cbbf49339387c67386326aed792
curl -fsSL --retry 3 "https://huggingface.co/api/models/naklecha/caramel-2/revision/$rev?blobs=true" -o .cache/revision.json
for name in tokenizer.json config.json voices.safetensors model.safetensors vocoder.safetensors; do
    file="Models/Original/$name"
    if ! test -f "$file"; then
        curl -fsSL --retry 4 "https://huggingface.co/naklecha/caramel-2/resolve/$rev/$name?download=true" -o "$file.part"
        mv "$file.part" "$file"
    fi
done
PYTHONPATH=Conversion .venv/bin/python -c 'from convert import original; original()'
if ! xcrun -sdk iphoneos metal -v; then xcodebuild -downloadComponent MetalToolchain; fi
