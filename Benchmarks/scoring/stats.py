"""Paired, prompt-clustered uncertainty by model, mode, voice and task category."""
from collections import defaultdict
import numpy as np

# The same prompt can have two voices and multiple seeds. It is one cluster.
KEY = ("id", "voice", "seed")
def pair_key(r):
    return tuple(r[k] for k in KEY)


def speaker_scores(rows, baseline):
    refs = {pair_key(r): r for r in rows if r["model"] == baseline}
    by_voice = defaultdict(list)
    for ref in refs.values():
        if ref.get("embedding") is not None and not ref["cap_hit"] and not ref.get("safety_cutoff"):
            by_voice[ref["voice"]].append((ref["id"], ref["embedding"]))
    centers = {}
    for row in rows:
        ref = refs.get(pair_key(row))
        row.update(speaker_cosine=None, paired_cosine=None)
        vec = row.get("embedding")
        if vec is None:
            continue
        if ref and ref.get("embedding") is not None:
            row["paired_cosine"] = float(np.clip(np.dot(vec, ref["embedding"]), -1, 1))
        k = row["id"], row["voice"]
        if k not in centers:
            entries = [v for pid, v in by_voice[k[1]] if pid != k[0]]
            if entries:
                mean = np.mean(entries, axis=0)
                centers[k] = mean / max(float(np.linalg.norm(mean)), 1.e-9)
            else:
                centers[k] = None
        if centers[k] is not None:
            row["speaker_cosine"] = float(np.clip(np.dot(vec, centers[k]), -1, 1))


def describe(rows):
    def aggregate(field, op=np.mean):
        values = [r[field] for r in rows if r.get(field) is not None]
        return float(op(values)) if values else None

    def total(field):
        return sum(r[field] for r in rows if r.get(field) is not None)

    n_words, edits = total("n_words"), total("n_edits")
    n_raw = total("verbatim_words")
    # Pace includes intended pauses. A silent or failed attempt has no measurable pace.
    seconds = total("audio_s")
    pace_words = sum(r["n_words"] for r in rows if r["status"]=="ok" and r.get("audio_s",0)>0)
    pace_duration = sum(r["audio_s"] for r in rows if r["status"]=="ok" and r.get("audio_s",0)>0)
    output = dict(
        wpm=(60 * pace_words / pace_duration if pace_duration else None),
        duration_weighted_rtf=total("wall_s") / seconds if seconds else None,
        stress_reading_match_pct=(100 * total("stress_reference_match") / len(rows)
                                  if all("stress_reference_match" in r for r in rows) else None),
        n=len(rows), n_prompts=len({r["id"] for r in rows}),
        n_failed=sum(r["status"] != "ok" for r in rows), cap_hits=total("cap_hit"),
        n_utmos=sum(r.get("utmos") is not None for r in rows),
        safety_cutoffs=total("safety_cutoff"),
        n_words=n_words, n_edits=edits, wer_pct=100 * edits / n_words if n_words else None,
        verbatim_wer_pct=100 * total("verbatim_edits") / n_raw if n_raw else None,
        match_pct=100 * total("normalized_match") / len(rows),
        utmos=aggregate("utmos"), speaker_cosine=aggregate("speaker_cosine"),
        paired_cosine=aggregate("paired_cosine"),
        mean_rtf=aggregate("rtf"), p50_rtf=aggregate("rtf", np.median),
        p95_rtf=aggregate("rtf", lambda a: np.percentile(a,95)),
        p50_ttfa_ms=aggregate("ttfa_ms", np.median),
        p95_ttfa_ms=aggregate("ttfa_ms", lambda a: np.percentile(a,95)),
        p95_preroll_ms=aggregate("preroll_ms", lambda a: np.percentile(a,95)),
        peak_mlx_bytes=aggregate("peak_mlx_bytes", max),
        peak_rss_bytes=aggregate("process_peak_rss_bytes", max),
        audio_s=total("audio_s"), wall_s=total("wall_s"),
        peak_dbfs=aggregate("peak_dbfs",max),
        max_clip_fraction=aggregate("clip_fraction",max),
        p50_f0_hz=aggregate("pitch_hz",np.median), mean_high_band_db=aggregate("high_band_db"),
        mean_onset_ms=aggregate("onset_ms"), max_boundary_to_p999=aggregate("boundary_to_p999",max),
        n_silent=sum(r.get("failure") == "silent" for r in rows),
    )
    return output


