const { EventEmitter } = require('node:events');
const fs = require('node:fs/promises');
const path = require('node:path');
const {ensureAttachmentInput}=require('./attachment-input.cjs');
const {capturePlaywrightDownload}=require('./download-capture.cjs');
const { createSessionStore } = require('./session-store.cjs');

const markerText = 'MuseVideoStudio dedicated browser profile\n';
function samePath(a, b) {
  const left = path.resolve(a), right = path.resolve(b);
  return process.platform === 'win32' ? left.toLowerCase() === right.toLowerCase() : left === right;
}
function identity(stat) { return { dev:stat.dev, ino:stat.ino, birthtimeMs:stat.birthtimeMs }; }
function sameIdentity(stat, saved) { return stat.dev === saved.dev && stat.ino === saved.ino && stat.birthtimeMs === saved.birthtimeMs; }
async function ownedDirectory(directory, saved) {
  let stat;
  try { stat = await fs.lstat(directory); } catch(e) { if(e.code === 'ENOENT' && saved) return null; throw e; }
  if (stat.isSymbolicLink() || !stat.isDirectory() || !samePath(await fs.realpath(directory),directory)) throw Error('Unsafe profile directory');
  if (saved) { if(!sameIdentity(stat,saved)) throw Error('Profile directory was replaced'); return stat; }
  const marker = path.join(directory,'.muse-studio-profile'), markerStat = await fs.lstat(marker);
  if (!markerStat.isFile() || markerStat.isSymbolicLink() || await fs.readFile(marker,'utf8') !== markerText) throw Error('Profile ownership missing');
  return stat;
}
async function backupFile(file, saved, authorized = false) {
  if (typeof file !== 'string' || !path.isAbsolute(file)) throw Error('Unsafe session file');
  let stat;
  try { stat = await fs.lstat(file); } catch(e) { if(e.code === 'ENOENT') return null; throw e; }
  if (stat.isSymbolicLink() || !stat.isFile() || !samePath(await fs.realpath(file),file)) throw Error('Unsafe session file');
  if (authorized && (!saved || !sameIdentity(stat,saved))) throw Error('Session file was replaced');
  return stat;
}
function museURL(value) {
  try { const u = new URL(value); return u.protocol === 'https:' && (u.hostname === 'muse.ai' || u.hostname.endsWith('.muse.ai')); }
  catch { return false; }
}
async function ownProfile(directory) {
  if (typeof directory !== 'string' || !path.isAbsolute(directory)) throw Error('Cần thư mục hồ sơ riêng có đường dẫn đầy đủ.');
  await fs.mkdir(directory, { recursive: true });
  const marker = path.join(directory, '.muse-studio-profile');
  try {
    if (await fs.readFile(marker, 'utf8') !== markerText) throw Error('Invalid profile marker');
  } catch (e) {
    if (e.code !== 'ENOENT' || (await fs.readdir(directory)).length) throw Error('Không dùng thư mục Chrome cá nhân. Hãy chọn thư mục hồ sơ riêng trống cho Muse Studio.');
    await fs.writeFile(marker, markerText, { flag: 'wx', mode: 0o600 });
  }
}
function toElectron(cookie) {
  return {
    domain: cookie.domain, path: cookie.path || '/', name: cookie.name, value: cookie.value,
    hostOnly: !cookie.domain.startsWith('.'), secure: Boolean(cookie.secure), httpOnly: Boolean(cookie.httpOnly),
    sameSite: ({ Strict: 'strict', Lax: 'lax', None: 'no_restriction' })[cookie.sameSite] || 'unspecified',
    session: cookie.expires === -1 || cookie.expires === undefined,
    ...(cookie.expires >= 0 ? { expirationDate: cookie.expires } : {})
  };
}
function toPlaywright(cookie) {
  // Chromium interprets a domain without a leading dot as host-only. Preserve
  // the exact cookie path instead of deriving a parent directory from its URL.
  return {
    name: cookie.name, value: cookie.value, domain: cookie.domain || new URL(cookie.url).hostname,
    path: cookie.path || '/', secure: Boolean(cookie.secure), httpOnly: Boolean(cookie.httpOnly),
    sameSite: ({ strict: 'Strict', lax: 'Lax', no_restriction: 'None' })[cookie.sameSite] || 'Lax'
  };
}

