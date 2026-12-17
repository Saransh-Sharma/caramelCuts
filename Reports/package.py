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
def published_entries(files):
    """Read committed bytes for files rewritten by a running local study."""
    if not (root / '.git').exists():
        return {key:root/key for key in files}
    def paths(*args):
        return set(subprocess.check_output(['git',*args],cwd=root).decode().split('\0'))
    tracked=paths('ls-tree','-r','--name-only','-z','HEAD')
    entries={}
    for key in files:
        if key not in tracked:
            continue
        if key.endswith(('.csv','.md','.json','.html')):
            entries[key]=subprocess.check_output(['git','show','HEAD:'+key],cwd=root)
        else:
            entries[key]=root/key
    return entries

def pack_audio(source_root=root, curated=False):
    from bench_page import checked_bytes, media_path, render_dashboard
    from build import curated_snapshot, full_snapshot
    data=curated_snapshot() if curated else full_snapshot(source_root)
    files=['LICENSE','NOTICE','README.md','Reports/Rankings.md','Reports/rankings.json','Reports/comparison.csv',
           'Reports/native.csv','Reports/native-narration.csv','Reports/devices.csv','Reports/Upgrade.html',
           'Reports/Quality-Performance.md','Reports/models.json','Reports/refinement.json',
           'Reports/Audio/Original-stream.wav','Reports/Audio/Original-default.wav',
           'Reports/upstream.json','Reports/vocoders.json','Brand/catalog.json']
    required=set(files)
    for pattern in ('Brand/Fonts/*.txt','Brand/Headers/*.svg','Brand/Covers/*.svg','Brand/Samples/*',
                    'Reports/Models/*.md','Reports/Manifests/*.json','Reports/native-*.json'):
        files.extend(p.relative_to(root).as_posix() for p in root.glob(pattern) if not p.name.startswith('.'))
    entries=published_entries(files)
    if not required <= entries.keys():
        raise ValueError('Missing published study exports')
    for take in data['samples']:
        relative=take['media']
        path=media_path(root if curated else source_root, relative)
        if relative in entries:
            raise ValueError('Duplicate recording '+relative)
        checked_bytes(path,take['media_sha256'])
        entries[relative]=path
    entries['Reports/index.html']=render_dashboard(data,portable=True)
    entries['Read me.txt']=(
        'The Listening Bench · Bits & Breath\n\n'
        'Extract the entire folder. Open Reports/index.html in a web browser. Start at low volume.\n'
        f"{len(data['samples'])} dashboard recordings accompany this frozen study. The two upstream references are separate.\n"
        'For blind listening, open Reports/Upgrade.html. Its 81 pairs use 58 embedded clips.\n'
        'The numbers describe the published study, including partial panels. No weights are included.\n')
    archive='Caramel-Listening'+('-curated' if curated else '')
    save(archive,{f'Caramel-Listening/{k}':v for k,v in entries.items()},ZIP_DEFLATED)

def pack_sources():
    # Include only versioned project inputs. Ignored local models, user recordings,
    # worktrees, provisioning profiles and build artifacts never belong here.
    names=subprocess.check_output(['git','ls-tree','-r','--name-only','-z','HEAD'],cwd=root).decode().split('\0')
    entries={}
    for k in names:
        if not k or k.startswith(('Benchmarks/Mac/', 'Benchmarks/iPhone/', 'Benchmarks/iPad/')):continue
        if k.startswith(('Calibration/','Benchmarks/','CaramelKit/','CaramelLab/','Conversion/','Tests/',
                         'Brand/','Reports/','.github/','Docs/')) or '/' not in k:
            p=root/k
            if not p.is_file() or p.is_symlink() or p.stat().st_size >= 32_000_000:
                raise ValueError('Unexpected source entry '+k)
            if p.suffix in {'.p12','.pem','.mobileprovision','.key','.safetensors'} and p.name!='CaramelTables.safetensors':
                raise ValueError('Private file or runtime weights in sources')
            entries['Caramel-Mobile/'+k]=p
    for item in ['CaramelKit/Sources/CaramelKit/Resources/CaramelTables.safetensors','Brand/catalog.json',
                 'Brand/Fonts/OFL-geist.txt','Reports/bench_page.py','Reports/Snapshots/dashboard.json',
                 'CaramelLab/App/Assets.xcassets/AppIcon.appiconset/Contents.json']:
        if 'Caramel-Mobile/'+item not in entries:raise ValueError('Missing '+item)
    dist.mkdir(parents=True,exist_ok=True)
    target=dist/'Caramel-Mobile-source.zip'
    temporary=target.with_suffix('.partial')
    subprocess.run(['git','archive','--format=zip','--prefix=Caramel-Mobile/',
                    '-o',str(temporary),'HEAD','--',*[p.relative_to(root).as_posix() for p in entries.values()]],
                   cwd=root,check=True)
    with ZipFile(temporary) as z:
        if z.testzip() or {i.filename for i in z.infolist() if not i.is_dir()} != entries.keys():
            raise ValueError('Unexpected source archive contents')
    temporary.replace(target)
    with target.open('rb') as stream:
        digest=sha(stream)
    target.with_suffix('.zip.sha256').write_text(f'{digest}  {target.name}\n')
    print(target.name,len(entries),'files',target.stat().st_size,'bytes',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model',action='append',default=[])
    p.add_argument('--listening',action='store_true')
    p.add_argument('--source',action='store_true')
    p.add_argument('--source-root',type=Path,default=root,help='Root of the original 407 WAVs for a full listening archive')
    p.add_argument('--curated',action='store_true',help='Create a separate 103-take listening archive from a fresh clone')
    args=p.parse_args()
    for m in args.model:export_model(m)
    if args.listening:pack_audio(args.source_root.resolve())
    if args.curated:pack_audio(curated=True)
    if args.source:pack_sources()
