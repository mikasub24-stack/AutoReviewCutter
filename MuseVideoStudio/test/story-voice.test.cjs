const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const v = require('../src/story-voice.cjs');
const { command } = require('../src/merge.cjs');

const has = (cmd, args = ['--version']) => spawnSync(cmd, args).status === 0;
const hasFfmpeg = has('ffmpeg', ['-version']) && has('ffprobe', ['-version']);
const hasNumpy = process.platform !== 'win32' && has('python3', ['-c', 'import numpy']);
const temp = async t => { const d = await fs.mkdtemp(path.join(os.tmpdir(), 'muse-voice-')); t.after(() => fs.rm(d, { recursive: true, force: true })); return d; };

test('nhận Python 3.10–3.13, bỏ bản cũ/mới; tên giọng clone thành khóa ASCII', () => {
  assert.deepEqual(v.parseVersion('Python 3.12.4'), [3, 12]);
  assert.equal(v.parseVersion('không phải python'), null);
  assert.ok(v.inRange([3, 10]) && v.inRange([3, 13]) && !v.inRange([3, 9]) && !v.inRange([3, 14]) && !v.inRange(null));
  assert.equal(v.slug('Giọng Đức Mạnh!'), 'Giong-Duc-Manh');
  assert.equal(v.slug('???'), 'giong');
});

function fakeRunner(plan) {
  const calls = [];
  const run = async (file, args, options = {}) => {
    calls.push([file, ...args].join(' '));
    for (const [pattern, reply] of plan) if (pattern.test(calls.at(-1))) { const r = typeof reply === 'function' ? await reply(file, args, options) : reply; return { code: 0, out: '', err: '', ...r }; }
    return { code: 0, out: '', err: '' };
  };
  run.calls = calls;
  return run;
}

test('cài giọng: tìm Python, tạo môi trường, cài edge-tts + vieneu, ghi trạng thái sẵn sàng', async t => {
  const dir = await temp(t);
  const messages = [];
  const runner = fakeRunner([[/python3\.12 --version/, { out: 'Python 3.12.4' }], [/-m venv/, async (_f, args) => { const target = args.at(-1); await fs.mkdir(path.join(target, 'bin'), { recursive: true }); await fs.writeFile(path.join(target, 'bin', 'python'), ''); return {}; }]]);
  const svc = v.createVoiceService({ dataDir: dir, platform: 'linux', runner, notify: () => messages.push(svc.status().setupMessage) });
  const status = await svc.setup();
  assert.deepEqual(status.ready, { edge: true, clone: true, chatterbox: false });
  assert.ok(runner.calls.some(c => /-m pip install .*edge-tts/.test(c)));
  assert.ok(runner.calls.some(c => /-m pip install .*vieneu/.test(c)));
  assert.ok(runner.calls.some(c => /-c import vieneu/.test(c)));
  assert.equal(JSON.parse(await fs.readFile(path.join(dir, 'voice-ready.json'), 'utf8')).engines.clone, true);
  assert.ok((await fs.readFile(path.join(dir, 'voice_helper.py'), 'utf8')).includes('def run_clone'));
  const again = v.createVoiceService({ dataDir: dir, platform: 'linux', runner });
  assert.deepEqual((await again.load()).ready, { edge: true, clone: true, chatterbox: false });
});

test('cài giọng: thiếu Python thì báo cách cài; clone lỗi vẫn giữ giọng Microsoft', async t => {
  const dir = await temp(t);
  const none = v.createVoiceService({ dataDir: dir, platform: 'linux', runner: async () => ({ code: 1, out: '', err: 'not found' }) });
  await assert.rejects(() => none.setup(), /Cài Python 3\.12.*Add python\.exe to PATH/);
  assert.match(none.status().setupError, /Python 3\.10/);
  assert.equal(none.status().setupBusy, false);
  const dir2 = await temp(t);
  const runner = fakeRunner([[/python3\.12 --version/, { out: 'Python 3.12.1' }], [/-m venv/, async (_f, args) => { await fs.mkdir(path.join(args.at(-1), 'bin'), { recursive: true }); await fs.writeFile(path.join(args.at(-1), 'bin', 'python'), ''); return {}; }], [/pip install .*vieneu/, { code: 1, err: 'ERROR: No matching distribution found for vieneu' }]]);
  const partial = v.createVoiceService({ dataDir: dir2, platform: 'linux', runner });
  const status = await partial.setup();
  assert.deepEqual(status.ready, { edge: true, clone: false, chatterbox: false });
  assert.match(status.setupMessage, /clone chưa cài được.*No matching distribution/);
});

// Thư viện giả cho edge_tts / vieneu để chạy THẬT voice_helper.py (giao thức, chia câu, thử lại, lỗi).
async function fakeLibs(dir) {
  const libs = path.join(dir, 'fakelibs');
  await fs.mkdir(libs, { recursive: true });
  await fs.writeFile(path.join(libs, 'edge_tts.py'), `
import wave, struct, os, asyncio
async def list_voices():
    if os.environ.get('FAKE_VOICES_FAIL'):
        raise RuntimeError('mạng lỗi')
    rows = [dict(ShortName='vi-VN-HoaiMyNeural', Gender='Female', Locale='vi-VN', Status='GA'), dict(ShortName='vi-VN-NamMinhNeural', Gender='Male', Locale='vi-VN', Status='GA'),
            dict(ShortName='fr-CA-SylvieNeural', Gender='Female', Locale='fr-CA', Status='GA'), dict(ShortName='zh-TW-HsiaoChenNeural', Gender='Female', Locale='zh-TW', Status='GA'),
            dict(ShortName='en-US-AvaMultilingualNeural', Gender='Female', Locale='en-US', Status='GA'), dict(ShortName='xx-YY-CuNeural', Gender='Male', Locale='xx-YY', Status='Deprecated')]
    rows += [dict(ShortName='en-GB-Fake%dNeural' % i, Gender='Male' if i % 2 else 'Female', Locale='en-GB', Status='GA') for i in range(25)]
    return rows
ACTIVE = PEAK = 0
NOAUDIO = 'No audio was received. Please verify that your parameters are correct.'
class Communicate:
    def __init__(self, text, voice):
        self.text, self.voice = text, voice
    async def save(self, path):
        global ACTIVE, PEAK
        ACTIVE += 1; PEAK = max(PEAK, ACTIVE)
        if os.environ.get('FAKE_CALLS'):
            open(os.environ['FAKE_CALLS'], 'a', encoding='utf-8').write(self.voice + '|' + self.text + '\\n')
        try:
            await asyncio.sleep(0.01)
            if 'LOI' in self.text:
                raise RuntimeError('403 Invalid response status')
            if 'KHONG' in self.text or not any(c.isalnum() for c in self.text) or '[' in self.text or '*' in self.text:   # như Microsoft thật: không có gì đọc được thì không trả tiếng
                raise RuntimeError(NOAUDIO)
            if 'DAI' in self.text and len(self.text) > 130:   # cả đoạn dài bị từ chối, từng câu ngắn thì được
                raise RuntimeError(NOAUDIO)
            with wave.open(path, 'wb') as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
                w.writeframes(struct.pack('<h', 1000) * int(16000 * 0.04 * len(self.text)))
        finally:
            ACTIVE -= 1
            if os.environ.get('FAKE_PEAK'):
                open(os.environ['FAKE_PEAK'], 'w').write(str(PEAK))
`);
  await fs.writeFile(path.join(libs, 'vieneu.py'), `
import wave, numpy as np, os
class Vieneu:
    sample_rate = 48000
    def __init__(self, *a, **k):
        self.voices = {}
        self.mode = k.get('mode')
    def add_voice(self, name, ref):
        if not os.path.exists(ref): raise FileNotFoundError(ref)
        self.voices[name] = ref
    def infer(self, text, voice=None, ref_audio=None, denoise=False):
        assert voice in self.voices or ref_audio or (self.mode == 'v3turbo' and voice in ('Thiện Minh', 'Mai Anh', 'Adam bựa')), 'thiếu giọng'
        assert len(text) <= 200, 'đoạn quá dài: %d' % len(text)
        return np.full(int(48000 * 0.03 * len(text)), 0.2, dtype=np.float32)
    def save(self, audio, path):
        pcm = (np.clip(audio, -1, 1) * 32767).astype('<i2').tobytes()
        with wave.open(path, 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes(pcm)
`);
  return libs;
}
async function readyService(dir, libs) {
  const venv = path.join(dir, 'voice-env', 'bin');
  await fs.mkdir(venv, { recursive: true });
  await fs.symlink(spawnSync('which', ['python3']).stdout.toString().trim(), path.join(venv, 'python'));
  await fs.writeFile(path.join(dir, 'voice_helper.py'), await fs.readFile(path.join(__dirname, '../src/voice_helper.py'), 'utf8'));
  await fs.writeFile(path.join(dir, 'voice-ready.json'), JSON.stringify({ engines: { edge: true, clone: true } }));
  process.env.PYTHONPATH = libs; process.env.VOICE_RETRY_SECONDS = '0';
  const svc = v.createVoiceService({ dataDir: dir, platform: 'linux' });
  await svc.load();
  return svc;
}

