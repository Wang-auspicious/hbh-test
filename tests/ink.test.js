const test = require('node:test');
const assert = require('node:assert/strict');

const ink = require('../web/screens/ink.js');

function validateInkMapping(state, pass) {
  assert.ok(Number.isInteger(pass), '遍数必须为整数');
  assert.ok(pass >= 1 && pass <= 12, '遍数必须在 1–12 之间');
  const t = (pass - 1) / 11;
  assert.equal(state.pass, pass, '输出遍数应与输入一致');
  assert.ok(Math.abs(state.t - t) < 1e-12, 't 应为 (n - 1) / 11');
  assert.ok(Math.abs(state.brightness - (1.50 + (0.76 - 1.50) * t)) < 1e-4,
    'brightness 应从 1.50 线性映射至 0.76');
  assert.ok(Math.abs(state.contrast - (0.78 + (1.42 - 0.78) * t)) < 1e-4,
    'contrast 应从 0.78 线性映射至 1.42');
  assert.ok(Math.abs(state.grayscale - (0.08 + (0.40 - 0.08) * t)) < 1e-4,
    'grayscale 应从 0.08 线性映射至 0.40');
  assert.ok(Math.abs(state.saturate - (1.00 + (0.50 - 1.00) * t)) < 1e-4,
    'saturate 应从 1.00 线性映射至 0.50');
  assert.equal(state.speckCount, pass >= 8 ? (pass - 7) * 5 : 0,
    '第 8 遍起微点数量应为 (n - 7) * 5，此前为 0');
  assert.equal((state.filter.match(/brightness\(/g) || []).length, 1, '四滤镜必须单次映射');
  assert.equal((state.filter.match(/contrast\(/g) || []).length, 1, '四滤镜必须单次映射');
  assert.equal((state.filter.match(/grayscale\(/g) || []).length, 1, '四滤镜必须单次映射');
  assert.equal((state.filter.match(/saturate\(/g) || []).length, 1, '四滤镜必须单次映射');
}

function createFakeContext() {
  const calls = {
    drawImage: [],
    filtersAtDraw: [],
    fillRect: [],
    arcs: [],
    fills: 0,
    restores: 0
  };
  const ctx = {
    filter: 'none',
    globalAlpha: 1,
    fillStyle: '#000000',
    canvas: { width: 180, height: 180 },
    clearRect() {},
    save() {},
    restore() { calls.restores += 1; },
    drawImage(image, x, y, width, height) {
      calls.drawImage.push({ image, x, y, width, height });
      calls.filtersAtDraw.push(ctx.filter);
    },
    createLinearGradient() {
      return { addColorStop() {} };
    },
    fillRect(x, y, width, height) {
      calls.fillRect.push({ x, y, width, height, alpha: ctx.globalAlpha });
    },
    beginPath() {},
    arc(x, y, radius, start, end) {
      calls.arcs.push({ x, y, radius, start, end });
    },
    fill() {
      calls.fills += 1;
    }
  };
  return { ctx, calls };
}

function fakeElement(attributes) {
  const classes = new Set();
  const attrs = Object.assign({}, attributes.attrs);
  return {
    dataset: Object.assign({}, attributes.dataset),
    tagName: attributes.tagName || 'BUTTON',
    textContent: attributes.textContent || '',
    classList: {
      add(name) { classes.add(name); },
      remove(name) { classes.delete(name); },
      toggle(name, force) {
        if (force) classes.add(name);
        else classes.delete(name);
        return classes.has(name);
      },
      contains(name) { return classes.has(name); }
    },
    setAttribute(name, value) { attrs[name] = String(value); },
    getAttribute(name) {
      return Object.prototype.hasOwnProperty.call(attrs, name) ? attrs[name] : null;
    },
    attrs
  };
}

test('inkMapping 四滤镜按遍数线性映射至 7、8、12 遍端点与中间值', () => {
  const first = ink.inkMapping(1);
  validateInkMapping(first, 1);
  assert.equal(first.t, 0);
  assert.equal(first.brightness, 1.5);
  assert.equal(first.contrast, 0.78);
  assert.equal(first.grayscale, 0.08);
  assert.equal(first.saturate, 1);
  assert.equal(first.speckCount, 0);
  assert.equal(first.copy, ink.PASS_COPY.first);
  assert.equal(first.filter, 'brightness(1.5) contrast(0.78) grayscale(0.08) saturate(1)');

  const last = ink.inkMapping(12);
  validateInkMapping(last, 12);
  assert.equal(last.t, 1);
  assert.equal(last.brightness, 0.76);
  assert.equal(last.contrast, 1.42);
  assert.equal(last.grayscale, 0.4);
  assert.equal(last.saturate, 0.5);
  assert.equal(last.speckCount, 25);
  assert.equal(last.copy, ink.PASS_COPY.fourth);
  assert.equal(last.filter, 'brightness(0.76) contrast(1.42) grayscale(0.4) saturate(0.5)');

  for (let pass = 2; pass <= 12; pass += 1) {
    const current = ink.inkMapping(pass);
    const previous = ink.inkMapping(pass - 1);
    validateInkMapping(current, pass);
    assert.ok(current.brightness < previous.brightness, '亮度应随遍数严格递减');
    assert.ok(current.contrast > previous.contrast, '对比应随遍数严格递增');
    assert.ok(current.grayscale > previous.grayscale, '灰阶应随遍数严格递增');
    assert.ok(current.saturate < previous.saturate, '饱和应随遍数严格递减');
  }
});

test('第七、八、十二遍微点数量为 0、5、25，文案按四段切换', () => {
  assert.equal(ink.speckCount(1), 0);
  assert.equal(ink.speckCount(6), 0);
  assert.equal(ink.speckCount(7), 0);
  assert.equal(ink.speckCount(8), 5);
  assert.equal(ink.speckCount(9), 10);
  assert.equal(ink.speckCount(12), 25);

  assert.equal(ink.passCopy(1), '第一至三遍：淡墨立骨，留白透气，山石初现轮廓。');
  assert.equal(ink.passCopy(3), '第一至三遍：淡墨立骨，留白透气，山石初现轮廓。');
  assert.equal(ink.passCopy(4), '第四至六遍：浓淡相破，层层积染，画面渐趋浑厚。');
  assert.equal(ink.passCopy(6), '第四至六遍：浓淡相破，层层积染，画面渐趋浑厚。');
  assert.equal(ink.passCopy(7), '第七至九遍：积墨加深，焦墨点醒，黑里透亮。');
  assert.equal(ink.passCopy(9), '第七至九遍：积墨加深，焦墨点醒，黑里透亮。');
  assert.equal(ink.passCopy(10), '第十至十二遍：宿墨苍涩，昏黑深厚，如行夜山。');
  assert.equal(ink.passCopy(12), '第十至十二遍：宿墨苍涩，昏黑深厚，如行夜山。');
  assert.equal(ink.clampPass(3), ink.DEFAULT_PASS);
});

test('paintInk 每次仅从原图单次 drawImage 并套用四滤镜', () => {
  const source = { naturalWidth: 180, naturalHeight: 180, width: 180, height: 180, src: 'brush_heibinhong_shanshui.jpg' };
  for (const pass of [1, 3, 6, 7, 8, 10, 12]) {
    const { ctx, calls } = createFakeContext();
    const state = ink.paintInk(ctx, source, pass);
    validateInkMapping(state, pass);
    assert.equal(state.drawn, true);
    assert.equal(state.filtered, true);
    assert.equal(calls.drawImage.length, 1, '单次映射只允许调用一次 drawImage');
    assert.equal(calls.drawImage[0].image, source, '必须直接取自原图');
    assert.equal(calls.drawImage[0].width, 180);
    assert.equal(calls.drawImage[0].height, 180);
    assert.equal(calls.filtersAtDraw[0], state.filter, 'drawImage 时必须应用四滤镜');
  }
});

test('paintInk 第 7/8/12 遍实际叠撒 0/5/25 颗微点且单次映射不重复', () => {
  const source = { naturalWidth: 180, naturalHeight: 180 };
  const expectations = [[7, 0], [8, 5], [12, 25]];
  for (const [pass, expected] of expectations) {
    const { ctx, calls } = createFakeContext();
    const state = ink.paintInk(ctx, source, pass);
    assert.equal(state.pass, pass);
    assert.equal(state.speckCount, expected);
    assert.equal(calls.drawImage.length, 1, '每遍只能从原图映射一次');
    assert.equal(calls.arcs.length, expected, `第 ${pass} 遍应叠撒 ${expected} 颗微点`);
    assert.equal(calls.fills, expected, `第 ${pass} 遍微点填充次数不符`);
    for (const arc of calls.arcs) {
      assert.ok(arc.x >= 0 && arc.x <= 180 && arc.y >= 0 && arc.y <= 180, '微点应落在局部画布内');
      assert.ok(arc.radius > 0, '微点半径应为正');
    }
  }
});

test('paintInk 支持描述对象、默认第三遍与未就绪底图降级', () => {
  const source = { width: 180, height: 180, naturalWidth: 180 };
  const first = createFakeContext();
  const state = ink.paintInk({
    ctx: first.ctx,
    image: source,
    pass: 8
  });
  assert.equal(state.pass, 8);
  assert.equal(first.calls.drawImage.length, 1);
  assert.equal(first.calls.arcs.length, 5);

  const second = createFakeContext();
  const fallback = ink.paintInk(second.ctx, { naturalWidth: 0, complete: false }, 3);
  assert.equal(fallback.pass, 3);
  assert.equal(fallback.drawn, false);
  assert.equal(second.calls.drawImage.length, 0);
  assert.ok(second.calls.fillRect.length >= 1, '无就绪原图时应绘制降级底色');
  assert.ok(second.calls.filtersAtDraw.length === 0);
});

test('highlightTone 联动中栏七墨、画上胶囊与详情文案', () => {
  const rowDan = fakeElement({ dataset: { ink: '淡' } });
  const rowNong = fakeElement({ dataset: { ink: '浓' } });
  const hotDan = fakeElement({ dataset: { ink: '淡' } });
  const hotJi = fakeElement({ dataset: { ink: '积' } });
  const cmpDan = fakeElement({ dataset: { tone: '淡墨' } });
  const cmpJi = fakeElement({ dataset: { tone: '积焦宿' } });
  const detail = fakeElement({ textContent: '点选墨法，联动右画标位' });
  const elements = [rowDan, rowNong, hotDan, hotJi, cmpDan, cmpJi];
  const root = {
    querySelectorAll() { return elements; },
    querySelector(selector) { return selector === '#ink-detail' ? detail : null; }
  };

  const dan = ink.highlightTone('淡', root);
  assert.equal(dan.ink, '淡');
  assert.equal(dan.compareTone, '淡墨');
  assert.equal(dan.whitePercent, 30);
  assert.equal(dan.blackPercent, 18);
  assert.equal(dan.detail, '淡 · 清而远，写远峰云烟');
  assert.equal(detail.textContent, '淡 · 清而远，写远峰云烟');
  assert.equal(dan.matched, 3);
  assert.equal(rowDan.classList.contains('on'), true);
  assert.equal(hotDan.classList.contains('on'), true);
  assert.equal(cmpDan.classList.contains('on'), true);
  assert.equal(rowNong.classList.contains('on'), false);
  assert.equal(hotJi.classList.contains('on'), false);
  assert.equal(rowDan.attrs['aria-pressed'], 'true');

  const ji = ink.highlightTone('积', root);
  assert.equal(ji.ink, '积');
  assert.equal(ji.compareTone, '积焦宿');
  assert.equal(ji.whitePercent, 3);
  assert.equal(ji.blackPercent, 35);
  assert.equal(detail.textContent, '积 · 层层叠加，黑里透亮');
  assert.equal(rowDan.classList.contains('on'), false);
  assert.equal(hotDan.classList.contains('on'), false);
  assert.equal(cmpDan.classList.contains('on'), false);
  assert.equal(hotJi.classList.contains('on'), true);
  assert.equal(cmpJi.classList.contains('on'), true);
  assert.equal(hotJi.attrs['aria-pressed'], 'true');
  assert.equal(rowDan.attrs['aria-pressed'], 'false');

  const cleared = ink.highlightTone(null, root);
  assert.equal(cleared.tone, null);
  assert.equal(cleared.matched, 0);
  assert.equal(detail.textContent, '点选墨法，联动右画标位');
  assert.equal(elements.every((element) => !element.classList.contains('on')), true);
});

test('反例：篡改输出违反单次映射/微点不变量时独立校验器必须抛出 AssertionError', () => {
  const valid = ink.inkMapping(8);
  validateInkMapping(valid, 8);

  const wrongSpecks = Object.assign({}, valid, { speckCount: 0 });
  assert.throws(
    () => validateInkMapping(wrongSpecks, 8),
    (error) => error && error.name === 'AssertionError'
  );

  const wrongBrightness = Object.assign({}, ink.inkMapping(12), { brightness: 1.2 });
  assert.throws(
    () => validateInkMapping(wrongBrightness, 12),
    (error) => error && error.name === 'AssertionError'
  );

  const duplicateFilter = Object.assign({}, ink.inkMapping(12), {
    filter: 'brightness(0.76) brightness(0.76) contrast(1.42) grayscale(0.4) saturate(0.5)'
  });
  assert.throws(
    () => validateInkMapping(duplicateFilter, 12),
    (error) => error && error.name === 'AssertionError'
  );
});
