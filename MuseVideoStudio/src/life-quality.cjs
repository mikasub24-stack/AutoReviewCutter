// Chất lượng vẽ cho truyện chiến tranh (3D, nặng): vẽ ít khung hơn ở độ phân giải thấp hơn rồi ffmpeg phóng về 1080p và nội suy lên 30 khung/giây.
// Video xuất ra luôn là 1920×1080, 30 khung/giây; chỉ khác ở số khung và kích thước Blender phải vẽ.
const OUT = { w: 1920, h: 1080, fps: 30 };
const PRESETS = {
  fast: { id: 'fast', label: 'Nhanh', w: 1280, h: 720, fps: 12, samples: 8 },
  balanced: { id: 'balanced', label: 'Cân bằng', w: 1280, h: 720, fps: 15, samples: 12 },
  best: { id: 'best', label: 'Đẹp nhất', w: 1920, h: 1080, fps: 30, samples: 24 },
  // Ảnh thật: Cycles dò đường ánh sáng (bóng đổ, ánh sáng hắt, khói thể tích như phim), khử nhiễu OIDN; cần card đồ họa rời (NVIDIA / AMD / Intel Arc).
  photo: { id: 'photo', label: 'Ảnh thật (Cycles)', w: 1920, h: 1080, fps: 24, samples: 48, engine: 'CYCLES' },
  // Ảnh thật 720p: vẫn là Cycles (dò đường ánh sáng) nhưng vẽ 720p, 15 khung/giây, 12 mẫu (khử nhiễu bù lại, đo trên cảnh mưa: nhìn như 24 mẫu, nhanh gấp ~1,9 lần)
  // và sương nhanh (fastHaze: sương hấp thụ + tự phát sáng thay cho sương tán xạ, bớt ~1/3 thời gian vẽ), rồi ffmpeg phóng về 1080p và nội suy lên 30 khung/giây (giống «Cân bằng»): ít điểm ảnh × ít khung × ít mẫu hơn «Ảnh thật» nhiều lần.
  // Ảnh thật 1080p – Live3D: vẽ đúng 1920×1080 (không phóng từ 720p), 15 khung/giây rồi nội suy lên 30; cùng mẫu và sương nhanh với «720p» nên chỉ nặng hơn ~2,25 lần (số điểm ảnh).
  live1080: { id: 'live1080', label: 'Ảnh thật 1080p – Live3D', w: 1920, h: 1080, fps: 15, samples: 12, engine: 'CYCLES', fastHaze: true },
  photo720: { id: 'photo720', label: 'Ảnh thật 720p (Cycles)', w: 1280, h: 720, fps: 15, samples: 12, engine: 'CYCLES', fastHaze: true },
  toon1080: { id: 'toon1080', label: 'Chiến tranh 2D 1080p 30 khung/giây', w: 1920, h: 1080, fps: 30, samples: 1, engine: 'TOON' },   // tab Chiến tranh 2D vẽ nhanh: khung thật 30/giây, chuyển động mượt không cần nội suy
  // Bản thử: Blender dựng cảnh và chuyển động như mọi chế độ nhưng không vẽ; Unreal Engine 5 (Lumen) nhập cảnh và vẽ (life-unreal.cjs). Cần cài Unreal Engine 5.4+.
  unreal: { id: 'unreal', label: 'Unreal (thử)', w: 1280, h: 720, fps: 15, engine: 'UNREAL' }
};
const DEFAULT_ID = 'balanced';
const presetOf = id => PRESETS[id] || PRESETS[DEFAULT_ID];
const isReduced = p => p.w !== OUT.w || p.fps !== OUT.fps;
// Bộ lọc ffmpeg đặt TRƯỚC màu phim: phóng về 1080p, rồi nội suy (trộn hai khung kề nhau, không trộn qua chỗ cắt cảnh) lên 30 khung/giây.
function finishFilter(p) {
  if (!isReduced(p)) return '';
  return [p.w !== OUT.w ? `scale=${OUT.w}:${OUT.h}:flags=lanczos` : '', p.fps !== OUT.fps ? `framerate=fps=${OUT.fps}:interp_start=0:interp_end=255:scene=8` : ''].filter(Boolean).join(',');
}
// Số khung Blender phải vẽ và mức giảm công việc (chỉ tính số khung × số điểm ảnh, chưa tính số mẫu / khung nên thực tế còn nhanh hơn một chút).
function plan(id, totalSeconds) {
  const p = presetOf(id), frames = Math.ceil(totalSeconds * p.fps), full = Math.ceil(totalSeconds * OUT.fps);
  return { preset: p, frames, fullFrames: full, speedup: (full / frames) * ((OUT.w * OUT.h) / (p.w * p.h)) };
}
module.exports = { OUT, PRESETS, DEFAULT_ID, presetOf, finishFilter, plan, isReduced };
