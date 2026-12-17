"""Rank only verified Caramel Cuts candidates. Standard library, no inference."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import median
import json
import math
import re

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {"iPhone": "iPhone15,5", "iPad": "iPad13,4"}
MODES = ("live", "narration")
DIMENSIONS = ("utmos", "wer_pct", "median_rtf", "first_audio_p95_ms", "peak_bytes", "disk_bytes", "energy_j_per_audio_minute")
WEIGHTS = {
    "overall": (30, 20, 15, 10, 10, 10, 5),
    "live": (25, 15, 20, 20, 10, 5, 5),
    "narration": (40, 25, 10, 5, 10, 5, 5),
}
BUDGETS = (500, 750, 1000, 1500)
DEFAULT_BUDGET = "1000"
PANEL_SIZES = {"evaluation": 480, "confirmation": 160}


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def positive(value):
    return finite(value) and value > 0


def pct95(values):
    xs = sorted(values)
    if not xs:
        return None
    ix = .95 * (len(xs)-1)
    lo, hi = math.floor(ix), math.ceil(ix)
    return xs[lo] + (ix-lo) * (xs[hi]-xs[lo])


def snake(obj):
    if isinstance(obj, list):
        return [snake(v) for v in obj]
    if isinstance(obj, dict):
        return {re.sub(r"(?<!^)(?=[A-Z])", "_", k).lower(): snake(v) for k,v in obj.items()}
    return obj


def expected_trials(corpus):
    """Reproduce Trial.corpus() category selection, then cover both voices and seeds."""
    keys = set()
    for mode in MODES:
        groups = defaultdict(list)
        for prompt in corpus:
            if prompt["mode"] == mode:
                groups[prompt["category"]].append(prompt)
        ordered = [groups[c][i] for i in range(12) for c in sorted(groups) if len(groups[c]) > i]
        for prompt in ordered[:12]:
            for voice in ("female","male"):
                for seed in (697,2026):
                    keys.add((prompt["id"], mode, prompt["tone"], voice, seed))
    if len(keys) != 96:
        raise ValueError("Expected 24 distinct device prompts and 96 total conditions")
    return keys


def valid_panel(pkg, group, split, corpus_hash, *, baseline=False):
    """Fail closed on missing results, incomplete pairing and stale artifacts."""
    if not group:
        return [split + " missing"]
    n = PANEL_SIZES[split]
    coverage = group.get("coverage", {})
    if not (coverage.get("complete") is True and coverage.get("observed") == coverage.get("expected") == n):
        return [split + " incomplete"]
    if coverage.get("manifest_sha256") != pkg["sha256"] or coverage.get("corpus_sha256") != corpus_hash:
        return [split + " checkpoint or corpus mismatch"]
    issues = []
    for label in ("all", *MODES):
        stats = group.get(label, {})
        expected = n if label == "all" else n // 2
        if (stats.get("n") != expected or stats.get("n_utmos") != expected or
            not finite(stats.get("utmos")) or not finite(stats.get("wer_pct")) or
            stats.get("n_failed") != 0):
            issues.append(f"{split} {label} ratings incomplete")
            continue
        if baseline:
            continue
        if stats.get("cap_hits") != 0 or stats.get("safety_cutoffs") != 0:
            issues.append(f"{split} {label} generation limit")
        if stats.get("n_pairs") != expected or stats.get("n_mos_pairs") != expected:
            issues.append(f"{split} {label} missing pairs")
        if not (stats.get("quality_evidence") == "within_margins" and
                finite(stats.get("wer_delta_upper95_pp")) and stats["wer_delta_upper95_pp"] <= 1 and
                finite(stats.get("utmos_loss_upper95")) and stats["utmos_loss_upper95"] <= .15):
            issues.append(f"{split} {label} quality unconfirmed")
    return issues


def native_score_issues(data, records, corpus):
    """Verify individual paired native rows before trusting aggregate quality bounds."""
    prompts = {p["id"]: p for p in corpus}
    if (len(prompts) != len(corpus) or len(prompts) != 40 or
            any(sum(p["mode"] == m for p in corpus) != 20 for m in MODES)):
        return ["invalid confirmation corpus"]
    expected = {(pid, voice, seed) for pid in prompts for voice in ("female", "male") for seed in (697, 2026)}
    manifests = {"Original": data["baseline_manifest_sha256"], data["model"]: data["manifest_sha256"]}
    if len(records) != 2 * len(expected):
        return ["incorrect score count"]
    if not isinstance(data.get("scorer"), str) or not data["scorer"].strip():
        return ["missing scorer version"]
    seen = {model: set() for model in manifests}
    paired, groups, paths = {}, defaultdict(list), set()
    for line in records:
        row = json.loads(line)
        model = row["model"]
        key = row["id"], row["voice"], row["seed"]
        if model not in manifests or type(row["seed"]) is not int or key not in expected or key in seen[model]:
            return ["duplicate or unexpected score identity"]
        seen[model].add(key)
        prompt = prompts[key[0]]
        narrate = prompt["mode"] == "narration"
        if (any(row[k] != prompt[k] for k in ("text", "mode", "tone", "category")) or
                row["reference"] != prompt.get("reference", prompt["text"]) or
                row["model_hash"] != manifests[model] or row["corpus_sha256"] != data["corpus_sha256"] or
                row["binary_sha256"] != data["binary_sha256"] or row["scorer"] != data["scorer"] or
                row["schedule"] != "reference" or row["steps"] != (16 if narrate else 7) or
                row["kind"] != ("narrate" if narrate else "stream") or row["narration"] is not narrate or
                row["script"] is not False or row["early"] is not True or row["profiled"] is not False or
                "stages" in row or row["run"] != 1):
            return ["score provenance mismatch"]
        if (row["status"] != "ok" or row.get("failure") or row["cap_hit"] is not False or
                row["safety_cutoff"] is not False or not finite(row["clip_fraction"]) or row["clip_fraction"] != 0 or
                not positive(row["utmos"]) or not isinstance(row["transcript"], str) or
                any(not finite(row[k]) or abs(row[k]) > 1 for k in ("speaker_cosine", "paired_cosine")) or
                type(row["n_words"]) is not int or row["n_words"] <= 0 or
                type(row["n_edits"]) is not int or row["n_edits"] < 0 or
                not finite(row["wer_pct"]) or not math.isclose(row["wer_pct"], 100*row["n_edits"]/row["n_words"]) or
                any(not positive(row[k]) for k in ("pcm_s", "audio_s", "wall_s", "rtf", "ttfa_ms")) or
                not math.isclose(row["rtf"], row["wall_s"]/row["audio_s"]) or
                not math.isclose(row["pcm_s"], row["audio_s"])):
            return ["failed or incomplete score"]
        wav = Path(row["wav"])
        if (wav in paths or wav.is_absolute() or ".." in wav.parts or
                wav.name != "__".join(map(str, key)) + ".wav" or
                not re.fullmatch("[0-9a-f]{64}", row["wav_sha256"])):
            return ["invalid recording identity"]
        paths.add(wav)
        layout, frames = [], 0
        for i, seg in enumerate(row["segments"]):
            if (seg["index"] != i or seg["seed"] != key[2]+i or seg["hit_limit"] is not False or
                    type(seg["token_count"]) is not int or seg["token_count"] <= 0 or
                    type(seg["frames"]) is not int or seg["frames"] <= 0 or seg["frames"] % 7680):
                return ["invalid or capped segment"]
            layout.append(seg["token_count"])
            frames += seg["frames"]
        count = len(re.split(r"(?<=[.!?])\s+", prompt["text"])) if narrate else 1
        if len(layout) != count or not math.isclose(frames/48000, row["audio_s"]):
            return ["incomplete utterance"]
        signature = (layout, row["n_words"])
        if paired.setdefault(key, signature) != signature:
            return ["unmatched tokenization or reference word count"]
        for mode in ("all", prompt["mode"]):
            groups[model, mode].append(row)
    for model, keys in seen.items():
        summary = data["results"][model]
        if keys != expected or summary["coverage"]["binary_sha256"] != data["binary_sha256"]:
            return ["incomplete or mixed score panel"]
        for mode in ("all", *MODES):
            rows = groups[model, mode]
            words = sum(r["n_words"] for r in rows)
            edits = sum(r["n_edits"] for r in rows)
            actual = summary[mode]
            if (actual["n_words"] != words or actual["n_edits"] != edits or
                    not math.isclose(actual["wer_pct"], 100*edits/words, abs_tol=1e-9) or
                    not math.isclose(actual["utmos"], math.fsum(r["utmos"] for r in rows)/len(rows), abs_tol=1e-9)):
                return ["aggregate ratings disagree with score records"]
    return []


def native_confirmation_issues(root, pkg, baseline, corpus_hash):
    """Require a complete, separately rendered native panel for the actual CLI."""
    folder = root/"Benchmarks"/"Mac"/"native-confirmation"/(pkg["id"]+"__reference")
    summary = folder/"summary.json"
    scores = folder/"scores.jsonl"
    binary = root/"Build"/"bin"/"CaramelCLI"
    if not all(p.is_file() for p in (summary,scores,binary)):
        return ["native confirmation missing"]
    try:
        data = json.loads(summary.read_text())
        raw = scores.read_bytes()
        required = dict(protocol_version=1,status="complete",model=pkg["id"],
            manifest_sha256=pkg["sha256"],corpus_sha256=corpus_hash,schedule="reference",
            live_steps=7,narration_steps=16,baseline="Original",baseline_manifest_sha256=baseline["sha256"],
            baseline_schedule="reference",baseline_live_steps=7,baseline_narration_steps=16,
            binary_sha256=sha256(binary.read_bytes()).hexdigest(),scores_sha256=sha256(raw).hexdigest())
        if not all(data.get(k)==v for k,v in required.items()):
            return ["native confirmation provenance mismatch"]
        if (data.get("qualified") is not True or data.get("profiled") is not False
                or data.get("early_first_chunk") is not True or data.get("resamples",0) < 5000):
            return ["native quality unconfirmed"]
        groups=data["results"]
        reasons=valid_panel(pkg,groups.get(pkg["id"]),"confirmation",corpus_hash)
        reasons+=valid_panel(baseline,groups.get("Original"),"confirmation",corpus_hash,baseline=True)
        corpus = (root/"Benchmarks"/"Corpus"/"confirmation.jsonl").read_bytes()
        if sha256(corpus).hexdigest() != corpus_hash:
            return ["native confirmation corpus mismatch"]
        reasons += native_score_issues(data, raw.splitlines(), list(map(json.loads, corpus.splitlines())))
        return ["native "+r for r in reasons]
    except (OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError):
        return ["invalid native confirmation"]


def device_result(pkg, reports, target, corpus_hash, expected):
    """Use only matching hardware, checkpoint, cue set and OS. Never pool phones with tablets."""
    issues = set()
    matching = [r for r in reports if r.get("device") == target and
                r.get("model") == pkg["id"] and r.get("manifest_sha256") == pkg["sha256"]
                and r.get("corpus_sha256") == corpus_hash and r.get("suite") in ("full","soak")
                and r.get("schedule") == "reference" and r.get("profiled") is False
                and r.get("protocol_version") == 2 and r.get("playback") == "raw"
                and r.get("early_first_chunk") is True
                and (r.get("live_steps"),r.get("narration_steps")) == (7,16)]
    if not matching:
        return {"reasons":["no matching reference full and soak reports (protocol 2)"], "reports":0}
    # Keep failed or interrupted runs from the same build. Cherry-picking a retry is unsafe.
    builds = {r.get("build") for r in matching}
    if len(builds) != 1 or not all(builds):
        issues.add("missing or mixed app builds")
    systems = {r.get("system") for r in matching}
    if len(systems) != 1 or not all(systems):
        issues.add("OS build mismatch")
    by_mode = {m:[] for m in MODES}
    runs, peaks, durations, energy = [], [], [], []
    for report in matching:
        suite = report["suite"]
        if report.get("status") != "complete" or report.get("error") or report.get("crashes",0):
            issues.add("unfinished or failed " + suite)
        if report.get("fresh_process") is not True or report.get("low_power_mode") is not False:
            issues.add("fresh process or power state unverified")
        if report.get("starting_thermal") not in ("nominal", "fair"):
            issues.add("thermal conditions unsuitable at launch")
        if not positive((report.get("cancellation") or {}).get("render_stop_ms")):
            issues.add("cancellation not verified")
        if report.get("model_bytes") != pkg["bytes"]:
            issues.add("package size mismatch")
        if not positive(report.get("peak_bytes")):
            issues.add("peak footprint missing")
        else:
            peaks.append(report["peak_bytes"])
        obs = report.get("observations") or []
        tests = []
        for item in obs:
            values = item.get("metrics") or {}
            if item.get("failure") or not values:
                issues.add("failed trial")
            if values.get("cap_hit") is not False:
                issues.add("generation limit or missing limit telemetry")
            if values.get("playback_mode") != "raw" or values.get("stage_profile") is not None:
                issues.add("nonstandard playback path")
            if values.get("clipped_fraction") != 0:
                issues.add("clipping or missing signal data")
            if values.get("underruns") != 0 or values.get("underrun_ms") != 0:
                issues.add("playback underrun or missing playback telemetry")
            if positive(values.get("process_peak_bytes")):
                peaks.append(values["process_peak_bytes"])
            if item.get("phase") != ("warm" if suite == "full" else "soak"):
                continue
            mode = item.get("mode")
            if mode not in MODES or (suite == "soak" and mode != "live"):
                issues.add("invalid trial mode")
                continue
            if not (positive(values.get("rtf")) and positive(values.get("speech_onset_ms"))
                    and finite(values.get("output_latency_ms")) and values["output_latency_ms"] >= 0
                    and finite(values.get("audio_setup_ms")) and values["audio_setup_ms"] >= 0
                    and positive(values.get("estimated_audible_ms"))
                    and abs(values["estimated_audible_ms"] - values["speech_onset_ms"]
                            - values["audio_setup_ms"] - values["output_latency_ms"]) < 1):
                issues.add("missing speed or speech-onset data")
                continue
            trial_key = (item.get("prompt"),mode,item.get("tone"),
                         str(item.get("voice")).removeprefix("caramel-2-"),item.get("seed"))
            point = (values["rtf"], values["estimated_audible_ms"])
            tests.append((trial_key,point))
            if suite == "full":
                by_mode[mode].append(point)
        if suite == "full":
            if len(tests) != len(expected) or {key for key,_ in tests} != expected:
                issues.add("full suite lacks 96 matched trials")
        else:
            elapsed = report.get("soak_seconds")
            if len(tests) < 20 or not positive(elapsed) or elapsed < 600:
                issues.add("soak shorter than 600 seconds, missing duration or fewer than 20 timings")
            else:
                durations.append(elapsed)
                if median(x[0] for _,x in tests) > .9 or pct95(x[1] for _,x in tests) >= 500:
                    issues.add("sustained live timing outside target")
            # Optional imported power trace. Charging zeros and absent measurements are not energy data.
            power = report.get("energy_j_per_audio_minute")
            energy.append(power if positive(power) and report.get("charging") is False else None)
        runs.append(dict(id=report.get("id"),suite=suite,status=report.get("status"),trials=len(tests)))
    if not durations:
        issues.add("no complete 10-minute soak")
    if not all(by_mode.values()):
        issues.add("full suite missing live or narration trials")
    peak = max(peaks,default=None)
    if peak is None or peak >= 2_000_000_000:
        issues.add("peak footprint missing or at least 2 GB")
    timed = {}
    for mode in (*MODES,"all"):
        points = by_mode[mode] if mode != "all" else by_mode["live"]+by_mode["narration"]
        if not points:
            continue
        rtf = median(x[0] for x in points)
        onset = pct95(x[1] for x in points)
        timed[mode] = dict(n=len(points), median_rtf=rtf, first_audio_p95_ms=onset)
        if mode == "live" and (rtf > .9 or onset >= 500):
            issues.add("live timing outside target")
        if mode == "narration" and rtf > 1.5:
            issues.add("narration timing outside target")
    return dict(reasons=sorted(issues), reports=len(matching), runs=runs, timing=timed,
                soak_seconds=min(durations,default=None), peak_bytes=peak,
                energy_j_per_audio_minute=median(energy) if energy and all(energy) else None)


def vector(pkg, panel, profile, native=None):
    mode = "all" if profile == "overall" else profile
    latency_mode = "live" if profile == "overall" else profile
    q = panel[mode]
    if native is None:
        speed = q.get("p50_rtf")
        first = panel[latency_mode].get("p95_ttfa_ms")
        peak = panel["all"].get("peak_rss_bytes")
        energy = None
    else:
        speed = native["timing"][mode]["median_rtf"]
        first = native["timing"][latency_mode]["first_audio_p95_ms"]
        peak = native["peak_bytes"]
        energy = native.get("energy_j_per_audio_minute")
    return dict(zip(DIMENSIONS,(q["utmos"],q["wer_pct"],speed,first,peak,pkg["bytes"],energy)))


def rank(values, profile, budget):
    """Minimize all costs and maximize UTMOS. Every contender shares identical dimensions."""
    cohort = {name:v for name,v in values.items() if v["disk_bytes"] < budget * 1_000_000}
    out = dict(selected=None, eligible=sorted(cohort), pareto=[], scores={}, weights={})
    if not cohort:
        return out
    active = [d for d in DIMENSIONS if all(finite(row[d]) for row in cohort.values())]
    if set(DIMENSIONS[:-1]) - set(active):
        raise ValueError("Incomplete candidate vector")
    def benefit(name,d):
        value = cohort[name][d]
        return value if d == "utmos" else -value
    def dominates(a,b):
        gaps = [benefit(a,d) - benefit(b,d) for d in active]
        return min(gaps) >= 0 and max(gaps) > 0
    frontier = [a for a in sorted(cohort) if not any(dominates(b,a) for b in cohort)]
    bounds = {d:(min(benefit(n,d) for n in frontier),max(benefit(n,d) for n in frontier)) for d in active}
    weights = {d:w for d,w in zip(DIMENSIONS,WEIGHTS[profile]) if d in bounds and bounds[d][0] < bounds[d][1]}
    weights = {d:w/sum(weights.values()) for d,w in weights.items()}
    scores = {}
    for name in frontier:
        scores[name] = 100 * sum(w*(benefit(name,d)-bounds[d][0])/(bounds[d][1]-bounds[d][0])
                                 for d,w in weights.items()) if weights else None
    order = sorted(frontier,key=lambda n:(-round(scores[n] or 0,10),cohort[n]["disk_bytes"],n))
    out.update(selected=order[0], pareto=order, scores=scores, weights=weights)
    return out


def build(root=ROOT):
    folder = root / "Benchmarks"
    packages = json.loads((root / "Reports/models.json").read_text())
    by_id = {pkg["id"]:pkg for pkg in packages}
    if "Original" not in by_id or len(by_id) != len(packages):
        raise ValueError("Need a unique model ID for every package, including Original")
    panels, corpus_hashes = {}, {}
    for split in ("pilot","dev",*PANEL_SIZES):
        path = folder / "Mac" / split / "summary.json"
        panels[split] = json.loads(path.read_text()) if path.is_file() else {}
        if split in PANEL_SIZES:
            corpus_hashes[split] = sha256((folder / "Corpus" / (split+".jsonl")).read_bytes()).hexdigest()
    expected = expected_trials([json.loads(line) for line in (folder / "Corpus/evaluation.jsonl").read_text().splitlines()])
    source = {device:[snake(json.loads(p.read_text())) for p in sorted((folder/device).rglob("report.json"))]
              for device in TARGETS}
    rows = {}
    for pkg in sorted(packages,key=lambda p:(p["bytes"],p["id"])):
        name = pkg["id"]
        row = rows[name] = {"bytes":pkg["bytes"],"sha256":pkg["sha256"],"panels":{},"devices":{}}
        for split, panel in panels.items():
            if name in panel:
                group = panel[name]
                row["panels"][split] = {k:group["all"].get(k) for k in
                    ("n","n_prompts","n_failed","cap_hits","safety_cutoffs","wer_pct","utmos","quality_evidence")}
                row["panels"][split]["complete"] = group.get("coverage",{}).get("complete",False)
        for split in PANEL_SIZES:
            row[split+"_issues"] = valid_panel(pkg,panels[split].get(name),split,
                                               corpus_hashes[split],baseline=name=="Original")
        if name != "Original":
            row["native_confirmation_issues"] = native_confirmation_issues(
                root, pkg, by_id["Original"], corpus_hashes["confirmation"])
        for device,target in TARGETS.items():
            row["devices"][device] = device_result(pkg,source[device],target,corpus_hashes["evaluation"],expected)
    output = dict(default_budget_mb=int(DEFAULT_BUDGET),
        weights={k:dict(zip(DIMENSIONS,v)) for k,v in WEIGHTS.items()},
        models=rows, rankings={}, targets=TARGETS,
        native_files={device:len(reports) for device,reports in source.items()})
    for surface in ("Mac",*TARGETS):
        blockers, metrics = {}, {profile:{} for profile in WEIGHTS}
        for name,row in rows.items():
            if name == "Original":
                continue
            problems = list(row["evaluation_issues"])
            if rows["Original"]["evaluation_issues"]:
                problems.append("baseline evaluation unavailable")
            device = None
            if surface != "Mac":
                device = row["devices"][surface]
                problems += row["confirmation_issues"] + row["native_confirmation_issues"] + device["reasons"]
                if rows["Original"]["confirmation_issues"]:
                    problems.append("baseline confirmation unavailable")
            if not problems:
                values = {profile:vector(by_id[name],panels["evaluation"][name],profile,device)
                          for profile in WEIGHTS}
                if not all(positive(v[k]) for v in values.values() for k in DIMENSIONS[2:-1]):
                    problems.append("timing or memory incomplete")
                else:
                    for profile,v in values.items():
                        metrics[profile][name]=v
            if problems:
                blockers[name]=sorted(set(problems))
        choices = {str(cap):{p:rank(metrics[p],p,cap) for p in WEIGHTS} for cap in BUDGETS}
        recommended = choices[DEFAULT_BUDGET]["overall"]["selected"]
        output["rankings"][surface] = dict(
            stage="provisional" if surface=="Mac" else "device",
            provisional_finalist=recommended if surface=="Mac" else None,
            confirmed_winner=recommended if surface!="Mac" else None,
            blocked=blockers, metrics=metrics, budgets_mb=choices)
    return output


def markdown(result):
    models, ranking = result["models"], result["rankings"]
    catalog = json.loads((Path(__file__).resolve().parents[1] / "Brand/catalog.json").read_text())
    editions = {m["id"]: m for m in catalog["models"]}
    def edition_label(name):
        edition = editions.get(name)
        row = models.get(name, {})
        if not edition or (edition["sha256"], edition["bytes"]) != (row.get("sha256"), row.get("bytes")):
            return name
        title = edition["name"] if name == "Original" else edition["short"]
        return f"[{title}](Models/{name}.md) (`{name}`)"
    phone,tablet = (ranking[d]["confirmed_winner"] for d in TARGETS)
    finalist = ranking["Mac"]["provisional_finalist"]
    lines = [
        "![The Listening Bench](../Brand/Headers/the-listening-bench.svg)", "",
        "# Caramel Cuts · Model selection", "",
        "[Bits & Breath](../README.md) · [Package index](Models/README.md) · [Study notes](Quality-Performance.md)", "",
        "The preferred package has a strict 1,000 MB storage ceiling. Each budget below includes smaller packages.", "",
        "| Target | Selection under 1 GB | Evidence |","|---|---|---|",
        f"| Mac screening | {edition_label(finalist) or 'No finalist yet'} | {sum(not r['evaluation_issues'] for n,r in models.items() if n!='Original')} variants passed the full quality screen |"
    ]
    for (label, hw),winner in zip((("iPhone 15 Plus","iPhone"),("11-inch iPad Pro, 3rd generation","iPad")),(phone,tablet)):
        records = result["native_files"][hw]
        lines.append(f"| {label} | {edition_label(winner) or 'No confirmed winner'} | {records} native report files, "
                     f"{len(ranking[hw]['metrics']['overall'])} variants qualified |")
    if not phone and not tablet:
        lines += ["","Mobile recommendations remain open until a variant passes held-out quality checks and the required tests on that physical device."]
    lines += ["","## Results by storage budget",""]
    if any(subject["metrics"]["overall"] for subject in ranking.values()):
        lines += ["The Mac column identifies candidates for confirmation. Device columns require measured mobile performance. A dash means no variant qualifies yet.","",
                  "| Budget | Priority | Mac shortlist | iPhone | iPad |","|---|---|---|---|---|"]
        for budget in BUDGETS:
            for profile in WEIGHTS:
                picks = [ranking[d]["budgets_mb"][str(budget)][profile]["selected"] or "—" for d in ("Mac",*TARGETS)]
                lines.append(f"| < {budget:,} MB | {profile.title()} | " + " | ".join(map(edition_label, picks)) + " |")
    else:
        lines += ["No model has cleared the full evaluation and selection criteria. The pilot counts below show how often a package finished all four clips without a failure or a generation limit. They do not establish speech quality.","",
                  "| Storage ceiling | Packages | Complete pilots | Pilots without failures or caps |",
                  "|---|---:|---:|---:|"]
        for budget in BUDGETS:
            candidates = [row for name,row in models.items() if name!="Original" and row["bytes"] < budget*1e6]
            tests = [row["panels"].get("pilot",{}) for row in candidates]
            finished = [t for t in tests if t.get("complete") and t.get("n")==4]
            clean = [t for t in finished if t.get("n_failed")==t.get("cap_hits")==t.get("safety_cutoffs")==0]
            lines.append(f"| Under {budget:,} MB | {len(candidates)} | {len(finished)} | {len(clean)} |")
    lines += ["","## Evidence by package","",
              "Pilot, development and incomplete results are exploratory. A cap hit means generation reached the length limit. The word error rate can exceed 100% when a transcript contains extra words.", "",
              "| Package | MB | Latest Mac panel | Clips | Caps | WER | Predicted MOS | Evaluation | Confirmation |",
              "|---|---:|---|---:|---:|---:|---:|---|---|"]
    for name,row in models.items():
        split = next((s for s in ("evaluation","dev","pilot") if s in row["panels"]),None)
        panel = row["panels"].get(split,{})
        def format_value(field,pattern):
            val=panel.get(field)
            return format(val,pattern) if finite(val) else "—"
        def stage_status(stage):
            if stage not in row["panels"]:
                return "Pending"
            if not row["panels"][stage]["complete"]:
                return "Partial"
            if row[stage+"_issues"]:
                return "Not qualified"
            return "Reference" if name=="Original" else "Passed"
        lines.append(f"| {edition_label(name)} | {row['bytes']/1e6:,.2f} | {split or '—'} | {panel.get('n','—')} | "
                     f"{panel.get('cap_hits','—')} | {format_value('wer_pct','.2f') + '%' if finite(panel.get('wer_pct')) else '—'} | "
                     f"{format_value('utmos','.2f')} | {stage_status('evaluation')} | {stage_status('confirmation')} |")
    lines += ["","## Selection rules","",
        "- The Mac screen requires a complete 480-clip evaluation of both the candidate and the original. Mobile selection additionally requires the 160 confirmation conditions per model in both the Python and native Swift pipelines. The model manifest and corpus digests must match.",
        "- Each mode and the pooled evaluation must keep the one-sided upper 95% bounds within one percentage point of additional word errors and 0.15 points of predicted naturalness loss. Generation failures and cap hits disqualify a candidate.",
        "- Each physical device needs one consistent app build, reference schedule and protocol 2, a complete 96-trial suite plus at least 600 seconds of sustained live synthesis. The peak process footprint must stay below 2 GB. Failed runs, underruns, missing limit telemetry and cap hits prevent selection.",
        "- Live p95 estimated time to audible speech must be below 500 ms, with median synthesis time at most 0.9 seconds per second of audio, including the sustained run. Narration allows up to 1.5. The app estimates audible onset by including audio setup and adding output latency to the first rendered speech frame. Model loading is separate.",
        "- Device rankings use matched Mac evaluation scores for speech quality and device measurements for performance. Mac screening uses first PCM and peak process RSS. Overall latency uses live speech. Rankings use the raw evaluation scores after the confirmation gate, keeping confirmation independent of tuning.",
        "", "| Priority | Naturalness | Accuracy | Speed | First audio | Peak memory | Storage | Energy |",
        "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for profile, weights in WEIGHTS.items():
        lines.append(f"| {profile.title()} | " + " | ".join(map(str,weights)) + " |")
    lines += ["","Within each budget, remove any candidate matched or beaten on every metric and beaten on at least one. Normalize the remaining metric ranges to zero through one and renormalize the weights after excluding constants. Omit energy for the whole comparison unless every eligible candidate has a positive, unplugged measurement per minute of rendered audio. Break ties by smaller package, then model ID.",
              "","[Machine-readable comparisons, disqualifications and Pareto sets](rankings.json)",""]
    return "\n".join(lines)


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", action="store_true", help="Render only the published rankings Markdown")
    if parser.parse_args().snapshot:
        folder = ROOT / "Reports"
        report = json.loads((folder / "rankings.json").read_text())
        (folder / "Rankings.md").write_text(markdown(report), encoding="utf-8")
        return
    report=build()
    for filename,content in (("rankings.json",json.dumps(report,indent=2,allow_nan=False)+"\n"),
                             ("Rankings.md",markdown(report))):
        path=ROOT/"Reports"/filename
        tmp=path.with_suffix(path.suffix+".part")
        tmp.write_text(content,encoding="utf-8")
        tmp.replace(path)
    for surface,row in report["rankings"].items():
        print(surface,row["confirmed_winner"] or row["provisional_finalist"] or "no eligible model")


if __name__=="__main__":
    main()
