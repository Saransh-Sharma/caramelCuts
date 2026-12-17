"""Regenerate the local, network-free listening and measurement report."""
import sys,json,csv,datetime,statistics,os
if __package__:
    from .rank import pct95,positive,snake,TARGETS
else:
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

def main():
    packages=read(HERE/'models.json',[])
    data=dict(models=packages,runs={},samples=[],native=native_summary(),vocoders=read(HERE/'vocoders.json',[]),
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
                data['samples'].append({k:s.get(k) for k in ('model','id','voice','seed','text','transcript','wav','rtf','ttfa_ms','audio_s','cap_hit','lufs')})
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
    html=(HERE/'template.html').read_text().replace('/*DATA*/',json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('</','<\\/'))
    tmp=HERE/f'index-{os.getpid()}.partial';tmp.write_text(html);tmp.replace(HERE/'index.html')
    print('Report:',len(packages),'packages,',len(rows),'summary rows')
if __name__=='__main__':main()
