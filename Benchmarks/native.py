"""Time one fresh Swift Release process per model. No speaker playback."""
from pathlib import Path
import argparse,subprocess,sys,json,hashlib,math,os,random,time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Conversion'))
from convert import ALL,path_for,sha
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--models',nargs='+',default=ALL)
p.add_argument('--repeats',type=int,default=3)
p.add_argument('--cli',type=Path,default=ROOT/'CaramelKit/.xcode/Build/Products/Release/CaramelCLI')
args=p.parse_args()
assert args.repeats>=2
dest=ROOT/'Benchmarks/Mac/native';dest.mkdir(parents=True,exist_ok=True)
prompt=json.loads((ROOT/'Benchmarks/Corpus/dev.jsonl').read_text().splitlines()[0])
order=args.models.copy();random.Random(697).shuffle(order)
failed=[]
binary_hash=sha(args.cli)
for mid in order:
    if (ROOT/'logs/PAUSE').exists():break
    model=path_for(mid)
    digest=sha(model/'manifest.json')
    result=dest/(mid+'.jsonl')
    if result.exists():
        prev=[json.loads(s) for s in result.read_text().splitlines()]
        if len(prev)==args.repeats and all(x.get('model_hash')==digest and x.get('binary_sha256')==binary_hash for x in prev):
            continue
    tmp=result.with_suffix('.part')
    try:
        t=time.time()
        proc=subprocess.run([str(args.cli.resolve()),str(model),prompt['text'],'--voice','female','--tone','normal','--seed','697','--steps','7','--repeat',str(args.repeats),'--out',str(dest/(mid+'.wav'))],cwd=ROOT,timeout=180,capture_output=True,text=True)
        if proc.returncode:raise RuntimeError((proc.returncode,proc.stderr[-1000:]))
        rows=[json.loads(s) for s in proc.stdout.splitlines() if s.startswith('{')]
        assert len(rows)==args.repeats and all(r['model']==mid and r['audio_s']>0 and math.isfinite(r['rtf']) for r in rows)
        for r in rows:r.update(model_hash=digest,binary_sha256=binary_hash,id=prompt['id'],started=t)
        tmp.write_text(''.join(json.dumps(r)+'\n' for r in rows));tmp.replace(result)
        print(mid,'warm ms',round(rows[-1]['ttfa_ms'],1),'rtf',round(rows[-1]['rtf'],3),'cap',rows[-1]['cap_hit'],flush=True)
    except Exception as ex:
        failed.append((mid,str(ex)))
        print('Failed',mid,ex,flush=True)
if failed:
    (dest/'errors.json').write_text(json.dumps(failed,indent=2))
    sys.exit(1)
