const {test}=require('node:test'),a=require('node:assert/strict');
const {atlasRouteFit}=require('../src/maphist-draw.js');
const {W,H,CY}=require('../src/maphist-plan.js');
const rad=Math.PI/180,mer=l=>Math.log(Math.tan(Math.PI/4+l*rad/2));
const screen=(p,f)=> [W/2+(p[0]-f.lon)*W/f.span,CY-(mer(p[1])-mer(f.lat))*W/f.span/rad];
for(const [label,pts] of [
 ['short diagonal',[[104.90,11.56],[104.88,11.57],[104.86,11.59]]],
 ['short vertical',[[106,11.04],[106,11.10]]],
 ['short horizontal',[[106,11.04],[106.07,11.04]]],
 ['long with short final leg',[[-9,38],[-23,27],[-53,12],[-53.01,11.99]]],
]) for(const portrait of [false,true])test(`thumbnail route ${label} fits safely (portrait=${portrait})`,()=>{
 const f=atlasRouteFit(pts,W,H,CY,{portrait,heading:true});a.ok(f);
 const pix=pts.map(p=>screen(p,f));
 for(const [x,y] of pix){a.ok(x>=f.left-1&&x<=f.right+1);a.ok(y>=f.top-1&&y<=f.bottom+1);}
 a.ok(Math.hypot(pix[0][0]-pix.at(-1)[0],pix[0][1]-pix.at(-1)[1])>=H*.41);
 if(label.startsWith('short'))a.ok(f.span<1);
});
test('skip zero distance, invalid coordinates and antimeridian instead of making up an arrow',()=>{
 for(const p of [[[104,11],[104,11]],[[104,11],[Infinity,11]],[[178,10],[-175,12]]])a.equal(atlasRouteFit(p,W,H,CY),null);
});

const {thumbnailGrowth,growthPointers}=require('../src/maphist-draw.js');
test('territorial annotations are only added for the same named region across consecutive dated snapshots',()=>{
 const e=(year,name,units)=>({year,realms:[{name,units}]});
 const input=[e(900,'A',['a']),e(920,'A',['a','b','c','B:unmapped']),e(950,'B',['a','g','h']),e(960,'B',['m','n','o','p'])];
 a.deepEqual(thumbnailGrowth(input).map(x=>[x.i,x.added]),[[1,['b','c']]]);
 a.equal(thumbnailGrowth([e(900,'A',['a','b']),e(910,'A',['a'])]).length,0);
});
test('growth arrows start separately, stay long, and merge targets too close to read',()=>{
 const bounds={left:70,right:1210,top:50,bottom:720};
 const near=[{p:[450,270],key:'a'},{p:[464,293],key:'b'}];
 a.deepEqual(growthPointers(near,bounds,1080),[]);
 const separated=[...near,{p:[890,440],key:'c'},{p:[700,220],key:'d'}];
 const result=growthPointers(separated,bounds,1080);
 a.ok(result.length>=2);
 a.ok(result.every(x=>x.len>=280));
 a.ok(result.every((x,i)=>result.slice(i+1).every(y=>Math.hypot(x.a[0]-y.a[0],x.a[1]-y.a[1])>=129 && Math.hypot(x.p[0]-y.p[0],x.p[1]-y.p[1])>=187)));
});

test('zoom cover mirrors growth arrows and guard safety bounds away from the portrait',()=>{
 const {campaignMapBounds}=require('../src/maphist-draw.js');
 for(const guards of [false,true]) {
  const opts={portrait:true,guards,expansion:true};
  const right=campaignMapBounds(W,H,opts);
  const left=campaignMapBounds(W,H,{...opts,portraitLeft:true});
  a.ok(right.right<W*.65);
  a.ok(left.left>W*.35);
  a.equal(left.left,W-right.right);
  a.equal(left.right,W-right.left);
  a.equal(right.top,left.top);
  a.equal(right.bottom,left.bottom);
 }
});
