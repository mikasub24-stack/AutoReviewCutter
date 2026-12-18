'use strict';

// Plan a short recognition shot only for a named person already on set and
// present in the script. Never introduce cast or alter events, blocking,
// costume, narration, subtitles or the user's scripted camera.
const norm = s => String(s||'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
const ROLE = /^(officer|commander|general|king|leader)$/i;
const GENERIC = new Set(['a','an','the','captain','commander','officer','sergeant','soldier','lieutenant','general','king','medic','persian','macedonian','british','german','american','french','his','her','nameless','unknown','unnamed','local','young','older','troop','civilian','unit']);
const SAFE = new Set(['stand','walk','point','offer','hold_letter','wave','sit','kneel']);
function plainLabel(s){
  const q=String(s||'').trim().replace(/^(?:General|Commander|King|Officer)\s+/i,'');
  const m=q.match(/^([A-Z][a-z]{2,}(?:[ '-][A-Z][a-z]{2,}){0,2})/);
  if(!m)return '';
  const first=norm(m[1]).split(' ')[0];
  if(GENERIC.has(first))return '';
  return m[1].slice(0,40);
}
function leadNames(script){
  const names=new Map(), firsts=new Map();
  for(const a of script?.cast||[]){
    if(!ROLE.test(a?.role||'')||typeof a.id!=='string')continue;
    const name=plainLabel(a.name||a.note);if(!name)continue;
    const first=norm(name).split(' ')[0];
    names.set(a.id,{name,alias:[norm(name)],first});firsts.set(first,(firsts.get(first)||0)+1);
  }
  for(const row of names.values())if(firsts.get(row.first)===1&&!row.alias.includes(row.first))row.alias.push(row.first);
  return names;
}
const mentions=(text,lead) => lead.alias.some(a=>(' '+norm(text)+' ').includes(' '+a+' '));
function planLeadPortraits(timeline,script){
  if(!timeline?.era||!Array.isArray(timeline.scenes))return [];
  const known=leadNames(script), planned=[];
  let lastEnd=-Infinity; const prior=new Map();
  for(const [i,s] of timeline.scenes.entries()){
    const ns=s.nativeStage,dur=s.t1-s.t0;
    if(!ns||!Number.isFinite(dur)||dur<2.25)continue;
    const present=(s.actors||[]).flatMap(a=>ROLE.test(a?.role||'')&&known.has(a.id)?[[a.id,known.get(a.id)]]:[]);
    if(!present.length)continue;
    if(timeline.era==='ancient')s.namedOfficerLook=Object.fromEntries(present.map(([id],j)=>{
      const a=s.actors.find(x=>x.id===id), swatch=a?.side==='b' ? ['#7b3630','#866843'] : ['#4b445f','#535e64'];
      return [id,swatch[[...known.keys()].indexOf(id)%2]];
    }));
    if(ns.cameraMode==='script')continue;
    const caps=(s.captions||[]).filter(c=>Number.isFinite(c.t0)&&c.t0>=s.t0-.05&&c.t0<s.t1);
    const title=timeline.eras?.[i]?.title||script.scenes?.[i]?.title||'';
    const picks=[];
    for(const [id,lead] of present){
      const first=caps.find(c=>mentions(c.text,lead));
      if(!first&&!mentions(title,lead))continue;
      const start=Math.max(s.t0+.22,(first?.t0??s.t0+.45));
      const stop=Math.min(s.t1-.24,start+3);
      if(stop-start<1.75||start-lastEnd<6||start-(prior.get(id)??-Infinity)<29)continue;
      // When the raw data already has explicit native keyframes, don't
      // request a portrait while the visible actor is engaged or absent.
      const keys=ns.blocking?.[id];
      if(Array.isArray(keys)&&keys.length){
        const mid=(.5*(start+stop)-s.t0)/dur*100;
        const action=keys.filter(k=>Number.isFinite(k.p)&&k.p<=mid).at(-1)??keys[0];
        if(action?.pose&&!SAFE.has(action.pose))continue;
      }
      picks.push({id,name:lead.name,t0:+start.toFixed(3),t1:+stop.toFixed(3),fromTitle:!first,scene:i+1});
    }
    picks.sort((a,b)=>Number(a.fromTitle)-Number(b.fromTitle)||a.t0-b.t0||a.id.localeCompare(b.id));
    const pick=picks[0];
    if(pick){s.namedPortrait=pick;planned.push(pick);lastEnd=pick.t1;prior.set(pick.id,pick.t1);}
  }
  return planned;
}

module.exports={planLeadPortraits,leadNames};
