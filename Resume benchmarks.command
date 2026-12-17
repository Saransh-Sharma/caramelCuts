#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
exec Benchmarks/launch.sh
