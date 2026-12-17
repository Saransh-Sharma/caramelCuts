"""Publish readable model cards without changing the measured model directories."""
from pathlib import Path
import argparse, hashlib, json
root=Path(__file__).resolve().parents[1]
output=root/'Reports/Models'
output.mkdir(exist_ok=True)
def fmt(d,k,n=2):
    if d.get(k) is None:return '—'
    return ('%.'+str(n)+'f')%d[k]
def publish_manifest(name, folder, expected):
    source=folder/'manifest.json'
    if not source.exists():
        source=root/'Reports/Manifests'/(name+'.json')
    data=source.read_bytes()
    if hashlib.sha256(data).hexdigest()!=expected:
        raise ValueError('Manifest mismatch for '+name)
    destination=root/'Reports/Manifests'
    destination.mkdir(exist_ok=True)
    target=destination/(name+'.json')
    if target != source:
        target.write_bytes(data)
    return json.loads(data)

def info(m):
    name=m['id'];folder=root/m['path'];meta=publish_manifest(name,folder,m['sha256'])
    edition=editions.get(name)
    if not edition or (edition['sha256'],edition['bytes'])!=(m['sha256'],m['bytes']):
        raise ValueError('Uncatalogued package or changed manifest for '+name)
    lines=[]
    if edition['cover']:
        lines+=[f"![{edition['name']}](../../Brand/Covers/{edition['cover']})", ""]
    lines+=[f"# {edition['name']}", "", "[Caramel Cuts](README.md) · [Bits & Breath](../../README.md) · [The Listening Bench](../Rankings.md)", "",
          f"**{edition['evidence']}** · Package ID `{name}`", "", f'Local folder `{m["path"]}` · {m["bytes"]/1e6:.3f} MB · {m["bytes"]:,} bytes','',
          'Cloudy Caramel-2, English, two voice profiles and six tones. Output is mono PCM at 48 kHz. Supports single-take streaming and narration through CaramelKit on Apple silicon.','',
          '## Measurements','','| Mac panel | Attempts | WER % | UTMOS | Voice cosine | Stops at limit | Live RTF | Narration RTF |','|---|---:|---:|---:|---:|---:|---:|---:|']
    flag=False
    for split,d in results.items():
        group=d.get(name,{})
        if not group: continue
        all_=group['all']
        flag=flag or all_['cap_hits']>0
        lines.append(f"| {split} | {all_['n']} | {fmt(all_,'wer_pct')} | {fmt(all_,'utmos')} | {fmt(all_,'paired_cosine',3)} | {all_['cap_hits']} | {fmt(group.get('live',{}),'p50_rtf',3)} | {fmt(group.get('narration',{}),'p50_rtf',3)} |")
    lines+=['','The pilot covers only two prompts with one seed across both voices. UTMOS is a prediction. Mac timings do not establish mobile suitability. See [the full comparison](../index.html) and [eligibility checks](../Rankings.md).','']
    if name == 'Balanced-4DPlus':
        lines=lines[:lines.index('## Measurements')]+['## Separate experiment','',
            'Core 4D Plus is outside the frozen 19-package study. It retains the Core 4D decoder, uses selected Studio 8 projections and has just 184,959 bytes to spare under 1 GB. See the [development checks](../Quality-Performance.md) and [construction record](../refinement.json). No device winner has been established for this edition.', '']
    if edition['evidence']=='iPhone sample':
        lines+=['[Play the Coffee example](../../Brand/Samples/'+name_to_file[name]+') · iPhone 15 Plus, buffered, build 3. This recording does not measure streaming latency.', '']
    if flag:lines+=['**Experimental.** At least one test reached a time or generation limit. Check for missing words, repetition or unintelligible output before using this model.','']
    lines+=['## Format and source','',meta['modifications']+'.','',
        'Packed projection counts by precision (other acoustic tensors use BF16)','',' | Bits | Count |',' |---|---:|']
    for b,count in sorted(m['matrices'].items()):lines.append(f' | {b} | {count} |')
    if not m['matrices']:lines.append(' | Uncompressed | All |')
    lines+=['', 'The vocoder recipe is `'+meta['vocoder']+'`. FP16 packages use compact storage for convolution weights. The reference path uses FP32 arithmetic. The v8 recipe packs large vocoder matrices at 8 bits. The v4 recipe also reduces the two largest upsampling matrices to 4 bits.','',
        '[Precision map and SHA-256 checksums](../Manifests/'+name+'.json) · [Weights](https://huggingface.co/naklecha/caramel-2/tree/'+meta['model_revision']+') · [Original code](https://github.com/naklecha/caramel-2/tree/'+meta['code_revision']+')','',
        'Manifest SHA-256 is `'+m['sha256']+'`','',
        'Apache 2.0. Retain [LICENSE](../../LICENSE), [NOTICE](../../NOTICE) and credit [Cloudy](https://cloudy.so) with redistributions.']
    (output/(name+'.md')).write_text('\n'.join(lines)+'\n')
def main():
    global results, editions, name_to_file
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot',action='store_true',help='Use the published Mac panel even with a local study')
    args=parser.parse_args()
    catalog=json.loads((root/'Brand/catalog.json').read_text())['models']
    editions={item['id']:item for item in catalog}
    name_to_file={row['id']:row['file'] for row in json.loads((root/'Brand/Samples/sources.json').read_text())}
    results={}
    if not args.snapshot:
        for split in ('pilot','evaluation','dev','confirmation','stress'):
            p=root/'Benchmarks/Mac'/split/'summary.json'
            if p.is_file():results[split]=json.loads(p.read_text())
    if not results:
        results=json.loads((root/'Reports/Snapshots/dashboard.json').read_text())['runs']
    for item in json.loads((root/'Reports/models.json').read_text()):info(item)
    ref=json.loads((root/'Reports/refinement.json').read_text())
    info(dict(ref,sha256=ref['manifest_sha256']))
    lines=['![Caramel Cuts](../../Brand/Headers/caramel-cuts.svg)', '', '# Choose an edition', '',
           'The comparison covers 18 editions and the unmodified Cloudy reference. Core 4D Plus is a separate experiment. Use the package ID in commands and folder names.', '',
           'Evidence labels describe the supplied examples. An iPhone sample is a buffered recording. See [eligibility checks](../Rankings.md) for device recommendations.', '',
           '| Edition | Package ID | Size in MB | Evidence |', '|---|---|---:|---|']
    for row in catalog:
        lines.append(f"| [{row['name']}]({row['id']}.md) | `{row['id']}` | {row['bytes']/1e6:,.3f} | {row['evidence']} |")
    (output/'README.md').write_text('\n'.join(lines)+'\n')

if __name__=='__main__':
    main()
