"""Process-isolated, resumable Mac benchmark. The original uses the same decoder.
Examples: python Benchmarks/run.py pilot; python Benchmarks/run.py evaluation
"""
from pathlib import Path
import argparse,subprocess,os,sys,json,resource,time,platform,hashlib,traceback
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Conversion'))
def args():
    p=argparse.ArgumentParser()
    p.add_argument('split',choices=['pilot','dev','evaluation','stress','confirmation','fast','enhanced'])
    p.add_argument('--models',nargs='+');p.add_argument('--worker');p.add_argument('--ids',nargs='+')
    p.add_argument('--seeds',type=int,nargs='+');p.add_argument('--voices',nargs='+',choices=['female','male'])
    p.add_argument('--limit',type=int);p.add_argument('--redo-failed',action='store_true')
    return p.parse_args()
def jobs(a):
    name='dev' if a.split in ['pilot','fast','enhanced'] else a.split
    rows=[json.loads(line) for line in (ROOT/f'Benchmarks/Corpus/{name}.jsonl').read_text().splitlines()]
    if a.ids:rows=[r for r in rows if r['id'] in a.ids]
    elif a.split=='pilot': rows=[r for r in rows if r['id'] in ('dev_001','dev_013')]
    elif a.split in ('fast','enhanced'): rows=rows[:12]
    seeds=a.seeds or ([697,2026] if name in ['evaluation','confirmation'] else [697])
    for seed in seeds:
        for r in rows[:a.limit]:
            for voice in (a.voices or ['female','male']):
                yield dict(**r,voice=voice,seed=seed)
def save(p,data):
    tmp=p.with_suffix('.partial');tmp.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n');tmp.replace(p)
def one(a):
    from runtime import Engine, mx, sf, path_for, sha
    mid=a.worker
    dest=ROOT/'Benchmarks/Mac'/a.split/mid;dest.mkdir(exist_ok=True,parents=True)
    manifest_sha=sha(path_for(mid)/'manifest.json')
    work=[]
    for r in jobs(a):
        base=dest/f"{r['id']}__{r['voice']}__{r['seed']}"
        p=base.with_suffix('.json')
        if p.exists():
            prev=json.loads(p.read_text())
            if prev.get('model_hash')!=manifest_sha or prev.get('text')!=r['text']:raise RuntimeError('Stale benchmark: '+str(p))
            if prev['status']=='ok' and base.with_suffix('.wav').exists():continue
            if prev['status']=='failed' and not a.redo_failed:continue
        work.append((base,r))
    if not work:return
    t=time.perf_counter()
    engine=Engine(mid)
    load_ms=(time.perf_counter()-t)*1000
    for i in range(2):
        engine.synth('Do we have time?',seed=17+i,max_s=2.56,steps=7 if i==0 else 16)
    print(mid,'ready',round(load_ms),'ms',len(work),'items',flush=True)
    for base,r in work:
        steps={'fast':5,'enhanced':10}.get(a.split,7 if r['mode']=='live' else 16)
        stats=dict(**r,model=mid,model_hash=manifest_sha,split=a.split,steps=steps,mlx=mx.__version__,
            system=platform.platform(),hardware=subprocess.check_output(['sysctl','-n','hw.model'],text=True).strip(),
            runtime='MLX Python / matrix vocoder',load_ms=load_ms)
        try:
            mx.reset_peak_memory()
            wav,res=engine.synth(r['text'],r['voice'],r['seed'],steps,r['tone'],
                max_s=max(5,len(r['text'].split())*.8+3) if a.split=='pilot' else max(10,len(r['text'].split())*.9+5),
                record_latents=(a.split=='pilot' and mid=='Original'))
            if mid=='Original' and a.split=='pilot':
                mx.save_safetensors(str(ROOT/'Calibration'/f'{base.name}.safetensors'),{'latents':engine.latents})
            stats.update(res,status='ok',process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            tmp=base.with_suffix('.wav.part');sf.write(tmp,wav,48000,subtype='PCM_24',format='WAV')
            tmp.replace(base.with_suffix('.wav'))
            print(mid,base.name,round(res['ttfa_ms']),round(res['rtf'],3),res['audio_s'],'CAP' if res['cap_hit'] else '',flush=True)
        except Exception as exc:
            traceback.print_exc()
            stats.update(status='failed',error=str(exc),cap_hit=False,audio_s=0,wall_s=0,rtf=None,ttfa_ms=None)
        save(base.with_suffix('.json'),stats)
        if (ROOT/'logs/PAUSE').exists():return
        if __import__('shutil').disk_usage(ROOT).free<20*10**9:raise OSError('Below 20 GB free')
def main():
    a=args()
    if a.worker:return one(a)
    from convert import ALL,path_for
    failed=[]
    for m in a.models or ALL:
        if (ROOT/'logs/PAUSE').exists():break
        if not (path_for(m)/'manifest.json').exists(): print('Pending export',m,flush=True);continue
        r=subprocess.run([sys.executable,'-u',__file__,*sys.argv[1:],'--worker',m])
        if r.returncode:failed.append((m,r.returncode))
    if failed:raise SystemExit(str(failed))
if __name__=='__main__':main()
