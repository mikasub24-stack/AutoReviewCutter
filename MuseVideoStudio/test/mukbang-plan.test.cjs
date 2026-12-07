// Chủ đề Mukbang trong tab «Dọn nhà · Sinh tồn · Mukbang»: prompt riêng cho cảnh ăn, nối bằng khung cuối, đĩa vơi dần theo từng cảnh.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const P = require('../src/restore-plan.js');

const MEALS = ['mukbang_one', 'mukbang_feast'];
const clipsOf = jobs => jobs.filter(j => j.phase === 'clip').sort((a, b) => a.number - b.number);
const eatenOf = prompt => {
  const m = /at the start of this clip about (\d+)% of all the food is already eaten, and by the end of this clip about (\d+)% is eaten/.exec(prompt);
  return m ? [Number(m[1]), Number(m[2])] : null;
};

test('hai chủ đề mukbang: đủ dữ liệu, nằm trước «tự nhập», có tiếng Anh, đường cong thức ăn tăng dần 0 → 100', () => {
  const ids = P.THEMES.map(t => t.id);
  assert.deepEqual(ids.filter(id => id.startsWith('mukbang_')), MEALS);
  assert.equal(ids.at(-1), 'custom', 'chủ đề tự nhập vẫn nằm cuối');
  assert.ok(ids.indexOf('mukbang_feast') < ids.indexOf('custom'));
  for (const id of MEALS) {
    const t = P.themeOf(id);
    assert.equal(t.meal, true, id);
    assert.equal(t.person, true, 'luôn có người ăn');
    assert.equal(t.steps.length, 15, id);
    assert.equal(P.EN[id].titles.length, 15, id);
    assert.equal(t.weights.length, 15);
    assert.equal(t.eaten.length, 15);
    assert.ok(t.eaten.every((v, i, a) => i === 0 || v >= a[i - 1]), 'đã ăn chỉ tăng, không giảm: ' + id);
    assert.equal(t.eaten[0], 0, 'bước ngồi vào bàn chưa ăn gì');
    assert.equal(t.eaten.at(-1), 100, 'bước cuối đĩa sạch');
    assert.ok(t.weights[0] === 0 && t.weights.at(-1) === 0, 'mở đầu và kết thúc chỉ một cảnh');
    assert.ok(P.text(t, 'en').label.startsWith('Mukbang'));
    assert.ok(P.text(t, 'vi').label.startsWith('Mukbang'));
    assert.equal(P.options({ theme: id }).camera, 'fixed', 'mặc định cố định một góc như video mukbang thật');
    assert.match(P.options({ theme: id }).light, /indoor/, 'ánh sáng trong nhà, không nói «thời tiết»');
  }
  assert.equal(P.themeOf('mukbang_one').defaultMinutes, 5);
  assert.equal(P.themeOf('mukbang_feast').defaultMinutes, 8);
});

test('người ăn: mặc định NỮ trẻ mặc đồ thường (không mũ bảo hộ, găng tay); chọn Nam thì ra nam; chọn «giống ảnh gốc» thì giữ người trong ảnh', () => {
  for (const id of MEALS) {
    const f = P.options({ theme: id });
    assert.match(f.personDesc, /woman/);
    assert.match(f.personDesc, /fair light skin/);
    assert.match(f.personDesc, /pretty, youthful/);
    assert.doesNotMatch(f.personDesc, /hard hat|gloves|boots|work jacket/);
    const m = P.options({ theme: id, who: 'male' });
    assert.match(m.personDesc, /\bman\b/);
    assert.doesNotMatch(m.personDesc, /hard hat|gloves|boots|beard/);
    assert.equal(P.options({ theme: id, who: 'photo' }).personDesc, P.personFor(id, 'photo'));
    assert.equal(P.options({ theme: id, personDesc: 'a 40-year-old man with glasses' }).personDesc, 'a 40-year-old man with glasses');
  }
});