test('giọng Microsoft (edge): đọc nhiều cảnh, báo tiến độ, thử lại rồi báo lỗi thật', { skip: !(hasFfmpeg && hasNumpy) && 'cần ffmpeg + python3 + numpy' }, async t => {
  const dir = await temp(t);
  const svc = await readyService(dir, await fakeLibs(dir));
  const progress = [];
  const out = await svc.synth({ engine: 'edge', voice: 'vi-VN-HoaiMyNeural', items: [{ id: '1', text: 'Xin chào các bạn' }, { id: '2', text: 'Hôm nay trời đẹp lắm' }], dir: path.join(dir, 'run'), onProgress: m => progress.push(m) });
  assert.deepEqual(out.map(o => o.id), ['1', '2']);
  assert.ok(Math.abs(out[0].seconds - 0.04 * 'Xin chào các bạn'.length) < 0.1);
  assert.ok(progress.includes('Đã đọc 2/2 cảnh'));
  await assert.rejects(() => svc.synth({ engine: 'edge', voice: 'vi-VN-HoaiMyNeural', items: [{ id: '1', text: 'LOI' }], dir: path.join(dir, 'run2') }), /Microsoft không trả giọng đọc.*403/);
  await assert.rejects(() => svc.synth({ engine: 'edge', voice: 'giong-la', items: [{ id: '1', text: 'a' }], dir: path.join(dir, 'run3') }), /Chọn một giọng Microsoft/);
});

test('giọng đã đọc xong được nhớ: xuất lại sau lỗi chỉ đọc lại cảnh lỗi; đổi giọng hoặc đổi lời thì đọc lại', { skip: !(hasFfmpeg && hasNumpy) && 'cần ffmpeg + python3 + numpy' }, async t => {
  const dir = await temp(t);
  const svc = await readyService(dir, await fakeLibs(dir));
  const calls = path.join(dir, 'calls.txt');
  process.env.FAKE_CALLS = calls;
  t.after(() => { delete process.env.FAKE_CALLS; });
  const log = async () => (await fs.readFile(calls, 'utf8').catch(() => '')).split('\n').filter(Boolean);
  const items = text => [{ id: 'a', label: '1', text: 'Cảnh một đọc được.' }, { id: 'b', label: '2', text }, { id: 'c', label: '3', text: 'Cảnh ba đọc được.' }];
  const voice = 'vi-VN-HoaiMyNeural';
  // Lần 1: cảnh 2 bị Microsoft từ chối → báo lỗi, nhưng cảnh 1 và 3 đã đọc xong.
  await assert.rejects(() => svc.synth({ engine: 'edge', voice, items: items('LOI cảnh hai'), dir: path.join(dir, 'run1') }), /Microsoft không trả giọng đọc.*403/);
  const first = await log();
  assert.equal(first.filter(l => /Cảnh một/.test(l)).length, 1, 'cảnh 1 đọc đúng một lần');
  assert.equal(first.filter(l => /Cảnh ba/.test(l)).length, 1, 'cảnh 3 đọc đúng một lần');
  // Lần 2 (xuất lại, cảnh lỗi đã ổn): chỉ cảnh 2 gọi Microsoft lại.
  const progress = [];
  const out = await svc.synth({ engine: 'edge', voice, items: items('Cảnh hai đọc được.'), dir: path.join(dir, 'run2'), onProgress: m => progress.push(m) });
  assert.deepEqual(out.map(o => o.id), ['a', 'b', 'c']);
  const second = (await log()).slice(first.length);
  assert.equal(second.length, 1, 'chỉ đọc lại cảnh lỗi: ' + second.join(' | '));
  assert.match(second[0], /Cảnh hai/);
  assert.ok(progress.some(m => /Dùng lại giọng đã đọc 2\/3 cảnh/.test(m)), progress.join(' | '));
  assert.ok(out.every(o => o.seconds > 0), 'file giọng dùng lại vẫn đúng và có độ dài');
  // Lần 3: xuất lại hoàn toàn giống nhau → không gọi Microsoft nữa, kể cả đổi tốc độ / âm lượng (áp dụng sau khi đọc).
  const before = (await log()).length;
  const again = await svc.synth({ engine: 'edge', voice, items: items('Cảnh hai đọc được.'), dir: path.join(dir, 'run3'), tempo: 1.2, volume: 0.8 });
  assert.equal(again.length, 3);
  assert.equal((await log()).length, before, 'cùng giọng + cùng lời: không đọc lại');
  // Đổi giọng thì phải đọc lại hết.
  await svc.synth({ engine: 'edge', voice: 'vi-VN-NamMinhNeural', items: items('Cảnh hai đọc được.'), dir: path.join(dir, 'run4') });
  assert.equal((await log()).length, before + 3, 'đổi giọng: đọc lại cả 3 cảnh');
  // Giọng clone không được nhớ (file mẫu có thể đổi).
});

