// Chế độ «Hoạt hình hài vui»: TỰ DỰNG phim từ các clip Muse đã xong.
//   Mỗi cảnh = clip (hình) + tiếng gốc của clip (đã cân về cùng độ to) + hiệu ứng tổng hợp + tiếng cười/vỗ tay khán giả (đúng giây trong kịch bản) + file âm thanh riêng của người dùng nếu có.
//   Cả phim = các cảnh nối liền (không khe hở) + nhạc nền vui nhộn tự tổng hợp, TỰ HẠ nhạc khi có tiếng/hiệu ứng, cuối cùng cân độ to về mức xem được.
//   Tái dùng từ story-render: videoArgs (hình từng cảnh), run, probe, pool, parallelism, loudness, freeName.
const fs = require('node:fs/promises');
const path = require('node:path');
const { checkTools } = require('./merge.cjs');
const R = require('./story-render.cjs');
const sfxLib = require('./toon-sfx.cjs');
const music = require('./toon-music.cjs');
const {toSrt}=require('./story-plan.js');
const {captionPlan,captionAss}=require('./toon-caption.cjs');

const num = n => String(Math.round(n * 1000) / 1000);
const CLIP_SOUND = { off: 0, low: 0.35, mid: 0.7, high: 1 };   // tiếng gốc của clip (so với mức chuẩn)
const CLIP_TARGET = -22;     // LUFS chuẩn của tiếng gốc mỗi clip trước khi nhân mức trên
const FINAL_TARGET = -16;    // LUFS cả phim sau khi trộn nhạc
const CARRY = 3;             // giây đuôi tiếng cười được phép tràn sang cảnh sau
const MUSIC_DEFAULT = 0.35;

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const floatsToWav = (L, R) => sfxLib.wavBuffer(L, R, sfxLib.RATE);

// Tiếng của một cảnh. Đầu vào: [tiếng clip] [WAV hiệu ứng tổng hợp] [file riêng…] → một WAV PCM đúng `total` giây.
function sceneAudioArgs({ clip, clipGain = 0, sfxWav = '', packed = [], total, out }) {
  const args = ['-hide_banner', '-loglevel', 'error', '-nostdin', '-y'];
  const f = [], mix = [];
  let next = 0;
  const norm = 'aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS';
  if (clipGain > 0) { args.push('-vn', '-i', clip); f.push(`[${next}:a]${norm},volume=${num(clipGain)},apad[c]`); mix.push('[c]'); next++; }
  if (sfxWav) { args.push('-i', sfxWav); f.push(`[${next}:a]${norm},apad[s]`); mix.push('[s]'); next++; }
  packed.forEach((p, k) => {
    args.push('-i', p.file);
    const left = Math.max(0.2, total - p.t), ms = Math.max(0, Math.round(p.t * 1000));
    // Cắt bớt cho vừa phần cảnh còn lại, mờ dần cuối để không bị cụt tiếng.
    f.push(`[${next}:a]${norm},atrim=0:${num(left)},afade=t=out:st=${num(Math.max(0, left - 0.25))}:d=0.25,adelay=${ms}|${ms},volume=${num(p.gain)},apad[p${k}]`);
    mix.push(`[p${k}]`); next++;
  });
  const fade = `afade=t=in:d=0.01,afade=t=out:st=${num(Math.max(0, total - 0.04))}:d=0.04`;
  if (!mix.length) {
    args.push('-f', 'lavfi', '-t', num(total), '-i', 'anullsrc=r=48000:cl=stereo');
    f.push(`[${next}:a]${norm}[aout]`);
  } else if (mix.length === 1) {
    f.push(`${mix[0]}${fade},alimiter=limit=0.95[aout]`);
  } else {
    // amix chia mỗi đường cho số đường nên nhân lại đúng bấy nhiêu để giữ mức đã đặt.
    f.push(`${mix.join('')}amix=inputs=${mix.length}:duration=longest:dropout_transition=0,volume=${mix.length},alimiter=limit=0.95,${fade}[aout]`);
  }
  args.push('-filter_complex', f.join(';'), '-map', '[aout]', '-t', num(total), '-c:a', 'pcm_s16le', '-ar', '48000', '-ac', '2', out);
  return args;
}

