"""Score saved WAVs after inference has stopped. See Benchmarks/scoring/README.md."""
import argparse
from collections import defaultdict
import itertools
import json
import os
from pathlib import Path
import sys

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

from scoring.assets import CACHE, ROOT, digest
from scoring.metrics import signal_metrics, text_metrics
from scoring.stats import pair_key, speaker_scores, summaries, seed_spread

BENCH = ROOT / "Benchmarks"
VERSION = "whisper-turbo-utmos22-ecapa-v1"
os.environ.update(NUMBA_CACHE_DIR=str(CACHE / "numba"), XDG_CACHE_HOME=str(CACHE),
                  HF_HOME=str(CACHE/"hf"), HF_HUB_OFFLINE="1", TORCH_HOME=str(CACHE/"torch"))


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.part")
    tmp.write_text(data, encoding="utf-8")
    tmp.replace(path)


def encode(obj):
    return json.dumps(obj, allow_nan=False, ensure_ascii=False)


def corpus(split):
    bank = "dev" if split in ("pilot","fast","enhanced") else split
    path = BENCH / "Corpus" / f"{bank}.jsonl"
    prompts = {r["id"]:r for r in map(json.loads, path.read_text().splitlines())}
    ids = list(prompts)
    if split == "pilot":
        ids = ["dev_001","dev_013"]
    elif split in ("fast", "enhanced"):
        ids = [k for k,r in prompts.items() if r["mode"] == "live"]
    seeds = [697, 2026] if split in ("evaluation","confirmation") else [697]
    expected = set(itertools.product(ids, ("female","male"), seeds))
    return prompts, expected