test('giọng Microsoft: bản dự phòng có hơn 70 ngôn ngữ, Việt rồi Anh đứng đầu; danh sách thật được lọc và xếp theo ngôn ngữ', () => {
  assert.ok(v.EDGE_VOICES.length >= 190, 'số giọng dự phòng: ' + v.EDGE_VOICES.length);
  assert.ok(new Set(v.EDGE_VOICES.map(x => x.language)).size >= 70, 'số nhóm ngôn ngữ');
  assert.deepEqual(v.EDGE_VOICES.slice(0, 2).map(x => [x.id, x.name, x.lang, x.language]), [['vi-VN-HoaiMyNeural', 'Hoài My (nữ)', 'vi', 'Tiếng Việt'], ['vi-VN-NamMinhNeural', 'Nam Minh (nam)', 'vi', 'Tiếng Việt']]);
  assert.ok(v.EDGE_VOICES.some(x => x.id === 'en-US-AriaNeural' && x.lang === 'en'));
  assert.ok(v.EDGE_VOICES.some(x => x.id === 'zh-TW-HsiaoChenNeural' && x.lang === 'zh' && /phồn thể/.test(x.language)), 'Trung phồn thể so khớp với tiếng Trung');
  assert.ok(v.EDGE_VOICES.some(x => x.lang === '*' && /Multilingual/.test(x.id)), 'có nhóm giọng đa ngôn ngữ');
  assert.equal(new Set(v.EDGE_VOICES.map(x => x.id)).size, v.EDGE_VOICES.length, 'không trùng giọng');
  const rows = [
    { ShortName: 'en-US-AvaMultilingualNeural', Gender: 'Female', Locale: 'en-US', Status: 'GA' }, { ShortName: 'fr-CA-SylvieNeural', Gender: 'Female', Locale: 'fr-CA', Status: 'GA' },
    { ShortName: 'zh-TW-HsiaoChenNeural', Gender: 'Female', Locale: 'zh-TW', Status: 'GA' }, { ShortName: 'vi-VN-NamMinhNeural', Gender: 'Male', Locale: 'vi-VN', Status: 'GA' },
    { ShortName: 'xx-YY-CuNeural', Gender: 'Male', Locale: 'xx-YY', Status: 'Deprecated' }, { ShortName: 'sw-KE-ZuriNeural', Gender: 'Female', Locale: 'sw-KE', Status: 'GA' },
    { ShortName: 'zz-ZZ-LaNeural', Gender: 'Male', Locale: 'zz-ZZ' }, { ShortName: 'hỏng', Gender: 'Male', Locale: 'en-US' }, { ShortName: 'en-US-NoGender', Locale: 'en-US' },
    ...Array.from({ length: 25 }, (_, i) => ({ ShortName: `en-GB-Fake${i}Neural`, Gender: i % 2 ? 'Male' : 'Female', Locale: 'en-GB', Status: 'GA' }))
  ];
  const list = v.buildEdgeVoices([...rows, rows[3]]);
  assert.equal(list[0].id, 'vi-VN-NamMinhNeural', 'tiếng Việt đứng đầu');
  assert.equal(list[1].lang, 'en', 'rồi tiếng Anh');
  assert.equal(list.at(-1).id, 'en-US-AvaMultilingualNeural', 'nhóm đa ngôn ngữ xếp cuối cùng');
  assert.equal(list.at(-1).lang, '*');
  assert.equal(list.at(-2).id, 'zz-ZZ-LaNeural', 'ngôn ngữ lạ xếp trước nhóm đa ngôn ngữ');
  assert.ok(!list.some(x => x.id === 'xx-YY-CuNeural'), 'giọng ngừng hỗ trợ bị bỏ');
  assert.ok(!list.some(x => x.id === 'hỏng' || x.id === 'en-US-NoGender'), 'dòng hỏng bị bỏ');
  assert.equal(list.filter(x => x.id === 'vi-VN-NamMinhNeural').length, 1, 'không trùng');
  const fr = list.find(x => x.id === 'fr-CA-SylvieNeural');
  assert.deepEqual([fr.lang, fr.language, fr.name], ['fr', 'Tiếng Pháp', 'Sylvie (nữ) · fr-CA']);
  assert.equal(list.find(x => x.id === 'zz-ZZ-LaNeural').language, 'zz-ZZ', 'ngôn ngữ chưa có tên thì ghi mã vùng');
  assert.deepEqual(v.buildEdgeVoices(rows.slice(0, 6)), [], 'danh sách quá ngắn (lỗi tải) không được tin');
  assert.deepEqual(v.buildEdgeVoices(null), []);
});

test('danh sách giọng thật từ Microsoft: tải, lưu, dùng được giọng chỉ có trong danh sách thật; lỗi thì giữ danh sách cũ', { skip: !(hasFfmpeg && hasNumpy) && 'cần ffmpeg + python3 + numpy' }, async t => {
  const dir = await temp(t);
  const svc = await readyService(dir, await fakeLibs(dir));
  assert.deepEqual([svc.status().catalog.live, svc.status().edgeVoices.length], [false, v.EDGE_VOICES.length], 'chưa tải thì dùng bản dự phòng');
  await assert.rejects(() => svc.synth({ engine: 'edge', voice: 'fr-CA-SylvieNeural', items: [{ id: '1', text: 'a' }], dir: path.join(dir, 'a') }), /Chọn một giọng Microsoft/);
  await svc.refreshCatalog({ force: true });
  const st = svc.status();
  assert.equal(st.catalog.live, true); assert.equal(st.catalog.busy, false); assert.equal(st.catalog.error, '');
  assert.equal(st.catalog.count, st.edgeVoices.length);
  assert.ok(st.edgeVoices.some(x => x.id === 'fr-CA-SylvieNeural'), 'giọng mới từ Microsoft có trong danh sách');
  assert.equal(st.edgeVoices[0].lang, 'vi');
  const saved = JSON.parse(await fs.readFile(path.join(dir, 'ms-voices.json'), 'utf8'));
  assert.ok(saved.rows.length >= 30 && saved.at > 0, 'danh sách đã lưu');
  const [one] = await svc.synth({ engine: 'edge', voice: 'fr-CA-SylvieNeural', items: [{ id: '1', text: 'Bonjour tout le monde' }], dir: path.join(dir, 'b') });
  assert.ok(one.seconds > 0.3);
  const again = v.createVoiceService({ dataDir: dir, platform: 'linux' });
  const loaded = await again.load();
  assert.equal(loaded.catalog.live, true, 'mở lại app vẫn dùng danh sách đã lưu');
  assert.ok(loaded.edgeVoices.some(x => x.id === 'fr-CA-SylvieNeural'));
  // Không ép tải khi danh sách còn mới: không chạy gì (đặt lỗi giả mà vẫn không báo lỗi).
  process.env.FAKE_VOICES_FAIL = '1';
  t.after(() => { delete process.env.FAKE_VOICES_FAIL; });
  const fresh = await svc.refreshCatalog();
  assert.equal(fresh.catalog.error, '', 'còn mới nên không tải lại');
  await assert.rejects(() => svc.refreshCatalog({ force: true }), /Chưa tải được danh sách giọng Microsoft \(.*mạng lỗi.*\)\. Đang dùng danh sách có sẵn\./);
  assert.match(svc.status().catalog.error, /Chưa tải được danh sách giọng Microsoft/);
  assert.equal(svc.status().catalog.live, true, 'lỗi tải thì giữ danh sách đã có');
  assert.equal(svc.status().catalog.busy, false);
});

