(function (global) {
  'use strict';

  var PASS_MIN = 1;
  var PASS_MAX = 12;
  var DEFAULT_PASS = 3;

  var FILTER_START = Object.freeze({
    brightness: 1.50,
    contrast: 0.78,
    grayscale: 0.08,
    saturate: 1.00
  });
  var FILTER_END = Object.freeze({
    brightness: 0.76,
    contrast: 1.42,
    grayscale: 0.40,
    saturate: 0.50
  });

  var PASS_COPY = Object.freeze({
    first: '第一至三遍：淡墨立骨，留白透气，山石初现轮廓。',
    second: '第四至六遍：浓淡相破，层层积染，画面渐趋浑厚。',
    third: '第七至九遍：积墨加深，焦墨点醒，黑里透亮。',
    fourth: '第十至十二遍：宿墨苍涩，昏黑深厚，如行夜山。'
  });

  var INK_ORDER = Object.freeze(['浓', '淡', '破', '泼', '积', '焦', '宿']);
  var INK_DEFS = Object.freeze({
    '浓': '黑而厚，主山体阴凹',
    '淡': '清而远，写远峰云烟',
    '破': '浓淡相破，明暗渗化',
    '泼': '淋漓恣肆，坡脚湿润',
    '积': '层层叠加，黑里透亮',
    '焦': '干笔点睛，苍劲有力',
    '宿': '宿墨苍涩，前景古拙'
  });
  var INK_LABELS = Object.freeze({
    '淡': '淡·远峰云烟',
    '破': '破·明暗渗化',
    '浓': '浓·山体阴凹',
    '泼': '泼·坡脚淋漓',
    '积': '积·主峰最深',
    '焦': '焦·干笔点睛',
    '宿': '宿·前景苍涩'
  });

  var TONE_COMPARE = Object.freeze([
    Object.freeze({ tone: '留白', ink: null, index: 0, white: 55, black: 12 }),
    Object.freeze({ tone: '淡墨', ink: '淡', index: 1, white: 30, black: 18 }),
    Object.freeze({ tone: '浓墨', ink: '浓', index: 2, white: 12, black: 35 }),
    Object.freeze({ tone: '积焦宿', ink: '积', index: 3, white: 3, black: 35 })
  ]);

  var VERTICAL_ACCENTS = Object.freeze({
    first: '#D8CBAF',
    middle: '#5A4F40',
    last: '#15120E'
  });

  function clampPass(value) {
    var number = Number(value);
    if (!Number.isFinite(number)) number = DEFAULT_PASS;
    number = Math.round(number);
    if (number < PASS_MIN) number = PASS_MIN;
    if (number > PASS_MAX) number = PASS_MAX;
    return number;
  }

  function round4(value) {
    return Number(value.toFixed(4));
  }

  function passCopy(pass) {
    var n = clampPass(pass);
    if (n <= 3) return PASS_COPY.first;
    if (n <= 6) return PASS_COPY.second;
    if (n <= 9) return PASS_COPY.third;
    return PASS_COPY.fourth;
  }

  function speckCount(pass) {
    var n = clampPass(pass);
    return n >= 8 ? (n - 7) * 5 : 0;
  }

  function inkMapping(pass) {
    var n = clampPass(pass);
    var t = (n - PASS_MIN) / (PASS_MAX - PASS_MIN);
    var brightness = round4(FILTER_START.brightness + (FILTER_END.brightness - FILTER_START.brightness) * t);
    var contrast = round4(FILTER_START.contrast + (FILTER_END.contrast - FILTER_START.contrast) * t);
    var grayscale = round4(FILTER_START.grayscale + (FILTER_END.grayscale - FILTER_START.grayscale) * t);
    var saturate = round4(FILTER_START.saturate + (FILTER_END.saturate - FILTER_START.saturate) * t);
    var filter = 'brightness(' + brightness + ') contrast(' + contrast +
      ') grayscale(' + grayscale + ') saturate(' + saturate + ')';
    return {
      pass: n,
      t: t,
      brightness: brightness,
      contrast: contrast,
      grayscale: grayscale,
      saturate: saturate,
      filter: filter,
      speckCount: speckCount(n),
      copy: passCopy(n)
    };
  }

  function isCanvasLike(value) {
    return !!value && typeof value.getContext === 'function';
  }

  function isContextLike(value) {
    return !!value && typeof value === 'object' &&
      typeof value.drawImage === 'function' && typeof value.save === 'function';
  }

  function isImageLike(value) {
    if (!value || typeof value !== 'object' || isCanvasLike(value) || isContextLike(value)) {
      return false;
    }
    if ('naturalWidth' in value || 'complete' in value) return true;
    return typeof value.width === 'number' && typeof value.height === 'number';
  }

  function imageReady(image) {
    if (!image) return false;
    if ('naturalWidth' in image) return Number(image.naturalWidth) > 0;
    if ('complete' in image && image.complete === false) return false;
    return Number(image.width) > 0;
  }

  function mergeOptions(base, extra) {
    var result = {};
    var key;
    if (base && typeof base === 'object') {
      for (key in base) {
        if (Object.prototype.hasOwnProperty.call(base, key)) result[key] = base[key];
      }
    }
    if (extra && typeof extra === 'object') {
      for (key in extra) {
        if (Object.prototype.hasOwnProperty.call(extra, key)) result[key] = extra[key];
      }
    }
    return result;
  }

  function parsePaintArgs(target, arg2, arg3, arg4) {
    var opts = {};
    var ctx = null;
    var canvas = null;
    var image = null;
    var pass;

    if (target && typeof target === 'object' && !isContextLike(target) &&
        !isCanvasLike(target) && !isImageLike(target)) {
      opts = mergeOptions(target, null);
      canvas = opts.canvas || opts.element || null;
      ctx = opts.ctx || opts.context || null;
      if (!ctx && canvas && isCanvasLike(canvas)) ctx = canvas.getContext('2d');
      image = opts.image || opts.img || opts.source || null;
      if (opts.pass !== undefined) pass = opts.pass;
      else if (opts.passes !== undefined) pass = opts.passes;
      else pass = opts.n;
      return { opts: opts, ctx: ctx, canvas: canvas, image: image, pass: pass };
    }

    if (isImageLike(target) && (isContextLike(arg2) || isCanvasLike(arg2))) {
      image = target;
      target = arg2;
      arg2 = arg3;
      arg3 = arg4;
    }

    if (isCanvasLike(target)) {
      canvas = target;
      ctx = typeof target.getContext === 'function' ? target.getContext('2d') : null;
    } else if (isContextLike(target)) {
      ctx = target;
      canvas = target.canvas || null;
    }

    if (arg2 && typeof arg2 === 'object' && !isImageLike(arg2) &&
        !isContextLike(arg2) && !isCanvasLike(arg2)) {
      opts = mergeOptions(arg2, arg4);
      image = opts.image || opts.img || opts.source || null;
      if (opts.pass !== undefined) pass = opts.pass;
      else if (typeof arg3 === 'number' || typeof arg3 === 'string') pass = arg3;
      else pass = opts.passes;
    } else if (typeof arg2 === 'number' ||
               (typeof arg2 === 'string' && arg2.trim() !== '' && !Number.isNaN(Number(arg2)))) {
      pass = arg2;
      if (arg3 && typeof arg3 === 'object') opts = mergeOptions(arg3, arg4);
      image = opts.image || opts.img || opts.source || null;
    } else {
      image = arg2 || null;
      if (typeof arg3 === 'number' || typeof arg3 === 'string') {
        pass = arg3;
        if (arg4 && typeof arg4 === 'object') opts = mergeOptions(opts, arg4);
      } else if (arg3 && typeof arg3 === 'object') {
        opts = mergeOptions(arg3, arg4);
        pass = opts.pass;
      } else if (arg4 && typeof arg4 === 'object') {
        opts = mergeOptions(opts, arg4);
        pass = opts.pass;
      }
      if (!image) image = opts.image || opts.img || opts.source || null;
    }

    return { opts: opts, ctx: ctx, canvas: canvas, image: image, pass: pass };
  }

  function pngRng(seedValue) {
    var seed = (seedValue % 2147483647);
    if (seed <= 0) seed += 2147483646;
    return function () {
      seed = (seed * 16807) % 2147483647;
      return seed / 2147483647;
    };
  }

  function syncPassDom(state, opts) {
    if (opts.updateDom === false) return;
    var doc = opts.document || (typeof document !== 'undefined' ? document : null);
    if (!doc || typeof doc.getElementById !== 'function') return;
    var num = opts.passNum || doc.getElementById('pass-num');
    if (num) num.textContent = String(state.pass);
    var label = opts.passLabel || doc.getElementById('pass-label');
    if (label) label.textContent = String(state.pass);
    var copy = opts.passCopy || doc.getElementById('pass-copy');
    if (copy) copy.textContent = state.copy;
    var slider = opts.slider || doc.getElementById('pass-slider');
    if (slider && typeof slider.setAttribute === 'function') {
      slider.setAttribute('aria-valuenow', String(state.pass));
    }
  }

  function paintInk(target, arg2, arg3, arg4) {
    var parsed = parsePaintArgs(target, arg2, arg3, arg4);
    var opts = parsed.opts;
    var ctx = parsed.ctx;
    var canvas = parsed.canvas;
    var image = parsed.image;
    var pass = clampPass(parsed.pass === undefined ? DEFAULT_PASS : parsed.pass);
    var mapping = inkMapping(pass);
    var result = {
      pass: mapping.pass,
      t: mapping.t,
      brightness: mapping.brightness,
      contrast: mapping.contrast,
      grayscale: mapping.grayscale,
      saturate: mapping.saturate,
      filter: mapping.filter,
      speckCount: mapping.speckCount,
      copy: mapping.copy,
      width: 0,
      height: 0,
      drawn: false,
      filtered: false
    };

    if (!ctx) {
      syncPassDom(result, opts);
      return result;
    }

    var width = Number(opts.width) || Number(opts.size) ||
      Number(ctx.canvas && ctx.canvas.width) || Number(canvas && canvas.width) || 180;
    var height = Number(opts.height) || Number(opts.size) ||
      Number(ctx.canvas && ctx.canvas.height) || Number(canvas && canvas.height) || 180;
    result.width = width;
    result.height = height;

    if (typeof ctx.clearRect === 'function') ctx.clearRect(0, 0, width, height);
    if (typeof ctx.save === 'function') ctx.save();
    ctx.filter = mapping.filter;
    ctx.globalAlpha = 1;

    if (imageReady(image)) {
      ctx.drawImage(image, 0, 0, width, height);
      result.drawn = true;
      result.filtered = true;
    } else if (typeof ctx.createLinearGradient === 'function') {
      var gradient = ctx.createLinearGradient(0, 0, width, height);
      gradient.addColorStop(0, VERTICAL_ACCENTS.first);
      gradient.addColorStop(0.55, VERTICAL_ACCENTS.middle);
      gradient.addColorStop(1, VERTICAL_ACCENTS.last);
      ctx.fillStyle = gradient;
      if (typeof ctx.fillRect === 'function') ctx.fillRect(0, 0, width, height);
    } else {
      ctx.fillStyle = VERTICAL_ACCENTS.middle;
      if (typeof ctx.fillRect === 'function') ctx.fillRect(0, 0, width, height);
    }

    if (typeof ctx.restore === 'function') ctx.restore();

    if (typeof ctx.save === 'function') ctx.save();
    ctx.globalAlpha = 0.10 + 0.62 * mapping.t;
    ctx.fillStyle = VERTICAL_ACCENTS.last;
    if (typeof ctx.fillRect === 'function') ctx.fillRect(0, 0, width, height);
    if (typeof ctx.restore === 'function') ctx.restore();

    var specks = mapping.speckCount;
    if (specks > 0) {
      var rng = typeof opts.rng === 'function' ? opts.rng : pngRng(12345 + pass * 97);
      var speckColor = opts.speckColor || VERTICAL_ACCENTS.last;
      for (var index = 0; index < specks; index += 1) {
        var x = rng() * width;
        var y = rng() * height;
        var radius = 1.2 + rng() * 1.5;
        ctx.fillStyle = speckColor;
        if (typeof ctx.beginPath === 'function' && typeof ctx.arc === 'function' &&
            typeof ctx.fill === 'function') {
          ctx.beginPath();
          ctx.arc(x, y, radius, 0, Math.PI * 2);
          ctx.fill();
        } else if (typeof ctx.fillRect === 'function') {
          ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2);
        }
      }
    }

    syncPassDom(result, opts);
    if (typeof opts.onUpdate === 'function') opts.onUpdate(result);
    return result;
  }

  function normalizeTone(tone) {
    if (tone === null || tone === undefined) return null;
    var value = String(tone).trim();
    return value ? value : null;
  }

  function compareForTone(tone) {
    if (!tone) return null;
    var index;
    for (index = 0; index < TONE_COMPARE.length; index += 1) {
      var row = TONE_COMPARE[index];
      if (row.tone === tone || (row.ink && row.ink === tone)) return row;
    }
    if (tone === '焦' || tone === '宿') return TONE_COMPARE[3];
    return null;
  }

  function canonicalInkTone(tone) {
    if (!tone) return null;
    if (Object.prototype.hasOwnProperty.call(INK_DEFS, tone)) return tone;
    var compare = compareForTone(tone);
    if (compare && compare.ink) return compare.ink;
    if (tone === '焦' || tone === '宿') return tone;
    return null;
  }

  function dataValue(element, name) {
    if (!element) return '';
    if (element.dataset && element.dataset[name] !== undefined) {
      return String(element.dataset[name]);
    }
    if (typeof element.getAttribute === 'function') {
      var value = element.getAttribute('data-' + name);
      return value === null || value === undefined ? '' : String(value);
    }
    return '';
  }

  function toggleClass(element, name, on) {
    if (!element) return;
    if (element.classList && typeof element.classList.toggle === 'function') {
      element.classList.toggle(name, !!on);
    } else if (element.classList && typeof element.classList.add === 'function') {
      if (on) element.classList.add(name);
      else element.classList.remove(name);
    }
  }

  function collectElements(opts) {
    var elements = [];
    var root = opts.root || opts.document ||
      (typeof document !== 'undefined' ? document : null);
    if (opts.elements && typeof opts.elements.length === 'number') {
      for (var index = 0; index < opts.elements.length; index += 1) {
        elements.push(opts.elements[index]);
      }
    }
    if (opts.white && typeof opts.white.length === 'number') {
      for (var wi = 0; wi < opts.white.length; wi += 1) elements.push(opts.white[wi]);
    }
    if (opts.black && typeof opts.black.length === 'number') {
      for (var bi = 0; bi < opts.black.length; bi += 1) elements.push(opts.black[bi]);
    }
    if (root && typeof root.querySelectorAll === 'function') {
      var found = root.querySelectorAll('[data-ink],[data-tone],.ink-row,.hot');
      if (found) {
        for (var fi = 0; fi < found.length; fi += 1) elements.push(found[fi]);
      }
    }
    return elements;
  }

  function highlightTone(tone, rootOrOptions, maybeOptions) {
    var opts = {};
    if (rootOrOptions && typeof rootOrOptions.querySelectorAll === 'function') {
      opts = mergeOptions(maybeOptions, { root: rootOrOptions });
    } else if (rootOrOptions && typeof rootOrOptions === 'object') {
      opts = mergeOptions(rootOrOptions, maybeOptions);
    } else if (maybeOptions && typeof maybeOptions === 'object') {
      opts = mergeOptions(maybeOptions, null);
    }

    var raw = normalizeTone(tone);
    var ink = canonicalInkTone(raw);
    var compare = compareForTone(raw);
    var definition = ink ? INK_DEFS[ink] : '';
    var detail = '';
    if (raw) {
      if (ink) {
        detail = ink + ' · ' + definition;
      } else if (compare) {
        detail = compare.tone + ' · 白宾虹 ' + compare.white + '% vs 黑宾虹 ' + compare.black + '%';
      } else {
        detail = raw + ' · ' + definition;
      }
    }

    var elements = collectElements(opts);
    var activeElements = [];
    var index;
    for (index = 0; index < elements.length; index += 1) {
      var element = elements[index];
      var elementInk = dataValue(element, 'ink');
      var elementTone = dataValue(element, 'tone');
      var match = false;
      if (raw) {
        if (elementInk) {
          match = ink !== null && (elementInk === ink ||
            (compare && compare.tone === '积焦宿' &&
              (elementInk === '积' || elementInk === '焦' || elementInk === '宿') &&
              (raw === '积焦宿' || raw === '积' || raw === '焦' || raw === '宿'))) ||
            elementInk === raw;
          if (compare && compare.ink && elementInk === compare.ink) match = true;
          if (elementInk === '淡' && (raw === '淡' || raw === '淡墨')) match = true;
          if (elementInk === '浓' && (raw === '浓' || raw === '浓墨')) match = true;
        }
        if (elementTone) {
          match = match || elementTone === raw ||
            (compare && elementTone === compare.tone);
        }
      }
      toggleClass(element, 'on', match);
      if (typeof element.setAttribute === 'function') {
        if (element.tagName && String(element.tagName).toUpperCase() === 'BUTTON') {
          element.setAttribute('aria-pressed', match ? 'true' : 'false');
        }
      }
      if (match) activeElements.push(element);
    }

    var detailElement = opts.detail || null;
    if (!detailElement && (opts.root || opts.document) &&
        typeof (opts.root || opts.document).querySelector === 'function') {
      detailElement = (opts.root || opts.document).querySelector('#ink-detail');
    } else if (!detailElement && typeof document !== 'undefined' &&
               typeof document.querySelector === 'function') {
      detailElement = document.querySelector('#ink-detail');
    }
    if (detailElement) {
      detailElement.textContent = raw ? detail : '点选墨法，联动右画标位';
    }

    var result = {
      tone: raw,
      active: raw,
      ink: ink,
      label: ink ? INK_LABELS[ink] : '',
      definition: definition,
      detail: detail,
      compareTone: compare ? compare.tone : null,
      whitePercent: compare ? compare.white : null,
      blackPercent: compare ? compare.black : null,
      matched: activeElements.length,
      elements: activeElements
    };
    if (typeof opts.onChange === 'function') opts.onChange(result);
    return result;
  }

  var api = {
    PASS_MIN: PASS_MIN,
    PASS_MAX: PASS_MAX,
    DEFAULT_PASS: DEFAULT_PASS,
    PASS_COPY: PASS_COPY,
    INK_ORDER: INK_ORDER,
    INK_DEFS: INK_DEFS,
    INK_LABELS: INK_LABELS,
    TONE_COMPARE: TONE_COMPARE,
    clampPass: clampPass,
    passCopy: passCopy,
    speckCount: speckCount,
    inkMapping: inkMapping,
    paintInk: paintInk,
    highlightTone: highlightTone
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
  if (global) {
    global.HBHInk = global.HBHInk || api;
    global.paintInk = paintInk;
    global.highlightTone = highlightTone;
  }
})(typeof globalThis !== 'undefined' ? globalThis : this);
