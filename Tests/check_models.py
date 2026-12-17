"""Validate exact bytes, contents, SHA256, topology and quantized layout, without model inference."""
from pathlib import Path
import sys, json,struct,argparse,collections
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Conversion'))
from convert import *
def header(file):
    with file.open('rb') as f:
        length=struct.unpack('<Q',f.read(8))[0];assert length < 10_000_000
        rows=json.loads(f.read(length))
    rows.pop('__metadata__',None)
    last=0
    for v in sorted(rows.values(),key=lambda r:r['data_offsets'][0]):
        assert v['data_offsets'][0]==last
        last=v['data_offsets'][1]
    assert last+length+8==file.stat().st_size
    return rows
def check(mid,deep):
    d=path_for(mid)
    manifest=json.loads((d/'manifest.json').read_text())
    assert manifest['id']==mid and manifest['format_version']==1 and manifest['model_revision']==HF
    names={'model.safetensors','vocoder.safetensors','voices.safetensors','LICENSE','NOTICE','tokenizer.json','config.json'}
    assert set(manifest['sha256'])==names
    for k,h in manifest['sha256'].items():
        if deep:assert sha(d/k)==h,(mid,k)
    if mid!='Original':
        for k in names-{'vocoder.safetensors','model.safetensors'}:
            assert manifest['sha256'][k]==json.loads((ORIG/'manifest.json').read_text())['sha256'][k]
    for group,fn in [('quantization','model'),('vocoder_quantization','vocoder')]:
        hd=header(d/(fn+'.safetensors'))
        assert len([k for k in hd if k.endswith('.scales')])==len(manifest[group])
        for name,q in manifest[group].items():
            b=q['bits'];g=q['group_size']
            assert b in [2,3,4,5,6,8] and g in (32,64,128)
            packed=hd[name+('.weight' if fn=='model' else '')]
            sc=hd[name+'.scales'];off=hd[name+'.biases']
            assert packed['dtype']=='U32' and sc['shape']==off['shape'] and sc['dtype']==off['dtype'] in ('F16','BF16')
            assert packed['shape'][0]==sc['shape'][0] and packed['shape'][1]*32==sc['shape'][1]*g*b
            if fn=='vocoder':
                a,r,c=q['shape'];assert a*r==packed['shape'][0] and c==sc['shape'][1]*g
    size=sum((d/n).stat().st_size for n in names|{'manifest.json'})
    if mid!='Original':assert size<CAP[mid.split('-')[0]]*10**6
    return dict(id=mid,bytes=size,path=str(d.relative_to(ROOT)),sha256=sha(d/'manifest.json'),vocoder=manifest['vocoder'],
                matrices=dict(collections.Counter(str(q['bits']) for q in manifest['quantization'].values())))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--quick',action='store_true');p.add_argument('--available',action='store_true')
    a=p.parse_args();result=[]
    for mid in ALL:
        if a.available and not (path_for(mid)/'manifest.json').exists():continue
        r=check(mid,not a.quick);print(mid,r['bytes'],'PASS',flush=True);result.append(r)
    (ROOT/'Reports/models.json').write_text(json.dumps(result,indent=2)+'\n')
