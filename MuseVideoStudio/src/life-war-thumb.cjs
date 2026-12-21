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

function thumbBaseCandidates(dir, index) {
  return ['.png', '.jpg', '.jpeg', '.webp'].map(ext => path.join(dir, 'anh-bia', `nen-ai-${index + 1}${ext}`));
}

const SAFE_PEOPLE = 'People: every person in the picture is an anonymous, generic, fictional individual - not any real person, not a celebrity, politician, athlete or public figure, not a lookalike of anyone. No logos, brand names or trademarks are visible.';
const flat = v => String(v == null ? '' : v).replace(/[\r\n"]+/g, ' ').replace(/\s+/g, ' ').trim();

// Lời nhắc để Muse vẽ ảnh bìa (không có chữ: chữ do app vẽ lên cho sắc nét và sửa được). Ảnh phải KỂ ĐƯỢC câu chuyện của video chỉ qua một cái nhìn:
// tiêu đề, câu hook, các chủ thể chính (từ khóa của truyện) và khoảnh khắc của cảnh. Khung Live3D của đúng cảnh làm ảnh tham chiếu.
function aiThumbPrompt({ title = '', hook = '', context = '', subjects = [], era = '', narration = '', hasFrame = true } = {}) {
  const about = flat(title).slice(0, 110), line = flat(hook || context).slice(0, 240), when = flat(era).slice(0, 90), scene = flat(narration).slice(0, 220);
  const list = (Array.isArray(subjects) ? subjects : []).map(v => flat(v).slice(0, 40)).filter(Boolean).slice(0, 5).join(', ');
  return [
    'Create a viral YouTube thumbnail: a horizontal 16:9 widescreen image (1920x1080) that tells the story of a war-history documentary at a single glance.',
    about ? `Video title: "${about}".` : '',
    line ? `The story: ${line}` : '',
    when && `Setting: ${when}.`,
    list && `Show the key elements of this story together in one dramatic composition: ${list}.`,
    scene && `The moment shown: ${scene}`,
    hasFrame
      ? 'The attached picture is a frame of a 3D reconstruction of this scene. Keep the same uniforms, weapons, vehicles, buildings and terrain, but redraw everything as a dramatic, photorealistic cinematic photograph, not a 3D render.'
      : 'Draw it as a dramatic, photorealistic cinematic photograph.',
    'Composition like a top-performing documentary thumbnail, with strong depth and perspective: wide-angle lens; the hero (a soldier or a vehicle) very large and sharp in the foreground, cut out clearly from the background by a thin bright rim light and a soft glow, leaning toward the camera; the opposing force or the main action at mid distance; the wider setting far behind, slightly blurred, in warm haze with smoke and an explosion glow; dynamic diagonal lines.',
    'Vivid, saturated, punchy colors, high contrast, glossy sharp detail; every main element stays readable when the image is shrunk to a small thumbnail.',
    'Keep a calmer, darker area on the left for a short title.',
    'No text, no letters, no numbers, no captions, no logos, no watermarks. No gore, no blood, no dead bodies.',
    SAFE_PEOPLE
  ].filter(Boolean).join('\n');
}

module.exports = { commanderMoments, captureWarThumbs, extractJpeg, thumbPath, thumbBaseCandidates, aiThumbPrompt };
