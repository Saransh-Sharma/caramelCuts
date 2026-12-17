#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
.venv/bin/python Benchmarks/status.py
