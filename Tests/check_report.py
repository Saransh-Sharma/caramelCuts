"""Check the actual offline HTML, referenced recordings, exports and score identity."""
import csv,hashlib,json,subprocess,tempfile,os
from pathlib import Path
from urllib.parse import unquote
root=Path(__file__).resolve().parents[1]
reports=root/'Reports'
page=(reports/'index.html').read_text()
data=json.loads(page.split('const D=',1)[1].split(';\nconst el=',1)[0])
assert len(data['models'])==19 and len(data['native'])==19
assert len({m['sha256'] for m in data['models']})==19
models={m['id']:m for m in data['models']}
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
seen=set()
for item in data['samples']:
    identity=(item['id'],item['voice'],item.get('seed',697),item['model'])
    assert identity not in seen
    seen.add(identity)
    ref=(*identity[:3],'Original')
    assert any((s['id'],s['voice'],s.get('seed',697),s['model'])==ref for s in data['samples'])
    if item['wav']:
        f=(root/item['wav']).resolve()
        assert f.is_relative_to(root/'Benchmarks/Mac') and f.is_file() and f.stat().st_size>44
        if item.get('wav_sha256'):assert sha(f)==item['wav_sha256']
    if item.get('model_hash'):assert item['model_hash']==models[item['model']]['sha256']
assert len([s for s in seen if s[0].startswith('dev_')])==76
assert len([s for s in seen if s[0]=='swift_001'])==19
assert all(p['coverage']['complete'] and p['all']['n']==4 for p in data['runs']['pilot'].values())
assert len(list(csv.DictReader((reports/'native.csv').open())))==19
print('PASS',len(models),'packages and',len(seen),'matched recordings')
chrome=Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
if not chrome.exists():print('No local Chrome. Skipping optional interaction test.');raise SystemExit
smoke="""
<script>
(() => {
 function check(v){if(!v)throw Error('Failed live report check')}
 check(el('body').querySelectorAll('tr').length===19);
 check(el('pick').value==='Balanced-4D');
 for (let choice of el('phrase').options){
  el('phrase').value=choice.value;listen();
  check(el('pick').options.length>0);
  for(let m of el('pick').options){
   const target=m.value;el('pick').value=target;listen();
   check(el('pick').value===target);
   check(el('clips').querySelectorAll('article').length===2);
  }
 }
 for(let c of el('suite').options)for(let g of el('group').options){
  el('suite').value=c.value;el('group').value=g.value;render();
  check(el('body').querySelectorAll('tr').length===19);
 }
 el('filters').children[1].click();
 check(el('body').querySelectorAll('tr').length===5);
 el('heads').querySelector('button[data-key="wer_pct"]').click();
 selectModel('Nano-2'); check(el('pick').value==='Nano-2');
 document.body.setAttribute('data-check','passed');
})()
</script>
"""
with tempfile.NamedTemporaryFile(mode='w',dir=reports,suffix='.html') as f:
    f.write(page.replace('</html>',smoke+'</html>'));f.flush()
    run=subprocess.run([str(chrome),'--headless','--no-first-run','--disable-background-networking','--disable-extensions','--disable-gpu',
        '--user-data-dir='+str(root/'.cache/report-preview'),'--dump-dom',Path(f.name).as_uri()],capture_output=True,timeout=55)
    assert run.returncode==0 and b'data-check="passed"' in run.stdout,run.stderr[-500:]
print('PASS all listening menu choices, split filters, sorting and selection in Chrome')
