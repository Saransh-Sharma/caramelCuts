"""Regenerate the local, network-free listening and measurement report."""
import argparse,json,csv,datetime,statistics
if __package__:
    from .bench_page import checked_bytes, media_path, render_dashboard, snapshot, write_text
    from .rank import pct95,positive,snake,TARGETS
else:
    from bench_page import checked_bytes, media_path, render_dashboard, snapshot, write_text
    from rank import pct95,positive,snake,TARGETS
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
def read(p,fallback=None):
    return json.loads(p.read_text()) if p.is_file() else fallback
def write_csv(path,rows):
    cols=list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(rows)
def native_summary():
    groups={}
    for p in (ROOT/'Benchmarks/Mac/native').glob('*.jsonl'):
        records=[json.loads(l) for l in p.read_text().splitlines() if l]
        for r in records:
            if r['run']>1:
                groups.setdefault(r['model'],[]).append(r)
    return {k:dict(n=len(v),ms=statistics.median(r['ttfa_ms'] for r in v),rtf=statistics.median(r['rtf'] for r in v),
                   mlx=max(r['peak_mlx_bytes'] for r in v),caps=sum(r['cap_hit'] for r in v)) for k,v in groups.items()}
def device_summary(info):
    out={k:info.get(k) for k in ('model','status','suite','device','build','protocol_version','schedule','profiled','playback','peak_bytes','load_ms','system','soak_seconds')}
    obs=info.get('observations',[])
    measured=[o for o in obs if o.get('phase') in ('warm','soak')]
    out['count']=len(measured)
    metrics=[(o.get('metrics') or {}) for o in measured]
    out['failures']=sum(bool(o.get('failure')) for o in obs)
    out['underruns']=sum(m.get('underruns',0) for m in metrics) if metrics and all('underruns' in m for m in metrics) else None
    out['caps']=sum(bool(m.get('cap_hit')) for m in metrics) if metrics and all('cap_hit' in m for m in metrics) else None
    for mode in ['live','narration']:
        g=[(o.get('metrics') or {}) for o in measured if o.get('mode')==mode]
        rtfs=[m['rtf'] for m in g if positive(m.get('rtf'))]
        out[mode+'_rtf']=statistics.median(rtfs) if rtfs else None
        if mode=='live':
            audible=[m['estimated_audible_ms'] for m in g if positive(m.get('estimated_audible_ms'))]
            out['onset_p50_ms']=statistics.median(audible) if audible and len(audible)==len(g) else None
            out['onset_p95_ms']=pct95(audible) if len(audible)>=20 and len(audible)==len(g) else None
    return out