// Bước trộn nhạc: tiếng các cảnh (khóa) hạ nhạc xuống khi có tiếng; nhạc lặp vô hạn, cắt đúng độ dài phim, vào/ra mờ.
function musicMixArgs({ audioList, musicFile, musicVolume = MUSIC_DEFAULT, total, out }) {
  const args = ['-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-f', 'concat', '-safe', '1', '-i', audioList];
  const norm = 'aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS';
  if (!musicFile) return [...args, '-c:a', 'pcm_s16le', '-ar', '48000', '-ac', '2', out];
  args.push('-stream_loop', '-1', '-i', musicFile);
  const f = ['[0:a]asplit=2[key][fg]',
    `[1:a]${norm},volume=${num(musicVolume)},atrim=0:${num(total)},afade=t=in:d=2,afade=t=out:st=${num(Math.max(0, total - 4))}:d=4,asetpts=PTS-STARTPTS[mus]`,
    '[mus][key]sidechaincompress=threshold=0.04:ratio=6:attack=40:release=900[duck]',
    '[duck][fg]amix=inputs=2:duration=first:dropout_transition=0,volume=2,alimiter=limit=0.95[aout]'];
  return [...args, '-filter_complex', f.join(';'), '-map', '[aout]', '-t', num(total), '-c:a', 'pcm_s16le', '-ar', '48000', '-ac', '2', out];
}

