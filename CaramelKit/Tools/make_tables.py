"""Freeze small NumPy reference tables for the shipping presets.

Run from the project root using the pinned Python dependencies. One ULP of
trigonometric rounding can cross a BF16 rounding boundary and eventually
change the generated audio. No learned weights are included in these tables.
"""
import json
import math
from pathlib import Path

import mlx.core as mx
import numpy as np

root = Path(__file__).resolve().parents[2]
cfg = json.loads((root / "Models/Original/config.json").read_text())["backbone"]
dest = root / "CaramelKit/Sources/CaramelKit/Resources/CaramelTables.safetensors"

factors = np.array(cfg["rope_short_factor"], dtype=np.float32)
inv = 1.0 / (cfg["rope_theta"] ** (np.arange(0, 128, 2, dtype=np.float32) / 128))
angles = np.outer(np.arange(512, dtype=np.float32), 1.0 / factors) * inv
tables = {"cos": mx.array(np.cos(angles)), "sin": mx.array(np.sin(angles))}
freq = np.exp(np.arange(512, dtype=np.float32) * -(math.log(10_000.0) / 511))
for n in (5, 7, 10, 16):
    times = np.linspace(1.0, 0.0, n + 1, dtype=np.float32)
    times = times + (np.cos(math.pi / 2.0 * times) - 1.0 + times)
    tables[f"t{n}"] = mx.array(times)
    positions = np.stack([1000.0 * float(t) * freq for t in times])
    tables[f"emb{n}"] = mx.array(
        np.concatenate([np.sin(positions), np.cos(positions)], axis=-1), dtype=mx.bfloat16
    )
mx.save_safetensors(str(dest), tables)
