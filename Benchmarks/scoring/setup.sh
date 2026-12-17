#!/bin/sh
# Environment and all scoring artifacts stay in the project checkout.
set -eu
cd "$(dirname "$0")/../.."
export UV_CACHE_DIR="$PWD/.cache/uv" UV_PYTHON_INSTALL_DIR="$PWD/.tools/python"
uv="$PWD/.tools/uv"
test -x "$uv" || uv="$(command -v uv)"
if ! test -x .raters/bin/python; then
    "$uv" venv --python 3.12 .raters
fi
"$uv" pip sync --python .raters/bin/python Benchmarks/scoring/requirements.lock
.raters/bin/python Benchmarks/scoring/assets.py