def audio(path, metadata, raters, args):
    result = dict(utmos=None, embedding=None, transcript="", failure=None)
    if metadata["status"] != "ok":
        return result | {"failure":"generation"}
    if not path.is_file():
        raise FileNotFoundError(f"Missing successful clip {path}")
    sha = digest(path)
    cache = CACHE / "ratings" / VERSION / (sha + ".json")
    if cache.exists() and (not args.force or args.cached_only):
        result = json.loads(cache.read_text())
        if result.get("wav_sha256") != sha:
            raise ValueError(f"Rating cache checksum mismatch for {path}")
        if not result.get("failure") and abs(result["pcm_s"]-metadata.get("audio_s",result["pcm_s"])) > .02:
            raise ValueError(f"Duration mismatch, stale metadata for {path}")
        return result
    if args.cached_only:
        return None
    result["wav_sha256"] = sha
    failure = None
    try:
        x, sr = sf.read(path, dtype="float32")
    except sf.LibsndfileError as exc:
        # Invalid file headers or encoding are evidence of bad output. Propagate
        # system-level errors (2, for example permission or I/O errors) to resume safely.
        if exc.code not in (1, 3, 4):
            raise
        failure = "invalid_pcm"
    else:
        if x.ndim != 1 or sr != 48000:
            failure = "wrong_format"
        elif len(x) < sr // 10 or not np.isfinite(x).all():
            failure = "invalid_pcm"
        elif float(np.max(np.abs(x))) < .0001:
            failure = "silent"
        elif abs(len(x)/sr - metadata.get("audio_s",len(x)/sr)) > .02:
            raise ValueError(f"Duration mismatch, stale metadata for {path}")
    if failure:
        # An unselected model is cache-only on later passes. Preserve its failed
        # attempts and full deletion counts or its denominator will shrink.
        result["failure"] = failure
        atomic(cache, encode(result) + "\n")
        return result
    x16 = resample_poly(x, 1, 3)
    if not raters:
        from scoring.raters import Raters
        raters.append(Raters(args.threads))
    result.update(signal_metrics(x,x16,sr))
    result.update(raters[0].rate(x16))
    atomic(cache, encode(result) + "\n")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--device", choices=["Mac","iPhone","iPad"], default="Mac")
    p.add_argument("--split", default="pilot", choices=["pilot","dev","evaluation","confirmation","stress","fast","enhanced","calibration"])
    p.add_argument("--baseline", default="Original")
    p.add_argument("--models", nargs="+", help="Only infer specified models and baseline. Previously scored clips remain.")
    p.add_argument("--threads", type=int, default=3, help="CPU threads for UTMOS and ECAPA")
    p.add_argument("--resamples", type=int, default=5000)
    p.add_argument("--cached-only", action="store_true", help="Rebuild summary without loading raters.")
    p.add_argument("--force", action="store_true", help="Ignore cached neural scores for selected models.")
    p.add_argument("--require-complete", action="store_true", help="Exit nonzero if an expected matched clip is missing.")
    args = p.parse_args()
    if args.threads < 1 or args.resamples < 0:
        p.error("threads must be positive and resamples non-negative")
    if args.force and args.cached_only:
        p.error("Choose either --force or --cached-only")
    directory = BENCH / args.device / args.split
    inputs = sorted(directory.glob("*/*__*__*.json"),key=lambda f:(f.parent.name!=args.baseline,str(f)))
    if not inputs:
        p.error(f"No clip metadata found below {directory}")
    prompts, expected = corpus(args.split)
    stress_entities = (json.loads((BENCH / "Corpus/stress-entities.json").read_text())
                       if args.split == "stress" else {})
    rows, raters, seen = [], [], set()
    versions = defaultdict(set)
    missed = 0
    for index,path in enumerate(inputs):
        if (ROOT/"logs/PAUSE-SCORING").exists() or (ROOT/"logs/PAUSE").exists():
            print("Scoring paused. Cached clips retained and previous report unchanged.",flush=True)
            return
        meta = json.loads(path.read_text())
        model = meta["model"]
        if model != path.parent.name or path.stem != "__".join(map(str,pair_key(meta))):
            raise ValueError(f"Metadata identity mismatch {path}")
        row = prompts[meta["id"]]
        if any(meta.get(k)!=row[k] for k in ("text","mode","tone")):
            raise ValueError(f"Stale corpus in {path}")
        versions[model].add(meta.get("model_hash"))
        if len(versions[model])>1:
            raise ValueError(f"Mixed checkpoints for {model}. Use separate result directories.")
        key = model, pair_key(meta)
        if key in seen:
            raise ValueError(f"Duplicate result {path}")
        seen.add(key)
        use_cache_only = args.cached_only
        if args.models and model not in [args.baseline]+args.models:
            args.cached_only = True
        note = audio(path.with_suffix(".wav"), meta, raters, args)
        args.cached_only = use_cache_only
        if note is None:
            missed += 1
            continue
        ref = row.get("reference",row["text"])
        item = {k:v for k,v in meta.items() if k not in ("chunk_arrivals_s",)}
        item.update(category=row["category"], reference=ref, scorer=VERSION, **note)
        item.setdefault("cap_hit", False)
        if note["failure"]:
            item.update(status="failed",rtf=None,ttfa_ms=None)
        item.update(text_metrics(ref,note["transcript"]))
        item["wpm"] = (60 * item["n_words"]/item["audio_s"]
                       if item["status"] == "ok" and item.get("audio_s", 0) > 0 else None)
        if args.split == "stress":
            item["stress_entities"] = stress_entities[row["id"]]
            item["stress_reference_match"] = item["normalized_match"] or text_metrics(row["text"],note["transcript"])["normalized_match"]
        item["wav"] = str(path.with_suffix(".wav").relative_to(ROOT)) if path.with_suffix(".wav").exists() else None
        rows.append(item)
        print(f"{index+1}/{len(inputs)} {model} {path.stem} edits={item['n_edits']}/{item['n_words']} UTMOS={item['utmos']}",flush=True)
    if not rows:
        raise SystemExit("No scored rows. No files were replaced.")
    speaker_scores(rows,args.baseline)
    summary = summaries(rows,args.baseline,expected,args.split,args.resamples)
    bank = "dev" if args.split in ("pilot", "fast", "enhanced") else args.split
    corpus_hash = digest(BENCH / "Corpus" / f"{bank}.jsonl")
    for model, group in summary.items():
        group["coverage"]["manifest_sha256"] = next(iter(versions[model]))
        group["coverage"]["corpus_sha256"] = corpus_hash
    if args.require_complete:
        target = set(args.models or versions) | {args.baseline}
        incomplete = [m for m in sorted(target) if not summary.get(m,{}).get("coverage",{}).get("complete")]
        if incomplete:
            sys.exit(f"Incomplete results for {', '.join(incomplete)}")
    spread = seed_spread(rows,args.baseline)
    for row in rows:
        row.pop("embedding",None)
    atomic(directory / "scores.jsonl", "".join(encode(r) + "\n" for r in rows))
    atomic(directory / "summary.json", json.dumps(summary,allow_nan=False,indent=2)+"\n")
    atomic(directory / "original_seed_spread.json", json.dumps(spread,allow_nan=False,indent=2)+"\n")
    print(f"Scored {len(rows)} records ({missed} uncached skipped) in {directory}")


if __name__ == "__main__":
    main()
