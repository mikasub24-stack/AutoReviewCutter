'use strict';
const path = require('node:path');
const { execFile } = require('node:child_process');

function commanderMoments(timeline, count = 3) {
  const scenes = Array.isArray(timeline?.scenes) ? timeline.scenes : [];
  const ranked=scenes.flatMap((scene, index) => {
    const duration = scene.t1 - scene.t0;
    if (!scene.nativeStage || !(duration > 0)) return [];
    const actors = Array.isArray(scene.actors) ? scene.actors : [];
    const officers = actors.filter(a => a.role === 'officer' && a.id);
    const focus = officers.find(a => a.id !== 'me') || officers[0] || actors.find(a => a.id === 'me') || actors[0];
    const portrait = scene.namedPortrait;
    const shots = Array.isArray(scene.nativeStage.cameras) ? scene.nativeStage.cameras : [];
    const close = shots.find(s => s && Number.isFinite(s.p) && s.p >= 15 && s.p < 85 && s.fov <= 39);
    const fraction = close ? Math.min(.84, close.p / 100 + .04) : .42;
    const p0 = (portrait?.t0 ?? NaN) - scene.t0, p1 = (portrait?.t1 ?? NaN) - scene.t0;
    const hasPortrait = Boolean(portrait?.id && Number.isFinite(p0) && Number.isFinite(p1) && p0 >= 0 && p1 > p0 && p0 < duration);
    return [{ scene: index, lt: hasPortrait ? Math.min(duration * .97, (p0 + p1) / 2) : duration * fraction,
      focus: hasPortrait ? portrait.id : focus?.id || '', score:
      (hasPortrait ? 100 : 0) + (officers.length ? 10 : 0) + (officers.length > 1 ? 2 : 0) + (close ? 1 : 0), officers: officers.map(a => a.id) }];
  }).sort((a, b) => b.score - a.score || a.scene - b.scene);
  const first=[], extra=[], seen=new Set();
  for(const pick of ranked){
    if(pick.score>=100&&pick.focus&&!seen.has(pick.focus)){seen.add(pick.focus);first.push(pick);}
    else extra.push(pick);
  }
  return [...first,...extra].slice(0,count);
}

function extractJpeg(ffmpeg, file, seconds, signal) {
  return new Promise((resolve, reject) => {
    execFile(ffmpeg, ['-hide_banner', '-v', 'error', '-nostdin', '-ss', String(Math.max(0, seconds)),
      '-i', file, '-map', '0:v:0', '-frames:v', '1', '-an', '-vf', 'scale=1920:1080:flags=lanczos',
      '-threads', '1', '-q:v', '2', '-c:v', 'mjpeg', '-f', 'image2pipe', 'pipe:1'],
    { encoding: 'buffer', timeout: 20000, maxBuffer: 8 * 1024 * 1024, windowsHide: true, signal },
    (error, bytes) => error ? reject(error) : bytes?.[0] === 255 && bytes[1] === 216
      ? resolve(bytes) : reject(Error('Không lấy được khung hình Live3D.')));
  });
}

async function captureWarThumbs({ fs, timeline, parts, dir, fps, ffmpeg, signal }) {
  const folder = path.join(dir, '.khung-bia-live3d');
  await fs.mkdir(folder, { recursive: true });
  const captures = [];
  for (const pick of commanderMoments(timeline,12)) {
    if(captures.length>=3)break;
    if (signal?.aborted) return [];
    const part = parts.get(pick.scene);
    if (!part) continue;
    try {
      const file = path.join(folder, `khung-${captures.length + 1}.jpg`);
      await fs.writeFile(file, await extractJpeg(ffmpeg, part, Math.max(0, Math.floor(pick.lt * fps) / fps), signal));
      captures.push({ ...pick, index: captures.length });
    } catch { /* lỗi lấy ảnh không làm hỏng video đã dựng */ }
  }
  return captures;
}

function thumbPath(dir, index) {
  return path.join(dir, '.khung-bia-live3d', `khung-${index + 1}.jpg`);
}
module.exports = { commanderMoments, captureWarThumbs, extractJpeg, thumbPath };
