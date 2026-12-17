"""Run the packaged macOS app with a temporary library and muted audio output."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import plistlib
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/"Build/CaramelLab.app/Contents"
EXE=APP/"MacOS/CaramelLab"
MODEL=ROOT/"Models/Balanced/Balanced-4D"
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run(library,build,kind):
    narration=kind.startswith("narration-")
    preview=narration or kind in ("buffered","adaptive","raw","long")
    job="test-"+kind
    env=dict(os.environ,CARAMEL_MODEL=MODEL.name,CARAMEL_LAB_HOME=str(library),CARAMEL_EXIT="1",
             CARAMEL_JOB=job,CARAMEL_MODEL_PATH=str(MODEL),CARAMEL_SUITE="quick" if preview else kind,
             CARAMEL_SCHEDULE="reference",CARAMEL_PREVIEW="1" if preview else "0",
             CARAMEL_PREVIEW_ONLY="1" if preview else "0",CARAMEL_PLAYBACK="adaptive" if kind=="long" or narration else kind,
             CARAMEL_PREVIEW_SCRIPT=kind if narration or kind=="long" else "coffee")
    subprocess.run([str(EXE)],cwd=ROOT,env=env,timeout=200,check=True)
    folder=library/"Benchmarks"/job
    done=json.loads((folder/"finished.json").read_text())
    if done["job"]!=job or done["status"]!="complete":
        raise RuntimeError(done)
    if preview:
        assert done["build"]==build and done["model_hash"]==digest(MODEL/"manifest.json")
        metrics=json.loads((folder/"preview.json").read_text())
        assert metrics["playback_mode"]==env["CARAMEL_PLAYBACK"]
        assert metrics["clipped_fraction"]==0 and metrics["underruns"]==0 and not metrics["cap_hit"]
        assert metrics["estimated_audible_ms"]>0 and metrics["playback_end_ms"]>metrics["estimated_audible_ms"]
        assert sum(metrics["chunk_frames"])==round(metrics["audio_seconds"]*48000)
        assert len(metrics["chunk_frames"])==len(metrics["chunk_ready_ms"])==metrics["chunks"]
        assert metrics["chunk_frames"][0]==7680 and metrics["startup_buffer_ms"]>0
        if kind=="buffered": assert metrics["first_render_ms"]>=metrics["generation_ms"]
        wav=library/"Audio"/(MODEL.name+"-Script-"+job+".wav")
        import soundfile as sf
        import numpy as np
        x,sr=sf.read(wav,dtype="float32")
        assert sr==48000 and x.ndim==1 and np.isfinite(x).all() and len(x)==sum(metrics["chunk_frames"])
        assert .001<np.max(abs(x))<1
        if narration:
            assert done["title"]=="evaluation_061" and done["steps"]=="16" and done["seed"]=="697"
            assert done["voice"]=="caramel-2-"+kind.split("-")[1] and done["script"]==kind
        return dict(title=done["title"],voice=done["voice"],seed=int(done["seed"]),steps=int(done["steps"]),beats=int(done["beats"]),pcm_sha256=hashlib.sha256(x.tobytes()).hexdigest(),metrics=metrics)
    report=json.loads((folder/"report.json").read_text())
    assert report["build"]==build and report["protocol_version"]==2 and report["suite"]==kind
    assert report["manifest_sha256"]==digest(MODEL/"manifest.json")
    assert report["playback"]=="raw" and report["schedule"]=="reference"
    assert report["profiled"]==(kind=="profile") and report["fresh_process"] and report["early_first_chunk"]
    assert report["cancellation"]["render_stop_ms"]>0
    rows=report["observations"]
    assert len(rows)==7 and all(not r.get("failure") for r in rows)
    assert [r["phase"] for r in rows]==["first","warmup","warmup"]+["profile" if kind=="profile" else "warm"]*4
    for r in rows:
        m=r["metrics"]
        assert m["estimated_audible_ms"]>0 and m["playback_mode"]=="raw"
        assert abs(m["estimated_audible_ms"]-m["speech_onset_ms"]-m["output_latency_ms"]-m["audio_setup_ms"])<1
        assert ("stage_profile" in m)==(kind=="profile")
        if kind=="profile": assert m["stage_profile"]["flow_ms"]>0
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--long",action="store_true",help="Also play the muted Wrong car script through Adaptive")
    p.add_argument("--profile",action="store_true",help="Include a separately instrumented benchmark")
    p.add_argument("--output",type=Path,help="Save measurements here (defaults to .cache/player-<build>.json)")
    p.add_argument("--baseline",type=Path,help="Require exact PCM agreement with a saved player run")
    args=p.parse_args()
    version=plistlib.loads((APP/"Info.plist").read_bytes())["CFBundleVersion"]
    checks=["buffered","adaptive","raw","quick","narration-female","narration-male"]+(["long"] if args.long else [])+(["profile"] if args.profile else [])
    data=dict(build=version,executable=digest(EXE),model=MODEL.name,manifest=digest(MODEL/"manifest.json"),checks={})
    (ROOT/".cache").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/".cache") as folder:
        for kind in checks:
            row=run(Path(folder),version,kind)
            data["checks"][kind]=row
            print(kind, "PASS", row.get("metrics",{}).get("estimated_audible_ms"),flush=True)
        assert len({data["checks"][k]["pcm_sha256"] for k in checks[:3]})==1
        for name in ["narration-female","narration-male"]:
            adaptive=data["checks"][name]
            raw,=[t for t in data["checks"]["quick"]["observations"] if t["phase"]=="warm"
                  and t["prompt"]==adaptive["title"] and t["voice"]==adaptive["voice"] and t["seed"]==adaptive["seed"]]
            assert raw["metrics"]["chunk_frames"]==adaptive["metrics"]["chunk_frames"]
        assert not list(Path(folder).rglob(".take-*.wav"))
    if args.baseline:
        baseline=json.loads(args.baseline.read_text())
        assert data["manifest"]==baseline["manifest"]
        for name,row in data["checks"].items():
            if "pcm_sha256" in row:
                assert row["pcm_sha256"]==baseline["checks"][name]["pcm_sha256"], name
        print("All rendered preview samples match build",baseline["build"])
    path=args.output or ROOT/".cache"/f"player-{version}.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":
    main()