test('danh sách giọng thật: chưa cài giọng Microsoft thì không tải (ép tải báo rõ)', async t => {
  const dir = await temp(t);
  const svc = v.createVoiceService({ dataDir: dir, platform: 'linux', runner: async () => { throw Error('không được chạy'); } });
  await svc.load();
  assert.equal((await svc.refreshCatalog()).catalog.live, false);
  await assert.rejects(() => svc.refreshCatalog({ force: true }), /Chưa cài giọng Microsoft/);
});

test('giọng Việt có sẵn VieNeu: 25 giọng, đọc không cần file mẫu, nghe thử, chọn sai hoặc chưa cài thì báo; helper luôn là bản mới', { skip: !(hasFfmpeg && hasNumpy) && 'cần ffmpeg + python3 + numpy' }, async t => {
  const dir = await temp(t);
  const svc = await readyService(dir, await fakeLibs(dir));
  const presets = svc.status().presets;
  assert.equal(presets.length, 25);
  assert.deepEqual(presets[0], { name: 'Adam bựa', desc: 'Nam · Bắc · Phong cách tự nhiên', gender: 'm', region: 'Bắc' });
  assert.deepEqual([...new Set(presets.map(p => p.region))].sort(), ['Bắc', 'Nam', 'Trung']);
  assert.ok(presets.some(p => p.name === 'Thiện Minh') && presets.some(p => p.name === 'Mai Anh'));
  await fs.writeFile(path.join(dir, 'voice_helper.py'), 'raise SystemExit(5)\n');   // bản cũ của lần cài trước
  const progress = [];
  const [one] = await svc.synth({ engine: 'preset', voice: 'Thiện Minh', items: [{ id: '1', text: 'Xin chào các bạn. Hôm nay trời đẹp lắm.' }], dir: path.join(dir, 'p'), onProgress: m => progress.push(m) });
  assert.ok(one.seconds > 0.5); assert.match(one.file, /\.wav$/);
  assert.ok(progress.includes('Đã nạp mô hình giọng.') && progress.includes('Đã đọc 1/1 cảnh'));
  assert.match(await fs.readFile(path.join(dir, 'voice_helper.py'), 'utf8'), /def run_preset/, 'helper được chép lại từ bản của app');
  const file = await svc.preview({ engine: 'preset', voice: 'Mai Anh', text: 'Xin chào' });
  assert.match(file, /nghe-.*\.wav$/); await fs.access(file);
  await assert.rejects(() => svc.synth({ engine: 'preset', voice: 'Giọng không có', items: [{ id: '1', text: 'a' }], dir: path.join(dir, 'x') }), /Chọn một giọng Việt có sẵn/);
  await assert.rejects(() => svc.synth({ engine: 'preset', voice: '', items: [{ id: '1', text: 'a' }], dir: path.join(dir, 'y') }), /Chọn một giọng Việt có sẵn/);
  // Giọng có trong danh sách của app nhưng thư viện VieNeu không có: báo đúng tên giọng, không đổi sang giọng khác.
  await assert.rejects(() => svc.synth({ engine: 'preset', voice: 'Ngọc Trân', items: [{ id: '1', text: 'a' }], dir: path.join(dir, 'z') }), /Giọng VieNeu «Ngọc Trân» chưa đọc được/);
  // Chưa cài VieNeu (clone chưa sẵn sàng) thì báo cài.
  const dir2 = await temp(t);
  await fs.writeFile(path.join(dir2, 'voice-ready.json'), JSON.stringify({ engines: { edge: true, clone: false } }));
  const bare = v.createVoiceService({ dataDir: dir2, platform: 'linux' }); await bare.load();
  await assert.rejects(() => bare.synth({ engine: 'preset', voice: 'Thiện Minh', items: [{ id: '1', text: 'a' }], dir: path.join(dir2, 'p') }), /Chưa cài giọng VieNeu/);
});

test('tốc độ đọc: tempo 0.9 làm lời dài hơn đúng tỉ lệ', { skip: !(hasFfmpeg && hasNumpy) && 'cần ffmpeg + python3 + numpy' }, async t => {
  const dir = await temp(t);
  const svc = await readyService(dir, await fakeLibs(dir));
  const text = 'Một hai ba bốn năm sáu bảy tám chín mười';
  const [normal] = await svc.synth({ engine: 'edge', voice: 'vi-VN-NamMinhNeural', items: [{ id: 'a', text }], dir: path.join(dir, 'n') });
  const [slowed] = await svc.synth({ engine: 'edge', voice: 'vi-VN-NamMinhNeural', items: [{ id: 'a', text }], tempo: 0.9, dir: path.join(dir, 's') });
  assert.ok(Math.abs(slowed.seconds / normal.seconds - 1 / 0.9) < 0.05, `${normal.seconds} → ${slowed.seconds}`);
});

test('tốc độ đọc chỉnh mịn 0.5×–2× (ngoài khoảng thì kẹp lại) và âm lượng giọng 0–200%', { skip: !(hasFfmpeg && hasNumpy) && 'cần ffmpeg + python3 + numpy' }, async t => {
  const dir = await temp(t);
  const svc = await readyService(dir, await fakeLibs(dir));
  const text = 'Một hai ba bốn năm sáu bảy tám chín mười';
  const make = async (name, extra) => (await svc.synth({ engine: 'edge', voice: 'vi-VN-NamMinhNeural', items: [{ id: 'a', text }], dir: path.join(dir, name), ...extra }))[0];
  const level = async file => { const m = /mean_volume:\s*(-?[\d.]+|-inf) dB/.exec(spawnSync('ffmpeg', ['-hide_banner', '-nostdin', '-i', file, '-af', 'volumedetect', '-f', 'null', '-'], { encoding: 'utf8' }).stderr); return m[1] === '-inf' ? -200 : Number(m[1]); };
  const normal = await make('n', {});
  const fast = await make('f', { tempo: 1.5 }), slow = await make('s', { tempo: 0.6 });
  assert.ok(Math.abs(normal.seconds / fast.seconds - 1.5) < 0.06, `1.5×: ${normal.seconds} → ${fast.seconds}`);
  assert.ok(Math.abs(slow.seconds / normal.seconds - 1 / 0.6) < 0.06, `0.6×: ${normal.seconds} → ${slow.seconds}`);
  const fastest = await make('x', { tempo: 9 }), slowest = await make('y', { tempo: 0.1 }), junk = await make('j', { tempo: 'abc' });
  assert.ok(Math.abs(normal.seconds / fastest.seconds - 2) < 0.08, 'tempo quá lớn bị kẹp ở 2×');
  assert.ok(Math.abs(slowest.seconds / normal.seconds - 2) < 0.08, 'tempo quá nhỏ bị kẹp ở 0.5×');
  assert.ok(Math.abs(junk.seconds - normal.seconds) < 0.05, 'giá trị lạ → 1×');
  const base = await level(normal.file), half = await level((await make('h', { volume: 0.5 })).file), twice = await level((await make('d', { volume: 2 })).file);
  assert.ok(Math.abs(base - half - 6.02) < 0.6, `50% phải nhỏ hơn ~6 dB: ${base} → ${half}`);
  assert.ok(twice - base > 3 && twice - base < 6.5, `200% phải to hơn tới ~6 dB (có chặn đỉnh): ${base} → ${twice}`);
  const mute = await level((await make('m', { volume: 0 })).file);
  assert.ok(mute < -80 || Number.isNaN(mute), `0% là im lặng: ${mute}`);
  const same = await make('k', { volume: 1, tempo: 1 });
  assert.equal(same.file.endsWith('-t.wav'), false, '1× và 100% không đụng tới file gốc');
  assert.deepEqual([v.normTempo(0.3), v.normTempo(1.234), v.normTempo(5), v.normTempo('x'), v.normTempo(0)], [0.5, 1.23, 2, 1, 1]);
  assert.deepEqual([v.normVolume(-3), v.normVolume(0), v.normVolume(1.254), v.normVolume(9), v.normVolume(undefined), v.normVolume('')], [0, 0, 1.25, 2, 1, 1]);
});

