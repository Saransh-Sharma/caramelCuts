"""Verify offline listening evidence, playback files and both browser interfaces."""
import argparse
import base64
import csv
from io import BytesIO
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'Reports'))
from bench_page import checked_bytes, digest, media_path, read_payload, render_dashboard
from build import curated_snapshot, full_snapshot
from upgrade import frozen_blind, render_blind


def dashboard(root):
    reports = root/'Reports'
    html = reports/'index.html'
    data = read_payload(html)
    models = {m['id']: m['sha256'] for m in data['models']}
    assert len(models) == len(set(models.values())) == len(data['native']) == 19
    assert all(p['coverage']['complete'] and p['all']['n'] == 4 for p in data['runs']['pilot'].values())
    with (reports/'native.csv').open() as f:
        assert len(list(csv.DictReader(f))) == 19
    # A concurrent study may have advanced since the publication snapshot.
    # Never deliver its newer CSV alongside a frozen dashboard.
    expected = {(split, model, group): values
                for split, models_by_id in data['runs'].items()
                for model, results in models_by_id.items()
                for group, values in results.items() if group != 'coverage'}
    with (reports/'comparison.csv').open() as f:
        for row in csv.DictReader(f):
            key = row['split'], row['model'], row['group']
            for metric,value in expected.pop(key).items():
                assert row[metric] == ('' if value is None else str(value)), (key,metric)
    assert not expected, 'Incomplete measurement export'
    for suffix in ('stream', 'default'):
        assert (reports/'Audio'/('Original-'+suffix+'.wav')).read_bytes().startswith(b'RIFF')
    seen = {}
    try:
        import soundfile as sf
    except ImportError:
        sf = None
    verified = 0
    for row in data['samples']:
        key = (row['id'], row['voice'], row.get('seed',697), row['model'])
        assert key not in seen, key
        seen[key] = row
        assert row['model_hash'] == models[row['model']]
        path = media_path(root, row['media'])
        raw = checked_bytes(path, row['media_sha256'])
        if path.suffix == '.flac':
            assert raw.startswith(b'fLaC')
            if sf:
                pcm, hz = sf.read(BytesIO(raw), dtype='int32')
                out = BytesIO()
                sf.write(out, pcm, hz, format='WAV', subtype='PCM_24')
                assert digest(out.getvalue()) == row['wav_sha256']
                verified += 1
        else:
            assert raw.startswith(b'RIFF') and digest(raw) == row['wav_sha256']
        assert len(row['bars']) == 128 and max(row['bars']) > 0
    for key,row in seen.items():
        assert seen[(*key[:3], 'Original')]['text'] == row['text']
    assert sum(k[0].startswith('dev_') for k in seen) == 76
    assert sum(k[0] == 'swift_001' for k in seen) == 19
    if data.get('edition') in ('curated', 'full'):
        frozen = curated_snapshot() if data['edition'] == 'curated' else full_snapshot(root)
        assert render_dashboard(frozen) == html.read_text(), 'Regenerate the dashboard'
    print('PASS', len(models), 'models,', len(seen), 'recordings,', verified, 'FLAC to original WAV round trips')


def blind(root):
    html = root/'Reports'/'Upgrade.html'
    text = html.read_text()
    data, assets = frozen_blind()
    assert render_blind(data, assets) == text, 'Regenerate the blind report'
    assert read_payload(html)['panels'] == data['panels']
    embedded = re.findall(r'<script type="application/octet-stream" id="sound-([a-f0-9]+)">(.*?)</script>', text)
    assert len(embedded) == len(dict(embedded)) == len(assets) == 58
    for key,encoded in embedded:
        raw = base64.b64decode(encoded, validate=True)
        assert raw.startswith(b'fLaC') and digest(raw).startswith(key)
    for panel in data['panels']:
        for group in panel['groups']:
            for pair in group['pairs']:
                a,b = (group['clips'][i] for i in pair['indices'])
                assert a['key'] != b['key']
                assert abs(a['level']-b['level']) <= .041
                assert max(a['peak'],b['peak']) <= -1
    print('PASS 81 native comparisons, 58 embedded FLACs and matching published measurements')


