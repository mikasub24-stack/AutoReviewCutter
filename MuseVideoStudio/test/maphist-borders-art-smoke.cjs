const assert=require('node:assert/strict');
const path=require('node:path');
const {chromium}=require('playwright-core');
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined,headless:true,args:['--no-sandbox']});
  try{
    const page=await browser.newPage();
    await page.setContent('<!doctype html><canvas width="900" height="600"></canvas>');
    await page.addScriptTag({path:path.resolve(__dirname,'../src/maphist-borders-art.js')});
    const result=await page.evaluate(()=>{
      const c=document.querySelector('canvas').getContext('2d');
      const base={x:11,y:17,w:360,h:155,variant:'change',lang:'vi'};
      const detail={changes:[{region:'Riverside',before:'Upstream',after:'Downstream',beforeColor:'#136676',afterColor:'#9c6667'}],beforeYear:-83,afterYear:-67};
      const words=[],f=c.fillText.bind(c);c.fillText=(s,...rest)=>{words.push(s);f(s,...rest);};
      const runs=[
        window.maphistBordersArt.draw(c,{...base,detail:{}}),
        window.maphistBordersArt.draw(c,{...base,w:10,detail}),
        window.maphistBordersArt.draw(c,{...base,detail,u:.15})
      ];
      const early=c.canvas.toDataURL();
      c.clearRect(0,0,900,600);
      runs.push(window.maphistBordersArt.draw(c,{...base,detail,u:.92}));
      const later=c.canvas.toDataURL();
      const outside=c.getImageData(9,15,1,1).data[3]===0;
      runs.push(window.maphistBordersArt.draw(c,{...base,x:410,y:85,variant:'treaty',lang:'en',detail:{},title:'Peace agreement'}));
      return {runs,motion:early!==later,outside,words};
    });
    assert.deepEqual(result.runs,[false,false,true,true,true]);assert.ok(result.motion);assert.ok(result.outside);
    for(const t of ['Riverside','Upstream','Downstream','TCN','Illustration · not original']){
      assert.ok(result.words.some(s=>s.includes(t)),t);
    }
    console.log('maphist borders art smoke passed');
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
