// Bản thử «Unreal (thử)»: phần cài đặt trong app. Epic chỉ cho tải Unreal Engine qua Epic Games Launcher với tài khoản Epic,
// nên Muse không tải thay được; Muse lo phần còn lại: tìm bản đã cài trên mọi ổ (tự tìm lại khi bạn cài xong),
// báo ổ nào đủ chỗ, mở Launcher đúng mục Unreal Engine, và chuẩn bị Unreal lần đầu (dịch shader) bằng một nút.
const path = require('node:path');
const fsSync = require('node:fs');
const U = require('./life-unreal.cjs');

const EPIC_DOWNLOAD = 'https://store.epicgames.com/download';   // trang tải Epic Games Launcher chính thức
const EPIC_UE = 'com.epicgames.launcher://ue';                    // mở Launcher ở mục Unreal Engine

const logOf = text => (/Log đầy đủ: (.+?)\s*$/m.exec(String(text || '')) || [])[1] || '';

function launcherPath(env = process.env, exists = p => fsSync.existsSync(p)) {
  const roots = [env['ProgramFiles(x86)'], env.ProgramFiles, 'C:\\Program Files (x86)', 'C:\\Program Files'].filter(Boolean);
  for (const r of roots) for (const arch of ['Win64', 'Win32']) {
    const p = path.join(r, 'Epic Games', 'Launcher', 'Portal', 'Binaries', arch, 'EpicGamesLauncher.exe');
    if (exists(p)) return p;
  }
  return '';
}

function createUnrealSetup({getSettings, save, notify, shell, dialog, clipboard, getMain, deps = {}}) {
  // Chỉ nhận tệp log Muse ghi trong dự án Unreal (Saved/MuseLogs/*.log), không mở tệp tuỳ ý do giao diện gửi lên
  const okLog = f => {
    if (typeof f !== 'string' || !f || !path.isAbsolute(f) || !/\.log$/i.test(f)) return '';
    const dir = path.join(U.projectRoot(getSettings().lifeUnrealProject), 'Saved', 'MuseLogs');
    const rel = path.relative(dir, path.resolve(f));
    return rel && !rel.startsWith('..') && !path.isAbsolute(rel) ? path.resolve(f) : '';
  };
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
      build: (() => { try { return require('./build-info.json'); } catch { return null; } })(),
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
      let stage = 1, p = {};
      const STAGE = {1: 'Bước 1/2: mở Unreal, dịch shader cơ bản và dựng cảnh mẫu', 2: 'Bước 2/2: vẽ cảnh mẫu để dịch shader Lumen'};
      const tick = () => {
        const min = Math.floor((Date.now() - t0) / 60000);
        // phần trăm: mỗi bước một nửa; trong bước tính theo số shader đã dịch (so với lúc nhiều nhất), bước 2 thêm số khung đã vẽ
        let within = p.most ? Math.max(0, Math.min(1, 1 - p.left / p.most)) : null;
        if (stage === 2 && p.frames) within = Math.max(within || 0, p.frame / p.frames);
        const pct = within === null ? null : Math.round(((stage - 1) + within) * 50);
        const parts = [`Đang chuẩn bị Unreal ${ue.version} · ${STAGE[stage]}`, `đã chạy ${min} phút`];
        if (p.left !== undefined) parts.push(`còn ${p.left.toLocaleString('vi-VN')} shader`);
        if (stage === 2 && p.frames) parts.push(`khung mẫu ${p.frame}/${p.frames}`);
        set({progress: parts.join(' · '), pct, stage, last: p.last || (p.started ? 'Unreal đã khởi động' : 'Đang mở Unreal…'), elapsed: min});
      };
      const timer = setInterval(tick, 3000); timer.unref?.();
      set({busy: true, error: '', done: ''}); tick();
      try {
        const warm = await U.prepareUnreal({ue, root: U.projectRoot(getSettings().lifeUnrealProject), signal: controller.signal, launch: deps.launch,
          onStage: n => { stage = n; p = {}; tick(); },
          onLine: line => { U.ueProgress(line, p); }});
        getSettings().lifeUnrealWarm = {version: ue.version, at: Date.now()};
        if (warm?.manifestForm) getSettings().lifeUnrealManifest = warm.manifestForm;   // cách truyền hàng đợi vẽ đã chạy được trên máy này
        await save();
        set({done: `Unreal ${ue.version} đã sẵn sàng (${Math.max(1, Math.round((Date.now() - t0) / 60000))} phút).`});
        return {ok: true};
      } catch (e) {
        if (controller.signal.aborted) { set({error: ''}); return {ok: false, stopped: true}; }
        set({error: String(e?.message || e).slice(0, 3000)});
        throw e;
      } finally {
        clearInterval(timer); job = null; set({busy: false, progress: '', pct: null, last: ''});
      }
    },
    lifeUnrealStop: async () => { job?.abort(); return true; },
    // Sao chép lỗi + toàn bộ log của lần chạy Unreal gần nhất (tệp có tên trong dòng «Log đầy đủ: …») để dán gửi hỗ trợ.
    lifeUnrealCopyLog: async ({file: asked, note} = {}) => {
      const file = asked ? okLog(asked) : logOf(state.error);
      let text = '';
      if (file) { try { text = await require('node:fs/promises').readFile(file, 'utf8'); } catch {} }
      if (text.length > 400000) text = '… (cắt bớt phần đầu, giữ 400 000 ký tự cuối)\n' + text.slice(-400000);
      const head = typeof note === 'string' && note ? note.slice(0, 5000) : !asked ? state.error : '';
      const all = [`Muse - log Unreal${head ? ':\n' + head : ''}`, file ? `--- ${file} ---\n${text || '(không đọc được tệp log)'}` : ''].filter(Boolean).join('\n\n');
      clipboard?.writeText(all);
      return {copied: all.length, file};
    },
    lifeUnrealOpenLog: async ({file: asked} = {}) => {
      const file = asked ? okLog(asked) : logOf(state.error);
      if (file && fsSync.existsSync(file)) shell.showItemInFolder(file);
      else await shell.openPath(file ? path.dirname(file) : path.join(U.projectRoot(getSettings().lifeUnrealProject), 'Saved'));
      return {file};
    },
  };
  return {handlers, status: () => ({...state})};
}

module.exports = {createUnrealSetup, launcherPath, EPIC_DOWNLOAD, EPIC_UE};