DASHBOARD = """
check($('pick').value==='Balanced-4D','default');
let count=0;
for (const p of $('phrase').options) {
  $('phrase').value=p.value;listen();
  check($('pick').options.length,'no editions');
  for(const m of Array.from($('pick').options)){
    const target=m.value;listen(target);
    check($('pick').value===target && $('players').children.length===2,'players');
    const source=p.value.startsWith('swift_')?'Swift on Mac':p.value.startsWith('evaluation_')?'Mac evaluation':'Mac pilot';
    const kickers=Array.from(document.querySelectorAll('#players .caps'));
    check(kickers.length===2 && kickers.every(e=>e.textContent.includes(source)),'recording source');
    if(D.catalog[target].evidence==='Experimental')
      check($('players').lastChild.textContent.includes('Experimental'),'missing warning');
    count++;
  }
}
check(count+$('phrase').options.length===D.samples.length,'hidden recordings');
for(const c of $('suite').options)for(const g of $('group').options){
  $('suite').value=c.value;$('group').value=g.value;render();
  check($('body').children.length===19,'table');
}
$('filters').children[1].click();check($('body').children.length===5,'size filter');
$('heads').querySelector('button[data-key="wer_pct"]').click();
check($('heads').querySelector('[aria-sort] button').dataset.key==='wer_pct','sort');
selectModel('Nano-2');check($('pick').value==='Nano-2','select');
$('find-model').click();
for(const term of ['Core 4D','Balanced-4D']){
  $('search').value=term;listen();
  check($('pick').value==='Balanced-4D','search');
}
$('search').value='no such package';listen();check($('pick').disabled,'empty');
search(false);
"""

BLIND = """
let count=0;
for(const panel of D.panels){
  selectPanel(panel.id);
  for(const group of panel.groups){
    $('prompt').value=group.id;changePrompt();
    $('voice').value=group.voice;changeVoice();
    check(ui.group===group,'wrong matched group');
    for(let i=0;i<group.pairs.length;i++){
      $('pair').value=String(i);shuffle();
      check($('measurements').hidden && !$('results').children.length && !ui.vote,'stale results');
      check(document.querySelectorAll('.wave.masked').length===2,'waveform leak');
      check([...document.querySelectorAll('#players h3')].map(e=>e.textContent).join()==='Take A,Take B','identity');
      check([...document.querySelectorAll('.digits')].every(e=>e.textContent==='0%'),'duration');
      const visible=$('players').outerHTML;
      for(const clip of group.clips){
        check(!visible.includes(clip.model) && !visible.includes(clip.key) && !visible.includes('LUFS'),'hidden data');
      }
      document.querySelector('[data-vote=A]').click();
      check(!ui.revealed && ui.vote==='A','premature reveal');
      $('reveal').click();
      check(!$('measurements').hidden && document.querySelectorAll('#results tr.picked').length===2,'rows');
      [...document.querySelectorAll('#players h3')].forEach((e,j)=>{
        const c=ui.side[j];check(e.textContent===named(c.model,c.model_hash).name,'wrong reveal');
      });
      count++;
    }
  }
}
check(count===81,'pair count');
$('digits').click();check(ui.exact,'precision');
$('shuffle').click();check(!ui.vote&&!ui.revealed,'reset');
"""