test('chia cảnh theo trọng số: mở đầu và kết thúc 1 cảnh, đoạn ăn dài nhất; mọi bước có ít nhất 1 cảnh; tổng đúng số cảnh', () => {
  for (const id of MEALS) for (const minutes of [2, 3, 5, 8, 15, 30]) {
    const c = P.options({ theme: id, minutes });
    const st = P.stepsOf(c), n = P.clipCount(c);
    assert.equal(st.length, n, `${id} ${minutes} phút`);
    const per = {};
    st.forEach(x => { per[x.step] = (per[x.step] || 0) + 1; });
    assert.equal(Object.keys(per).length, 15, 'đủ 15 bước');
    assert.ok(Object.values(per).every(v => v >= 1));
    assert.equal(per[1], 1, 'ngồi vào bàn: 1 cảnh');
    assert.equal(per[15], 1, 'đĩa sạch: 1 cảnh');
    st.forEach((x, i) => { assert.equal(x.index, i); assert.ok(i === 0 || x.step >= st[i - 1].step, 'đúng thứ tự bước'); });
    if (minutes >= 5) assert.ok(Math.max(...Object.values(per)) > per[1] + 1, 'có đoạn ăn dài hơn mở đầu');
  }
  // Ít cảnh hơn số bước: chọn đều, luôn có bước đầu và bước cuối.
  const few = P.stepsOf(P.options({ theme: 'mukbang_one', minutes: 1 }));
  assert.equal(few.length, 8);
  assert.equal(few[0].step, 1);
  assert.equal(few.at(-1).step, 15);
});

