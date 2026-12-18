'use strict';

// Non-verbal fallback only. Quiet air and ordinary walking; no combat sound
// generation or changes to the renderer's scripted positions and timing.
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const hash = s => { let h=2166136261; for(const c of String(s)) h=Math.imul(h^c.charCodeAt(0),16777619); return h>>>0; };
const rngOf = seed => { let s=seed||1; return () => ((s=(Math.imul(s,1664525)+1013904223)>>>0)/4294967296)*2-1; };
const folded = s => String(s||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d');
const xyz = v => Array.isArray(v) && v.length===3 && v.every(Number.isFinite);
function sceneAir(sc, tl) {
  const place=folded([sc.place,sc.title].filter(Boolean).join(' '));
  const weather=folded([sc.war?.weather,sc.weather,tl.weather].filter(Boolean).join(' '));
  const room=/warroom|interior|\b(room|indoor|inside|cellar|treasury|hall|tent|hut|cabin|house|cave|warehouse)\b|\b(nha kho|trong nha|phong|kho bau)\b/.test(place);
  const exposed=/mountain|ridge|plateau|zagros|\bpass\b|cao nguyen|\bdeo\b|\bnui\b|coast|desert|snow|winter/.test(place+' '+weather);
  const rain=!room && /rain|drizzle|storm|shower|\bmua\b/.test(weather);
  return { room, exposed, rain, stony:room || /stone|rock|pav|treasury|\bda\b/.test(place), place: sc.place, tod: sc.tod };
}

function fallbackCues(timeline, events=[]) {
  const out=[];
  for(const [i,sc] of (timeline.scenes||[]).entries()){
    const a=Number(sc.t0), b=Number(sc.t1), dur=b-a;
    if(!Number.isFinite(a) || !Number.isFinite(b) || a<0 || !(dur>0)) continue;
    const air=sceneAir(sc,timeline);
    out.push({kind:'sceneAir',t:a,seconds:dur,...air,gain:1,seed:hash(timeline.visualSeed+'|air|'+i)});
    // Native renderer emits ordinary footsteps at gain .42. Reject weak cues
    // repurposed elsewhere as generic gestures and don't duplicate close cues.
    let last=-Infinity;
    const native=(events||[]).filter(e=>e?.kind==='steps'&&Number.isFinite(e.t)&&e.t>=a&&e.t<b&&Number(e.gain??1)>=.25).sort((x,y)=>x.t-y.t);
    if(native.length){
      for(const e of native)if(e.t-last>=.23){last=e.t;out.push({kind:'sceneFoot',t:e.t,seconds:Math.min(.25,b-e.t),pan:clamp(Number(e.pan)||0,-.7,.7),stony:air.stony,gain:.8,seed:hash(i+'|foot|'+e.t)});}
      continue;
    }
    const shots=[];
    // No guessed walk from narration or other actions. Use only two explicit
    // metric keyframes bracketing an ordinary walk in actor blocking.
    for(const keys of Object.values(sc.nativeStage?.blocking||{})){
      if(!Array.isArray(keys)) continue;
      for(let j=1;j<keys.length;j++){
        const u=keys[j-1],v=keys[j];
        if(u?.pose!=='walk'||!xyz(u.at)||!xyz(v?.at)||!Number.isFinite(u.p)||!Number.isFinite(v.p)||u.p<0||v.p>100) continue;
        const t0=a+u.p/100*dur,t1=a+v.p/100*dur,dt=t1-t0,dist=Math.hypot(v.at[0]-u.at[0],v.at[2]-u.at[2]);
        if(dt<.26 || dist<.22 || dist/dt>3.2)continue;
        const stride=clamp(.61/dist*dt,.39,.78);
        for(let t=t0+Math.min(.18,dt*.25);t<t1-.08;t+=stride)shots.push(t);
      }
    }
    shots.sort((x,y)=>x-y);
    for(const t of shots)if(t-last>=.25&&t<b){last=t;out.push({kind:'sceneFoot',t,seconds:Math.min(.25,b-t),pan:0,stony:air.stony,gain:.64,seed:hash(i+'|walk|'+t)});}
  }
  return out;
}

function renderFallback(cue,L,R,rate) {
  if(cue.kind!=='sceneAir'&&cue.kind!=='sceneFoot')return false;
  const start=Math.floor(cue.t*rate),n=Math.min(L.length-start,Math.ceil(cue.seconds*rate));
  if(start<0 || !(n>0))return false;
  const rn=rngOf(cue.seed);const step=cue.kind==='sceneFoot';
  const gain=clamp(Number(cue.gain)||0,0,1);
  const pan=clamp(Number(cue.pan)||0,-.7,.7), gl=Math.sqrt(1-pan),gr=Math.sqrt(1+pan);
  const a1=1-Math.exp(-2*Math.PI*(step?130:cue.room?310:860)/rate);
  const a2=1-Math.exp(-2*Math.PI*(step?1900:cue.room?760:2480)/rate);
  const slew=1-Math.exp(-2*Math.PI*(step?38:cue.room?76:112)/rate);
  const fade=step ? Math.round(.018*rate):Math.max(1,Math.min(Math.round(.30*rate),Math.floor(n/2)));
  const f0=rn()*Math.PI, f1=rn()*Math.PI, depth=cue.room?.12:.45;
  let low=0, high=0, drift=0, right=0, swell=1, taper=1;
  const a=step ? .136 : cue.room?.012:cue.exposed?.051:.032;
  for(let i=0;i<n;i++){
    const t=i/rate,z=rn(),zz=rn();low+=a1*(z-low);high+=a2*(z-high);drift+=slew*(z-drift);right+=a2*(zz-right);
    let val,side=0;
    if(step){
      const env=Math.min(1,t/.008)*Math.exp(-t/(cue.stony?.058:.045));
      val=((low-drift)*(cue.stony?.58:.92)+(high-low)*(cue.stony?.9:.62))*env;
      val*=Math.min(1,(n-i)/fade);
    }else{
      if(!(i&127)){swell=1+depth*(.64*Math.sin(f0+t*1.13)+.36*Math.sin(f1+t*2.39));taper=Math.min(1,i/fade,(n-i)/fade);}
      val=(low-drift+(high-low)*(cue.rain?.6:.23))*swell*taper;
      side=right*.23*taper;
    }
    L[start+i]+=(val*gl+side)*a*gain;R[start+i]+=(val*gr-side)*a*gain;
  }
  return gain>0;
}

module.exports={fallbackCues,renderFallback,sceneAir};
