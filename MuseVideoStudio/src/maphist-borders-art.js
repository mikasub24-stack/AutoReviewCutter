// Standalone schematic inset: a real before/after owner record, not an invented boundary.
(function(root,factory){
  if(typeof module==='object'&&module.exports)module.exports=factory();
  else root.maphistBordersArt=factory();
})(typeof globalThis==='object'?globalThis:this,function(){
  'use strict';
  const lim=(v,a,b)=>Math.min(b,Math.max(a,v)),str=(v,n=96)=>String(v??'').replace(/[\u0000-\u001f]+/g,' ').trim().slice(0,n);
  const paint=(v,otherwise)=>/^#[0-9a-f]{6}$/i.test(v||'')?v:otherwise;
  const palette={
    vi:{change:'HỒ SƠ BIÊN GIỚI',before:'TRƯỚC',after:'SAU',treaty:'VĂN KIỆN',art:'Minh họa, không phải bản gốc',unknown:'Chưa có dữ liệu',bce:'TCN',more:'mục khác'},
    en:{change:'BORDER RECORD',before:'BEFORE',after:'AFTER',treaty:'AGREEMENT',art:'Illustration · not original',unknown:'No data',bce:'BCE',more:'more'}
  };
  function rounded(c,x,y,w,h,r=0){
    c.beginPath();c.roundRect(x,y,w,h,lim(r,0,Math.min(w,h)/2));
  }
  function box(c,x,y,w,h,color,r=0){c.fillStyle=color;rounded(c,x,y,w,h,r);c.fill();}
  function line(c,x,y,x2,y2,color,width=1){
    c.strokeStyle=color;c.lineWidth=width;c.beginPath();c.moveTo(x,y);c.lineTo(x2,y2);c.stroke();
  }
  function txt(c,label,x,y,limit,size,opts={}){
    label=str(label,110);if(!label||limit<=0)return;
    c.fillStyle=opts.color||'#f6ead9';c.textBaseline='middle';c.textAlign=opts.align||'left';
    const family=opts.serif?'Georgia, serif':'system-ui,sans-serif',weight=opts.weight||700;
    c.font=weight+' '+size+'px '+family;
    if(c.measureText(label).width>limit){
      const all=Array.from(label);while(all.length&&c.measureText(all.join('')+'…').width>limit)all.pop();
      label=all.length?all.join('')+'…':'';
    }
    if(label)c.fillText(label,x,y);
  }
  function arrow(c,x,y,w,k,color){
    line(c,x,y,x+w*k,y,color,1.7);
    if(k>.75){line(c,x+w*k-4,y-4,x+w*k,y,color,1.7);line(c,x+w*k-4,y+4,x+w*k,y,color,1.7);}
  }
  const ease=v=>1-(1-lim(v,0,1))**3;
  function years(v,d){
    if(v==null||v==='')return '';
    const n=Number(v);return Number.isFinite(n)?(n<0?`${Math.abs(Math.trunc(n))} ${d.bce}`:String(Math.trunc(n))):str(v,18);
  }
  function documentStack(c,{x,y,w,h,t,u}){
    const m=ease(u*2.1);
    c.save();c.translate(x+w*.5,y+h*.5);c.rotate(-.07+.021*Math.sin(t*.85));c.translate(-w*.5,-h*.5);
    box(c,18+8*m,17,w-29,h-22,'#353b40',4);
    box(c,10,8,w-25,h-16,'#ac9880',4);
    const g=c.createLinearGradient(0,0,w,h);g.addColorStop(0,'#fff0ce');g.addColorStop(1,'#bfa582');
    box(c,0,0,w-22,h-11,g,4);
    const r=w-22;
    line(c,8,7,r-8,7,'#aa805e');line(c,8,h-19,r-8,h-19,'#aa805e');
    for(let k=0;k<5;k++)line(c,10,14+5*k,10+(r-21)*[.70,.94,.85,.8,.62][k],'#937c61',1);
    // An abstract ribbon tab only; deliberately no seal, signature, text or claimed primary source.
    c.fillStyle='#7b4743';c.beginPath();c.moveTo(r-19,5);c.lineTo(r-10,5);c.lineTo(r-10,h*.55);c.lineTo(r-14.5,h*.47);c.lineTo(r-19,h*.55);c.closePath();c.fill();
    c.restore();
  }
  function draw(c,opt={}){
    if(!c)return false;
    const {x=0,y=0,w,h,variant='change',lang='en',t=0,u=1,detail={},title='',label=''}=opt;
    if(![x,y,w,h].every(Number.isFinite)||w<30||h<18)return false;
    const info=detail||{}, d=palette[String(lang).toLowerCase().split('-')[0]]||palette.en;
    const changes=Array.isArray(info.changes)?info.changes.filter(r=>r&&str(r.region)&&str(r.before)!==str(r.after)):[];
    const treaty=variant==='treaty';
    if(!changes.length&&!treaty)return false;
    const P=lim(Number.isFinite(u)?u:1,0,1),tick=Number.isFinite(t)?t:0;
    const W=420,H=lim(420*h/w,139,280), gh=H-47;
    const display=changes.slice(0,H>=188?3:2);
    c.save();
    try{
      c.translate(x,y);c.scale(w/W,h/H);
      rounded(c,0,0,W,H,12);c.clip();
      const g=c.createLinearGradient(0,0,W,H);
      g.addColorStop(0,'#192b36');g.addColorStop(.56,'#12232e');g.addColorStop(1,'#20232e');
      box(c,0,0,W,H,g);
      for(let i=0;i<20;i++)line(c,i*25,0,i*25,H,'#fbebca08');
      for(let j=0;j<16;j++)line(c,0,j*15,W,j*15,'#fbebca08');
      c.strokeStyle='#b889596f';c.lineWidth=1.7;rounded(c,1,1,W-2,H-2,11);c.stroke();
      box(c,12,13,3,18,'#e9b36b',1.5);
      txt(c,treaty?d.treaty:d.change,23,22,210,14,{color:'#f4c584',weight:800});
      // Caller-supplied label is advisory; avoid repeating the mode title above the ledger.
      if(label&&str(label)!==(treaty?d.treaty:d.change))txt(c,label,W-14,22,169,12,{color:'#c7d3d8',align:'right',weight:600});
      line(c,13,34,W-13,34,'#ebc68c49');
      if(!display.length){
        documentStack(c,{x:31,y:47,w:126,h:H-57,t:tick,u:P});
        txt(c,title||label||d.treaty,169,H*.48,W-181,22,{serif:true});
        txt(c,d.art,170,H*.68,W-182,13,{color:'#aebec6',weight:600});
        return true;
      }
      const start=40,foot=treaty?16:changes.length>display.length?14:4;
      const row=(gh-foot-16)/display.length;
      const gutter=treaty&&W>=390?68:0,left=14+gutter,space=W-left-15, split=space*.47;
      if(gutter){
        documentStack(c,{x:16,y:56,w:76,h:Math.min(65,H-66),t:tick,u:P});
        txt(c,'≈',43,Math.min(H-24,127),25,13,{color:'#cfb292',align:'center'});
      }
      const before=years(info.beforeYear,d),after=years(info.afterYear??opt.year,d);
      txt(c,d.before+(before?' · '+before:''),left+2,start+8,split-5,11,{color:'#b5c3c9',weight:800});
      txt(c,d.after+(after?' · '+after:''),left+split+25,start+8,space-split-24,11,{color:'#edca98',weight:800});
      for(const [j,r] of display.entries()){
        const y0=start+16+j*row,alpha=ease((P-.05*j)*2.8),name=str(r.region), old=str(r.before)||d.unknown, fresh=str(r.after)||d.unknown;
        c.save();c.globalAlpha=Math.max(.16,alpha);
        box(c,left,y0,space,Math.max(12,row-3),j%2?'#253743bb':'#273643bb',4);
        const nameSize=lim(row*.30,9,12), ownerSize=lim(row*.31,9,13);
        txt(c,name,left+7,y0+row*.29,space-12,nameSize,{color:'#a9bfc9',weight:700});
        const oy=y0+row*.69;
        box(c,left+7,oy-4,8,8,paint(r.beforeColor,'#757f91'),2);
        txt(c,old,left+19,oy,split-26,ownerSize);
        arrow(c,left+split-1,oy,18,ease((P-.10-j*.07)*2.7),'#eab979');
        box(c,left+split+25,oy-4,8,8,paint(r.afterColor,'#8a959f'),2);
        txt(c,fresh,left+split+37,oy,space-split-41,ownerSize);
        c.restore();
      }
      if(treaty)txt(c,d.art,W-14,H-8,space,10,{align:'right',color:'#c6b79d',weight:600});
      else if(changes.length>display.length)txt(c,'+'+(changes.length-display.length)+' '+d.more,W-14,H-7,space,10,{align:'right',color:'#becad1',weight:600});
      return true;
    }finally{c.restore();}
  }
  return {draw};
});