test('clone miễn phí: thêm giọng mẫu (có tick đồng ý), nghe thử, đọc câu dài chia đoạn ≤200 ký tự, xóa giọng', { skip: !(hasFfmpeg && hasNumpy) && 'cần ffmpeg + python3 + numpy' }, async t => {
  const dir = await temp(t);
  const svc = await readyService(dir, await fakeLibs(dir));
  const sample = path.join(dir, 'mau.wav'), quiet = path.join(dir, 'im.wav'), brief = path.join(dir, 'ngan.wav');
  const ff = (...a) => command('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', ...a], 60000);
  await ff('-f', 'lavfi', '-i', 'sine=f=220:d=6', sample);
  await ff('-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono', '-t', '6', quiet);
  await ff('-f', 'lavfi', '-i', 'sine=f=220:d=1', brief);
  await assert.rejects(() => svc.addClone({ name: 'Tôi', source: sample, consent: false }), /Tick xác nhận/);
  await assert.rejects(() => svc.addClone({ name: '', source: sample, consent: true }), /Đặt tên/);
  await assert.rejects(() => svc.addClone({ name: 'Ngắn', source: brief, consent: true }), /quá ngắn/);
  await assert.rejects(() => svc.addClone({ name: 'Im', source: quiet, consent: true }), /im lặng/);
  assert.deepEqual(svc.status().clones, []);
  const added = await svc.addClone({ name: 'Giọng của Mạnh', source: sample, consent: true });
  assert.deepEqual(added, { key: 'Giong-cua-Manh', name: 'Giọng của Mạnh' });
  assert.deepEqual(svc.status().clones, [added]);
  const again = v.createVoiceService({ dataDir: dir, platform: 'linux' });
  assert.deepEqual((await again.load()).clones, [added], 'giọng clone còn sau khi mở lại app');
  const long = 'Đây là một câu khá dài để thử việc chia đoạn. '.repeat(12).trim();
  const [one] = await svc.synth({ engine: 'clone', voice: added.key, items: [{ id: '1', text: long }], dir: path.join(dir, 'c') });
  assert.ok(one.seconds > 5);
  const file = await svc.preview({ engine: 'clone', voice: added.key, text: 'Xin chào' });
  assert.match(file, /nghe-.*\.wav$/);
  await fs.access(file);
  await assert.rejects(() => svc.synth({ engine: 'clone', voice: 'khong-co', items: [{ id: '1', text: 'a' }], dir: path.join(dir, 'x') }), /Chưa chọn giọng clone/);
  await svc.removeClone(added.key);
  assert.deepEqual(svc.status().clones, []);
});

test('chưa cài giọng thì báo rõ; giọng Windows chỉ chạy trên Windows', async t => {
  const dir = await temp(t);
  const svc = v.createVoiceService({ dataDir: dir, platform: 'linux' });
  await svc.load();
  await assert.rejects(() => svc.synth({ engine: 'clone', voice: 'x', items: [{ id: '1', text: 'a' }], dir }), /Bấm «Cài giọng miễn phí»/);
  await assert.rejects(() => svc.synth({ engine: 'windows', voice: '', items: [{ id: '1', text: 'a' }], dir }), /chỉ dùng được trên Windows hoặc macOS/);
  await assert.rejects(() => svc.synth({ engine: 'none', items: [{ id: '1', text: 'a' }], dir }), /Chưa chọn giọng/);
  assert.deepEqual(await svc.listWindowsVoices(), []);
});

test('giọng Windows: gọi PowerShell với file lệnh UTF-8, đọc danh sách giọng', async t => {
  const dir = await temp(t);
  const calls = [];
  const runner = async (file, args, options) => {
    calls.push({ file, args });
    if (args.some(a => /sapi-list\.ps1$/.test(a))) return { code: 0, out: 'Microsoft An|vi-VN|Male\r\nMicrosoft Zira|en-US|Female\r\n', err: '' };
    const job = JSON.parse(await fs.readFile(args.at(-1), 'utf8'));
    assert.equal(job.voice, 'Microsoft An');
    assert.equal(job.items[0].text, 'Xin chào Việt Nam');
    for (const item of job.items) await fs.writeFile(item.out, 'wav');
    for (const item of job.items) options.onLine(JSON.stringify({ done: item.id }));
    return { code: 0, out: '', err: '' };
  };
  const svc = v.createVoiceService({ dataDir: dir, platform: 'win32', runner, getFfmpeg: () => 'ffmpeg' });
  const voices = await svc.listWindowsVoices();
  assert.deepEqual(voices.map(x => x.name), ['Microsoft An', 'Microsoft Zira']);
  assert.equal(voices[0].culture, 'vi-VN');
  assert.match(await fs.readFile(path.join(dir, 'sapi-speak.ps1'), 'utf8').catch(() => ''), /^$/, 'chưa đọc thì chưa có file lệnh');
  // synth cần ffprobe thật để đo giờ; ở đây chỉ kiểm tra phần gọi PowerShell nên chặn ở bước đo.
  await assert.rejects(() => svc.synth({ engine: 'windows', voice: 'Microsoft An', items: [{ id: '1', text: 'Xin chào Việt Nam' }], dir: path.join(dir, 'w') }));
  assert.ok(calls.some(c => c.file === 'powershell.exe' && c.args.includes('-ExecutionPolicy') && c.args.includes('Bypass') && c.args.some(a => /sapi-speak\.ps1$/.test(a))));
  assert.match(await fs.readFile(path.join(dir, 'sapi-speak.ps1'), 'utf8'), /System\.Speech/);
});

