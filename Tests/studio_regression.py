#!/usr/bin/env python3
"""Compare visible Mac Studio takes. Run from the repo, keeping Studio foregrounded.

    python3 Tests/studio_regression.py prepare
    python3 Tests/studio_regression.py build
    python3 Tests/studio_regression.py run --model /path/to/Balanced-4D
    python3 Tests/studio_regression.py report

No builds or launches occur in prepare. Each invocation uses only the named,
isolated snapshot, with its own DerivedData, bundle ID, preferences and library.
Use --name <new-name> to start a fresh capture. No model files are copied.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import statistics
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FILES = ["CaramelKit", "CaramelLab/App", "CaramelLab/Lab.xcconfig", "CaramelLab/CaramelLab.xcodeproj",
         "Benchmarks/Corpus/evaluation.jsonl", "LICENSE", "NOTICE"]
BASE = "291db59"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def patch(path, before, after):
    text = path.read_text()
    if text.count(before) != 1:
        raise ValueError(f"Expected exactly one probe insertion point in {path}")
    path.write_text(text.replace(before, after))


def prepare(folder, version):
    source = folder / "source"
    source.mkdir(parents=True)
    if version == 5:
        archive = git("archive", BASE, "--", *FILES)
        subprocess.run(["tar", "-xf", "-"], input=archive, cwd=source, check=True)
    else:
        paths = git("ls-files", "-z", "--cached", "--others", "--exclude-standard",
                    "--", *FILES, "Brand/Fonts", "Brand/Samples", "Brand/catalog.json")
        for item in paths.decode().split("\0"):
            if item and (ROOT / item).is_file():
                (source / item).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / item, source / item)
    app = source / "CaramelLab/App"
    if f"CURRENT_PROJECT_VERSION = {version}\n" not in (app.parent / "Lab.xcconfig").read_text():
        raise ValueError(f"Build {version} has a different project version")
    patch(app / "CaramelLab.swift", ".onAppear { lab.start() }",
          ".onAppear { lab.start(); VisibleStudioProbe.start(lab) }")
    if version == 5:
        patch(app / "Studio.swift", "file: file, muted: false, buffered: policy",
              "file: file, muted: true, buffered: policy")
    elif 'environment["CARAMEL_UI_MUTE"] == "1"' not in (app / "Studio.swift").read_text():
        raise ValueError("Build 6 is missing the local mute switch")
    shutil.copy2(Path(__file__).with_name("VisibleStudioProbe.swift"), app)
    files = {str(p.relative_to(source)): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(source.rglob("*")) if p.is_file()}
    revision = git("rev-parse", BASE if version == 5 else "HEAD").decode().strip()
    (folder / "inputs.json").write_text(json.dumps(dict(revision=revision, worktree=version == 6,
                                                        files=files), indent=2) + "\n")
    print(f"Prepared build {version} in {source}")


def build(folder, version):
    cmd = ["xcodebuild", "-project", "CaramelLab.xcodeproj", "-scheme", "CaramelLab",
           "-configuration", "Release", "-destination", "platform=macOS,arch=arm64",
           "-derivedDataPath", str(folder / "DerivedData"), "-jobs", os.getenv("BUILD_JOBS", "3"),
           "ARCHS=arm64", "ONLY_ACTIVE_ARCH=YES", "CODE_SIGNING_ALLOWED=NO",
           f"PRODUCT_BUNDLE_IDENTIFIER=local.studio.regression.build{version}", "build"]
    print("Build log", folder / "build.log", flush=True)
    with (folder / "build.log").open("w") as log:
        subprocess.run(cmd, cwd=folder / "source/CaramelLab", check=True, stdout=log, stderr=subprocess.STDOUT)


def run(folder, model):
    app = folder / "DerivedData/Build/Products/Release/CaramelLab.app/Contents/MacOS/CaramelLab"
    if not app.is_file() or not (model / "manifest.json").is_file():
        raise ValueError(f"Check the build and model paths: {app}, {model}")
    home = folder / "capture"
    home.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("CARAMEL_")}
    env.update(CARAMEL_LAB_HOME=str(home), CARAMEL_UI_MUTE="1", PROBE_MODEL=str(model))
    print("Keep Studio visible. Writing", home, flush=True)
    with (home / "run.log").open("w") as log:
        # LaunchServices activates the foreground window even when this script
        # is started by a background developer tool.
        subprocess.run(["open", "-n", "-W", "--env", "CARAMEL_LAB_HOME=" + str(home),
                        "--env", "CARAMEL_UI_MUTE=1", "--env", "PROBE_MODEL=" + str(model),
                        str(app.parents[2]), "--args", "-bb.introShown", "YES",
                        "-ApplePersistenceIgnoreState", "YES"],
                       env=env, cwd=folder, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=1800)
    if not (home / "finished").is_file():
        failure = home / "failed"
        raise RuntimeError(failure.read_text() if failure.is_file() else f"Incomplete capture: {home}")


def pcm_digest(path):
    data = path.read_bytes()
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError(f"Invalid WAV {path}")
    pos = 12
    while pos + 8 <= len(data):
        kind, size = struct.unpack_from("<4sI", data, pos)
        pos += 8
        if kind == b"data" and size and pos + size <= len(data):
            return hashlib.sha256(data[pos:pos + size]).hexdigest()
        pos += size + (size & 1)
    raise ValueError(f"Missing PCM in {path}")


def summarize(folder, names):
    home = folder / "capture"
    if not (home / "finished").is_file():
        raise ValueError(f"Incomplete capture: {home}")
    series, metadata, pcm, thermal = {}, [], [], []
    for name in names:
        row = json.loads((home / f"{name}.json").read_text())
        m = row["metrics"]
        if not row["prepared_in_advance"] or row["model_load_ms"] != 0 or m.get("cap_hit"):
            raise ValueError(f"Invalid warm take {name} in {home}")
        metadata.append([row[key] for key in ("model", "manifest", "steps", "voice", "seed", "script_hash",
                                              "mode", "tone", "schedule")] + [m["playback_mode"], m["output_hz"]])
        pcm.append(pcm_digest(home / "Audio" / row["file"]))
        thermal.append((m["thermal_before"], m["thermal_after"]))
        values = {k: m[k] for k in ("first_pcm_ms", "first_render_ms", "rtf", "audio_seconds",
                                     "generation_ms", "underruns", "underrun_ms", "process_peak_bytes")}
        values["request_to_audible_ms"] = row["request_to_audible_ms"]
        values["before_audio_ms"] = row["request_to_audible_ms"] - m["estimated_audible_ms"]
        values["action_to_ready_ms"] = float((home / f"{name}.ms").read_text())
        for key, value in values.items():
            series.setdefault(key, []).append(value)
    stats = {k: {"median": statistics.median(v), "p95": sorted(v)[math.ceil(len(v) * .95) - 1]}
             for k, v in series.items()}
    return metadata, pcm, dict(stats=stats, thermal=thermal, underruns=sum(series["underruns"]))


def report(root):
    output = {}
    for title, names in [("coffee", [f"coffee-{n:02d}" for n in range(1, 21)]), ("wrong-car", ["wrong-car-01"])]:
        old, new = [summarize(root / version, names) for version in ("5", "6")]
        if old[0] != new[0] or any(row != old[0][0] for row in old[0]):
            raise ValueError(f"Unmatched model, script, settings or route for {title}")
        output[title] = {"n": len(names), "build5": old[2], "build6": new[2],
                         "exact_pcm_matches": sum(a == b for a, b in zip(old[1], new[1]))}
    text = json.dumps(output, indent=2) + "\n"
    (root / "comparison.json").write_text(text)
    print(text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["prepare", "build", "run", "report"])
    parser.add_argument("--name", default="studio-regression")
    parser.add_argument("--model", type=Path)
    parser.add_argument("--version", type=int, choices=(5, 6), help="Build or run just one prepared snapshot")
    args = parser.parse_args()
    if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9.-]*", args.name):
        parser.error("Use a short directory name")
    if args.action == "run" and not args.model:
        parser.error("run requires --model pointing at an unpacked local model directory")
    root = ROOT / ".cache" / args.name
    if args.action == "report":
        report(root)
    else:
        for version in [args.version] if args.version else [5, 6]:
            folder = root / str(version)
            if args.action == "prepare":
                prepare(folder, version)
            elif args.action == "build":
                build(folder, version)
            else:
                run(folder, args.model.expanduser().resolve())
