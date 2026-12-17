// Local UI primitives shared by both Listening Bench reports.
'use strict';
const $ = id => document.getElementById(id);
const D = JSON.parse($('bench-data').textContent);
const fmt = (n,p=2) => typeof n==='number' && Number.isFinite(n) ? n.toFixed(p) : '—';
const caps = str => str.charAt(0).toUpperCase()+str.slice(1);
const node = (tag,text,cls) => {
  const n=document.createElement(tag);
  if(text!==undefined)n.textContent=text;
  if(cls)n.className=cls;
  return n;
};
function named(id,hash){
  const row=Object.hasOwn(D.catalog,id)?D.catalog[id]:null;
  return row&&row.sha256===hash?row:{id,short:id,name:id,evidence:'Unverified',family:'Unverified'};
}
function options(el,items,preferred){
  el.replaceChildren();
  for(const [key,title] of items)el.add(new Option(title,key));
  if(items.some(([k])=>String(k)===String(preferred)))el.value=preferred;
}
function tabs(el,items,current,onChange){
  el.replaceChildren();
  for(const [key,label] of items){
    const b=node('button',label);
    b.setAttribute('aria-pressed',String(key===current));
    b.onclick=()=>{
      if(key===current)return;
      const i=Array.from(el.children).indexOf(b);
      onChange(key);
      el.children[i]?.focus({preventScroll:true});
    };
    el.append(b);
  }
}
const theme=$('theme');
function chooseTheme(value){
  if(!['light','dark','system'].includes(value))value='system';
  if(value==='system')delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme=value;
  theme.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.value===value)));
  theme.querySelector('summary').setAttribute('aria-label','Appearance, '+value);
}
try{chooseTheme(localStorage.getItem('bb-theme'))}catch{chooseTheme('system')}
for(const btn of theme.querySelectorAll('button'))btn.onclick=()=>{
  chooseTheme(btn.dataset.value);
  try{localStorage.setItem('bb-theme',btn.dataset.value)}catch{}
  theme.open=false;theme.querySelector('summary').focus();
};
document.addEventListener('pointerdown',e=>{if(!theme.contains(e.target))theme.open=false});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&theme.open){theme.open=false;theme.querySelector('summary').focus()}
});
const anchors=Array.from(document.querySelectorAll('nav a[href^="#"]'));
function markCurrent(){
  const candidates=anchors.filter(a=>!a.hidden);
  let active=candidates[0];
  for(const a of candidates){
    const section=$(a.hash.slice(1));
    if(section&&!section.hidden&&section.getBoundingClientRect().top<document.querySelector('header').offsetHeight+40)active=a;
  }
  if(document.documentElement.scrollHeight-innerHeight-scrollY<3)active=candidates.at(-1);
  for(const a of candidates){
    if(a===active)a.setAttribute('aria-current','location');
    else a.removeAttribute('aria-current');
  }
}
addEventListener('scroll',markCurrent,{passive:true});addEventListener('resize',markCurrent);
markCurrent();