test('giọng Microsoft bị «No audio was received»: làm sạch chữ, cảnh không có chữ thì im lặng, cả đoạn bị từ chối thì đọc từng câu, chỉ 2 cảnh một lúc, lỗi nêu đúng số cảnh', { skip: !(hasFfmpeg && hasNumpy) && 'cần ffmpeg + python3 + numpy' }, async t => {
  const dir = await temp(t);
  const svc = await readyService(dir, await fakeLibs(dir));
  const peak = path.join(dir, 'peak.txt');
  process.env.FAKE_PEAK = peak;
  t.after(() => { delete process.env.FAKE_PEAK; });
  const long = 'Câu thứ nhất của cảnh dài này có độ dài vừa đủ để đọc được. Câu thứ hai cũng dài vừa phải như thế nhưng DAI hơn một chút. Câu thứ ba kết thúc cảnh dài này rất gọn.';
  assert.ok(long.length > 130);
  const progress = [];
  const out = await svc.synth({
    engine: 'edge', voice: 'vi-VN-HoaiMyNeural', dir: path.join(dir, 'ok'), onProgress: m => progress.push(m),
    items: [
      { id: 'a', label: '1', text: 'Xin chào các bạn' },
      { id: 'b', label: '2', text: '… 😀 [Nhạc nền] ***' },
      { id: 'c', label: '3', text: long },
      { id: 'd', label: '4', text: 'Trời đẹp quá 😀 [cười] **hôm nay**' },
      { id: 'e', label: '5', text: 'Ngày thứ năm' }, { id: 'f', label: '6', text: 'Ngày thứ sáu' }
    ]
  });
  assert.deepEqual(out.map(o => o.id), ['a', 'c', 'd', 'e', 'f'], 'cảnh 2 chỉ có dấu / emoji / ghi chú nên không có giọng, các cảnh khác đủ');
  assert.ok(progress.some(m => /Bỏ qua cảnh 2: lời đọc không có chữ để đọc/.test(m)), progress.join(' | '));
  assert.ok(progress.includes('Đã đọc 5/6 cảnh'));
  assert.ok(Number(await fs.readFile(peak, 'utf8')) <= 2, 'không gọi Microsoft quá 2 cảnh cùng lúc: ' + await fs.readFile(peak, 'utf8'));
  assert.ok(out.find(o => o.id === 'c').seconds > 0.5, 'cảnh dài được nối từ nhiều câu');
  // không còn file .part dư
  assert.deepEqual((await fs.readdir(path.join(dir, 'ok'))).filter(f => /\.part\d+$/.test(f)), []);
  // mọi cảnh đều không có chữ: không lỗi, không có giọng nào
  assert.deepEqual(await svc.synth({ engine: 'edge', voice: 'vi-VN-HoaiMyNeural', items: [{ id: 'x', label: '1', text: '...' }, { id: 'y', label: '2', text: '[im lặng]' }], dir: path.join(dir, 'blank') }), []);
  // cảnh Microsoft không bao giờ đọc: báo đúng số cảnh, nguyên nhân thật và cách tránh
  await assert.rejects(
    () => svc.synth({ engine: 'edge', voice: 'vi-VN-HoaiMyNeural', items: [{ id: 'g', label: '7', text: 'Bình thường' }, { id: 'h', label: '12', text: 'Chữ KHONG đọc được' }], dir: path.join(dir, 'bad') }),
    err => /Microsoft không trả giọng đọc cho cảnh 12 \(No audio was received/.test(err.message) && !/cảnh 7/.test(err.message) && /Giọng Việt có sẵn VieNeu/.test(err.message) && /đợi 1–2 phút/.test(err.message)
  );
});

test('macOS: liệt kê giọng bằng `say -v ?`, đọc từng cảnh bằng say rồi đổi sang wav bằng FFmpeg', { skip: !hasFfmpeg && 'cần ffmpeg + ffprobe' }, async t => {
  const dir = await temp(t);
  const calls = [];
  const runner = async (file, args) => {
    calls.push([file, ...args]);
    if (file === 'say' && args[0] === '-v' && args[1] === '?') return { code: 0, out: 'Albert              en_US    # Hello! My name is Albert.\nLinh                vi_VN    # Xin chào, tên tôi là Linh.\n', err: '' };
    if (file === 'say') {
      const out = args[args.indexOf('-o') + 1], text = await fs.readFile(args[args.indexOf('-f') + 1], 'utf8');
      assert.equal(text, 'Xin chào Việt Nam');
      const r = spawnSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=0.5', '-f', 'aiff', out]);
      assert.equal(r.status, 0, String(r.stderr));
      return { code: 0, out: '', err: '' };
    }
    throw Error('không mong đợi: ' + file);
  };
  const progress = [];
  const svc = v.createVoiceService({ dataDir: dir, platform: 'darwin', runner, getFfmpeg: () => 'ffmpeg' });
  const voices = await svc.listWindowsVoices();
  assert.deepEqual(voices.map(x => [x.name, x.culture]), [['Albert', 'en-US'], ['Linh', 'vi-VN']]);
  assert.equal(svc.status().platform, 'darwin');
  const out = await svc.synth({ engine: 'windows', voice: 'Linh', items: [{ id: '1', text: 'Xin chào Việt Nam' }, { id: '2', text: '…' }], dir: path.join(dir, 's'), onProgress: m => progress.push(m) });
  assert.equal(out.length, 1, 'cảnh chỉ có dấu câu thì để im lặng');
  assert.ok(out[0].seconds > 0.3 && out[0].seconds < 0.8, String(out[0].seconds));
  assert.ok(calls.some(c => c[0] === 'say' && c[1] === '-v' && c[2] === 'Linh' && c.includes('-o') && c.includes('-f')));
  assert.ok(progress.some(m => /Đã đọc 1\/2 cảnh/.test(m)));
  const left = (await fs.readdir(path.join(dir, 's'))).filter(f => /\.(txt|aiff)$/.test(f));
  assert.deepEqual(left, [], 'xóa file tạm');
});

test('macOS: say lỗi thì báo rõ; không có giọng nào thì danh sách rỗng; thiếu Python báo cách cài bằng brew / python.org', async t => {
  const dir = await temp(t);
  const failing = async (file, args) => file === 'say' && args[1] === '?' ? { code: 1, out: '', err: 'x' } : file === 'say' ? { code: 1, out: '', err: 'Voice Foo not found' } : { code: 1, out: '', err: 'no' };
  const svc = v.createVoiceService({ dataDir: dir, platform: 'darwin', runner: failing, getFfmpeg: () => 'ffmpeg' });
  assert.deepEqual(await svc.listWindowsVoices(), []);
  await assert.rejects(() => svc.synth({ engine: 'windows', voice: 'Foo', items: [{ id: '1', text: 'Xin chào' }], dir: path.join(dir, 's') }), /Voice Foo not found/);
  await assert.rejects(() => svc.setup(), /python\.org[\s\S]*brew install python@3\.12/);
  assert.match(svc.status().setupError, /macOS/);
  assert.ok(v.MISSING_PYTHON_MAC.includes('brew install python@3.12'));
});

test('macOS: tìm Python cả ở Homebrew (Apple Silicon, Intel) khi mở app từ Finder không có PATH', async t => {
  const dir = await temp(t);
  const tried = [];
  const runner = async (file, args) => { tried.push(file); return file === '/opt/homebrew/bin/python3.12' ? { code: 0, out: 'Python 3.12.7', err: '' } : { code: 1, out: '', err: 'không có' }; };
  const svc = v.createVoiceService({ dataDir: dir, platform: 'darwin', runner });
  await svc.setup().catch(() => {});
  assert.ok(tried.includes('/opt/homebrew/bin/python3.12'));
  assert.ok(tried.indexOf('python3.12') < tried.indexOf('/opt/homebrew/bin/python3.12'), 'thử tên ngắn trước, đường dẫn đầy đủ sau');
});

test('Chatterbox: mã giọng, độ cảm xúc, danh sách giọng gốc + giọng từ file mẫu', () => {
  assert.deepEqual(v.parseChatterbox('original:builtin'), { model: 'original', clone: '', cat: '' });
  assert.deepEqual(v.parseChatterbox('turbo:clone:giong-toi'), { model: 'turbo', clone: 'giong-toi', cat: '' });
  assert.deepEqual(v.parseChatterbox('turbo:cat:deep-narrator'), { model: 'turbo', clone: '', cat: 'deep-narrator' });
  assert.equal(v.parseChatterbox('turbo:cat:../x'), null);
  assert.equal(v.parseChatterbox('en-US-GuyNeural'), null);
  assert.equal(v.normExaggeration('9'), 2); assert.equal(v.normExaggeration(0), 0.25); assert.equal(v.normExaggeration('x'), 0.5); assert.equal(v.normExaggeration(0.73), 0.73);
  assert.deepEqual(v.CHATTERBOX_VOICES.map(x => x.id), ['original:builtin', 'turbo:builtin']);
  assert.ok(v.ENGINES.includes('chatterbox'));
});

test('cài Chatterbox: có card NVIDIA thì cài PyTorch GPU trước, ghi sẵn sàng mà không xóa giọng đã cài', async t => {
  const dir = await temp(t);
  await fs.writeFile(path.join(dir, 'voice-ready.json'), JSON.stringify({ engines: { edge: true, clone: false } }));
  const runner = fakeRunner([[/python3\.12 --version/, { out: 'Python 3.12.4' }], [/nvidia-smi/, { out: 'NVIDIA GeForce RTX 3060\n' }],
    [/-m venv/, async (_f, args) => { const target = args.at(-1); await fs.mkdir(path.join(target, 'bin'), { recursive: true }); await fs.writeFile(path.join(target, 'bin', 'python'), ''); return {}; }]]);
  const svc = v.createVoiceService({ dataDir: dir, platform: 'linux', runner, catalogDir: path.join(dir, 'khong-co') });
  await svc.load();
  const status = await svc.setupChatterbox();
  assert.deepEqual(status.ready, { edge: true, clone: false, chatterbox: true });
  assert.equal(status.chatterbox.gpu, 'NVIDIA GeForce RTX 3060');
  const gpuAt = runner.calls.findIndex(c => /torch==2\.6\.0 .*cu124/.test(c)), cbAt = runner.calls.findIndex(c => /pip install .*chatterbox-tts/.test(c));
  assert.ok(gpuAt >= 0 && cbAt > gpuAt, runner.calls.join('\n'));
  const saved = JSON.parse(await fs.readFile(path.join(dir, 'voice-ready.json'), 'utf8'));
  assert.deepEqual(saved.engines, { edge: true, clone: false, chatterbox: true });
  assert.deepEqual(status.chatterbox.voices.map(x => x.id), ['original:builtin', 'turbo:builtin']);
});

test('giọng Chatterbox: đọc bằng mô hình đã chọn, truyền độ cảm xúc, giọng từ file mẫu, nhớ giọng đã đọc theo độ cảm xúc', { skip: !(hasFfmpeg && hasNumpy) && 'cần ffmpeg + python3 + numpy' }, async t => {
  const dir = await temp(t);
  const libs = path.join(dir, 'cblibs');
  await fs.mkdir(path.join(libs, 'chatterbox'), { recursive: true });
  await fs.mkdir(path.join(libs, 'torch'), { recursive: true });
  await fs.writeFile(path.join(libs, 'torch', '__init__.py'), `
class _C:
    @staticmethod
    def is_available():
        return False
cuda = _C()
class backends:
    mps = _C()
`);
  await fs.writeFile(path.join(libs, 'soundfile.py'), `
import wave, numpy as np
def write(path, data, rate, subtype=None):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((np.clip(data, -1, 1) * 32767).astype('<i2').tobytes())
`);
  const model = `
import os, numpy as np
class _W:
    def __init__(self, a): self.a = a
    def squeeze(self, i): return self
    def cpu(self): return self
    def numpy(self): return self.a
class _M:
    sr = 24000
    def __init__(self, kind): self.kind, self.ref = kind, ''
    def prepare_conditionals(self, ref, exaggeration=0.5, **kw): self.ref = os.path.basename(ref)
    def generate(self, text, exaggeration=None, cfg_weight=None, **kw):
        if os.environ.get('FAKE_CALLS'):
            open(os.environ['FAKE_CALLS'], 'a', encoding='utf-8').write('%s|%s|%s|%s|%s\\n' % (self.kind, exaggeration, cfg_weight, self.ref, text))
        return _W(np.full(int(self.sr * 0.03 * len(text)), 0.1, dtype=np.float32))
`;
  await fs.writeFile(path.join(libs, 'chatterbox', '__init__.py'), '');
  await fs.writeFile(path.join(libs, 'chatterbox', 'tts.py'), model + `
class ChatterboxTTS(_M):
    @classmethod
    def from_pretrained(cls, device): return cls('original-' + device)
`);
  await fs.writeFile(path.join(libs, 'chatterbox', 'tts_turbo.py'), model + `
class ChatterboxTurboTTS(_M):
    @classmethod
    def from_local(cls, path, device): return cls('turbo-' + device)
`);
  await fs.writeFile(path.join(libs, 'huggingface_hub.py'), `def snapshot_download(repo_id, allow_patterns=None, **kw):\n    assert 's3gen.safetensors' not in allow_patterns\n    return '/tmp/fake-' + repo_id.replace('/', '-')\n`);
  const svc = await readyService(dir, libs);
  await fs.writeFile(path.join(dir, 'voice-ready.json'), JSON.stringify({ engines: { edge: true, clone: true, chatterbox: true } }));
  await svc.load();
  const calls = path.join(dir, 'calls.txt');
  process.env.FAKE_CALLS = calls;
  t.after(() => { delete process.env.FAKE_CALLS; });
  const log = async () => (await fs.readFile(calls, 'utf8').catch(() => '')).split('\n').filter(Boolean);
  const progress = [];
  const out = await svc.synth({ engine: 'chatterbox', voice: 'original:builtin', exaggeration: 0.9, items: [{ id: '1', text: 'We held the ridge road that morning.' }, { id: '2', text: '***' }], dir: path.join(dir, 'r1'), onProgress: m => progress.push(m) });
  assert.deepEqual(out.map(o => o.id), ['1']);
  assert.ok(out[0].seconds > 0.5);
  const l1 = await log();
  assert.match(l1[0], /^original-cpu\|0\.9\|0\.41\|\|We held/);
  assert.ok(progress.some(m => /CPU/.test(m)), progress.join(' | '));
  assert.ok(svc.status().chatterbox.speed > 0, 'đo tốc độ đọc trên máy');
  await svc.synth({ engine: 'chatterbox', voice: 'original:builtin', exaggeration: 0.9, items: [{ id: '1', text: 'We held the ridge road that morning.' }], dir: path.join(dir, 'r2') });
  assert.equal((await log()).length, l1.length, 'cùng giọng, cùng lời, cùng cảm xúc: dùng lại');
  await svc.synth({ engine: 'chatterbox', voice: 'original:builtin', exaggeration: 1.4, items: [{ id: '1', text: 'We held the ridge road that morning.' }], dir: path.join(dir, 'r3') });
  assert.equal((await log()).length, l1.length + 1, 'đổi độ cảm xúc thì đọc lại');
  const sample = path.join(dir, 'mau.wav');
  await command('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', 'sine=frequency=220:duration=6', '-y', sample], 60000);
  const added = await svc.addClone({ name: 'Giọng tôi', source: sample, consent: true });
  assert.ok(svc.status().chatterbox.voices.some(x => x.id === 'turbo:clone:' + added.key));
  await svc.synth({ engine: 'chatterbox', voice: 'turbo:clone:' + added.key, items: [{ id: '1', text: 'Then the first shell came over [sigh] the trees.' }], dir: path.join(dir, 'r4') });
  assert.match((await log()).at(-1), /^turbo-cpu\|None\|None\|Giong-toi\.wav\|.*\[sigh\]/);
  await assert.rejects(() => svc.synth({ engine: 'chatterbox', voice: 'en-US-GuyNeural', items: [{ id: '1', text: 'a' }], dir: path.join(dir, 'r5') }), /Chọn một giọng Chatterbox/);
});

