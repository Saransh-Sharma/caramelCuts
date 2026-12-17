"""Collect activation samples on the pinned original, score packing choices and
allocate whole projections under fixed byte budgets. See NOTICE for provenance.
"""
from pathlib import Path
import sys, collections, json, os, math, time, argparse, contextlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Conversion'))
from runtime import c, Engine, mx, nn, np
from convert import ROOT, CAP, eligible, fused_weights, packed, export, path_for
from mlx.utils import tree_flatten

class Probes:
    def __init__(self,e):
        self.e=e
        self.names={id(m):name for name,m in e.model.named_modules() if isinstance(m,nn.Linear) and eligible(name+'.weight',m.weight)}
        self.active=False;self.row=0;self.saved=collections.defaultdict(list)
        self.raw_flow=None;self.raw_ar={}
        self.orig_call=nn.Linear.__call__
        def observe(m,x):
            if self.active and id(m) in self.names:
                t=x.reshape(-1,x.shape[-1]); j=self.row%t.shape[0]
                self.saved[self.names[id(m)]].append(t[j:j+1])
            return self.orig_call(m,x)
        nn.Linear.__call__=observe
        self.original_prefix=e._prepare_prefix
        def prefix(*args):
            self.active=True
            out=self.original_prefix(*args)
            self.active=False
            return out
        e._prepare_prefix=prefix
        original_ar=e._get_ar_step
        original_flow=e._get_flow_step
        def eager(build,*args):
            old=mx.compile
            try:
                mx.compile=lambda fn:fn
                return build(*args)
            finally:mx.compile=old
        self.raw_flow=eager(original_flow,1)
        e._flow_steps.clear()
        def flow_factory(batch):
            run=original_flow(batch)
            def step(*args):
                self.flow_inputs.append(args)
                return run(*args)
            return step
        e._get_flow_step=flow_factory
        def ar_factory(size,batch):
            if size not in self.raw_ar:
                self.raw_ar[size]=eager(original_ar,size,batch)
                e._ar_steps.clear()
            run=original_ar(size,batch)
            def step(*args):
                out=run(*args)
                # Retain only two reference states per example at a time.
                if self.i==0:self.sample(size,args,self.flow_inputs,0)
                if self.i==self.midpoint:self.sample(size,args,self.flow_inputs,1)
                self.last=(size,args,self.flow_inputs)
                self.i+=1;self.flow_inputs=[]
                return out
            return step
        e._get_ar_step=ar_factory
    def sample(self,size,args,flows,position):
        self.active=True
        j=(self.index*3+position)%len(flows)
        self.row=(self.index+position*7)%22
        self.raw_flow(*flows[j])
        arout=self.raw_ar[size](*args)
        self.e.model.lm_to_dit_proj(args[0])
        self.e.model.res_to_dit_proj(arout[2])
        self.active=False
        mx.eval([xs[-1] for xs in self.saved.values()])
    def collect(self,idx,row):
        self.index=idx;self.row=idx;self.i=0;self.flow_inputs=[];self.last=None
        steps=7 if row['mode']=='live' else 16
        voice=c.VOICES[idx%2]
        text=row['text'];tone=row['tone']
        ids=self.e.tokenizer.encode((f'({c.STYLES[tone]})' if c.STYLES[tone] else '')+text)+[101]
        self.midpoint=max(2,round(len(text.split())*.85))
        # Use the reference schedule, sampling time MLP inputs once per schedule.
        self.active=True
        self.e._get_schedule(steps)
        self.active=False
        for _ in self.e._patches(text,voice,697+idx,steps,tone,'cosine125_180'):pass
        self.sample(*self.last,2)
        self.last=None
        result={k:mx.concatenate(v,axis=0) for k,v in self.saved.items()}
        result['base_lm.embed_tokens']=mx.array(ids,dtype=mx.int32)
        self.saved.clear()
        return result
