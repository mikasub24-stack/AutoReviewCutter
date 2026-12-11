// Đo mức dùng card đồ họa NGAY TRONG app (Windows): tổng GPU 3D, phần Blender chiếm, ứng dụng khác đang chiếm (ví dụ Auto Studio đang xuất video), mã hóa video, VRAM.
// Đọc bộ đếm hiệu năng GPU của Windows qua WMI (Win32_PerfFormattedData_GPUPerformanceCounters_*): tên thuộc tính không phụ thuộc ngôn ngữ Windows,
// dùng được cho NVIDIA / AMD / Intel. Máy không có bộ đếm này (Windows cũ, không phải Windows) thì im lặng, không hiện gì.
const { execFile } = require('node:child_process');

const SCRIPT = [
  "$ErrorActionPreference='SilentlyContinue'",
  "$null=Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine; Start-Sleep -Milliseconds 1000",   // lần đầu bộ đếm có thể chưa tính xong: gọi một lần để làm nóng, đợi 1 giây rồi đọc thật
  "foreach($x in (Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine)){ if($x.UtilizationPercentage -gt 0 -or $x.Name -match 'engtype_3D'){ 'E|'+$x.Name+'|'+$x.UtilizationPercentage } }",
  "foreach($m in (Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory)){ 'M|'+$m.Name+'|'+$m.DedicatedUsage }"
].join('; ');

// Dòng «E|pid_123_luid_0x0_0xabc_phys_0_eng_0_engtype_3D|45» và «M|luid_0x0_0xabc_phys_0|5368709120».
function parse(text) {
  const engines = [], mem = [];
  for (const line of String(text || '').split(/\r?\n/)) {
    const p = line.trim().split('|');
    if (p[0] === 'E' && p.length >= 3) {
      const m = /pid_(\d+)_luid_(\S+?)_phys_\d+_eng_(\d+)_engtype_(.+)$/.exec(p[1]);
      if (m) engines.push({ pid: Number(m[1]), luid: m[2], eng: Number(m[3]), type: m[4], pct: Math.max(0, Number(p[2]) || 0) });
    } else if (p[0] === 'M' && p.length >= 3) {
      const m = /luid_(\S+?)_phys/.exec(p[1]);
      mem.push({ luid: m ? m[1] : p[1], bytes: Number(p[2]) || 0 });
    }
  }
  return { engines, mem };
}

// Tổng mức dùng một loại engine = engine bận nhất (như biểu đồ của Task Manager), cộng dồn mọi tiến trình trên engine đó.
function busiest(engines, type, pidFilter) {
  const sums = new Map();
  for (const e of engines) {
    if (e.type !== type || (pidFilter && !pidFilter(e.pid))) continue;
    const k = e.luid + '/' + e.eng;
    sums.set(k, (sums.get(k) || 0) + e.pct);
  }
  return Math.min(100, Math.round(Math.max(0, ...sums.values())));
}
function topPid(engines, type, exclude) {
  const per = new Map();
  for (const e of engines) if (e.type === type && !exclude.has(e.pid)) per.set(e.pid, (per.get(e.pid) || 0) + e.pct);
  let best = null;
  for (const [pid, pct] of per) if (!best || pct > best.pct) best = { pid, pct: Math.round(pct) };
  return best;
}
function summarize(parsed, blenderPids = []) {
  const mine = new Set(blenderPids), { engines, mem } = parsed;
  const total3d = busiest(engines, '3D'), blender3d = busiest(engines, '3D', pid => mine.has(pid));
  const encode = busiest(engines, 'VideoEncode');
  const vram = Math.max(0, ...mem.map(m => m.bytes));
  return {
    total3d, blender3d, other3d: Math.max(0, total3d - blender3d), otherTop: topPid(engines, '3D', mine),
    encode, encodeTop: topPid(engines, 'VideoEncode', mine), vramGb: vram ? Math.round(vram / 2 ** 30 * 10) / 10 : 0, seen: engines.length > 0
  };
}
// Câu hiển thị trên dòng tiến độ. nameOf(pid) → tên tiến trình (có thể rỗng).
function format(s, nameOf = () => '') {
  if (!s || !s.seen) return '';
  const who = t => { const n = t && nameOf(t.pid); return n ? ` (${n})` : ''; };
  let out = `GPU 3D ${s.total3d}%: Blender ${s.blender3d}%`;
  if (s.other3d >= 10) out += `, ứng dụng khác ${s.other3d}%${who(s.otherTop)}`;
  if (s.encode >= 10) out += ` · mã hóa video ${s.encode}%${who(s.encodeTop)}`;
  if (s.vramGb) out += ` · VRAM ${s.vramGb} GB`;
  return out;
}

function run(exec, platform) {
  return new Promise(resolve => {
    if (platform !== 'win32') return resolve(null);
    exec('powershell.exe', ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command', SCRIPT], { windowsHide: true, timeout: 12000, maxBuffer: 4 << 20 }, (err, stdout) => resolve(err ? null : parse(stdout)));
  });
}
function processName(exec, pid) {
  return new Promise(resolve => exec('tasklist', ['/FI', `PID eq ${pid}`, '/FO', 'CSV', '/NH'], { windowsHide: true, timeout: 6000 }, (err, out) => {
    const m = /^"([^"]+)"/.exec(String(out || '').trim());
    resolve(!err && m ? m[1].replace(/\.exe$/i, '') : '');
  }));
}

// Lấy mẫu mỗi vài giây trong lúc vẽ, không bao giờ chạy chồng nhau; hỏng thì thôi, không làm hỏng việc vẽ.
function start({ pids = () => [], onSample = () => {}, intervalMs = 8000, firstMs = 4000, exec = execFile, platform = process.platform } = {}) {
  let stopped = false, timer = null, fails = 0;
  const names = new Map();
  const nameOf = pid => names.get(pid) || '';
  const tick = async () => {
    timer = null;
    if (stopped) return;
    try {
      const parsed = await run(exec, platform);
      if (stopped) return;
      if (!parsed) fails++; else {
        fails = 0;
        const s = summarize(parsed, pids());
        for (const t of [s.otherTop && s.other3d >= 10 ? s.otherTop : null, s.encodeTop && s.encode >= 10 ? s.encodeTop : null]) if (t && !names.has(t.pid)) names.set(t.pid, await processName(exec, t.pid));
        if (!stopped) onSample(format(s, nameOf), s);
      }
    } catch { fails++; }
    if (!stopped && fails < 3) { timer = setTimeout(tick, intervalMs); timer.unref?.(); }
  };
  if (platform === 'win32') { timer = setTimeout(tick, firstMs); timer.unref?.(); }
  return { stop() { stopped = true; if (timer) clearTimeout(timer); } };
}

const sample = (exec = execFile, platform = process.platform) => run(exec, platform);
module.exports = { SCRIPT, parse, summarize, format, busiest, start, sample };
