"""Run a separate matched two-voice narration check on the packaged Swift CLI."""
import argparse,json,random,subprocess,hashlib,os,time,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
directory=ROOT/'Benchmarks/Mac/native/narration'
directory.mkdir(parents=True,exist_ok=True)
prompt=json.loads((ROOT/'Benchmarks/Corpus/dev.jsonl').read_text().splitlines()[12])
assert prompt['id']=='dev_013' and prompt['mode']=='narration'
def digest(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--models',nargs='+',default=['Original','Balanced-4D','Lite-Adaptive','Balanced-5'])
    p.add_argument('--cli',type=Path,default=ROOT/'Build/bin/CaramelCLI')
    p.add_argument('--score',action='store_true')
    p.add_argument('--cached-only',action='store_true')
    p.add_argument('--threads',type=int,default=3)
    p.add_argument('--force',action='store_true')
    args=p.parse_args()
    catalog={m['id']:m for m in json.loads((ROOT/'Reports/models.json').read_text())}
    binary=digest(args.cli)
    trials=[(m,v) for m in args.models for v in ('female','male')]
    random.Random(697).shuffle(trials)
    if args.score:
        from score import audio,atomic,encode,text_metrics,VERSION
        raters,scored=[],[]
    for mid,voice in trials:
        if (ROOT/'logs/PAUSE-SCORING').exists():sys.exit('Pause requested')
        path=ROOT/catalog[mid]['path']
        modelhash=digest(path/'manifest.json')
        assert modelhash==catalog[mid]['sha256']
        base=directory/(mid+'__'+voice)
        wave,meta=base.with_suffix('.wav'),base.with_suffix('.json')
        if meta.exists():
            data=json.loads(meta.read_text())
            assert (data['model_hash'],data['binary_sha256'],data['text'],data['wav_sha256'])==(modelhash,binary,prompt['text'],digest(wave))
        elif args.score:raise FileNotFoundError(meta)
        else:
            cmd=[str(args.cli),str(path),prompt['text'],'--steps','16','--voice',voice,'--seed','697',
                '--tone',prompt['tone'],'--repeat','2','--out',str(wave)]
            proc=subprocess.run(cmd,check=True,cwd=ROOT,capture_output=True,text=True,timeout=240)
            repeats=[json.loads(row) for row in proc.stdout.splitlines() if row.startswith('{')]
            assert [r['run'] for r in repeats]==[1,2]
            assert all(r['model']==mid and r['steps']==16 and r['voice']=='caramel-2-'+voice and r['audio_s']>0 for r in repeats)
            data=dict(model=mid,model_hash=modelhash,binary_sha256=binary,text=prompt['text'],voice=voice,seed=697,
                wav=str(wave.relative_to(ROOT)),wav_sha256=digest(wave),first=repeats[0],warm=repeats[1])
            tmp=meta.with_suffix('.partial');tmp.write_text(json.dumps(data,allow_nan=False,indent=2));tmp.replace(meta)
        print(mid,voice,'warm',round(data['warm']['ttfa_ms']),round(data['warm']['rtf'],3),'cap',data['warm']['cap_hit'],flush=True)
        if args.score:
            analysis=audio(wave,dict(data['first'],status='ok'),raters,args)
            if not analysis:raise ValueError('No ratings for '+str(wave))
            analysis.pop('embedding',None)
            row=dict(data,id='swift_013',scorer=VERSION,**{k:data['first'][k] for k in ['ttfa_ms','rtf','audio_s','cap_hit']})
            row.update(analysis)
            row.update(text_metrics(data['text'],analysis['transcript']))
            scored.append(row)
    if args.score:atomic(ROOT/'Reports/native-narration.json',encode(scored)+'\n')
if __name__=='__main__':main()
