/* Third-screen ThemeRiver layout: six-circle smoothed stack, ink dots, safe cards. */
(function (global) {
  "use strict";

  var START_YEAR = 1865;
  var END_YEAR = 1955;
  var YEAR_SPAN = END_YEAR - START_YEAR;
  var SMOOTH_KERNEL = Object.freeze([1, 3, 5, 3, 1]);
  var SMOOTH_PASSES = 2;
  var TEXTURE_SIZE = 7;
  var BAND_OPACITY = 0.95;
  var EDGE_COLOR = "rgba(255,255,255,.42)";
  var REPULSION_ROUNDS = 5;
  var VERTICAL_REPULSION = 1.6;
  var DOT_RADIUS_MIN = 2.6;
  var DOT_RADIUS_MAX = 6.2;
  var DOT_RADIUS_BASE = 2.7;
  var DOT_RADIUS_SCALE = 0.27;
  var CARD_WIDTH = 140;
  var CARD_HEIGHT = 76;
  var CARD_COUNT = 12;

  var DEFAULT_LAYERS = Object.freeze([
    "书画同道", "金石考古", "诗文师友",
    "出版传媒", "教育弟子", "政商护持"
  ]);

  var RIVER_COLORS = Object.freeze({
    "书画同道": "#B06A3A",
    "金石考古": "#3F5E6E",
    "诗文师友": "#9C4B43",
    "出版传媒": "#5E7E61",
    "教育弟子": "#45748A",
    "政商护持": "#A0823F"
  });
  var COLOR_FALLBACK = Object.freeze([
    "#B06A3A", "#3F5E6E", "#9C4B43", "#5E7E61", "#45748A", "#A0823F"
  ]);

  var RIVER_TONES = Object.freeze({
    "书画同道": "书画往还，笔墨因缘",
    "金石考古": "金石同好，古印相证",
    "诗文师友": "诗文唱和，旧雨情深",
    "出版传媒": "编刊传艺，笔墨因缘",
    "教育弟子": "薪传画学，后生可畏",
    "政商护持": "护持艺事，往来有信"
  });

  var RIVER_NOTES = Object.freeze({
    "王一亭": "海上雅集赠画，沪上艺坛相扶",
    "傅雷": "主持八秩画展，编《观画答客问》",
    "徐悲鸿": "晚岁书札论画，北平往还论艺",
    "张大千": "大风堂题赠往还，海上谈艺",
    "张善孖": "大风堂长兄，沪上同游往还",
    "许承尧": "徽州金石诗文，数十载相交",
    "齐白石": "北平画坛唱和，题画相契",
    "黄节": "诗文唱和，旧雨相酬",
    "柳亚子": "南社诗文因缘，沪上往还",
    "潘天寿": "师友论画，浙沪传薪",
    "蔡守": "金石古印相证，岭南往还",
    "李可染": "晚岁弟子问学，画学薪传",
    "黄居素": "通信往还廿二通，政商护持艺事",
    "陈柱": "出版传媒引荐，通信廿载不辍",
    "陈中凡": "教育弟子通信，晚岁问学不断"
  });

  var RIVER_FEATURED = Object.freeze([
    "徐悲鸿", "傅雷", "齐白石", "黄节", "许承尧", "柳亚子",
    "潘天寿", "王一亭", "蔡守", "张大千", "张善孖", "李可染"
  ]);

  var COLORS = Object.freeze({
    ink: "#221B12",
    inkDeep: "#15120E",
    paper: "#F4F1EA",
    red: "#9A3B25",
    redBright: "#A92B22",
    inkMuted: "#5A4F40"
  });

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function compareText(left, right) {
    var a = String(left == null ? "" : left);
    var b = String(right == null ? "" : right);
    return a < b ? -1 : a > b ? 1 : 0;
  }

  function assertionFail(message) {
    if (typeof require === "function") {
      try {
        var nodeAssert = require("node:assert");
        throw new nodeAssert.AssertionError({ message: message });
      } catch (error) {
        if (error && error.name === "AssertionError") throw error;
      }
    }
    var failure = new Error(message);
    failure.name = "AssertionError";
    failure.code = "ERR_ASSERTION";
    throw failure;
  }

  function invariant(condition, message) {
    if (!condition) assertionFail(message);
  }

  function clamp(value, low, high) {
    return Math.max(low, Math.min(high, value));
  }

  function riverColor(name) {
    if (RIVER_COLORS[name]) return RIVER_COLORS[name];
    var index = DEFAULT_LAYERS.indexOf(name);
    return COLOR_FALLBACK[(index < 0 ? 0 : index) % COLOR_FALLBACK.length];
  }

  function riverHash(text) {
    var h = 0;
    var s = String(text == null ? "" : text);
    for (var i = 0; i < s.length; i += 1) {
      h = (h * 31 + s.charCodeAt(i)) % 1000003;
    }
    return Math.abs(h);
  }

  function riverSmooth(values, passes) {
    var source = Array.isArray(values) ? values.map(Number) : [];
    var a = source.map(function (v) { return Number.isFinite(v) ? v : 0; });
    var count = passes == null ? SMOOTH_PASSES : passes;
    for (var pass = 0; pass < count; pass += 1) {
      var b = a.slice();
      for (var i = 0; i < a.length; i += 1) {
        var sum = 0;
        var weight = 0;
        for (var j = -2; j <= 2; j += 1) {
          var idx = Math.min(a.length - 1, Math.max(0, i + j));
          var k = SMOOTH_KERNEL[j + 2];
          sum += a[idx] * k;
          weight += k;
        }
        b[i] = weight ? sum / weight : 0;
      }
      a = b;
    }
    return a;
  }

  function riverPatternInner(index) {
    var i = ((Number(index) || 0) % 6 + 6) % 6;
    var light = "rgba(244,241,234,.34)";
    var dark = "rgba(21,18,14,.24)";
    if (i === 0) {
      return '<path d="M0 7 L7 0" stroke="' + light + '" stroke-width=".8" fill="none"/>';
    }
    if (i === 1) {
      return '<path d="M0 0 L7 7 M0 7 L7 0" stroke="' + light + '" stroke-width=".7" fill="none"/>';
    }
    if (i === 2) {
      return '<circle cx="2" cy="2" r=".9" fill="' + dark + '"/>' +
        '<circle cx="5.5" cy="5" r=".7" fill="' + light + '"/>';
    }
    if (i === 3) {
      return '<path d="M0 2 L7 2 M0 5 L7 5" stroke="' + dark + '" stroke-width=".6"/>';
    }
    if (i === 4) {
      return '<path d="M0 0 L7 7" stroke="' + light + '" stroke-width=".8"/>';
    }
    return '<path d="M0 3.5 L7 3.5 M3.5 0 L3.5 7" stroke="' + dark + '" stroke-width=".55"/>';
  }

  function normalizeRiver(input, options) {
    var opts = options || {};
    if (Array.isArray(input)) {
      var first = input[0];
      if (first && typeof first === "object" &&
          (Object.prototype.hasOwnProperty.call(first, "layers") ||
           (Object.prototype.hasOwnProperty.call(first, "year") &&
            !Object.prototype.hasOwnProperty.call(first, "person_id")))) {
        return {
          years: input,
          persons: Array.isArray(opts.persons) ? opts.persons : [],
          layerNames: (opts.layerNames || opts.layers || DEFAULT_LAYERS).slice()
        };
      }
      return {
        persons: input,
        years: Array.isArray(opts.years) ? opts.years : [],
        layerNames: (opts.layerNames || opts.layers || DEFAULT_LAYERS).slice()
      };
    }
    invariant(isObject(input), "river data must be an array or object");
    var persons = Array.isArray(input.persons) ? input.persons
      : (Array.isArray(input.profiles) ? input.profiles : []);
    var years = Array.isArray(input.years) ? input.years
      : (Array.isArray(opts.years) ? opts.years : []);
    var layers = input.layerNames || input.layers || opts.layerNames || opts.layers || DEFAULT_LAYERS;
    return {
      persons: persons,
      years: years,
      layerNames: Array.isArray(layers) && layers.length ? layers.slice() : DEFAULT_LAYERS.slice()
    };
  }

  function defaultYearRows(data, layerNames) {
    if (data.years && data.years.length) return data.years.slice();
    var rows = [];
    var byYear = {};
    for (var year = START_YEAR; year <= END_YEAR; year += 1) {
      byYear[year] = {};
      for (var i = 0; i < layerNames.length; i += 1) byYear[year][layerNames[i]] = 0;
    }
    (data.persons || []).forEach(function (person) {
      if (!person || !isObject(person.byYear)) return;
      var circle = person.primary_circle;
      if (!circle || !byYear[START_YEAR] ||
          !Object.prototype.hasOwnProperty.call(byYear[START_YEAR], circle)) return;
      Object.keys(person.byYear).forEach(function (key) {
        var numericYear = Number(key);
        var count = Number(person.byYear[key]) || 0;
        if (numericYear >= START_YEAR && numericYear <= END_YEAR) {
          byYear[numericYear][circle] += count;
        }
      });
    });
    for (var y = START_YEAR; y <= END_YEAR; y += 1) {
      var layers = {};
      var total = 0;
      for (var k = 0; k < layerNames.length; k += 1) {
        layers[layerNames[k]] = byYear[y][layerNames[k]] || 0;
        total += layers[layerNames[k]];
      }
      rows.push({ year: y, total: total, layers: layers });
    }
    return rows;
  }

  function stackGeometry(options) {
    var opts = options || {};
    var width = Math.max(320, Number(opts.width) || 1200);
    var height = Math.max(300, Number(opts.height) || 800);
    var narrow = width < 820;
    var left = opts.left != null ? Number(opts.left) : (narrow ? 128 : 112);
    var right = opts.right != null ? Number(opts.right) : (narrow ? width - 128 : width - 112);
    var top = opts.top != null ? Number(opts.top) : 158;
    var bottom = opts.bottom != null ? Number(opts.bottom) : height - 156;
    if (!(right > left)) right = left + Math.max(120, width - left - (narrow ? 128 : 112));
    if (!(bottom > top)) bottom = top + Math.max(120, height - top - 156);
    return {
      width: width,
      height: height,
      narrow: narrow,
      left: left,
      right: right,
      top: top,
      bottom: bottom
    };
  }

  function stackRiver(input, second, third) {
    var yearsArg = null;
    var optionsArg = null;
    if (Array.isArray(input) && input.length && isObject(input[0]) &&
        (Object.prototype.hasOwnProperty.call(input[0], "layers") ||
         (Object.prototype.hasOwnProperty.call(input[0], "year") &&
          !Object.prototype.hasOwnProperty.call(input[0], "person_id")))) {
      yearsArg = input;
      optionsArg = second || {};
    } else if (Array.isArray(input) && Array.isArray(second) && second.length &&
               isObject(second[0]) && Object.prototype.hasOwnProperty.call(second[0], "layers")) {
      optionsArg = third || {};
      optionsArg = Object.assign({}, optionsArg, { persons: input, years: second });
    } else {
      optionsArg = second || {};
    }
    var opts = optionsArg || {};
    var data = normalizeRiver(input, opts);
    if (yearsArg) data.years = yearsArg.slice();
    var names = data.layerNames.slice();
    var years = defaultYearRows(data, names);
    var geom = stackGeometry(opts);
    var width = geom.width;
    var height = geom.height;
    var left = geom.left;
    var right = geom.right;
    var top = geom.top;
    var bottom = geom.bottom;
    var avail = Math.max(120, bottom - top);
    var centerY = (top + bottom) / 2;
    var yearCount = years.length;
    var xAt = function (index) {
      if (yearCount <= 1) return (left + right) / 2;
      return left + (index / (yearCount - 1)) * (right - left);
    };
    var xs = [];
    for (var index = 0; index < yearCount; index += 1) xs.push(xAt(index));

    var totals = {};
    names.forEach(function (name) {
      var source = data.persons.filter(function (person) {
        return person && person.primary_circle === name;
      });
      if (source.length || data.persons.length) {
        totals[name] = source.reduce(function (sum, person) {
          return sum + (Number(person.total) || 0);
        }, 0);
      } else {
        totals[name] = years.reduce(function (sum, row) {
          return sum + Number((row.layers && row.layers[name]) || 0);
        }, 0);
      }
    });

    var sqrtVals = {};
    names.forEach(function (name) {
      sqrtVals[name] = riverSmooth(years.map(function (row) {
        return Math.sqrt(Math.max(0, Number((row.layers && row.layers[name]) || 0)));
      }));
    });

    var desc = names.slice().sort(function (a, b) {
      var diff = (totals[b] || 0) - (totals[a] || 0);
      if (diff) return diff;
      return names.indexOf(a) - names.indexOf(b);
    });
    var stackOrder = [];
    desc.forEach(function (name, idx) {
      if (idx === 0) stackOrder.push(name);
      else if (idx % 2 === 1) stackOrder.unshift(name);
      else stackOrder.push(name);
    });

    var maxStack = 1;
    for (var yi = 0; yi < yearCount; yi += 1) {
      var stackSum = 0;
      stackOrder.forEach(function (name) {
        stackSum += sqrtVals[name][yi] || 0;
      });
      if (stackSum > maxStack) maxStack = stackSum;
    }
    var unit = opts.unit != null ? Number(opts.unit)
      : Math.max(18, Math.min(32, (avail * 0.64) / maxStack));

    var bands = {};
    var bandList = [];
    names.forEach(function (name, idx) {
      var band = {
        name: name,
        color: riverColor(name),
        total: totals[name] || 0,
        opacity: BAND_OPACITY,
        textureSize: TEXTURE_SIZE,
        patternIndex: idx,
        patternId: "riverPat" + idx,
        pattern: riverPatternInner(idx),
        edgeColor: EDGE_COLOR,
        topAt: [],
        centerAt: [],
        hAt: [],
        maxH: 0,
        maxIdx: 0
      };
      bands[name] = band;
      bandList.push(band);
    });

    for (var yIdx = 0; yIdx < yearCount; yIdx += 1) {
      var heights = {};
      stackOrder.forEach(function (name) {
        heights[name] = Math.max(0, (sqrtVals[name][yIdx] || 0) * unit);
      });
      var total = stackOrder.reduce(function (sum, name) {
        return sum + heights[name];
      }, 0);
      var cursor = centerY - total / 2;
      stackOrder.forEach(function (name) {
        var band = bands[name];
        var h = heights[name];
        band.topAt[yIdx] = cursor;
        band.centerAt[yIdx] = cursor + h / 2;
        band.hAt[yIdx] = h;
        cursor += h;
        if (h > band.maxH) {
          band.maxH = h;
          band.maxIdx = yIdx;
        }
      });
    }

    return {
      width: width,
      height: height,
      narrow: geom.narrow,
      left: left,
      right: right,
      top: top,
      bottom: bottom,
      centerY: centerY,
      avail: avail,
      unit: unit,
      maxStack: maxStack,
      layerNames: names,
      names: names,
      years: years,
      yearCount: yearCount,
      xAt: xAt,
      xs: xs,
      totals: totals,
      sqrtVals: sqrtVals,
      desc: desc,
      stackOrder: stackOrder,
      order: stackOrder,
      bands: bands,
      bandList: bandList
    };
  }

  function bandPath(band, xs) {
    invariant(band && Array.isArray(band.topAt) && Array.isArray(band.hAt),
      "band path requires stacked band arrays");
    var count = band.topAt.length;
    if (!count) return "";
    var topD = "";
    var botD = "";
    for (var k = 0; k < count; k += 1) {
      var x = typeof xs === "function" ? xs(k) : (Array.isArray(xs) ? xs[k] : k);
      topD += (k ? "L" : "M") + Number(x).toFixed(1) + " " + band.topAt[k].toFixed(1) + " ";
    }
    for (var j = count - 1; j >= 0; j -= 1) {
      var bx = typeof xs === "function" ? xs(j) : (Array.isArray(xs) ? xs[j] : j);
      botD += "L" + Number(bx).toFixed(1) + " " + (band.topAt[j] + band.hAt[j]).toFixed(1) + " ";
    }
    return topD + botD + "Z";
  }

  function bandEdgePath(band, xs) {
    invariant(band && Array.isArray(band.topAt), "band edge path requires stacked band arrays");
    var out = "";
    for (var k = 0; k < band.topAt.length; k += 1) {
      var x = typeof xs === "function" ? xs(k) : (Array.isArray(xs) ? xs[k] : k);
      out += (k ? "L" : "M") + Number(x).toFixed(1) + " " + band.topAt[k].toFixed(1) + " ";
    }
    return out.trim();
  }

  function placeDots(input, stackArg, optionsArg) {
    var data;
    var stack;
    var opts = {};
    if (input && input.bands && stackArg && !stackArg.bands) {
      stack = input;
      data = stackArg;
      opts = optionsArg || {};
    } else if (input && input.bands && !stackArg) {
      stack = input;
      opts = optionsArg || {};
      data = opts.persons
        ? { persons: opts.persons, years: stack.years || [], layerNames: stack.layerNames || [] }
        : { persons: [], years: stack.years || [], layerNames: stack.layerNames || [] };
    } else {
      data = input;
      stack = stackArg;
      opts = optionsArg || {};
      if (!stack && opts.stack && opts.stack.bands) stack = opts.stack;
      if (!stack && opts.layout && opts.layout.bands) stack = opts.layout;
    }
    if (!stack || !stack.bands) {
      stack = stackRiver(data, opts);
    }
    var normalized = normalizeRiver(data, opts);
    var persons = normalized.persons.filter(function (person) {
      return person && (Number(person.total) || 0) > 0;
    });
    var years = stack.years && stack.years.length ? stack.years : defaultYearRows(normalized, stack.layerNames);
    var firstYear = Number(years[0] && years[0].year != null ? years[0].year : START_YEAR);
    var lastYear = Number(years[years.length - 1] && years[years.length - 1].year != null
      ? years[years.length - 1].year : END_YEAR);
    var yearSpan = Math.max(1, lastYear - firstYear);
    var left = Number(stack.left);
    var right = Number(stack.right);
    var top = Number(stack.top);
    var bottom = Number(stack.bottom);
    var centerY = Number(stack.centerY);
    var names = stack.layerNames || stack.names || DEFAULT_LAYERS.slice();
    var fallbackName = (stack.desc && stack.desc[0]) || names[0];
    var xForYear = function (year) {
      if (typeof stack.xAt === "function" && years.length) {
        var yearIdx = Math.max(0, Math.min(years.length - 1,
          Number(year) - firstYear));
        return stack.xAt(yearIdx);
      }
      return left + clamp((Number(year) - firstYear) / yearSpan, 0, 1) * (right - left);
    };
    var dots = [];
    persons.forEach(function (person) {
      var peakYear = Number(person.peakYear != null ? person.peakYear
        : (person.firstInteraction != null ? person.firstInteraction : firstYear));
      if (!Number.isFinite(peakYear)) peakYear = firstYear;
      var yearIdx = Math.max(0, Math.min(years.length - 1, peakYear - firstYear));
      var band = stack.bands[person.primary_circle] ||
        stack.bands[fallbackName] || stack.bands[names[0]];
      if (!band) return;
      var half = Math.max(3, (band.hAt[yearIdx] || 0) / 2);
      var hash = riverHash(person.person_id);
      var x = xForYear(peakYear);
      var baseY = band.centerAt[yearIdx] != null ? band.centerAt[yearIdx] : centerY;
      var y = baseY + (((hash % 100) / 100) - 0.5) * half * 0.72;
      var total = Number(person.total) || 0;
      var radius = clamp(
        DOT_RADIUS_BASE + (Math.sqrt(total) - 1) * DOT_RADIUS_SCALE,
        DOT_RADIUS_MIN,
        DOT_RADIUS_MAX
      );
      dots.push({
        p: person,
        person: person,
        person_id: person.person_id,
        standard_name: person.standard_name,
        primary_circle: person.primary_circle,
        peakYear: peakYear,
        total: total,
        x: x,
        y: y,
        r: radius,
        color: riverColor(person.primary_circle),
        bandName: person.primary_circle,
        circle: person.primary_circle,
        half: half,
        baseY: baseY
      });
    });

    for (var round = 0; round < REPULSION_ROUNDS; round += 1) {
      for (var i = 0; i < dots.length; i += 1) {
        for (var j = i + 1; j < dots.length; j += 1) {
          var a = dots[i];
          var b = dots[j];
          var dx = b.x - a.x;
          var dy = (b.y - a.y) * VERTICAL_REPULSION;
          var dist = Math.hypot(dx, dy) || 0.01;
          var min = a.r + b.r + 1.25;
          if (dist < min) {
            var push = (min - dist) * 0.5;
            var ux = dx / dist;
            var uy = dy / dist;
            b.x += ux * push * 0.25;
            b.y += uy * push * 0.55;
            a.x -= ux * push * 0.25;
            a.y -= uy * push * 0.55;
          }
        }
      }
      dots.forEach(function (dot) {
        dot.x = clamp(dot.x, left, right);
        var minY = dot.baseY - dot.half - 2;
        var maxY = dot.baseY + dot.half + 2;
        var lower = Math.min(minY, dot.baseY - 8);
        var upper = Math.max(maxY, dot.baseY + 8);
        dot.y = Math.max(lower, Math.min(upper, dot.y));
        dot.y = clamp(dot.y, top + 4, bottom - 4);
      });
    }
    return dots;
  }

  function riverFeatured(persons) {
    var list = Array.isArray(persons) ? persons : [];
    var picked = [];
    var used = {};
    RIVER_FEATURED.forEach(function (name) {
      var found = null;
      for (var i = 0; i < list.length; i += 1) {
        var person = list[i];
        if (person && (person.standard_name === name || person.person_id === name) &&
            !used[person.person_id]) {
          found = person;
          break;
        }
      }
      if (found) {
        picked.push(found);
        used[found.person_id] = true;
      }
    });
    list.slice().sort(function (a, b) {
      return (Number(b.total) || 0) - (Number(a.total) || 0) ||
        (Number(a.firstInteraction) || 0) - (Number(b.firstInteraction) || 0) ||
        compareText(a.person_id, b.person_id);
    }).forEach(function (person) {
      if (picked.length < CARD_COUNT && person && !used[person.person_id]) {
        picked.push(person);
        used[person.person_id] = true;
      }
    });
    return picked.slice(0, CARD_COUNT);
  }

  function rectsOverlap(a, b) {
    return a.x < b.x + b.width && b.x < a.x + a.width &&
      a.y < b.y + b.height && b.y < a.y + a.height;
  }

  function makeCardSlots(width, height, left, right, top, bottom) {
    var w = CARD_WIDTH;
    var h = CARD_HEIGHT;
    var slots = [];
    var ys = [top - 6, top + 142, top + 290, top + 438];
    ys.forEach(function (y) {
      slots.push({ x: 8, y: y, width: w, height: h });
      slots.push({ x: width - w - 8, y: y + 18, width: w, height: h });
    });
    slots.push({
      x: Math.min(width - w - 170, Math.max(388, width * 0.5 - 84)),
      y: 64, width: w, height: h
    });
    slots.push({
      x: Math.min(width - w - 18, Math.max(540, width * 0.5 + 76)),
      y: 64, width: w, height: h
    });
    slots.push({
      x: Math.max(170, width * 0.5 - 152),
      y: height - 236, width: w, height: h
    });
    slots.push({
      x: Math.min(width - w - 150, width * 0.5 + 8),
      y: height - 236, width: w, height: h
    });
    slots.forEach(function (slot) {
      slot.x = Math.max(8, Math.min(width - w - 8, slot.x));
      slot.y = Math.max(8, Math.min(height - h - 8, slot.y));
      slot.right = slot.x + w;
      slot.bottom = slot.y + h;
    });
    for (var i = 0; i < slots.length; i += 1) {
      for (var j = 0; j < i; j += 1) {
        if (!rectsOverlap(slots[i], slots[j])) continue;
        var shifted = Object.assign({}, slots[i]);
        shifted.x = Math.min(width - w - 8, slots[j].x + slots[j].width + 4);
        shifted.right = shifted.x + w;
        if (rectsOverlap(shifted, slots[j])) {
          shifted.x = Math.max(8, slots[j].x - w - 4);
          shifted.right = shifted.x + w;
        }
        if (!rectsOverlap(shifted, slots[j])) {
          slots[i] = shifted;
          slots[i].bottom = shifted.y + h;
        }
      }
    }
    return slots;
  }

  function assignSlots(firstArg, secondArg, thirdArg) {
    var persons;
    var dots;
    var opts = {};
    var firstIsDots = Array.isArray(firstArg) && firstArg.length &&
      firstArg[0] && typeof firstArg[0].x === "number" && typeof firstArg[0].y === "number";
    if (firstIsDots) {
      dots = firstArg;
      if (Array.isArray(secondArg)) {
        persons = secondArg;
        opts = thirdArg || {};
      } else if (secondArg && isObject(secondArg)) {
        opts = secondArg;
        persons = opts.persons || (opts.river && opts.river.persons) ||
          dots.map(function (d) { return d.p || d.person; }).filter(Boolean);
      } else {
        opts = thirdArg || {};
        persons = opts.persons || dots.map(function (d) { return d.p || d.person; }).filter(Boolean);
      }
    } else {
      persons = Array.isArray(firstArg) ? firstArg
        : (firstArg && Array.isArray(firstArg.persons) ? firstArg.persons : []);
      dots = Array.isArray(secondArg) ? secondArg
        : (secondArg && Array.isArray(secondArg.dots) ? secondArg.dots : []);
      opts = thirdArg || {};
      if (!thirdArg && secondArg && !Array.isArray(secondArg) && isObject(secondArg) &&
          secondArg.dots && Array.isArray(secondArg.dots)) {
        dots = secondArg.dots;
        opts = secondArg;
      }
    }
    var layout = opts.stack || opts.layout || (opts.bands ? opts : null);
    var geom = stackGeometry({
      width: opts.width != null ? opts.width : (layout && layout.width),
      height: opts.height != null ? opts.height : (layout && layout.height),
      left: opts.left != null ? opts.left : (layout && layout.left),
      right: opts.right != null ? opts.right : (layout && layout.right),
      top: opts.top != null ? opts.top : (layout && layout.top),
      bottom: opts.bottom != null ? opts.bottom : (layout && layout.bottom)
    });
    var slots = Array.isArray(opts.slots)
      ? opts.slots.map(function (slot) {
        return Object.assign({
          width: CARD_WIDTH, height: CARD_HEIGHT,
          right: slot.x + CARD_WIDTH, bottom: slot.y + CARD_HEIGHT
        }, slot);
      })
      : makeCardSlots(geom.width, geom.height, geom.left, geom.right, geom.top, geom.bottom);
    var featured = riverFeatured(persons);
    var used = {};
    var cards = [];

    featured.forEach(function (person) {
      var dot = null;
      for (var i = 0; i < dots.length; i += 1) {
        var item = dots[i];
        var pid = item && (item.person_id || (item.p && item.p.person_id));
        if (pid === person.person_id) {
          dot = item;
          break;
        }
      }
      var point = dot || { x: geom.width / 2, y: (geom.top + geom.bottom) / 2, r: 0 };
      var best = -1;
      var bestD = Infinity;
      slots.forEach(function (slot, j) {
        if (used[j]) return;
        var nx = Math.max(slot.x, Math.min(slot.x + CARD_WIDTH, point.x));
        var ny = Math.max(slot.y, Math.min(slot.y + CARD_HEIGHT, point.y));
        var dd = (nx - point.x) * (nx - point.x) + (ny - point.y) * (ny - point.y);
        if (dd < bestD) {
          bestD = dd;
          best = j;
        }
      });
      if (best < 0) return;
      used[best] = true;
      var slot = slots[best];
      var nx = dot ? Math.max(slot.x, Math.min(slot.x + CARD_WIDTH, dot.x)) : geom.width / 2;
      var ny = dot ? Math.max(slot.y, Math.min(slot.y + CARD_HEIGHT, dot.y)) : (geom.top + geom.bottom) / 2;
      var card = {
        person: person,
        p: person,
        person_id: person.person_id,
        standard_name: person.standard_name,
        primary_circle: person.primary_circle,
        dot: dot,
        slot: slot,
        slotIndex: best,
        x: slot.x,
        y: slot.y,
        left: slot.x,
        top: slot.y,
        right: slot.x + CARD_WIDTH,
        bottom: slot.y + CARD_HEIGHT,
        width: CARD_WIDTH,
        height: CARD_HEIGHT,
        distance: Math.sqrt(bestD),
        color: riverColor(person.primary_circle),
        tone: RIVER_NOTES[person.standard_name] ||
          RIVER_TONES[person.primary_circle] || "往还绵长，情谊如初",
        leader: {
          x1: nx,
          y1: ny,
          x2: dot ? dot.x : point.x,
          y2: dot ? dot.y : point.y
        },
        ring: {
          cx: dot ? dot.x : point.x,
          cy: dot ? dot.y : point.y,
          r: dot ? (dot.r + 3.6) : 0
        }
      };
      cards.push(card);
    });

    Object.defineProperty(cards, "slots", {
      value: slots, enumerable: false, configurable: true, writable: true
    });
    Object.defineProperty(cards, "featured", {
      value: featured, enumerable: false, configurable: true, writable: true
    });
    Object.defineProperty(cards, "usedSlots", {
      value: Object.keys(used).map(Number), enumerable: false, configurable: true, writable: true
    });
    return cards;
  }

  function buildRiverLayout(input, options) {
    var opts = options || {};
    var stack = opts.stack && opts.stack.bands ? opts.stack : stackRiver(input, opts);
    var dots = placeDots(input, stack, opts);
    var normalized = normalizeRiver(input, opts);
    var geom = {
      width: stack.width,
      height: stack.height,
      left: stack.left,
      right: stack.right,
      top: stack.top,
      bottom: stack.bottom
    };
    var cards = assignSlots(normalized.persons, dots, Object.assign({}, opts, geom, { stack: stack }));
    var layout = {
      stack: stack,
      bands: stack.bands,
      bandList: stack.bandList,
      layers: stack.layerNames,
      layerNames: stack.layerNames,
      years: stack.years,
      dots: dots,
      cards: cards,
      features: cards,
      width: stack.width,
      height: stack.height,
      left: stack.left,
      right: stack.right,
      top: stack.top,
      bottom: stack.bottom,
      centerY: stack.centerY,
      unit: stack.unit,
      stackOrder: stack.stackOrder,
      xAt: stack.xAt,
      xs: stack.xs,
      bandPath: bandPath,
      bandEdgePath: bandEdgePath
    };
    return layout;
  }

  function bandOpacity(circle, selectedCircle) {
    return selectedCircle && selectedCircle !== circle ? 0.24 : 1;
  }

  function dotOpacity(person, state) {
    var info = state || {};
    var circle = info.circle || info.selectedCircle || null;
    var personId = info.personId || info.selectedPersonId || null;
    var personCircle = person && (person.primary_circle || person.circle);
    var pid = person && person.person_id;
    if (circle && personCircle !== circle) return 0.12;
    if (personId && pid !== personId) return 0.12;
    return 0.9;
  }

  function validateStack(stack, data, options) {
    invariant(stack && isObject(stack), "stack output must be an object");
    var ordered = stack.stackOrder || stack.order || [];
    var names = stack.layerNames || stack.names || [];
    invariant(names.length === 6, "stackRiver must place six circles");
    invariant(ordered.length === names.length, "stack order must cover all circles");
    invariant(stack.bands && isObject(stack.bands), "stack bands missing");
    invariant(Array.isArray(stack.years) && stack.years.length > 0, "stack years missing");
    var count = stack.years.length;
    names.forEach(function (name) {
      var band = stack.bands[name];
      invariant(band, "missing band: " + name);
      invariant(band.color === riverColor(name), "band color mismatch: " + name);
      invariant(band.opacity === BAND_OPACITY, "band opacity mismatch: " + name);
      invariant(band.textureSize === TEXTURE_SIZE, "band texture size mismatch: " + name);
      invariant(typeof band.pattern === "string" && band.pattern.length > 0,
        "band texture pattern missing: " + name);
      invariant(band.hAt.length === count && band.topAt.length === count &&
        band.centerAt.length === count, "band arrays must match year count: " + name);
      for (var i = 0; i < count; i += 1) {
        invariant(Number.isFinite(band.hAt[i]) && band.hAt[i] >= 0,
          "band height invalid: " + name);
        invariant(Number.isFinite(band.topAt[i]) && Number.isFinite(band.centerAt[i]),
          "band position invalid: " + name);
        invariant(Math.abs(band.centerAt[i] - (band.topAt[i] + band.hAt[i] / 2)) < 1e-6,
          "band center mismatch: " + name);
      }
    });
    for (var i = 0; i < count; i += 1) {
      var total = 0;
      ordered.forEach(function (name) {
        total += stack.bands[name].hAt[i];
      });
      var cursor = stack.centerY - total / 2;
      ordered.forEach(function (name) {
        var band = stack.bands[name];
        invariant(Math.abs(band.topAt[i] - cursor) < 1e-6,
          "band stack discontinuity at year " + i);
        cursor += band.hAt[i];
      });
      invariant(Math.abs(cursor - (stack.centerY + total / 2)) < 1e-6,
        "band stack symmetry mismatch");
    }
    if (data) {
      var normalized = normalizeRiver(data, options || {});
      var namesForData = normalized.layerNames;
      var years = normalized.years && normalized.years.length
        ? normalized.years : defaultYearRows(normalized, namesForData);
      namesForData.forEach(function (name) {
        var expected = riverSmooth(years.map(function (row) {
          return Math.sqrt(Math.max(0, Number((row.layers && row.layers[name]) || 0)));
        }));
        var band = stack.bands[name];
        invariant(band, "missing band: " + name);
        for (var idx = 0; idx < expected.length; idx += 1) {
          invariant(Math.abs(band.hAt[idx] - expected[idx] * stack.unit) < 1e-5,
            "band height does not match sqrt smoothing: " + name + " @ " + idx);
        }
      });
    }
    return stack;
  }

  function validateDots(dots, data, stack, options) {
    invariant(Array.isArray(dots), "dots must be an array");
    var normalized = normalizeRiver(data, options || {});
    var active = normalized.persons.filter(function (person) {
      return person && (Number(person.total) || 0) > 0;
    });
    invariant(dots.length === active.length,
      "dot count " + dots.length + " != active person count " + active.length);
    var seen = {};
    dots.forEach(function (dot) {
      invariant(dot && dot.person_id, "dot missing person_id");
      invariant(!seen[dot.person_id], "duplicate dot for person: " + dot.person_id);
      seen[dot.person_id] = true;
      invariant(dot.peakYear != null && Number.isFinite(Number(dot.peakYear)),
        "dot peakYear invalid: " + dot.person_id);
      if (dot.p && dot.p.peakYear != null) {
        invariant(Math.abs(Number(dot.peakYear) - Number(dot.p.peakYear)) < 1e-9,
          "dot peak year mismatch: " + dot.person_id);
      }
      var expectedRadius = clamp(
        DOT_RADIUS_BASE + (Math.sqrt(Number(dot.total) || 0) - 1) * DOT_RADIUS_SCALE,
        DOT_RADIUS_MIN, DOT_RADIUS_MAX
      );
      invariant(Math.abs(dot.r - expectedRadius) < 1e-9,
        "dot radius mismatch: " + dot.person_id);
      invariant(dot.r >= DOT_RADIUS_MIN && dot.r <= DOT_RADIUS_MAX,
        "dot radius out of clamp range: " + dot.person_id);
      if (stack) {
        invariant(dot.x >= stack.left - 1e-6 && dot.x <= stack.right + 1e-6,
          "dot x outside river bounds: " + dot.person_id);
        invariant(dot.y >= stack.top + 4 - 1e-6 && dot.y <= stack.bottom - 4 + 1e-6,
          "dot y outside river bounds: " + dot.person_id);
        invariant(Math.abs(dot.y - dot.baseY) <= dot.half + 2 + 1e-6,
          "dot escaped its annual band: " + dot.person_id);
      }
    });
    active.forEach(function (person) {
      invariant(seen[person.person_id], "missing dot for active person: " + person.person_id);
    });
    return dots;
  }

  function validateCards(cards, dots, data, options) {
    invariant(Array.isArray(cards), "cards must be an array");
    invariant(cards.length === CARD_COUNT, "exactly 12 leader cards required");
    var seenPeople = {};
    var seenSlots = {};
    cards.forEach(function (card) {
      invariant(card && card.person_id, "card missing person_id");
      invariant(!seenPeople[card.person_id], "duplicate card person: " + card.person_id);
      seenPeople[card.person_id] = true;
      invariant(card.slotIndex != null && !seenSlots[card.slotIndex],
        "duplicate card slot: " + card.slotIndex);
      seenSlots[card.slotIndex] = true;
      invariant(card.dot && card.dot.person_id === card.person_id,
        "card dot coupling mismatch: " + card.person_id);
      var nx = Math.max(card.x, Math.min(card.x + card.width, card.dot.x));
      var ny = Math.max(card.y, Math.min(card.y + card.height, card.dot.y));
      invariant(Math.abs(card.leader.x1 - nx) < 1e-6 &&
        Math.abs(card.leader.y1 - ny) < 1e-6,
        "card leader did not start at nearest card edge: " + card.person_id);
      invariant(Math.abs(card.leader.x2 - card.dot.x) < 1e-6 &&
        Math.abs(card.leader.y2 - card.dot.y) < 1e-6,
        "card leader did not end at its dot: " + card.person_id);
      invariant(Math.abs(card.ring.cx - card.dot.x) < 1e-6 &&
        Math.abs(card.ring.cy - card.dot.y) < 1e-6 &&
        Math.abs(card.ring.r - (card.dot.r + 3.6)) < 1e-6,
        "card ring does not wrap its dot: " + card.person_id);
    });
    var pairs = 0;
    for (var i = 0; i < cards.length; i += 1) {
      for (var j = i + 1; j < cards.length; j += 1) {
        pairs += 1;
        var a = cards[i];
        var b = cards[j];
        var overlap = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) *
          Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
        invariant(overlap === 0,
          "overlapping leader cards: " + a.person_id + " / " + b.person_id);
      }
    }
    invariant(pairs === 66, "12 cards must yield 66 unique pairs");
    if (dots) {
      cards.forEach(function (card) {
        invariant(dots.indexOf(card.dot) >= 0, "card dot not in dot layout: " + card.person_id);
      });
    }
    if (data) {
      var normalized = normalizeRiver(data, options || {});
      var expected = riverFeatured(normalized.persons);
      invariant(cards.length === expected.length, "featured card count mismatch");
      cards.forEach(function (card, idx) {
        invariant(expected[idx] && expected[idx].person_id === card.person_id,
          "featured card order mismatch at " + idx);
      });
    }
    return cards;
  }

  function validateRiverLayout(layout, data, options) {
    invariant(layout && isObject(layout), "river layout must be an object");
    validateStack(layout.stack || layout, data, options);
    if (layout.dots) validateDots(layout.dots, data, layout.stack || layout, options);
    if (layout.cards) validateCards(layout.cards, layout.dots, data, options);
    return layout;
  }

  var api = {
    START_YEAR: START_YEAR,
    END_YEAR: END_YEAR,
    YEAR_SPAN: YEAR_SPAN,
    SMOOTH_KERNEL: SMOOTH_KERNEL,
    SMOOTH_PASSES: SMOOTH_PASSES,
    TEXTURE_SIZE: TEXTURE_SIZE,
    BAND_OPACITY: BAND_OPACITY,
    EDGE_COLOR: EDGE_COLOR,
    REPULSION_ROUNDS: REPULSION_ROUNDS,
    VERTICAL_REPULSION: VERTICAL_REPULSION,
    DOT_RADIUS_MIN: DOT_RADIUS_MIN,
    DOT_RADIUS_MAX: DOT_RADIUS_MAX,
    CARD_WIDTH: CARD_WIDTH,
    CARD_HEIGHT: CARD_HEIGHT,
    CARD_COUNT: CARD_COUNT,
    DEFAULT_LAYERS: DEFAULT_LAYERS,
    RIVER_COLORS: RIVER_COLORS,
    RIVER_TONES: RIVER_TONES,
    RIVER_NOTES: RIVER_NOTES,
    RIVER_FEATURED: RIVER_FEATURED,
    COLORS: COLORS,
    riverColor: riverColor,
    riverHash: riverHash,
    riverSmooth: riverSmooth,
    riverPatternInner: riverPatternInner,
    riverFeatured: riverFeatured,
    bandPath: bandPath,
    bandEdgePath: bandEdgePath,
    stackRiver: stackRiver,
    placeDots: placeDots,
    assignSlots: assignSlots,
    buildRiverLayout: buildRiverLayout,
    layoutRiver: buildRiverLayout,
    bandOpacity: bandOpacity,
    dotOpacity: dotOpacity,
    validateStack: validateStack,
    validateDots: validateDots,
    validateCards: validateCards,
    validateSlots: validateCards,
    validateRiverLayout: validateRiverLayout
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
  if (global) {
    global.HBHRiverLayout = api;
    Object.keys(api).forEach(function (key) {
      if (typeof global[key] === "undefined") global[key] = api[key];
    });
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
