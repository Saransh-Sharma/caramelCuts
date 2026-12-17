"""Compare matching CLI and Python recordings, without running either model.

The Python pilot uses PCM24 and may deliberately stop runaway generations
before the model cap. Correlations here compare aligned samples on their
common prefix, not perceptual quality or speaker similarity.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
MAC = ROOT / "Benchmarks/Mac"
RATE = 48_000
PATCH = 7_680


def load_audio(path):
    wave, rate = sf.read(path, dtype="float64")
    if rate != RATE or wave.ndim != 1 or len(wave) < PATCH or len(wave) % PATCH:
        raise ValueError(f"Expected whole 160 ms mono patches at {RATE} Hz in {path}")
    if not np.isfinite(wave).all():
        raise ValueError(f"Non-finite samples in {path}")
    return wave


def correlation(a, b):
    a = a - a.mean()
    b = b - b.mean()
    denominator = np.sqrt((a * a).sum() * (b * b).sum())
    return float(np.clip((a * b).sum() / denominator, -1, 1)) if denominator else None


def compare(folder, native_dir, pilot_dir):
    mid = folder.name
    manifest_hash = hashlib.sha256((folder / "manifest.json").read_bytes()).hexdigest()
    native = json.loads((native_dir / f"{mid}.jsonl").read_text().splitlines()[0])
    if native.get("run") != 1 or native.get("narration") or native.get("early"):
        raise ValueError(f"Expected first standard native stream for {mid}")
    voice = native["voice"].removeprefix("caramel-2-")
    key = f"{native['id']}__{voice}__{native['seed']}"
    pilot = pilot_dir / mid / key
    py = json.loads(pilot.with_suffix(".json").read_text())
    for field in ("model_hash", "model", "tone", "steps", "seed", "id"):
        if native[field] != py[field]:
            raise ValueError(f"{mid} mismatched {field}")
    if native["model_hash"] != manifest_hash or py["status"] != "ok":
        raise ValueError(f"{mid} stale or failed pilot")
    x = load_audio(native_dir / f"{mid}.wav")
    y = load_audio(pilot.with_suffix(".wav"))
    for wave, stats in ((x, native), (y, py)):
        if len(wave) != round(RATE * stats["audio_s"]):
            raise ValueError(f"{mid} WAV duration does not match metadata")
    common = min(len(x), len(y))
    a, b = x[:common], y[:common]
    # The pilot recording is PCM24, the native CLI writes IEEE float.
    error = np.abs(np.clip(a, -1, 1 - 2**-23) - b)
    first_error = float(error[:PATCH].max())
    silent = bool(np.max(np.abs(x)) < 0.001)
    return dict(
        model=mid, id=native["id"], voice=voice, seed=native["seed"],
        steps=native["steps"], model_hash=manifest_hash, binary_sha256=native["binary_sha256"],
        native_s=len(x) / RATE, python_s=len(y) / RATE, common_s=common / RATE,
        duration_delta_s=(len(x) - len(y)) / RATE,
        first_patch_correlation=correlation(a[:PATCH], b[:PATCH]),
        first_patch_max_error=first_error, first_patch_within_pcm24=first_error <= 2**-23,
        overlap_correlation=correlation(a, b),
        overlap_rmse=float(np.sqrt(np.mean((a - b) ** 2))),
        native_cap_hit=bool(native["cap_hit"]), python_cap_hit=bool(py["cap_hit"]),
        python_safety_cutoff=bool(py.get("safety_cutoff")), native_silent=silent,
        both_natural_stop=not (native["cap_hit"] or py["cap_hit"]),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--native", type=Path, default=MAC / "native")
    p.add_argument("--pilot", type=Path, default=MAC / "pilot")
    p.add_argument("--output", type=Path, default=ROOT / "CaramelKit/.xcode/parity/native-vs-python.json")
    p.add_argument("--models", nargs="+", help="Optional subset of local model IDs")
    args = p.parse_args()
    folders = {f.parent.name: f.parent for f in (ROOT / "Models").rglob("manifest.json")
               if not f.parent.name.startswith(".")}
    models = args.models or sorted(folders)
    if not models:
        p.error("No model packages found.")
    rows, errors = [], {}
    for mid in models:
        try:
            rows.append(compare(folders[mid], args.native, args.pilot))
        except (OSError, ValueError, RuntimeError, KeyError, IndexError) as err:
            errors[mid] = str(err)
    summary = dict(
        expected=len(models), compared=len(rows), errors=errors,
        first_patch_within_pcm24=sum(r["first_patch_within_pcm24"] for r in rows),
        same_duration=sum(r["duration_delta_s"] == 0 for r in rows),
        both_natural_stop=sum(r["both_natural_stop"] for r in rows),
        native_silent=[r["model"] for r in rows if r["native_silent"]],
        native_cap_hits=[r["model"] for r in rows if r["native_cap_hit"]],
        python_safety_cutoffs=[r["model"] for r in rows if r["python_safety_cutoff"]],
    )
    output = {
        "summary": summary,
        "method": "First standard Swift run vs matched Python pilot. Prefix correlations use common samples only. "
                  "PCM24 tolerance is one least significant bit after clipping. These are implementation "
                  "diagnostics, not voice quality scores. Python safety cutoffs shorten some reference clips.",
        "results": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    print(json.dumps(summary, indent=2))
    if errors or summary["native_silent"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
