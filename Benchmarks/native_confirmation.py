#!/usr/bin/env python3
"""Confirm one preselected native Caramel candidate against Original.

A dry run is the default. Rendering and scoring are separate, explicit actions.
Example from the project root (pick the candidate and schedule before rendering):

  python3 -B Benchmarks/native_confirmation.py --model Balanced-4DPlus --schedule fast --dry-run
  python3 -B Benchmarks/native_confirmation.py --model Balanced-4DPlus --schedule fast --render
  .raters/bin/python -B Benchmarks/native_confirmation.py --model Balanced-4DPlus --schedule fast --score

The raw panel, frozen plan, scores and summary live under Mac/native-confirmation.
An identical Original panel is reusable only with the same binary, manifest,
corpus and protocol. The historical Python panels are never used or modified.
"""
import argparse
from collections import Counter
import fcntl
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import sys

if __package__:
    from .native_screen import SCHEDULES
else:
    from native_screen import SCHEDULES

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Benchmarks/Mac/native-confirmation"
CORPUS = ROOT / "Benchmarks/Corpus/confirmation.jsonl"
CORPUS_SHA = "3ef1ede5ce14b2000af6a5d01412af485516a3d708b905843d8cfc4f1d9d67ed"
MODES, VOICES, SEEDS = ("live", "narration"), ("female", "male"), (697, 2026)
RATE, PATCH, BOOTSTRAPS = 48_000, 7_680, 5_000
BASE = "Original"
WAVE = struct.Struct("<4sI8sIHHIIHH4sI")
REQUIRED = {"model.safetensors", "voices.safetensors", "vocoder.safetensors", "config.json", "tokenizer.json"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True)


def atomic(path, obj):
    temp = path.with_name(path.name + f".{os.getpid()}.part")
    data = obj if isinstance(obj, str) else json.dumps(obj, indent=2, allow_nan=False, ensure_ascii=False) + "\n"
    temp.write_text(data, encoding="utf-8")
    temp.replace(path)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as file:
        for data in iter(lambda: file.read(1 << 20), b""):
            h.update(data)
    return h.hexdigest()


def corpus():
    data = CORPUS.read_bytes()
    require(hashlib.sha256(data).hexdigest() == CORPUS_SHA, "Confirmation corpus checksum changed")
    rows = list(map(json.loads, data.splitlines()))
    require(len({p["id"] for p in rows}) == len({p["text"] for p in rows}) == 40 and
            Counter(p["mode"] for p in rows) == {"live": 20, "narration": 20}, "Invalid confirmation panel")
    return rows


def packages(model, verify):
    catalog = {e["id"]: (e["path"], e["sha256"]) for e in json.loads((ROOT / "Reports/models.json").read_text())}
    if model == "Balanced-4DPlus":
        extra = json.loads((ROOT / "Reports/refinement.json").read_text())
        catalog[extra["id"]] = extra["path"], extra["manifest_sha256"]
    require(model != BASE and model in catalog and re.fullmatch(r"[A-Za-z0-9-]+", model),
            "Select one registered candidate other than Original")
    watched = []
    for name in (BASE, model):
        folder, checksum = catalog[name]
        directory = ROOT / folder
        path = directory / "manifest.json"
        require(directory.name == name and digest(path) == checksum, f"Unexpected manifest for {name}")
        manifest = json.loads(path.read_text())
        require(manifest["id"] == name and REQUIRED <= set(manifest["sha256"]), f"Incomplete manifest for {name}")
        watched.append(path)
        for filename, sha in manifest["sha256"].items():
            part = directory / filename
            require(part.name == filename and part.is_file(), f"Invalid or missing package file {part}")
            if verify:
                require(digest(part) == sha, f"Package file changed: {part}")
            watched.append(part)
    return {name: catalog[name] for name in (BASE, model)}, watched