test('danh mục giọng nam tiếng Anh: file mẫu có đủ, có ghi nguồn, hiện trong danh sách Chatterbox', async () => {
  const cat = path.join(__dirname, '..', 'assets', 'voices', 'catalog');
  const rows = JSON.parse(await fs.readFile(path.join(cat, 'catalog.json'), 'utf8'));
  assert.ok(rows.length >= 10);
  for (const r of rows) { assert.match(r.key, /^[a-z0-9-]+$/); assert.ok(r.name && r.desc); assert.ok((await fs.stat(path.join(cat, r.key + '.wav'))).size > 100000, r.key); }
  assert.match(await fs.readFile(path.join(cat, 'CREDITS.txt'), 'utf8'), /Apache/);
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'cat-'));
  await fs.writeFile(path.join(dir, 'voice-ready.json'), JSON.stringify({ engines: { edge: true, clone: false, chatterbox: true } }));
  const svc = v.createVoiceService({ dataDir: dir, catalogDir: cat, runner: { run: async () => ({ code: 0, stdout: '', stderr: '' }) } });
  const ids = ((await svc.load()).chatterbox.voices || []).map(x => x.id);
  assert.ok(ids.includes('original:cat:deep-narrator') && ids.includes('turbo:cat:deep-narrator'));
  const pkg = JSON.parse(await fs.readFile(path.join(__dirname, '..', 'package.json'), 'utf8'));
  assert.ok(JSON.stringify(pkg.build.extraResources).includes('life-assets/voices'));
});

