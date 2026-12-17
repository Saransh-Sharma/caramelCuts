"""Packed, direct MLX inference. Adapted from Cloudy's Caramel-2 (Apache 2.0).
Differences: packed linear/embedding loading, optional matrix vocoder, stop telemetry.
"""
from convert import *
import numpy as np
import mlx.nn as nn
from mlx.utils import tree_unflatten
sys.path.insert(0,str(ROOT/'upstream'))
import caramel as c
import soundfile as sf

class Packed(nn.Module):
    def __init__(self,name,params,cfg):
        super().__init__()
        self.emb=name=='base_lm.embed_tokens'
        self.group=cfg['group_size']
        self.bits=cfg['bits']
        for a in ['weight','scales','biases','bias']:
            if name+'.'+a in params:self[a]=params[name+'.'+a]
    def __call__(self,x):
        if self.emb:
            return mx.dequantize(self.weight[x],self.scales[x],self.biases[x],group_size=self.group,bits=self.bits)
        out=mx.quantized_matmul(x,self.weight,self.scales,self.biases,transpose=True,group_size=self.group,bits=self.bits)
        return out+self.bias if 'bias' in self else out

class MatrixVocoder:
    """Bounded stateful transpose-conv overlap-add, with packed large matrices."""
    def __init__(self,folder,rates,q):
        self.rates=rates
        self.q=q
        self.w=mx.load(str(folder/'vocoder.safetensors'))
        for k,w in list(self.w.items()):
            if k in q or k.endswith(('.scales','.biases')):continue
            if k.endswith(('.up_w','.w3','in1.w')):
                w=w.transpose(1,0,2).reshape(-1,w.shape[-1])
            self.w[k]=w.astype(mx.float32)
        mx.eval(self.w)
    def mm(self,x,k):
        s=self.w
        if k not in self.q: return x@s[k].T
        spec=self.q[k]
        return mx.quantized_matmul(x,s[k],s[k+'.scales'],s[k+'.biases'],transpose=True,
            group_size=spec['group_size'],bits=spec['bits'])
    def decode(self,latents,state=None):
        s=self.w
        if state is None:state={}
        def causal(key,x,w,b,pad,groups=1,dil=1):
            x=mx.concatenate([state[key],x],axis=1) if key in state else mx.pad(x,[(0,0),(pad,0),(0,0)])
            state[key]=x[:,-pad:,:]
            return mx.conv1d(x,w,dilation=dil,groups=groups)+b
        x=causal('in',latents.astype(mx.float32),s['in0.w'],s['in0.b'],6,64)
        x=self.mm(x,'in1.w')+s['in1.b']
        for i,r in enumerate(self.rates):
            p=f'b{i}.'
            x=c._snake(x*s[p+'sr_scale']+s[p+'sr_bias'],s[p+'up_a'])
            b,n,_=x.shape
            y=self.mm(x,p+'up_w').reshape(b,n,2*r,-1)
            prev=state.get(i,mx.zeros_like(y[:,:1,:r,:]))
            state[i]=y[:,-1:,r:,:]
            x=(y[:,:,:r,:]+mx.concatenate([prev,y[:,:-1,r:,:]],axis=1)).reshape(b,n*r,-1)+s[p+'up_b']
            for j,d in enumerate((1,3,9)):
                z=p+f'r{j}.'
                y=causal(z,c._snake(x,s[z+'a0']),s[z+'w1'],s[z+'b1'],6*d,x.shape[-1],d)
                x=x+(self.mm(c._snake(y,s[z+'a2']),z+'w3')+s[z+'b3'])
        out=mx.tanh(causal('out',c._snake(x,s['out.a']),s['out.w'],s['out.b'],6))
        mx.eval(out,state)
        return np.asarray(out[0,:,0],dtype=np.float32)

