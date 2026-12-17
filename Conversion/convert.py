"""Reproducible Caramel-2 post-training quantization for native MLX.
Derived from Cloudy Caramel-2 under Apache-2.0. See NOTICE and LICENSE.
"""
import hashlib, json, sys, argparse, shutil, os, time
from pathlib import Path
import mlx.core as mx
ROOT=Path(__file__).resolve().parents[1]
ORIG=ROOT/'Models/Original'
HF='c9d3330b16626cbbf49339387c67386326aed792'
CODE='f44268ee688ffb1d857c65905e0e35a5e5dd30f8'
CAP={'Nano':500,'Lite':750,'Balanced':1000,'Studio':1500}
# Transformer bits / group, vocoder recipe
FIXED={'Balanced-4':(4,64,'f32'),'Studio-8':(8,64,'f32'),'Lite-4':(4,64,'f16'),
       'Nano-3E':(3,128,'v8'),'Nano-3V':(3,128,'v4'),'Nano-2':(2,64,'f16'),
       'Lite-2':(2,64,'f32'),'Lite-3':(3,64,'f32'),'Lite-4C':(4,128,'f16'),
       'Balanced-4F':(4,32,'f32'),'Balanced-4D':(4,64,'f32'),'Balanced-5':(5,64,'f32'),
       'Balanced-6C':(6,128,'f16'),'Studio-6':(6,64,'f32')}
ALL=['Original',*FIXED,*[f'{i}-Adaptive' for i in CAP]]
def path_for(mid):
    if mid not in ALL: raise ValueError(f'Unknown model {mid}')
    return ORIG if mid=='Original' else ROOT/'Models'/mid.split('-')[0]/mid
