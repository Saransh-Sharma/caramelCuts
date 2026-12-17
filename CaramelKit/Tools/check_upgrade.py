#!/usr/bin/env python3
"""Check the four stored native-screen pairs and diagnostic profiles, offline.

Run from the project root with python3 CaramelKit/Tools/check_upgrade.py.
For another build use --after Benchmarks/Mac/native-screen/after-TAG and,
when available, --profile Benchmarks/Mac/native-screen/profile-TAG.
Only the Python standard library and the recorded JSON/WAV pairs are needed.
"""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import re
from statistics import median
import struct

ROOT = Path(__file__).resolve().parents[2]
SCREEN = ROOT / "Benchmarks/Mac/native-screen"
RATE, PATCH, FADE = 48_000, 7_680, 96
FLOAT = struct.Struct("<f")
WAVE = struct.Struct("<4sI8sIHHIIHH4sI")
STAGES = ("prefill_ms", "flow_ms", "autoregressive_ms", "vocoder_ms")
PANEL = {f"Balanced-4D__{prompt}__{voice}__reference"
         for prompt in ("dev_003", "dev_013") for voice in ("female", "male")}
INITIAL_UPGRADE = "f7a27211360e90e75d91dede76296f8765e2a1fb2706ee41091b4a21697e9bfd"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def label(path):
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path.resolve())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_clip(directory, key):
    path = directory / (key + ".json")
    metadata = path.read_bytes()
    record = json.loads(metadata)
    require(not record.get("failure"), f"{path} reports a failed synthesis")
    wav = path.with_suffix(".wav")
    require(Path(record["wav"]).name == wav.name, f"{path} names a different clip")
    data = wav.read_bytes()
    require(digest(data) == record["wav_sha256"], f"{wav} SHA-256 mismatch")
    # The CLI always writes this exact 44-byte IEEE Float32 RIFF header.
    pcm = data[WAVE.size:]
    expected = (b"RIFF", len(data) - 8, b"WAVEfmt ", 16, 3, 1, RATE,
                RATE * 4, 4, 32, b"data", len(pcm))
    require(WAVE.unpack_from(data) == expected, f"{wav} invalid Float32 WAV layout or size")
    require(pcm and len(pcm) % (PATCH * 4) == 0, f"{wav} partial or empty patch")
    require(all(math.isfinite(x) for x, in FLOAT.iter_unpack(pcm)), f"{wav} nonfinite PCM")
    require(any(abs(x) >= 0.001 for x, in FLOAT.iter_unpack(pcm)), f"{wav} silent PCM")
    source = dict(json=label(path), json_sha256=digest(metadata), wav_sha256=record["wav_sha256"])
    return record, pcm, source


def taper_check(before, after, joins):
    """Exact byte comparison outside joins, plus an independent Float32 taper oracle."""
    require(len(before) == len(after), "WAV frame count changed")
    expected = bytearray(before)
    windows, changed = [], 0
    for cut in joins:
        lo, hi = cut - FADE, cut + FADE
        require(0 <= lo < hi <= len(before) // 4 and (not windows or windows[-1][1] <= lo),
                "invalid or overlapping join window")
        windows.append([lo, hi])
        for i in range(FADE):
            gain = FLOAT.unpack(FLOAT.pack(i / (FADE - 1)))[0]
            for frame in (cut - 1 - i, cut + i):
                offset = frame * 4
                value = FLOAT.unpack_from(before, offset)[0]
                FLOAT.pack_into(expected, offset, value * gain)
                changed += before[offset:offset + 4] != after[offset:offset + 4]
    if expected != after:
        frame = next(i for i, (a, b) in enumerate(zip(expected, after)) if a != b) // 4
        inside = any(lo <= frame < hi for lo, hi in windows)
        raise ValueError(f"frame {frame}: " + ("incorrect Float32 join taper" if inside else "PCM changed outside joins"))
    return dict(frames=len(before) // 4, joins=joins, windows_half_open=windows,
                changed_frames=changed, outside_window_differences=0, exact_taper=True)


