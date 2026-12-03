/* City details for the historic atlas. All scenes are deliberately illustrative,
 * not reconstructions of the named marker. Nothing depends on previously drawn frames. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.maphistCityArt = factory();
})(typeof window === 'undefined' ? globalThis : window, function () {
  'use strict';
  const W = 560, H = 320;
  const palettes = {
    bridge: ['#162743', '#755678', '#f2a47f', '#142337', '#5b7792', '#ffdbc4'],
    port: ['#122d48', '#376570', '#9bbfaf', '#112c3c', '#397982', '#bdf0e4'],
    rail: ['#2f243b', '#775767', '#efb382', '#1a2534', '#5d637a', '#ffd7ad'],
    district: ['#1f2443', '#524d7d', '#f1a48d', '#182940', '#646381', '#ffe3b0']
  };
  const clamp = t => Math.max(0, Math.min(1, t));
  const ease = t => clamp(t) * clamp(t) * (3 - 2 * clamp(t));
  const span = (t, a, b) => clamp((t - a) / (b - a));
  const wrap = (v, m) => (v % m + m) % m;
  const noise = i => wrap(Math.sin(i * 527.37 + 41.73) * 43758.5453, 1);
  const seedOf = s => Array.from(String(s||'').slice(0,160)).reduce((h,k)=>(Math.imul(h,33)+k.codePointAt(0))>>>0,13)%101;
  function polygon(c, p, fill) {
    c.fillStyle = fill;
    c.beginPath(); c.moveTo(p[0], p[1]);
    for(let i = 2; i < p.length; i += 2)c.lineTo(p[i], p[i+1]);
    c.closePath(); c.fill();
  }
  function line(c, p, stroke, width=1) {
    c.lineWidth=width;c.strokeStyle=stroke;
    c.beginPath();c.moveTo(p[0],p[1]);for(let i=2;i<p.length;i+=2)c.lineTo(p[i],p[i+1]);c.stroke();
  }
  function disc(c,x,y,r,color) {
    c.beginPath(); c.arc(x,y,r,0,Math.PI*2);c.fillStyle=color;c.fill();
  }
  function rect(c,x,y,w,h,fill) { c.fillStyle=fill;c.fillRect(x,y,w,h); }
  function gradient(c,y0,y1,stops) {
    const g = c.createLinearGradient(0,y0,0,y1); for(const [i,color] of stops)g.addColorStop(i,color);return g;
  }
  function buildings(c,base,step,seed,fill,window,movement,height=70) {
    for(let i=-2;i<Math.ceil(W/step)+2;i++){
      const n=i+seed,x=i*step+movement,wide=step*(.73+noise(n+35)*.5),h=height*(.35+noise(n+17)*.74);
      const y=base-h;rect(c,x,y,wide,h,fill);
      if(noise(n)>.43)polygon(c,[x-3,y,x+wide*.52,y-(8+noise(n+23)*12),x+wide+3,y],fill);
      if(window)for(let yy=y+9;yy<base-3;yy+=10)for(let xx=x+5;xx<x+wide-4;xx+=9)if(noise(n*71+xx*.3+yy*.1)>.47)rect(c,xx,yy,3,4,window);
    }
  }
  function water(c,p,start,t) {
    rect(c,0,start,W,H-start,gradient(c,start,H,[[0,p[4]],[1,p[3]]]));
    for(let i=0;i<36;i++){
      const f=(i/36)**.77,y=start+f*(H-start),x=wrap(i*74+t*(9+f*19),W+95)-65,len=12+f*57*Math.max(.3,noise(i+19));
      rect(c,x,y,len, .45+f*.64, i%4===0 ? '#ffeddb58' : '#a7f0ff27');
      if(i%7===0)rect(c,285+f*26+Math.sin(t*1.9+i)*5,y,16+f*31,1.5,'#ffe5b62f');
    }
  }
  function atmosphere(c,p,t,which,seed) {
    rect(c,0,0,W,H,gradient(c,0,255,[[0,p[0]],[.64,p[1]],[1,p[2]]]));
    const sx=which==='port'?424:which==='district'?390:398,sy=which==='district'?76:112;
    const g=c.createRadialGradient(sx,sy,3,sx,sy,100);g.addColorStop(0,p[5]+'70');g.addColorStop(.45,p[5]+'1e');g.addColorStop(1,p[5]+'00');rect(c,0,0,W,H,g);
    disc(c,sx,sy,which==='district'?16:30,p[5]+'ce');
    if(which==='district')disc(c,sx+8,sy-6,15,p[1]);
    for(let i=0;i<4;i++){
      const x=wrap(i*197+t*(3+i),W+165)-105,y=63+i*22;
      polygon(c,[x,y+3,x+30,y-3,x+83,y,x+106,y+4],p[5]+'18');
    }
    polygon(c,[0,175,52,143,81,160,134,134,211,173,279,155,330,166,391,137,467,177,524,152,560,172,560,239,0,239],p[4]+'b9');
    buildings(c,222,22,42+seed,'#24395264',null,-Math.sin(t*.26)*9,48);
    buildings(c,226,36,27+seed,p[3]+'ab',p[5]+'45',-Math.sin(t*.31)*19,52);
  }
  function people(c,x,y,t,j,s=1) {
    c.save();c.translate(x,y);c.scale(s,s);
    const col=j%3===0?'#f4ae78':j%3===1?'#78d6c7':'#eedcab',step=Math.sin(t*9+j)*2.9;
    disc(c,0,-12,2.4,'#e2b191');
    line(c,[0,-8,0,-3],col,3.6);line(c,[0,-3,-step,2],col,1.5);line(c,[0,-3,step,2],col,1.5);
    c.restore();
  }
  function bridge(c,p,t,year,detail) {
    water(c,p,222,t);
    const arch=detail==='stone'||detail==='arch', archaic=year==null||year<1850, deck=181;
    let arches=[];
    if(arch){
      c.fillStyle='#4f4e61';c.beginPath();c.moveTo(-15,deck);c.lineTo(575,deck);c.lineTo(575,251);
      for(let i=5;i>=1;i--){
        const x=i*93-31, w=67, h=43-(i%2)*3, y=i%2===0?249:253;
        arches.push([x,y,w,h]);
        c.lineTo(x+w,y);c.bezierCurveTo(x+w,y-h,x,y-h,x,y);c.lineTo(x,y);
      }
      c.lineTo(-15,251);c.closePath();c.fill();
      c.strokeStyle='#f6c9a1bb';c.lineWidth=3;
      for(const [x,y,w,h] of arches){c.beginPath();c.moveTo(x,y);c.bezierCurveTo(x,y-h,x+w,y-h,x+w,y);c.stroke();}
      rect(c,-5,deck+7,575,10,'#a48087');
      line(c,[0,212,560,212],'#bd9a9f7a',1);
    }else {
      for(let i=1;i<=4;i++){const x=i*130-30;polygon(c,[x-3,187,x+17,187,x+23,253,x-8,253],'#4d576b');line(c,[x+11,186,x+15,250],'#e6c29e75',1.5);}
    }
    rect(c,0,deck-3,W,8,'#443f53');rect(c,0,deck-5,W,2,'#ffd8aa');
    for(let i=0;i<9;i++){
      const x=wrap(i*64+4+t*(i%2?-14:19),W+45)-22;
      if(!archaic&&i%3===0){
        rect(c,x-12,deck-11,25,5,i%2?'#6e879f':'#927487');
        polygon(c,[x-10,deck-11,x-6,deck-16,x+7,deck-16,x+10,deck-11],'#bdbbbc');
        disc(c,x-7,deck-5,2,'#212b45');disc(c,x+7,deck-5,2,'#212b45');
      }else people(c,x,deck-6,t,i,.66+(i%3)*.09);
    }
    for(let i=0;i<11;i++){
      const x=i*54+13;line(c,[x,deck-4,x,deck-22],p[3],1.6);disc(c,x,deck-23,2.3,p[5]);
    }
  }
  function cargo(c,x,y,s,fill='#bca37a') {
    rect(c,x,y,s,s,fill);line(c,[x,y+s,x+s,y,x+s,y+s,x,y+s,x,y], '#493b31',.8);
    line(c,[x+1,y+1,x+s-1,y+s-1], '#493b31',.8);
  }
  function port(c,p,t,u,year,detail) {
    const modern=year!=null && year>=1890 && ['modern','iron'].includes(detail);
    water(c,p,228,t);
    polygon(c,[285,222,560,220,560,258,252,258,238,244], '#918077');
    polygon(c,[271,246,560,243,560,259,252,259], '#4a454d');
    line(c,[243,245,560,242],p[5]+'96',1.8);
    for(let i=0;i<9;i++){
      const x=267+i*31;rect(c,x,245,4,22,'#495662');rect(c,x-1,242,7,4,'#d2ab88');
      if(i%2===0)cargo(c,x+11,227,11,i%3===0?'#ad865f':'#c2a878');
    }
    const k=ease(span(u,.03,.69)), bx=31+178*k, by=254+Math.sin(t*2.7)*1.5;
    for(let i=0;i<5;i++)line(c,[bx-23-i*17,by+2+i*.7,bx+7-i*15,by+6+i*.7], '#d3e6df55',.9);
    c.save();c.translate(bx,by);
    polygon(c,[-47,-16,45,-16,31,0,-28,0],'#2b4453');
    line(c,[-44,-16,42,-16],p[5],2);
    if(modern){rect(c,-14,-29,31,12,'#e4d0ae');rect(c,0,-45,8,17,'#3d4652');for(let i=0;i<4;i++)rect(c,-11+i*6,-25,3,4,'#3b535c');}
    else {
      line(c,[0,-16,0,-82], '#615046',2.5);
      polygon(c,[0,-76,32,-33,-1,-33],'#f6deaa');
      line(c,[1,-74,-20,-22,1,-20,36,-21], '#e5deb1af',.8);
    }
    cargo(c,-23,-27,10);cargo(c,20,-27,10);c.restore();
    for(let i=0;i<3;i++)people(c,308+wrap(i*64+t*16,229),239,t,i,.58);
    if(modern){
      const px=369, top=124, arm=40+27*Math.sin(u*1.67);
      line(c,[px,232,px,top,px-arm,top+20], '#edc998',4);
      line(c,[px,135,px-36,230,px+17,230,px,135], '#393e4a',1.7);
      const q=11+45*(1-ease(span(u,.48,.9)));
      line(c,[px-arm,top+20,px-arm,top+20+q], '#ffe3b5',1);cargo(c,px-arm-5,top+20+q,11);
    }
  }
  function rail(c,p,t,u,year,detail) {
    const early=year==null||year<1930||detail==='steam'||detail==='wood';
    polygon(c,[0,219,560,219,560,H,0,H],'#3b4057');
    polygon(c,[0,250,560,250,560,266,0,266], '#6a656b');
    for(let x=-10;x<570;x+=20)polygon(c,[x,264,x+13,264,x+27,282,x+14,282], '#83716b');
    line(c,[0,265,560,265], '#ddc29f',2.4);line(c,[0,278,560,278], '#ddbfa5',2.4);
    polygon(c,[76,141,262,133,357,162,174,171], '#ded0c4');
    polygon(c,[76,141,174,171,174,178,76,149], '#7f7487');
    polygon(c,[174,171,357,162,357,170,174,178], '#53566d');
    for(const x of [174,253,339]){rect(c,x,173,4,55,'#8b858f');rect(c,x-1,216,6,13,'#e1b899');}
    for(let i=0;i<5;i++)people(c,188+i*34+(i%2?17*ease(u):0),223,t,i,.78);
    const x=-75+390*ease(span(u,.015,.86)), y=252;
    c.save();c.translate(x,y);
    if(early) {
      polygon(c,[-22,-5,-22,-25,-12,-32,38,-32,46,-21,46,-6], '#35586b');
      rect(c,-20,-53,23,30,'#456f7c');rect(c,-24,-55,31,4,'#e5b88b');
      rect(c,-15,-49,12,11,'#ffc986');rect(c,32,-50,7,19,'#3a4d62');
      for(let i=0;i<5;i++){
        const f=wrap(t*.76+i/5,1);disc(c,36-f*63,-52-f*48,3+f*12,'#ffedd6'+Math.round((1-f)*80).toString(16).padStart(2,'0'));
      }
    }else{
      polygon(c,[-23,-6,-23,-39,32,-39,49,-24,49,-6],'#4a7184');
      line(c,[-23,-13,49,-13],'#ecbc87',2);
      for(let i=0;i<5;i++)rect(c,-15+i*8,-32,6,8,'#e9ccaf');
    }
    disc(c,43,-22,2.8,'#ffdeaa');
    for(let i=0;i<4;i++){
      const bx=-28-i*54;
      rect(c,bx-54,-31,52,24,i%2===0?'#587282':'#67668b');
      line(c,[bx-54,-32,bx-3,-32], '#e3b896',1.6);
      for(let j=0;j<5;j++)rect(c,bx-48+j*9,-26,5,8,'#f6d5a3');
      disc(c,bx-12,-4,4,'#27374a');disc(c,bx-44,-4,4,'#27374a');
    }
    for(const bx of [-11,12,33]){
      disc(c,bx,-4,5,'#243746');disc(c,bx,-4,1.75,'#cdac89');
    }
    c.restore();
  }
  function district(c,p,t,u,year,detail,seed) {
    const center=282+Math.sin(t*.42)*10, horizon=202, market=detail==='market';
    polygon(c,[0,223,center-16,horizon,center+16,horizon,560,227,560,H,0,H],'#2b344d');
    polygon(c,[210,H,center-12,horizon,center+12,horizon,355,H], '#515067');
    line(c,[192,H,center-13,horizon,367,H], '#eaa9a86e',1.5);
    const modern=Number.isFinite(year)&&year>=1920&&detail!=='old';
    for(let side=0;side<2;side++)for(let j=0;j<10;j++){
      const f=1-((9-j)/9)*.84, xf=center+(side?1:-1)*f*276, y=horizon+f*74, wide=(29+noise(j*11+side+seed)*35)*f, high=(32+noise(j*4+side+20+seed)*(modern?125:80))*f;
      const walls=side?'#464762':'#57506a', depth=side?21*f:-20*f;
      polygon(c,[xf,y-high,xf+wide,y-high,xf+wide,y,xf,y],walls);
      polygon(c,[xf+wide,y-high,xf+wide+depth,y-high+17*f,xf+wide+depth,y+7*f,xf+wide,y], '#262d47');
      if(!modern&&j%3!==0)polygon(c,[xf-3,y-high,xf+wide*.45,y-high-19*f,xf+wide+3,y-high], '#855f73');
      for(let z=0;z<Math.max(2,high/12);z++)for(let k=0;k<3;k++){
        if(noise(j*7+z*47+k*(side+1))<.35 && u<.56)continue;
        const lx=xf+4*f+(wide-6*f)*k/3, ly=y-high+8*f+z*10*f;
        if(ly+5*f<y&&lx+4*f<xf+wide)rect(c,lx,ly,Math.max(1,5*f),6*f,(j+z)%3===0?p[5]:'#c58585');
      }
    }
    for(let i=0;i<7;i++){
      const f=wrap(i*.149+t*.052,1),x=center+(i%2?1:-1)*(.45+noise(i+23))*f*60;
      people(c,x,205+f*105,t,i,.48+f*.97);
    }
    if(market)for(let i=0;i<3;i++){
      const x=76+i*34,y=241+i*7;
      line(c,[x-10,y+24,x-10,y,x+14,y,x+14,y+24],'#534863',1.7);
      polygon(c,[x-15,y+4,x-9,y-2,x+13,y-2,x+20,y+4],i%2?'#e5a994':'#a1cbb8');
    }
    else for(let i=0;i<4;i++){
      const x=center+(-1)**i*(36+i*15), y=230+i*18;
      line(c,[x,y,x,y-22-i*2], '#25314a',1.8);
      const g=c.createRadialGradient(x,y-23-i*2,0,x,y-23-i*2,17);g.addColorStop(0,'#ffd799a0');g.addColorStop(1,'#ffcb8000');rect(c,x-17,y-40-i*2,34,34,g);
      disc(c,x,y-23-i*2,2,'#ffe5a3');
    }
  }
  const variants = { bridge, port, rail, district };
  function draw(c,o={}) {
    const variant=o.variant, paint=Object.hasOwn(variants,variant)?variants[variant]:null;
    const {x=0,y=0,w=W,h=H}=o;
    if(!c||!paint||![x,y,w,h].every(Number.isFinite)||w<=0||h<=0)return false;
    const t=Number.isFinite(o.t)?o.t:0,u=Number.isFinite(o.u)?clamp(o.u):wrap(t*.25,1),theme=o.theme,year=Number.isFinite(o.year)?o.year:null;
    const p=palettes[variant], detail=typeof o.detail==='string'?o.detail:o.detail?.form, seed=seedOf(o.title||o.detail?.context);
    c.save();
    c.translate(x,y);
    c.beginPath(); c.roundRect(0,0,w,h,Math.min(w,h)*.055);c.clip();
    c.scale(w/W,h/H);
    c.lineJoin='round';c.lineCap='round';
    atmosphere(c,p,t,variant,seed);
    if(variant==='bridge')paint(c,p,t,year,detail);
    else paint(c,p,t,u,year,detail,seed);
    if(theme==='docu')rect(c,0,0,W,H,'#10192d20');
    const vignette=c.createRadialGradient(W*.5,H*.47,96,W*.5,H*.49,340);
    vignette.addColorStop(0,'#080e1a00');vignette.addColorStop(1,'#090f2188');rect(c,0,0,W,H,vignette);
    // Top and bottom fades leave space for host-drawn labels.
    rect(c,0,0,W,55,gradient(c,0,55,[[0,'#111728c9'],[1,'#11172800']]));
    rect(c,0,H-48,W,48,gradient(c,H-48,H,[[0,'#11172800'],[1,'#111728e6']]));
    c.restore();
    return true;
  }
  return { draw };
});
