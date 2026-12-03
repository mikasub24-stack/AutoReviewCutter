/* Real Chromium Canvas smoke test: node test/maphist-city-art-smoke.cjs */
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require('playwright-core');
(async()=>{
  assert.equal(typeof require('../src/maphist-city-art').draw,'function');
  const candidates=[process.env.CHROMIUM_PATH,'/usr/bin/chromium','/tmp/chromium',(process.env.LOCALAPPDATA||'')+'/Google/Chrome/Application/chrome.exe'];
  const executablePath=candidates.find(p=>p&&fs.existsSync(p));
  const browser=await chromium.launch({executablePath,headless:true,args:['--no-sandbox']});
  try {
    const page=await browser.newPage({viewport:{width:1160,height:708}});
    await page.setContent('<body style="margin:0;background:#0a1120"><canvas id="report" width="1160" height="708"></canvas>');
    await page.addScriptTag({path:path.join(__dirname,'../src/maphist-city-art.js')});
    const output=await page.evaluate(()=>{
      const art=window.maphistCityArt, reports=[], rc=document.querySelector('#report').getContext('2d');
      const p=document.createElement('canvas');p.width=588;p.height=348;const ctx=p.getContext('2d');
      const cases=[['bridge',1712,'stone','Stone crossing'],['port',1925,'iron','Working harbor'],['rail',1871,'wood','Steam depot'],['district',1720,'stone','New streets']];
      for(const [variant,year,form,title] of cases){
        const grab=(t,u,name=title)=>{
          ctx.clearRect(0,0,p.width,p.height);
          if(!art.draw(ctx,{variant,t,u,x:14,y:14,w:560,h:320,year,title:name,detail:{form},theme:'docu'}))throw new Error('draw returned false');
          return ctx.getImageData(0,0,p.width,p.height).data;
        };
        const a=grab(.2,.15),b=grab(1.2,.76),again=grab(.2,.15), other=grab(.2,.15,title+' variant');
        let movement=0,determinism=0,seed=0,leaked=0,color=0;
        for(let i=0;i<a.length;i+=4){
          const pos=i/4,x=pos%p.width,y=(pos/p.width)|0,da=i+3;
          if((x<14||y<14||x>=574||y>=334)&&a[da])leaked++;
          const diff=(l,r)=>Math.abs(l[i]-r[i])+Math.abs(l[i+1]-r[i+1])+Math.abs(l[i+2]-r[i+2])+Math.abs(l[da]-r[da]);
          if(diff(a,b)>25)movement++;
          if(diff(a,again)>0)determinism++;
          if(diff(a,other)>25)seed++;
          color=(Math.imul(31,color)+b[i]+b[i+1]*13+b[i+2]*29)>>>0;
        }
        reports.push({variant,movement,determinism,seed,leaked,color});
        grab(.68,.69);
        const j=reports.length-1,x=12+j%2*576,y=12+Math.floor(j/2)*347;
        rc.drawImage(p,14,14,560,320,x,y,560,320);
        rc.fillStyle='#eee4d4';rc.font='bold 13px system-ui';rc.fillText(title.toUpperCase()+' · ILLUSTRATION',x+16,y+22);
      }
      return {reports, invalid:art.draw(ctx,{variant:'castle'})};
    });
    assert.equal(output.invalid,false);
    assert.equal(new Set(output.reports.map(x=>x.color)).size,4);
    for(const row of output.reports){
      assert.equal(row.determinism,0,row.variant);
      assert.equal(row.leaked,0,row.variant);
      assert.ok(row.movement>450,`${row.variant} moves: ${row.movement}`);
      assert.ok(row.seed>300,`${row.variant} themed skyline: ${row.seed}`);
    }
    if(process.env.CITY_ART_PREVIEW)await page.screenshot({path:process.env.CITY_ART_PREVIEW});
    console.log('maphist city art smoke OK',JSON.stringify(output.reports));
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