test('prompt cảnh ăn: đúng ngữ cảnh ăn uống, không còn chữ của việc dọn dẹp / sinh tồn', () => {
  const c = P.options({ theme: 'mukbang_one', minutes: 5, place: 'bàn gỗ, tô mì cay', aspect: '16:9' });
  const jobs = P.buildJobs(c, { storyId: 'M', photo: '', accounts: 1 });
  const clips = clipsOf(jobs);
  assert.equal(clips.length, 38);
  for (const j of clips) {
    assert.match(j.prompt, /^Horizontal 16:9 widescreen video\./);
    assert.match(j.prompt, /real-life video of a person eating a meal/);
    assert.match(j.prompt, /starts EXACTLY from the attached image/);
    assert.match(j.prompt, /^STEP \d+ of 15(, part \d+ of \d+)?: the person [^\n]+\.$/m);
    assert.match(j.prompt, /^MEAL SCENE \(identical in every clip\): bàn gỗ, tô mì cay\.$/m);
    assert.match(j.prompt, /Audio: only the close, natural sounds of eating \(chewing, crunching, slurping, chopsticks or cutlery/);
    assert.match(j.prompt, /no speech, no dialogue, no singing, no narration, no music/);
    assert.match(j.prompt, /Eating: it must look like a real person really eating/);
    assert.match(j.prompt, /five fingers on each hand/);
    assert.match(j.prompt, /the same single person in every clip/);
    assert.match(j.prompt, /The face is clearly visible/);
    assert.match(j.prompt, /anonymous, generic, fictional individual/, 'luôn dặn người vô danh để Muse ít từ chối');
    assert.match(j.prompt, /No text, captions, logos or watermarks/);
    assert.doesNotMatch(j.prompt, /FAST-MOTION|sped-up|time-lapse|cleanup|renovation|hard hat|gloves|tool|work area|Technique:|Amount of work|Pace: (FAST|REAL|SLOW)|OBJECT LOCK|sweat/i, 'không lẫn chữ dọn nhà / sinh tồn');
  }
  assert.match(clips.at(-1).prompt, /End with the empty, clean plates/);
  assert.doesNotMatch(clips[0].prompt, /continues directly from the previous clip/, 'cảnh đầu không có dòng nối');
  assert.match(clips[1].prompt, /continues directly from the previous clip without any jump: .* goes on eating\./);
  // Ảnh gốc do Muse tạo: người ngồi trước bàn, thấy mặt, món còn nguyên.
  const base = jobs.find(j => j.phase === 'image' && j.number === 1);
  assert.match(base.prompt, /^Create a photorealistic photo: bàn gỗ, tô mì cay; the dish is freshly served, full, untouched and steaming/);
  assert.match(base.prompt, /woman .* sits at the table in front of the food, ready to start eating, smiling at the camera, with the face clearly visible/);
  assert.match(base.prompt, /anonymous, generic, fictional individual/);
  assert.doesNotMatch(base.prompt, /work|tool|hard hat/i);
});

test('thức ăn vơi dần: phần đã ăn của cảnh sau nối đúng cảnh trước, từ 0% đến 100%, theo đường cong của chủ đề', () => {
  for (const id of MEALS) for (const minutes of [2, 5, 8]) {
    const clips = clipsOf(P.buildJobs(P.options({ theme: id, minutes, place: 'x' }), { storyId: 'M', photo: '', accounts: 1 }));
    const eaten = clips.map(j => eatenOf(j.prompt));
    assert.ok(eaten.every(Boolean), 'mọi cảnh có dòng tiến độ bữa ăn');
    assert.equal(eaten[0][0], 0, 'cảnh đầu: chưa ăn gì');
    assert.equal(eaten.at(-1)[1], 100, 'cảnh cuối: đã ăn hết');
    eaten.forEach(([a, b], i) => {
      assert.ok(b >= a, `cảnh ${i + 1}: cuối ≥ đầu`);
      if (i) assert.equal(a, eaten[i - 1][1], `cảnh ${i + 1} bắt đầu đúng chỗ cảnh trước kết thúc`);
    });
  }
  // Bàn tiệc: món thứ nhất xong thì mới ~25%, ăn xong món cuối mới 100%.
  const feast = P.themeOf('mukbang_feast');
  assert.equal(feast.eaten[3], 25);
  assert.equal(feast.eaten[12], 100);
  assert.match(feast.steps[3][1], /finishes the first dish; its plate is empty/);
});

test('nối cảnh: cảnh sau lấy KHUNG CUỐI cảnh trước, ảnh gốc của người dùng được dùng làm khung đầu', () => {
  const c = P.options({ theme: 'mukbang_one', minutes: 3, place: 'x' });
  const withPhoto = P.buildJobs(c, { storyId: 'M', photo: '/me.jpg', accounts: 1 });
  assert.ok(withPhoto.every(j => j.phase === 'clip'), 'có ảnh thì không tạo ảnh gốc');
  const clips = clipsOf(withPhoto);
  assert.deepEqual(clips[0].refList, [{ file: '/me.jpg' }]);
  assert.deepEqual(clips[1].refList, [{ phase: 'clip', number: 1, part: 'lastFrame' }, { file: '/me.jpg' }]);
  assert.deepEqual(clips[1].needs, [{ phase: 'clip', number: 1 }]);
  assert.ok(clips.every(j => j.kind === 'restore' && j.durationSeconds === 8));
  const noPhoto = P.buildJobs(c, { storyId: 'M', photo: '', accounts: 1 });
  assert.equal(noPhoto[0].phase, 'image');
  assert.deepEqual(clipsOf(noPhoto)[0].needs, [{ phase: 'image', number: 1 }]);
});

test('góc quay: cố định một góc trung cảnh; «xen kẽ» thì cứ 3 cảnh cắt sang cận miếng ăn rồi cắt về, máy không bao giờ chuyển động trong cảnh', () => {
  const fixed = clipsOf(P.buildJobs(P.options({ theme: 'mukbang_one', minutes: 5, place: 'x', camera: 'fixed' }), { storyId: 'M', photo: '/p.jpg', accounts: 1 }));
  assert.ok(fixed.every(j => /^SHOT: the camera is completely still, locked on a tripod, keeping exactly the framing of the attached frame/m.test(j.prompt) && !/clean, clearly visible cut/.test(j.prompt)));
  const varied = clipsOf(P.buildJobs(P.options({ theme: 'mukbang_one', minutes: 5, place: 'x', camera: 'varied' }), { storyId: 'M', photo: '/p.jpg', accounts: 1 }));
  const shot = n => /^SHOT: .*$/m.exec(varied[n - 1].prompt)[0];
  assert.match(shot(1), /keeping exactly the framing of the attached frame/);
  assert.match(shot(2), /completely still/);
  assert.match(shot(3), /cut in the first second to a closer, still shot of the mouth/);
  assert.match(shot(4), /cut in the first second back to the original uploaded photo framing/);
  assert.match(shot(5), /completely still/);
  assert.match(shot(6), /closer, still shot/);
  assert.ok(varied.every(j => /No zoom, no push-in, no pan, no tilt, no orbit and no handheld shake/.test(j.prompt)));
  assert.match(varied[0].prompt, /Camera: match the uploaded reference framing by default/);
});

test('«không lộ mặt»: chỉ hiện nửa mặt dưới, tay và món ăn; không có câu «mặt rõ»', () => {
  const c = P.options({ theme: 'mukbang_one', minutes: 2, place: 'x', faceless: true });
  const jobs = P.buildJobs(c, { storyId: 'M', photo: '', accounts: 1 });
  for (const j of jobs) {
    assert.match(j.prompt, /Only the lower half of the face \(the nose down to the chin and the mouth\), the hands and the food are shown; the eyes are never shown/);
    assert.doesNotMatch(j.prompt, /The face is clearly visible|with the face clearly visible/);
    assert.doesNotMatch(j.prompt, /same face and facial features/);
  }
});

test('chữ người dùng gõ: tên người nổi tiếng vẫn bị chặn; mô tả bàn ăn bình thường thì qua', () => {
  assert.deepEqual(P.problems(P.options({ theme: 'mukbang_one', place: 'bàn gỗ, tô phở bò, đũa tre' })), []);
  const bad = P.problems(P.options({ theme: 'mukbang_one', place: 'bàn ăn của Messi, tô mì' }));
  assert.ok(bad.length >= 1);
  assert.deepEqual(P.problems(P.options({ theme: 'mukbang_feast', who: 'photo' })).length, 1, 'chọn «giống người trong ảnh» mà không có ảnh thì báo');
  assert.deepEqual(P.problems(P.options({ theme: 'mukbang_feast', who: 'photo' }), { hasPhoto: true }), []);
});

test('chạy song song: ảnh mốc đầu đoạn là ảnh «đã ăn đến đâu», đúng phần trăm của cảnh đầu đoạn', () => {
  const c = P.options({ theme: 'mukbang_one', minutes: 5, place: 'x' });
  const jobs = P.buildJobs(c, { storyId: 'M', photo: '', accounts: 3 });
  const keys = jobs.filter(j => j.phase === 'image' && j.number >= 2);
  assert.equal(keys.length, 2);
  const starts = P.segmentsOf(c, 3).slice(1), clips = clipsOf(jobs);
  keys.forEach((k, i) => {
    const pct = eatenOf(clips[starts[i]].prompt)[0];
    assert.match(k.prompt, new RegExp(`about ${pct}% of all the food is already eaten`), 'khớp cảnh đầu đoạn');
    assert.match(k.prompt, /Change only how much food is left/);
    assert.match(k.prompt, /Already happened: the person /);
    assert.doesNotMatch(k.prompt, /\bwork\b|\btools?\b|sweat|hard hat/i);
    assert.deepEqual(k.refList, [{ phase: 'image', number: 1 }]);
  });
  // Cảnh đầu đoạn lấy ảnh mốc, không có dòng nối.
  clips.filter((j, i) => starts.includes(i)).forEach(j => assert.doesNotMatch(j.prompt, /continues directly from the previous clip/));
});

function live(theme, accounts) {
  const cfg = P.options({ theme, minutes: 15, seconds: 8, place: 'x' });
  const jobs = P.buildJobs(cfg, { storyId: 'S', photo: '/p.jpg', accounts }).map((j, i) => ({ ...j, id: 'j' + i, status: 'pending' }));
  const clips = clipsOf(jobs);
  clips.slice(0, 13).forEach(j => { j.status = 'completed'; j.output = '/v' + j.number + '.mp4'; j.lastFrame = '/f' + j.number + '.png'; });
  clips[13].status = 'running';
  return { cfg, jobs, clips };
}

test('chia lại truyện mukbang đang chạy: ảnh mốc mới dùng chữ mukbang và đúng % đã ăn; dòng nối cảnh bị bỏ ở đầu đoạn mới', () => {
  for (const theme of MEALS) {
    const { jobs, clips } = live(theme, 1);
    const plan = P.resegment(jobs, 3);
    assert.ok(plan, theme);
    assert.equal(plan.images.length, 2);
    for (const im of plan.images) {
      assert.match(im.prompt, /Edit the attached photo\. Keep exactly the same table/);
      assert.match(im.prompt, /Change only how much food is left/);
      assert.match(im.prompt, /SOURCE MEAL LOCK/);
      assert.doesNotMatch(im.prompt, /already finished: |sweat|hard hat|\bwork\b|\btools?\b/i, 'không dùng chữ dọn nhà');
      assert.deepEqual(im.refList, [{ file: '/p.jpg' }]);
    }
    for (const ch of plan.changes) {
      assert.doesNotMatch(ch.prompt, /only a consistency reference/);
      assert.ok(!ch.prompt.includes('goes on eating'), 'đầu đoạn mới không còn dòng nối cảnh trước');
      const clip = clips.find(c => c.id === ch.id);
      const im = plan.images.find(x => x.number === ch.needs[0].number);
      const pct = eatenOf(clip.prompt)[0];
      assert.match(im.prompt, new RegExp(`about ${pct}% of all the food is already eaten`), `${theme}: % khớp cảnh ${clip.number}`);
    }
  }
});

test('thumbnail mukbang: «đầy» và «sạch bóng», không nhắc «neglected»; chủ đề cũ không đổi', () => {
  const vi = P.thumbnailPrompt({ title: 'Ăn hết nồi lẩu', lang: 'vi', meal: true });
  assert.match(vi, /table with all the food full and untouched/);
  assert.match(vi, /the plates are empty and clean/);
  assert.match(vi, /"ĐẦY" on the left half and "SẠCH BÓNG" on the right half/);
  assert.match(vi, /"Ăn hết nồi lẩu"/);
  assert.doesNotMatch(vi, /neglected|BEFORE" on/);
  assert.match(P.thumbnailPrompt({ lang: 'en', meal: true }), /"FULL" on the left half and "EMPTY" on the right half/);
  assert.match(P.thumbnailPrompt({ title: 'x' }), /neglected state/);
  assert.match(P.thumbnailPrompt({ title: 'x' }), /"TRƯỚC" on the left half and "SAU" on the right half/);
});

test('tên video và mã thư mục lấy từ nhãn chủ đề mukbang', () => {
  assert.equal(P.videoTitle(P.options({ theme: 'mukbang_one', lang: 'en' })), 'Mukbang · one dish (the plate slowly empties)');
  assert.match(P.videoTitle(P.options({ theme: 'mukbang_feast', lang: 'vi' })), /^Mukbang · bàn tiệc/);
  assert.equal(P.storyIdBase(P.options({ theme: 'mukbang_one' })), 'Mukbang-an-mot-mon-dia-voi-dan');
  assert.equal(P.storyIdBase(P.options({ theme: 'mukbang_one', name: 'Lau Thai' })), 'Lau-Thai');
});

test('Muse chặn cảnh ăn vì nội dung: thử lại bằng prompt an toàn kiểu mukbang (nửa mặt dưới, rồi chỉ tay và món ăn), không nói chuyện «công việc, dụng cụ»', () => {
  const c = P.options({ theme: 'mukbang_one', minutes: 2, place: 'x' });
  const jobs = P.buildJobs(c, { storyId: 'M', photo: '', accounts: 1 });
  const clip = clipsOf(jobs)[2].prompt, base = jobs.find(j => j.phase === 'image').prompt;
  const r1 = P.safeRetryPrompt(clip, 1), r2 = P.safeRetryPrompt(r1, 2);
  assert.match(r1, /SAFETY REWRITE: show only the lower half of the face .* the hands and the food/);
  assert.match(r2, /SAFETY REWRITE: no face and no person is visible at all: only the hands and the food on the table/);
  assert.equal((r2.match(/SAFETY REWRITE/g) || []).length, 1, 'chỉ giữ một dòng viết lại');
  for (const r of [r1, r2]) assert.doesNotMatch(r.split('SAFETY REWRITE')[1], /work|tools|materials|place change/i);
  assert.match(P.safeRetryPrompt(base, 1, { image: true }), /lower half of the face .* the hands and the food/);
  assert.match(P.safeRetryPrompt(base, 2, { image: true }), /show only the table and the food, with no person visible at all/);
  // Chủ đề cũ giữ nguyên lời cũ.
  const old = P.buildJobs(P.options({ theme: 'house_in', minutes: 2, place: 'x' }), { storyId: 'H', photo: '', accounts: 1 });
  assert.match(P.safeRetryPrompt(clipsOf(old)[0].prompt, 1), /focus the whole shot on the work, the tools and the changing place/);
  assert.match(P.safeRetryPrompt(clipsOf(old)[0].prompt, 2), /tools, materials and the place change in front of the camera/);
});

test('ảnh người dùng là nguồn ưu tiên; Auto giữ một chuỗi, còn tách chủ động vẫn lấy ảnh gốc', () => {
  const cfg = P.options({ theme: 'mukbang_feast', minutes: 5, place: 'another table', light: 'cold harsh light', personDesc: 'replacement diner' });
  const photo = '/sample-driven-meal.png';
  const jobs = P.buildJobs(cfg, { storyId: 'MEAL', photo, accounts: 4 });
  assert.equal(jobs.some(j => j.phase === 'image'), false, 'ảnh có sẵn và chọn tự động: không dựng mốc độc lập');
  const clips = clipsOf(jobs);
  assert.match(clips[0].prompt, /SOURCE MEAL LOCK.*food, utensils, table, background, light and camera/);
  assert.match(clips[0].prompt, /settles gently in the seated pose already shown/);
  assert.match(clips[0].prompt, /Source photo note \(ignore if it conflicts with the photo\): another table/);
  assert.doesNotMatch(clips[0].prompt, /cold harsh light|replacement diner|front of the table/);
  assert.match(clips[1].prompt, /FIRST attached image is the exact starting frame.*SECOND attached image.*Do not copy its earlier portions/);
  assert.match(clips.find(x => /drinks from the glass/.test(x.prompt)).prompt, /If the described object is absent.*natural pause/);
  assert.match(clips.find(x => /third dish/.test(x.prompt)).prompt, /do not invent another dish to match an ordinal/);
  const parallel = P.buildJobs({ ...cfg, parallel: 3 }, { storyId: 'MP', photo, accounts: 4 });
  const partImages = parallel.filter(j => j.phase === 'image');
  assert.equal(partImages.length, 2);
  assert.ok(partImages.every(j => j.refList[0].file === photo && /SOURCE MEAL LOCK/.test(j.prompt)));
  assert.equal(P.segmentsOf(P.options({ ...cfg, hasPhoto: true }), 4).length, 1);
});

test('ủy quyền khung đầu và khóa ảnh gốc đúng thứ tự khi hàng đợi chuẩn bị clip, luôn giữ một ảnh cho Flow', async () => {
  const { Queue } = require('../src/queue.cjs');
  const c = P.options({ theme: 'mukbang_one', minutes: 2 });
  const photo = '/reference.png';
  const jobs = P.buildJobs(c, { storyId: 'ORDER', photo });
  const calls = [];
  const q = new Queue({ save: async () => {}, run: async j => {
    calls.push([...j.references]);
    j.lastFrame = '/last-' + j.number + '.png';
    return '/clip-' + j.number + '.mp4';
  } });
  await q.add(jobs);
  await q.start('restore');
  assert.deepEqual(calls[0], [photo]);
  assert.deepEqual(calls[1], ['/last-1.png', photo]);
  assert.deepEqual(calls[2], ['/last-2.png', photo]);
  const flow = clipsOf(P.buildJobs({ ...c, provider: 'flow' }, { storyId: 'F', photo }));
  assert.deepEqual(flow[1].refList, [{ phase: 'clip', number: 1, part: 'lastFrame' }]);
  assert.doesNotMatch(flow[1].prompt, /only a consistency reference/);
});

test('ảnh có mặt + Không lộ mặt: không dùng ảnh toàn mặt trực tiếp làm frame đầu hoặc neo cho clip sau', () => {
  const cfg = P.options({ theme: 'mukbang_one', minutes: 2, faceless: true });
  const jobs = P.buildJobs(cfg, { storyId: 'PRIVATE', photo: '/portrait.png' });
  const crop = jobs[0];
  const clips = clipsOf(jobs);
  assert.equal(crop.phase, 'image');
  assert.match(crop.prompt, /MUKBANG CROP.*Keep the original visible food/);
  assert.match(crop.prompt, /eyes are never shown/);
  assert.deepEqual(crop.refList, [{ file: '/portrait.png' }]);
  assert.deepEqual(clips[0].refList, [{ phase: 'image', number: 1 }]);
  assert.deepEqual(clips[1].refList, [{ phase: 'clip', number: 1, part: 'lastFrame' }, { phase: 'image', number: 1 }]);
  assert.ok(clips.every(j => j.refList.every(ref => !ref.file)));
});
