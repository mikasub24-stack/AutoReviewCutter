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

// Các tệp ảnh Muse vẽ cho ảnh bìa nằm trong <thư mục truyện>/anh-bia: nv-a, nv-b (nhân vật 2D hai phe, dùng chung cả 3 ảnh) và nen-N (nền của ảnh N).
function artCandidates(dir, name) {
  return ['.png', '.jpg', '.jpeg', '.webp'].map(ext => path.join(dir, `${name}${ext}`));
}

const SAFE_PEOPLE = 'People: every character is an anonymous, generic, fictional individual - not any real person, not a celebrity, politician or public figure, not a lookalike of anyone. No logos, brand names or trademarks are visible.';
const flat = v => String(v == null ? '' : v).replace(/[\r\n"]+/g, ' ').replace(/\s+/g, ' ').trim();
const ERA_TEXT = { vietnam: 'the Vietnam War, 1960s', ww2: 'World War II, 1940s', ancient: 'ancient times', fiction: 'a fantasy world' };

// Nhân vật 2D (kiểu sticker) của MỘT phe: Muse vẽ trên nền đen đặc để app tách nền (cùng cách với nhân vật chibi của tab Bản đồ). foe = phe đối đầu.
function castPrompt({ nation = '', era = '', foe = false, subjects = [] } = {}) {
  const who = flat(nation).slice(0, 40) || 'a soldier', when = ERA_TEXT[era] || '';
  const extra = (Array.isArray(subjects) ? subjects : []).map(v => flat(v).slice(0, 40)).filter(Boolean).slice(0, 3).join(', ');
  return [
    `A cute 2D cartoon chibi character sticker of a soldier of ${who}${when ? `, in ${when}` : ''}${extra ? ` (story: ${extra})` : ''}, wearing the accurate uniform and headgear of that army and period, holding a rifle.`,
    `${foe ? 'Fierce, menacing look.' : 'Brave, determined look.'} Bold clean dark outlines, flat vibrant colors with soft cel shading, oversized round head, small body, dynamic heroic pose leaning slightly toward the viewer.`,
    'Mid-tone or bright clothes (no pure black clothing, so the whole figure stands out from the black background). FULL BODY from head to feet, centered in the picture.',
    'Flat 2D illustration, not 3D, not photorealistic. The figure is isolated on a PURE SOLID BLACK background with nothing else in the picture.',
    'No text, no letters, no numbers, no logos, no watermark, no frame, no border. Square 1:1 composition.',
    SAFE_PEOPLE
  ].join('\n');
}

// Nền ảnh bìa: tranh minh họa 2D rộng, không có người (nhân vật do app ghép lên), kể bối cảnh của truyện. Chừa vùng trái trầm cho tiêu đề.
function backdropPrompt({ title = '', hook = '', context = '', subjects = [], era = '', narration = '' } = {}) {
  const about = flat(title).slice(0, 110), line = flat(hook || context).slice(0, 240), when = ERA_TEXT[era] || '', scene = flat(narration).slice(0, 220);
  const list = (Array.isArray(subjects) ? subjects : []).map(v => flat(v).slice(0, 40)).filter(Boolean).slice(0, 5).join(', ');
  return [
    'A wide cinematic 2D digital illustration, horizontal 16:9 (1920x1080), painterly and vivid, used as the BACKGROUND of a YouTube thumbnail. Illustration, not a 3D render and not a photograph.',
    about ? `The video is "${about}".` : '',
    line ? `The story: ${line}` : '',
    when && `Period: ${when}.`,
    scene && `The place and moment: ${scene}`,
    list && `Show the setting and machines of this story (${list}) at mid and far distance: buildings, terrain, vehicles, smoke and fire.`,
    'NO people, NO characters, NO soldiers in the picture (characters are added later). Strong depth: a blurred dark foreground edge, the action in the middle distance, glowing sky with warm sunset light, drifting smoke and an explosion glow far behind.',
    'Vivid, saturated, punchy colors and high contrast. Keep the left third calmer and darker for a short title.',
    'No text, no letters, no numbers, no logos, no watermark. No gore, no blood.'
  ].filter(Boolean).join('\n');
}

module.exports = { commanderMoments, captureWarThumbs, extractJpeg, thumbPath, artCandidates, castPrompt, backdropPrompt };
