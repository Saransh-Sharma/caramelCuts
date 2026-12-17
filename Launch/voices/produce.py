#!/usr/bin/env python3
"""Check the published dry takes or recreate them using the installed local engine."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = ROOT / ".cache/launch/voices"
SCRIPT = json.loads((HERE / "dialogue.json").read_text())
PROFILE = {"Bit": "male", "Breath": "female"}
MODEL = ROOT / "Models/Balanced/Balanced-4D"
SEEDS = (697, 2026, 42)
RATE = 48000


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate(cli, model, path, voice, text, tone, seed, steps):
    path.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [str(cli), str(model), text, "--tone", tone, "--voice", voice,
         "--early", "--steps", str(steps), "--seed", str(seed), "--out", str(path)],
        capture_output=True, text=True, check=True)
    stats = json.loads(result.stdout)
    if stats["cap_hit"] or stats["model"] != "Balanced-4D":
        raise ValueError(f"Invalid or capped take for {path.name}")
    path.with_suffix(".json").write_text(result.stdout)


def read(path):
    samples, rate = sf.read(path, dtype="float32")
    if (rate != RATE or samples.ndim != 1 or not samples.size
            or not np.isfinite(samples).all() or not .001 < np.abs(samples).max() < 1):
        raise ValueError(f"Expected finite, unclipped 48 kHz mono in {path}")
    return samples


def trim(source, out, take):
    raw = read(source)
    a, b = take["keep_frames"]
    if len(raw) != take["source_frames"] or not 0 <= a < b <= len(raw):
        raise ValueError(f"Source length changed for {source}. Re-audition before editing.")
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out, raw[a:b], RATE, format="FLAC", subtype="PCM_24")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", default="check", choices=["check", "audition", "recreate"])
    parser.add_argument("--cli", type=Path, default=ROOT / "Build/bin/CaramelCLI")
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--line", action="append", default=[], help="Restrict to a line ID, e.g. L10")
    args = parser.parse_args()
    data = json.loads((HERE / "takes.json").read_text())
    ids = [row[0] for row in SCRIPT]
    if len(set(ids)) != len(ids) or ids != list(data["takes"]):
        raise ValueError("The recording list and the script disagree")
    if set(args.line) - set(ids):
        parser.error("Unknown line ID")
    if sha(HERE / "dialogue.json") != data["script_sha256"]:
        raise ValueError("Script changed. Check selections and update the recording list.")
    reference = ROOT / "Reports/Manifests/Balanced-4D.json"
    if sha(reference) != data["manifest_sha256"]:
        raise ValueError("Reference manifest mismatch")
    if args.action != "check":
        if sha(args.model / "manifest.json") != data["manifest_sha256"]:
            raise ValueError("Use the Core 4D package recorded in takes.json")
        if not os.access(args.cli, os.X_OK):
            raise FileNotFoundError(args.cli)
    for key, actor, tone, text in SCRIPT:
        if args.line and key not in args.line:
            continue
        take = data["takes"][key]
        if args.action == "audition":
            for seed in SEEDS:
                path = CACHE / "auditions" / f"{key}-{seed}.wav"
                generate(args.cli, args.model, path, PROFILE[actor], text, tone, seed, 7)
                print(path.name, f"{len(read(path)) / RATE:.3f}s", flush=True)
            continue
        clip = HERE / "clips" / f"{key}.flac"
        a, b = take["keep_frames"]
        if sha(clip) != take["sha256"] or len(read(clip)) != b - a or sf.info(clip).subtype != "PCM_24":
            raise ValueError(f"Unexpected public clip {clip}")
        if args.action == "recreate":
            path = CACHE / "rebuilt" / f"{key}.wav"
            generate(args.cli, args.model, path, PROFILE[actor], take.get("prompt", text),
                     take.get("tone", tone), take["seed"], take["steps"])
            rebuilt = path.with_suffix(".flac")
            trim(path, rebuilt, take)
            if not np.array_equal(read(clip), read(rebuilt)):
                raise ValueError(f"PCM differs for {key}. Review the local rebuild before replacing the take.")
        print(key, actor, f"{(b - a) / RATE:.3f}s", "PASS")


if __name__ == "__main__":
    main()
