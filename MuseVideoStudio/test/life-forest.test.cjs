const test = require('node:test');
const assert = require('node:assert/strict');
const Drawing = require('../src/life-drawing-brief.cjs');
const plan = require('../src/life-plan.js');
const { checkNativeScene } = require('../src/life-native-validate.js');

// Tả rừng rậm Việt Nam thì Muse phải bóc đủ tầng cây, bụi và dây leo; Live3D nhận vines trên rừng tán.
const config = plan.options({ topic: 'Trại Plei Me giữa rừng rậm Tây Nguyên', nativeStage: true, mode: 'story' });
const outline = { scenes: [{ title: 'Bìa rừng Plei Me', summary: 'Rừng rậm tán cao, tre nứa và dây leo bao quanh trại.', place: 'jungle', tod: 'day' }] };
const g = (id, growth, extra = {}) => ({ id, source: 'rừng rậm', detail: 'tầng rừng ' + growth, form: 'grove', visualRole: 'support', ground: { growth, ...extra } });
const full = [
  g('tan_cao', 'broadleaf', { growthRangeM: [14, 20], vines: 50 }), g('tang_giua', 'broadleaf', { growthRangeM: [6, 12] }),
  g('bui', 'shrub'), { ...g('tre', 'bamboo'), source: 'tre' }, { ...g('nua', 'nua'), source: 'nứa' },
];
const brief = (features) => ({ briefs: [{ n: 1, notes: 'Rừng bao ba phía, trại ở giữa.', features }] });

test('rừng rậm có đủ hai tầng tán, bụi và dây leo thì được nhận', () => {
  const out = Drawing.check(brief(full), config, outline, [1]);
  assert.equal([...out.values()][0].features.find(f => f.id === 'tan_cao').ground.vines, 50);
});

test('rừng rậm chỉ có một tầng tán hoặc thiếu dây leo thì bị trả lại', () => {
  assert.throws(() => Drawing.check(brief(full.filter(f => f.id !== 'tang_giua')), config, outline, [1]), /rừng nhiều tầng/);
  const noVines = full.map(f => f.id === 'tan_cao' ? { ...f, ground: { growth: 'broadleaf', growthRangeM: [14, 20] } } : f);
  assert.throws(() => Drawing.check(brief(noVines), config, outline, [1]), /dây leo/);
});

test('vines chỉ cho rừng tán, Live3D kiểm số sợi', () => {
  const bad = full.map(f => f.id === 'bui' ? { ...f, ground: { growth: 'shrub', vines: 10 } } : f);
  assert.throws(() => Drawing.check(brief(bad), config, outline, [1]));
  const st = (vines, growth = 'broadleaf') => ({ version: 1, seed: 3, terrain: { size: [60, 60], height: 0, relief: 0, mat: 'dat' },
    materials: { dat: { finish: 'ground', color: '#5b4a36' }, la: { finish: 'leaf', color: '#4c6a30' }, vo: { finish: 'wood', color: '#5a4630' } },
    objects: [{ id: 'rung', kind: 'grove', mat: 'la', trunk: 'vo', at: [0, 0, 10], area: [40, 10], height: [12, 18], count: 40, growth, vines }],
    light: { sky: '#8d969c', key: '#d9d4c8', fill: '#a8b4bd', sun: [-4, 8, 6], strength: 1.4 },
    cameras: [{ p: 0, eye: [0, 2, -10], target: [0, 4, 10], fov: 50 }], blocking: {} });
  assert.doesNotThrow(() => checkNativeScene(st(40), []));
  assert.throws(() => checkNativeScene(st(200), []), /vines/);
  assert.throws(() => checkNativeScene(st(10, 'shrub'), []), /vines/);
});
