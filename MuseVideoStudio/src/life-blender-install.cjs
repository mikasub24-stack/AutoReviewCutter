const fs = require('node:fs/promises');
const { createWriteStream } = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { Transform, Readable } = require('node:stream');
const { pipeline } = require('node:stream/promises');
const { execFile } = require('node:child_process');
const { promisify } = require('node:util');
const { findBlender } = require('./life-blender.cjs');

const VERSION = '4.2.23';
const FOLDER = 'blender-' + VERSION + '-windows-x64';
const SIZE = 383193007;
const SHA256 = '82e791475779a7342424a480bdde9a20b43710da9264c60346125aa16cd910cb';
const URLS = ['download.blender.org', 'mirror.blender.org'].map(host => `https://${host}/release/Blender4.2/${FOLDER}.zip`);
const run = promisify(execFile);

async function downloadArchive(url, dest, { signal, report, fetchFn = fetch, size = SIZE, digest = SHA256 }) {
  const timeout = new AbortController();
  const combined = AbortSignal.any([timeout.signal, ...(signal ? [signal] : [])]);
  let idle;
  const arm = () => {
    clearTimeout(idle);
    idle = setTimeout(() => timeout.abort(), 45000);
    idle.unref();
  };
  const total = setTimeout(() => timeout.abort(), 45 * 60 * 1000);
  total.unref();
  arm();
  try {
    const res = await fetchFn(url, { signal: combined, redirect: 'error' });
    if (res.status !== 200 || !res.body) {
      await res.body?.cancel();
      throw Error('HTTP ' + res.status);
    }
    const len = res.headers.get('content-length');
    if (len !== null && Number(len) !== size) {
      await res.body.cancel();
      throw Error('Dung lượng gói tải không đúng.');
    }
    const hash = createHash('sha256');
    let bytes = 0, progress = -1;
    const meter = new Transform({ transform(chunk, _enc, cb) {
      bytes += chunk.length;
      if (bytes > size) return cb(Error('Gói tải vượt dung lượng dự kiến.'));
      arm();
      hash.update(chunk);
      const pct = Math.floor(bytes / size * 100);
      if (pct !== progress) { progress = pct; report('download', pct); }
      cb(null, chunk);
    } });
    await pipeline(Readable.fromWeb(res.body), meter, createWriteStream(dest, { flags: 'wx' }), { signal: combined });
    if (bytes !== size || hash.digest('hex') !== digest) throw Error('Gói Blender không qua kiểm tra SHA-256.');
  } finally {
    clearTimeout(idle);
    clearTimeout(total);
  }
}

async function unpack(archive, dest, signal) {
  const exe = path.join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'tar.exe');
  await run(exe, ['-xf', archive, '-C', dest], { windowsHide: true, signal, timeout: 300000 });
}

function createBlenderRuntime({ root, configured, platform = process.platform, arch = process.arch, locate = findBlender, download = downloadArchive, extract = unpack }) {
  const installed = path.join(root, FOLDER, 'blender.exe');
  let ready, pending;
  const present = file => fs.stat(file).then(s => s.isFile(), () => false);
  async function locateReady() {
    const custom = configured();
    if (ready && (!custom || ready.custom === custom)) {
      if (!path.isAbsolute(ready.exe) || await present(ready.exe)) return ready.exe;
      ready = null;
    }
    for (const candidate of [custom, await present(installed) ? installed : null, ''].filter(x => x || x === '')) {
      try { const exe = await locate(candidate || undefined); ready = { exe, custom }; return exe; } catch {}
    }
    return null;
  }

  async function prepare({ signal, report = () => {} } = {}) {
    const found = await locateReady();
    signal?.throwIfAborted();
    if (found) return found;
    if (platform !== 'win32' || arch !== 'x64') throw Error('Chưa tìm thấy Blender 4.2+. Bấm «Chọn Blender…» để chọn Blender trên máy.');
    if (pending) return pending;
    pending = (async () => {
      await fs.mkdir(root, { recursive: true });
      const disk = await fs.statfs(root).catch(() => null);
      if (disk && disk.bsize * disk.bavail < 2 * 1024 ** 3) throw Error('Cần trống ít nhất 2 GB ở ổ cài dữ liệu Muse để chuẩn bị Blender.');
      const stage = await fs.mkdtemp(path.join(root, '.blender-'));
      const archive = path.join(stage, 'blender.zip');
      try {
        let error;
        for (const [i, url] of URLS.entries()) {
          signal?.throwIfAborted();
          report(i ? 'retry' : 'download', 0);
          try { await download(url, archive, { signal, report }); error = null; break; }
          catch (e) { error = e; await fs.rm(archive, { force: true }); }
        }
        signal?.throwIfAborted();
        if (error) throw Error('Không tải được Blender. Kiểm tra mạng rồi bấm lại.', { cause: error });
        report('extract', 100);
        await extract(archive, stage, signal);
        signal?.throwIfAborted();
        const folder = path.join(stage, FOLDER);
        if (!await present(path.join(folder, 'blender.exe'))) throw Error('Gói tải không có blender.exe.');
        report('check', 100);
        await locate(path.join(folder, 'blender.exe'));
        signal?.throwIfAborted();
        // Publish only a verified, ready-to-run directory. Existing custom installations are never modified.
        if (await present(installed)) {
          try { await locate(installed); ready = { exe: installed, custom: configured() }; return installed; } catch {}
        }
        const target = path.dirname(installed);
        let old;
        if (await fs.stat(target).then(() => true, () => false)) {
          old = path.join(stage, 'old-runtime');
          await fs.rename(target, old);
        }
        try { await fs.rename(folder, target); }
        catch (e) { if (old) await fs.rename(old, target); throw e; }
        ready = { exe: installed, custom: configured() };
        return installed;
      } finally { await fs.rm(stage, { recursive: true, force: true, maxRetries: 3 }).catch(() => {}); }
    })();
    try { return await pending; } finally { pending = null; }
  }
  async function executable() {
    const exe = await locateReady();
    if (!exe) throw Error('Blender chưa sẵn sàng. Bấm tạo hoặc dựng lại để Muse chuẩn bị Blender.');
    return exe;
  }
  return { prepare, executable };
}

module.exports = { createBlenderRuntime, downloadArchive, VERSION, FOLDER };
