"""Assess vocoder precision on identical acoustic samples independent of token drift."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Conversion'))
from runtime import *
from scipy.signal import stft

def quality(y,x):
    assert len(y)==len(x) and np.all(np.isfinite(y))
    diff=y.astype(np.float64)-x
    snr=10*np.log10((np.sum(x.astype(np.float64)**2)+1e-15)/(np.sum(diff**2)+1e-15))
    _,_,X=stft(x,48000,nperseg=1024,noverlap=768)
    _,_,Y=stft(y,48000,nperseg=1024,noverlap=768)
    def logmag(z):return 20*np.log10(np.maximum(abs(z),1.e-5))
    spec=float(np.mean(abs(logmag(X)-logmag(Y))))
    jumps=abs(np.diff(diff))[15359::15360]
    return dict(snr_db=round(float(snr),3),spec_mae_db=round(spec,4),
                high_band_mae_db=round(float(np.mean(abs(logmag(X[171:])-logmag(Y[171:])))),4),
                boundary_error_max=float(max(jumps,default=0)),peak=float(abs(y).max()),samples=len(y))
def main():
    rates=json.loads((ORIG/'config.json').read_text())['vocoder_rates']
    ref=c.CaramelVocoder(ORIG/'vocoder.safetensors',rates)
    seqs=sorted((ROOT/'Calibration').glob('dev_*__697.safetensors'));assert len(seqs)==4
    results=[]
    for m in ('Original','Lite-4','Nano-3E','Nano-3V'):
        f=path_for(m);meta=json.loads((f/'manifest.json').read_text())
        voc=MatrixVocoder(f,rates,meta['vocoder_quantization'])
        for p in seqs:
            z=mx.load(str(p))['latents']; state={}; refstate={}
            base=np.concatenate([ref.decode(z[:,i:i+8],refstate) for i in range(0,z.shape[1],8)])
            result=np.concatenate([voc.decode(z[:,i:i+8],state) for i in range(0,z.shape[1],8)])
            info=quality(result,base);print(meta['vocoder'],p.stem,info,flush=True)
            if m=='Original' and info['snr_db']<90:raise RuntimeError('FP32 vocoder regression')
            results.append(dict(vocoder=meta['vocoder'],id=p.stem,**info))
            if p.stem=='dev_013__female__697':
                sf.write(ROOT/'AudioComparisons'/('vocoder-'+meta['vocoder']+'.wav'),result,48000,subtype='PCM_24')
        del voc
        mx.clear_cache()
    (ROOT/'Reports/vocoders.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()