def layout(segments, config, frames):
    count = 1 if config["kind"] == "stream" else 2  # dev_013 has two sentences
    require(len(segments) == count, "unexpected segmentation of the development prompt")
    chunks = []
    for i, seg in enumerate(segments):
        n = seg["frames"]
        require(seg["index"] == i and seg["seed"] == config["seed"] + i
                and seg["hit_limit"] is False and seg["token_count"] > 0
                and type(n) is int and 0 < n <= frames and n % PATCH == 0,
                f"invalid or capped segment {i}")
        if i == 0 and config["early"]:
            chunks.append(PATCH)
            n -= PATCH
        chunks.extend([2 * PATCH] * (n // (2 * PATCH)))
        if n % (2 * PATCH):
            chunks.append(PATCH)
    require(sum(chunks) == frames, "segment frame counts do not cover the WAV")
    return chunks


def check_runs(role, record, config, segments, chunks):
    c, runs = record["config"], record["runs"]
    profiled = role == "profile"
    fixed = lambda d: {k: v for k, v in d.items() if k not in ("binary_sha256", "profiled", "repeats")}
    require(fixed(c) == fixed(config), f"{role} mismatched input, model or schedule")
    require(c["profiled"] is profiled and len(runs) == c["repeats"] >= 2, f"{role} incomplete run list")
    require(profiled or c["repeats"] == config["repeats"], f"{role} timing repeat count changed")
    require(re.fullmatch("[0-9a-f]{64}", c["binary_sha256"]), f"{role} invalid binary hash")
    frames = sum(chunks)
    prior = [0] + list(itertools.accumulate(chunks))[:-1]
    for index, r in enumerate(runs, 1):
        tag = f"{role} run {index}"
        require(r["run"] == index and r["cap_hit"] is False and r["model"] == c["model"]
                and r["seed"] == c["seed"] and r["steps"] == c["steps"]
                and r["tone"] == c["prompt"]["tone"] and r["voice"] == "caramel-2-" + c["voice"]
                and r["early"] is c["early"] and r["narration"] is (c["kind"] == "narrate")
                and r.get("script", False) is False and r.get("profiled", False) is profiled,
                tag + " capped or inconsistent with configuration")
        if role != "before" or "segments" in r or "chunk_frames" in r:
            require(r["segments"] == segments and r["chunk_frames"] == chunks, tag + " changed layout")
        arrivals = r["chunk_arrivals_s"]
        require(len(arrivals) == len(chunks) and 0 < arrivals[0] and arrivals[-1] <= r["wall_s"]
                and all(a <= b for a, b in zip(arrivals, arrivals[1:])), tag + " invalid arrival trace")
        preroll = max(t - n / RATE for t, n in zip(arrivals, prior))
        for field, expected in (("audio_s", frames / RATE), ("ttfa_ms", arrivals[0] * 1000),
                                ("preroll_ms", preroll * 1000), ("rtf", r["wall_s"] * RATE / frames)):
            require(math.isfinite(r[field]) and math.isclose(r[field], expected, abs_tol=1e-6),
                    tag + " inconsistent " + field)
        require(r["peak_mlx_bytes"] > 0 and math.isfinite(r["load_ms"]) and r["load_ms"] >= 0,
                tag + " invalid memory/load data")
        require(("stages" in r) is profiled, tag + " unexpected profiling state")
        if profiled:
            stages = r["stages"]
            patches = frames // PATCH
            evaluations = c["steps"] - max(1, int((c["steps"] + 1) * 0.04))
            require(stages["patches"] == patches and stages["chunks"] == len(chunks)
                    and stages["segments"] == len(segments)
                    and stages["autoregressive_updates"] == patches - len(segments)
                    and stages["flow_evaluations"] == patches * evaluations,
                    tag + " incorrect stage counts")
            require(all(stages[k] > 0 for k in STAGES) and sum(stages[k] for k in STAGES) <= r["wall_s"] * 1000 + 0.1,
                    tag + " impossible stage times")


def timings(runs):
    warm = runs[1:]
    stats = {k: median(r[k] for r in warm) for k in ("ttfa_ms", "preroll_ms", "rtf", "wall_s")}
    return dict(warm_medians=stats, warm_count=len(warm), first_request_ttfa_ms=runs[0]["ttfa_ms"],
                load_ms=runs[0]["load_ms"], peak_mlx_bytes=max(r["peak_mlx_bytes"] for r in runs))


def compare(key, folders):
    records, audio, sources = {}, {}, {}
    for role, directory in folders.items():
        records[role], audio[role], sources[role] = read_clip(directory, key)
    c = records["before"]["config"]
    p = c["prompt"]
    require(key == "__".join([c["model"], p["id"], c["voice"], c["schedule"]])
            and re.fullmatch("[0-9a-f]{64}", c["model_hash"]) and p["text"].strip()
            and c["early"] is True and c["seed"] == 697
            and (p["mode"], c["kind"], c["steps"]) == (
                ("live", "stream", 7) if p["id"] == "dev_003" else ("narration", "narrate", 16)),
            "unexpected reference case")
    segments = records["after"]["runs"][0]["segments"]
    chunks = layout(segments, c, len(audio["after"]) // 4)
    for role, data in records.items():
        check_runs(role, data, c, segments, chunks)
    joins = list(itertools.accumulate(s["frames"] for s in segments))[:-1]
    pcm = taper_check(audio["before"], audio["after"], joins)
    require(audio["after"] == audio["profile"], "profile PCM differs from upgraded PCM")
    binaries = {k: v["config"]["binary_sha256"] for k, v in records.items()}
    stats = {k: timings(records[k]["runs"]) for k in ("before", "after")}
    profile = [r["stages"] for r in records["profile"]["runs"][1:]]
    return dict(key=key, prompt=p, voice=c["voice"], model=c["model"], model_hash=c["model_hash"],
                seed=c["seed"], steps=c["steps"], early=c["early"], segments=segments, pcm=pcm,
                profile_pcm_identical=True, capped_runs=0, sources=sources, timings=stats,
                warm_profiles=profile), binaries


def summarize(rows):
    paired = {}
    for role in ("before", "after"):
        stats = [r["timings"][role] for r in rows]
        paired[role] = {k: median(s["warm_medians"][k] for s in stats) for k in stats[0]["warm_medians"]}
        paired[role]["max_peak_mlx_bytes"] = max(s["peak_mlx_bytes"] for s in stats)
        paired[role]["warm_runs"] = sum(s["warm_count"] for s in stats)
    profiles = [p for row in rows for p in row["warm_profiles"]]
    stage_totals = {k: sum(p[k] for p in profiles) for k in STAGES}
    total = sum(stage_totals.values())
    return dict(pairs=len(rows), timings=paired,
                warm_rtf_change_pct=100 * (paired["after"]["rtf"] / paired["before"]["rtf"] - 1),
                diagnostic_warm_runs=len(profiles),
                diagnostic_time_share_pct={k: 100 * v / total for k, v in stage_totals.items()})


def report(folders):
    for role, directory in folders.items():
        for suffix in ("json", "wav"):
            keys = {p.stem for p in directory.glob(f"*__*.{suffix}")}
            require(keys == PANEL, f"{role} {suffix} panel mismatch: {sorted(keys ^ PANEL)}")
    rows, binaries = [], None
    for key in sorted(PANEL):
        try:
            row, ids = compare(key, folders)
            require(binaries is None or ids == binaries, "mixed binary hashes within a panel")
            require(not rows or row["model_hash"] == rows[0]["model_hash"], "mixed model hashes")
            binaries = ids
            rows.append(row)
        except (KeyError, TypeError, IndexError, ValueError, struct.error) as exc:
            raise ValueError(f"{key}: {exc}") from exc
    limitations = [
        "Mac development screen only. Two prompts, two voices, one model and one seed. Each mode has one prompt.",
        "The CLI stores only the first run as WAV. Later runs supply timings, durations and stop status.",
        "The legacy CLI lacks per-chunk frame counts. Its trace is checked against the upgraded layout and recorded preroll.",
        "Times exclude model loading and physical playback. Preroll is a retrospective lower bound from chunk arrivals.",
        "Stage shares use separate synchronized diagnostic runs. MLX peaks exclude other process memory.",
        "Binary and manifest hashes identify the recorded runs. These records do not capture every build flag or thermal condition."
    ]
    if INITIAL_UPGRADE in binaries.values():
        limitations.append("Build f7a27211360e predates the final joint Q/K rotation and flow broadcast edits. "
                           "Its results cannot validate those edits.")
    if binaries["profile"] != binaries["after"]:
        limitations.append("Profile timings describe a different binary and cannot be attributed to the upgraded timing runs.")
    summary = dict(passed=True, pairs=len(rows), frames=sum(r["pcm"]["frames"] for r in rows),
                   changed_frames=sum(r["pcm"]["changed_frames"] for r in rows),
                   joins=sum(len(r["pcm"]["joins"]) for r in rows), outside_window_differences=0,
                   capped_runs=0, profile_matches_after_binary=binaries["profile"] == binaries["after"])
    return dict(summary=summary, binary_sha256=binaries,
                inputs={k: label(v) for k, v in folders.items()},
                method="Require exact 48 kHz mono Float32 PCM, applying the Swift linear taper to 96 frames "
                       "per side of each internal join. Timing uses medians of the per-voice warm medians.",
                limitations=limitations, modes={m: summarize([r for r in rows if r["prompt"]["mode"] == m])
                                               for m in ("live", "narration")}, results=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for role in ("before", "after", "profile"):
        parser.add_argument("--" + role, type=Path, default=SCREEN / (role + "-release"))
    parser.add_argument("--output", type=Path, default=ROOT / "Reports/native-upgrade.json")
    args = parser.parse_args()
    folders = {k: getattr(args, k) for k in ("before", "after", "profile")}
    try:
        result = report(folders)
    except (OSError, ValueError, KeyError, TypeError, IndexError, struct.error, OverflowError) as exc:
        result = dict(summary=dict(passed=False, error=str(exc)), inputs={k: label(v) for k, v in folders.items()})
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result["summary"], indent=2))
    return 0 if result["summary"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
