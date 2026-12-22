// Real Chromium + decoded video fixture. Rebuilds the two Muse menus seen on the real app:
//   "…" beside the clip  -> [Hôm nay lúc 14:59] Trả lời / Tải xuống   (Download = 2nd row)
//   right-click the clip -> [Hôm nay lúc 15:18] emoji row / Trả lời / Chia sẻ / Tải xuống   (4th row)
// and checks that the clip is downloaded from either, and that a wrong row is never clicked.
// Does not contact Muse.
const { chromium } = require('playwright-core');
const { beginTracking, downloadAction, pollTracking } = require('../src/muse-tracker.cjs');
const { triggerDownload } = require('../src/download-trigger.cjs');
const { execFile } = require('node:child_process');
const { promisify } = require('node:util');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
(async()=>{
  const dir=await fs.mkdtemp(path.join(os.tmpdir(),'muse-download-menu-'));
  let browser;
  try {
    const media=path.join(dir,'clip.webm');
    if(process.env.MUSE_TRACKER_VIDEO_FIXTURE)await fs.copyFile(process.env.MUSE_TRACKER_VIDEO_FIXTURE,media);
    else await promisify(execFile)('ffmpeg',['-v','error','-f','lavfi','-i','color=c=blue:s=240x135:r=15:d=0.6','-c:v','libvpx','-threads','1','-an',media]);
    const bytes=await fs.readFile(media);
    browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
    const context=await browser.newContext({viewport:{width:900,height:700}});
    const html='<!doctype html><html><body style="font:14px sans-serif"><div id="thread" data-chat-thread></div><textarea id="composer"></textarea></body></html>';
    await context.route('**/*',route=>route.fulfill(route.request().url().endsWith('.webm')?{status:200,contentType:'video/webm',body:bytes}:{status:200,contentType:'text/html',body:html}));
    const page=await context.newPage();await page.goto('https://muse.ai/');
    const stopped=()=>Object.assign(Error('stopped'),{name:'AbortError'});
    const delay=ms=>new Promise(r=>setTimeout(r,ms));
    let n=0;
    // Builds: user echo + assistant message holding the clip, then lets `ui` add Muse's menus.
    async function scene(ui,{noRightClick=false}={}) {
      const id='t'+(++n),prompt='Scene '+n;
      await page.evaluate(()=>{const m=globalThis[Symbol.for('MuseVideoStudio.promptTrackers.v1')];if(m){for(const s of m.values())s.observer?.disconnect();m.clear();}});
      await page.setContent(html);
      await page.evaluate(beginTracking,{id,prompt,messageSelector:'article'});
      await page.evaluate(({prompt})=>{
        const u=document.createElement('article');u.id='user';u.dataset.messageRole='user';u.textContent=prompt;document.getElementById('thread').append(u);
      },{prompt});
      await page.evaluate(()=>{
        const a=document.createElement('article');a.id='reply';a.dataset.messageRole='assistant';a.setAttribute('data-response-to','user');a.style.cssText='margin:30px;width:300px';
        const p=document.createElement('p');p.textContent='Here is the clip.';a.append(p);
        const v=document.createElement('video');v.preload='auto';v.src='/clip.webm';v.width=240;v.height=135;a.append(v);
        document.getElementById('thread').append(a);window.__log=[];
      });
      await page.waitForFunction(()=>{const v=document.querySelector('#reply video');return v&&v.readyState>=2&&v.videoWidth>0&&v.duration>0;});
      await page.evaluate('('+ui+')()');
      return id;
    }
    const run=(id,extra={})=>triggerDownload({id,signal:{aborted:false},delay,stopped,abortable:p=>p,call:arg=>page.evaluate(downloadAction,arg),rightClick:extra.noReal?undefined:(x,y)=>page.mouse.click(x,y,{button:'right'}),leftClick:extra.native?(x,y)=>page.mouse.click(x,y,{button:'left'}):undefined});
    const clicked=()=>page.evaluate(()=>window.__log.slice());
    // Shared bits of Muse's look, injected into the page.
    const kit=`
      window.menuOf=(rows,header)=>{const m=document.createElement('div');m.id='muse-popup';m.style.cssText='position:fixed;left:200px;top:260px;width:210px;background:#fff;border:1px solid #ccc;padding:6px';
        const h=document.createElement('div');h.textContent=header;h.style.color='#777';m.append(h);
        for(const [label,cls] of rows){if(label==='EMOJI'){const e=document.createElement('div');e.style.cssText='display:flex;gap:4px';for(const ch of ['👍','❤️','😂','😮','😳','🙏','+']){const b=document.createElement('button');b.textContent=ch;b.onclick=()=>window.__log.push('emoji');e.append(b);}m.append(e);continue;}
          const r=document.createElement(cls==='button'?'button':'div');r.style.cssText='padding:6px;cursor:pointer;display:block;width:100%;text-align:left;border:0;background:none';r.innerHTML='<svg width="14" height="14"><path d="M1 1h12v12z"/></svg> <span>'+label+'</span>';r.onclick=()=>window.__log.push(label);m.append(r);}
        document.body.append(m);return m;};
      document.addEventListener('keydown',e=>{if(e.key==='Escape')document.getElementById('muse-popup')?.remove();});   // Muse closes its menu on Escape
      window.toolbar=(root,onDots)=>{const bar=document.createElement('div');bar.className='msg-actions';bar.style.cssText='display:flex;gap:6px;margin-top:4px';
        const mk=(svg,fn)=>{const d=document.createElement('div');d.className='ic';d.style.cssText='width:22px;height:22px;display:flex;align-items:center;justify-content:center';d.innerHTML=svg;if(fn)fn(d);return d;};
        bar.append(mk('<svg width="18" height="18" viewBox="0 0 18 18"><circle cx="9" cy="9" r="7" fill="none" stroke="#000"/><path d="M6 11q3 3 6 0" fill="none" stroke="#000"/></svg>',d=>d.onclick=()=>window.__log.push('react')));
        bar.append(mk('<svg width="18" height="18" viewBox="0 0 18 18"><path d="M3 9v6h12V9M9 2v9M6 5l3-3 3 3" fill="none" stroke="#000"/></svg>',d=>d.onclick=()=>window.__log.push('share-icon')));
        bar.append(mk('<svg width="18" height="18" viewBox="0 0 18 18"><circle cx="3" cy="9" r="1.5"/><circle cx="9" cy="9" r="1.5"/><circle cx="15" cy="9" r="1.5"/></svg>',onDots));
        root.append(bar);};
    `;
    // 1) "…" is a plain div icon (no role, no label) that opens on pointerdown only; menu rows are plain divs under a timestamp.
    let id=await scene(`()=>{${kit};const a=document.getElementById('reply');
      toolbar(a,d=>{d.onpointerdown=()=>{if(!document.getElementById('muse-popup'))menuOf([['Trả lời'],['Tải xuống']],'Hôm nay lúc 14:59');};});}`);
    await run(id);assert.deepEqual(await clicked(),['Tải xuống'],'1: plain-div … opens on pointerdown, Download (2nd row, under a timestamp header) clicked, nothing else');
    // 2) toolbar exists only while hovered (JS), same menu.
    id=await scene(`()=>{${kit};const a=document.getElementById('reply');
      a.addEventListener('mouseenter',()=>{if(!a.querySelector('.msg-actions'))toolbar(a,d=>{d.onclick=()=>menuOf([['Trả lời','button'],['Tải xuống','button']],'Hôm nay lúc 14:59');});});}`);
    await run(id);assert.deepEqual(await clicked(),['Tải xuống'],'2: hover-only toolbar revealed by hover events, then Download clicked');
    // 3) no "…" at all, right-click opens the 4-row menu (emoji row, Trả lời, Chia sẻ, Tải xuống).
    id=await scene(`()=>{${kit};const a=document.getElementById('reply');
      a.addEventListener('contextmenu',e=>{e.preventDefault();menuOf([['EMOJI'],['Trả lời'],['Chia sẻ'],['Tải xuống']],'Hôm nay lúc 15:18');});}`);
    await run(id);assert.deepEqual(await clicked(),['Tải xuống'],'3: right-click menu: Download is the 4th row; Reply/Share/emoji untouched');
    // 4) menu items are role=menuitem buttons.
    id=await scene(`()=>{${kit};const a=document.getElementById('reply');
      a.addEventListener('contextmenu',e=>{e.preventDefault();const m=menuOf([['EMOJI'],['Trả lời','button'],['Chia sẻ','button'],['Tải xuống','button']],'Hôm nay lúc 15:18');m.setAttribute('role','menu');m.querySelectorAll('button').forEach(b=>{if(b.textContent.length>2)b.setAttribute('role','menuitem');});});}`);
    await run(id);assert.deepEqual(await clicked(),['Tải xuống'],'4: role=menu / menuitem version of the right-click menu');
    // 5) the page ignores scripted events (isTrusted check): the real mouse right-click is the route that works.
    id=await scene(`()=>{${kit};const a=document.getElementById('reply');
      a.addEventListener('contextmenu',e=>{if(!e.isTrusted)return;e.preventDefault();menuOf([['EMOJI'],['Trả lời'],['Chia sẻ'],['Tải xuống']],'Hôm nay lúc 15:18');});}`);
    await run(id);assert.deepEqual(await clicked(),['Tải xuống'],'5: trusted-only page: real right-click route downloads');
    // 6) "…" opens a menu whose first row is Download -> refused; the right-click route is then used and is correct.
    id=await scene(`()=>{${kit};const a=document.getElementById('reply');
      toolbar(a,d=>{d.onclick=()=>{if(!document.getElementById('muse-popup'))menuOf([['Tải xuống'],['Trả lời']],'Hôm nay lúc 14:59');};});
      a.addEventListener('contextmenu',e=>{e.preventDefault();menuOf([['EMOJI'],['Trả lời'],['Chia sẻ'],['Tải xuống']],'Hôm nay lúc 15:18');});}`);
    await run(id);assert.deepEqual(await clicked(),['Tải xuống'],'6: wrong-row "…" menu refused without clicking, right-click menu used');
    // 7) every menu has Download in the wrong row -> nothing clicked, clear error naming each route.
    id=await scene(`()=>{${kit};const a=document.getElementById('reply');
      toolbar(a,d=>{d.onclick=()=>{if(!document.getElementById('muse-popup'))menuOf([['Tải xuống'],['Trả lời']],'Hôm nay lúc 14:59');};});
      a.addEventListener('contextmenu',e=>{e.preventDefault();menuOf([['EMOJI'],['Tải xuống'],['Chia sẻ'],['Trả lời']],'Hôm nay lúc 15:18');});}`);
    await assert.rejects(run(id),/chuột phải vào video.*Dòng thứ tư.*nút … cạnh video.*Dòng thứ hai/s,'7: all routes refused with a readable reason');
    assert.deepEqual(await clicked(),[],'7: a Download in the wrong row is never clicked');
    // 8) nothing opens anything -> error lists what is next to the clip so the selector can be tuned.
    id=await scene(`()=>{${kit};const a=document.getElementById('reply');toolbar(a,d=>{d.onclick=()=>window.__log.push('dots-did-nothing');});}`);
    await assert.rejects(run(id),/Chưa tìm thấy nút tải của đúng video[\s\S]*Biểu tượng gần clip/,'8: unknown UI gives a diagnostic message');
    assert.ok(!(await clicked()).includes('Tải xuống'),'8: no download click');
    // 9) direct (non-soft) calls keep the old strict messages.
    id=await scene(`()=>{}`);
    await assert.rejects(page.evaluate(downloadAction,{id,phase:'auto'}),/menu …/,'9: strict mode still throws when there is no …');
    // 10) a Download link that already sits elsewhere on the page is never used.
    id=await scene(`()=>{${kit};const old=document.createElement('button');old.textContent='Tải xuống';old.onclick=()=>window.__log.push('WRONG-direct');document.body.append(old);
      document.getElementById('reply').addEventListener('contextmenu',e=>{e.preventDefault();menuOf([['EMOJI'],['Trả lời'],['Chia sẻ'],['Tải xuống']],'Hôm nay lúc 15:18');});}`);
    await run(id);assert.deepEqual(await clicked(),['Tải xuống'],'10: pre-existing Download control outside the clip menu untouched');
    // 11) A live pointer click on the exact clip-owned command saves actual media.
    // The popup changed row order and wording, but explicitly belongs to this opener.
    id=await scene(`()=>{${kit};const a=document.getElementById('reply');
      toolbar(a,d=>{d.setAttribute('aria-controls','muse-popup');d.onclick=()=>{
        const m=menuOf([['Tải về','button'],['Chia sẻ','button'],['Trả lời','button']],'Hôm nay lúc 15:18');
        m.setAttribute('role','menu');const b=m.querySelector('button');
        b.onclick=e=>{if(!e.isTrusted)return;
          window.__log.push('Tải về');const link=document.createElement('a');link.href=window.__testVideoBlob;link.download='muse-result.webm';m.append(link);link.click();};
      };});}`);
    // Keep the tracker fixture on its Muse origin, but use a fixture-backed
    // blob for the download: browser-initiated downloads bypass page routing.
    await page.evaluate(clip=>{window.__testVideoBlob=URL.createObjectURL(new Blob([Uint8Array.from(atob(clip),c=>c.charCodeAt(0))],{type:'video/webm'}));},bytes.toString('base64'));
    const downloading=page.waitForEvent('download',{timeout:12000});
    await run(id,{native:true});
    const downloaded=await downloading;
    assert.equal(downloaded.suggestedFilename(),'muse-result.webm');
    const resultPath=path.join(dir,'saved.webm');await downloaded.saveAs(resultPath);
    assert.deepEqual(await fs.readFile(resultPath),bytes,'11: complete video bytes saved, not just opening the menu');
    assert.deepEqual(await clicked(),['Tải về']);
    // 12) Muse 12/2026 labels the command «Lưu»: 2nd row of "…".
    id=await scene(`()=>{${kit};const a=document.getElementById('reply');
      toolbar(a,d=>{d.onclick=()=>{if(!document.getElementById('muse-popup'))menuOf([['Trả lời'],['Lưu']],'Hôm nay lúc 22:15');};});}`);
    await run(id);assert.deepEqual(await clicked(),['Lưu'],'12: "…" menu with «Lưu» as the 2nd row');
    // 13) «Lưu» is the 3rd row of the right-click menu (with the emoji row, without it, and with rows after it).
    for(const rows of ["[['EMOJI'],['Trả lời'],['Lưu']]","[['Trả lời'],['Chia sẻ'],['Lưu']]","[['Trả lời'],['Chia sẻ'],['Lưu'],['Xoá']]"]){
      id=await scene(`()=>{${kit};const a=document.getElementById('reply');
        a.addEventListener('contextmenu',e=>{e.preventDefault();if(!document.getElementById('muse-popup'))menuOf(${rows},'Hôm nay lúc 22:15');});}`);
      await run(id);assert.deepEqual(await clicked(),['Lưu'],'13: right-click «Lưu» '+rows);
    }
    // 14) role=menuitem version, clicked with a real mouse (native route).
    id=await scene(`()=>{${kit};const a=document.getElementById('reply');
      toolbar(a,d=>{d.onclick=()=>{if(document.getElementById('muse-popup'))return;const m=menuOf([['Trả lời','button'],['Lưu','button']],'Hôm nay lúc 22:15');m.setAttribute('role','menu');
        m.querySelectorAll('button').forEach(b=>{b.setAttribute('role','menuitem');b.onclick=e=>window.__log.push(b.textContent.trim()+(e.isTrusted?' (real)':''));});};});}`);
    await run(id,{native:true});assert.deepEqual(await clicked(),['Lưu (real)'],'14: «Lưu» menuitem clicked by the real mouse');
    // 15) a «Lưu» that is not in a message menu (no «Trả lời»: a settings card, a dialog) is never clicked.
    id=await scene(`()=>{${kit};const a=document.getElementById('reply');
      toolbar(a,d=>{d.onclick=()=>{if(!document.getElementById('muse-popup'))menuOf([['Huỷ'],['Lưu']],'Lưu cài đặt?');};});}`);
    await assert.rejects(run(id),/Chưa tìm thấy nút tải/,'15: unrelated Save dialog');
    assert.deepEqual(await clicked(),[],'15: nothing clicked');
    // 16) the real mouse click does not register (window covered / not focused): the same row is pressed by script, once.
    id=await scene(`()=>{${kit};const a=document.getElementById('reply');
      a.addEventListener('contextmenu',e=>{e.preventDefault();if(document.getElementById('muse-popup'))return;const m=menuOf([['EMOJI'],['Trả lời'],['Chia sẻ'],['Tải xuống']],'Hôm nay lúc 22:15');
        m.lastElementChild.onclick=()=>{window.__log.push('Tải xuống');m.remove();};});}`);
    const press=(started)=>triggerDownload({id,signal:{aborted:false},delay,stopped,abortable:p=>p,call:arg=>page.evaluate(downloadAction,arg),leftClick:async()=>{},started});
    await press(()=>false);assert.deepEqual(await clicked(),['Tải xuống'],'16: swallowed real click is repeated by script');
    // 17) Muse 12/2026, taken from a real diagnostics file: no role attributes, a finished clip is a wrapper with only its
    // poster picture (no <video>), an older clip sits above the prompt, and animated avatar videos play inside the chat area.
    const posterChat=async({extra=''}={})=>{
      const id='p'+(++n),prompt='Poster scene '+n;
      await page.evaluate(()=>{const m=globalThis[Symbol.for('MuseVideoStudio.promptTrackers.v1')];if(m){for(const s of m.values())s.observer?.disconnect();m.clear();}});
      await page.setContent('<!doctype html><body style="font:14px sans-serif"><main><div id="scroll"><div id="list"></div></div><div><textarea></textarea></div></main>');
      await page.evaluate(()=>{window.__log=[];window.__wrap=(poster)=>{const row=document.createElement('div');row.className='row';
        row.innerHTML='<div class="relative max-w-full"><div data-testid="hatch-chat-attachment-presentation-video"><span style="display:contents"><div data-hatch-thread-media data-hatch-video-wrapper data-hatch-video-ready="false" role="button" tabindex="0" style="position:relative;width:280px;height:158px;background:#345"><img alt="" aria-hidden="true" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none"><span aria-hidden="true">0:06</span></div></span></div></div>';
        const w=row.querySelector('[data-hatch-video-wrapper]');if(poster){w.setAttribute('data-hatch-video-poster',poster);w.querySelector('img').src=poster;}
        document.getElementById('list').append(row);return w;};
        window.__wrap('/old-poster.jpg');});
      await page.evaluate(beginTracking,{id,prompt});
      await page.evaluate(({prompt})=>{const row=document.createElement('div');row.className='row';row.innerHTML='<div class="relative flex w-full flex-col items-end"><div class="hatch-chat-groupable-bubble"><p></p></div></div>';row.querySelector('p').textContent=prompt;document.getElementById('list').append(row);},{prompt});
      await page.evaluate(()=>{const row=document.createElement('div');row.className='row';row.innerHTML='<div><div>Video của bạn đã xong.</div></div><div data-hatch-avatar-host><video data-hatch-avatar-layer src="/avatar.webm" width="40" height="40"></video></div>';document.getElementById('list').append(row);});
      if(extra)await page.evaluate(extra);
      return id;
    };
    let pid=await posterChat();
    let seen=await page.evaluate(pollTracking,{id:pid});
    assert.equal(seen.ready,false,'17a: no clip yet (the avatar video is not a result, the old clip is above the prompt)');
    await page.evaluate(()=>{const w=window.__wrap('');w.id='new';});
    seen=await page.evaluate(pollTracking,{id:pid});assert.equal(seen.ready,false,'17b: a wrapper without a poster is still being made');
    await page.evaluate(()=>{const w=document.getElementById('new');w.setAttribute('data-hatch-video-poster','/new-poster.jpg');w.querySelector('img').src='/new-poster.jpg';
      w.addEventListener('contextmenu',e=>{e.preventDefault();if(document.getElementById('muse-popup'))return;const m=document.createElement('div');m.id='muse-popup';m.style.cssText='position:fixed;left:300px;top:200px;width:200px;background:#fff';
        for(const label of ['Trả lời','Chia sẻ','Tải xuống']){const b=document.createElement('button');b.textContent=label;b.style.cssText='display:block;width:100%';b.onclick=()=>{window.__log.push(label);m.remove();};m.append(b);}m.prepend(Object.assign(document.createElement('div'),{textContent:'Hôm nay lúc 23:40'}));document.body.append(m);});});
    for(let i=0;i<20&&!(seen=await page.evaluate(pollTracking,{id:pid})).ready;i++)await delay(100);
    assert.equal(seen.ready,true,'17c: the poster-only clip is the result: '+JSON.stringify(seen));
    assert.match(seen.url,/new-poster/);
    await run(pid,{native:true});assert.deepEqual(await clicked(),['Tải xuống'],'17d: right-click on the poster wrapper → «Tải xuống»');
    await page.evaluate(()=>{const w=document.getElementById('new'),v=document.createElement('video');v.src='/clip.webm';v.width=280;w.querySelector('img').remove();w.setAttribute('data-hatch-video-src','/clip.webm');w.prepend(v);});
    seen=await page.evaluate(pollTracking,{id:pid});assert.equal(seen.ready,true,'17e: the <video> mounted later is the same clip');
    await page.evaluate(()=>window.__wrap('/second-poster.jpg'));
    await assert.rejects(page.evaluate(downloadAction,{id:pid,phase:'context'}),/nhiều video/,'17f: two clips after one prompt stay ambiguous');
    console.log('PASS: download routes (right-click «Tải xuống», real right-click, "…" «Lưu») — plain-div / hover-only / role=menu menus, wrong rows refused, diagnostics on failure.');
  } finally { await browser?.close(); await fs.rm(dir,{recursive:true,force:true}); }
})().catch(error=>{console.error(error);process.exit(1);});
