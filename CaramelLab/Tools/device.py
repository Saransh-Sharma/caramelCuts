#!/usr/bin/env python3
"""Stage one package at a time, launch fresh iOS processes, retrieve their JSON."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import uuid

PREVIEWS = {"coffee": "Coffee break", "long": "Wrong car",
            "narration-female": "evaluation_061", "narration-male": "evaluation_061"}
HERE = Path(__file__).resolve().parents[1]
BUNDLE = "studio.caramel.local.Lab"
APP = HERE / ".xcode/DeviceBuild/Release-iphoneos/CaramelLab.app"


def launch(args):
    def device(*words, check=True, timeout=120):
        return subprocess.run(["xcrun", "devicectl", "device", *words[:2],
                               "--device", args.device, "--timeout", str(timeout), *map(str, words[2:])],
                              check=check, cwd=HERE,
                              capture_output=not check, timeout=timeout + 10)

    ensure_ready = getattr(args, "ensure_ready", lambda: None)
    base = ["--domain-type", "appDataContainer", "--domain-identifier", args.bundle]

    if args.install:
        if args.team:
            env = dict(os.environ, TEAM_ID=args.team, BUNDLE_ID=args.bundle)
            subprocess.run(["Tools/build.sh", "ios"], cwd=HERE, env=env, check=True)
        if not args.app.exists() or not (args.app / "embedded.mobileprovision").is_file():
            raise SystemExit("A signed device build is required. Provide --team or --app.")
        ensure_ready()
        device("install", "app", args.app)
    args.out.mkdir(parents=True, exist_ok=True)
    for model in args.model:
        manifest = model / "manifest.json"
        name = json.loads(manifest.read_text())["id"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}", name):
            raise SystemExit("Unexpected model ID.")
        package_hash = hashlib.sha256(manifest.read_bytes()).hexdigest()
        if not getattr(args, "skip_stage", False) and not getattr(args, "installed_models", False):
            ensure_ready()
            print(f"Staging {name} in the app's dedicated Incoming directory", flush=True)
            device("copy", "to", *base, "--source", model, "--destination", "Documents/Incoming",
                   "--remove-existing-content", "true", timeout=1200)
        repeats = 3 if args.suite in ("full", "cold") else 1
        for i in range(repeats):
            suite = "cold" if i + 1 < repeats else args.suite
            ensure_ready()
            job = f"{name.replace('.', '_')}-{suite}-{uuid.uuid4().hex[:12]}"
            local = args.out / job
            local.mkdir()
            env = {"CARAMEL_JOB": job, "CARAMEL_MODEL": name, "CARAMEL_SUITE": suite}
            env["CARAMEL_SCHEDULE"] = getattr(args, "schedule", "reference")
            if getattr(args, "installed_models", False): env["CARAMEL_USE_INSTALLED"] = "1"
            if suite == "playback":
                env.update(CARAMEL_SUITE="cold", CARAMEL_PREVIEW="1", CARAMEL_PREVIEW_ONLY="1",
                           CARAMEL_PREVIEW_SCRIPT=args.script, CARAMEL_PLAYBACK=args.playback)
            print(f"Starting {job}", flush=True)
            device("process", "launch", "--terminate-existing", "--environment-variables",
                   json.dumps(env), args.bundle)
            remote = f"Documents/Benchmarks/{job}"
            deadline = time.monotonic() + args.timeout
            done = local / "finished.json"
            while time.monotonic() < deadline:
                time.sleep(3 if suite in ("quick", "cold", "playback", "profile") else 15)
                result = device("copy", "from", *base, "--source", remote + "/finished.json",
                                "--destination", done, check=False, timeout=20)
                if not result.returncode and done.exists():
                    break
            filename = "preview.json" if suite == "playback" else "report.json"
            result = device("copy", "from", *base, "--source", remote + "/" + filename,
                            "--destination", local / filename, check=False)
            if not done.exists():
                raise SystemExit(f"Timed out waiting for {job}. Check device availability and {local} for a partial report.")
            status = json.loads(done.read_text())
            if status.get("job") != job:
                raise SystemExit("Completion marker from an unexpected job.")
            if result.returncode:
                raise SystemExit(status.get("message", "Report unavailable on device."))
            report = json.loads((local / filename).read_text())
            if suite == "playback":
                verify_preview(status, report, package_hash, args)
                device("copy", "from", *base, "--source", f"Documents/Audio/{name}-Script-{job}.wav",
                       "--destination", local / "take.wav")
                print(f"{job} · {args.playback} · {report['estimated_audible_ms']:.0f} ms estimated onset · "
                      f"{report['underruns']} gaps · {local}", flush=True)
                if status["status"]!="complete":
                    raise SystemExit(status.get("message","Playback check failed."))
                continue
            if getattr(args, "expected_hardware", None) and report.get("device") != args.expected_hardware:
                (local / "report.json").rename(local / "mismatched-hardware.json")
                raise SystemExit(f"Unexpected physical device in {local}.")
            if report["id"] != job or report["manifest_sha256"] != package_hash:
                raise SystemExit(f"Unexpected model or job in {local}.")
            if (report.get("schedule") != env["CARAMEL_SCHEDULE"] or report.get("protocol_version") != 2
                    or report.get("suite") != suite or report.get("model") != name
                    or report.get("profiled") != (suite == "profile")):
                (local / "report.json").rename(local / "mismatched-protocol.json")
                raise SystemExit("Mismatched app version, model, schedule or suite. Install the current app and retry.")
            export_csv(report, local / "timings.csv")
            print(f"{job} · {status['status']} · {local}", flush=True)
            if suite == "quick":
                for obs in report["observations"]:
                    m = obs.get("metrics") or {}
                    if obs["phase"] != "warm":
                        continue
                    if obs.get("failure") or m.get("estimated_audible_ms") is None:
                        print(f"{obs['prompt']} {obs['voice']} · incomplete observation")
                    else:
                        print(f"{obs['prompt']} {obs['voice']} · raw · {m['estimated_audible_ms']:.0f} ms estimated onset · "
                              f"{m['underruns']} gaps ({m['underrun_ms']:.1f} ms)")
            if status["status"] in ("failed", "cancelled"):
                raise SystemExit(status.get("message", "Benchmark interrupted."))


def verify_preview(status, metrics, package_hash, args):
    expected=getattr(args,"expected_hardware",None)
    if (status.get("model_hash") != package_hash or status.get("schedule") != args.schedule
            or status.get("playback")!=args.playback or metrics.get("playback_mode") != args.playback
            or status.get("title") != PREVIEWS[args.script]
            or not status.get("build") or (expected and status.get("device")!=expected)):
        raise SystemExit("Unexpected model, device, script or playback configuration.")
    if args.script.startswith("narration-") and (
            status.get("script") != args.script or status.get("voice") != "caramel-2-" + args.script.split("-")[1]
            or status.get("seed") != "697" or status.get("steps") != {"reference":"16","fast":"10","sprint":"8"}[args.schedule]):
        raise SystemExit("Mismatched narration condition.")
    frames=metrics.get("chunk_frames") or []
    if (not frames or len(frames)!=metrics.get("chunks") or frames[0]!=7680
            or any(n not in (7680,15360) for n in frames)
            or sum(frames)!=round(metrics.get("audio_seconds",0)*48000)
            or not metrics.get("estimated_audible_ms") or metrics.get("cap_hit") is not False):
        raise SystemExit("Incomplete preview trace.")


def export_csv(report, destination):
    fields = ["phase", "prompt", "mode", "voice", "tone", "seed", "failure"]
    metrics = ["audio_setup_ms", "estimated_audible_ms", "startup_buffer_ms", "output_latency_ms",
               "playback_mode", "playback_end_ms", "queue_wait_ms", "first_pcm_ms", "first_render_ms", "speech_onset_ms", "generation_ms",
               "audio_seconds", "rtf", "underruns", "underrun_ms", "minimum_cushion_ms",
               "process_peak_bytes", "mlx_peak_bytes", "thermal_before", "thermal_after", "cap_hit"]
    with destination.open("w", newline="") as file:
        writer = csv.writer(file)
        stages = ["prefill_ms", "flow_ms", "autoregressive_ms", "vocoder_ms", "flow_evaluations", "patches"]
        keys = ["id", "device", "model", "build", "protocol_version", "schedule", "live_steps", "narration_steps", "profiled"]
        writer.writerow(["job", *keys[1:], *fields, *metrics, *stages])
        for row in report["observations"]:
            writer.writerow([*(report.get(key) for key in keys),
                             *(row.get(field) for field in fields),
                             *((row.get("metrics") or {}).get(metric) for metric in metrics),
                             *(((row.get("metrics") or {}).get("stage_profile") or {}).get(key) for key in stages)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", required=True, help="Xcode device name or identifier")
    parser.add_argument("--model", action="append", type=lambda p: Path(p).resolve(),
                        required=True, help="Directory containing manifest.json. May be repeated.")
    parser.add_argument("--suite", choices=["cold", "quick", "full", "soak", "profile", "playback"], default="quick")
    parser.add_argument("--schedule", choices=["reference", "fast", "sprint"], default="reference")
    parser.add_argument("--script", choices=tuple(PREVIEWS), default="coffee")
    parser.add_argument("--playback", choices=["adaptive","buffered","raw"], default="adaptive")
    parser.add_argument("--installed-models", action="store_true")
    parser.add_argument("--out", required=True, type=lambda p: Path(p).resolve())
    parser.add_argument("--team", default=os.environ.get("TEAM_ID"), help="Apple development team for signing")
    parser.add_argument("--bundle", default=os.environ.get("BUNDLE_ID", BUNDLE))
    parser.add_argument("--app", type=lambda p: Path(p).resolve(), default=APP)
    parser.add_argument("--install", action="store_true", help="Install signed app, building first if --team is set")
    parser.add_argument("--timeout", type=int, default=7200, help="Seconds per job")
    launch(parser.parse_args())


if __name__ == "__main__":
    main()