// Card đồ họa giả: from_pretrained ghi lại mỗi lần nạp; CB_FAIL chọn kiểu hỏng cần thử.
async function cudaLibs(dir) {
  const libs = path.join(dir, 'gpulibs');
  for (const name of ['chatterbox', 'torch']) await fs.mkdir(path.join(libs, name), { recursive: true });
  await fs.writeFile(path.join(libs, 'torch', '__init__.py'), `
import os
class cuda:
    @staticmethod
    def is_available(): return True
    @staticmethod
    def mem_get_info(): return (int(os.environ['CB_FREE_GB']) << 30, 12 << 30)
    @staticmethod
    def memory_reserved(): return 3 << 30
`);
  await fs.writeFile(path.join(libs, 'soundfile.py'), `
import wave, numpy as np
def write(path, data, rate, subtype=None):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((np.clip(data, -1, 1) * 32767).astype('<i2').tobytes())
`);
  await fs.writeFile(path.join(libs, 'chatterbox', '__init__.py'), '');
  await fs.writeFile(path.join(libs, 'chatterbox', 'tts.py'), `
import os, time, numpy as np
def note(text):
    open(os.environ['FAKE_CALLS'], 'a', encoding='utf-8').write('%d|%s\\n' % (os.getpid(), text))
def first_time(name):
    try:
        os.close(os.open(os.environ['FAKE_CALLS'] + name, os.O_CREAT | os.O_EXCL)); return True
    except FileExistsError:
        return False
class _W:
    def __init__(self, a): self.a = a
    def squeeze(self, i): return self
    def cpu(self): return self
    def numpy(self): return self.a
class ChatterboxTTS:
    sr = 24000
    @classmethod
    def from_pretrained(cls, device):
        second = not first_time('.first')
        note('LOAD')
        if second and os.environ.get('CB_FAIL') == 'load': raise RuntimeError('CUDA out of memory')
        return cls()
    def generate(self, text, **kw):
        time.sleep(0.12)
        if os.environ.get('CB_FAIL') == 'speak' and 'number 14 ' in text and first_time('.oom'): raise RuntimeError('CUDA out of memory')
        note(text)
        return _W(np.full(2400, 0.1, dtype=np.float32))
`);
  return libs;
}

test('Chatterbox trên card đồ họa: còn chỗ thì 2 tiến trình chia nhau đọc, hỏng giữa chừng thì đọc nốt', { skip: !(hasFfmpeg && hasNumpy) && 'cần ffmpeg + python3 + numpy' }, async t => {
  const items = Array.from({ length: 30 }, (_, i) => ({ id: 'l' + i, text: `This is line number ${i} of the video.` }));
  const run = async ({ free = 8, fail = '', ram = 32, count = 30 }) => {
    const dir = await temp(t);
    const svc0 = await readyService(dir, await cudaLibs(dir));
    await fs.writeFile(path.join(dir, 'voice-ready.json'), JSON.stringify({ engines: { edge: true, clone: true, chatterbox: true } }));
    const svc = v.createVoiceService({ dataDir: dir, platform: 'linux', freeRam: () => ram * 1024 ** 3 });
    await svc.load();
    const calls = path.join(dir, 'calls.txt');
    Object.assign(process.env, { FAKE_CALLS: calls, CB_FREE_GB: String(free), CB_FAIL: fail });
    const progress = [];
    const out = await svc.synth({ engine: 'chatterbox', voice: 'original:builtin', items: items.slice(0, count), dir: path.join(dir, 'r'), onProgress: m => progress.push(m) });
    const rows = (await fs.readFile(calls, 'utf8')).split('\n').filter(Boolean).map(x => x.split('|'));
    const spoken = rows.filter(r => r[1] !== 'LOAD');
    assert.deepEqual(out.map(o => o.id), items.slice(0, count).map(i => i.id));
    assert.equal(spoken.length, count, 'mỗi câu đọc đúng một lần');
    assert.equal(new Set(spoken.map(r => r[1])).size, count);
    assert.deepEqual((await fs.readdir(path.join(dir, 'r'))).filter(f => f.endsWith('.claim')), []);
    return { loads: rows.length - spoken.length, readers: new Set(spoken.map(r => r[0])).size, progress };
  };
  t.after(() => { for (const k of ['FAKE_CALLS', 'CB_FREE_GB', 'CB_FAIL']) delete process.env[k]; });
  const two = await run({});
  assert.equal(two.loads, 2); assert.equal(two.readers, 2);
  assert.ok(two.progress.some(m => /2 câu cùng lúc/.test(m)), two.progress.join(' | '));
  for (const one of [await run({ free: 4 }), await run({ ram: 3 }), await run({ count: 8 })]) { assert.equal(one.loads, 1); assert.equal(one.readers, 1); }
  const noRoom = await run({ fail: 'load' });
  assert.equal(noRoom.loads, 2); assert.equal(noRoom.readers, 1);
  const crashed = await run({ fail: 'speak' });
  assert.ok(crashed.progress.some(m => /Đọc nốt \d+ cảnh/.test(m)), crashed.progress.join(' | '));
});
