"""Check actual Studio renderings without mixing the one-line test into evaluation."""
import argparse, json, sys
from score import ROOT, BENCH, VERSION, audio, atomic, encode, text_metrics, digest
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--threads',type=int,default=2)
parser.add_argument('--cached-only',action='store_true')
parser.add_argument('--force',action='store_true')
args=parser.parse_args()
raters=[]
outputs=[]
line="Hey, I made coffee. Want to sit outside for a minute?"
for wave in sorted((BENCH/'iPhone').glob('script-*/Coffee.wav')):
    path=wave.parent
    report=json.loads((path/'report.json').read_text())
    proof=json.loads((path/'finished.json').read_text())
    timing=json.loads((path/'preview.json').read_text())
    if proof.get('preview')!='passed' or report['device']!='iPhone15,5':continue
    rating=audio(wave,dict(status='ok',audio_s=timing['audio_seconds']),raters,args)
    if rating is None:raise ValueError('Missing local rating')
    rating.pop('embedding',None)
    row=dict(model=report['model'],device=report['device'],text=line,voice='female',seed=697,scorer=VERSION,wav=str(wave.relative_to(ROOT)),model_hash=report['manifest_sha256'],**rating)
    row.update(text_metrics(line,rating['transcript']))
    outputs.append(row)
    print(report['model'],rating['transcript'],row['n_edits'],row['n_words'],flush=True)
if outputs:atomic(ROOT/'Reports/iphone-scripts.json',encode(outputs)+'\n')