def freeze(model, schedule, binary, catalog):
    live, narration = SCHEDULES[schedule]
    return dict(protocol_version=1, model=model, manifest_sha256=catalog[model][1], schedule=schedule,
                live_steps=live, narration_steps=narration, baseline=BASE, baseline_manifest_sha256=catalog[BASE][1],
                baseline_schedule="reference", baseline_live_steps=7, baseline_narration_steps=16,
                binary_sha256=binary, corpus_sha256=CORPUS_SHA, early_first_chunk=True, profiled=False,
                expected_pairs=160, voices=list(VOICES), seeds=list(SEEDS), resamples=BOOTSTRAPS,
                limits={"wer_delta_upper95_pp": 1.0, "utmos_loss_upper95": .15},
                timing="First request in a separate CLI process. Model load and audio playback excluded.")


def conditions(prompts, plan):
    pairs = list(itertools.product(prompts, VOICES, SEEDS))
    random.Random(697).shuffle(pairs)
    for i, (p, voice, seed) in enumerate(pairs):
        # Alternate order so neither role is always measured first.
        for baseline in (i % 2 == 0, i % 2 != 0):
            prefix = "baseline_" if baseline else ""
            yield dict(p, reference=p.get("reference", p["text"]), voice=voice, seed=seed,
                       model=BASE if baseline else plan["model"], model_hash=plan[prefix + "manifest_sha256"],
                       binary_sha256=plan["binary_sha256"], corpus_sha256=plan["corpus_sha256"],
                       schedule=plan[prefix + "schedule"], steps=plan[prefix + p["mode"] + "_steps"],
                       early=True, profiled=False, kind="narrate" if p["mode"] == "narration" else "stream")


def stem(c):
    return f"{c['id']}__{c['voice']}__{c['seed']}"


def command(cli, directory, c, wave):
    args = [str(cli), str(directory), c["text"], "--early", "--steps", str(c["steps"]), "--voice",
            c["voice"], "--tone", c["tone"], "--seed", str(c["seed"]), "--out", str(wave)]
    if c["kind"] == "narrate":
        args.append("--narrate")
    return args


def finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def check_trace(c, r):
    require(r["run"] == 1 and r["early"] is True and r["profiled"] is False and "stages" not in r
            and r["script"] is False and r["narration"] is (c["kind"] == "narrate")
            and r["voice"] == "caramel-2-" + c["voice"] and r["cap_hit"] is False
            and not r.get("failure") and not r.get("safety_cutoff")
            and all(c[k] == r[k] for k in ("model", "seed", "steps", "tone")),
            "Failed, capped or mismatched CLI result")
    segments = r["segments"]
    # No abbreviations or over-budget sentences occur in this locked narration panel.
    count = 1 if c["kind"] == "stream" else len(re.split(r"(?<=[.!?])\s+", c["text"]))
    require(len(segments) == count, "Missing or extra spoken segment")
    chunks = []
    for i, seg in enumerate(segments):
        n = seg["frames"]
        require(seg["index"] == i and seg["seed"] == c["seed"] + i and seg["hit_limit"] is False
                and seg["token_count"] > 0 and type(n) is int and 0 < n <= 4096 * PATCH and n % PATCH == 0,
                "Failed or malformed segment")
        if i == 0:
            chunks.append(PATCH)
            n -= PATCH
        chunks.extend([2 * PATCH] * (n // (2 * PATCH)))
        if n % (2 * PATCH):
            chunks.append(PATCH)
    times = r["chunk_arrivals_s"]
    require(r["chunk_frames"] == chunks and len(times) == len(chunks)
            and all(finite(t) and t > 0 for t in times) and times == sorted(times)
            and all(finite(r[k]) and r[k] > 0 for k in ("peak_mlx_bytes", "load_ms", "wall_s", "rtf"))
            and times[-1] <= r["wall_s"], "Incomplete or invalid timing trace")
    frames = sum(chunks)
    prior = itertools.accumulate(chunks, initial=0)
    delay = max(t - off / RATE for t, off in zip(times, prior)) * 1000
    for field, value in (("audio_s", frames / RATE), ("rtf", r["wall_s"] * RATE / frames),
                         ("ttfa_ms", times[0] * 1000), ("preroll_ms", delay)):
        require(finite(r[field]) and math.isclose(r[field], value, abs_tol=1e-6), "Inconsistent " + field)
    return frames


def check_audio(data, frames):
    require(len(data) == WAVE.size + frames * 4 and WAVE.unpack_from(data) ==
            (b"RIFF", len(data)-8, b"WAVEfmt ", 16, 3, 1, RATE, RATE*4, 4, 32, b"data", frames*4),
            "Expected complete 48 kHz mono Float32 WAV")
    peak = 0.0
    for value, in struct.iter_unpack("<f", memoryview(data)[WAVE.size:]):
        if not math.isfinite(value) or abs(value) >= .9999:
            raise ValueError("Nonfinite or clipped PCM")
        peak = max(peak, abs(value))
    require(peak >= .001, "Silent clip")
    return hashlib.sha256(data).hexdigest()


def read_record(meta, c):
    item = json.loads(meta.read_text())
    require(item["config"] == c and item["status"] == "ok" and not item.get("failure"),
            f"Mixed identity or previous failure in {meta}")
    wav = meta.with_suffix(".wav")
    require(item["wav"] == str(wav.relative_to(ROOT)) and wav.is_file(), f"Missing or renamed recording {wav}")
    frames = check_trace(c, item["run"])
    require(check_audio(wav.read_bytes(), frames) == item["wav_sha256"], f"Changed recording {wav}")
    return item


def paused():
    if any((ROOT / "logs" / f).exists() for f in ("PAUSE", "PAUSE-SCORING")):
        raise InterruptedError("Benchmark pause requested. Resume with the same command.")


def render(cli, folder, meta, c):
    wave = meta.with_suffix(".wav")
    require(not wave.exists(), f"Untracked recording {wave}")
    scratch = wave.with_suffix(".pending.wav")
    item = dict(config=c, wav=str(wave.relative_to(ROOT)), status="failed")
    try:
        proc = subprocess.run(command(cli, folder, c, scratch), cwd=ROOT, capture_output=True, text=True,
                              timeout=600, check=True)
        lines = [line for line in proc.stdout.splitlines() if line.startswith("{")]
        require(len(lines) == 1, "Expected one CLI record")
        item["run"] = run = json.loads(lines[0])
        frames = check_trace(c, run)
        item["wav_sha256"] = check_audio(scratch.read_bytes(), frames)
        scratch.replace(wave)
        item["status"] = "ok"
    except (subprocess.SubprocessError, OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        item["failure"] = str(getattr(exc, "stderr", "") or exc)[-1500:]
        atomic(meta, item)
        raise ValueError(f"{meta.name} failed: {item['failure']}") from exc
    atomic(meta, item)
    return item


def paired_summary(rows, cases, plan, stats):
    """The treatment includes both model and schedule. Verify actual steps first.

    The existing bootstrap requires equal steps for model-only comparisons.
    Project out that single treatment variable in its temporary pairing view.
    Never change the reported step count or the texts, tones, voices and seeds.
    """
    def identity(row):
        return row["model"], row["id"], row["voice"], row["seed"]

    expected = {identity(c): c for c in cases}
    require(len(expected) == len(cases) == len(rows) == 320, "Expected two complete 160-condition panels")
    seen, paired, tokenizations = set(), [], {}
    for row in rows:
        key = identity(row)
        c = expected.get(key)
        require(c and key not in seen and all(row.get(k) == v for k, v in c.items()),
                f"Missing, duplicate or mismatched pairing input: {key}")
        require(row["status"] == "ok" and not row.get("failure") and row["cap_hit"] is False
                and not row.get("safety_cutoff") and row["clip_fraction"] == 0
                and finite(row["utmos"]) and row["n_words"] > 0, f"Unusable scored clip: {key}")
        layout = [(s["index"], s["seed"], s["token_count"]) for s in row["segments"]]
        require(tokenizations.setdefault(key[1:], layout) == layout, f"Different tokenized segments: {key}")
        seen.add(key)
        paired.append({k: v for k, v in row.items() if k != "steps"})
    expected_pairs = {stats.pair_key(c) for c in cases}
    require(len(expected_pairs) == 160, "Wrong number of unique comparison conditions")
    stats.speaker_scores(rows, BASE)
    for temp, original in zip(paired, rows):
        temp.update(speaker_cosine=original["speaker_cosine"], paired_cosine=original["paired_cosine"])
    groups = stats.summaries(paired, BASE, expected_pairs, "confirmation", plan["resamples"])
    for model, group in groups.items():
        sha = plan["baseline_manifest_sha256"] if model == BASE else plan["manifest_sha256"]
        group["coverage"].update(manifest_sha256=sha, corpus_sha256=plan["corpus_sha256"],
                                 binary_sha256=plan["binary_sha256"])
    return groups


def reasons(groups, plan):
    errors = []
    for model in (BASE, plan["model"]):
        g = groups[model]
        cov = g["coverage"]
        sha = plan["baseline_manifest_sha256"] if model == BASE else plan["manifest_sha256"]
        if not (cov["complete"] is True and cov["observed"] == cov["expected"] == 160
                and cov["manifest_sha256"] == sha and cov["binary_sha256"] == plan["binary_sha256"]
                and cov["corpus_sha256"] == plan["corpus_sha256"]):
            errors.append(model + " incomplete or mixed coverage")
        for mode in ("all", *MODES):
            r = g[mode]
            n = 160 if mode == "all" else 80
            if not (r["n"] == r["n_utmos"] == n and r["n_prompts"] == n // 4
                    and r["n_failed"] == r["cap_hits"] == r["safety_cutoffs"] == 0
                    and r["max_clip_fraction"] == 0 and finite(r["wer_pct"]) and finite(r["utmos"])):
                errors.append(f"{model} {mode} invalid coverage or signal")
            if model == BASE:
                continue
            if not (r["n_pairs"] == r.get("n_mos_pairs") == n and r["paired_prompts"] == n // 4
                    and r["quality_evidence"] == "within_margins"
                    and all(finite(r.get(k)) and r[k] <= limit for k, limit in plan["limits"].items())):
                errors.append(f"{mode} paired quality outside limits or inconclusive")
    return errors


def score_panel(records, cases, plan, args, directory, unchanged):
    # Keep even the offline dry run free of rater imports and cache setup.
    if str(ROOT / "Benchmarks") not in sys.path:
        sys.path.insert(0, str(ROOT / "Benchmarks"))
    from score import audio, text_metrics, VERSION
    from scoring import stats
    rows, raters = [], []
    for index, item in enumerate(records, 1):
        paused()
        c, trace = item["config"], item["run"]
        note = audio(ROOT / item["wav"], dict(trace, status="ok"), raters, args)
        require(note and not note.get("failure") and note["wav_sha256"] == item["wav_sha256"]
                and math.isclose(note["pcm_s"], trace["audio_s"], abs_tol=1e-8)
                and note.get("embedding") and finite(note.get("utmos")) and note["clip_fraction"] == 0,
                f"Missing or failed full-utterance rating for {item['wav']}")
        row = dict(trace)
        row.update(c, status="ok", scorer=VERSION, wav=item["wav"], safety_cutoff=False)
        row.update(note)
        row.update(text_metrics(c["reference"], note["transcript"]))
        rows.append(row)
        print(f"Rated {index}/{len(records)} {c['model']} {stem(c)}", flush=True)
    groups = paired_summary(rows, cases, plan, stats)
    rejection = reasons(groups, plan)
    for row in rows:
        row.pop("embedding", None)
    unchanged()
    scores = directory / "scores.jsonl"
    atomic(scores, "".join(encode(row) + "\n" for row in rows))
    summary = dict(plan, status="complete", qualified=not rejection, reasons=rejection, scorer=VERSION,
                   scores_sha256=digest(scores), results=groups,
                   comparison="Full utterances paired by prompt, text, reference, tone, mode, voice and seed. "
                              "Model and schedule are the treatment. Bootstrap prompt clusters within modes.",
                   limitations="One prespecified candidate comparison on Mac. Predicted naturalness and "
                               "transcript errors do not establish listening preference or mobile speed.")
    atomic(directory / "summary.json", summary)
    return summary


def snapshot(paths):
    return [(s.st_dev, s.st_ino, s.st_mtime_ns, s.st_size) for s in (p.stat() for p in paths)]


def execute(args, directory, catalog, plan, cases, watched):
    frozen = directory / "plan.json"
    if frozen.exists():
        require(json.loads(frozen.read_text()) == plan, "Frozen run differs from this binary, package or schedule")
    else:
        require(args.render and not any(directory.iterdir()), "No matching frozen rendering plan")
        atomic(frozen, plan)
    shared = {k: v for k, v in plan.items() if k.startswith("baseline") or
              k in ("binary_sha256", "corpus_sha256", "protocol_version", "early_first_chunk", "profiled")}
    base_id = hashlib.sha256(encode(shared).encode()).hexdigest()
    folders = {BASE: OUT / "_original" / base_id, plan["model"]: directory / "candidate"}
    expected = {stem(c) for c in cases}
    identity = snapshot(watched)

    def unchanged():
        require(identity == snapshot(watched), "Binary, corpus, checkpoint or recording changed during this run")

    try:
        for folder in folders.values():
            if args.render:
                folder.mkdir(parents=True, exist_ok=True)
            for suffix in ("json", "wav"):
                existing = {p.stem for p in folder.glob(f"*.{suffix}") if not p.name.endswith(".pending.wav")}
                require(existing <= expected and (args.render or existing == expected),
                        f"Missing or unexpected {suffix} records in {folder}")
        records, saved_paths = [], []
        for i, c in enumerate(cases, 1):
            paused()
            unchanged()
            meta = folders[c["model"]] / (stem(c) + ".json")
            if meta.exists():
                item = read_record(meta, c)
            else:
                require(args.render, f"Missing metadata {meta}")
                item = render(args.cli, ROOT / catalog[c["model"]][0], meta, c)
            records.append(item)
            saved_paths.extend([meta, meta.with_suffix(".wav")])
            print(f"Verified {i}/{len(cases)} {c['model']} {stem(c)}", flush=True)
        unchanged()
        if args.render:
            print(f"Verified all 160 pairs. Run --score separately with .raters/bin/python. {directory}")
            return 0
        watched.extend(saved_paths)
        identity.extend(snapshot(saved_paths))
        summary = score_panel(records, cases, plan, args, directory, unchanged)
        print(encode({k: summary[k] for k in ("status", "qualified", "reasons")}))
        return 0 if summary["qualified"] else 2
    except InterruptedError:
        raise
    except Exception as exc:
        atomic(directory / "summary.json", dict(plan, status="failed", qualified=False, reasons=[str(exc)]))
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", required=True, help="One preselected model ID, including Balanced-4DPlus")
    parser.add_argument("--schedule", choices=tuple(SCHEDULES), required=True)
    parser.add_argument("--cli", type=Path, default=ROOT / "Build/bin/CaramelCLI")
    actions = parser.add_mutually_exclusive_group()
    for action in ("dry-run", "render", "score"):
        actions.add_argument("--" + action, action="store_true")
    parser.add_argument("--threads", type=int, default=3)
    parser.add_argument("--cached-only", action="store_true", help="Fail if any saved neural rating is absent")
    parser.set_defaults(force=False)
    args = parser.parse_args(argv)
    if args.threads < 1 or (args.cached_only and not args.score):
        parser.error("Use positive --threads and combine --cached-only with --score")
    dry = not (args.render or args.score)
    args.cli = args.cli.resolve()
    prompts = corpus()
    catalog, files = packages(args.model, verify=not dry)
    require(args.cli.is_file() and os.access(args.cli, os.X_OK), f"Missing CLI executable {args.cli}")
    plan = freeze(args.model, args.schedule, digest(args.cli), catalog)
    cases = list(conditions(prompts, plan))
    directory = OUT / f"{args.model}__{args.schedule}"
    if dry:
        print(json.dumps(dict(plan, dry_run=True, output=str(directory.relative_to(ROOT)),
                              conditions_per_model=len(cases) // 2, total_clips=len(cases),
                              package_check="Manifest hashes and file presence. Full hashes checked before execution."),
                         indent=2))
        return 0
    require(not any(os.environ.get(k) == "1" for k in ("CARAMEL_COMPILE_VOCODER", "CARAMEL_LOCAL_READOUT")),
            "Clear experimental kernel flags before confirmation")
    paused()
    if args.render:
        directory.mkdir(parents=True, exist_ok=True)
    require(directory.is_dir(), "Render the frozen panel before scoring")
    with (OUT / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return execute(args, directory, catalog, plan, cases, files + [args.cli, CORPUS])


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, IndexError, TypeError, RuntimeError) as error:
        sys.exit(f"Confirmation stopped: {error}")
