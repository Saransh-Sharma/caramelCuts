"""Build a portable, offline listening panel from previously scored native runs."""
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from statistics import median
import base64
import json
import math
import time

import numpy as np
import pyloudnorm as pyln
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RATE = 48_000
METER = pyln.Meter(RATE)
TITLES = {'dev_003': 'Start again', 'dev_004': 'The puppy', 'dev_013': 'The harbor',
          'dev_016': 'The generator', 'wrong-car': 'Wrong car'}
PANELS = {'validation': 'Release checks', 'short': 'Exploratory screen', 'long': 'Full script'}
FIELDS = ('warm_rtf', 'first_pcm_ms', 'min_preroll_ms', 'speaker_cosine', 'utmos')


def verify_summary(data):
    """Reject incomplete or mismatched summaries instead of silently pooling panels."""
    groups = defaultdict(list)
    for row in data['records']:
        groups[row['model'], row['schedule'], row['mode']].append(row)
    for group in data['summary']:
        rows = groups.pop((group['model'], group['schedule'], group['mode']))
        totals = dict(n=len(rows), failed=sum(bool(r.get('failure') or r.get('capped')) for r in rows))
        for key in ('edits', 'words', 'verbatim_edits', 'verbatim_words'):
            totals[key] = sum(r['n_' + key if key in ('edits', 'words') else key] for r in rows)
        for key in FIELDS:
            values = [r.get(key) for r in rows]
            totals[key] = median(values) if None not in values else None
        if any(group[key] != value for key, value in totals.items()):
            raise ValueError(f'Inconsistent summary for {group["model"]}, {group["schedule"]}')
    if groups:
        raise ValueError('One or more summary rows are missing.')