def live_dashboard():
    packages=read(HERE/'models.json',[])
    data=dict(version=1,snapshot='Live study',models=packages,runs={},samples=[],native=native_summary(),vocoders=read(HERE/'vocoders.json',[]),
              timestamp=datetime.datetime.now().astimezone().strftime('%d %b %Y · %H:%M %Z'),devices={})
    rows=[]
    for device in ['iPhone','iPad']:
        results=[]
        for p in (ROOT/'Benchmarks'/device).rglob('report.json'):
            info=snake(read(p,{}))
            if info.get('device')==TARGETS[device]:
                results.append(device_summary(info))
        data['devices'][device]=results
    device_rows=[r for group in data['devices'].values() for r in group]
    if device_rows:write_csv(HERE/'devices.csv',device_rows)
    for split in ['pilot','dev','evaluation','confirmation','fast','enhanced','stress']:
        folder=ROOT/'Benchmarks/Mac'/split
        summary=read(folder/'summary.json',{})
        if not summary:continue
        data['runs'][split]={}
        for m in packages:
            mid=m['id']
            if mid not in summary:continue
            data['runs'][split][mid]={}
            for k,v in summary[mid].items():
                if k not in ('all','live','narration','male','female','coverage'):continue
                data['runs'][split][mid][k]=v
                if k!='coverage':
                    rows.append(dict(split=split,model=mid,group=k,bytes=m['bytes'],**v))
        if split in ('pilot','evaluation'):
            for line in (folder/'scores.jsonl').read_text().splitlines():
                s=json.loads(line)
                if split=='evaluation' and s['id'] not in ('evaluation_006','evaluation_022','evaluation_063','evaluation_086'):
                    continue
                data['samples'].append({k:s.get(k) for k in ('model','id','voice','seed','text','transcript','wav','rtf','ttfa_ms','audio_s','cap_hit','lufs','model_hash','wav_sha256','tone','steps','status','scorer','safety_cutoff')})
    swift=read(HERE/'native-speech.json',[])
    data['samples']+=swift
    narrative=read(HERE/'native-narration.json',[])
    data['samples']+=narrative
    if narrative:
        write_csv(HERE/'native-narration.csv',[dict(model=r['model'],voice=r['voice'],warm_first_pcm_ms=r['warm']['ttfa_ms'],
            warm_rtf=r['warm']['rtf'],warm_peak_mlx_bytes=r['warm']['peak_mlx_bytes'],warm_cap_hit=r['warm']['cap_hit'],
            first_run_words=r['n_words'],first_run_edits=r['n_edits'],first_run_utmos=r['utmos'],first_run_cap_hit=r['cap_hit']) for r in narrative])
    data['native']={k:data['native'][k] for k in [m['id'] for m in sorted(packages,key=lambda m:(m['id']!='Original',m['bytes']))] if k in data['native']}
    by_id={m['model']:m for m in swift}
    native_rows=[]
    for k,s in data['native'].items():
        clip=by_id.get(k,{})
        native_rows.append(dict(model=k,warm_runs=s['n'],median_first_pcm_ms=s['ms'],median_rtf=s['rtf'],
            peak_mlx_bytes=s['mlx'],warm_cap_hits=s['caps'],first_run_words=clip.get('n_words'),
            first_run_edits=clip.get('n_edits'),first_run_utmos=clip.get('utmos'),first_run_cap_hit=clip.get('cap_hit')))
    write_csv(HERE/'native.csv',native_rows)
    write_csv(HERE/'comparison.csv',rows)
    # Preserve scientific exports above, even when only some clips are playable.
    known = {r['wav_sha256']: r['bars'] for r in snapshot('dashboard')['samples']}
    for row in data['samples']:
        if not row.get('wav'):
            continue
        row.update(media=row['wav'], media_sha256=row['wav_sha256'])
        if row['wav_sha256'] in known:
            row['bars'] = known[row['wav_sha256']]
        else:
            row['bars'] = waveform(media_path(ROOT, row['wav']), row['wav_sha256'])
    return data


def waveform(path, expected):
    """Real mono peaks over the whole recording. Never synthesize or rate audio."""
    import io
    import numpy as np
    import soundfile as sf
    samples, rate = sf.read(io.BytesIO(checked_bytes(path, expected)), dtype='float32')
    if rate != 48000 or samples.ndim != 1 or not np.isfinite(samples).all() or len(samples) < 128:
        raise ValueError(f'Unexpected audio in {path}')
    peaks = np.abs(samples[:len(samples)//128*128]).reshape(128,-1).max(axis=1)
    return np.rint(100*np.sqrt(peaks/max(float(peaks.max()),1.e-9))).astype(int).tolist()


def _frozen(source_root, full):
    data = snapshot('dashboard')
    expected = {m['id']: m['sha256'] for m in data['models']}
    playable = []
    for row in data['samples']:
        if full:
            row.update(media=row['wav'], media_sha256=row['wav_sha256'])
        elif not row.get('media'):
            continue
        if row['model_hash'] != expected[row['model']]:
            raise ValueError(f"Mismatched model for {row['id']}")
        checked_bytes(media_path(source_root, row['media']), row['media_sha256'])
        playable.append(row)
    if len(playable) != (407 if full else 103):
        raise ValueError('Incomplete Build 5 listening collection')
    data.update(samples=playable, edition='full' if full else 'curated')
    return data


def full_snapshot(source_root=ROOT):
    """All 407 original WAVs, verified against the same frozen measurement rows."""
    return _frozen(source_root, True)


def curated_snapshot():
    """The 103 redistributable pilot and Swift examples, available in a clean clone."""
    return _frozen(ROOT, False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode', choices=['auto','snapshot','full','live'], default='auto',
                   help='Use the published snapshot outside an active local study.')
    p.add_argument('--source-root', type=Path, default=ROOT, help='Original WAV root for --mode full')
    p.add_argument('--output', type=Path, default=HERE/'index.html')
    args = p.parse_args()
    mode = args.mode
    if mode == 'auto':
        mode = 'live' if (ROOT/'Benchmarks/Mac/pilot/summary.json').is_file() else 'snapshot'
    if mode == 'full':
        data = full_snapshot(args.source_root)
    elif mode == 'snapshot':
        data = curated_snapshot()
    else:
        data = live_dashboard()
    write_text(args.output, render_dashboard(data, portable=mode!='live'))
    print(f"{args.output.name} · {mode} · {len(data['models'])} packages · {len(data['samples'])} takes")


if __name__=='__main__':
    main()