def collect():
    src=ROOT/'Benchmarks/Corpus/calibration.jsonl'
    files=HERE/'traces';files.mkdir(exist_ok=True)
    rows=[json.loads(l) for l in src.read_text().splitlines()]
    e=Engine('Original');probe=Probes(e)
    for idx,r in enumerate(rows):
        p=files/(r['id']+'.safetensors')
        if p.exists():continue
        t=time.perf_counter();data=probe.collect(idx,r)
        tmp=p.with_suffix('.partial.safetensors')
        mx.save_safetensors(str(tmp),data);tmp.replace(p)
        print('Collected',idx+1,r['id'],probe.i,len(data),round(time.perf_counter()-t,2),flush=True)
        if (ROOT/'logs/PAUSE').exists():return
def sensitivity():
    datasets=[mx.load(str(p)) for p in sorted((HERE/'traces').glob('calibration_???.safetensors'))]
    if len(datasets)!=48:raise ValueError(f'{len(datasets)}/48 traces, finish collect')
    weights=fused_weights();mx.eval(weights)
    metrics={}
    for key,w in sorted(weights.items()):
        if not eligible(key,w):continue
        name=key[:-7]
        rows=mx.concatenate([data[name] for data in datasets if name in data],axis=0)
        # Repeated token IDs provide natural frequency weighting at embedding lookup.
        emb=name=='base_lm.embed_tokens'
        wt=w[rows] if emb else w
        ref=wt.astype(mx.float32) if emb else rows.astype(mx.float32)@wt.astype(mx.float32).T
        power=mx.sum(ref**2)+1e-12
        mx.eval(ref,power)
        scores=[]
        for b in (2,3,4,5,6,8):
            for g in (32,64,128):
                q,s,z=packed(wt,b,g)
                wd=mx.dequantize(q,s,z,group_size=g,bits=b).astype(mx.float32)
                yh=wd if emb else rows.astype(mx.float32)@wd.T
                err=mx.sum((yh-ref)**2)/power
                scores.append(dict(bits=b,group_size=g,error=float(err.item()),bytes=w.size*b//8+4*w.size//g))
        scores.append(dict(bits=16,group_size=0,error=0.,bytes=w.nbytes))
        metrics[name]=dict(shape=list(w.shape),samples=len(rows),scores=scores)
        if len(metrics)%10==0: print('Scored',len(metrics),flush=True)
    assert len(metrics)==180
    (HERE/'sensitivity.json').write_text(json.dumps(metrics,indent=1)+'\n')
def choose(tier,metrics):
    # Measured package costs of all non-candidate weights and common files.
    base={'Nano':'Nano-3E','Lite':'Lite-4C','Balanced':'Balanced-6C','Studio':'Studio-8'}[tier]
    folder=path_for(base);meta=json.loads((folder/'manifest.json').read_text())
    fixed=sum(p.stat().st_size for p in folder.iterdir() if p.is_file() and not p.name.startswith('.'))
    for name,data in metrics.items():
        cfg=meta['quantization'].get(name,{'bits':16,'group_size':0})
        fixed-=next(v['bytes'] for v in data['scores'] if v['bits']==cfg['bits'] and v['group_size']==cfg['group_size'])
    budget=CAP[tier]*10**6-fixed-400000
    # Lagrangian search over discrete choices. Allocate residual capacity by error recovery per byte.
    curves={}
    for name,data in metrics.items():
        opts=[]
        for o in sorted(data['scores'],key=lambda a:(a['bytes'],a['error'])):
            if opts and opts[-1]['error']<=o['error']:continue
            opts.append(o)
        curves[name]=opts
    def allocate(cost):
        return {k:min(v,key=lambda o:o['error']+o['bytes']*cost) for k,v in curves.items()}
    def total(alloc):return sum(o['bytes'] for o in alloc.values())
    low=0;high=1
    for _ in range(75):
        mid=(low+high)/2
        if total(allocate(mid))>budget:low=mid
        else:high=mid
    chosen=allocate(high)
    while True:
        spare=budget-total(chosen)
        options=[((chosen[k]['error']-v['error'])/(v['bytes']-chosen[k]['bytes']),k,v) for k,opts in curves.items() for v in opts if 0<v['bytes']-chosen[k]['bytes']<=spare]
        if not options:break
        _,k,v=max(options,key=lambda x:x[0]);chosen[k]=v
    q={k:{'bits':v['bits'],'group_size':v['group_size']} for k,v in chosen.items() if v['bits']<16}
    return dict(quantization=q,vocoder=meta['vocoder'],budget=CAP[tier]*10**6,estimated_bytes=total(chosen)+fixed,
                sum_normalized_error=sum(v['error'] for v in chosen.values()),precision_counts=dict(collections.Counter(v['bits'] for v in chosen.values())))
def equalize(weights,recipe,traces):
    # Activation-aware, reversible channel rescaling folded into the preceding
    # RMSNorm. Never rescale the wrong side of a residual connection. Use a
    # held-out slice of the trace rows to reject overfitting the scale search.
    out=weights.copy()
    selected={}
    for name,spec in recipe['quantization'].items():
        suffixes={'.self_attn.qkv_proj':'.input_layernorm.weight','.mlp.gate_up_proj':'.post_attention_layernorm.weight'}
        suffix=next((s for s in suffixes if name.endswith(s)),None)
        if not suffix:continue
        key=name+'.weight';norm=name[:-len(suffix)]+suffixes[suffix]
        w=weights[key]; a=weights[norm]
        x=mx.concatenate([d[name] for d in traces if name in d],axis=0).astype(mx.float32)
        cutoff=3*len(x)//4
        ref=x@w.astype(mx.float32).T
        mag=mx.maximum(mx.mean(mx.abs(x[:cutoff]),axis=0),1e-4)
        def test(scaled,scale):
            b=spec['bits'];g=spec['group_size']
            q,s,z=packed(scaled,b,g)
            restored=mx.dequantize(q,s,z,bits=b,group_size=g).astype(mx.float32)
            err=((x/scale)@restored.T-ref)**2
            metrics=mx.stack([mx.mean(err[:cutoff]),mx.mean(err[cutoff:])])
            return metrics.tolist()
        base=test(w,1.0)
        best=base;winner=None
        for alpha in (.2,.4,.6):
            scale=mag**alpha
            scale=mx.clip(scale/mx.sqrt(mx.max(scale)*mx.min(scale)),.1,10.)
            scaled=(w.astype(mx.float32)*scale).astype(w.dtype)
            errors=test(scaled,scale)
            if errors[0]<best[0] and errors[1]<base[1]*.995:
                winner=(scaled,(a.astype(mx.float32)/scale).astype(a.dtype),alpha)
                best=errors
        if winner:
            out[key],out[norm],alpha=winner;mx.eval(out[key],out[norm])
            selected[name]=dict(alpha=alpha,validation_ratio=best[1]/max(1.e-25,base[1]))
    recipe['folded_channel_scales']=selected
    return out
def build():
    metrics=json.loads((HERE/'sensitivity.json').read_text())
    weights=fused_weights();mx.eval(weights)
    traces=[mx.load(str(p)) for p in sorted((HERE/'traces').glob('calibration_???.safetensors'))]
    for tier in CAP:
        name=tier+'-Adaptive';recipe=choose(tier,metrics)
        print(name,recipe['precision_counts'],flush=True)
        tuned=equalize(weights,recipe,traces)
        print('Rescaled',len(recipe['folded_channel_scales']),'projections',flush=True)
        (HERE/(name+'.json')).write_text(json.dumps(recipe,indent=2)+'\n')
        export(name,tuned)
        del tuned
if __name__=='__main__':
    mx.set_cache_limit(128*1024**2)
    for stage in (sys.argv[1:] or ['collect','sensitivity','build']):
        {'collect':collect,'sensitivity':sensitivity,'build':build}[stage]()
        if (ROOT/'logs/PAUSE').exists():break
