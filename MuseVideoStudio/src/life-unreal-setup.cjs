// Bản thử «Unreal (thử)»: phần cài đặt trong app. Epic chỉ cho tải Unreal Engine qua Epic Games Launcher với tài khoản Epic,
// nên Muse không tải thay được; Muse lo phần còn lại: tìm bản đã cài trên mọi ổ (tự tìm lại khi bạn cài xong),
// báo ổ nào đủ chỗ, mở Launcher đúng mục Unreal Engine, và chuẩn bị Unreal lần đầu (dịch shader) bằng một nút.
const path = require('node:path');
const fsSync = require('node:fs');
const U = require('./life-unreal.cjs');

const EPIC_DOWNLOAD = 'https://store.epicgames.com/download';   // trang tải Epic Games Launcher chính thức
const EPIC_UE = 'com.epicgames.launcher://ue';                    // mở Launcher ở mục Unreal Engine

function launcherPath(env = process.env, exists = p => fsSync.existsSync(p)) {
  const roots = [env['ProgramFiles(x86)'], env.ProgramFiles, 'C:\\Program Files (x86)', 'C:\\Program Files'].filter(Boolean);
  for (const r of roots) for (const arch of ['Win64', 'Win32']) {
    const p = path.join(r, 'Epic Games', 'Launcher', 'Portal', 'Binaries', arch, 'EpicGamesLauncher.exe');
    if (exists(p)) return p;
  }
  return '';
}

function createUnrealSetup({getSettings, save, notify, shell, dialog, getMain, deps = {}}) {
  let state = {busy: false, progress: '', error: '', done: ''};
  let job = null;
  const set = next => { state = {...state, ...next}; notify(); };
  const check = async () => {
    const s = getSettings();
    const {installed: found, pending, log} = await U.scanUnreal(deps).catch(e => ({installed: [], pending: [], log: ['Lỗi khi tìm Unreal: ' + (e?.message || e)]}));
    console.log('[Muse] Tìm Unreal:\n' + log.join('\n'));
    let use = null;
    try { use = await U.findUnreal(s.lifeUnreal, deps); } catch {}
    const drives = await U.driveSpace(deps).catch(() => []);
    return {
      found: found.map(f => ({version: f.version, root: f.root})), pending, log, use, drives, need: U.NEED_GB,
      launcher: Boolean(launcherPath(deps.env, deps.exists)), project: U.projectRoot(s.lifeUnrealProject),
      prepared: s.lifeUnrealWarm && use && s.lifeUnrealWarm.version === use.version ? s.lifeUnrealWarm : null,
    };
  };
  const handlers = {
    lifeUnrealCheck: check,
    lifeUnrealOpenEpic: async () => {
      const has = Boolean(launcherPath(deps.env, deps.exists));
      await shell.openExternal(has ? EPIC_UE : EPIC_DOWNLOAD);
      return {launcher: has};
    },
    lifeUnrealChoose: async () => {   // chọn thư mục Unreal (UE_5.x) nếu Muse không tự tìm được, ví dụ cài ở thư mục lạ
      const picked = await dialog.showOpenDialog(getMain(), {title: 'Chọn thư mục Unreal Engine (ví dụ C:\\Program Files\\Epic Games\\UE_5.9, hoặc thư mục Engine\\Binaries\\Win64 bên trong)', properties: ['openDirectory']});
      if (picked.canceled || !picked.filePaths[0]) return check();
      const {exe} = await U.unrealFromFolder(picked.filePaths[0], deps);
      await U.findUnreal(exe, deps);
      getSettings().lifeUnreal = exe; await save(); notify();
      return check();
    },
    lifeUnrealPrepare: async () => {
      if (state.busy) return {busy: true};
      const ue = await U.findUnreal(getSettings().lifeUnreal, deps);
      const controller = new AbortController();
      job = controller;
      const t0 = Date.now();
      let detail = '';
      const tick = () => set({progress: `Đang chuẩn bị Unreal ${ue.version} lần đầu (dịch shader) · ${Math.floor((Date.now() - t0) / 60000)} phút${detail ? ' · ' + detail : ''}`});
      const timer = setInterval(tick, 15000); timer.unref?.();
      set({busy: true, error: '', done: ''}); tick();
      try {
        await U.prepareUnreal({ue, root: U.projectRoot(getSettings().lifeUnrealProject), signal: controller.signal, launch: deps.launch,
          onLine: line => {
            const m = /(\d[\d,.]*)\s+(?:shaders?|jobs?)\s+(?:left|remaining)/i.exec(line) || /Remaining[^\d]*(\d[\d,.]*)/i.exec(line);
            if (m) detail = `còn ${m[1]} shader`;
            else if (/MoviePipeline|LogMovieRenderPipeline/.test(line) && /frame/i.test(line)) detail = 'đang vẽ cảnh mẫu';
          }});
        getSettings().lifeUnrealWarm = {version: ue.version, at: Date.now()}; await save();
        set({done: `Unreal ${ue.version} đã sẵn sàng (${Math.max(1, Math.round((Date.now() - t0) / 60000))} phút).`});
        return {ok: true};
      } catch (e) {
        if (controller.signal.aborted) { set({error: ''}); return {ok: false, stopped: true}; }
        set({error: String(e?.message || e).slice(0, 900)});
        throw e;
      } finally {
        clearInterval(timer); job = null; set({busy: false, progress: ''});
      }
    },
    lifeUnrealStop: async () => { job?.abort(); return true; },
  };
  return {handlers, status: () => ({...state})};
}

module.exports = {createUnrealSetup, launcherPath, EPIC_DOWNLOAD, EPIC_UE};
