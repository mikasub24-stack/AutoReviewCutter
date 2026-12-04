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
