"""Make local Finder-compatible archives, with no upload, signing keys or personal data."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED,ZIP_STORED
import argparse,json,hashlib,subprocess,os
root=Path(__file__).resolve().parents[1]
dist=root/'Build/Transfer'
def sha(stream):
    return hashlib.file_digest(stream,'sha256').hexdigest()
def save(name,entries,method):
    dist.mkdir(parents=True,exist_ok=True)
    final=dist/(name+'.zip')
    tmp=final.with_suffix('.partial')
    with ZipFile(tmp,'w',compression=method) as z:
        for rel,data in sorted(entries.items()):
            if isinstance(data,Path):z.write(data,rel)
            else:z.writestr(rel,data)
    with ZipFile(tmp) as z:
        assert not z.testzip()
        assert set(z.namelist())==set(entries)
        for rel,data in entries.items():
            if isinstance(data,Path) and data.suffix=='.safetensors':
                with data.open('rb') as direct,z.open(rel) as packed:
                    assert sha(direct)==sha(packed)
    tmp.replace(final)
    with final.open('rb') as f:digest=sha(f)
    final.with_suffix('.zip.sha256').write_text(f'{digest}  {final.name}\n')
    print(final.name,len(entries),'files',final.stat().st_size,'bytes',flush=True)
def export_model(mid):
    if mid == "Balanced-4DPlus":
        item=json.loads((root/"Reports/refinement.json").read_text())
        assert item["id"]==mid and item["path"]=="Models/Experimental/"+mid
        info=dict(path=item["path"],sha256=item["manifest_sha256"])
    else:
        info=next(m for m in json.loads((root/'Reports/models.json').read_text()) if m['id']==mid)
    path=root/info['path']
    with (path/'manifest.json').open('rb') as f:assert sha(f)==info['sha256']
    manifest=json.loads((path/'manifest.json').read_text())
    entries={mid+'/'+entry:path/entry for entry in [*manifest['sha256'],'manifest.json']}
    for key,value in manifest['sha256'].items():
        with (path/key).open('rb') as f:assert sha(f)==value
    save(mid,entries,ZIP_STORED)
def pack_audio():
    files=['LICENSE','NOTICE','Reports/Rankings.md','Reports/rankings.json','Reports/comparison.csv',
        'Reports/native.csv','Reports/native-speech.json','Reports/native-parity.json','Reports/upstream.json',
        'Reports/vocoders.json','Reports/models.json','AudioComparisons/Original-stream.wav','AudioComparisons/Original-default.wav']
    for k in ['Reports/native-narration.csv','Reports/native-narration.json','Reports/devices.csv']:
        if (root/k).exists():files.append(k)
    upgrade=(root/'Reports/Upgrade.html').is_file()
    if upgrade:
        files.append('Reports/Upgrade.html')
    local=root/'Reports/index.html'
    html=local.read_text()
    data=json.loads(html.split('const D=',1)[1].split(';\nconst el=',1)[0])
    files.extend(r['wav'] for r in data['samples'] if r['wav'])
    assert len(set(files))==len(files) and sum(r['id'] in ['dev_001','dev_013','swift_001'] for r in data['samples'])==95
    html=html.replace('<a href="../Models/">Browse local models ↗</a>','')
    entries={k:root/k for k in files}
    entries['Reports/index.html']=html
    entries['Read me.txt']=('Extract the whole folder, then open Reports/index.html in a browser.\n'
        'Hear 76 Mac pilot clips, Mac Swift clips and sample pairs from the ongoing evaluation. Use the menu to switch between them.\n'
        'Two separate reference recordings are in AudioComparisons. Start at low volume.\n'
        'Figures in this copy are a snapshot. It contains no model weights.\n')
    if upgrade:
        entries['Read me.txt'] += 'Open Reports/Upgrade.html for the separate native development checks and blind listening comparisons.\n'
    save('Caramel-Listening',{f'Caramel-Listening/{k}':v for k,v in entries.items()},ZIP_DEFLATED)
def pack_sources():
    names=subprocess.check_output(['git','ls-files','-z','--cached','--others','--exclude-standard'],cwd=root).decode().split('\0')
    entries={}
    for k in names:
        if not k or k.startswith(("Benchmarks/Mac/", "Benchmarks/iPhone/", "Benchmarks/iPad/")):continue
        if k.startswith('Reports/') and not (k.endswith('.py') or k.startswith('Reports/Manifests/') or
                k in ('Reports/template.html','Reports/LongScripts.md','Reports/Quality-Performance.md',
                      'Reports/startup-replay.md','Reports/models.json','Reports/refinement.json')):continue
        if k.startswith(('Calibration/','Benchmarks/','CaramelKit/','CaramelLab/','Conversion/','Tests/')) or '/' not in k or k.startswith('Reports/'):
            p=root/k
            assert p.is_file() and not p.is_symlink() and p.stat().st_size < 8_000_000, k
            entries['Caramel-Mobile/'+k]=p
    assert 'Caramel-Mobile/CaramelKit/Sources/CaramelKit/Resources/CaramelTables.safetensors' in entries
    save('Caramel-Mobile-source',entries,ZIP_DEFLATED)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model',action='append',default=[])
    p.add_argument('--listening',action='store_true')
    p.add_argument('--source',action='store_true')
    args=p.parse_args()
    for m in args.model:export_model(m)
    if args.listening:pack_audio()
    if args.source:pack_sources()