async function launchExternalBrowser({ executablePath, profileDir, sessionFile, safeStorage, onWarning = () => {}, chromium, onClosed = () => {}, headless = false, deferMuseNavigation = false, proxy }) {
  if (typeof executablePath !== 'string' || !path.isAbsolute(executablePath)) throw Error('Chọn đường dẫn Chrome hoặc Edge đầy đủ.');
  await fs.access(executablePath);
  try {if((await fs.lstat(profileDir)).isSymbolicLink())throw Error('Không dùng liên kết tới hồ sơ cá nhân.');}catch(e){if(e.code!=='ENOENT')throw e;}
  await ownProfile(profileDir);
  // Windows may spell the temp/AppData parent with an 8.3 alias. Pin the real
  // owned child path once so later safety checks compare the same directory.
  profileDir=await fs.realpath(profileDir);
  if(typeof sessionFile!=='string'||!path.isAbsolute(sessionFile))throw Error('Đường dẫn lưu phiên không hợp lệ.');
  await fs.mkdir(path.dirname(sessionFile),{recursive:true});
  sessionFile=path.join(await fs.realpath(path.dirname(sessionFile)),path.basename(sessionFile));
  const engine = chromium || require('playwright-core').chromium;
  let context, store, pollTimer, debounceTimer, pendingFlush, closePromise, clearPromise, resetReceipt, closing = false, closed = false, current, pinnedPage, pageOwner;
  const attached = new Set();
  function warning(message) { try { onWarning(message); } catch {} }
  function stopTimers() { clearInterval(pollTimer); clearTimeout(debounceTimer); }
  function selectPage() {
    if (closed || !context) throw Error('Trình duyệt tài khoản đã đóng. Hãy mở lại tài khoản.');
    if(pinnedPage){if(pinnedPage.isClosed()||!museURL(pinnedPage.url()))throw Error('Tab đã gửi prompt bị đóng hoặc đổi trang. Tool không lấy clip từ tab khác.');return pinnedPage;}
    const pages = context.pages().filter(p => !p.isClosed());
    if (current && !current.isClosed() && museURL(current.url())) return current;
    const match = pages.find(p => museURL(p.url()));
    if (match) { current = match; return match; }
    throw Error('Hãy mở trang chat trên muse.ai trong trình duyệt tài khoản.');
  }
  function assertPage() { const page = selectPage(); if (!museURL(page.url())) throw Error('Chỉ thao tác tự động trên muse.ai.'); return page; }
  function flush() {
    if (closed || closing || !store) return Promise.resolve();
    if (pendingFlush) return pendingFlush;
    pendingFlush = store.flush().finally(() => { pendingFlush = undefined; });
    return pendingFlush;
  }
  function scheduleFlush() {
    if (closed || closing) return;
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => flush().catch(() => warning('Chưa lưu được phiên đăng nhập của tài khoản.')), 150);
    debounceTimer.unref?.();
  }
  function attachPage(page) {
    if (attached.has(page)) return;
    attached.add(page); page.on('response', scheduleFlush);
    page.once('close', () => { attached.delete(page); page.removeListener('response', scheduleFlush); });
  }
  function close() {
    if (closePromise) return closePromise;
    closing = true; stopTimers();
    closePromise = (async () => {
      let failed = false;
      try { await pendingFlush; } catch { failed = true; }
      // An externally closed context cannot provide fresh cookies. Still await
      // any snapshot already in flight before allowing account cleanup.
      if (!closed) {
        try { if (store) await store.dispose(); } catch { failed = true; }
        try { if (context) await context.close(); closed = true; } catch { failed = true; }
      }
      if (failed) throw Error('Chưa lưu hoặc đóng được đầy đủ phiên trình duyệt. Có thể cần đăng nhập lại.');
    })();
    return closePromise;
  }
  function clearLogin() {
    if (clearPromise) return clearPromise;
    clearPromise = (async () => {
      try { await close(); } catch { if (!closed) throw Error('Context still running'); }
      // Verify both targets before removing anything. The receipt allows a retry
      // after a partial deletion removed the marker but left the same directory.
      if (!resetReceipt) {
        const directory = await ownedDirectory(profileDir), backup = await backupFile(sessionFile);
        resetReceipt = { directory:identity(directory), backup:backup ? identity(backup) : null };
      }
      const directory = await ownedDirectory(profileDir,resetReceipt.directory);
      await backupFile(sessionFile,resetReceipt.backup,true);
      if (directory) await fs.rm(profileDir,{recursive:true,force:false});
      const backup = await backupFile(sessionFile,resetReceipt.backup,true);
      if (backup) await fs.unlink(sessionFile);
      return true;
    })().catch(() => {
      clearPromise = undefined;
      throw Error('Chưa xóa được đầy đủ phiên đăng nhập của tài khoản. Đóng trình duyệt rồi thử lại; dữ liệu ngoài hồ sơ riêng không bị xóa.');
    });
    return clearPromise;
  }

  async function openMuse() {
    if (closed || closing) throw Error('Trình duyệt tài khoản đã đóng.');
    if (!current || current.isClosed()) current = context.pages().find(page=>!page.isClosed() && museURL(page.url())) || await context.newPage();
    await current.goto('https://muse.ai/', { waitUntil: 'domcontentloaded', timeout: 30000 });
  }
  try {
    context = await engine.launchPersistentContext(profileDir, {
      args: ['--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding'],
      executablePath, headless, acceptDownloads: true, timeout: 30000, viewport: null, ...(proxy ? { proxy } : {})
    });
    context.setDefaultTimeout(15000);
    context.on('close', () => {
      closed = true; stopTimers();
      for (const p of attached) p.removeListener('response', scheduleFlush);
      attached.clear();
      try { onClosed(); } catch {}
    });
    const cookieEvents = new EventEmitter();
    cookieEvents.get = async () => (await context.cookies()).map(toElectron);
    cookieEvents.set = async cookie => context.addCookies([toPlaywright(cookie)]);
    // Chrome persists its native profile when its context closes. There is no
    // Playwright flush-cookie-store API; the encrypted backup is flushed here.
    cookieEvents.flushStore = async () => {};
    store = createSessionStore({ session: { cookies: cookieEvents }, safeStorage, file: sessionFile, onError: warning });
    const status = await store.restore();
    if (status.error) warning(status.error);
    else if (!status.available) warning('Máy chưa hỗ trợ lưu mã hóa cookie phiên. Cookie có thời hạn vẫn được Chrome/Edge lưu trong hồ sơ.');
    store.start();
    current = deferMuseNavigation
      ? context.pages().find(p => !p.isClosed() && p.url() === 'about:blank') || await context.newPage()
      : context.pages().find(p => !p.isClosed() && museURL(p.url())) || context.pages().find(p => !p.isClosed()) || await context.newPage();
    for (const p of context.pages()) attachPage(p);
    context.on('page', attachPage);
    if (!deferMuseNavigation) await openMuse();
    pollTimer = setInterval(() => {
      if (!closed && !closing) flush().catch(() => warning('Chưa lưu được phiên đăng nhập của tài khoản.'));
    }, 2000);
    pollTimer.unref?.();
    return {
      external: true,
      proxyServer: proxy?.server || '',
      pinPage:owner=>{if(pageOwner&&pageOwner!==owner)throw Error('Tab này đang giữ một cảnh chưa hoàn tất.');const page=assertPage();pinnedPage=page;pageOwner=owner;},
      releasePage:owner=>{if(pageOwner===owner){pinnedPage=undefined;pageOwner=undefined;}},
      isDestroyed: () => closed,
      isSessionEnabled: () => Boolean(store?.isEnabled()),
      openMuse,
      clearLogin,
      url: () => { if(pinnedPage)return pinnedPage.url();try { return selectPage().url(); } catch { return current && !current.isClosed() ? current.url() : ''; } },
      show: async () => {
        if (closed) throw Error('Trình duyệt tài khoản đã đóng.');
        const page = pinnedPage || (current && !current.isClosed() ? current : context.pages().find(p => !p.isClosed()));
        if (!page||page.isClosed()) throw Error('Trình duyệt tài khoản không có tab đang mở.');
        await page.bringToFront();
      },
      evaluate: (fn, arg) => assertPage().evaluate(fn, arg),
      upload: async (selector, files, {composerSelector,signal}={}) => {
        const page = assertPage();
        if (!Array.isArray(files) || !files.length) throw Error('Chọn ít nhất một ảnh tham chiếu.');
        await Promise.all(files.map(file => fs.access(file)));
        const input = page.locator(selector);
        const check=()=>{assertPage();if(signal?.aborted)throw Object.assign(Error('Đã dừng tải ảnh; chưa gửi prompt.'),{name:'AbortError'});};
        let chooserTask,finished=false,attachmentClaimed=false;
        const setInput=async()=>{
          check();
          if(await input.count()!==1)throw Error('Không xác định được ô tải ảnh duy nhất. Mở nút + trên Muse hoặc chỉnh selector.');
          if(files.length>1&&await input.getAttribute('multiple')===null)throw Error('Ô tải ảnh Muse hiện tại chỉ nhận một ảnh.');
          check();if(attachmentClaimed){if(chooserTask)await chooserTask;return;}attachmentClaimed=true;
          await input.setInputFiles(files);
        };
        const count=await input.count();
        if(count===1)return setInput();
        if(count>1||!composerSelector)throw Error('Không xác định được ô tải ảnh duy nhất. Mở nút + trên Muse hoặc chỉnh selector.');
        const onChooser=chooser=>{
          if(finished||attachmentClaimed)return;
          attachmentClaimed=true;chooserTask=(async()=>{
            check();
            if(files.length>1&&!chooser.isMultiple())throw Error('Ô tải ảnh Muse hiện tại chỉ nhận một ảnh.');
            await chooser.setFiles(files);
          })();
          chooserTask.catch(()=>{});
        };
        page.on('filechooser',onChooser);
        try{
          const deadline=Date.now()+6000;let first=true,lastMessage='Chưa mở được ô tải ảnh.';
          while(Date.now()<deadline){
            check();
            if(chooserTask){await chooserTask;return;}
            const found=await input.count();
            if(chooserTask){await chooserTask;return;}
            if(found===1){await setInput();return;}
            if(found>1)throw Error('Không xác định được ô tải ảnh duy nhất.');
            const state=await page.evaluate(ensureAttachmentInput,{composerSelector,fileInputSelector:selector,reset:first});first=false;
            lastMessage=state.message||lastMessage;
            if(chooserTask){await chooserTask;return;}
            await new Promise(resolve=>setTimeout(resolve,100));
          }
          throw Error(lastMessage+' Chưa gửi prompt; kiểm tra nút đính kèm trong Muse.');
        }finally{finished=true;page.off('filechooser',onChooser);}
      },
      pressEnter: async ({id,signal}={}) => {
        if(signal?.aborted)throw Object.assign(Error('Đã dừng gửi prompt.'),{name:'AbortError'});
        const page=assertPage();
        if(id && !await page.evaluate(id=>Boolean(globalThis[Symbol.for('MuseVideoStudio.promptTrackers.v1')]?.has(id)),id))throw Error('Tác vụ đã dừng; không gửi prompt.');
        if(signal?.aborted)throw Object.assign(Error('Đã dừng gửi prompt.'),{name:'AbortError'});
        await page.keyboard.press('Enter');
      },
      click: async selector => {
        const page = assertPage(), target = page.locator(selector);
        if (await target.count() !== 1 || !await target.isVisible() || !await target.isEnabled()) throw Error('Không xác định được nút sẵn sàng duy nhất trên Muse.');
        await target.click();
      },
      rightClick: async (x,y) => { await assertPage().mouse.click(x,y,{button:'right'}); },
      leftClick: async (x,y) => { await assertPage().mouse.click(x,y,{button:'left'}); },
      captureDownload:(target,options)=>capturePlaywrightDownload(assertPage(),target,options),
      download: async (url, target, {signal}={}) => {
        const page = assertPage();
        let parsed;
        try { parsed = new URL(url); } catch { throw Error('Địa chỉ video chưa hợp lệ.'); }
        if (parsed.username || parsed.password || !(parsed.protocol === 'https:' || (parsed.protocol === 'blob:' && museURL(parsed.pathname)))) throw Error('Chỉ tải URL video HTTPS hoặc blob của Muse.');
        await fs.mkdir(path.dirname(target), { recursive: true });
        if(signal?.aborted)throw Object.assign(Error('Đã dừng tải video.'),{name:'AbortError'});
        let activeDownload;const abort=()=>{activeDownload?.cancel().catch(()=>{});};signal?.addEventListener('abort',abort,{once:true});
        const pending = page.waitForEvent('download', { timeout: 180000 });
        pending.catch(() => {});
        try {
          await page.evaluate(source => {
            const a = document.createElement('a'); a.href = source; a.download = 'muse-video.mp4'; a.style.display = 'none';
            document.body.appendChild(a); try { a.click(); } finally { a.remove(); }
          }, url);
          const item = await pending;activeDownload=item;
          if(signal?.aborted){await item.cancel();throw Error('Stopped');}
          await item.saveAs(target);
          if (await item.failure()) throw Error('Download failed');
          return target;
        } catch { throw Error('Không tải được video trực tiếp. Nếu Muse dùng stream hoặc nút tải riêng, cần hiệu chỉnh luồng tải; không tự gửi lại prompt.'); }finally{signal?.removeEventListener('abort',abort);}
      },
      flush,
      close
    };
  } catch (error) {
    stopTimers();
    try { if (context) await context.close(); } catch {}
    throw Error('Không mở được Chrome/Edge cho tài khoản. Kiểm tra đường dẫn trình duyệt, hồ sơ riêng và kết nối Muse.');
  }
}
module.exports = { launchExternalBrowser };
