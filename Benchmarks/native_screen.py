"""Matched Swift development screen. Does not rewrite the frozen Python panels."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import median
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/"Benchmarks/Mac/native-screen"
SCHEDULES = {"reference": (7,16), "fast": (5,10), "sprint": (4,8)}
MODELS = ("Original","Balanced-4D","Balanced-5","Lite-Adaptive")

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def save(path, obj):
    scratch = path.with_suffix(".partial")
    scratch.write_text(json.dumps(obj, indent=2, allow_nan=False)+"\n")
    scratch.replace(path)

def trials(panel):
    prompts = [json.loads(row) for row in (ROOT/"Benchmarks/Corpus/dev.jsonl").read_text().splitlines()]
    if panel == "long":
        p = json.loads((ROOT/"CaramelLab/LongScripts.json").read_text())[0]
        return [("Balanced-4D", "script", p | dict(mode="live", id="wrong-car"), p["voice"], key)
                for key in ("reference","fast")]
    rows = []
    for p in prompts:
        if panel in ("before","after","profile") and p["id"] not in ("dev_003","dev_013"):
            continue
        if panel in ("short","refinement","validation") and p["id"] not in ("dev_003","dev_004","dev_013","dev_016"):
            continue
        kind = "narrate" if p["mode"] == "narration" else "stream"
        for voice in ("female","male"):
            if panel in ("before","after","profile"):
                rows.append(("Balanced-4D",kind,p,voice,"reference"))
            elif panel == "refinement":
                rows.append(("Balanced-4DPlus",kind,p,voice,"reference"))
            elif panel == "validation":
                for model in ("Original","Balanced-4D","Balanced-4DPlus"):
                    for schedule in (SCHEDULES if model=="Balanced-4D" else ["reference"]):
                        rows.append((model,kind,p,voice,schedule))
            else:
                for model in MODELS:
                    for schedule in (SCHEDULES if model=="Balanced-4D" else ["reference"]):
                        rows.append((model,kind,p,voice,schedule))
    random.Random(697).shuffle(rows)
    return rows

def render(args, directory):
    index={m["id"]:m for m in json.loads((ROOT/"Reports/models.json").read_text())}
    if args.panel in ("refinement","validation"):
        extra=json.loads((ROOT/"Reports/refinement.json").read_text())
        index[extra["id"]]=dict(path=extra["path"],sha256=extra["manifest_sha256"])
    cli=args.cli.resolve()
    binary=digest(cli)
    for model,kind,p,voice,schedule in trials(args.panel):
        steps=SCHEDULES[schedule][int(p["mode"]=="narration")]
        package=index[model]
        folder=ROOT/package['path']
        if digest(folder/"manifest.json")!=package["sha256"]:
            raise ValueError("Package mismatch: "+model)
        stem=directory/f"{model}__{p['id']}__{voice}__{schedule}"
        wave,meta=stem.with_suffix('.wav'),stem.with_suffix('.json')
        repeats=3 if args.panel in ("before","after") else 2
        config=dict(model=model,model_hash=package["sha256"],binary_sha256=binary,
            prompt=p,voice=voice,seed=697,schedule=schedule,steps=steps,kind=kind,repeats=repeats,
            profiled=args.panel=="profile",early=True)
        if meta.exists():
            saved=json.loads(meta.read_text())
            if saved["config"]!=config or (not saved.get('failure') and digest(wave)!=saved["wav_sha256"]):
                raise ValueError(f"Stale result {stem}. Use a new --tag.")
            continue
        cmd=[str(cli),str(folder),p["text"],"--early","--steps",str(steps),"--voice",voice,
             "--tone",p["tone"],"--seed","697","--repeat",str(repeats),"--out",str(wave)]
        if kind!="stream": cmd+=["--"+kind]
        if args.panel=="profile": cmd+=["--profile"]
        try:
            proc=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=300,check=True)
            runs=[json.loads(line) for line in proc.stdout.splitlines() if line.startswith('{')]
            if len(runs)!=repeats or not all(r["model"]==model and r["voice"]=="caramel-2-"+voice
                and r["steps"]==steps and r["seed"]==697 and r["audio_s"]>0 and r["early"]
                and r.get("profiled",False)==config["profiled"] and r["run"]==i for i,r in enumerate(runs,1)):
                raise ValueError(f"Inconsistent CLI record {stem}")
            if any(r['audio_s']!=runs[0]['audio_s'] or r['cap_hit']!=runs[0]['cap_hit'] for r in runs):
                raise ValueError(f"Inconsistent seeded output {stem}")
            obj=dict(config=config,runs=runs,wav=str(wave.relative_to(ROOT)),wav_sha256=digest(wave))
            print(stem.name,round(runs[-1]['rtf'],3),round(runs[-1]['ttfa_ms']),flush=True)
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as err:
            obj=dict(config=config, failure=str(err.stderr or err)[-800:])
            print("Failed",stem.name,obj["failure"],flush=True)
        save(meta,obj)

def score(args,directory):
    from score import audio,text_metrics,VERSION
    from scoring.metrics import tokens
    import numpy as np
    import soundfile as sf
    rows,raters=[],[]
    expected={(m,kind,p["id"],voice,sch):p for m,kind,p,voice,sch in trials(args.panel)}
    binaries=set()
    for entry in sorted(directory.glob('*__*.json')):
        raw=json.loads(entry.read_text())
        c=raw["config"]
        p=c["prompt"]
        key=c["model"],c["kind"],p["id"],c["voice"],c["schedule"]
        binaries.add(c["binary_sha256"])
        if (expected.pop(key,None)!=p or len(binaries)!=1 or c["seed"]!=697 or c["profiled"]
            or not c["early"] or c["steps"]!=SCHEDULES[c["schedule"]][int(p["mode"]=="narration")]):
            raise ValueError("Mixed binary, duplicate or unmatched condition: "+str(entry))
        package = ROOT/("Models/Experimental" if c["model"]=="Balanced-4DPlus" else "Models")
        if c["model"] not in ("Original", "Balanced-4DPlus"): package=package/c["model"].split("-")[0]
        if digest(package/c["model"]/"manifest.json")!=c["model_hash"]:raise ValueError("Model changed: "+c["model"])
        row=dict(model=c["model"],schedule=c["schedule"],voice=c["voice"],id=p["id"],mode=p["mode"],
                 text=p["text"],binary=c["binary_sha256"],manifest=c["model_hash"],steps=c["steps"],
                 failure=raw.get("failure"),seed=c["seed"])
        rows.append(row)
        if row["failure"]:
            row.update(text_metrics(p["text"],""))
            continue
        wave=ROOT/raw["wav"]
        if digest(wave)!=raw["wav_sha256"]: raise ValueError("WAV changed: "+str(wave))
        first=raw["runs"][0]
        rating=audio(wave,dict(first,status="ok"),raters,args)
        if rating is None: raise ValueError("Unscored: "+str(wave))
        row.update(rating)
        row.update(text_metrics(p["text"],row["transcript"]))
        row.update(wav=raw["wav"],duration=first["audio_s"],capped=first["cap_hit"],
                   warm_rtf=median(v["rtf"] for v in raw["runs"][1:]),
                   first_pcm_ms=median(v["ttfa_ms"] for v in raw["runs"][1:]),
                   min_preroll_ms=median(v["preroll_ms"] for v in raw["runs"][1:]),
                   peak_mlx_bytes=max(v["peak_mlx_bytes"] for v in raw["runs"]))
        samples,_=sf.read(wave)
        bounds=np.cumsum([s["frames"] for s in first.get("segments",[])])[:-1]
        row["join_jumps"]=[float(abs(samples[i]-samples[i-1])) for i in bounds]
        wanted=tokens(p["text"],False)
        heard=tokens(row['transcript'],False)
        row["filler_counts"]={w:[wanted.count(w),heard.count(w)] for w in ["uh","um","ha","heh"] if w in wanted or w in heard}
        print(entry.stem,row['n_edits'],row.get('utmos'),flush=True)
    if expected or len(rows)!=len(trials(args.panel)): raise ValueError("Incomplete panel")
    refs={(r["id"],r["voice"]):r for r in rows if r["model"]=="Original"}
    for r in rows:
        ref=refs.get((r["id"],r["voice"]))
        if ref and ref.get("embedding") and r.get("embedding"):
            r["speaker_cosine"]=float(np.clip(np.dot(r["embedding"],ref["embedding"]), -1, 1))
    for r in rows:r.pop("embedding",None)
    groups=defaultdict(list)
    for r in rows:groups[(r["model"],r["schedule"],r["mode"])].append(r)
    summary=[]
    for (model,schedule,mode),group in sorted(groups.items()):
        entry=dict(model=model,schedule=schedule,mode=mode,n=len(group),
                   failed=sum(bool(r.get("failure") or r.get("capped")) for r in group),
                   edits=sum(r['n_edits'] for r in group), words=sum(r['n_words'] for r in group),
                   verbatim_edits=sum(r['verbatim_edits'] for r in group),verbatim_words=sum(r['verbatim_words'] for r in group))
        for key in ("warm_rtf","first_pcm_ms","min_preroll_ms","speaker_cosine","utmos"):
            values=[r[key] for r in group if r.get(key) is not None]
            entry[key]=median(values) if len(values)==len(group) else None
        summary.append(entry)
    save(ROOT/"Reports"/f"native-{directory.name}.json",dict(scorer=VERSION,panel=args.panel,summary=summary,records=rows))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel",choices=["before","after","profile","short","long","development","refinement","validation"])
    parser.add_argument("--cli",type=Path,default=ROOT/"Build/bin/CaramelCLI")
    parser.add_argument("--score",action="store_true")
    parser.add_argument("--cached-only",action="store_true")
    parser.add_argument("--threads",type=int,default=3)
    parser.add_argument("--force",action="store_true")
    parser.add_argument("--tag",default="")
    args=parser.parse_args()
    if not args.tag.replace("-","").isalnum() and args.tag:parser.error("Invalid tag")
    directory=OUT/(args.panel+("-"+args.tag if args.tag else ""))
    directory.mkdir(exist_ok=True,parents=True)
    if args.score and args.panel=="profile":parser.error("Diagnostic times cannot be used for ranking.")
    (score if args.score else render)(args,directory)