class Engine(c.CaramelEngine):
    def __init__(self,mid,fast_vocoder=True):
        folder=path_for(mid)
        self.mid=mid
        meta=json.loads((folder/'manifest.json').read_text())
        mx.set_memory_limit(6*1024**3);mx.set_cache_limit(128*1024**2)
        self.cfg=json.loads((folder/'config.json').read_text())
        self.patch_size,self.feat_dim,self.max_length=[self.cfg[k] for k in ['patch_size','feat_dim','max_length']]
        self.tokenizer=c.CaramelTokenizer(folder/'tokenizer.json')
        raw=mx.load(str(folder/'voices.safetensors'))
        self.voices={v:{k:raw[v+'.'+k].astype(mx.bfloat16) for k in ['bk','bv','rk','rv']} for v in c.VOICES}
        for v in c.VOICES:self.voices[v]['vec']=np.array(raw[v+'.vec'],dtype=np.float32)
        m=self.model=c.CaramelAcousticModel(self.cfg)
        if not meta['fused']:
            m.load_checkpoint(folder/'model.safetensors')
        else:
            sd=mx.load(str(folder/'model.safetensors'))
            mods=tree_unflatten([(n,Packed(n,sd,cfg)) for n,cfg in meta['quantization'].items()])
            m.update_modules(mods,strict=False)
            m.load_weights(list(sd.items()),strict=True)
            mx.eval(m.parameters())
        if fast_vocoder or meta['vocoder_quantization']:
            self.vocoder=MatrixVocoder(folder,self.cfg['vocoder_rates'],meta['vocoder_quantization'])
        else:self.vocoder=c.CaramelVocoder(folder/'vocoder.safetensors',self.cfg['vocoder_rates'])
        self._flow_steps={};self._ar_steps={};self._sched_cache={}
    def _get_ar_step(self,*a):
        ar=super()._get_ar_step(*a)
        def watch(*x):
            out=ar(*x)
            self.last_stop=out[0]
            return out
        return watch
    def synth(self,text,voice='female',seed=697,steps=7,tone='normal',max_s=None,record_latents=False):
        state={}; pending=[]; audio=[]; arrivals=[]; seq=[]
        start=time.perf_counter()
        capped=False
        self.last_stop=None
        for patch in self._patches(text,'caramel-2-'+voice,seed,steps,tone,'cosine125_180'):
            if record_latents:seq.append(patch)
            pending.append(patch)
            if len(pending)==2:
                audio.append(self.vocoder.decode(mx.concatenate(pending,axis=1),state))
                arrivals.append(time.perf_counter()-start)
                pending.clear()
                if max_s and len(audio)*.32>=max_s and not int(self.last_stop.item()):
                    capped=True;break
        if pending:
            audio.append(self.vocoder.decode(pending[0],state));arrivals.append(time.perf_counter()-start)
        wall=time.perf_counter()-start
        a=np.concatenate(audio)
        if not np.isfinite(a).all(): raise FloatingPointError('non-finite audio')
        duration=len(a)/48000
        data=dict(ttfa_ms=arrivals[0]*1000,wall_s=wall,audio_s=duration,rtf=wall/duration,
            cap_hit=capped or not bool(self.last_stop.item()),safety_cutoff=capped,
            peak_mlx_bytes=mx.get_peak_memory(),preroll_ms=max((t-i*.32)*1000 for i,t in enumerate(arrivals)),
            chunk_arrivals_s=arrivals)
        if record_latents:self.latents=mx.concatenate(seq,axis=1)
        return a,data

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('model',choices=ALL);p.add_argument('text')
    p.add_argument('--voice',choices=['female','male'],default='female');p.add_argument('--tone',choices=list(c.STYLES),default='normal')
    p.add_argument('--steps',default=7,type=int,choices=[5,7,10,16]);p.add_argument('--seed',default=697,type=int)
    p.add_argument('--out',default='speech.wav');args=p.parse_args()
    e=Engine(args.model);a,d=e.synth(args.text,args.voice,args.seed,args.steps,args.tone)
    sf.write(args.out,a,48000,subtype='PCM_24');print(json.dumps(d,indent=2))