def sha(p):
    with open(p,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def fused_weights():
    raw=mx.load(str(ORIG/'model.safetensors'))
    out={}
    for key,w in raw.items():
        name=key.removeprefix('feat_decoder.') if key.startswith('feat_decoder.estimator.') else key
        if name.endswith(('.k_proj.weight','.v_proj.weight','.up_proj.weight')):continue
        if name.endswith('.q_proj.weight'):
            w=mx.concatenate([raw[key.replace('.q_proj.',f'.{k}_proj.')] for k in 'qkv'],axis=0)
            name=name.replace('.q_proj.','.qkv_proj.')
        elif name.endswith('.gate_proj.weight'):
            w=mx.concatenate([w,raw[key.replace('.gate_proj.','.up_proj.')]],axis=0)
            name=name.replace('.gate_proj.','.gate_up_proj.')
        out[name]=w
    assert sum(w.size for w in out.values())==1100845632
    return out
def eligible(k,w):
    return k.endswith('.weight') and w.ndim==2 and w.shape[0]>=128 and w.shape[1]%128==0
def base_recipe(mid,weights):
    bits,gs,voc=FIXED[mid]
    q={}
    for k,w in weights.items():
        if not eligible(k,w):continue
        if '.layers.' in k:
            b,g=(8,64) if mid=='Balanced-4D' and k.startswith('estimator.decoder.') else (bits,gs)
        elif k=='base_lm.embed_tokens.weight':
            b,g=(2 if mid=='Nano-3E' else bits,128 if mid=='Lite-4' else gs)
        elif mid in ('Nano-3E','Nano-3V'): b,g=8,128
        else:continue
        q[k[:-7]]={'bits':b,'group_size':g}
    return q,voc
def packed(t,b,g):
    w,s,bias=mx.quantize(t,group_size=g,bits=b)
    assert w.dtype==mx.uint32 and s.dtype==t.dtype and s.shape==bias.shape
    mx.eval(w,s,bias)
    return w,s,bias
def acoustic(weights,q,dest):
    out={}
    for key,t in weights.items():
        name=key.removesuffix('.weight')
        if name not in q or not key.endswith('.weight'):
            out[key]=t
            continue
        cfg=q[name]
        out[key],out[name+'.scales'],out[name+'.biases']=packed(t,cfg['bits'],cfg['group_size'])
    mx.save_safetensors(str(dest),out)
def vocoder(recipe,dest):
    q={}
    if recipe=='f32':
        shutil.copyfile(ORIG/'vocoder.safetensors',dest)
        return q
    raw=mx.load(str(ORIG/'vocoder.safetensors'))
    out={}
    for k,w in raw.items():
        isconv=k.endswith(('.w','.up_w','.w1','.w3'))
        if recipe=='f16' and isconv:
            out[k]=w.astype(mx.float16)
        elif recipe in ('v4','v8') and k.endswith(('.up_w','.w3')) and w.shape[-1]>=128:
            bits=4 if recipe=='v4' and k in ('b0.up_w','b1.up_w') else 8
            q[k]={'shape':list(w.shape),'bits':bits,'group_size':128}
            mat=w.transpose(1,0,2).reshape(-1,w.shape[-1]).astype(mx.float16)
            out[k],out[k+'.scales'],out[k+'.biases']=packed(mat,bits,128)
        else:out[k]=w
    mx.save_safetensors(str(dest),out)
    return q
def write_manifest(mid,folder,q,vq,voc):
    for k in ['LICENSE','NOTICE']:
        shutil.copyfile(ROOT/k,folder/k)
    if mid!='Original':
        for k in ['tokenizer.json','config.json','voices.safetensors']: shutil.copyfile(ORIG/k,folder/k)
    files={name:sha(folder/name) for name in ('LICENSE','NOTICE','config.json','model.safetensors','tokenizer.json','vocoder.safetensors','voices.safetensors')}
    meta={'id':mid,'format_version':1,'fused':mid!='Original','source':'naklecha/caramel-2',
          'model_revision':HF,'code_revision':CODE,'mlx_version':mx.__version__,'license':'Apache-2.0',
          'credit':'Cloudy (https://cloudy.so)','modifications':'MLX affine post-training compression and projection fusion' if q else 'Unmodified upstream weights',
          'quantization':q,'vocoder_quantization':vq,'vocoder':voc,'sha256':files}
    if mid.endswith('-Adaptive'):
        meta['modifications']+=' with activation-aware mixed precision and folded RMSNorm scales'
        meta['recipe_sha256']=sha(ROOT/'Calibration'/f'{mid}.json')
    (folder/'manifest.json').write_text(json.dumps(meta,indent=2,sort_keys=True)+'\n')
    return sum((folder/name).stat().st_size for name in [*files,'manifest.json'])
def original():
    ref=json.loads((ROOT/'.cache/revision.json').read_text())
    assert ref['sha']==HF
    size=write_manifest('Original',ORIG,{}, {}, 'f32')
    meta=json.loads((ORIG/'manifest.json').read_text())
    for f in ref['siblings']:
        k=f['rfilename']
        if k in meta['sha256']:
            p=ORIG/k
            assert f['size']==p.stat().st_size
            if 'lfs' in f: assert f['lfs']['sha256']==meta['sha256'][k],k
            else: assert hashlib.sha1(f'blob {p.stat().st_size}\0'.encode()+p.read_bytes()).hexdigest()==f['blobId'],k
    print('Verified Original:',size,flush=True)
def export(mid,weights):
    dest=path_for(mid); dest.parent.mkdir(parents=True,exist_ok=True)
    if (dest/'manifest.json').exists():print('Already exported',mid);return
    temp=dest.with_name('.'+mid+'.partial')
    temp.mkdir(exist_ok=True)
    if mid in FIXED:q,voc=base_recipe(mid,weights)
    else:
        cfg=json.loads((ROOT/'Calibration'/f'{mid}.json').read_text())
        q,voc=cfg['quantization'],cfg['vocoder']
    acoustic(weights,q,temp/'model.safetensors')
    vq=vocoder(voc,temp/'vocoder.safetensors')
    size=write_manifest(mid,temp,q,vq,voc)
    assert size<CAP[mid.split('-')[0]]*1000000,(mid,size)
    temp.rename(dest)
    print(f'{mid:20s}  {size:,} bytes · {len(q)} packed projections · {len(vq)} packed vocoder matrices',flush=True)
    mx.clear_cache()
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('models',nargs='*',default=list(FIXED))
    args=p.parse_args()
    mx.set_cache_limit(128*1024**2)
    original()
    weights=fused_weights();mx.eval(weights)
    for mid in args.models:
        if mid.endswith('-Adaptive'):p.error('Regenerate adaptive packs with Calibration/calibrate.py build')
        if mid!='Original':export(mid,weights)