const audioPlayers=[];
function clearPlayers(){
  for(const p of audioPlayers){
    p.sound.pause();p.sound.onerror=null;p.sound.removeAttribute('src');p.sound.load();
    if(p.url.startsWith('blob:'))URL.revokeObjectURL(p.url);
  }
  audioPlayers.length=0;
  $('problem').hidden=true;$('players').replaceChildren();
}
function createPlayer(row,position,url,blind=false){
  const maskedLabel='Take '+position;
  const box=node('article',undefined,'player');
  const head=node('div',undefined,'player-head'),identity=node('div');
  const role=node('span',blind?'Identity hidden':position,'caps');
  const title=node('h3',maskedLabel,'player-title'),badge=node('div','','mono');
  identity.append(role,title);head.append(identity,badge);
  const track=node('div',undefined,'wave masked');
  const slider=node('input');slider.type='range';slider.min='0';slider.max='1000';slider.value='0';
  track.append(slider);
  const actions=node('div',undefined,'player-foot'),play=node('button',undefined,'play-control');
  const disc=node('span',undefined,'play-disc'),caption=node('span','','play-label');
  const timer=node('span','','digits'),details=node('div',undefined,'player-caption');
  details.hidden=true;play.append(disc,caption);actions.append(play,timer);box.append(head,track,actions,details);
  $('players').append(box);
  const sound=new Audio();let concealed=blind;
  const seconds=row.duration??row.audio_s;
  const stamp=sec=>Number.isFinite(sec)?sec.toFixed(1)+'s':'—';
  const failed=()=>{
    if(!box.isConnected)return;
    $('problem').textContent='Audio unavailable. Open the complete report folder in a browser with FLAC and WAV playback.';
    $('problem').hidden=false;
  };
  const update=()=>{
    const pc=Math.min(1,Math.max(0,sound.currentTime/seconds));
    slider.value=String(Math.round(pc*1000));
    const desc=concealed?Math.round(pc*100)+'%':stamp(sound.currentTime)+' / '+stamp(seconds);
    timer.textContent=desc;slider.setAttribute('aria-valuetext',desc);
    track.style.setProperty('--pct',(pc*100)+'%');
  };
  const icon=()=>{
    const running=!sound.paused;
    const action=running?'Pause':sound.ended?'Replay':'Play';
    box.classList.toggle('is-playing',running);
    play.setAttribute('aria-label',action+' '+title.textContent);
    caption.textContent=action;
    disc.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor"><path d="'+
      (running?'M6 4h4v16H6zM14 4h4v16h-4z':'M6 3L21 12L6 21Z')+'"/></svg>';
    slider.setAttribute('aria-label','Seek in '+title.textContent);
  };
  function show(){
    concealed=false;
    const info=named(row.model,row.model_hash);
    title.textContent=info.name;
    const source=row.id?.startsWith('swift_')?'Swift on Mac':row.id?.startsWith('evaluation_')?'Mac evaluation':'Mac pilot';
    role.textContent=blind?maskedLabel+' · '+caps(row.schedule)+' · '+row.steps+' steps':position+' · '+source;
    const warnings=[];
    if(['Experimental','Unverified'].includes(info.evidence))warnings.push(info.evidence);
    if(row.cap_hit||row.safety_cutoff)warnings.push('Cut short');
    badge.textContent=warnings.join(' · ')||(!blind?fmt(info.bytes/1e6,2)+' MB':'');
    badge.classList.toggle('warning',warnings.length>0);
    track.classList.remove('masked');
    const bars=row.bars||[];
    const maximum=Math.max(1,...bars);
    const segments=bars.map((h,i)=>{
      const height=Math.max(2,92*h/maximum);
      return '<rect x="'+(i*5)+'" y="'+(50-height/2)+'" width="3" height="'+height+'" rx="1.5"/>';
    }).join('');
    track.insertAdjacentHTML('afterbegin',['base','played'].map(cls=>'<svg aria-hidden="true" class="'+cls+'" viewBox="0 0 '+(bars.length*5)+' 100" preserveAspectRatio="none">'+segments+'</svg>').join(''));
    details.hidden=false;
    if(blind){
      details.append(node('span',row.model+' · '+fmt(row.level)+' LUFS · '+fmt(row.peak)+' dBFS','mono'),
        node('p',row.transcript||'No words recognized.'),
        node('p',row.n_edits+'/'+row.n_words+' normalized edits  ·  '+row.verbatim_edits+'/'+row.verbatim_words+' literal edits','small'));
    }else{
      details.append(node('span',row.model+' · '+fmt(row.rtf,3)+' RTF · '+fmt(row.ttfa_ms,0)+' ms first PCM','mono'));
      const transcript=node('details');
      transcript.append(node('summary','Automatic transcript'),node('p',row.transcript||'No words recognized.'));
      details.append(transcript);
    }
    update();icon();
  }
  sound.onplay=icon;sound.onpause=icon;sound.onended=()=>{icon();update()};
  sound.ontimeupdate=update;sound.onseeked=update;sound.onerror=failed;
  sound.preload='metadata';sound.src=url;
  if(!blind)sound.volume=.55;
  play.onclick=async()=>{
    if(!sound.paused){sound.pause();return}
    for(const other of audioPlayers)if(other.sound!==sound)other.sound.pause();
    if(sound.ended)sound.currentTime=0;
    try{await sound.play()}catch(e){if(e.name!=='AbortError')failed()}
  };
  slider.oninput=()=>{sound.currentTime=seconds*Number(slider.value)/1000;update()};
  if(blind){update();icon()}else show();
  audioPlayers.push({url,sound,show});
}
