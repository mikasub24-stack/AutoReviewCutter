// Scene insert for the historical trade mode. Stylized, not a reconstruction.
// The map renderer owns the actual route, captions, and timing; this draws a visual close-up.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.maphistTradeArt = factory();
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';
  const W = 640, H = 360, TAU = 2 * Math.PI;
  const clip = v => Number.isFinite(v) ? Math.max(0, Math.min(1, v)) : 0;
  const ease = v => { const u = clip(v); return u * u * (3 - 2 * u); };
  const mix = (a, b, u) => a + (b - a) * u;
  function grad(c,x,y,X,Y,...colors) {
    const g=c.createLinearGradient(x,y,X,Y);
    colors.forEach((s,i)=>g.addColorStop(i/Math.max(1,colors.length-1),s));return g;
  }
  function poly(c,points,col,stroke,lw=1) {
    c.beginPath();c.moveTo(...points[0]);for(const p of points.slice(1))c.lineTo(...p);c.closePath();
    if(col){c.fillStyle=col;c.fill();}if(stroke){c.strokeStyle=stroke;c.lineWidth=lw;c.stroke();}
  }
  function line(c,pts,col,w=1){
    c.beginPath();c.moveTo(...pts[0]);for(const p of pts.slice(1))c.lineTo(...p);
    c.strokeStyle=col;c.lineWidth=w;c.lineJoin='round';c.lineCap='round';c.stroke();
  }
  function ellipse(c,x,y,rx,ry,color){
    c.fillStyle=color;c.beginPath();c.ellipse(x,y,Math.abs(rx),Math.abs(ry),0,0,TAU);c.fill();
  }
  function rect(c,x,y,w,h,col,r=0){
    c.fillStyle=col;if(r){c.beginPath();c.roundRect(x,y,w,h,r);c.fill();}else c.fillRect(x,y,w,h);
  }
  const PALS = {
    sea:{sky0:'#173650',sky1:'#e5b185',fog:'#557380',far:'#375260',near:'#223e47'},
    market:{sky0:'#333b58',sky1:'#d8a47d',fog:'#8c7777',far:'#62616d',near:'#494d5b'},
    land:{sky0:'#303c52',sky1:'#efc087',fog:'#938985',far:'#625e70',near:'#394b4c'},
    rail:{sky0:'#223948',sky1:'#d4b58a',fog:'#788582',far:'#586d68',near:'#365852'}
  };
  function backdrop(c,key,t,theme){
    const p=PALS[key], off=Math.sin(t*.24)*7, sun=key==='sea'?125:480;
    rect(c,0,0,W,H,grad(c,0,0,0,245,p.sky0,p.sky1));
    const gl=c.createRadialGradient(sun,75,10,sun,75,125);
    gl.addColorStop(0,'#fff0bda0');gl.addColorStop(.28,'#ffcf8f60');gl.addColorStop(1,'#ffc88400');
    rect(c,0,0,W,225,gl);
    ellipse(c,sun,75,key==='sea'?22:17,key==='sea'?22:17,'#ffe5b5');
    for(let j=0;j<4;j++){
      const y=40+j*25, x=(j*201+Math.sin(j*9+t*.22)*15)%653;
      c.save();c.globalAlpha=.17;
      ellipse(c,x,y,79,8,'#f2d2ae');ellipse(c,x+38,y-5,62,5,'#f2d2ae');c.restore();
    }
    const tops = [
      [[-60,165],[11,144],[62,154],[110,119],[177,147],[236,125],[291,138],[340,111],[402,128],[463,93],[524,120],[570,102],[655,157],[700,360],[-60,360]],
      [[-65,195],[37,153],[66,151],[125,169],[173,162],[223,134],[263,156],[333,166],[394,138],[464,155],[507,144],[578,165],[710,139],[710,360],[-65,360]]
    ];
    tops.forEach((pts,i)=>poly(c,pts.map(([x,y])=>[x+off*(i+1)*.5,y+(key==='market'?14:0)]),i?p.near:p.fog));
    if(theme==='classic')rect(c,0,0,W,H,'#a8844716');
  }
  function goodsKind(detail,fallback){
    const name=String(detail?.goods||'').toLocaleLowerCase('vi').normalize('NFC');
    if(/(?:lụa|vải dệt)/u.test(name))return 'cloth';
    if(/(?:lúa|bột mì|ngũ cốc|gạo)/u.test(name))return 'sack';
    const raw=name.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d');
    if(/\b(?:silk|textiles?|cloth|fabric|vai|det)\b/u.test(raw))return 'cloth';
    if(/\b(?:fruit|produce|citrus|oranges?|vegetables?|trai cay|rau cu|cam|quyt)\b/u.test(raw))return 'basket';
    if(/\b(?:rice|wheat|grain|spices?|salt|sugar|gao|lua mi|ngu coc|gia vi|muoi|duong)\b/u.test(raw))return 'sack';
    return fallback;
  }
  function cargo(c,x,y,s,kind='box',col='#b67f43'){
    c.save();c.translate(x,y);c.scale(s,s);
    if(kind==='sack'){
      c.fillStyle=grad(c,-12,-12,11,10,'#ddb981','#886045');
      c.beginPath();c.moveTo(-7,-15);c.quadraticCurveTo(-16,-6,-15,3);c.quadraticCurveTo(-16,12,0,13);c.quadraticCurveTo(17,12,14,3);c.quadraticCurveTo(17,-4,6,-15);c.closePath();c.fill();
      poly(c,[[-7,-19],[6,-19],[4,-14],[-5,-14]],'#ad8658');
      line(c,[[-8,-14],[7,-14]],'#523d32',2);
      line(c,[[-9,-6],[-9,8]],'#ffdfaa75',1.2);
    }else if(kind==='cloth'){
      for(let i=0;i<3;i++){
        const x=-3+i*3,y=7-i*7, color=['#9ba876','#bc694e','#c2a96f'][i];
        rect(c,x-14,y-4,23,10,color,3);
        ellipse(c,x+8,y+1,4.5,5,'#eed2a4');ellipse(c,x+8,y+1,2.2,2.3,color);
      }
    }else if(kind==='basket'){
      poly(c,[[-17,0],[-12,13],[13,13],[17,0]],'#aa7952','#624939',1.2);
      ellipse(c,0,0,17,5.7,'#c99b5e');
      for(let j=0;j<7;j++)ellipse(c,-12+(j%4)*8,-4-Math.floor(j/4)*4,3.8,3.7,['#e6ad68','#be7851','#efc781'][j%3]);
      line(c,[[-15,4],[15,4]],'#e8b77f',1);line(c,[[-13,8],[13,8]],'#e8b77f',1);
    }else{
      poly(c,[[-17,-12],[-4,-19],[18,-13],[6,-6]],'#ebbc79');
      poly(c,[[6,-6],[18,-13],[18,10],[6,17]],'#735034');
      poly(c,[[-17,-12],[6,-6],[6,17],[-17,10]],col,'#4d3c30',1.1);
      line(c,[[-16,-3],[6,3],[18,-4]],'#503a2b83',1.2);
      line(c,[[-16,4],[6,10],[18,3]],'#503a2b83',1.2);
      line(c,[[-11,-10],[-11,11],[12,16],[12,-9]],'#efd08b82',1.6);
    }
    c.restore();
  }
  function walker(c,x,y,s,t,u,which,options={}){
    c.save();c.translate(x,y);c.scale(s,s);
    const f=options.stopped?0:Math.sin(t*8+which*1.36)*9;
    const shirt=['#587b79','#a96547','#928367'][which%3], skin=['#cda87b','#a8785d','#d9ad8f'][which%3];
    ellipse(c,0,2,25,5,'#19262c65');
    line(c,[[-5,-21],[-10-f*.48,-10],[-10-f,0]],'#293036',5.2);
    line(c,[[4,-22],[9+f*.48,-11],[9+f,0]],'#3d4749',5.2);
    line(c,[[-12-f,0],[-5-f,0]],'#312c29',3);line(c,[[8+f,0],[15+f,0]],'#312c29',3);
    poly(c,[[-10,-46],[7,-46],[12,-21],[-13,-20]],shirt,'#253b3c',1.1);
    line(c,[[-7,-38],[-11-f*.6,-26]],'#a9b18c88',3);
    if(options.carried) cargo(c,-11,-31,.74,typeof options.carried==='string'?options.carried:'sack');
    if(options.forward){
      const a=options.forward;
      line(c,[[6,-39],[14,-32-a*5],[17+a*14,-30-a*6]],skin,3.9);
    }else line(c,[[6,-39],[14,-33],[15+f*.6,-24]],skin,4);
    ellipse(c,2,-54,8,9,skin);
    poly(c,[[-7,-55],[-5,-64],[5,-64],[10,-58],[9,-55]],'#453b35');
    ellipse(c,6,-54,1.0,1.0,'#302924');
    c.restore();
  }

  function sea(c,t,u,detail,year){
    const goods=goodsKind(detail,'box');
    rect(c,0,149,W,211,grad(c,0,149,0,360,'#566e73','#264951','#132f3b'));
    for(let y=0;y<14;y++){
      const k=y/14, yy=160+191*k*k, shift=Math.sin(t*.75+y*.54)*17;
      for(let i=0;i<7;i++){
        const x=i*115+shift-55+(y%2)*39, w=14+((i*17+y*11)%51)*(k*.8+.3);
        line(c,[[x,yy],[x+w,yy+.4]],y%3===0?'#f5cd9760':'#99c8bd41',.65+k*1.2);
      }
    }
    // Low waterfront buildings on the far wharf, not a named port.
    poly(c,[[285,142],[639,120],[641,197],[302,170]],'#67777b');
    for(let i=0;i<9;i++){
      const x=303+i*41,y=119-i*1.05,h=15+(i*3%7);
      rect(c,x,y,32,h+23,i%2?'#677b76':'#899181');
      poly(c,[[x-4,y],[x+16,y-12],[x+36,y]],i%2?'#5d6663':'#73766b');
      for(let k=0;k<2;k++)rect(c,x+7+k*13,y+8,4,10,'#314a4d');
    }
    const boatX=mix(119,286,ease(u/.76)), bob=Math.sin(t*3)*2;
    c.save();c.translate(boatX,241+bob);
    ellipse(c,6,22,139,14,'#0a243385');
    for(let i=0;i<4;i++)line(c,[[-115-i*8,12+i*5],[-142-i*12,13+i*5]],'#bcddd160',1.3);
    const hull=grad(c,0,-17,0,29,'#9d633a','#593831','#231f29');
    c.beginPath();c.moveTo(-126,-11);c.quadraticCurveTo(-52,4,135,-20);c.lineTo(109,10);c.quadraticCurveTo(72,29,-82,24);c.quadraticCurveTo(-114,17,-126,-11);c.fillStyle=hull;c.fill();
    line(c,[[-122,-10],[-56,1],[48,-5],[133,-19]],'#deb37d',3);
    line(c,[[-101,14],[-55,20],[51,18],[110,6]],'#bb8958a0',1.7);
    for(let i=0;i<7;i++)ellipse(c,-58+i*20,7-i*.44,3,2.7,'#efc683');
    for(let i=0;i<3;i++)cargo(c,34+i*19,-10-i*.8,.55,goods);
    if(year!=null&&year<1880){
    line(c,[[5,-2],[5,-112]],'#5a412b',5);
    line(c,[[-57,-5],[5,-109],[113,-20]],'#bd9b71',1.45);
    const sail=grad(c,-73,-77,14,-22,'#ffefd1','#e1bf84','#a88157');
    const sway=Math.sin(t*1.9)*3;
    c.beginPath();c.moveTo(4,-104);c.quadraticCurveTo(-31,-95,-75,-35+sway);c.quadraticCurveTo(-38,-20,4,-28);c.closePath();c.fillStyle=sail;c.fill();
    line(c,[[3,-103],[-25,-71],[-65,-36+sway]],'#f8e4b17c',1.7);
    line(c,[[-57,-41+sway],[-39,-34],[4,-30]],'#9f7547b4',1.1);
    line(c,[[5,-102],[38,-96],[89,-28]],'#d8b58f',1.1);
    poly(c,[[12,-101],[37,-94],[82,-27],[13,-36]],'#d6bb8cba');
    }else{
      const modern=year==null||year>=1940;
      rect(c,67,-45,46,25,grad(c,67,-45,95,-18,'#cfcbc0','#758989'),3);
      for(let i=0;i<4;i++)rect(c,72+i*8,-42,5,7,'#264758',1);
      line(c,[[91,-46],[91,modern?-66:-58]],'#adae98',2);
      if(modern){
        for(let i=0;i<4;i++)cargo(c,-55+i*25,-13+i*.25,.7,goods);
        for(let i=0;i<3;i++)cargo(c,-53+i*25,-33+i*.25,.63,goods);
      }else{
        rect(c,-21,-63,15,51,'#595951',3);rect(c,-23,-65,19,6,'#373e40',2);
        for(let i=0;i<5;i++){
          const k=((t*.52+i/5)%1+1)%1;
          ellipse(c,-14-44*k,-65-30*k,4+11*k,2+7*k,`rgba(222,208,183,${.28*(1-k)})`);
        }
      }
    }
    c.restore();
    // Foreground boardwalk; a short handoff instead of a random line of dots.
    const apron=[[432,211],[640,186],[640,360],[383,360]];
    poly(c,apron,grad(c,474,199,514,355,'#ba956a','#795948','#453c38'));
    line(c,[[432,211],[383,360]],'#f1bf86',3);
    for(let i=0;i<9;i++){const yy=212+i*18; const xx=mix(432,383,(yy-211)/149);line(c,[[xx,yy],[639,yy-22]],'#503f38a0',1.2);}
    for(const [x,y] of [[432,216],[415,267],[394,327]]){rect(c,x-4,y-11,9,28,'#483b34',2);ellipse(c,x,y-9,5,2.2,'#e7bc84');}
    const trans=ease((u-.44)/.54), carryX=mix(449,535,trans);
    walker(c,carryX,mix(250,270,trans),.84,t,u,1,{carried:goods,stopped:u<.44});
    cargo(c,563,258,1.05,goods);cargo(c,595,261,.91,'sack');cargo(c,605,239,.80,goods);cargo(c,547,292,.82,'sack');
    line(c,[[417,255],[432,215]],'#d6b1809c',1.5);
  }

  function land(c,t,u,detail){
    const goods=goodsKind(detail,'sack');
    rect(c,0,184,W,176,grad(c,0,176,0,360,'#6d7561','#424f46','#263d39'));
    const ridge = [[0,198],[84,190],[148,204],[245,189],[311,200],[400,183],[487,200],[570,188],[640,195],[640,360],[0,360]];
    poly(c,ridge,grad(c,0,185,0,360,'#667159','#354d42'));
    for(let j=0;j<13;j++){
      const zx=(j*61)%674,zy=222+(j*17)%122, s=.4+(zy-218)/210;
      line(c,[[zx-18*s,zy+3],[zx-10*s,zy-2],[zx,zy+2],[zx+12*s,zy-4],[zx+21*s,zy]],'#a4ac7953',1);
    }
    // Path narrows towards the horizon. The walkers' feet follow the geometry.
    c.beginPath();c.moveTo(-20,334);c.bezierCurveTo(185,332,207,239,478,218);
    c.bezierCurveTo(540,214,588,196,648,178);c.lineTo(649,187);c.bezierCurveTo(578,217,532,232,491,239);
    c.bezierCurveTo(299,260,222,344,113,360);c.lineTo(-20,360);c.closePath();c.fillStyle=grad(c,0,183,0,360,'#cab083','#b49267','#8b6f54');c.fill();
    for(let i=0;i<28;i++){
      const pt=(i+2)/36,x=mix(30,584,pt),y=mix(330,205,Math.pow(pt,.8))+Math.sin(i*4.4)*8;
      ellipse(c,x,y,1.2+(1-pt)*2.4,.75,'#e1c69a7c');
    }
    for(let i=0;i<4;i++){
      const z=clip(.039+i*.072+u*.63),x=mix(72,577,z), y=323-119*Math.pow(z,.86);
      walker(c,x,y,mix(1.46,.69,z),t,u,i,{carried:i%3!==1?goods:false});
    }
    // Moss / reeds in the foreground, in a separate depth plane.
    for(let i=0;i<15;i++){
      const x=i*47-13,y=353+(i*3%9),d=3+Math.sin(i*3+t*.8)*3;
      line(c,[[x,y],[x+d,y-14-(i*7%15)],[x+d+6,y-23-(i*5%6)]],'#a4a66d9b',1.4);
    }
  }

  function market(c,t,u,detail){
    const goods=goodsKind(detail,'sack');
    rect(c,0,176,W,184,grad(c,0,176,0,360,'#8b7970','#463d3e'));
    for(let j=0;j<8;j++){const x=-5+j*89,y=123+(j*7%17);rect(c,x,y,81,109,j%2?'#767d7d':'#9b867b');
      poly(c,[[x-5,y],[x+42,y-18],[x+88,y]],'#4e5260');rect(c,x+29,y+38,25,40,'#505663',8);}
    for(let i=0;i<13;i++)line(c,[[0,229+i*i],[640,236+i*i]],'#ecd7b72a',1);
    const a=ease((u-.25)/.56);
    walker(c,209,294,1.77,t,u,1,{stopped:true,forward:Math.sin(a*Math.PI)});
    walker(c,467,294,1.59,t,u,0,{stopped:true,forward:Math.sin(a*Math.PI)*.35});
    line(c,[[435,228],[414,218],[389-30*Math.sin(a*Math.PI),219]],'#cda87b',7);
    rect(c,260,244,171,51,grad(c,258,244,258,295,'#c89965','#805a4c'),3);
    poly(c,[[247,237],[407,237],[432,247],[267,247]],'#d7b480');
    for(let i=0;i<4;i++)line(c,[[269,255+i*7],[420,255+i*7]],'#e4b88554',1.8);
    cargo(c,mix(289,385,a),230-Math.sin(a*Math.PI)*15,1,goods);
    cargo(c,292,272,.82);cargo(c,319,276,.66,'sack');cargo(c,408,271,.70);
    const sway=Math.sin(t*2)*1.8;
    line(c,[[242,105],[236,289]],'#402f31',6);line(c,[[448,106],[453,280]],'#402f31',6);
    poly(c,[[242,87],[442,91],[468,146+sway],[220,146-sway]],'#b5845f');
    for(let i=0;i<7;i++){
      const bx=220+i*35.5, tx=242+i*28.57;
      poly(c,[[tx,87+i*.6],[tx+28.57,88+i*.6],[bx+35.5,146+sway],[bx,146+sway]],
        i%2?'#b07859':'#e6c28a');
      ellipse(c,bx+17.5,146+sway,17.8,5.3,i%2?'#996046':'#ccac7d');
    }
    line(c,[[226,146+sway],[460,146+sway]],'#f6c48386',1.1);
  }

  function rail(c,t,u,detail,year){
    const steam=year!=null&&year<1940;
    const goods=goodsKind(detail,'box');
    rect(c,0,165,W,195,grad(c,0,165,0,360,'#697970','#2d4742'));
    poly(c,[[0,201],[615,154],[640,167],[640,186],[0,289]],'#829189');
    poly(c,[[0,270],[640,192],[640,234],[0,333]],'#79756b');
    for(let j=0;j<19;j++){
      const x=j*40-21;line(c,[[x,275-x*.12],[x+25,330-x*.14]],'#534b47',5);
    }
    line(c,[[0,278],[640,196]],'#d0cfc0',3);line(c,[[0,322],[640,230]],'#b2b7b1',3);
    const x=mix(154,472,ease(u)), y=289-x*.12;
    c.save();c.translate(x,y);c.scale(.9,.9);
    for(let i=0;i<2;i++){
      const bx=-80-i*85;rect(c,bx,-43,76,30,i?'#795d53':'#936d47',3);
      for(let j=0;j<2;j++){ellipse(c,bx+14+j*47,-7,9,9,'#303d3e');ellipse(c,bx+14+j*47,-7,4,4,'#a6a097');}
      for(let j=0;j<2;j++)cargo(c,bx+23+j*27,-46,.65,goods);
    }
    if(steam){
    rect(c,0,-67,51,55,grad(c,0,-67,0,-12,'#56706b','#304442'),4);
    rect(c,-7,-70,65,6,'#283d3f',3);rect(c,10,-57,22,18,'#c2ad81',3);
    rect(c,43,-46,59,29,'#536965',7);rect(c,78,-68,11,24,'#384d50',2);rect(c,75,-71,17,5,'#293c41',2);
    rect(c,91,-32,23,8,'#b99e69',2);

    }else{
      poly(c,[[0,-49],[83,-49],[108,-30],[108,-16],[0,-16]],grad(c,0,-48,0,-16,'#6f9988','#284a4f'));
      line(c,[[1,-35],[94,-35],[107,-28]],'#d0c295',2);
      poly(c,[[76,-46],[84,-46],[98,-36],[78,-36]],'#cee5db');
      for(let j=0;j<5;j++)line(c,[[18+j*7,-45],[18+j*7,-39]],'#b1beaa96',1.2);
    }
    for(let i=0;i<3;i++){
      const wx=20+i*34;ellipse(c,wx,-7,13,13,'#293c3f');ellipse(c,wx,-7,9,9,'#9c9e8e');
      const p=t*7+i*.3;line(c,[[wx-Math.cos(p)*7,-7-Math.sin(p)*7],[wx+Math.cos(p)*7,-7+Math.sin(p)*7]],'#394949',1.7);
    }
    if(steam)for(let i=0;i<7;i++){
      const k=((t*.65+i/7)%1+1)%1;
      ellipse(c,82-57*k,-70-46*k,3+16*k,2+9*k,`rgba(214,207,183,${.35*(1-k)})`);
    }
    c.restore();
  }

  function draw(c,{x=0,y=0,w=W,h=H,variant='sea',t=0,u=0,theme='docu',detail,year}={}){
    if(!c||![x,y,w,h].every(Number.isFinite)||w<2||h<2)return false;
    const key=Object.hasOwn(PALS,variant)?variant:null;
    if(!key)return false;
    if(!Number.isFinite(t))t=0;
    u=clip(u);
    c.save();
    c.beginPath();c.roundRect(x,y,w,h,Math.min(22,w*.054,h*.11));c.clip();
    c.translate(x,y);c.scale(w/W,h/H);
    backdrop(c,key,t,theme);
    ({sea,land,market,rail})[key](c,t,u,detail,Number.isFinite(year)?year:null);
    const shade=c.createRadialGradient(322,166,134,322,166,378);
    shade.addColorStop(0,'#201b2000');shade.addColorStop(.72,'#19172215');shade.addColorStop(1,'#14182488');
    rect(c,0,0,W,H,shade);
    c.restore();
    return true;
  }
  return { draw };
});