// scenes: [{ clip, number, fx:[{t, tag}] }] theo đúng thứ tự phim.
// options: aspect, clipSound ('off'|'low'|'mid'|'high'), synth (true = trộn hiệu ứng + tiếng cười TỰ TỔNG HỢP; mặc định tắt vì nghe «máy», chỉ giữ tiếng gốc của clip + nhạc), laugh ('off'|'low'|'high', chỉ có tác dụng khi synth bật), music ('auto'|'off'|đường dẫn file), musicVolume, packDir, name, srt không dùng.
async function assembleToon({ scenes, dir, name = 'Hoat-hinh', ffmpeg = 'ffmpeg', aspect = '16:9', clipSound = 'mid', laugh = 'high', synth = false, music: musicChoice = 'auto', musicVolume = MUSIC_DEFAULT, packDir = '', plannedSeconds = 8, englishCaptions = false, onProgress = () => {}, signal, cores }) {
  if (!Array.isArray(scenes) || !scenes.length) throw Error('Chưa có cảnh nào để ghép.');
  const { width, height } = R.dimensions(aspect);
  const t = await checkTools(ffmpeg);
  await fs.mkdir(dir, { recursive: true });
  const temp = await fs.mkdtemp(path.join(dir, '.toon-'));
  try {
    const { workers, threads } = R.parallelism(cores);
    const volume = CLIP_SOUND[clipSound] ?? CLIP_SOUND.mid;
    const pack = packDir ? await sfxLib.loadPack(packDir) : {};
    onProgress('Đang đọc thông tin các cảnh…');
    // 1. Đo từng cảnh: độ dài, có tiếng không, độ to của tiếng gốc.
    const plan = await R.pool(scenes, 8, async (scene, i) => {
      await fs.access(scene.clip);
      const info = await R.probe(t.ffprobe, scene.clip);
      if (!info.hasVideo) throw Error(`Cảnh ${i + 1} không có luồng video.`);
      let gain = 0;
      if (volume > 0 && info.hasAudio) {
        const lufs = await R.loudness(t.ffmpeg, scene.clip, signal);
        // Cân về cùng độ to; tối đa tăng 8 dB (đừng khuếch đại tạp âm) và hạ 15 dB.
        gain = volume * Math.pow(10, (lufs === null ? 0 : clamp(CLIP_TARGET - lufs, -15, 8)) / 20);
      }
      return { info, gain, total: R.sceneLength(info.duration, 0) };
    }, signal);
    const captionRows=englishCaptions?captionPlan(scenes,plan.map(p=>p.total),R.FPS):[];
    // 2. Tiếng hiệu ứng tổng hợp cho từng cảnh (tuần tự, rẻ): đuôi tiếng cười tràn sang cảnh sau.
    onProgress('Đang tạo hiệu ứng âm thanh và tiếng cười…');
    const sfxFiles = new Array(scenes.length).fill('');
    const packedBy = new Array(scenes.length).fill(null).map(() => []);
    let carry = null, effects = 0;
    for (let i = 0; i < scenes.length; i++) {
      if (signal?.aborted) throw Error('Đã dừng.');
      const sceneTotal = plan[i].total;
      // Clip Muse ngắn hơn độ dài đã lên kịch bản (8 giây) thì co các điểm hiệu ứng theo tỉ lệ để tiếng cười vẫn rơi vào đúng nhịp hành động thay vì bị rớt ra ngoài clip.
      const scale = sceneTotal < plannedSeconds - 0.4 ? sceneTotal / plannedSeconds : 1;
      const events = (synth ? sfxLib.applyLaughLevel(Array.isArray(scenes[i].fx) ? scenes[i].fx : [], laugh, scenes[i].number ?? i + 1) : [])
        .map(e => ({ ...e, t: e.t * scale })).filter(e => Number.isFinite(e.t) && e.t >= 0 && e.t < sceneTotal - 0.05);
      effects += events.length;
      const { stereo, packed } = sfxLib.mixScene(events, sceneTotal + CARRY, { pack, sceneNumber: scenes[i].number ?? i + 1 });
      packedBy[i] = packed;
      const n = Math.round(sceneTotal * sfxLib.RATE);
      let L = new Float32Array(n), Rr = new Float32Array(n), any = false;
      if (carry) { L.set(carry.L.subarray(0, n)); Rr.set(carry.R.subarray(0, n)); any = true; carry = null; }
      if (stereo) {
        for (let k = 0; k < n; k++) { L[k] += stereo[0][k]; Rr[k] += stereo[1][k]; }
        const rest = stereo[0].length - n;
        if (rest > 0) carry = { L: stereo[0].subarray(n), R: stereo[1].subarray(n) };
        any = true;
      }
      if (any) {
        for (let k = 0; k < n; k++) { L[k] = clamp(L[k], -1, 1); Rr[k] = clamp(Rr[k], -1, 1); }
        sfxFiles[i] = path.join(temp, `fx-${i}.wav`);
        await fs.writeFile(sfxFiles[i], floatsToWav(L, Rr));
      }
    }
    // 3. Dựng hình + tiếng từng cảnh, nhiều cảnh cùng lúc.
    let done = 0;
    onProgress(`Đang dựng 0/${scenes.length} cảnh…`);
    await R.pool(scenes.map((scene, i) => ({ scene, i })), workers, async ({ scene, i }, _index, stop) => {
      const { info, gain, total } = plan[i];
      const video = path.join(temp, `v-${i}.mp4`), audio = path.join(temp, `a-${i}.wav`);
      const cue=captionRows[i]?.local;
      const assFile=cue?`toon-caption-${i}.ass`:'';
      if(assFile)await fs.writeFile(path.join(temp,assFile),captionAss(cue,width,height),'utf8');
      const exe=path.isAbsolute(t.ffmpeg)||!/[\\/]/.test(t.ffmpeg)?t.ffmpeg:path.resolve(t.ffmpeg);
      await Promise.all([
        R.run(assFile?exe:t.ffmpeg, R.videoArgs({ clip:assFile?path.resolve(scene.clip):scene.clip, subs:[],assFile,clipSeconds:info.duration,total,width,height,threads,out:assFile?path.resolve(video):video }), { signal:stop,cwd:assFile?temp:undefined }),
        R.run(t.ffmpeg, sceneAudioArgs({ clip: scene.clip, clipGain: gain, sfxWav: sfxFiles[i], packed: packedBy[i], total, out: audio }), { signal: stop })
      ]);
      onProgress(`Đang dựng ${++done}/${scenes.length} cảnh…`);
    }, signal);
    // 4. Nối hình (giữ nguyên) và tiếng; trộn nhạc nền có hạ tiếng.
    await fs.writeFile(path.join(temp, 'video.txt'), scenes.map((_, i) => `file 'v-${i}.mp4'`).join('\n'));
    await fs.writeFile(path.join(temp, 'audio.txt'), scenes.map((_, i) => `file 'a-${i}.wav'`).join('\n'));
    const expected = plan.reduce((s, p) => s + p.total, 0);
    let musicFile = '';
    if (musicChoice === 'auto') { onProgress('Đang tạo nhạc nền…'); musicFile = await music.ensureTrack(dir); }
    else if (musicChoice && musicChoice !== 'off') { await fs.access(musicChoice); musicFile = musicChoice; }
    onProgress('Đang trộn nhạc nền…');
    const mixed = path.join(temp, 'mix.wav');
    await R.run(t.ffmpeg, musicMixArgs({ audioList: path.join(temp, 'audio.txt'), musicFile, musicVolume: clamp(Number(musicVolume) || MUSIC_DEFAULT, 0, 1.5), total: expected, out: mixed }), { signal });
    // Cân độ to cả phim về mức xem được (đo rồi chỉnh một lần; tăng tối đa 9 dB, giảm tối đa 6 dB).
    const lufs = await R.loudness(t.ffmpeg, mixed, signal);
    const lift = lufs === null ? 0 : clamp(FINAL_TARGET - lufs, -6, 9);
    onProgress('Đang ghép MP4…');
    const staging = path.join(temp, 'final.mp4');
    await R.run(t.ffmpeg, ['-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-f', 'concat', '-safe', '1', '-i', path.join(temp, 'video.txt'), '-i', mixed,
      // The limiter's default auto makeup raises the ceiling back to 0 dBFS.
      // Leave 1.4 dB of sample headroom for AAC overshoot and compensate filter latency.
      '-filter_complex', `[1:a]volume=${num(Math.pow(10, lift / 20))},alimiter=limit=0.85:level=0:latency=1[aout]`,
      '-map', '0:v', '-map', '[aout]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', staging], { signal });
    const result = await R.probe(t.ffprobe, staging);
    if (!result.hasVideo || !result.hasAudio || !(result.duration > 0)) throw Error('Video ghép chưa hợp lệ.');
    if(englishCaptions&&Math.abs(result.duration-expected)>0.10)throw Error('Mốc MP4 lệch thời lượng các cảnh; chưa xuất bản có phụ đề.');
    const safe = String(name).replace(/[\\/:*?"<>|\u0000-\u001f]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 80) || 'Hoat-hinh';
    let output = await R.freeName(dir, safe, '.mp4'), srt='';
    if(englishCaptions){
      for(let i=2;await fs.access(output.replace(/\.mp4$/i,'.en.srt')).then(()=>true,()=>false);i++){
        output=await R.freeName(dir,`${safe} - ${i}`,'.mp4');
      }
      srt=output.replace(/\.mp4$/i,'.en.srt');
      const srtTemp=path.join(temp,'english.srt');
      await fs.writeFile(srtTemp,toSrt(captionRows.flatMap(r=>r.global?[r.global]:[])),'utf8');
      await fs.copyFile(srtTemp,srt,require('node:fs').constants.COPYFILE_EXCL);
    }
    try{ await fs.rename(staging, output); }
    catch(e){ if(srt)await fs.rm(srt,{force:true});throw e; }
    return { output, srt, seconds: result.duration, expected, effects, musicUsed: Boolean(musicFile), mixLufs: lufs, lift,
      packUsed: Object.keys(pack), notes: scenes.map((s, i) => ({ scene: s.number ?? i + 1, clipSeconds: plan[i].info.duration, seconds: plan[i].total, clipAudio: plan[i].info.hasAudio })) };
  } finally {
    await fs.rm(temp, { recursive: true, force: true });
  }
}

async function verifyCaptionTools(ffmpeg) {
  const r=await checkTools(ffmpeg);
  const filters=await R.run(r.ffmpeg,['-hide_banner','-filters'],{timeout:15000});
  if(!/\sass\s+V->V/m.test(filters.out+'\n'+filters.err))throw Error('Phim 3D quốc tế cần bản FFmpeg có bộ lọc ASS để chèn sub tiếng Anh.');
  return r;
}

module.exports = { verifyCaptionTools, CLIP_SOUND, CLIP_TARGET, FINAL_TARGET, MUSIC_DEFAULT, CARRY, sceneAudioArgs, musicMixArgs, assembleToon };
