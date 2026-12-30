/* Scenic atlas ink trail: Catmull-Rom curve, 700-point arc sampling, six timed stops. */
(function (global) {
  "use strict";

  var SVG_NS = "http://www.w3.org/2000/svg";
  var ATLAS_TRAVEL_MS = 16500;
  var ATLAS_HOLD_MS = 1600;
  var ATLAS_FINISH_HOLD = 1000;
  var ATLAS_LEAD = 0.055;
  var ATLAS_SAMPLES = 700;
  var ATLAS_TENSION = 0.82;
  var ATLAS_DIM_OPACITY = 0.22;
  var ATLAS_RIGHT_FLIP = 0.72;
  var BOUNCE_MS = 520;
  var CURVE_STEPS = 64;

  var ATLAS_COORDS = Object.freeze({
    "蜀游": Object.freeze([11, 28, 37]),
    "嘉陵江": Object.freeze([22, 40, 48]),
    "青城山": Object.freeze([12, 52, 61]),
    "泰山": Object.freeze([64, 12, 21]),
    "池州青玉峡": Object.freeze([54, 30, 39]),
    "黄山": Object.freeze([70, 32, 41]),
    "九华山": Object.freeze([60, 42, 51]),
    "惠山": Object.freeze([86, 30, 39]),
    "临安": Object.freeze([90, 50, 59]),
    "新安": Object.freeze([74, 48, 57]),
    "横槎江": Object.freeze([62, 53, 62]),
    "金华山": Object.freeze([84, 62, 71]),
    "雁山": Object.freeze([89, 73, 82]),
    "武夷九曲": Object.freeze([74, 66, 75]),
    "南岳": Object.freeze([48, 60, 69]),
    "八桂": Object.freeze([26, 82, 90]),
    "桂林": Object.freeze([38, 84, 92]),
    "漓江": Object.freeze([50, 82, 90])
  });

  var ATLAS_SYNONYMS = Object.freeze({
    "雁荡山": "雁山",
    "武夷山": "武夷九曲",
    "武彝九曲": "武夷九曲",
    "武彝": "武夷九曲",
    "四川": "蜀游",
    "入川": "蜀游",
    "新安江": "新安",
    "漓水": "漓江",
    "青城": "青城山",
    "衡山": "南岳",
    "衡岳": "南岳",
    "贵池": "池州青玉峡"
  });

  var ATLAS_STOPS = Object.freeze({
    "黄山": "初登黄山",
    "嘉陵江": "溯江入蜀",
    "青城山": "青城坐雨·变法由此",
    "漓江": "渡漓写生",
    "武夷九曲": "九曲泛舟",
    "南岳": "晚岁登衡岳"
  });

  var STOP_ORDER = Object.freeze(["黄山", "嘉陵江", "青城山", "漓江", "武夷九曲", "南岳"]);

  var ATLAS_PLACE_TERMS = Object.freeze({
    "蜀游": Object.freeze(["蜀游", "入川", "蜀", "巴蜀"]),
    "嘉陵江": Object.freeze(["嘉陵"]),
    "池州青玉峡": Object.freeze(["池州", "青玉峡", "贵池"]),
    "黄山": Object.freeze(["黄山", "黄岳", "白岳"]),
    "九华山": Object.freeze(["九华"]),
    "泰山": Object.freeze(["泰山", "泰岱", "泰岳", "岱宗"]),
    "惠山": Object.freeze(["惠山", "惠麓", "无锡"]),
    "临安": Object.freeze(["临安"]),
    "新安": Object.freeze(["新安"]),
    "横槎江": Object.freeze(["横槎"]),
    "金华山": Object.freeze(["金华"]),
    "雁山": Object.freeze(["雁山", "雁荡"]),
    "武夷九曲": Object.freeze(["武夷", "武彝", "九曲"]),
    "南岳": Object.freeze(["南岳", "衡岳", "衡山"]),
    "八桂": Object.freeze(["八桂", "广西", "桂林", "桂"]),
    "桂林": Object.freeze(["桂林"]),
    "漓江": Object.freeze(["漓江"]),
    "青城山": Object.freeze(["青城"])
  });

  var ATLAS_STAR_TITLES = Object.freeze([
    "黄白山黄山诗意图", "漓江山色图", "嘉陵山水图", "池州青玉峡",
    "青城山图", "蜀游山水册", "横槎江上图", "黄山图", "武彝九曲图",
    "桂林纪游册", "临安山色图", "南岳山水图", "仿倪云林图册",
    "黄山写生册", "黄山卧游册", "桂林八景图"
  ]);

  var COLORS = Object.freeze({
    ink: "#15120E",
    inkSoft: "#3A2E22",
    paper: "#F4F1EA",
    red: "#9A3B25",
    cyan: "#2D6670",
    lead: "#100b07"
  });

  function assertionError(message, actual, expected) {
    if (typeof require === "function") {
      try {
        const nodeAssert = require("node:assert");
        return new nodeAssert.AssertionError({ message: message, actual: actual, expected: expected });
      } catch (error) {
        if (error && (error.name === "AssertionError" || error.code === "ERR_ASSERTION")) {
          return error;
        }
      }
    }
    var failure = new Error(message);
    failure.name = "AssertionError";
    failure.code = "ERR_ASSERTION";
    return failure;
  }

  function invariant(condition, message, actual, expected) {
    if (!condition) throw assertionError(message, actual, expected);
  }

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function finiteNumber(value, fallback) {
    var number = Number(value);
    return Number.isFinite(number) ? number : fallback;
  }

  function clamp(value, min, max) {
    return Math.max(min, Math.min(max, value));
  }

  function clamp01(value) {
    var number = Number(value);
    if (!Number.isFinite(number)) return 0;
    return clamp(number, 0, 1);
  }

  function round(value, digits) {
    var factor = Math.pow(10, digits == null ? 6 : digits);
    return Math.round(Number(value) * factor) / factor;
  }

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function atlasCoordFor(place) {
    if (!place) return null;
    if (Array.isArray(place) && place.length >= 3) {
      return [Number(place[0]), Number(place[1]), Number(place[2])];
    }
    if (isObject(place) && Array.isArray(place.coord) && place.coord.length >= 3) {
      return [Number(place.coord[0]), Number(place.coord[1]), Number(place.coord[2])];
    }
    if (typeof place === "string") {
      if (ATLAS_COORDS[place]) return ATLAS_COORDS[place].slice();
      if (ATLAS_SYNONYMS[place] && ATLAS_COORDS[ATLAS_SYNONYMS[place]]) {
        return ATLAS_COORDS[ATLAS_SYNONYMS[place]].slice();
      }
      return null;
    }
    var names = [place.name].concat(Array.isArray(place.aliases) ? place.aliases : []);
    var index;
    for (index = 0; index < names.length; index += 1) {
      var name = names[index];
      if (typeof name !== "string" || !name) continue;
      if (ATLAS_COORDS[name]) return ATLAS_COORDS[name].slice();
      if (ATLAS_SYNONYMS[name] && ATLAS_COORDS[ATLAS_SYNONYMS[name]]) {
        return ATLAS_COORDS[ATLAS_SYNONYMS[name]].slice();
      }
    }
    var keys = Object.keys(ATLAS_SYNONYMS);
    for (index = 0; index < names.length; index += 1) {
      var raw = names[index];
      if (typeof raw !== "string" || !raw) continue;
      for (var k = 0; k < keys.length; k += 1) {
        var key = keys[k];
        if (raw.indexOf(key) >= 0 && ATLAS_COORDS[ATLAS_SYNONYMS[key]]) {
          return ATLAS_COORDS[ATLAS_SYNONYMS[key]].slice();
        }
      }
    }
    return null;
  }

  function atlasStopLabel(place) {
    if (!place) return "";
    if (typeof place === "string") {
      if (ATLAS_STOPS[place]) return ATLAS_STOPS[place];
      if (ATLAS_SYNONYMS[place] && ATLAS_STOPS[ATLAS_SYNONYMS[place]]) {
        return ATLAS_STOPS[ATLAS_SYNONYMS[place]];
      }
      var synonymKeys = Object.keys(ATLAS_SYNONYMS);
      for (var s = 0; s < synonymKeys.length; s += 1) {
        var synonymKey = synonymKeys[s];
        if (place.indexOf(synonymKey) >= 0 && ATLAS_STOPS[ATLAS_SYNONYMS[synonymKey]]) {
          return ATLAS_STOPS[ATLAS_SYNONYMS[synonymKey]];
        }
      }
      var keysByName = Object.keys(ATLAS_STOPS);
      for (var b = 0; b < keysByName.length; b += 1) {
        if (place.indexOf(keysByName[b]) >= 0 || keysByName[b].indexOf(place) >= 0) {
          return ATLAS_STOPS[keysByName[b]];
        }
      }
      return "";
    }
    var name = place.name || "";
    if (ATLAS_STOPS[name]) return ATLAS_STOPS[name];
    if (ATLAS_SYNONYMS[name] && ATLAS_STOPS[ATLAS_SYNONYMS[name]]) {
      return ATLAS_STOPS[ATLAS_SYNONYMS[name]];
    }
    var aliases = Array.isArray(place.aliases) ? place.aliases : [];
    for (var a = 0; a < aliases.length; a += 1) {
      var alias = aliases[a];
      if (ATLAS_STOPS[alias]) return ATLAS_STOPS[alias];
      if (ATLAS_SYNONYMS[alias] && ATLAS_STOPS[ATLAS_SYNONYMS[alias]]) {
        return ATLAS_STOPS[ATLAS_SYNONYMS[alias]];
      }
    }
    var keys = Object.keys(ATLAS_STOPS);
    for (var index = 0; index < keys.length; index += 1) {
      var key = keys[index];
      if (aliases.indexOf(key) >= 0 || name.indexOf(key) >= 0 || key.indexOf(name) >= 0) {
        return ATLAS_STOPS[key];
      }
    }
    return "";
  }

  function atlasIsFeatured(work) {
    if (!work) return false;
    return Boolean(work.featured || ATLAS_STAR_TITLES.indexOf(work.title) >= 0);
  }

  function atlasPlaceTerms(place) {
    if (!place) return [];
    var name = typeof place === "string" ? place : place.name;
    var aliases = isObject(place) && Array.isArray(place.aliases) ? place.aliases : [];
    var extra = ATLAS_PLACE_TERMS[name] || [];
    var seen = {};
    var terms = [];
    [name].concat(aliases).concat(extra).forEach(function (term) {
      if (!term || seen[term]) return;
      seen[term] = true;
      terms.push(term);
    });
    return terms;
  }

  function toPoint(value) {
    if (Array.isArray(value)) return { x: Number(value[0]), y: Number(value[1]) };
    if (isObject(value)) return { x: Number(value.x), y: Number(value.y) };
    return { x: NaN, y: NaN };
  }

  function catmullRomSegments(points, tension) {
    var pts = (points || []).map(toPoint);
    var k = tension == null ? ATLAS_TENSION : finiteNumber(tension, ATLAS_TENSION);
    var segments = [];
    if (pts.length < 2) return segments;
    for (var i = 0; i < pts.length - 1; i += 1) {
      var p0 = pts[Math.max(0, i - 1)];
      var p1 = pts[i];
      var p2 = pts[i + 1];
      var p3 = pts[Math.min(pts.length - 1, i + 2)];
      var c1x = p1.x + (p2.x - p0.x) * k / 6;
      var c1y = p1.y + (p2.y - p0.y) * k / 6;
      var c2x = p2.x - (p3.x - p1.x) * k / 6;
      var c2y = p2.y - (p3.y - p1.y) * k / 6;
      segments.push({
        p0: p0, p1: p1, p2: p2, p3: p3,
        c1: { x: c1x, y: c1y },
        c2: { x: c2x, y: c2y }
      });
    }
    return segments;
  }

  function catmullRomPath(points, tension) {
    var segments = catmullRomSegments(points, tension);
    if (!segments.length) return "";
    var first = segments[0].p1;
    var d = "M" + first.x + " " + first.y;
    segments.forEach(function (segment) {
      d += " C" + segment.c1.x + " " + segment.c1.y + " " +
        segment.c2.x + " " + segment.c2.y + " " +
        segment.p2.x + " " + segment.p2.y;
    });
    return d;
  }

  function catmullRom(points, tension) {
    return catmullRomPath(points, tension);
  }

  function cubicPoint(segment, t) {
    var u = 1 - t;
    var uu = u * u;
    var tt = t * t;
    var x = uu * u * segment.p1.x + 3 * uu * t * segment.c1.x +
      3 * u * tt * segment.c2.x + tt * t * segment.p2.x;
    var y = uu * u * segment.p1.y + 3 * uu * t * segment.c1.y +
      3 * u * tt * segment.c2.y + tt * t * segment.p2.y;
    return { x: x, y: y };
  }

  function buildDenseCurve(segments) {
    var dense = [{ x: segments[0].p1.x, y: segments[0].p1.y, l: 0 }];
    var total = 0;
    segments.forEach(function (segment) {
      for (var step = 1; step <= CURVE_STEPS; step += 1) {
        var point = cubicPoint(segment, step / CURVE_STEPS);
        var previous = dense[dense.length - 1];
        total += Math.hypot(point.x - previous.x, point.y - previous.y);
        dense.push({ x: point.x, y: point.y, l: total });
      }
    });
    return { dense: dense, length: total };
  }

  function pointAtDenseLength(dense, target) {
    if (!dense.length) return { x: 0, y: 0, l: 0 };
    if (target <= 0) return dense[0];
    var last = dense[dense.length - 1];
    if (target >= last.l) return last;
    var lo = 0;
    var hi = dense.length - 1;
    while (lo + 1 < hi) {
      var mid = (lo + hi) >> 1;
      if (dense[mid].l <= target) lo = mid;
      else hi = mid;
    }
    var a = dense[lo];
    var b = dense[hi];
    var span = b.l - a.l;
    var ratio = span > 0 ? (target - a.l) / span : 0;
    return {
      x: a.x + (b.x - a.x) * ratio,
      y: a.y + (b.y - a.y) * ratio,
      l: target
    };
  }

  function sampleDenseCurve(dense, length, count) {
    var samples = [];
    var n = Math.max(2, Math.round(finiteNumber(count, ATLAS_SAMPLES)));
    for (var index = 0; index < n; index += 1) {
      var target = length * index / (n - 1);
      var point = pointAtDenseLength(dense, target);
      samples.push({
        index: index,
        x: point.x,
        y: point.y,
        l: target,
        frac: length > 0 ? target / length : 0,
        t: length > 0 ? target / length : 0
      });
    }
    return samples;
  }

  function extractPlaces(input) {
    if (Array.isArray(input)) return input;
    if (isObject(input)) {
      if (Array.isArray(input.places)) return input.places;
      if (isObject(input.outputs) && Array.isArray(input.outputs.places)) return input.outputs.places;
      if (input.atlas) return extractPlaces(input.atlas);
      if (isObject(input.HBH_ATLAS)) return extractPlaces(input.HBH_ATLAS);
      if (input.data) return extractPlaces(input.data);
    }
    return null;
  }

  function normalizePlaces(rawPlaces, width, height) {
    invariant(Array.isArray(rawPlaces) && rawPlaces.length >= 2, "atlas trail requires at least two places");
    var rows = [];
    for (var placeIndex = 0; placeIndex < rawPlaces.length; placeIndex += 1) {
      var place = rawPlaces[placeIndex];
      invariant(isObject(place), "atlas place must be an object at index " + placeIndex);
      var name = String(place.name == null ? "" : place.name).trim();
      invariant(name.length > 0, "atlas place name missing at index " + placeIndex);
      var coord = atlasCoordFor(place);
      invariant(coord && coord.every(Number.isFinite), "atlas place coordinate missing: " + name, coord, name);
      var firstVisit = isObject(place.firstVisit) ? place.firstVisit : {};
      var aliases = Array.isArray(place.aliases) ? Array.prototype.slice.call(place.aliases) : [];
      rows.push({
        originalIndex: placeIndex,
        raw: place,
        name: name,
        placeId: place.place_id || place.placeId || ("scenic:" + name),
        aliases: aliases,
        sequence: finiteNumber(place.sequence, placeIndex + 1),
        firstVisit: firstVisit,
        year: finiteNumber(firstVisit.year, 0),
        coord: coord,
        x: coord[0] / 100 * width,
        y: coord[2] / 100 * height,
        anchorX: coord[0] / 100 * width,
        anchorY: coord[2] / 100 * height,
        plaqueX: coord[0] / 100 * width,
        plaqueY: coord[1] / 100 * height
      });
    }
    rows.sort(function (a, b) {
      if (a.year !== b.year) return a.year - b.year;
      if (a.sequence !== b.sequence) return a.sequence - b.sequence;
      return a.originalIndex - b.originalIndex;
    });
    return rows;
  }

  function nearestSampleFraction(samples, x, y) {
    var best = samples[0];
    var bestDistance = Infinity;
    for (var index = 0; index < samples.length; index += 1) {
      var sample = samples[index];
      var dx = sample.x - x;
      var dy = sample.y - y;
      var distance = dx * dx + dy * dy;
      if (distance < bestDistance) {
        bestDistance = distance;
        best = sample;
      }
    }
    return best.frac;
  }

  function arrayPointAtFraction(samples, frac) {
    if (!samples.length) return { x: 0, y: 0 };
    var f = clamp01(frac);
    if (samples.length === 1) return { x: samples[0].x, y: samples[0].y };
    var position = f * (samples.length - 1);
    var lo = Math.floor(position);
    var hi = Math.min(samples.length - 1, lo + 1);
    var ratio = position - lo;
    var a = samples[lo];
    var b = samples[hi];
    return {
      x: a.x + (b.x - a.x) * ratio,
      y: a.y + (b.y - a.y) * ratio
    };
  }

  function pointAtFraction(trail, frac) {
    invariant(isObject(trail) && Array.isArray(trail.samples), "trail samples missing");
    return arrayPointAtFraction(trail.samples, frac);
  }

  function pointAtLength(trail, length) {
    invariant(isObject(trail) && Array.isArray(trail.samples), "trail samples missing");
    var total = finiteNumber(trail.length, 0);
    invariant(total > 0, "trail length must be positive");
    return arrayPointAtFraction(trail.samples, clamp(length / total, 0, 1));
  }

  function buildSchedule(stops, options) {
    var opts = isObject(options) ? options : {};
    var travelMs = opts.travelMs == null ? ATLAS_TRAVEL_MS : finiteNumber(opts.travelMs, ATLAS_TRAVEL_MS);
    var holdMs = opts.holdMs == null ? ATLAS_HOLD_MS : finiteNumber(opts.holdMs, ATLAS_HOLD_MS);
    var finishHoldMs = opts.finishHoldMs == null
      ? ATLAS_FINISH_HOLD : finiteNumber(opts.finishHoldMs, ATLAS_FINISH_HOLD);
    var sorted = (Array.isArray(stops) ? stops : []).slice().sort(function (a, b) {
      return finiteNumber(a.frac, 0) - finiteNumber(b.frac, 0);
    });
    var events = [];
    var previous = 0;
    var clock = 0;
    sorted.forEach(function (stop) {
      var frac = Math.max(previous, Math.min(1, finiteNumber(stop.frac, 0)));
      var duration = (frac - previous) * travelMs;
      if (duration > 0.5) {
        events.push({
          type: "travel", from: previous, to: frac, start: clock, dur: duration
        });
      }
      clock += duration;
      stop.showAt = clock;
      events.push({
        type: "hold", frac: frac, start: clock, dur: holdMs, stop: stop
      });
      clock += holdMs;
      previous = frac;
    });
    if (previous < 1) {
      var finalDuration = (1 - previous) * travelMs;
      if (finalDuration > 0.5) {
        events.push({
          type: "travel", from: previous, to: 1, start: clock, dur: finalDuration
        });
      }
      clock += finalDuration;
    }
    events.push({
      type: "finish", frac: 1, start: clock, dur: finishHoldMs
    });
    clock += finishHoldMs;
    return {
      events: events,
      total: clock,
      travelMs: travelMs,
      holdMs: holdMs,
      finishHoldMs: finishHoldMs,
      stops: sorted
    };
  }

  function passTimeAt(schedule, frac) {
    var target = clamp01(frac);
    var events = schedule && Array.isArray(schedule.events) ? schedule.events : [];
    var epsilon = 1e-9;
    for (var index = 0; index < events.length; index += 1) {
      var event = events[index];
      if (event.type === "travel") {
        if (target <= event.to + epsilon && target >= event.from - epsilon) {
          if (!(event.dur > 0)) return event.start;
          var span = event.to - event.from;
          var ratio = span > 0 ? clamp01((target - event.from) / span) : 0;
          return event.start + ratio * event.dur;
        }
      } else if (event.type === "hold") {
        if (target <= event.frac + epsilon) return event.start;
      }
    }
    if (events.length) {
      var last = events[events.length - 1];
      if (last.type === "finish") return last.start;
      return last.start + (last.dur || 0);
    }
    return 0;
  }

  function buildTrail(input, options) {
    var opts = isObject(options) ? options : {};
    var source = input == null ? null : input;
    if (source == null) {
      source = opts.atlas || opts.data || opts.HBH_ATLAS || (global && global.HBH_ATLAS) || null;
    }
    var rawPlaces = extractPlaces(source);
    if (!rawPlaces && isObject(opts) && Array.isArray(opts.places)) rawPlaces = opts.places;
    invariant(Array.isArray(rawPlaces) && rawPlaces.length >= 2,
      "buildTrail requires atlas places or an atlas table");
    var width = finiteNumber(opts.width != null ? opts.width : opts.W, 1200);
    var height = finiteNumber(opts.height != null ? opts.height : opts.H, 900);
    invariant(width > 0 && height > 0, "trail viewport must be positive", [width, height]);
    var tension = opts.tension == null ? ATLAS_TENSION : finiteNumber(opts.tension, ATLAS_TENSION);
    var sampleCount = opts.sampleCount == null ? ATLAS_SAMPLES : Math.round(Number(opts.sampleCount));
    invariant(Number.isFinite(sampleCount) && sampleCount >= 2, "trail sample count must be at least 2");

    var places = normalizePlaces(rawPlaces, width, height);
    var segments = catmullRomSegments(places, tension);
    var d = catmullRomPath(places, tension);
    var denseInfo = buildDenseCurve(segments);
    invariant(denseInfo.length > 0, "trail curve length must be positive");
    var dense = denseInfo.dense;
    var length = denseInfo.length;
    var samples = sampleDenseCurve(dense, length, sampleCount);

    places.forEach(function (place) {
      place.frac = nearestSampleFraction(samples, place.x, place.y);
    });

    var stops = [];
    places.forEach(function (place) {
      var label = atlasStopLabel(place);
      if (!label) return;
      var sampleFrac = nearestSampleFraction(samples, place.x, place.y);
      stops.push({
        name: place.name,
        placeName: place.name,
        label: label,
        x: place.x,
        y: place.y,
        anchorX: place.x,
        anchorY: place.y,
        plaqueX: place.plaqueX,
        plaqueY: place.plaqueY,
        frac: sampleFrac,
        fraction: sampleFrac,
        showAt: 0,
        place: place
      });
    });
    stops.sort(function (a, b) { return a.frac - b.frac; });
    var schedule = buildSchedule(stops, opts);
    places.forEach(function (place) {
      place.passAt = passTimeAt(schedule, place.frac);
    });
    stops.forEach(function (stop) {
      stop.showAt = passTimeAt(schedule, stop.frac);
    });

    var anchors = places.map(function (place) {
      return {
        name: place.name,
        x: place.x,
        y: place.y,
        plaqueX: place.plaqueX,
        plaqueY: place.plaqueY,
        anchorX: place.anchorX,
        anchorY: place.anchorY,
        frac: place.frac,
        place: place
      };
    });

    return {
      width: width,
      height: height,
      tension: tension,
      sampleCount: sampleCount,
      samples: samples,
      points: samples,
      length: length,
      d: d,
      path: d,
      segments: segments,
      places: places,
      anchors: anchors,
      stops: stops,
      schedule: schedule,
      total: schedule.total,
      travelMs: schedule.travelMs,
      holdMs: schedule.holdMs,
      finishHoldMs: schedule.finishHoldMs
    };
  }

  function chooseEvent(schedule, elapsed) {
    var events = schedule && Array.isArray(schedule.events) ? schedule.events : [];
    var event = events.length ? events[events.length - 1]
      : { type: "finish", frac: 1, start: 0, dur: 0 };
    for (var index = 0; index < events.length; index += 1) {
      var candidate = events[index];
      if (elapsed < candidate.start + candidate.dur) {
        event = candidate;
        break;
      }
    }
    if (events.length && elapsed < event.start) event = events[0];
    return event;
  }

  function advanceTrail(trail, elapsed, options) {
    invariant(isObject(trail) && Array.isArray(trail.samples) &&
      isObject(trail.schedule) && Array.isArray(trail.schedule.events),
      "advanceTrail requires a built trail");
    var opts = isObject(options) ? options : {};
    var total = finiteNumber(trail.schedule.total, 0);
    var input = finiteNumber(elapsed, 0);
    var time = clamp(input, 0, total);
    var event = chooseEvent(trail.schedule, time);
    var frac = 0;
    if (event.type === "travel") {
      var ratio = event.dur > 0 ? clamp01((time - event.start) / event.dur) : 1;
      frac = event.from + (event.to - event.from) * ratio;
    } else {
      frac = event.frac == null ? 1 : event.frac;
    }
    var finished = time >= total;
    if (finished) {
      frac = 1;
      event = {
        type: "finish",
        frac: 1,
        start: Math.max(0, total - finiteNumber(trail.schedule.finishHoldMs, ATLAS_FINISH_HOLD)),
        dur: finiteNumber(trail.schedule.finishHoldMs, ATLAS_FINISH_HOLD)
      };
    }
    frac = clamp01(frac);
    var length = finiteNumber(trail.length, 0);
    var head = pointAtFraction(trail, frac);
    var leadMaximum = length * ATLAS_LEAD;
    var leadLength = Math.min(leadMaximum, length * frac);
    var leadStart = length * frac - leadLength;
    var trailDashoffset = length * (1 - frac);
    var showHead = frac > 0 && !finished;
    var width = finiteNumber(trail.width, 1200);

    var stops = (trail.stops || []).map(function (stop) {
      var showAt = finiteNumber(stop.showAt, 0);
      var shown = time >= showAt - 0.5;
      var flip = stop.x > width * ATLAS_RIGHT_FLIP;
      var noteLeft = flip ? stop.x - 10 : stop.x + 10;
      var noteTop = Math.max(8, stop.anchorY - 30);
      return {
        name: stop.name,
        placeName: stop.placeName || stop.name,
        label: stop.label,
        x: stop.x,
        y: stop.y,
        anchorX: stop.anchorX,
        anchorY: stop.anchorY,
        plaqueX: stop.plaqueX,
        plaqueY: stop.plaqueY,
        frac: stop.frac,
        fraction: stop.fraction == null ? stop.frac : stop.fraction,
        showAt: showAt,
        shown: shown,
        flip: flip,
        noteLeft: noteLeft,
        noteTop: noteTop,
        className: "trail-note" + (flip ? " flip" : "") + (shown ? " show" : "")
      };
    });

    var nodes = (trail.places || []).map(function (place) {
      var passAt = finiteNumber(place.passAt, passTimeAt(trail.schedule, place.frac));
      var passed = time >= passAt - 0.5;
      var bouncing = passed && time < passAt + BOUNCE_MS;
      return {
        name: place.name,
        frac: place.frac,
        passAt: passAt,
        passed: passed,
        bouncing: bouncing,
        x: place.x,
        y: place.y,
        plaqueX: place.plaqueX,
        plaqueY: place.plaqueY,
        anchorX: place.anchorX,
        anchorY: place.anchorY
      };
    });

    var state = {
      elapsed: time,
      requestedElapsed: input,
      total: total,
      duration: total,
      finished: finished,
      playing: opts.playing == null ? !finished : Boolean(opts.playing) && !finished,
      phase: finished ? "done" : event.type,
      eventType: event.type,
      frac: frac,
      progress: frac,
      length: length,
      head: { x: head.x, y: head.y },
      showHead: showHead,
      headDot: {
        x: head.x, y: head.y, r: 5.5,
        opacity: showHead ? 1 : 0,
        fill: COLORS.ink
      },
      halo: {
        x: head.x, y: head.y, r: 8,
        opacity: showHead ? 0.75 : 0,
        stroke: COLORS.cyan
      },
      trailDasharray: String(length),
      trailDashoffset: String(trailDashoffset),
      leadDasharray: String(Math.max(0, leadLength)) + " " + length,
      leadDashoffset: String(-Math.max(0, leadStart)),
      leadLength: leadLength,
      leadStart: leadStart,
      leadMaxLength: leadMaximum,
      leadWidth: 4.4,
      trailWidth: 2.4,
      stops: stops,
      shownStops: stops.filter(function (stop) { return stop.shown; })
        .map(function (stop) { return stop.label; }),
      nodes: nodes,
      passedNodes: nodes.filter(function (node) { return node.passed; })
        .map(function (node) { return node.name; }),
      bouncingNodes: nodes.filter(function (node) { return node.bouncing; })
        .map(function (node) { return node.name; })
    };
    state.shownStopCount = state.shownStops.length;
    return state;
  }

  function createTrailState(trail, options) {
    var opts = isObject(options) ? options : {};
    var base = advanceTrail(trail, 0);
    base.visible = opts.visible == null ? true : Boolean(opts.visible);
    base.hidden = !base.visible;
    base.modal = false;
    base.paused = false;
    base.pausedByModal = false;
    base.dim = false;
    base.inkOpacity = 1;
    base.playing = !base.finished && base.visible;
    return base;
  }

  function setTrailVisible(state, visible) {
    invariant(isObject(state), "trail state missing");
    var next = Object.assign({}, state);
    var shown = Boolean(visible);
    next.visible = shown;
    next.hidden = !shown;
    if (!shown) {
      next.playing = false;
      next.paused = true;
    } else if (!next.finished && !next.modal) {
      next.playing = true;
      next.paused = false;
    }
    return next;
  }

  function toggleTrailVisibility(state) {
    var visible = isObject(state) ? state.visible !== false && !state.hidden : true;
    return setTrailVisible(state, !visible);
  }

  function setTrailModal(state, modalOpen) {
    invariant(isObject(state), "trail state missing");
    var next = Object.assign({}, state);
    var open = Boolean(modalOpen);
    next.modal = open;
    next.pausedByModal = open;
    next.dim = open;
    next.inkOpacity = open ? ATLAS_DIM_OPACITY : 1;
    if (open) {
      next.playing = false;
      next.paused = true;
    } else {
      next.paused = false;
      next.playing = !next.finished && next.visible !== false && !next.hidden;
    }
    return next;
  }

  function replayTrail(trail, options) {
    var opts = isObject(options) ? options : {};
    var state = advanceTrail(trail, 0);
    state.visible = opts.visible == null ? true : Boolean(opts.visible);
    state.hidden = !state.visible;
    state.modal = false;
    state.paused = false;
    state.pausedByModal = false;
    state.dim = false;
    state.inkOpacity = 1;
    state.playing = !state.finished && state.visible;
    state.replayed = true;
    state.epoch = finiteNumber(opts.epoch, 0) + 1;
    return state;
  }

  function applyTrailVisibility(container, visible) {
    if (!container) return Boolean(visible);
    if (container.classList && typeof container.classList.toggle === "function") {
      container.classList.toggle("trail-hidden", !visible);
    } else if (typeof container.setAttribute === "function") {
      container.setAttribute("data-trail-hidden", visible ? "false" : "true");
    }
    return Boolean(visible);
  }

  function applyTrailDim(container, dimmed) {
    if (!container) return Boolean(dimmed);
    if (container.classList && typeof container.classList.toggle === "function") {
      container.classList.toggle("trail-dim", Boolean(dimmed));
    } else if (typeof container.setAttribute === "function") {
      container.setAttribute("data-trail-dim", dimmed ? "true" : "false");
    }
    return Boolean(dimmed);
  }

  function resolveDocument(options) {
    if (isObject(options) && options.document) return options.document;
    if (global && global.document) return global.document;
    return null;
  }

  function resolveById(id, options) {
    var opts = isObject(options) ? options : {};
    if (isObject(opts.elements) && opts.elements[id]) return opts.elements[id];
    if (isObject(opts.refs) && opts.refs[id]) return opts.refs[id];
    var doc = resolveDocument(opts);
    if (doc && typeof doc.getElementById === "function") {
      var element = doc.getElementById(id);
      if (element) return element;
    }
    return null;
  }

  function applyTrail(trail, state, options) {
    invariant(isObject(trail) && isObject(state), "applyTrail requires trail and state");
    var opts = isObject(options) ? options : {};
    var trailPath = resolveById("atlas-trail", opts);
    var leadPath = resolveById("atlas-lead", opts);
    var headDot = resolveById("atlas-head-dot", opts);
    var headHalo = resolveById("atlas-head-halo", opts);
    if (trailPath) {
      if (typeof trailPath.setAttribute === "function") trailPath.setAttribute("d", trail.d);
      if (trailPath.style) {
        trailPath.style.strokeDasharray = state.trailDasharray;
        trailPath.style.strokeDashoffset = state.trailDashoffset;
      }
    }
    if (leadPath) {
      if (typeof leadPath.setAttribute === "function") leadPath.setAttribute("d", trail.d);
      if (leadPath.style) {
        leadPath.style.strokeDasharray = state.leadDasharray;
        leadPath.style.strokeDashoffset = state.leadDashoffset;
      }
    }
    if (headDot) {
      if (typeof headDot.setAttribute === "function") {
        headDot.setAttribute("cx", String(round(state.headDot.x, 3)));
        headDot.setAttribute("cy", String(round(state.headDot.y, 3)));
        headDot.setAttribute("opacity", String(state.headDot.opacity));
      }
    }
    if (headHalo) {
      if (typeof headHalo.setAttribute === "function") {
        headHalo.setAttribute("cx", String(round(state.halo.x, 3)));
        headHalo.setAttribute("cy", String(round(state.halo.y, 3)));
        headHalo.setAttribute("opacity", String(state.halo.opacity));
      }
    }
    syncTrailNotes(state, opts);
    return state;
  }

  function syncTrailNotes(state, options) {
    var opts = isObject(options) ? options : {};
    var container = resolveById("atlas-art", opts) || opts.container || null;
    if (!container) return [];
    var doc = container.ownerDocument || resolveDocument(opts);
    if (!doc || typeof doc.createElement !== "function") return [];
    var existing = {};
    if (typeof container.querySelectorAll === "function") {
      var found = container.querySelectorAll(".trail-note") || [];
      for (var index = 0; index < found.length; index += 1) {
        var key = (found[index].getAttribute && found[index].getAttribute("data-trail-stop")) ||
          (found[index].dataset && found[index].dataset.trailStop) || "";
        if (key) existing[key] = found[index];
      }
    }
    var rendered = [];
    (state.stops || []).forEach(function (stop) {
      var element = existing[stop.name];
      if (!stop.shown) {
        if (element && element.parentNode && typeof element.parentNode.removeChild === "function") {
          element.parentNode.removeChild(element);
        }
        return;
      }
      if (!element) {
        element = doc.createElement("div");
        if (typeof element.setAttribute === "function") {
          element.setAttribute("data-trail-stop", stop.name);
        }
        if (element.dataset) element.dataset.trailStop = stop.name;
        if (typeof container.appendChild === "function") container.appendChild(element);
      }
      element.className = stop.className;
      if (element.style) {
        element.style.left = stop.noteLeft + "px";
        element.style.top = stop.noteTop + "px";
      }
      if (typeof element.setAttribute === "function") {
        element.setAttribute("class", stop.className);
      }
      element.textContent = stop.label;
      rendered.push(element);
    });
    return rendered;
  }

  function validateTrail(trail, options) {
    var opts = isObject(options) ? options : {};
    invariant(isObject(trail), "trail must be an object");
    invariant(Number.isFinite(trail.width) && trail.width > 0, "trail width must be positive");
    invariant(Number.isFinite(trail.height) && trail.height > 0, "trail height must be positive");
    invariant(Math.abs(trail.tension - ATLAS_TENSION) < 1e-12, "trail tension must be 0.82", trail.tension, ATLAS_TENSION);
    invariant(Array.isArray(trail.places) && trail.places.length >= 2, "trail places missing");
    invariant(Array.isArray(trail.samples), "trail samples missing");
    invariant(trail.samples.length === ATLAS_SAMPLES, "trail must sample exactly 700 points", trail.samples.length, 700);
    invariant(trail.points === trail.samples || (Array.isArray(trail.points) && trail.points.length === trail.samples.length),
      "trail points must mirror samples");
    invariant(Number.isFinite(trail.length) && trail.length > 0, "trail length must be positive");
    var tolerance = 1e-6;
    trail.samples.forEach(function (sample, index) {
      invariant(isObject(sample), "sample must be an object at index " + index);
      var expectedL = trail.length * index / (trail.samples.length - 1);
      invariant(Math.abs(sample.l - expectedL) < tolerance,
        "samples must be equally spaced by arc length at index " + index, sample.l, expectedL);
      var expectedFrac = index / (trail.samples.length - 1);
      invariant(Math.abs(sample.frac - expectedFrac) < tolerance,
        "sample fraction mismatch at index " + index, sample.frac, expectedFrac);
    });
    invariant(trail.samples[0].l === 0, "first sample must start at arc length 0");
    invariant(Math.abs(trail.samples[trail.samples.length - 1].l - trail.length) < tolerance,
      "last sample must end at trail length");
    var expectedPath = catmullRomPath(trail.places, ATLAS_TENSION);
    invariant(trail.d === expectedPath, "trail path data must equal Catmull-Rom cubic path");
    invariant(trail.path === trail.d, "trail path alias mismatch");

    trail.places.forEach(function (place, index) {
      var coord = atlasCoordFor(place);
      invariant(coord, "place coordinate must exist at index " + index);
      var expectedX = coord[0] / 100 * trail.width;
      var expectedPlaqueY = coord[1] / 100 * trail.height;
      var expectedAnchorY = coord[2] / 100 * trail.height;
      invariant(Math.abs(place.x - expectedX) < tolerance, "place x must match map percent: " + place.name);
      invariant(Math.abs(place.anchorX - expectedX) < tolerance, "anchor x must equal plaque x: " + place.name);
      invariant(Math.abs(place.plaqueX - expectedX) < tolerance, "plaque x must equal anchor x: " + place.name);
      invariant(Math.abs(place.plaqueY - expectedPlaqueY) < tolerance, "plaque y mismatch: " + place.name);
      invariant(Math.abs(place.anchorY - expectedAnchorY) < tolerance, "anchor y mismatch: " + place.name);
      invariant(place.frac >= 0 && place.frac <= 1, "place fraction out of range: " + place.name);
      if (index > 0) {
        invariant(place.year >= trail.places[index - 1].year, "places must be sorted by first visit year");
      }
    });

    invariant(Array.isArray(trail.stops), "trail stops missing");
    var expectedStopNames = trail.places.map(atlasStopLabel).filter(Boolean);
    invariant(trail.stops.length === expectedStopNames.length,
      "stop count must match places with stop labels", trail.stops.length, expectedStopNames.length);
    if (opts.requireStops != null) {
      invariant(trail.stops.length === opts.requireStops,
        "stop count mismatch", trail.stops.length, opts.requireStops);
    }
    var previousFrac = -1;
    trail.stops.forEach(function (stop) {
      invariant(stop.label === atlasStopLabel(stop.name),
        "stop label mismatch: " + stop.name, stop.label, atlasStopLabel(stop.name));
      invariant(stop.frac >= previousFrac, "stops must be sorted along trail: " + stop.name);
      invariant(stop.frac >= 0 && stop.frac <= 1, "stop fraction out of range: " + stop.name);
      invariant(Number.isFinite(stop.showAt) && stop.showAt >= 0 && stop.showAt <= trail.schedule.total,
        "stop showAt out of range: " + stop.name);
      previousFrac = stop.frac;
    });

    var schedule = trail.schedule;
    invariant(isObject(schedule) && Array.isArray(schedule.events), "trail schedule missing");
    invariant(Math.abs(schedule.travelMs - ATLAS_TRAVEL_MS) < 1e-9, "travel time must be 16500ms");
    invariant(Math.abs(schedule.holdMs - ATLAS_HOLD_MS) < 1e-9, "hold time must be 1600ms");
    invariant(Math.abs(schedule.finishHoldMs - ATLAS_FINISH_HOLD) < 1e-9, "finish hold must be 1000ms");
    var expectedTotal = ATLAS_TRAVEL_MS + trail.stops.length * ATLAS_HOLD_MS + ATLAS_FINISH_HOLD;
    invariant(Math.abs(schedule.total - expectedTotal) < 1e-6,
      "schedule total must equal pure travel plus six holds plus finish hold", schedule.total, expectedTotal);
    var holds = schedule.events.filter(function (event) { return event.type === "hold"; });
    invariant(holds.length === trail.stops.length, "schedule must hold at every stop", holds.length, trail.stops.length);
    holds.forEach(function (hold) {
      invariant(Math.abs(hold.dur - ATLAS_HOLD_MS) < 1e-9, "each stop must hold 1600ms", hold.dur, ATLAS_HOLD_MS);
    });
    var finish = schedule.events.filter(function (event) { return event.type === "finish"; });
    invariant(finish.length === 1, "schedule must contain one finish hold");
    invariant(Math.abs(finish[0].dur - ATLAS_FINISH_HOLD) < 1e-9,
      "finish hold must be 1000ms", finish[0].dur, ATLAS_FINISH_HOLD);
    var travelSum = schedule.events.filter(function (event) { return event.type === "travel"; })
      .reduce(function (sum, event) { return sum + event.dur; }, 0);
    if (!opts.allowTinySegments) {
      invariant(Math.abs(travelSum - ATLAS_TRAVEL_MS) < 1e-6,
        "pure travel events must total 16500ms", travelSum, ATLAS_TRAVEL_MS);
    }
    return true;
  }

  function validateTrailState(state, trail, options) {
    var opts = isObject(options) ? options : {};
    invariant(isObject(trail) && isObject(state), "state validation requires trail and state");
    var total = trail.schedule.total;
    invariant(state.elapsed >= 0 && state.elapsed <= total + 1e-9,
      "state elapsed must stay within duration", state.elapsed, total);
    invariant(state.frac >= 0 && state.frac <= 1, "state fraction out of range");
    invariant(state.finished === (state.elapsed >= total - 1e-9), "finished flag must follow total duration");
    var L = trail.length;
    var expectedOffset = L * (1 - state.frac);
    invariant(Math.abs(Number(state.trailDashoffset) - expectedOffset) < 1e-6,
      "trail dashoffset must retain traveled arc", state.trailDashoffset, expectedOffset);
    invariant(state.trailDasharray === String(L), "trail dasharray must equal curve length");
    var expectedLead = Math.min(L * ATLAS_LEAD, L * state.frac);
    invariant(Math.abs(state.leadLength - expectedLead) < 1e-6,
      "lead length must be 5.5% capped by progress", state.leadLength, expectedLead);
    invariant(state.leadDasharray === String(Math.max(0, expectedLead)) + " " + L,
      "lead dasharray mismatch", state.leadDasharray);
    var expectedStart = L * state.frac - expectedLead;
    invariant(Math.abs(Number(state.leadDashoffset) + Math.max(0, expectedStart)) < 1e-6,
      "lead dashoffset mismatch", state.leadDashoffset, -Math.max(0, expectedStart));
    invariant(state.showHead === (state.frac > 0 && !state.finished),
      "head visibility must hide before start and after finish");
    invariant(state.headDot.opacity === (state.showHead ? 1 : 0), "head dot opacity mismatch");
    invariant(state.halo.opacity === (state.showHead ? 0.75 : 0), "halo opacity mismatch");
    invariant(Array.isArray(state.stops), "state stops missing");
    state.stops.forEach(function (stop) {
      var shown = state.elapsed >= stop.showAt - 0.5;
      invariant(stop.shown === shown, "stop shown flag mismatch: " + stop.name);
      var flip = stop.x > trail.width * ATLAS_RIGHT_FLIP;
      invariant(stop.flip === flip, "stop flip flag mismatch: " + stop.name);
      var expectedLeft = flip ? stop.x - 10 : stop.x + 10;
      invariant(Math.abs(stop.noteLeft - expectedLeft) < 1e-9,
        "stop note horizontal anchor mismatch: " + stop.name);
      invariant(Math.abs(stop.noteTop - Math.max(8, stop.anchorY - 30)) < 1e-9,
        "stop note vertical anchor mismatch: " + stop.name);
      invariant(stop.className === "trail-note" + (flip ? " flip" : "") + (shown ? " show" : ""),
        "stop note class mismatch: " + stop.name);
    });
    var expectedShown = state.stops.filter(function (stop) { return stop.shown; });
    invariant(state.shownStopCount === expectedShown.length, "shown stop count mismatch");
    if (opts.expectedShownCount != null) {
      invariant(state.shownStopCount === opts.expectedShownCount,
        "shown stops mismatch", state.shownStopCount, opts.expectedShownCount);
    }
    return true;
  }

  var api = {
    SVG_NS: SVG_NS,
    ATLAS_TRAVEL_MS: ATLAS_TRAVEL_MS,
    ATLAS_HOLD_MS: ATLAS_HOLD_MS,
    ATLAS_FINISH_HOLD: ATLAS_FINISH_HOLD,
    ATLAS_LEAD: ATLAS_LEAD,
    ATLAS_SAMPLES: ATLAS_SAMPLES,
    ATLAS_TENSION: ATLAS_TENSION,
    ATLAS_DIM_OPACITY: ATLAS_DIM_OPACITY,
    ATLAS_RIGHT_FLIP: ATLAS_RIGHT_FLIP,
    BOUNCE_MS: BOUNCE_MS,
    TRAVEL_MS: ATLAS_TRAVEL_MS,
    HOLD_MS: ATLAS_HOLD_MS,
    FINISH_HOLD_MS: ATLAS_FINISH_HOLD,
    LEAD_RATIO: ATLAS_LEAD,
    SAMPLE_COUNT: ATLAS_SAMPLES,
    CURVE_STEPS: CURVE_STEPS,
    COLORS: COLORS,
    ATLAS_COORDS: ATLAS_COORDS,
    ATLAS_SYNONYMS: ATLAS_SYNONYMS,
    ATLAS_STOPS: ATLAS_STOPS,
    STOP_ORDER: STOP_ORDER,
    ATLAS_PLACE_TERMS: ATLAS_PLACE_TERMS,
    ATLAS_STAR_TITLES: ATLAS_STAR_TITLES,
    atlasCoordFor: atlasCoordFor,
    coordForPlace: atlasCoordFor,
    atlasStopLabel: atlasStopLabel,
    atlasIsFeatured: atlasIsFeatured,
    atlasPlaceTerms: atlasPlaceTerms,
    catmullRom: catmullRom,
    catmullRomPath: catmullRomPath,
    catmullRomSegments: catmullRomSegments,
    buildSchedule: buildSchedule,
    buildTrail: buildTrail,
    advanceTrail: advanceTrail,
    createTrailState: createTrailState,
    replayTrail: replayTrail,
    setTrailVisible: setTrailVisible,
    toggleTrailVisibility: toggleTrailVisibility,
    setTrailModal: setTrailModal,
    applyTrailVisibility: applyTrailVisibility,
    applyTrailDim: applyTrailDim,
    applyTrail: applyTrail,
    renderTrail: applyTrail,
    drawTrail: applyTrail,
    syncTrailNotes: syncTrailNotes,
    pointAtFraction: pointAtFraction,
    pointAtLength: pointAtLength,
    passTimeAt: passTimeAt,
    validateTrail: validateTrail,
    validateTrailState: validateTrailState,
    esc: esc
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (global) {
    global.HBHAtlasTrail = api;
    global.HBH = global.HBH || {};
    global.HBH.atlasTrail = api;
    if (typeof global.AtlasTrail === "undefined") global.AtlasTrail = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
