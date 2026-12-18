// Mọi bản thu trong assets/sfx phải có ghi nguồn và giấy phép CC0 (tránh đưa âm thanh không rõ bản quyền vào video đăng YouTube).
const test = require('node:test'), assert = require('node:assert'), fs = require('fs'), path = require('path');
const dir = path.join(__dirname, '..', 'assets', 'sfx');
const list = JSON.parse(fs.readFileSync(path.join(dir, 'NGUON-VA-GIAY-PHEP.json'), 'utf8'));
test('mỗi file wav trong assets/sfx có mục nguồn + giấy phép CC0', () => {
  const have = new Map(list.map(e => [e.file, e]));
  const missing = [];
  for (const d of fs.readdirSync(dir, { withFileTypes: true }).filter(x => x.isDirectory()))
    for (const f of fs.readdirSync(path.join(dir, d.name)).filter(f => /\.wav$/i.test(f))) {
      const e = have.get(d.name + '/' + f);
      if (!e || !/CC0/i.test(e.license || '') || !/^https:\/\//.test(e.page || '')) missing.push(d.name + '/' + f);
    }
  assert.deepStrictEqual(missing, []);
});
test('có bản thu thật cho dây cung, vó ngựa, hò hét, rên', () => {
  for (const k of ['arrow', 'hoof', 'shout', 'grunt']) assert.ok(fs.readdirSync(path.join(dir, k)).some(f => /\.wav$/i.test(f)), k);
});