def browser(chrome, page, checks, width):
    prefix = """
<script>
(async()=>{
 const check=(ok,why)=>{if(!ok)throw Error(why)};
 const end=msg=>{parent.postMessage(msg,'*')};
 try{
  await document.fonts.ready;
  check(innerWidth===Number(window.name),'unexpected viewport '+innerWidth);
  check(document.documentElement.scrollWidth<=innerWidth,'horizontal overflow');
  check(named('Balanced-4D','wrong').evidence==='Unverified','hash mismatch');
  chooseTheme('dark');check(document.documentElement.dataset.theme==='dark','theme');
  chooseTheme('system');check(!document.documentElement.dataset.theme,'reset theme');
  await Promise.all(audioPlayers.map(({sound})=>sound.readyState>=1 ? null : new Promise((ok,fail)=>{
    sound.addEventListener('loadedmetadata',ok);sound.addEventListener('error',()=>fail(Error('decode')));
  })));
  check(audioPlayers.every(p=>p.sound.duration>0),'no audio');
  const buttons=document.querySelectorAll('.play-control');
  await buttons[0].onclick();
  check(!audioPlayers[0].sound.paused,'first play');
  await buttons[1].onclick();
  check(audioPlayers[0].sound.paused&&!audioPlayers[1].sound.paused,'exclusive play');
  await buttons[1].onclick();
  check(audioPlayers[1].sound.paused,'pause');
"""
    suffix = """
  check(document.documentElement.scrollWidth<=innerWidth,'overflow after interaction');
  end('PASS_BROWSER');
 }catch(e){end('FAIL_BROWSER '+e.message+' '+e.stack)}
})();
</script></body>
"""
    with tempfile.TemporaryDirectory(dir=ROOT/'.cache') as profile, tempfile.NamedTemporaryFile(
            mode='w', dir=page.parent, suffix='.html') as temp:
        temp.write(page.read_text().replace('</body>', prefix+checks+suffix))
        temp.flush()
        # Desktop Chrome clamps narrow window sizes. Force the actual layout viewport
        # in an iframe, and keep the source file relative to its playable audio.
        wrapper = Path(profile)/'viewport.html'
        wrapper.write_text('''<!doctype html><body>
<script>addEventListener('message',e=>{
 if(e.source===document.querySelector('iframe')?.contentWindow)document.body.replaceChildren(e.data);
});</script>''' + f'<iframe width="{width}" height="900" name="{width}" allow="autoplay" '
              f'src="{Path(temp.name).as_uri()}"></iframe>')
        args = [str(chrome),'--headless','--disable-extensions','--no-first-run','--disable-background-networking',
                '--disable-gpu','--mute-audio','--no-default-browser-check','--force-prefers-reduced-motion',
                '--autoplay-policy=no-user-gesture-required','--user-data-dir='+profile,'--dump-dom',
                '--window-size=1440,980','--virtual-time-budget=15000',wrapper.as_uri()]
        run = subprocess.run(args, capture_output=True, timeout=120)
        # On a busy Mac Chrome may hit a shutdown watchdog *after* dumping
        # the completed document. Require a fresh, clean exit on retry.
        if (run.returncode and b'>PASS_BROWSER</body>' in run.stdout
                and b'Teardown watchdog expired' in run.stderr):
            print('Retrying after Chrome shutdown timeout',page.name,width)
            run = subprocess.run(args, capture_output=True, timeout=120)
        if run.returncode or b'>PASS_BROWSER</body>' not in run.stdout:
            raise AssertionError((page.name, width, run.stdout[-500:], run.stderr[-300:]))
        print('PASS Chrome', page.name, width, 'px')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT, help='Checkout or extracted listening archive')
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    dashboard(root)
    blind(root)
    for path in ('../outside.wav','/absolute.wav','Reports/index.html'):
        try:
            media_path(root,path)
        except ValueError:
            continue
        raise AssertionError(path)
    if args.no_browser:
        return
    chrome = shutil.which('chromium') or shutil.which('google-chrome') or '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    if not Path(chrome).is_file():
        print('No Chrome installation. Skipping optional browser tests.')
        return
    (ROOT/'.cache').mkdir(exist_ok=True)
    for name,checks in [('index',DASHBOARD), ('Upgrade',BLIND)]:
        for width in (1360,360):
            browser(chrome,root/'Reports'/(name+'.html'),checks,width)


if __name__ == '__main__':
    main()
