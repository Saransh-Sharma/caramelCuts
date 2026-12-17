"""Publish readable model cards without changing the measured model directories."""
from pathlib import Path
import hashlib, json
root=Path(__file__).resolve().parents[1]
output=root/'Reports/Models'
output.mkdir(exist_ok=True)
def fmt(d,k,n=2):
    if d.get(k) is None:return '—'
    return ('%.'+str(n)+'f')%d[k]
def publish_manifest(name, folder, expected):
    data=(folder/'manifest.json').read_bytes()
    if hashlib.sha256(data).hexdigest()!=expected:
        raise ValueError('Manifest mismatch for '+name)
    destination=root/'Reports/Manifests'
    destination.mkdir(exist_ok=True)
    (destination/(name+'.json')).write_bytes(data)
    return json.loads(data)

def info(m):
    name=m['id'];folder=root/m['path'];meta=publish_manifest(name,folder,m['sha256'])
    lines=[f'# {name}', '',f'Local folder `{m["path"]}` · {m["bytes"]/1e6:.3f} MB · {m["bytes"]:,} bytes','',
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
results={}
for s in ('pilot','evaluation','dev','confirmation','stress'):
    p=root/'Benchmarks/Mac'/s/'summary.json'
    if p.is_file():results[s]=json.loads(p.read_text())
for item in json.loads((root/'Reports/models.json').read_text()):info(item)

extra=root/'Reports/refinement.json'
if extra.is_file():
    ref=json.loads(extra.read_text())
    source=root/ref['path']
    if (source/'manifest.json').is_file():
        publish_manifest(ref['id'],source,ref['manifest_sha256'])
