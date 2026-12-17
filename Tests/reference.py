"""Reproduce the public Python paths, preserving the separate 4-take mastering baseline."""
from pathlib import Path
import sys,json,os,shutil,time,subprocess
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Conversion'))
from runtime import c, Engine, ORIG, np, mx, sf
os.environ['PATH']=str(ROOT/'.tools')+':'+os.environ['PATH']
def main():
    text='Honestly, you can make me say anything.'
    folder=ROOT/'AudioComparisons'
    original=c.CaramelEngine(ORIG)
    # Trigger compilation once before each timed path.
    list(original.stream('Hello.'))
    original.generate('Hello.',output=ROOT/'.cache/default-warmup.wav')
    result={}
    for mode in ('stream','default'):
        target=folder/f'Original-{mode}.wav'
        mx.reset_peak_memory()
        start=time.perf_counter()
        if mode=='stream':
            chunks=[]
            for ch in original.stream(text):
                if not chunks:first=time.perf_counter()-start
                chunks.append(ch)
            audio=np.concatenate(chunks);elapsed=time.perf_counter()-start
            sf.write(target,audio,48000,subtype='PCM_24')
            result[mode]=dict(audio_s=len(audio)/48000,wall_s=elapsed,ttfa_ms=first*1000)
        else:
            _,duration,elapsed=original.generate(text,output=target)
            result[mode]=dict(audio_s=duration,wall_s=elapsed,best_of=4,ffmpeg=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0])
        result[mode]['peak_mlx_bytes']=mx.get_peak_memory()
    del original
    mx.clear_cache()
    test=Engine('Original')
    our,d=test.synth(text)
    assert len(audio)==len(our)
    result['matched_stream_snr_db']=float(10*np.log10((audio**2).sum()/max(1e-20,((our-audio)**2).sum())))
    result['text']=text
    assert result['matched_stream_snr_db']>=90
    print(result)
    (ROOT/'Reports/upstream.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