def encode(row, target, assets):
    """Apply constant gain before encoding so browser volume cannot change the match."""
    raw = (ROOT / row['wav']).read_bytes()
    if sha256(raw).hexdigest() != row['wav_sha256']:
        raise ValueError(f'Unverified source {row["wav"]}')
    pcm, hz = sf.read(BytesIO(raw), dtype='float64')
    if (hz != RATE or pcm.ndim != 1 or len(pcm) != round(RATE * row['duration'])
            or not np.isfinite(pcm).all()):
        raise ValueError(f'Invalid waveform {row["wav"]}')
    gain = target - row['lufs']
    # Recheck the quantized audio. The absolute gate in the loudness meter
    # can admit or drop a very quiet block after gain adjustment.
    for _ in range(3):
        scaled = np.rint(pcm * (32768 * 10 ** (gain / 20)))
        peak = float(abs(scaled).max()) / 32768
        if not 0 < peak <= 10 ** (-1 / 20):
            raise ValueError(f'Insufficient sample headroom for {row["wav"]}')
        measured = float(METER.integrated_loudness(scaled / 32768))
        if math.isfinite(measured) and abs(measured - target) < .02:
            break
        gain += target - measured
    else:
        raise ValueError(f'Could not match {row["wav"]}')
    audio = BytesIO()
    sf.write(audio, scaled.astype(np.int16), RATE, format='FLAC', subtype='PCM_16')
    content = audio.getvalue()
    compressed, rate = sf.read(BytesIO(content), dtype='int16')
    if rate != RATE or not np.array_equal(compressed, scaled):
        raise ValueError('Embedded audio failed the lossless round trip.')
    key = sha256(content).hexdigest()[:24]
    assets[key] = base64.b64encode(content).decode('ascii')
    columns = np.abs(scaled[:len(scaled)//96*96]).reshape(96, -1).max(axis=1)
    bars = np.rint(42 * (columns / columns.max()) ** .60).astype(int).tolist()
    return {k: row[k] for k in ('model', 'schedule', 'steps', 'transcript', 'n_edits', 'n_words',
                                'verbatim_edits', 'verbatim_words', 'duration')} | dict(
        key=key, bars=bars, level=round(measured, 2), peak=round(20 * math.log10(peak), 2))


def panel(name, assets):
    path = HERE / f'native-{name}.json'
    data = json.loads(path.read_text())
    if data['panel'] != name or len({r['binary'] for r in data['records']}) != 1:
        raise ValueError(f'Unexpected source or mixed binaries in {path}')
    verify_summary(data)
    takes = defaultdict(dict)
    for r in data['records']:
        if r.get('failure') or r.get('capped'):
            continue
        key = (r['id'], r['text'], r['voice'], r['mode'], r['seed'])
        condition = (r['model'], r['schedule'])
        if condition in takes[key]:
            raise ValueError(f'Duplicate condition in {path}')
        takes[key][condition] = r
    groups = []
    for (pid, text, voice, mode, seed), available in sorted(takes.items()):
        if len(available) < 2:
            continue
        target = min(-20., *(r['lufs'] - r['peak_dbfs'] - 1.25 for r in available.values()))
        clips = {key: encode(row, target, assets) for key, row in available.items()}
        baseline = ('Balanced-4D', 'reference')
        original = ('Original', 'reference')
        plus = ('Balanced-4DPlus', 'reference')
        comparisons = []
        # Prefer a same-schedule comparison in the current release screen.
        for a, b in [(baseline, plus), (original, baseline), (original, plus),
                     (original, ('Balanced-5', 'reference')), (original, ('Lite-Adaptive', 'reference')),
                     (baseline, ('Balanced-4D', 'fast')), (baseline, ('Balanced-4D', 'sprint'))]:
            if a in clips and b in clips:
                comparisons.append(dict(kind='Package' if a[0] != b[0] else 'Step count',
                                        indices=[list(clips).index(a), list(clips).index(b)]))
        if not comparisons:
            raise ValueError(f'No matched pair for {pid}')
        groups.append(dict(id=pid, title=TITLES.get(pid, pid), voice=voice, mode=mode, seed=seed,
                           target=round(target, 2), text=text, clips=list(clips.values()), pairs=comparisons))
    if not groups:
        raise ValueError(f'No complete matched recordings in {path}')
    return dict(id=name, title=PANELS[name], file=path.name, groups=groups, summary=data['summary'],
                binary=data['records'][0]['binary'][:12], scorer=data['scorer'])


PAGE = r'''<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; media-src blob:; img-src data:">
<title>Caramel 2 · Listening comparison</title>
<style>
:root{--paper:#f8f6ee;--ink:#202b25;--muted:#59665f;--green:#143e32;--line:#d7dbd1;--orange:#aa4b25;--pale:#e4ece3}
*{box-sizing:border-box}html{scroll-padding-top:20px}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1130px,92%);margin:auto;padding-bottom:42px}header,nav,.row,.identity,.tabs,.ctrl,.cardtop,.player,.choices{display:flex;gap:14px;align-items:center}header,.row,.cardtop{justify-content:space-between}
header{height:68px;border-bottom:1px solid var(--line)}.identity{font-weight:700;letter-spacing:-.5px;font-size:18px;gap:9px}.identity svg{color:var(--orange)}nav{gap:22px}a{color:var(--green);font-size:14px;font-weight:550;text-decoration:none}a:hover{text-decoration:underline}
h1,h2,blockquote{font-family:Georgia,"Times New Roman",serif;font-weight:400;line-height:1.1;letter-spacing:-.04em;margin:0}h1{font-size:clamp(38px,5vw,64px)}h2{font-size:clamp(30px,3.2vw,40px)}p{color:var(--muted);margin:8px 0}.intro{padding:32px 0 22px}.intro p{font-size:16px;margin:8px 0 0;max-width:850px}
.kicker,label,.meta{font-size:11px;letter-spacing:1.25px;text-transform:uppercase;font-weight:650}.kicker{color:var(--orange);margin-bottom:10px}.meta{color:var(--muted)}.offline{color:var(--muted);font-size:12px;white-space:nowrap}.offline:before{content:"";background:#44805e;border-radius:50%;display:inline-block;width:7px;height:7px;margin-right:7px}
button,select{appearance:none;font:inherit;color:inherit;cursor:pointer;background:transparent;padding:10px 15px;border-radius:9px;border:1px solid var(--line);font-size:14px;line-height:1.3}button:hover,select:hover{border-color:currentColor}button:focus-visible,select:focus-visible,a:focus-visible,.wave:focus-within,summary:focus-visible{outline:3px solid #db8856;outline-offset:4px}button:disabled{cursor:default;opacity:.66}button,select,.choice{touch-action:manipulation}
.tabs{gap:4px;flex-wrap:wrap}.tabs button{border:0;padding:9px 14px;white-space:nowrap}.tabs button[aria-pressed=true]{background:var(--green);color:#fff}.tabs button:not([aria-pressed=true]):hover{background:var(--pale)}.strip{margin-bottom:13px;flex-wrap:wrap;gap:9px}
#listen{background:var(--green);color:#fbfaf3;border-radius:18px;padding:clamp(18px,3vw,32px)}
.ctrl{display:grid;grid-template-columns:1.4fr 1fr 1fr;gap:18px}label{color:#c4d9ce;display:block;min-width:0}.field{display:block;position:relative;margin-top:5px}.field:after{content:"";pointer-events:none;position:absolute;right:16px;top:calc(50% - 5px);width:7px;height:7px;border:solid #d4e2da;border-width:0 1.5px 1.5px 0;transform:rotate(45deg)}
select{width:100%;color:white;background:#265143;border-color:#537568;padding:11px 30px 11px 13px;font-size:15px;text-overflow:ellipsis}select option{color:#1f3028;background:#fff}
blockquote{margin:25px 0 24px;font-size:clamp(24px,3vw,35px);line-height:1.27;letter-spacing:-.025em;white-space:pre-line;text-wrap:pretty}blockquote.long{font-size:clamp(19px,2vw,24px);line-height:1.45}
.pause{color:#e5d2ad;white-space:nowrap;font:500 .62em -apple-system,sans-serif;letter-spacing:0;vertical-align:middle;border:1px solid #678476;border-radius:6px;padding:2px 5px}
.players{display:grid;grid-template-columns:1fr 1fr;gap:16px}.card{display:flex;flex-direction:column;gap:14px;min-width:0;color:var(--ink);background:#faf9f2;border-radius:12px;padding:18px 20px}
.cardtop{align-items:baseline;gap:10px}.cardtop strong{font-size:17px;letter-spacing:-.3px}.cardtop span,.detail small{color:var(--muted);font-size:13px}.player{gap:12px}.play{display:grid;place-items:center;flex:0 0 46px;width:46px;height:46px;padding:0;border-radius:50%;border:0;color:white;background:var(--green)}.play:hover{background:#2f6655}
.wave{flex:1;position:relative;height:48px;min-width:35px;border-radius:3px}.wave svg,.wave input{position:absolute;inset:0;margin:0;width:100%;height:100%}.wave input{opacity:0;cursor:pointer}.wave svg{color:#9fb3a6}.wave .ink{color:var(--green);clip-path:inset(0 calc(100% - var(--pct,0%)) 0 0)}.timer{font-size:12px;color:var(--muted);white-space:nowrap}
.detail{border-top:1px solid var(--line);padding-top:11px}.detail p{color:var(--ink);margin:5px 0 10px;line-height:1.48}.detail .meta{color:var(--orange)}.actions{margin-top:20px;flex-wrap:wrap;gap:14px}.actions button{border-color:#6b8d80;color:white}.actions .primary{background:#f6edd9;color:var(--green);font-weight:650;border-color:#f6edd9}.actions .primary:hover{background:white}.actions button:hover,.choices button[aria-pressed=true]{border-color:#faf7eb;background:#ffffff18}.choices{gap:5px;flex-wrap:wrap}.choices span{font-size:13px;color:#d8e6dd;margin-right:6px}.choices button{padding:9px 13px}.actions .group{display:flex;gap:8px;flex-wrap:wrap}
#match{font-size:13px;color:#ccded4;margin:12px 0 0}#problem{color:#ffe0b2}#measurements{padding-top:35px}#measurements>.row{flex-wrap:wrap;align-items:flex-end}#sub{font-size:14px;margin:10px 0 15px}
.table{overflow:auto;border:1px solid var(--line);border-radius:11px;background:#fffef9}table{width:100%;border-collapse:collapse;white-space:nowrap;text-align:right;font-size:14px}th,td{padding:12px 11px;border-bottom:1px solid #e5e5dc}th{background:#eeefe6;color:#4d5d53;font-size:12px;font-weight:600}tr:last-child td{border-bottom:0}th:first-child,td:first-child{text-align:left;position:sticky;left:0;background:#fffef9;font-weight:600}th:first-child{background:#eeefe6}td span{color:var(--muted);font-size:12px;font-weight:400;margin-left:8px}tr.picked td{background:#e5efe7}td b{font-size:12px;display:inline-block;min-width:17px;margin-right:7px;background:var(--green);color:#fff;text-align:center;border-radius:4px}.note{font-size:13px}.footline{margin:9px 0 19px;gap:9px;align-items:baseline;flex-wrap:wrap}
#digits{padding:0;color:var(--green);border:0;font-size:13px;font-weight:600;text-decoration:underline;text-underline-offset:3px}
details{border-block:1px solid var(--line);padding:17px 0}summary{font-weight:600;cursor:pointer;color:var(--green)}.explain{display:grid;grid-template-columns:1fr 1fr;gap:9px 32px;font-size:14px}.explain strong{color:var(--ink)}footer{font-size:12px;color:var(--muted);overflow-wrap:anywhere;margin-top:18px}button[hidden],[hidden]{display:none!important}
@media(max-width:800px){.players{grid-template-columns:1fr}.timer{font-size:12px}.offline{display:none}.ctrl{gap:10px}.card{padding:14px 16px;gap:10px}.actions{align-items:flex-start}.identity{font-size:16px}.intro{padding:24px 0 16px}.explain{grid-template-columns:1fr}.tabs button{padding:9px 10px;font-size:13px}}
@media(max-width:590px){header{height:56px}nav{gap:12px}nav a{font-size:13px}nav a:first-child{display:none}.ctrl{grid-template-columns:1fr 1.25fr}label:first-child{grid-column:1/-1}select{font-size:14px}.intro p{font-size:15px}.players{gap:10px}.actions .group{width:100%;justify-content:space-between}.choices span{display:block;width:100%}.actions .group button{flex:1}.tabs{gap:2px}.tabs button{padding:9px 8px}.cardtop strong{font-size:15px}.cardtop span{font-size:12px}.card{padding:14px}.strip{margin-bottom:10px}.meta{font-size:10px}th,td{padding:10px}td:first-child{max-width:150px;white-space:normal}td:first-child span{display:block;margin:4px 0 0}.player{gap:8px}.play{flex-basis:40px;width:40px;height:40px}.timer{font-size:11px}blockquote{margin:20px 0}.field:after{right:12px}main{width:93%}}
</style></head><body><main>
<header><div class="identity"><svg width="28" height="30" viewBox="0 0 28 30" aria-hidden="true"><path d="M2 12v6M8 7v16M14 2v26M20 8v14M26 12v6" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round"/></svg>Caramel Lab</div>
<nav><a href="#listen">Listen</a><a href="#measurements">Measurements</a><a href="#method">Method</a></nav></header>
<div class="intro"><div class="kicker">Caramel 2 &nbsp; / &nbsp; Native Swift on Mac</div><h1>Can you hear the difference?</h1><p>Compare two readings of the same words in the same voice. Listen for missed words, timing and expression, then reveal which version you heard.</p></div>
<div class="row strip"><div id="panels" class="tabs" role="group" aria-label="Recording set"></div><span id="offline" class="offline"></span></div>
<section id="listen" aria-label="Blind listening comparison">
<div class="ctrl">
<label>Passage<span class="field"><select id="prompt"></select></span></label>
<label>Voice<span class="field"><select id="voice"></select></span></label>
<label>Comparison<span class="field"><select id="pair"></select></span></label>
</div><blockquote id="quote"></blockquote>
<div id="players" class="players"></div>
<div class="row actions">
<div class="choices" role="group" aria-label="Preference"><span>Which do you prefer?</span><button data-vote="A">A</button><button data-vote="tie">No preference</button><button data-vote="B">B</button></div>
<div class="group"><button id="shuffle">Shuffle</button><button class="primary" id="reveal">Reveal both</button></div></div>
<p id="match" aria-live="polite"></p><p id="problem" hidden role="alert"></p>
</section>
<section id="measurements">
<div class="row"><div><div id="scope" class="kicker"></div><h2 id="heading">Measurements</h2></div>
<div id="modes" class="tabs" role="group" aria-label="Measurement mode"></div></div>
<p id="sub"></p>
<div class="table" tabindex="0" role="region" aria-label="Scroll for all measurements"><table><thead id="columns"></thead><tbody id="results"></tbody></table></div>
<div class="row footline"><p class="note">Lower RTF means faster synthesis. Edits are word changes over reference words. <span id="overflow" hidden>Scroll across for more columns.</span></p><button id="digits">Show exact values</button></div>
</section>
<details id="method"><summary>How the recordings and measurements were made</summary>
<div class="explain">
<p><strong>Matched recordings.</strong> Within a pair, both versions share the script, voice, seed and Swift executable. The A and B assignments are random. Choosing a preference is optional. It stays on this page until you change the pair or reshuffle.</p>
<p><strong>Listening level.</strong> Each 48 kHz mono clip uses one constant gain. For a given passage and voice, all alternatives in a set share a loudness target at or below −20 LUFS. The embedded 16-bit FLAC files keep at least 1 dB of sample headroom. The metrics use the original WAVs.</p>
<p><strong>Timing.</strong> RTF is generation time divided by audio duration. First PCM measures how long the engine takes to produce its first block of samples. Earliest start is a retrospective lower bound for gap-free playback from the recorded chunk arrivals. Warm medians exclude the first run. The first run supplies the recording. Model loading and sound output are excluded. These are Mac results only.</p>
<p><strong>Recognition.</strong> Whisper transcripts can omit fillers, mishear a word or miss a laugh. Normalized edits use Whisper’s English text rules. Literal edits keep fillers, ignore punctuation and case, and omit pause tags. Counts are totals across the displayed takes.</p>
<p><strong>Quality estimates.</strong> UTMOS predicts perceived quality. Voice similarity is the cosine between speaker embeddings of the take and its matched Original recording. Rounding can place an exact score just above 1. A dash indicates no matched score. Human preferences can differ from these estimates.</p>
<p><strong>Scope.</strong> The short screens reuse four development passages, two voices and one seed. The full script is a separate five-part reading. Keep sets separate because executables and workloads may differ. A small development sample cannot establish overall speech quality.</p>
</div></details>
<footer id="source"></footer>
<noscript>Enable JavaScript to use the embedded listening comparison.</noscript>
</main>
@@AUDIO@@
<script>
const DATA=@@DATA@@;
const $=id=>document.getElementById(id), caps=s=>s[0].toUpperCase()+s.slice(1);
const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n};
const ui={panel:DATA.panels[0],group:null,side:[],players:[],revealed:false,vote:'',mode:'live',exact:false};
const unique=values=>Array.from(new Set(values));
function options(id,items,prior){
 const el=$(id);el.replaceChildren();
 for(const [value,title] of items) el.add(new Option(title,value));
 if(items.some(([k])=>String(k)===prior))el.value=prior;
}
function tabs(id,items,current,handler){
 const parent=$(id);parent.replaceChildren();
 for(const [key,label] of items){
  const b=node('button',label);b.setAttribute('aria-pressed',String(current===key));
  b.onclick=()=>{if(current!==key)handler(key)};parent.append(b)
 }
}
function selectPanel(k){
 ui.panel=DATA.panels.find(p=>p.id===k);
 tabs('panels',DATA.panels.map(p=>[p.id,p.title]),k,selectPanel);
 const rows=ui.panel.groups, ids=unique(rows.map(r=>r.id));
 options('prompt',ids.map(id=>{const g=rows.find(g=>g.id===id);return [id,caps(g.mode)+' · '+g.title]}),$('prompt').value);
 changePrompt();
}
function changePrompt(){
 const voices=ui.panel.groups.filter(g=>g.id===$('prompt').value).map(g=>g.voice);
 options('voice',unique(voices).map(v=>[v,caps(v)]),$('voice').value);changeVoice()
}
function changeVoice(){
 const g=ui.group=ui.panel.groups.find(g=>g.id===$('prompt').value&&g.voice===$('voice').value);
 const counts={};options('pair',g.pairs.map((p,i)=>{
  counts[p.kind]=(counts[p.kind]||0)+1;return [i,p.kind+' · '+counts[p.kind]]
 }),$('pair').value);
 $('quote').classList.toggle('long',g.text.length>200);$('quote').replaceChildren();
 for(const part of g.text.split(/(<p:\d+>)/g)){
  if(part.startsWith('<p:'))$('quote').append(node('span',part.slice(3,-1)+' ms pause','pause'));
  else $('quote').append(document.createTextNode(part))
 }
 shuffle();
}
function stop(){
 for(const p of ui.players){
  p.sound.pause();p.sound.onerror=null;p.sound.removeAttribute('src');p.sound.load();URL.revokeObjectURL(p.url);
 }
 ui.players=[];$('players').replaceChildren()
}
function clock(seconds){return seconds.toFixed(1)+'s'}
function audioUrl(key){
 const str=atob($('sound-'+key).textContent),bytes=new Uint8Array(str.length);
 for(let i=0;i<str.length;i++)bytes[i]=str.charCodeAt(i);
 return URL.createObjectURL(new Blob([bytes],{type:'audio/flac'}))
}
function problem(){
 $('problem').hidden=false;$('problem').textContent='Playback could not start. Open this file in a browser that supports FLAC audio and try again.'
}
function player(record,letter){
 const root=node('article',undefined,'card'),top=node('div',undefined,'cardtop');
 const title=node('strong','Take '+letter),caption=node('span','Identity hidden');
 top.append(title,caption);
 const track=node('div',undefined,'player'),play=node('button',undefined,'play'),wave=node('div',undefined,'wave');
 const timer=node('span',undefined,'timer'),slider=node('input');slider.type='range';slider.min=0;slider.max=1000;slider.value=0;
 slider.setAttribute('aria-label','Seek in take '+letter);
 const bars=record.bars.map((h,i)=>'<rect x="'+(i*4)+'" y="'+(24-Math.max(2,h)/2)+'" height="'+Math.max(2,h)+'" width="2.3" rx="1.1"/>').join('');
 wave.innerHTML=['base','ink'].map(c=>'<svg class="'+c+'" viewBox="0 0 384 48" preserveAspectRatio="none" fill="currentColor" aria-hidden="true">'+bars+'</svg>').join('');
 wave.append(slider);
 const detail=node('div',undefined,'detail');detail.hidden=true;
 const sound=new Audio(),url=audioUrl(record.key);
 sound.preload='metadata';sound.onerror=problem;sound.src=url;
 const icon=()=>{
  play.setAttribute('aria-label',(sound.paused?'Play':'Pause')+' take '+letter);
  play.innerHTML='<svg width="21" height="21" viewBox="0 0 24 24" aria-hidden="true" fill="currentColor"><path d="'+(sound.paused?'M7 4L20 12 7 20Z':'M6 4H10V20H6Z M14 4H18V20H14Z')+'"/></svg>'
 };
 const update=()=>{
  const now=sound.currentTime,pc=Math.max(0,Math.min(1,now/record.duration));
  timer.textContent=clock(now)+' / '+clock(record.duration);
  slider.value=Math.round(pc*1000);slider.setAttribute('aria-valuetext',clock(now)+' of '+clock(record.duration));
  wave.style.setProperty('--pct',(100*pc)+'%')
 };
 sound.onplay=icon;sound.onpause=icon;sound.onended=()=>{icon();update()};
 sound.ontimeupdate=update;sound.onseeked=update;
 play.onclick=async()=>{
  for(const other of ui.players)if(other.sound!==sound)other.sound.pause();
  if(!sound.paused){sound.pause();return}
  if(sound.ended)sound.currentTime=0;
  try{await sound.play()}catch(e){if(e.name!=='AbortError')problem()}
 };
 slider.oninput=()=>{sound.currentTime=record.duration*Number(slider.value)/1000;update()};
 update();icon();track.append(play,wave,timer);root.append(top,track,detail);$('players').append(root);
 return {sound,url,show(){
  title.textContent=letter+' · '+record.model;
  caption.textContent=caps(record.schedule)+' · '+record.steps+' steps';
  detail.hidden=false;detail.replaceChildren(node('div','Whisper transcript','meta'),node('p',record.transcript||'No words recognized.'),
   node('small',record.n_edits+'/'+record.n_words+' normalized edits · '+record.verbatim_edits+'/'+record.verbatim_words+' literal edits'),
   document.createElement('br'),node('small',record.duration.toFixed(2)+' s · '+record.level.toFixed(2)+' LUFS · '+record.peak.toFixed(2)+' dBFS peak'))
 }}
}
function vote(selection){
 ui.vote=selection;
 for(const b of document.querySelectorAll('[data-vote]')){
  b.setAttribute('aria-pressed',String(b.dataset.vote===selection));b.disabled=ui.revealed
 }
 const label=selection==='tie'?'No preference':selection?'You chose '+selection:'';
 const target=ui.group.target.toFixed(2)+' LUFS';
 $('match').textContent=(label?label+' · ':'')+'Level matched at '+target+' · Seed '+ui.group.seed+(ui.revealed?' · Identities revealed':' · Random order')
}
function shuffle(){
 stop();$('problem').hidden=true;ui.revealed=false;ui.mode=ui.group.mode;
 const pair=ui.group.pairs[Number($('pair').value)];
 ui.side=pair.indices.map(i=>ui.group.clips[i]);
 if(crypto.getRandomValues(new Uint8Array(1))[0]&1)ui.side.reverse();
 ui.players=ui.side.map((r,i)=>player(r,'AB'[i]));
 $('reveal').textContent='Reveal both';$('reveal').disabled=false;
 vote('');measurements()
}
function reveal(){
 ui.revealed=true;ui.players.forEach(player=>player.show());vote(ui.vote);
 $('reveal').textContent='Revealed';$('reveal').disabled=true;ui.mode=ui.group.mode;measurements()
}
function showOverflow(){
 const table=document.querySelector('.table');$('overflow').hidden=table.scrollWidth<=table.clientWidth+1
}
window.addEventListener('resize',showOverflow);
function measurements(){
 const p=ui.panel,full=p.id==='long',rows=p.summary.filter(r=>r.mode===ui.mode);
 const schedules=['reference','fast','sprint'],order=['Original','Balanced-4D','Balanced-4DPlus','Balanced-5','Lite-Adaptive'];
 const score=r=>100*schedules.indexOf(r.schedule)+order.indexOf(r.model);
 rows.sort((a,b)=>score(a)-score(b));
 const modes=unique(p.summary.map(r=>r.mode));
 tabs('modes',modes.length<2?[]:modes.map(m=>[m,caps(m)]),ui.mode,key=>{ui.mode=key;measurements()});
 $('scope').textContent=p.title+'  /  Mac only';
 $('heading').textContent=full?'Full reading results':'Warm medians';
 const count=rows.map(r=>r.n).reduce((a,b)=>a+b,0),fail=rows.map(r=>r.failed).reduce((a,b)=>a+b,0);
 $('sub').textContent=(full?'One complete “Wrong car” reading per step count. Five authored lines, one female voice.':
 'Two '+ui.mode+' passages, two voices and one seed per version. '+
 (p.id==='validation'?'Balanced-4DPlus and reduced step counts are experimental.':'Treat this exploratory screen separately from release checks.'))+
 ' '+count+' takes · '+fail+' failed or capped.';
 const header=node('tr');
 for(const label of ['Model / steps',...(full&&ui.revealed?['Audio, s']:['Takes']),'Warm RTF','First PCM, ms','Earliest start, ms','Edits','Literal edits','UTMOS','Voice similarity']){
  const th=node('th',label);th.scope='col';header.append(th)
 }
 $('columns').replaceChildren(header);$('results').replaceChildren();
 const fmt=(n,k)=>n==null?'—':ui.exact?String(n):n.toFixed(k);
 for(const r of rows){
  const match=c=>r.model===c.model&&r.schedule===c.schedule;
  const take=p.groups.find(g=>g.mode===r.mode&&g.clips.some(match))?.clips.find(match);
  const tr=node('tr'),name=node('td');const ix=ui.revealed&&ui.group.mode===ui.mode?ui.side.findIndex(match):-1;
  if(ix>=0){tr.className='picked';name.append(node('b','AB'[ix]))}
  name.append(document.createTextNode(r.model),node('span',caps(r.schedule)+(take?' · '+take.steps:'')));
  tr.append(name);
  for(const value of [full&&ui.revealed?fmt(take?.duration,2):r.n,fmt(r.warm_rtf,4),fmt(r.first_pcm_ms,2),fmt(r.min_preroll_ms,2),
    r.edits+' / '+r.words,r.verbatim_edits+' / '+r.verbatim_words,fmt(r.utmos,3),fmt(r.speaker_cosine,4)]){
   tr.append(node('td',value))
  }
  $('results').append(tr)
 }
 $('digits').textContent=ui.exact?'Round values':'Show exact values';
 showOverflow();
 $('source').textContent='Source file '+p.file+' · Swift binary '+p.binary+' · '+p.scorer;
}
document.querySelector('a[href="#method"]').onclick=()=>{$('method').open=true};
$('digits').onclick=()=>{ui.exact=!ui.exact;measurements()};
$('prompt').onchange=changePrompt;$('voice').onchange=changeVoice;$('pair').onchange=shuffle;
$('reveal').onclick=reveal;$('shuffle').onclick=shuffle;
for(const b of document.querySelectorAll('[data-vote]'))b.onclick=()=>vote(b.dataset.vote);
$('offline').textContent=DATA.count+' distinct recordings · Works offline';
selectPanel(ui.panel.id);
</script></body></html>'''


def main():
    started = time.monotonic()
    assets = {}
    panels = [panel(k, assets) for k in PANELS if k != 'validation' or (HERE / 'native-validation.json').exists()]
    payload = json.dumps(dict(count=len(assets), panels=panels), ensure_ascii=False,
                         separators=(',', ':'), allow_nan=False).replace('<', r'\u003c')
    sounds = '\n'.join(f'<script type="application/octet-stream" id="sound-{key}">{content}</script>'
                       for key, content in assets.items())
    page = PAGE.replace('@@DATA@@', payload).replace('@@AUDIO@@', sounds)
    output = HERE / 'Upgrade.html'
    output.write_text(page, encoding='utf-8')
    print(f'{output.name} · {len(assets)} embedded FLACs · {output.stat().st_size/1e6:.2f} MB · '
          f'{time.monotonic()-started:.1f} s · default {panels[0]["title"]}')


if __name__ == '__main__':
    main()
