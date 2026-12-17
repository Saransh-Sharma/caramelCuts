"""Score actual Swift CLI audio. Keep its one-prompt panel separate from Python scores."""
import argparse, json
from score import ROOT, BENCH, VERSION, audio, digest, atomic, encode, text_metrics

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--threads',type=int,default=3)
    parser.add_argument('--cached-only',action='store_true')
    parser.add_argument('--force',action='store_true')
    args=parser.parse_args()
    folder=BENCH/'Mac/native'
    prompt=json.loads((BENCH/'Corpus/dev.jsonl').read_text().splitlines()[0])
    raters,rows=[],[]
    for model in json.loads((ROOT/'Reports/models.json').read_text()):
        mid=model['id']
        meta=json.loads((folder/(mid+'.jsonl')).read_text().splitlines()[0])
        assert (meta['model'],meta['id'],meta['run'],meta['model_hash'],meta['voice'],meta['steps'],meta['seed']) == (
            mid,prompt['id'],1,model['sha256'],'caramel-2-female',7,697)
        assert digest(ROOT/model['path']/'manifest.json')==meta['model_hash']
        wav=folder/(mid+'.wav')
        rating=audio(wav,dict(meta,status='ok'),raters,args)
        if rating is None:raise ValueError(f'Missing rating for {mid}')
        rating.pop('embedding',None)
        row=dict(model=mid,id='swift_001',voice='female',text=prompt['text'],wav=str(wav.relative_to(ROOT)),
                 model_hash=meta['model_hash'],binary_sha256=meta['binary_sha256'],scorer=VERSION,
                 audio_s=meta['audio_s'],rtf=meta['rtf'],ttfa_ms=meta['ttfa_ms'],cap_hit=meta['cap_hit'],**rating)
        row.update(text_metrics(row['text'],row['transcript']))
        rows.append(row)
        print(mid,row['n_edits'],row['utmos'],row['transcript'][:80],flush=True)
    atomic(ROOT/'Reports/native-speech.json', encode(rows)+'\n')

if __name__=='__main__':main()