def compare(rows, refs, n_resamples=5000):
    """A paired change uses exactly matched mode, text, tone, prompt, voice and seed."""
    clusters = defaultdict(lambda: np.zeros(4, dtype=float))
    modes = {}
    matched = 0
    for row in rows:
        ref = refs.get(pair_key(row))
        if not ref or any(ref.get(k) != row.get(k) for k in ("text", "reference", "mode", "tone", "steps")):
            continue
        matched += 1
        values = clusters[row["id"]]
        modes[row["id"]] = row["mode"]
        values[:2] += [row["n_edits"] - ref["n_edits"], row["n_words"]]
        if row.get("utmos") is not None and ref.get("utmos") is not None:
            values[2:] += [ref["utmos"] - row["utmos"], 1]
    result = dict(n_pairs=matched, paired_prompts=len(clusters), wer_delta_pp=None,
                  utmos_loss=None, wer_delta_ci95_pp=None, utmos_loss_ci95=None,
                  quality_evidence="insufficient")
    if not clusters:
        return result
    keys = sorted(clusters)
    arr = np.asarray([clusters[k] for k in keys])
    total = arr.sum(axis=0)
    result.update(wer_delta_pp=float(100 * total[0] / total[1]) if total[1] else None,
                  utmos_loss=float(total[2]/total[3]) if total[3] else None,
                  n_mos_pairs=int(total[3]))
    if len(keys) < 5 or n_resamples < 1:
        return result
    rng = np.random.default_rng(6972026)
    boot = np.zeros((n_resamples, 4))
    for mode in sorted(set(modes.values())):
        sub = arr[[modes[k] == mode for k in keys]]
        indexes = rng.integers(0, len(sub), size=(n_resamples, len(sub)))
        boot += sub[indexes].sum(axis=1)
    for name, j, scale in (("wer_delta",0,100), ("utmos_loss",2,1)):
        valid = boot[:,j+1] > 0
        if valid.any():
            delta = scale * boot[valid,j] / boot[valid,j+1]
            result[name + ("_ci95_pp" if j == 0 else "_ci95")] = np.percentile(delta, [2.5,97.5]).tolist()
            result[name + ("_upper95_pp" if j == 0 else "_upper95")] = float(np.percentile(delta,95))
    return result


def summaries(rows, baseline, expected, split, n_resamples=5000):
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["model"]].append(r)
    refs = {pair_key(r): r for r in grouped.get(baseline, [])}
    result = {}
    for model, bucket in sorted(grouped.items()):
        subsets = defaultdict(list)
        for r in bucket:
            for label in ("all",r["mode"],r["voice"],"category/" + r["category"]):
                subsets[label].append(r)
        group = {}
        observed = {pair_key(r) for r in bucket}
        complete = bool(expected) and observed == expected
        for label, subset in subsets.items():
            stats = describe(subset)
            if model != baseline:
                stats.update(compare(subset, refs, 0 if label.startswith("category/") else n_resamples))
                # Do not call a development or partially recorded candidate noninferior.
                if all((complete, set(refs) == expected, split in ("evaluation","confirmation"),
                        label in ("all","live","narration"), stats["n_pairs"] == stats["n"])):
                    if stats["n_failed"] or stats["cap_hits"] or stats["safety_cutoffs"]:
                        stats["quality_evidence"] = "generation_failure"
                    elif stats.get("n_mos_pairs") != stats["n"] or not stats.get("utmos_loss_ci95"):
                        stats["quality_evidence"] = "insufficient"
                    elif stats["wer_delta_upper95_pp"] <= 1.0 and stats["utmos_loss_upper95"] <= .15:
                        stats["quality_evidence"] = "within_margins"
                    elif stats["wer_delta_ci95_pp"][0] > 1 or stats["utmos_loss_ci95"][0] > .15:
                        stats["quality_evidence"] = "outside_margins"
                    else:
                        stats["quality_evidence"] = "inconclusive"
            else:
                stats["quality_evidence"] = "baseline"
            group[label] = stats
        group["coverage"] = dict(expected=len(expected), observed=len(observed),
                                 missing=len(expected-observed), unexpected=len(observed-expected),
                                 complete=complete)
        result[model] = group
    return result


def seed_spread(rows, baseline):
    """Measure the variability of the original at two fixed seeds without mixing voices."""
    family = defaultdict(dict)
    for r in rows:
        if r["model"] == baseline:
            family[r["id"], r["voice"]][r["seed"]] = r
    observed = defaultdict(list)
    for pair in family.values():
        if 697 not in pair or 2026 not in pair:
            continue
        a,b = pair[697], pair[2026]
        for group in ("all", a["voice"], a["mode"]):
            observed[group].append((a,b))
    out = {}
    for group,pairs in observed.items():
        obj = dict(n_pairs=len(pairs))
        for field in ("utmos", "wer_pct", "audio_s", "pitch_hz", "high_band_db"):
            values = [abs(a[field]-b[field]) for a,b in pairs if a.get(field) is not None and b.get(field) is not None]
            obj["mean_abs_"+field] = float(np.mean(values)) if values else None
        cos = [np.clip(np.dot(a["embedding"],b["embedding"]), -1, 1) for a,b in pairs
               if a.get("embedding") is not None and b.get("embedding") is not None]
        obj["mean_cosine"] = float(np.mean(cos)) if cos else None
        out[group] = obj
    return out
