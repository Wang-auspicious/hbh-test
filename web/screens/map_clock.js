/* Map clock and camera math for the 1865-1955 life map. */
(function (global) {
  "use strict";

  var YEAR_MIN = 1865;
  var YEAR_MAX = 1955;
  var INTRO_HOLD_MS = 3000;
  var LEG_MIN_MS = 1300;
  var LEG_MS_PER_PX = 4.7;
  var READ_BASE_MS = 620;
  var READ_MS_PER_NOTE = 430;
  var READ_MIN_MS = READ_BASE_MS;
  var READ_MAX_MS = READ_BASE_MS + 5 * READ_MS_PER_NOTE;
  var NOTE_MAX = 5;
  var CAMERA_DURATION_MS = 620;
  var CAMERA_EASE = "cubic-bezier(.25,1,.5,1)";
  var CAMERA_EASE_POINTS = Object.freeze([0.25, 1, 0.5, 1]);
  var FOCUS_X = 0.54;
  var FOCUS_Y = 0.54;
  var SIDE_WIDTH = 340;
  var TIMELINE_HEIGHT = 92;
  var WORLD_WIDTH = 2400;
  var WORLD_HEIGHT = 1400;
  var TRAVEL_LONG_PX = 520;
  var TRAVEL_MID_PX = 360;
  var TRAVEL_LONG_FACTOR = 0.72;
  var TRAVEL_MID_FACTOR = 0.82;
  var TRAVEL_NEAR_FACTOR = 0.95;
  var TRAVEL_ZOOM_MIN = 0.82;
  var TRAVEL_ZOOM_MAX = 1.42;
  var PAUSE_ZOOM_MIN = 0.72;
  var PAUSE_ZOOM_MAX = 2.45;
  var PAN_BOUNDARY_PX = 90;

  var BASE_ZOOMS = Object.freeze({
    early: 1.5,
    jiangnan: 1.48,
    lingnan: 1.18,
    beiping: 1.25,
    hangzhou: 1.44
  });

  var CITY_COORDS = Object.freeze({
    "金华": Object.freeze([1582, 908]),
    "歙县": Object.freeze([1490, 846]),
    "黄山": Object.freeze([1452, 805]),
    "杭州": Object.freeze([1700, 812]),
    "绍兴": Object.freeze([1748, 846]),
    "宁波": Object.freeze([1840, 884]),
    "嘉兴": Object.freeze([1766, 760]),
    "苏州": Object.freeze([1736, 724]),
    "上海": Object.freeze([1824, 720]),
    "无锡": Object.freeze([1694, 692]),
    "南京": Object.freeze([1588, 684]),
    "扬州": Object.freeze([1598, 628]),
    "镇江": Object.freeze([1616, 596]),
    "芜湖": Object.freeze([1512, 726]),
    "安庆": Object.freeze([1378, 778]),
    "武汉": Object.freeze([1288, 836]),
    "长沙": Object.freeze([1262, 1008]),
    "福州": Object.freeze([1685, 1050]),
    "武夷山": Object.freeze([1575, 998]),
    "桂林": Object.freeze([1160, 1112]),
    "广州": Object.freeze([1352, 1192]),
    "香港": Object.freeze([1418, 1254]),
    "北京": Object.freeze([1485, 250]),
    "天津": Object.freeze([1552, 318]),
    "济南": Object.freeze([1515, 470]),
    "泰山": Object.freeze([1520, 492]),
    "成都": Object.freeze([852, 878]),
    "重庆": Object.freeze([960, 960]),
    "峨眉山": Object.freeze([782, 936])
  });

  var EXTRA_COORDS = Object.freeze({
    "九华山": Object.freeze([1450, 742]),
    "南岳": Object.freeze([1248, 1042]),
    "天台山": Object.freeze([1796, 854]),
    "富春江": Object.freeze([1708, 798]),
    "嘉陵江": Object.freeze([982, 952]),
    "漓江": Object.freeze([1146, 1142]),
    "青城山": Object.freeze([820, 902]),
    "雁荡山": Object.freeze([1812, 930])
  });

  var ALIASES = Object.freeze({
    "北平": "北京",
    "沪": "上海",
    "杭": "杭州",
    "徽州": "歙县",
    "潭渡": "歙县",
    "金陵": "南京",
    "栖霞山": "南京",
    "穗": "广州",
    "广东": "广州",
    "苏": "苏州",
    "榕": "福州",
    "福建": "福州",
    "泰安": "泰山"
  });

  var IMPORTANT_CITIES = Object.freeze([
    "北京", "上海", "杭州", "金华", "歙县", "广州",
    "香港", "桂林", "南京", "苏州", "黄山", "福州"
  ]);

  var CANONICAL_CITIES = Object.freeze(Object.keys(CITY_COORDS));
  var LINGNAN_CITIES = Object.freeze(["桂林", "广州", "香港", "漓江"]);

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function finiteNumber(value, fallback) {
    var n = Number(value);
    return Number.isFinite(n) ? n : fallback;
  }

  function clamp(value, min, max) {
    if (value < min) return min;
    if (value > max) return max;
    return value;
  }

  function normalizeYear(value) {
    var n = Math.trunc(finiteNumber(value, YEAR_MIN));
    if (n < YEAR_MIN) n = YEAR_MIN;
    if (n > YEAR_MAX) n = YEAR_MAX;
    return n;
  }

  function canonicalName(name) {
    var raw = String(name == null ? "" : name).trim();
    if (ALIASES[raw]) return ALIASES[raw];
    return raw;
  }

  function normalizePoint(value) {
    if (Array.isArray(value) && value.length >= 2) {
      var ax = finiteNumber(value[0], NaN);
      var ay = finiteNumber(value[1], NaN);
      if (Number.isFinite(ax) && Number.isFinite(ay)) return { x: ax, y: ay };
    }
    if (isObject(value)) {
      var x = finiteNumber(value.x != null ? value.x : value[0], NaN);
      var y = finiteNumber(value.y != null ? value.y : value[1], NaN);
      if (Number.isFinite(x) && Number.isFinite(y)) return { x: x, y: y };
    }
    return null;
  }

  function projectCity(name, projection) {
    var raw = String(name == null ? "" : name).trim();
    var keys = [raw, canonicalName(raw)];
    var i;
    if (projection) {
      for (i = 0; i < keys.length; i += 1) {
        if (projection[keys[i]] != null) {
          var custom = normalizePoint(projection[keys[i]]);
          if (custom) return custom;
        }
      }
    }
    for (i = 0; i < keys.length; i += 1) {
      if (CITY_COORDS[keys[i]]) {
        return { x: CITY_COORDS[keys[i]][0], y: CITY_COORDS[keys[i]][1] };
      }
      if (EXTRA_COORDS[keys[i]]) {
        return { x: EXTRA_COORDS[keys[i]][0], y: EXTRA_COORDS[keys[i]][1] };
      }
    }
    return { x: CITY_COORDS["金华"][0], y: CITY_COORDS["金华"][1] };
  }

  function distanceBetween(a, b) {
    var dx = b.x - a.x;
    var dy = b.y - a.y;
    return Math.sqrt(dx * dx + dy * dy);
  }

  function isLingnanPlace(place) {
    return LINGNAN_CITIES.indexOf(canonicalName(place)) !== -1;
  }

  function baseZoomFor(year, place) {
    var y = finiteNumber(year, YEAR_MIN);
    if (y <= 1906) return BASE_ZOOMS.early;
    if (y <= 1936) return isLingnanPlace(place) ? BASE_ZOOMS.lingnan : BASE_ZOOMS.jiangnan;
    if (y <= 1947) return BASE_ZOOMS.beiping;
    return BASE_ZOOMS.hangzhou;
  }

  function distanceZoomFactor(dist) {
    var d = finiteNumber(dist, 0);
    if (d > TRAVEL_LONG_PX) return TRAVEL_LONG_FACTOR;
    if (d > TRAVEL_MID_PX) return TRAVEL_MID_FACTOR;
    return TRAVEL_NEAR_FACTOR;
  }

  function travelZoomFor(year, originPlace, destinationPlace, dist) {
    var place = isLingnanPlace(destinationPlace)
      ? destinationPlace
      : (originPlace || destinationPlace);
    var base = baseZoomFor(year, place);
    var factor = distanceZoomFactor(dist);
    var zoom = clamp(base * factor, TRAVEL_ZOOM_MIN, TRAVEL_ZOOM_MAX);
    return { zoom: zoom, baseZoom: base, factor: factor };
  }

  function residenceFor(journey, year) {
    var y = normalizeYear(year);
    var data = isObject(journey) ? journey : {};
    var years = Array.isArray(data.years) ? data.years : [];
    var i;
    for (i = 0; i < years.length; i += 1) {
      var row = years[i];
      if (!isObject(row)) continue;
      if (Number(row.year) === y && row.place) return canonicalName(row.place);
    }

    var periods = Array.isArray(data.periods) ? data.periods : [];
    var matched = null;
    for (i = 0; i < periods.length; i += 1) {
      var p = periods[i];
      if (!isObject(p)) continue;
      var start = finiteNumber(p.start_year, YEAR_MIN);
      var end = finiteNumber(p.end_year, YEAR_MAX);
      if (y >= start && y <= end) matched = p;
    }
    if (matched) {
      if (matched.place) return canonicalName(matched.place);
      var period = String(matched.period || "");
      if (period === "上海") return "上海";
      if (period === "北平" || period === "北京") return "北京";
      if (period === "杭州") return "杭州";
    }

    var moves = Array.isArray(data.moves) ? data.moves : [];
    var current = "金华";
    for (i = 0; i < moves.length; i += 1) {
      var move = moves[i];
      if (!isObject(move)) continue;
      if (finiteNumber(move.year, YEAR_MAX + 1) <= y && move.to) {
        current = canonicalName(move.to);
      }
    }
    return current;
  }

  function optionNoteCount(container, year) {
    if (container == null) return null;
    if (typeof container === "function") {
      var called = container(year);
      var n = Number(called);
      return Number.isFinite(n) ? n : null;
    }
    if (Array.isArray(container)) {
      var total = 0;
      var matched = false;
      for (var i = 0; i < container.length; i += 1) {
        var item = container[i];
        if (isObject(item) && Number(item.year) === year) {
          matched = true;
          total += 1;
        }
      }
      if (matched) return total;
      if (year >= YEAR_MIN && year <= YEAR_MAX && container[year - YEAR_MIN] != null) {
        var indexed = container[year - YEAR_MIN];
        if (Array.isArray(indexed)) return indexed.length;
        var indexedNumber = Number(indexed);
        if (Number.isFinite(indexedNumber)) return indexedNumber;
      }
      return null;
    }
    if (isObject(container)) {
      var value = container[year];
      if (value == null) value = container[String(year)];
      if (value == null) return null;
      if (Array.isArray(value)) return value.length;
      if (isObject(value)) {
        if (Array.isArray(value.notes)) return value.notes.length;
        if (Array.isArray(value.records)) return value.records.length;
        if (value.count != null) {
          var count = Number(value.count);
          if (Number.isFinite(count)) return count;
        }
        return null;
      }
      var direct = Number(value);
      if (Number.isFinite(direct)) return direct;
    }
    return null;
  }

  function resolveNoteN(journey, year, travels, options, noteInput) {
    var candidates = [];
    if (options) {
      candidates.push(options.noteCount);
      candidates.push(options.noteCounts);
      candidates.push(options.notesByYear);
      candidates.push(options.recordsByYear);
      candidates.push(options.records);
      if (isObject(options.notes) || Array.isArray(options.notes) || typeof options.notes === "function") {
        candidates.push(options.notes);
      }
    }
    candidates.push(noteInput);
    if (journey && isObject(journey)) {
      candidates.push(journey.notesByYear);
      candidates.push(journey.recordsByYear);
      if (isObject(journey.notes) || Array.isArray(journey.notes)) candidates.push(journey.notes);
      var years = Array.isArray(journey.years) ? journey.years : [];
      for (var i = 0; i < years.length; i += 1) {
        var row = years[i];
        if (!isObject(row) || Number(row.year) !== year) continue;
        if (Array.isArray(row.records)) candidates.push(row.records.length);
        else if (Array.isArray(row.notes)) candidates.push(row.notes.length);
        else if (row.noteCount != null) candidates.push(row.noteCount);
        break;
      }
    }
    for (var j = 0; j < candidates.length; j += 1) {
      var resolved = optionNoteCount(candidates[j], year);
      if (resolved != null && Number.isFinite(resolved)) {
        return clamp(Math.trunc(resolved), 0, NOTE_MAX);
      }
    }
    return clamp(travels.length, 0, NOTE_MAX);
  }

  function looksLikeOptions(value) {
    if (!isObject(value)) return false;
    var keys = [
      "notes", "notesByYear", "recordsByYear", "noteCounts", "noteCount",
      "projected", "projection", "coords", "coordinates", "travelCoords"
    ];
    for (var i = 0; i < keys.length; i += 1) {
      if (Object.prototype.hasOwnProperty.call(value, keys[i])) return true;
    }
    return false;
  }

  function normalizeBuildArgs(journey, second, third) {
    var options = {};
    var noteInput = null;
    if (third != null) {
      noteInput = second == null ? null : second;
      if (isObject(third)) options = third;
    } else if (typeof second === "function" || Array.isArray(second)) {
      noteInput = second;
    } else if (isObject(second)) {
      if (looksLikeOptions(second)) options = second;
      else noteInput = second;
    }
    return { options: options, noteInput: noteInput };
  }

  function buildScenes(journey, second, third) {
    var data = isObject(journey) ? journey : {};
    var args = normalizeBuildArgs(data, second, third);
    var options = args.options;
    var noteInput = args.noteInput;
    var projection = options.projected || options.projection || options.coords ||
      options.coordinates || options.travelCoords || null;
    var travels = Array.isArray(data.travels) ? data.travels : [];
    var travelsByYear = Object.create(null);
    var i;
    for (i = 0; i < travels.length; i += 1) {
      var tr = travels[i];
      if (!isObject(tr)) continue;
      var travelYear = Number(tr.year);
      if (!Number.isFinite(travelYear)) continue;
      if (!travelsByYear[travelYear]) travelsByYear[travelYear] = [];
      travelsByYear[travelYear].push(tr);
    }

    var scenes = [];
    var cursor = 0;
    for (var year = YEAR_MIN; year <= YEAR_MAX; year += 1) {
      var residence = residenceFor(data, year);
      var yearTravels = travelsByYear[year] || [];
      var legs = [];
      var travelCursor = 0;
      var originPoint = projectCity(residence, projection);
      for (i = 0; i < yearTravels.length; i += 1) {
        var travel = yearTravels[i];
        var place = canonicalName(travel.place || travel.to || "");
        var destinationPoint = projectCity(place, projection);
        var dist = distanceBetween(originPoint, destinationPoint);
        var ms = Math.max(LEG_MIN_MS, dist * LEG_MS_PER_PX);
        var leg = {
          year: year,
          index: i,
          place: place,
          from: residence,
          to: place,
          origin: { x: originPoint.x, y: originPoint.y },
          destination: { x: destinationPoint.x, y: destinationPoint.y },
          a: { x: originPoint.x, y: originPoint.y },
          b: { x: destinationPoint.x, y: destinationPoint.y },
          dist: dist,
          distance: dist,
          ms: ms,
          durationMs: ms,
          legMs: ms,
          start: travelCursor,
          end: travelCursor + ms
        };
        legs.push(leg);
        travelCursor += ms;
      }
      var noteN = resolveNoteN(data, year, yearTravels, options, noteInput);
      var readMs = READ_BASE_MS + noteN * READ_MS_PER_NOTE;
      var travelMs = travelCursor;
      var dur = travelMs + readMs;
      var lastPlace = legs.length ? legs[legs.length - 1].place : residence;
      var scene = {
        index: scenes.length,
        year: year,
        residence: residence,
        res: residence,
        place: residence,
        place_id: "place:" + residence,
        noteN: noteN,
        readMs: readMs,
        travelMs: travelMs,
        legMs: travelMs,
        dur: dur,
        durationMs: dur,
        sceneDuration: dur,
        start: cursor,
        end: cursor + dur,
        legs: legs,
        travels: yearTravels.slice(),
        cur: lastPlace,
        focusCity: residence
      };
      scenes.push(scene);
      cursor += dur;
    }

    var offs = buildOffsets(scenes);
    defineHidden(scenes, "offs", offs);
    defineHidden(scenes, "OFFS", offs);
    defineHidden(scenes, "offsets", offs);
    defineHidden(scenes, "totalMs", cursor);
    defineHidden(scenes, "durationMs", cursor);
    return scenes;
  }

  function defineHidden(target, key, value) {
    try {
      Object.defineProperty(target, key, {
        value: value,
        enumerable: false,
        configurable: true,
        writable: false
      });
    } catch (ignored) {
      target[key] = value;
    }
  }

  function buildOffsets(scenes) {
    if (!Array.isArray(scenes) || scenes.length === 0) return [0];
    var offs = new Array(scenes.length + 1);
    offs[0] = 0;
    for (var i = 0; i < scenes.length; i += 1) {
      var scene = scenes[i];
      var dur = scene.dur != null ? scene.dur
        : scene.durationMs != null ? scene.durationMs : scene.sceneDuration;
      offs[i + 1] = offs[i] + finiteNumber(dur, 0);
    }
    return offs;
  }

  function isSceneLike(value) {
    return isObject(value) && (
      Object.prototype.hasOwnProperty.call(value, "dur") ||
      Object.prototype.hasOwnProperty.call(value, "durationMs") ||
      Object.prototype.hasOwnProperty.call(value, "sceneDuration") ||
      Object.prototype.hasOwnProperty.call(value, "legs") ||
      Object.prototype.hasOwnProperty.call(value, "travelMs")
    ) && Object.prototype.hasOwnProperty.call(value, "year");
  }

  function sceneDuration(scene) {
    if (!isObject(scene)) return 0;
    if (scene.dur != null) return finiteNumber(scene.dur, 0);
    if (scene.durationMs != null) return finiteNumber(scene.durationMs, 0);
    if (scene.sceneDuration != null) return finiteNumber(scene.sceneDuration, 0);
    var travel = scene.travelMs != null ? finiteNumber(scene.travelMs, 0) : 0;
    var read = scene.readMs != null ? finiteNumber(scene.readMs, 0) :
      READ_BASE_MS + clamp(finiteNumber(scene.noteN, 0), 0, NOTE_MAX) * READ_MS_PER_NOTE;
    return travel + read;
  }

  function sceneTravelMs(scene) {
    if (!isObject(scene)) return 0;
    if (scene.travelMs != null) return finiteNumber(scene.travelMs, 0);
    if (scene.legMs != null) return finiteNumber(scene.legMs, 0);
    var total = 0;
    var legs = Array.isArray(scene.legs) ? scene.legs : [];
    for (var i = 0; i < legs.length; i += 1) {
      var leg = legs[i];
      total += finiteNumber(leg && leg.ms != null ? leg.ms : leg && leg.durationMs, 0);
    }
    return total;
  }

  function findSceneIndexAt(scenes, timeMs) {
    if (!Array.isArray(scenes) || scenes.length === 0) return -1;
    var t = finiteNumber(timeMs, 0);
    var offs = Array.isArray(scenes.offs) ? scenes.offs : buildOffsets(scenes);
    if (t >= offs[offs.length - 1]) return scenes.length - 1;
    if (t <= 0) return 0;
    var lo = 0;
    var hi = scenes.length - 1;
    while (lo < hi) {
      var mid = (lo + hi) >> 1;
      if (t < offs[mid + 1]) hi = mid;
      else lo = mid + 1;
    }
    return lo;
  }

  function locateAt(scenes, timeMs) {
    if (!Array.isArray(scenes) || scenes.length === 0) return null;
    var raw = finiteNumber(timeMs, 0);
    var clampedTime = Math.max(0, raw);
    var index = findSceneIndexAt(scenes, clampedTime);
    var scene = scenes[index];
    var offs = Array.isArray(scenes.offs) ? scenes.offs : buildOffsets(scenes);
    var start = offs[index];
    var dur = sceneDuration(scene);
    if (clampedTime > start + dur) clampedTime = start + dur;
    var localMs = clamp(clampedTime - start, 0, dur);
    var travelMs = sceneTravelMs(scene);
    var readMs = scene.readMs != null
      ? finiteNumber(scene.readMs, 0)
      : READ_BASE_MS + clamp(finiteNumber(scene.noteN, 0), 0, NOTE_MAX) * READ_MS_PER_NOTE;
    var phase = "read";
    var leg = null;
    var legIndex = -1;
    var legProgress = 1;
    var readProgress = 1;
    if (localMs < travelMs && Array.isArray(scene.legs) && scene.legs.length) {
      phase = "travel";
      for (var i = 0; i < scene.legs.length; i += 1) {
        var candidate = scene.legs[i];
        var legStart = candidate.start != null ? finiteNumber(candidate.start, 0) : 0;
        var legMs = candidate.ms != null ? finiteNumber(candidate.ms, 0)
          : candidate.durationMs != null ? finiteNumber(candidate.durationMs, 0)
            : finiteNumber(candidate.legMs, 0);
        if (localMs >= legStart && localMs <= legStart + legMs) {
          leg = candidate;
          legIndex = i;
          legProgress = legMs > 0 ? clamp((localMs - legStart) / legMs, 0, 1) : 1;
          break;
        }
      }
      if (!leg) {
        leg = scene.legs[scene.legs.length - 1];
        legIndex = scene.legs.length - 1;
        legProgress = 1;
      }
    } else {
      var readLocal = Math.max(0, localMs - travelMs);
      readProgress = readMs > 0 ? clamp(readLocal / readMs, 0, 1) : 1;
    }
    return {
      scene: scene,
      sceneIndex: index,
      index: index,
      year: scene.year,
      start: start,
      end: start + dur,
      dur: dur,
      localMs: localMs,
      phase: phase,
      leg: leg,
      legIndex: legIndex,
      legProgress: legProgress,
      readProgress: readProgress,
      totalMs: offs[offs.length - 1]
    };
  }

  function clockAt(scenes, elapsedMs, options) {
    var opts = isObject(options) ? options : {};
    var elapsed = finiteNumber(elapsedMs, 0);
    var includeIntro = opts.includeIntro !== false;
    if (includeIntro && elapsed < INTRO_HOLD_MS) {
      return {
        phase: "intro",
        hold: true,
        year: YEAR_MIN,
        localMs: 0,
        remainingMs: INTRO_HOLD_MS - Math.max(0, elapsed),
        holdRemaining: INTRO_HOLD_MS - Math.max(0, elapsed),
        scene: null,
        sceneIndex: 0
      };
    }
    var timeline = includeIntro ? Math.max(0, elapsed - INTRO_HOLD_MS) : Math.max(0, elapsed);
    var located = locateAt(scenes, timeline);
    if (!located) return null;
    located.hold = false;
    return located;
  }

  function findSceneAt(scenes, timeMs) {
    if (!Array.isArray(scenes) || scenes.length === 0) return null;
    var idx = findSceneIndexAt(scenes, timeMs);
    return idx < 0 ? null : scenes[idx];
  }

  function cubicBezierEase(t) {
    var x = clamp(finiteNumber(t, 0), 0, 1);
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    var p1x = 0.25;
    var p1y = 1;
    var p2x = 0.5;
    var p2y = 1;
    var cx = 3 * p1x;
    var bx = 3 * (p2x - p1x) - cx;
    var ax = 1 - cx - bx;
    var cy = 3 * p1y;
    var by = 3 * (p2y - p1y) - cy;
    var ay = 1 - cy - by;
    var lo = 0;
    var hi = 1;
    var u = x;
    for (var i = 0; i < 18; i += 1) {
      var cur = ((ax * u + bx) * u + cx) * u;
      if (Math.abs(cur - x) < 1e-9) break;
      if (cur < x) lo = u;
      else hi = u;
      u = (lo + hi) * 0.5;
    }
    return ((ay * u + by) * u + cy) * u;
  }

  function parseViewport() {
    var width = null;
    var height = null;
    var mapW = null;
    var mapH = null;
    for (var i = 0; i < arguments.length; i += 1) {
      var value = arguments[i];
      if (typeof value === "number" && Number.isFinite(value)) {
        if (width == null) width = value;
        else if (height == null) height = value;
      } else if (isObject(value)) {
        var w = value.width != null ? value.width
          : value.innerWidth != null ? value.innerWidth
            : value.clientWidth != null ? value.clientWidth
              : value.vw != null ? value.vw : null;
        var h = value.height != null ? value.height
          : value.innerHeight != null ? value.innerHeight
            : value.clientHeight != null ? value.clientHeight
              : value.vh != null ? value.vh : null;
        if (w != null && width == null && Number.isFinite(Number(w))) width = Number(w);
        if (h != null && height == null && Number.isFinite(Number(h))) height = Number(h);
        if (value.mapW != null && mapW == null && Number.isFinite(Number(value.mapW))) mapW = Number(value.mapW);
        if (value.mapH != null && mapH == null && Number.isFinite(Number(value.mapH))) mapH = Number(value.mapH);
      }
    }
    if (width == null && mapW != null) width = mapW + SIDE_WIDTH;
    if (height == null && mapH != null) height = mapH + TIMELINE_HEIGHT;
    if (width == null || height == null) return null;
    return {
      width: width,
      height: height,
      mapW: mapW != null ? mapW : Math.max(0, width - SIDE_WIDTH),
      mapH: mapH != null ? mapH : Math.max(0, height - TIMELINE_HEIGHT)
    };
  }

  function pointAtLeg(scene, leg, progress) {
    var normalized = canonicalName(leg.to != null ? leg.to : leg.place);
    var origin = leg.a || leg.origin || leg.fromPos ||
      projectCity(scene.residence || leg.from, leg.projection);
    var destination = leg.b || leg.destination || leg.toPos ||
      projectCity(normalized, leg.projection);
    var a = normalizePoint(origin) || projectCity(scene.residence, null);
    var b = normalizePoint(destination) || a;
    var p = clamp(finiteNumber(progress, 0), 0, 1);
    return {
      x: a.x + (b.x - a.x) * p,
      y: a.y + (b.y - a.y) * p,
      a: { x: a.x, y: a.y },
      b: { x: b.x, y: b.y }
    };
  }

  function normalizeCameraArgs(args) {
    var result = {
      scenes: null,
      scene: null,
      localMs: null,
      timeMs: null,
      viewport: null,
      options: {}
    };
    var a = args[0];
    var b = args[1];
    var c = args[2];
    var d = args[3];

    if (Array.isArray(a)) {
      result.scenes = a;
      result.timeMs = finiteNumber(b, 0);
      result.viewport = parseViewport(c, d);
      if (isObject(c)) result.options = c;
      return result;
    }
    if (typeof a === "number") {
      result.timeMs = a;
      if (Array.isArray(b)) {
        result.scenes = b;
        result.viewport = parseViewport(c, d);
        if (isObject(c)) result.options = c;
      } else if (isSceneLike(b)) {
        result.scene = b;
        result.localMs = finiteNumber(c, 0);
        result.viewport = parseViewport(d);
      } else if (isObject(b)) {
        result.options = b;
        result.scenes = Array.isArray(b.scenes) ? b.scenes : null;
        result.scene = isSceneLike(b.scene) ? b.scene : null;
        result.viewport = parseViewport(b.viewport || b.view, b, d);
        if (result.scene && b.localMs != null) result.localMs = finiteNumber(b.localMs, 0);
      }
      return result;
    }
    if (isSceneLike(a)) {
      result.scene = a;
      result.localMs = finiteNumber(b, 0);
      result.viewport = parseViewport(c, d);
      if (isObject(c) && c.width == null && c.height == null && c.mapW == null && c.mapH == null && c.viewport == null && c.view == null) {
        result.options = c;
        result.scenes = Array.isArray(c.scenes) ? c.scenes : null;
        result.viewport = parseViewport(c.viewport || c.view, c, d);
      }
      return result;
    }
    if (isObject(a)) {
      result.options = a;
      result.scenes = Array.isArray(a.scenes) ? a.scenes : null;
      result.scene = isSceneLike(a.scene) ? a.scene : (isSceneLike(a) ? a : null);
      if (isObject(a.scene)) {
        if (a.localMs != null) result.localMs = finiteNumber(a.localMs, 0);
        else if (a.elapsed != null) result.localMs = finiteNumber(a.elapsed, 0);
        else if (a.time != null) result.localMs = finiteNumber(a.time, 0);
        else result.localMs = 0;
      } else if (a.time != null) {
        result.timeMs = finiteNumber(a.time, 0);
      } else if (a.playhead != null) {
        result.timeMs = finiteNumber(a.playhead, 0);
      } else if (a.elapsed != null) {
        result.timeMs = finiteNumber(a.elapsed, 0);
      } else if (a.ms != null) {
        result.timeMs = finiteNumber(a.ms, 0);
      } else {
        result.localMs = 0;
      }
      result.viewport = parseViewport(a.viewport || a.view, a);
    }
    return result;
  }

  function cameraFromScene(scene, localMs, previousScene, viewport, options) {
    var opts = isObject(options) ? options : {};
    var travelMs = sceneTravelMs(scene);
    var local = Math.max(0, finiteNumber(localMs, 0));
    var readMs = scene.readMs != null
      ? finiteNumber(scene.readMs, 0)
      : READ_BASE_MS + clamp(finiteNumber(scene.noteN, 0), 0, NOTE_MAX) * READ_MS_PER_NOTE;
    var residence = canonicalName(scene.residence || scene.res || scene.place || "金华");
    var residencePoint = projectCity(residence, opts.projected || opts.projection || opts.coords || null);
    var phase = "read";
    var leg = null;
    var legIndex = -1;
    var legProgress = 1;
    var readProgress = 1;
    var dist = 0;
    var baseZoom = baseZoomFor(scene.year, residence);
    var factor = 1;
    var zoom = baseZoom;
    var focus = { x: residencePoint.x, y: residencePoint.y };
    var transition = "none";
    var transitionFrom = null;

    if (local < travelMs && Array.isArray(scene.legs) && scene.legs.length) {
      phase = "travel";
      legIndex = 0;
      leg = scene.legs[0];
      for (var i = 0; i < scene.legs.length; i += 1) {
        var candidate = scene.legs[i];
        var legStart = candidate.start != null ? finiteNumber(candidate.start, 0) : 0;
        var legMs = candidate.ms != null ? finiteNumber(candidate.ms, 0)
          : candidate.durationMs != null ? finiteNumber(candidate.durationMs, 0)
            : finiteNumber(candidate.legMs, 0);
        if (local >= legStart && local <= legStart + legMs) {
          leg = candidate;
          legIndex = i;
          break;
        }
      }
      var legStartValue = leg.start != null ? finiteNumber(leg.start, 0) : 0;
      var legDuration = leg.ms != null ? finiteNumber(leg.ms, 0)
        : leg.durationMs != null ? finiteNumber(leg.durationMs, 0)
          : finiteNumber(leg.legMs, 0);
      legProgress = legDuration > 0 ? clamp((local - legStartValue) / legDuration, 0, 1) : 1;
      var originName = leg.from || residence;
      var destinationName = leg.to || leg.place;
      var points = pointAtLeg(scene, leg, legProgress);
      focus = { x: points.x, y: points.y };
      if (leg.dist != null) dist = finiteNumber(leg.dist, 0);
      else if (leg.distance != null) dist = finiteNumber(leg.distance, 0);
      else dist = distanceBetween(points.a, points.b);
      var zoomInfo = travelZoomFor(scene.year, originName, destinationName, dist);
      baseZoom = zoomInfo.baseZoom;
      factor = zoomInfo.factor;
      zoom = zoomInfo.zoom;
      transition = "none";
    } else {
      phase = "read";
      var readLocal = Math.max(0, local - travelMs);
      readProgress = readMs > 0 ? clamp(readLocal / readMs, 0, 1) : 1;
      baseZoom = baseZoomFor(scene.year, residence);
      factor = 1;
      zoom = baseZoom;
      focus = { x: residencePoint.x, y: residencePoint.y };
      transitionFrom = null;
      var legs = Array.isArray(scene.legs) ? scene.legs : [];
      if (legs.length) {
        var lastLeg = legs[legs.length - 1];
        var endPoint = lastLeg.b || lastLeg.destination || lastLeg.toPos;
        var normalizedEnd = normalizePoint(endPoint);
        if (normalizedEnd) {
          transitionFrom = {
            x: normalizedEnd.x,
            y: normalizedEnd.y,
            zoom: travelZoomFor(scene.year, lastLeg.from || residence, lastLeg.to || lastLeg.place, finiteNumber(lastLeg.dist, 0)).zoom
          };
        }
      } else if (previousScene) {
        var previousResidence = canonicalName(previousScene.residence || previousScene.res || previousScene.place || "金华");
        var previousPoint = projectCity(previousResidence, opts.projected || opts.projection || opts.coords || null);
        transitionFrom = {
          x: previousPoint.x,
          y: previousPoint.y,
          zoom: baseZoomFor(previousScene.year, previousResidence)
        };
      }
      if (transitionFrom && readLocal < CAMERA_DURATION_MS) {
        var ease = cubicBezierEase(readLocal / CAMERA_DURATION_MS);
        focus = {
          x: transitionFrom.x + (focus.x - transitionFrom.x) * ease,
          y: transitionFrom.y + (focus.y - transitionFrom.y) * ease
        };
        zoom = transitionFrom.zoom + (zoom - transitionFrom.zoom) * ease;
        transition = CAMERA_EASE;
      }
    }

    var mapW = null;
    var mapH = null;
    var screenFocusX = null;
    var screenFocusY = null;
    var baseScale = null;
    var viewScale = zoom;
    var tx = null;
    var ty = null;
    if (viewport) {
      mapW = Math.max(0, viewport.mapW);
      mapH = Math.max(0, viewport.mapH);
      screenFocusX = mapW * FOCUS_X;
      screenFocusY = mapH * FOCUS_Y;
      baseScale = viewport.width > 0 && viewport.height > 0
        ? Math.max(viewport.width / WORLD_WIDTH, viewport.height / WORLD_HEIGHT)
        : 1;
      viewScale = baseScale * zoom;
      tx = screenFocusX - focus.x * viewScale;
      ty = screenFocusY - focus.y * viewScale;
    }

    return {
      year: scene.year,
      residence: residence,
      x: focus.x,
      y: focus.y,
      focusX: focus.x,
      focusY: focus.y,
      z: zoom,
      zoom: zoom,
      scale: viewScale,
      worldScale: viewScale,
      baseScale: baseScale,
      baseZoom: baseZoom,
      factor: factor,
      dist: dist,
      distance: dist,
      tx: tx,
      ty: ty,
      transform: { x: tx, y: ty, scale: viewScale },
      mapW: mapW,
      mapH: mapH,
      screenFocusX: screenFocusX,
      screenFocusY: screenFocusY,
      phase: phase,
      localMs: local,
      legIndex: legIndex,
      legProgress: legProgress,
      readProgress: readProgress,
      transition: transition,
      easing: transition === "none" ? "none" : CAMERA_EASE,
      durationMs: CAMERA_DURATION_MS,
      ease: transition === "none" ? 0 : cubicBezierEase(clamp(Math.max(0, local - travelMs) / CAMERA_DURATION_MS, 0, 1))
    };
  }

  function cameraAt() {
    var args = normalizeCameraArgs(arguments);
    var opts = args.options || {};
    var scene = args.scene;
    var localMs = args.localMs;
    var previousScene = null;
    var sceneIndex = -1;
    var scenes = args.scenes;

    if (!scene && scenes && scenes.length) {
      var timeline = finiteNumber(args.timeMs, 0);
      if (opts.includeIntro) {
        timeline = Math.max(0, timeline - INTRO_HOLD_MS);
      }
      var located = locateAt(scenes, timeline);
      if (located) {
        scene = located.scene;
        localMs = located.localMs;
        sceneIndex = located.sceneIndex;
      }
    } else if (scene && scenes && scenes.length) {
      for (var j = 0; j < scenes.length; j += 1) {
        if (scenes[j] === scene || (scenes[j].year === scene.year && scenes[j].start === scene.start)) {
          sceneIndex = j;
          previousScene = j > 0 ? scenes[j - 1] : null;
          break;
        }
      }
    } else if (scene && scene.start != null && scene.index != null) {
      sceneIndex = scene.index;
      if (sceneIndex > 0 && isObject(scene.previous)) previousScene = scene.previous;
    }
    if (!scene) {
      return {
        year: YEAR_MIN,
        x: CITY_COORDS["金华"][0],
        y: CITY_COORDS["金华"][1],
        z: BASE_ZOOMS.early,
        zoom: BASE_ZOOMS.early,
        scale: BASE_ZOOMS.early,
        baseZoom: BASE_ZOOMS.early,
        phase: "idle",
        transition: "none",
        durationMs: CAMERA_DURATION_MS,
        easing: "none"
      };
    }
    if (previousScene == null && sceneIndex > 0 && scenes && scenes[sceneIndex - 1]) {
      previousScene = scenes[sceneIndex - 1];
    }
    if (sceneIndex > 0) localMs = finiteNumber(localMs, 0);
    else localMs = finiteNumber(localMs, 0);
    return cameraFromScene(scene, localMs, previousScene, args.viewport, opts);
  }

  function cameraTarget(scene, localMs, options) {
    return cameraAt(scene, localMs, options);
  }

  function clampZoom(value) {
    return clamp(finiteNumber(value, 1), PAUSE_ZOOM_MIN, PAUSE_ZOOM_MAX);
  }

  function clampPan(value, limit) {
    var bound = limit == null ? PAN_BOUNDARY_PX : Math.abs(finiteNumber(limit, PAN_BOUNDARY_PX));
    return clamp(finiteNumber(value, 0), -bound, bound);
  }

  function zoomAtPoint(view, cursorX, cursorY, nextZoom) {
    var current = isObject(view) ? view : {};
    var oldZoom = finiteNumber(current.zoom != null ? current.zoom : current.z, 1);
    var baseScale = finiteNumber(current.baseScale, 0);
    var scale = finiteNumber(current.scale, 0);
    if (!(scale > 0)) scale = baseScale > 0 ? baseScale * oldZoom : oldZoom;
    if (!(baseScale > 0)) baseScale = scale / (oldZoom || 1);
    var newZoom = clampZoom(nextZoom);
    var nextScale = baseScale * newZoom;
    var tx = finiteNumber(current.tx, 0);
    var ty = finiteNumber(current.ty, 0);
    var cx = finiteNumber(cursorX, 0);
    var cy = finiteNumber(cursorY, 0);
    var worldX = (cx - tx) / scale;
    var worldY = (cy - ty) / scale;
    return {
      zoom: newZoom,
      scale: nextScale,
      tx: cx - worldX * nextScale,
      ty: cy - worldY * nextScale,
      worldX: worldX,
      worldY: worldY
    };
  }

  function panBy(current, dx, dy, limit) {
    var view = isObject(current) ? current : {};
    return {
      tx: clampPan(finiteNumber(view.tx, 0) + finiteNumber(dx, 0), limit),
      ty: clampPan(finiteNumber(view.ty, 0) + finiteNumber(dy, 0), limit)
    };
  }

  var api = {
    YEAR_MIN: YEAR_MIN,
    YEAR_MAX: YEAR_MAX,
    INTRO_HOLD_MS: INTRO_HOLD_MS,
    LEG_MIN_MS: LEG_MIN_MS,
    LEG_MS_PER_PX: LEG_MS_PER_PX,
    READ_BASE_MS: READ_BASE_MS,
    READ_MS_PER_NOTE: READ_MS_PER_NOTE,
    READ_MIN_MS: READ_MIN_MS,
    READ_MAX_MS: READ_MAX_MS,
    NOTE_MAX: NOTE_MAX,
    CAMERA_DURATION_MS: CAMERA_DURATION_MS,
    CAMERA_EASE: CAMERA_EASE,
    CAMERA_EASE_POINTS: CAMERA_EASE_POINTS,
    FOCUS_X: FOCUS_X,
    FOCUS_Y: FOCUS_Y,
    SIDE_WIDTH: SIDE_WIDTH,
    TIMELINE_HEIGHT: TIMELINE_HEIGHT,
    WORLD_WIDTH: WORLD_WIDTH,
    WORLD_HEIGHT: WORLD_HEIGHT,
    TRAVEL_LONG_PX: TRAVEL_LONG_PX,
    TRAVEL_MID_PX: TRAVEL_MID_PX,
    TRAVEL_LONG_FACTOR: TRAVEL_LONG_FACTOR,
    TRAVEL_MID_FACTOR: TRAVEL_MID_FACTOR,
    TRAVEL_NEAR_FACTOR: TRAVEL_NEAR_FACTOR,
    TRAVEL_ZOOM_MIN: TRAVEL_ZOOM_MIN,
    TRAVEL_ZOOM_MAX: TRAVEL_ZOOM_MAX,
    PAUSE_ZOOM_MIN: PAUSE_ZOOM_MIN,
    PAUSE_ZOOM_MAX: PAUSE_ZOOM_MAX,
    PAN_BOUNDARY_PX: PAN_BOUNDARY_PX,
    BASE_ZOOMS: BASE_ZOOMS,
    CITY_COORDS: CITY_COORDS,
    EXTRA_COORDS: EXTRA_COORDS,
    ALIASES: ALIASES,
    IMPORTANT_CITIES: IMPORTANT_CITIES,
    CANONICAL_CITIES: CANONICAL_CITIES,
    canonicalName: canonicalName,
    projectCity: projectCity,
    distanceBetween: distanceBetween,
    baseZoomFor: baseZoomFor,
    baseZoomAt: baseZoomFor,
    distanceZoomFactor: distanceZoomFactor,
    travelZoomFor: travelZoomFor,
    residenceFor: residenceFor,
    residenceOf: residenceFor,
    buildScenes: buildScenes,
    buildOffsets: buildOffsets,
    computeOffsets: buildOffsets,
    sceneDuration: sceneDuration,
    findSceneIndexAt: findSceneIndexAt,
    findSceneAt: findSceneAt,
    locateAt: locateAt,
    clockAt: clockAt,
    cubicBezierEase: cubicBezierEase,
    easeCamera: cubicBezierEase,
    cameraAt: cameraAt,
    cameraTarget: cameraTarget,
    clampZoom: clampZoom,
    clampPan: clampPan,
    zoomAtPoint: zoomAtPoint,
    panBy: panBy
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
  if (global) {
    global.HBHMapClock = api;
    global.HBH = global.HBH || {};
    global.HBH.mapClock = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
