/* Integrated full-bleed life map screen: ancient map, clock, cities, routes, notes and leaders. */
(function (global) {
  "use strict";

  function loadDep(file, globalKey) {
    if (typeof module !== "undefined" && module.exports && typeof require === "function") {
      try {
        return require("./" + file);
      } catch (error) {
        /* fall through to browser globals */
      }
    }
    return global && global[globalKey] ? global[globalKey] : null;
  }

  var Clock = loadDep("map_clock.js", "HBHMapClock");
  var Routes = loadDep("map_routes.js", "HBHMapRoutes");
  var Notes = loadDep("map_notes.js", "HBHMapNotes");

  if (!Clock || !Routes || !Notes) {
    throw new Error("map.js requires map_clock.js, map_routes.js and map_notes.js");
  }

  var YEAR_MIN = Clock.YEAR_MIN;
  var YEAR_MAX = Clock.YEAR_MAX;
  var INTRO_HOLD_MS = Clock.INTRO_HOLD_MS;
  var WORLD_WIDTH = Clock.WORLD_WIDTH;
  var WORLD_HEIGHT = Clock.WORLD_HEIGHT;
  var SIDE_WIDTH = Clock.SIDE_WIDTH;
  var TIMELINE_HEIGHT = Clock.TIMELINE_HEIGHT;
  var PAUSE_ZOOM_MIN = Clock.PAUSE_ZOOM_MIN;
  var PAUSE_ZOOM_MAX = Clock.PAUSE_ZOOM_MAX;
  var PAN_BOUNDARY_PX = Clock.PAN_BOUNDARY_PX;
  var SVG_NS = "http://www.w3.org/2000/svg";
  var MAP_IMAGE = "../assets/maps/china_1892_liumingjie_2560.jpg";
  var MAP_TITLE = "清光绪十八年古今地舆全图";
  var MAP_YEAR = 1892;
  var TIMELINE_TICKS = Object.freeze([1865, 1873, 1886, 1907, 1912, 1928, 1937, 1948, 1955]);
  var PERIOD_BANDS = Object.freeze([
    Object.freeze({ name: "徽州／金华", start: 1865, end: 1907 }),
    Object.freeze({ name: "上海", start: 1907, end: 1937 }),
    Object.freeze({ name: "北平", start: 1937, end: 1948 }),
    Object.freeze({ name: "杭州", start: 1948, end: 1955 })
  ]);
  var NOTE_PRIORITY = Object.freeze({ "地": 0, "友": 1, "作": 2, "世": 3 });

  var MAP_CSS = [
    "#map{background:var(--shadow1,#D8CBAF)}",
    "#map .map-world{position:absolute;left:0;top:0;width:2400px;height:1400px;transform-origin:0 0;will-change:transform;overflow:hidden}",
    "#map .map-base{position:absolute;left:0;top:0;width:2400px;height:1400px;display:block;object-fit:fill;opacity:.34;filter:sepia(.52) saturate(.58) contrast(.72) brightness(.92);mix-blend-mode:multiply;pointer-events:none;user-select:none}",
    "#map .map-svg{position:absolute;left:0;top:0;width:100%;height:100%;overflow:visible;pointer-events:none}",
    "#map .map-veil{position:absolute;inset:0;z-index:7;pointer-events:none;background:radial-gradient(ellipse at 42% 42%,rgba(244,241,234,.18),rgba(239,231,216,.10) 46%,rgba(216,203,175,.04) 76%,transparent 100%)}",
    "#map .map-title{position:absolute;left:58px;top:42px;width:265px;z-index:10;pointer-events:none;background:transparent;border:0;box-shadow:none;text-shadow:0 0 3px rgba(244,241,234,.92),0 1px 0 rgba(244,241,234,.72)}",
    "#map .map-title .map-eyebrow{font-size:11.5px;letter-spacing:.3em;color:#A92B22;font-weight:700;margin-bottom:8px}",
    "#map .map-title h1{margin:0 0 6px;font-family:'Noto Serif SC','Source Han Serif SC','Songti SC','SimSun',serif;font-size:48px;line-height:1.06;letter-spacing:.04em;font-weight:800;color:#221B12}",
    "#map .map-title h1 .red{color:#A92B22}",
    "#map .map-title .map-dates{font-family:Georgia,'Times New Roman',serif;font-size:16px;letter-spacing:.12em;color:#3A2E22;margin-bottom:12px}",
    "#map .map-legend{list-style:none;padding:0;margin:0;font-size:12px;line-height:1.8;color:#3A2E22}",
    "#map .map-legend li{display:flex;align-items:center;gap:8px;white-space:nowrap}",
    "#map .legend-line{display:inline-block;width:34px;height:0;border-top:3px solid #9A3B25;border-radius:2px}",
    "#map .legend-line.cyan{border-top:2px solid #2D6670}",
    "#map .map-seal{position:absolute;left:0;top:222px;width:44px;height:44px;display:flex;align-items:center;justify-content:center;font-family:'KaiTi','STKaiti',serif;font-size:24px;font-weight:700;color:#A92B22;border:2px solid #A92B22;border-radius:3px;background:rgba(244,241,234,.24);transform:rotate(-6deg);line-height:1}",
    "#map .map-headline{position:absolute;right:364px;top:18px;z-index:12;pointer-events:none;text-align:right;max-width:420px}",
    "#map .map-year{font-family:Georgia,'Times New Roman',serif;font-size:60px;line-height:.95;font-weight:800;color:#A92B22;letter-spacing:.02em}",
    "#map .map-residence{font-size:14px;font-weight:700;color:#221B12;margin-top:4px}",
    "#map .map-subtitle{margin:5px 0 0;font-size:23px;font-weight:800;line-height:1.3;color:#221B12;text-shadow:0 0 3px rgba(244,241,234,.92)}",
    "#map .map-side{position:absolute;right:0;top:0;bottom:92px;width:340px;z-index:25;display:flex;flex-direction:column;background:linear-gradient(180deg,rgba(244,241,234,.94),rgba(239,231,216,.92) 58%,rgba(230,207,170,.9));border-left:1px solid rgba(58,46,34,.16);box-shadow:-14px 0 30px rgba(58,46,34,.13);box-sizing:border-box}",
    "#map .map-side-head{padding:22px 22px 12px;border-bottom:1px solid rgba(58,46,34,.16)}",
    "#map .map-side-head .side-kicker{font-size:11px;letter-spacing:.22em;color:#9A3B25;font-weight:700;margin-bottom:6px}",
    "#map .map-side-head h2{margin:0;font-family:'Noto Serif SC','Source Han Serif SC','Songti SC','SimSun',serif;font-size:23px;line-height:1.25;color:#221B12;letter-spacing:.02em}",
    "#map .map-side-head .side-summary{margin:6px 0 0;font-size:11.5px;line-height:1.6;color:#5A4F40}",
    "#map .map-notes{flex:1 1 auto;min-height:0;overflow-y:auto;overscroll-behavior:contain;padding:8px 20px 24px;outline:none}",
    "#map .map-notes .note{position:relative;display:flex;gap:10px;align-items:flex-start;padding:12px 0 10px;border-bottom:1px solid rgba(90,79,64,.18);box-sizing:border-box;cursor:pointer}",
    "#map .map-notes .note .tag{flex:0 0 28px;width:28px;height:28px;display:flex;align-items:center;justify-content:center;border-bottom:2px solid #A92B22;color:#A92B22;font-weight:800;font-size:14px}",
    "#map .map-notes .note .note-body{display:flex;flex-direction:column;gap:3px;min-width:0}",
    "#map .map-notes .note .note-body b{font-size:14px;line-height:1.35;color:#15120E}",
    "#map .map-notes .note .note-body span{font-size:12px;line-height:1.6;color:#3A2E22}",
    "#map .city-note{display:flex;gap:10px;align-items:flex-start;padding:10px 0;border-bottom:1px solid rgba(90,79,64,.18);cursor:pointer}",
    "#map .city-note .city-note-year{flex:0 0 42px;font-family:Georgia,'Times New Roman',serif;font-size:13px;font-weight:700;color:#A92B22;padding-top:2px}",
    "#map .city-note .tag{flex:0 0 24px;width:24px;height:24px;font-size:12px;border-bottom:2px solid #A92B22;color:#A92B22;display:flex;align-items:center;justify-content:center;font-weight:800}",
    "#map .city-note .city-note-body{display:flex;flex-direction:column;gap:2px;min-width:0}",
    "#map .city-note .city-note-body b{font-size:13px;color:#15120E;line-height:1.35}",
    "#map .city-note .city-note-body span{font-size:11.5px;line-height:1.55;color:#3A2E22}",
    "#map .city-empty{padding:18px 0;font-size:12px;color:#5A4F40}",
    "#map .map-lines{position:absolute;left:0;top:0;width:100%;height:100%;z-index:29;pointer-events:none;overflow:visible}",
    "#map .map-timeline{position:absolute;left:0;right:0;bottom:0;height:92px;z-index:24;background:linear-gradient(180deg,rgba(244,241,234,.9),rgba(230,207,170,.88));border-top:1px solid rgba(58,46,34,.18);box-sizing:border-box;user-select:none;touch-action:none}",
    "#map .timeline-track{position:absolute;left:28px;right:28px;top:38px;height:14px;border-bottom:1px solid rgba(58,46,34,.35)}",
    "#map .timeline-band{position:absolute;top:0;height:10px;border-radius:1px;opacity:.55}",
    "#map .timeline-band.active{opacity:.9;background:#A92B22!important}",
    "#map .timeline-progress{position:absolute;left:28px;right:28px;top:56px;height:3px;background:rgba(90,79,64,.18)}",
    "#map .timeline-progress-fill{height:3px;width:0;background:#A92B22}",
    "#map .timeline-tick{position:absolute;top:18px;font-family:Georgia,'Times New Roman',serif;font-size:11px;color:#3A2E22;transform:translateX(-50%);pointer-events:auto;cursor:pointer}",
    "#map .map-pause{position:absolute;right:364px;bottom:108px;z-index:35;border:0;border-bottom:1px solid #3A2E22;border-radius:0;background:transparent;color:#3A2E22;font-family:'Noto Serif SC','Source Han Serif SC','Songti SC','SimSun',serif;font-size:13px;font-weight:700;padding:2px 0;cursor:pointer;line-height:1.4}",
    "#map .map-pause:hover{color:#A92B22;border-bottom-color:#A92B22}",
    "#map .map-detail{display:none;position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:min(560px,78vw);max-height:70vh;overflow:auto;z-index:60;background:#F4F1EA;border:1px solid rgba(58,46,34,.3);box-shadow:0 18px 48px rgba(35,28,18,.28);padding:24px 26px}",
    "#map .map-detail.open{display:block}",
    "#map .map-detail h2{margin:0 0 12px;font-family:'Noto Serif SC','Source Han Serif SC','Songti SC','SimSun',serif;font-size:22px;color:#221B12}",
    "#map .map-detail .detail-meta{font-size:11px;letter-spacing:.18em;color:#A92B22;font-weight:700;margin:0 0 10px}",
    "#map .map-detail .detail-raw{font-size:13px;line-height:1.9;color:#3A2E22;margin:0 0 12px}",
    "#map .map-detail .detail-source{font-size:11px;color:#5A4F40;margin:0}",
    "#map .map-detail .detail-close{position:absolute;right:12px;top:8px;border:0;background:transparent;font-size:20px;color:#5A4F40;cursor:pointer}",
    "#map .city-ring.pulse{animation:mapPulse 1.6s ease-in-out infinite}",
    "@keyframes mapPulse{0%,100%{opacity:1}50%{opacity:.38}}",
    "@media(max-width:1100px){#map .map-title{left:44px;top:34px}#map .map-headline{right:356px}}"
  ].join("\n");

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function clamp(value, min, max) {
    return Math.max(min, Math.min(max, value));
  }

  function clamp01(value) {
    var n = Number(value);
    if (!Number.isFinite(n)) return 0;
    return clamp(n, 0, 1);
  }

  function finite(value, fallback) {
    var n = Number(value);
    return Number.isFinite(n) ? n : fallback;
  }

  function normalizeYear(value) {
    return clamp(Math.trunc(finite(value, YEAR_MIN)), YEAR_MIN, YEAR_MAX);
  }

  function assertionError(message, actual, expected) {
    if (typeof module !== "undefined" && module.exports && typeof require === "function") {
      try {
        var nodeAssert = require("node:assert");
        return new nodeAssert.AssertionError({ message: message, actual: actual, expected: expected });
      } catch (error) {
        if (error && error.name === "AssertionError") return error;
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

  function defineHidden(target, key, value) {
    Object.defineProperty(target, key, {
      value: value,
      enumerable: false,
      configurable: true,
      writable: true
    });
    return target;
  }

  function resolveSources(options) {
    var opts = isObject(options) ? options : {};
    var journey = opts.journey || opts.data || opts.lifeJourney ||
      (global && global.LIFE_JOURNEY) || {};
    var candidate = isObject(opts.sources) ? opts.sources : {};
    return {
      lifeJourney: journey,
      river: opts.river || candidate.river || candidate.HBH_RIVER ||
        (global && global.HBH_RIVER) || null,
      overview: opts.overview || candidate.overview || candidate.HBH_OVERVIEW ||
        (global && global.HBH_OVERVIEW) || null,
      brush: opts.brush || candidate.brush || candidate.HBH_BRUSH ||
        (global && global.HBH_BRUSH) || null,
      events: opts.events || candidate.events || null,
      interactions: opts.interactions || candidate.interactions || null,
      artworks: opts.artworks || candidate.artworks || null
    };
  }

  function buildNoteCache(journey, sources) {
    var cache = {};
    var combined = Object.assign({}, sources, { lifeJourney: journey });
    for (var year = YEAR_MIN; year <= YEAR_MAX; year += 1) {
      cache[year] = Notes.buildNotes(year, combined, {});
    }
    defineHidden(cache, "totalNotes", Object.keys(cache).reduce(function (sum, key) {
      return sum + (Array.isArray(cache[key]) ? cache[key].length : 0);
    }, 0));
    return cache;
  }

  function buildScenesWithNotes(journey, options) {
    var opts = isObject(options) ? options : {};
    var sources = resolveSources(opts);
    var noteCache = opts.noteCache || buildNoteCache(opts.journey || journey, sources);
    var scenes = Clock.buildScenes(opts.journey || journey, {
      noteCount: function (year) {
        return Array.isArray(noteCache[year]) ? noteCache[year].length : 0;
      }
    });
    defineHidden(scenes, "noteCache", noteCache);
    return scenes;
  }

  function parseViewport(value) {
    var source = isObject(value) ? value : {};
    var width = finite(source.width != null ? source.width
      : (source.innerWidth != null ? source.innerWidth
        : (source.clientWidth != null ? source.clientWidth : 1440)), 1440);
    var height = finite(source.height != null ? source.height
      : (source.innerHeight != null ? source.innerHeight
        : (source.clientHeight != null ? source.clientHeight : 900)), 900);
    if (Array.isArray(value)) {
      width = finite(value[0], 1440);
      height = finite(value[1], 900);
    }
    return {
      width: width,
      height: height,
      mapW: source.mapW != null ? finite(source.mapW, Math.max(0, width - SIDE_WIDTH))
        : Math.max(0, width - SIDE_WIDTH),
      mapH: source.mapH != null ? finite(source.mapH, Math.max(0, height - TIMELINE_HEIGHT))
        : Math.max(0, height - TIMELINE_HEIGHT)
    };
  }

  function projectPoint(view, x, y) {
    var v = isObject(view) ? view : { scale: 1, tx: 0, ty: 0 };
    var scale = finite(v.scale, finite(v.baseScale, 1) * finite(v.zoom, 1));
    return {
      x: finite(x, 0) * scale + finite(v.tx, finite(v.ox, 0)),
      y: finite(y, 0) * scale + finite(v.ty, finite(v.oy, 0))
    };
  }

  function cityScreenPoint(cityName, view, journey) {
    var aliasMap = Routes.buildAliasMap(journey || {});
    var canonical = Routes.normalizeCityName(cityName, aliasMap);
    var raw = Routes.CITY_COORDS[canonical];
    if (!raw) return null;
    return projectPoint(view, raw[0], raw[1]);
  }

  function timelineYearAt(fraction) {
    var f = clamp01(fraction);
    var value = YEAR_MIN + f * (YEAR_MAX - YEAR_MIN);
    if (value >= YEAR_MAX) return { year: YEAR_MAX, yearFrac: 1 };
    var year = Math.floor(value);
    return { year: year, yearFrac: clamp01(value - year) };
  }

  function visibleCountFor(clock, totalNotes, scene) {
    var total = Math.max(0, Math.min(5, finite(totalNotes, 0)));
    if (!clock) return total;
    if (clock.phase === "travel") {
      var arrived = 0;
      var legs = scene && Array.isArray(scene.legs) ? scene.legs : [];
      for (var i = 0; i < legs.length; i += 1) {
        if (i < clock.legIndex) arrived += 1;
        else if (i === clock.legIndex && finite(clock.legProgress, 0) >= 1) arrived += 1;
      }
      return Math.min(total, arrived);
    }
    var legCount = scene && Array.isArray(scene.legs) ? scene.legs.length : 0;
    var base = Math.min(total, legCount);
    if (total <= base) return total;
    var progress = clamp01(clock.readProgress);
    if (progress >= 1 - 1e-5) return total;
    var extra = Math.floor(progress * (total - base));
    return Math.min(total, base + extra);
  }

  function buildMapFrame(journey, options) {
    var opts = isObject(options) ? options : {};
    var data = isObject(journey) ? journey : {};
    var sources = resolveSources(Object.assign({}, opts, { journey: data }));
    var year = normalizeYear(opts.year);
    var yearFrac = opts.yearFrac != null ? clamp01(opts.yearFrac) : 1;
    var viewport = parseViewport(opts.viewport || { width: opts.width || 1440, height: opts.height || 900 });
    var noteCache = opts.noteCache || (opts.scenes && opts.scenes.noteCache) || buildNoteCache(data, sources);
    var scenes = opts.scenes || buildScenesWithNotes(data, {
      journey: data,
      sources: sources,
      noteCache: noteCache
    });
    var scene = scenes[year - YEAR_MIN];
    invariant(scene, "missing map scene for year " + year);
    var localMs = opts.localMs != null
      ? clamp(finite(opts.localMs, 0), 0, Math.max(0, scene.dur - 1e-6))
      : clamp(scene.travelMs + scene.readMs * yearFrac, 0, Math.max(0, scene.dur - 1e-6));
    var clock = Clock.locateAt(scenes, scene.start + localMs);
    var residence = Clock.residenceFor(data, year);
    var cityId = opts.cityId != null ? String(opts.cityId) : (opts.selectedCity != null ? String(opts.selectedCity) : null);
    if (cityId) {
      var aliasMap = Routes.buildAliasMap(data);
      cityId = Routes.normalizeCityName(cityId, aliasMap) || null;
      if (!Routes.CITY_COORDS[cityId]) cityId = null;
    }
    var cityMode = Boolean(cityId);
    var cities = Routes.buildCities(data, {
      year: year,
      selectedCity: cityId,
      currentCity: cityMode ? cityId : residence
    });
    var dotInfo = null;
    if (clock && clock.phase === "travel" && clock.leg) {
      dotInfo = {
        from: clock.leg.from || residence,
        activeDest: clock.leg.to || clock.leg.place,
        legP: clock.legProgress
      };
    }
    var routeFrac = opts.yearFrac != null
      ? yearFrac
      : (localMs >= scene.travelMs ? 1 : clamp(localMs / Math.max(1, scene.dur), 0, 1));
    var routes = Routes.buildRoutes(data, {
      year: year,
      yearFrac: routeFrac,
      dotInfo: dotInfo
    });
    routes.residence = residence;
    var camera = Clock.cameraAt(scenes, scene.start + localMs, {
      width: viewport.width,
      height: viewport.height,
      mapW: viewport.mapW,
      mapH: viewport.mapH
    });
    var baseView = {
      zoom: camera.zoom,
      baseScale: camera.baseScale,
      scale: camera.scale,
      tx: camera.tx,
      ty: camera.ty
    };
    var view = opts.view ? {
      zoom: clamp(finite(opts.view.zoom, baseView.zoom), PAUSE_ZOOM_MIN, PAUSE_ZOOM_MAX),
      baseScale: finite(opts.view.baseScale, baseView.baseScale),
      scale: finite(opts.view.scale, baseView.scale),
      tx: finite(opts.view.tx, baseView.tx),
      ty: finite(opts.view.ty, baseView.ty)
    } : baseView;
    var notes = Array.isArray(opts.notes) ? opts.notes.slice(0, 5)
      : (Array.isArray(noteCache[year]) ? noteCache[year] : Notes.buildNotes(year, sources, {}));
    var visibleCount = opts.visibleCount != null
      ? clamp(Math.trunc(finite(opts.visibleCount, 0)), 0, notes.length)
      : (cityMode ? 0 : visibleCountFor(clock, notes.length, scene));
    var visibleNotes = cityMode ? [] : notes.slice(0, visibleCount);

    return {
      year: year,
      yearFrac: yearFrac,
      routeFrac: routeFrac,
      residence: residence,
      displayResidence: Routes.displayPlace(residence),
      age: year - YEAR_MIN + 1,
      noteN: notes.length,
      phase: clock ? clock.phase : "read",
      localMs: localMs,
      scene: scene,
      scenes: scenes,
      clock: clock,
      viewport: viewport,
      mapW: viewport.mapW,
      mapH: viewport.mapH,
      camera: camera,
      baseView: baseView,
      view: view,
      cityId: cityId,
      cityMode: cityMode,
      cities: cities,
      routes: routes,
      dotInfo: dotInfo,
      notes: notes,
      visibleCount: visibleCount,
      visibleNotes: visibleNotes,
      noteCache: noteCache,
      title: {
        eyebrow: "小眉年谱 · 数字人文",
        name: "黄宾虹",
        subject: "生命舆图",
        dates: "1865—1955",
        mapTitle: MAP_TITLE,
        mapYear: MAP_YEAR,
        image: MAP_IMAGE
      }
    };
  }

  function collectCityHistory(cityName, input, options) {
    var opts = isObject(options) ? options : {};
    var journey = isObject(input) && input.lifeJourney
      ? input.lifeJourney
      : (opts.journey || resolveSources(opts).lifeJourney);
    var sources = resolveSources(Object.assign({}, opts, { journey: journey }));
    var aliasMap = Routes.buildAliasMap(journey || {});
    var city = Routes.normalizeCityName(cityName, aliasMap);
    if (!Routes.CITY_COORDS[city]) return [];
    var noteCache = opts.noteCache || buildNoteCache(journey, sources);
    var rows = [];
    var seen = new Set();
    function add(note) {
      if (!note || note.city !== city) return;
      var body = String(note.body || "").trim();
      if (!body) return;
      var key = String(note.year) + "\u0000" + String(note.tag) + "\u0000" + body;
      if (seen.has(key)) return;
      seen.add(key);
      rows.push({
        tag: note.tag || "地",
        city: city,
        year: Number(note.year),
        title: note.title || "",
        body: body,
        raw: note.raw || body,
        source: note.source || "map"
      });
    }
    for (var year = YEAR_MIN; year <= YEAR_MAX; year += 1) {
      var list = Array.isArray(noteCache[year]) ? noteCache[year] : Notes.buildNotes(year, sources, {});
      list.forEach(function (note) {
        if (note && note.city === city) add(note);
      });
    }
    (journey.travels || []).forEach(function (travel) {
      if (!travel) return;
      var place = Routes.normalizeCityName(travel.place, aliasMap);
      if (place !== city) return;
      var y = Number(travel.year);
      if (!Number.isFinite(y)) return;
      var text = y + " 年游" + Routes.displayPlace(city) + "。";
      add({ tag: "地", city: city, year: y, title: Routes.displayPlace(city) + "｜游历", body: text, raw: text, source: "travel" });
    });
    (journey.residences || []).forEach(function (residence) {
      if (!residence) return;
      var place = Routes.normalizeCityName(residence.place, aliasMap);
      if (place !== city) return;
      var y = Number(residence.year);
      if (!Number.isFinite(y)) return;
      var text = y + " 年居" + Routes.displayPlace(city) + "。";
      add({ tag: "地", city: city, year: y, title: Routes.displayPlace(city) + "｜居所", body: text, raw: text, source: "residence" });
    });
    (journey.moves || []).forEach(function (move) {
      if (!move) return;
      var to = Routes.normalizeCityName(move.to, aliasMap);
      if (to !== city) return;
      var from = Routes.normalizeCityName(move.from, aliasMap);
      var y = Number(move.year);
      if (!Number.isFinite(y)) return;
      var text = y + " 年自" + Routes.displayPlace(from || "金华") + "迁居" + Routes.displayPlace(city) + "。";
      add({ tag: "地", city: city, year: y, title: Routes.displayPlace(city) + "｜迁居", body: text, raw: text, source: "move" });
    });
    rows.sort(function (left, right) {
      if (left.year !== right.year) return left.year - right.year;
      var rankLeft = NOTE_PRIORITY[left.tag] == null ? 9 : NOTE_PRIORITY[left.tag];
      var rankRight = NOTE_PRIORITY[right.tag] == null ? 9 : NOTE_PRIORITY[right.tag];
      if (rankLeft !== rankRight) return rankLeft - rankRight;
      return left.body < right.body ? -1 : left.body > right.body ? 1 : 0;
    });
    rows.forEach(function (row, index) { row.index = index; });
    return rows;
  }

  function validateMapResult(result, options) {
    var opts = isObject(options) ? options : {};
    invariant(isObject(result), "map result must be an object");
    var year = Number(result.year);
    invariant(Number.isInteger(year) && year >= YEAR_MIN && year <= YEAR_MAX,
      "map year must be an integer in 1865..1955", result.year);
    invariant(typeof result.residence === "string" && result.residence.length > 0,
      "map residence missing", result.residence);
    if (opts.journey) {
      var expectedResidence = Clock.residenceFor(opts.journey, year);
      invariant(result.residence === expectedResidence,
        "map residence must match journey year", result.residence, expectedResidence);
    }
    invariant(isObject(result.cities), "map cities missing");
    Routes.validateCities(result.cities);
    invariant(isObject(result.routes), "map routes missing");
    Routes.validateRoutes(result.routes);
    invariant(Array.isArray(result.notes), "map notes must be an array");
    Notes.validateNotes(result.notes, { year: year });
    invariant(Array.isArray(result.visibleNotes), "visible notes must be an array");
    invariant(result.visibleNotes.length === Number(result.visibleCount),
      "visible note count mismatch", result.visibleNotes.length, result.visibleCount);
    invariant(result.visibleNotes.length <= result.notes.length,
      "visible notes cannot exceed year notes");
    if (result.cityMode) {
      invariant(result.visibleNotes.length === 0,
        "city mode must clear annual visible notes", result.visibleNotes.length);
    }
    invariant(isObject(result.camera), "map camera missing");
    var view = isObject(result.view) ? result.view : result.camera;
    var zoom = finite(view.zoom, NaN);
    invariant(Number.isFinite(zoom) && zoom >= PAUSE_ZOOM_MIN - 1e-9 && zoom <= PAUSE_ZOOM_MAX + 1e-9,
      "map zoom must stay in [0.72, 2.45]", zoom);
    var scale = finite(view.scale, finite(view.baseScale, 1) * zoom);
    invariant(Number.isFinite(scale) && scale > 0, "map view scale must be positive", scale);
    invariant(Number.isFinite(Number(view.tx)) && Number.isFinite(Number(view.ty)),
      "map view translation must be finite", [view.tx, view.ty]);
    invariant(result.viewport && Number(result.viewport.mapW) === Number(result.mapW) &&
      Number(result.viewport.mapH) === Number(result.mapH),
      "map viewport dimensions mismatch");
    invariant(Number(result.viewport.mapW) === Math.max(0, Number(result.viewport.width) - SIDE_WIDTH),
      "mapW must equal viewport width minus 340px");
    invariant(Number(result.viewport.mapH) === Math.max(0, Number(result.viewport.height) - TIMELINE_HEIGHT),
      "mapH must equal viewport height minus 92px");
    if (opts.leaders) {
      Notes.validateLeaders(opts.leaders, {
        expectedCount: result.visibleNotes.length,
        targets: opts.targets
      });
    }
    return true;
  }

  function ensureStyles(doc) {
    if (!doc) return;
    var existing = typeof doc.getElementById === "function" ? doc.getElementById("hbh-map-style") : null;
    if (existing) return;
    var style = doc.createElement("style");
    style.id = "hbh-map-style";
    style.textContent = MAP_CSS;
    if (doc.head && typeof doc.head.appendChild === "function") doc.head.appendChild(style);
  }

  function clearElement(element) {
    if (!element) return;
    if (typeof element.replaceChildren === "function") {
      element.replaceChildren();
      return;
    }
    if ("innerHTML" in element) {
      element.innerHTML = "";
      if (Array.isArray(element.children)) element.children.length = 0;
      return;
    }
    if (Array.isArray(element.children)) element.children.length = 0;
  }

  function createElement(doc, tag, id, className) {
    var element = doc.createElement(tag);
    if (id) {
      element.id = id;
      if (typeof element.setAttribute === "function") element.setAttribute("id", id);
    }
    if (className) {
      element.className = className;
      if (element.classList && typeof element.classList.add === "function") {
        className.split(/\s+/).filter(Boolean).forEach(function (name) {
          element.classList.add(name);
        });
      }
    }
    return element;
  }

  function createSvg(doc, tag, attrs) {
    var element = typeof doc.createElementNS === "function"
      ? doc.createElementNS(SVG_NS, tag) : doc.createElement(tag);
    if (attrs && typeof element.setAttribute === "function") {
      Object.keys(attrs).forEach(function (key) {
        if (attrs[key] != null) element.setAttribute(key, String(attrs[key]));
      });
    }
    return element;
  }

  function appendChild(parent, child) {
    if (!parent || !child) return child;
    if (typeof parent.appendChild === "function") parent.appendChild(child);
    else if (Array.isArray(parent.children)) parent.children.push(child);
    return child;
  }

  function findById(root, id) {
    if (!root) return null;
    if (root.id === id) return root;
    if (typeof root.querySelector === "function") {
      try {
        var hit = root.querySelector("#" + id);
        if (hit) return hit;
      } catch (error) {
        /* ignore selector limitations */
      }
    }
    if (Array.isArray(root.children)) {
      for (var i = 0; i < root.children.length; i += 1) {
        var found = findById(root.children[i], id);
        if (found) return found;
      }
    }
    return null;
  }

  function getById(doc, root, id) {
    if (doc && typeof doc.getElementById === "function") {
      var found = doc.getElementById(id);
      if (found) return found;
    }
    return findById(root, id);
  }

  function ensureElement(doc, root, parent, tag, id, className) {
    var existing = getById(doc, root, id);
    if (existing) return existing;
    var el = createElement(doc, tag, id, className);
    appendChild(parent || root, el);
    return el;
  }

  function setText(element, text) {
    if (element) element.textContent = String(text == null ? "" : text);
  }

  function on(element, type, handler, options) {
    if (!element || typeof element.addEventListener !== "function") return;
    element.addEventListener(type, handler, options);
  }

  function ensureShell(doc, root, viewport) {
    if (!root) root = doc.getElementById("map") || doc.body;
    if (!root) return null;
    if (!root.id) root.id = "map";
    if (root.classList && typeof root.classList.add === "function") root.classList.add("screen");
    ensureStyles(doc);

    var world = ensureElement(doc, root, root, "div", "world", "map-world");
    world.style.position = "absolute";
    world.style.width = WORLD_WIDTH + "px";
    world.style.height = WORLD_HEIGHT + "px";
    world.style.transformOrigin = "0 0";

    var image = getById(doc, world, "map-base");
    if (!image) {
      image = createElement(doc, "img", "map-base", "map-base");
      appendChild(world, image);
    }
    if (typeof image.setAttribute === "function") {
      image.setAttribute("src", MAP_IMAGE);
      image.setAttribute("alt", MAP_TITLE + "（1892）");
      image.setAttribute("data-year", String(MAP_YEAR));
      image.setAttribute("data-map-year", String(MAP_YEAR));
    }
    image.src = MAP_IMAGE;
    image.alt = MAP_TITLE + "（1892）";
    image.width = WORLD_WIDTH;
    image.height = WORLD_HEIGHT;
    image.style.opacity = "0.34";
    image.style.filter = "sepia(.52) saturate(.58) contrast(.72) brightness(.92)";
    image.style.mixBlendMode = "multiply";

    var svg = getById(doc, world, "map-svg");
    if (!svg) {
      svg = createSvg(doc, "svg", {
        id: "map-svg",
        class: "map map-svg",
        viewBox: "0 0 " + WORLD_WIDTH + " " + WORLD_HEIGHT,
        width: String(WORLD_WIDTH),
        height: String(WORLD_HEIGHT),
        "aria-label": "清光绪十八年古今地舆全图与生命舆图"
      });
      appendChild(world, svg);
    }
    var defs = typeof svg.querySelector === "function" ? svg.querySelector("defs") : null;
    if (!defs) {
      defs = createSvg(doc, "defs", {});
      appendChild(svg, defs);
    }
    var citiesLayer = getById(doc, svg, "cities");
    if (!citiesLayer) {
      citiesLayer = createSvg(doc, "g", { id: "cities", class: "city-layer" });
      appendChild(svg, citiesLayer);
    }
    var routesLayer = getById(doc, svg, "routes");
    if (!routesLayer) {
      routesLayer = createSvg(doc, "g", { id: "routes", class: "route-layer" });
      appendChild(svg, routesLayer);
    }

    var veil = ensureElement(doc, root, root, "div", "map-veil", "map-veil");

    var title = ensureElement(doc, root, root, "header", "map-title", "map-title");
    clearElement(title);
    var eyebrow = createElement(doc, "div", null, "map-eyebrow");
    eyebrow.textContent = "小眉年谱 · 数字人文";
    appendChild(title, eyebrow);
    var h1 = createElement(doc, "h1");
    var redName = createElement(doc, "span", null, "red");
    redName.textContent = "黄宾虹";
    var subject = createElement(doc, "span");
    subject.textContent = " 生命舆图";
    appendChild(h1, redName);
    appendChild(h1, subject);
    appendChild(title, h1);
    var dates = createElement(doc, "div", null, "map-dates");
    dates.textContent = "1865—1955";
    appendChild(title, dates);
    var legend = createElement(doc, "ul", null, "map-legend");
    var liRed = createElement(doc, "li");
    var swatchRed = createElement(doc, "span", null, "legend-line");
    appendChild(liRed, swatchRed);
    var textRed = createElement(doc, "span");
    textRed.textContent = "朱砂迁居主线：走过后留痕";
    appendChild(liRed, textRed);
    appendChild(legend, liRed);
    var liBlue = createElement(doc, "li");
    var swatchBlue = createElement(doc, "span", null, "legend-line cyan");
    appendChild(liBlue, swatchBlue);
    var textBlue = createElement(doc, "span");
    textBlue.textContent = "青线当年往返：只在该年点亮";
    appendChild(liBlue, textBlue);
    appendChild(legend, liBlue);
    appendChild(title, legend);
    var seal = createElement(doc, "div", "map-seal", "map-seal");
    seal.textContent = "虹";
    appendChild(title, seal);
    if (typeof title.setAttribute === "function") {
      title.setAttribute("data-map-year", String(MAP_YEAR));
      title.setAttribute("data-map-title", MAP_TITLE);
    }

    var headline = ensureElement(doc, root, root, "div", "map-headline", "map-headline");
    var yearEl = ensureElement(doc, headline, headline, "div", "map-year", "map-year");
    var residenceEl = ensureElement(doc, headline, headline, "div", "map-residence", "map-residence");
    var subtitleEl = ensureElement(doc, headline, headline, "p", "map-subtitle", "map-subtitle");

    var side = ensureElement(doc, root, root, "aside", "map-side", "map-side");
    var sideHead = ensureElement(doc, side, side, "div", "map-side-head", "map-side-head");
    clearElement(sideHead);
    var sideKicker = createElement(doc, "div", null, "side-kicker");
    sideKicker.textContent = "年谱记录 · 右栏";
    appendChild(sideHead, sideKicker);
    var sideTitle = createElement(doc, "h2", "map-side-title");
    appendChild(sideHead, sideTitle);
    var sideSummary = createElement(doc, "p", "map-side-summary", "side-summary");
    appendChild(sideHead, sideSummary);
    var notesBox = ensureElement(doc, side, side, "div", "map-notes", "map-notes");
    if (typeof notesBox.setAttribute === "function") notesBox.setAttribute("tabindex", "0");
    notesBox.style.overscrollBehavior = "contain";

    var timeline = ensureElement(doc, root, root, "div", "map-timeline", "map-timeline");
    if (timeline.children && !timeline.children.length) {
      var track = createElement(doc, "div", "timeline-track", "timeline-track");
      PERIOD_BANDS.forEach(function (band, index) {
        var f1 = (band.start - YEAR_MIN) / (YEAR_MAX - YEAR_MIN);
        var f2 = (band.end - YEAR_MIN) / (YEAR_MAX - YEAR_MIN);
        var segment = createElement(doc, "div", "timeline-band-" + index, "timeline-band");
        segment.style.left = (f1 * 100) + "%";
        segment.style.width = Math.max(0.5, (f2 - f1) * 100) + "%";
        segment.style.background = ["rgba(176,106,58,.72)", "rgba(63,94,110,.72)", "rgba(90,79,64,.62)", "rgba(156,75,67,.7)"][index];
        if (typeof segment.setAttribute === "function") {
          segment.setAttribute("data-band", band.name);
          segment.setAttribute("data-start", String(band.start));
          segment.setAttribute("data-end", String(band.end));
        }
        appendChild(track, segment);
      });
      TIMELINE_TICKS.forEach(function (tickYear) {
        var tick = createElement(doc, "span", null, "timeline-tick");
        tick.style.left = (((tickYear - YEAR_MIN) / (YEAR_MAX - YEAR_MIN)) * 100) + "%";
        tick.textContent = String(tickYear);
        if (typeof tick.setAttribute === "function") tick.setAttribute("data-year", String(tickYear));
        appendChild(track, tick);
      });
      appendChild(timeline, track);
      var progress = createElement(doc, "div", "timeline-progress", "timeline-progress");
      var fill = createElement(doc, "div", "timeline-progress-fill", "timeline-progress-fill");
      appendChild(progress, fill);
      appendChild(timeline, progress);
    }

    var pause = ensureElement(doc, root, root, "button", "map-pause", "map-pause");
    if (typeof pause.setAttribute === "function") pause.setAttribute("type", "button");
    pause.textContent = "暂停";

    var lines = getById(doc, root, "screenLines");
    if (!lines) {
      lines = createSvg(doc, "svg", {
        id: "screenLines",
        class: "map-lines",
        "aria-label": "城市记录跨界引线"
      });
      appendChild(root, lines);
    }
    if (typeof lines.setAttribute === "function") {
      lines.setAttribute("viewBox", "0 0 " + viewport.width + " " + viewport.height);
    }
    lines.style.zIndex = String(Notes.SCREEN_LINES_Z || 29);

    var detail = ensureElement(doc, root, root, "div", "map-detail", "map-detail");
    if (!detail.children || !detail.children.length) {
      var close = createElement(doc, "button", "map-detail-close", "detail-close");
      close.textContent = "×";
      if (typeof close.setAttribute === "function") close.setAttribute("type", "button");
      appendChild(detail, close);
      var detailTitle = createElement(doc, "h2", "detail-title");
      var detailBody = createElement(doc, "p", "detail-body", "detail-card-body");
      appendChild(detail, detailTitle);
      appendChild(detail, detailBody);
    }

    return {
      root: root,
      world: world,
      image: image,
      svg: svg,
      defs: defs,
      citiesLayer: citiesLayer,
      routesLayer: routesLayer,
      veil: veil,
      title: title,
      headline: headline,
      yearEl: yearEl,
      residenceEl: residenceEl,
      subtitleEl: subtitleEl,
      side: side,
      sideHead: sideHead,
      sideTitle: sideTitle,
      sideSummary: sideSummary,
      notesBox: notesBox,
      timeline: timeline,
      pause: pause,
      lines: lines,
      detail: detail,
      detailClose: getById(doc, detail, "map-detail-close")
    };
  }

  function makeCityRow(doc, note) {
    var row = doc.createElement("div");
    row.className = "city-note";
    if (row.dataset) {
      row.dataset.year = String(note.year);
      row.dataset.tag = note.tag;
      row.dataset.city = note.city;
    }
    if (typeof row.setAttribute === "function") {
      row.setAttribute("data-year", String(note.year));
      row.setAttribute("data-tag", note.tag);
      row.setAttribute("data-city", note.city);
    }
    var yearEl = doc.createElement("span");
    yearEl.className = "city-note-year";
    yearEl.textContent = String(note.year);
    var tagEl = doc.createElement("span");
    tagEl.className = "tag";
    tagEl.textContent = note.tag;
    var bodyEl = doc.createElement("div");
    bodyEl.className = "city-note-body";
    var titleEl = doc.createElement("b");
    titleEl.textContent = note.title || note.tag;
    var copyEl = doc.createElement("span");
    copyEl.textContent = note.body;
    appendChild(bodyEl, titleEl);
    appendChild(bodyEl, copyEl);
    appendChild(row, yearEl);
    appendChild(row, tagEl);
    appendChild(row, bodyEl);
    return row;
  }

  function renderCitySide(shell, doc, city, history) {
    setText(shell.sideTitle, city + "｜全部事件");
    setText(shell.sideSummary, "按年份升序 · 共 " + history.length + " 条 · 滚轮仅滚动清单");
    clearElement(shell.notesBox);
    if (!history.length) {
      var empty = doc.createElement("div");
      empty.className = "city-empty";
      empty.textContent = "该城暂无可核验年谱条目。";
      appendChild(shell.notesBox, empty);
      return;
    }
    history.forEach(function (note) {
      var row = makeCityRow(doc, note);
      on(row, "click", function () {
        Notes.openDetail(note, { document: doc });
      });
      appendChild(shell.notesBox, row);
    });
    if (shell.notesBox.scrollTop !== undefined) shell.notesBox.scrollTop = 0;
  }

  function findDescendant(root, className) {
    if (!root) return null;
    if (root.className && String(root.className).split(/\s+/).indexOf(className) >= 0) return root;
    if (Array.isArray(root.children)) {
      for (var i = 0; i < root.children.length; i += 1) {
        var found = findDescendant(root.children[i], className);
        if (found) return found;
      }
    }
    return null;
  }

  function updateTimeline(shell, frame, elapsed, totalMs) {
    var x = ((frame.year - YEAR_MIN) + (frame.yearFrac >= 1 ? 0 : frame.yearFrac)) / (YEAR_MAX - YEAR_MIN);
    x = clamp(x, 0, 1);
    if (elapsed != null && totalMs > 0) x = clamp(elapsed / totalMs, 0, 1);
    if (frame.year === YEAR_MAX && frame.yearFrac >= 1) x = 1;
    var fill = findDescendant(shell.timeline, "timeline-progress-fill");
    if (!fill && shell.timeline.querySelector) fill = shell.timeline.querySelector(".timeline-progress-fill");
    if (fill) fill.style.width = (x * 100) + "%";
    var bands = shell.timeline.querySelectorAll ? shell.timeline.querySelectorAll(".timeline-band") : [];
    if (!bands || !bands.length) {
      bands = [];
      var track = shell.timeline.children && shell.timeline.children[0];
      if (track && track.children) {
        Array.prototype.slice.call(track.children).forEach(function (node) {
          if (node && node.className && String(node.className).split(/\s+/).indexOf("timeline-band") >= 0) bands.push(node);
        });
      }
    }
    for (var b = 0; b < bands.length; b += 1) {
      var band = bands[b];
      var startRaw = band.getAttribute ? band.getAttribute("data-start") : null;
      var endRaw = band.getAttribute ? band.getAttribute("data-end") : null;
      var start = startRaw != null ? Number(startRaw) : (PERIOD_BANDS[b] && PERIOD_BANDS[b].start);
      var end = endRaw != null ? Number(endRaw) : (PERIOD_BANDS[b] && PERIOD_BANDS[b].end);
      var active = frame.year >= start && (frame.year < end || (frame.year === YEAR_MAX && end === YEAR_MAX));
      if (band.classList && typeof band.classList.toggle === "function") {
        band.classList.toggle("active", active);
      } else {
        band.className = "timeline-band" + (active ? " active" : "");
      }
    }
    if (typeof shell.timeline.setAttribute === "function") {
      shell.timeline.setAttribute("data-year", String(frame.year));
      shell.timeline.setAttribute("data-fraction", x.toFixed(6));
    }
  }

  function mountMap(container, options) {
    var opts = isObject(options) ? options : {};
    var doc = opts.document || (container && container.ownerDocument) ||
      (global && global.document) || null;
    if (!doc) return null;
    var win = opts.window || (doc.defaultView) || (global && global.window) || null;
    var root = container || opts.root || doc.getElementById("map") || doc.body;
    if (typeof root === "string") root = doc.getElementById(root) || doc.body;
    if (!root) return null;

    var journey = opts.journey || opts.data || opts.lifeJourney ||
      (global && global.LIFE_JOURNEY) || {};
    var sources = resolveSources(Object.assign({}, opts, { journey: journey }));
    var noteCache = opts.noteCache || buildNoteCache(journey, sources);
    var scenes = buildScenesWithNotes(journey, { sources: sources, noteCache: noteCache });
    var initialViewport = parseViewport(opts.viewport || {
      width: finite(win && win.innerWidth, opts.width || 1440),
      height: finite(win && win.innerHeight, opts.height || 900)
    });
    var shell = ensureShell(doc, root, initialViewport);
    if (!shell) return null;

    var externalState = opts.state || null;
    var controller = null;

    var state = {
      root: shell.root,
      shell: shell,
      journey: journey,
      sources: sources,
      scenes: scenes,
      noteCache: noteCache,
      viewport: initialViewport,
      year: normalizeYear(opts.year != null ? opts.year
        : (externalState && externalState.map ? externalState.map.year : YEAR_MIN)),
      residence: Clock.residenceFor(journey, YEAR_MIN),
      playhead: 0,
      holdRemaining: opts.holdRemaining != null ? finite(opts.holdRemaining, INTRO_HOLD_MS) : INTRO_HOLD_MS,
      elapsed: 0,
      mode: "intro",
      playing: opts.autoplay !== false && opts.paused !== true,
      paused: opts.paused === true || opts.autoplay === false,
      cityId: null,
      yearFrac: 1,
      manualView: null,
      panAnchor: null,
      frame: null,
      notes: [],
      visibleNotes: [],
      leaders: [],
      cityHistory: [],
      lastTimestamp: null,
      frameHandle: 0,
      destroyed: false,
      drag: null,
      timelineDrag: false,
      resizeTimer: 0
    };

    if (opts.cityId != null) state.cityId = String(opts.cityId);

    function stopFrame() {
      if (state.frameHandle && win && typeof win.cancelAnimationFrame === "function") {
        win.cancelAnimationFrame(state.frameHandle);
      }
      state.frameHandle = 0;
    }

    function syncExternal() {
      if (!isObject(externalState) || !isObject(externalState.map)) return;
      externalState.map.year = state.year;
      externalState.map.cityId = state.cityId;
      externalState.map.playhead = state.playhead;
      externalState.map.holdRemaining = state.holdRemaining;
      externalState.map.paused = state.paused;
      externalState.map.playing = state.playing;
      externalState.map.mode = state.mode;
      externalState.map.suspended = false;
      externalState.map.frameActive = state.playing && !state.paused;
    }

    function placeWorld(view) {
      shell.world.style.transform = "translate(" + view.tx + "px," + view.ty + "px) scale(" + view.scale + ")";
      shell.world.style.transformOrigin = "0 0";
      shell.world.style.width = WORLD_WIDTH + "px";
      shell.world.style.height = WORLD_HEIGHT + "px";
    }

    function currentProject(cityName) {
      var frame = state.frame;
      var view = frame && frame.view ? frame.view : { scale: 1, tx: 0, ty: 0 };
      return cityScreenPoint(cityName, view, journey);
    }

    function noteRenderOptions(frame) {
      return {
        document: doc,
        notesBox: shell.notesBox,
        leaderSvg: shell.lines,
        year: frame.year,
        cityMode: false,
        lifeJourney: journey,
        sources: sources,
        state: externalState || undefined,
        residenceCity: frame.residence,
        project: function (cityName) {
          return currentProject(cityName);
        }
      };
    }

    function renderLeadersOnly() {
      var frame = state.frame;
      if (!frame) return;
      if (frame.cityMode) {
        Notes.drawLeaders([], {
          document: doc,
          leaderSvg: shell.lines,
          cityMode: true,
          state: externalState || undefined
        });
        state.leaders = [];
        return;
      }
      var result = Notes.drawLeaders(state.notes, Object.assign({
        notes: state.notes,
        visibleCount: state.visibleNotes.length
      }, noteRenderOptions(frame)));
      state.leaders = result || [];
    }

    function renderFrame() {
      if (state.destroyed) return state;
      var viewport = state.viewport;
      var holdActive = state.holdRemaining > 0 && state.playhead <= 0;
      var loc;
      if (holdActive) {
        loc = {
          scene: scenes[0],
          sceneIndex: 0,
          year: YEAR_MIN,
          localMs: 0,
          phase: "read",
          legIndex: -1,
          legProgress: 1,
          readProgress: 0
        };
      } else {
        loc = Clock.locateAt(scenes, state.playhead);
      }
      if (!loc) loc = Clock.locateAt(scenes, 0);
      var year = loc.scene.year;
      var frame = buildMapFrame(journey, {
        year: year,
        localMs: loc.localMs,
        scene: loc.scene,
        scenes: scenes,
        noteCache: noteCache,
        viewport: viewport,
        cityId: state.cityId,
        view: state.manualView,
        sources: sources
      });
      frame.clock = {
        phase: loc.phase,
        localMs: loc.localMs,
        legIndex: loc.legIndex,
        legProgress: loc.legProgress,
        readProgress: loc.readProgress
      };
      frame.visibleCount = frame.cityMode ? 0 : visibleCountFor(loc, frame.notes.length, loc.scene);
      frame.visibleNotes = frame.cityMode ? [] : frame.notes.slice(0, frame.visibleCount);
      state.frame = frame;
      state.year = frame.year;
      state.residence = frame.residence;
      state.yearFrac = frame.yearFrac;
      state.mode = frame.cityMode ? "city" : (state.paused ? "paused" : (holdActive ? "intro" : "play"));
      state.notes = frame.notes;
      state.visibleNotes = frame.visibleNotes;

      if (typeof shell.root.setAttribute === "function") {
        shell.root.setAttribute("data-year", String(frame.year));
        shell.root.setAttribute("data-mode", state.mode);
      }
      if (shell.root.dataset) {
        shell.root.dataset.year = String(frame.year);
        shell.root.dataset.mode = state.mode;
      }
      setText(shell.yearEl, String(frame.year));
      setText(shell.residenceEl, "定居 " + frame.displayResidence + "｜" + frame.age + " 岁");
      if (frame.cityMode) {
        setText(shell.subtitleEl, frame.year + " 年 · " + frame.displayResidence + " · 查阅城市全史");
      } else {
        setText(shell.subtitleEl, frame.year + " 年 · 定居" + frame.displayResidence + " · 当年 " + frame.noteN + " 条记录");
      }
      if (typeof shell.yearEl.setAttribute === "function") shell.yearEl.setAttribute("data-year", String(frame.year));

      placeWorld(frame.view);
      if (typeof Routes.ensureDryBrushFilter === "function") Routes.ensureDryBrushFilter(shell.svg, doc);
      frame.cities = Routes.drawCities(shell.citiesLayer, journey, {
        year: frame.year,
        currentCity: frame.cityMode ? frame.cityId : frame.residence,
        selectedCity: frame.cityId,
        document: doc,
        onCityClick: function (cityName) {
          controller.selectCity(cityName);
        }
      });
      frame.routes = Routes.drawRoutes(shell.routesLayer, journey, {
        year: frame.year,
        yearFrac: frame.routeFrac,
        dotInfo: frame.dotInfo,
        document: doc
      });
      frame.routes.residence = frame.residence;

      if (frame.cityMode) {
        var history = collectCityHistory(frame.cityId, journey, {
          sources: sources,
          journey: journey,
          noteCache: noteCache
        });
        state.cityHistory = history;
        renderCitySide(shell, doc, frame.cityId, history);
        Notes.drawLeaders([], {
          document: doc,
          leaderSvg: shell.lines,
          cityMode: true,
          state: externalState || undefined
        });
        state.leaders = [];
      } else {
        state.cityHistory = [];
        setText(shell.sideTitle, frame.year + "｜" + frame.displayResidence + " 年谱记录");
        setText(shell.sideSummary, "按地、友、作、世排序 · 至多 5 条 · 步长 76px");
        var rendered = Notes.renderNotes(frame.notes, frame.visibleNotes.length, null, noteRenderOptions(frame));
        state.leaders = rendered.leaders || [];
      }

      var totalMs = scenes.totalMs || 1;
      var elapsed = state.holdRemaining > 0 && state.playhead <= 0 ? 0 : state.playhead;
      updateTimeline(shell, frame, elapsed, totalMs);
      setText(shell.pause, state.paused ? "继续" : "暂停");
      if (typeof shell.pause.setAttribute === "function") {
        shell.pause.setAttribute("aria-label", state.paused ? "继续播放" : "暂停播放");
        shell.pause.setAttribute("data-action", state.paused ? "resume" : "pause");
      }
      syncExternal();
      return state;
    }

    function applyViewChange(nextView) {
      if (!state.frame) return state;
      var base = state.frame.baseView;
      var clamped = {
        zoom: clamp(finite(nextView.zoom, base.zoom), PAUSE_ZOOM_MIN, PAUSE_ZOOM_MAX),
        baseScale: finite(nextView.baseScale, base.baseScale),
        scale: 0,
        tx: finite(nextView.tx, base.tx),
        ty: finite(nextView.ty, base.ty)
      };
      clamped.scale = clamped.baseScale * clamped.zoom;
      state.manualView = clamped;
      state.frame.view = clamped;
      state.frame.camera.zoom = clamped.zoom;
      state.frame.camera.scale = clamped.scale;
      state.frame.camera.tx = clamped.tx;
      state.frame.camera.ty = clamped.ty;
      state.frame.camera.transform = { x: clamped.tx, y: clamped.ty, scale: clamped.scale };
      placeWorld(clamped);
      renderLeadersOnly();
      syncExternal();
      return state;
    }

    function ensureManualView() {
      if (state.manualView) return state.manualView;
      var frame = state.frame;
      var base = frame && frame.baseView ? frame.baseView : { zoom: 1, baseScale: 1, scale: 1, tx: 0, ty: 0 };
      state.manualView = {
        zoom: clamp(base.zoom, PAUSE_ZOOM_MIN, PAUSE_ZOOM_MAX),
        baseScale: base.baseScale,
        scale: base.scale,
        tx: base.tx,
        ty: base.ty
      };
      state.panAnchor = { tx: state.manualView.tx, ty: state.manualView.ty };
      return state.manualView;
    }

    function zoomAt(cursorX, cursorY, nextZoom) {
      if (!state.paused) return state;
      var current = ensureManualView();
      var result = Clock.zoomAtPoint(current, finite(cursorX, 0), finite(cursorY, 0), nextZoom);
      return applyViewChange({
        zoom: result.zoom,
        baseScale: result.baseScale,
        scale: result.scale,
        tx: result.tx,
        ty: result.ty
      });
    }

    function panBy(dx, dy) {
      if (!state.paused) return state;
      var current = ensureManualView();
      if (!state.panAnchor) state.panAnchor = { tx: current.tx, ty: current.ty };
      var offsetX = Clock.clampPan(finite(dx, 0), PAN_BOUNDARY_PX);
      var offsetY = Clock.clampPan(finite(dy, 0), PAN_BOUNDARY_PX);
      return applyViewChange({
        zoom: current.zoom,
        baseScale: current.baseScale,
        scale: current.scale,
        tx: state.panAnchor.tx + offsetX,
        ty: state.panAnchor.ty + offsetY
      });
    }

    function advance(dt) {
      var delta = finite(dt, 0);
      if (!(delta > 0) || state.paused || state.cityId) return state;
      var remaining = delta;
      if (state.holdRemaining > 0) {
        var consumed = Math.min(state.holdRemaining, remaining);
        state.holdRemaining -= consumed;
        remaining -= consumed;
      }
      if (remaining > 0) {
        state.playhead += remaining;
        var total = scenes.totalMs || 0;
        if (total > 0 && state.playhead > total) state.playhead = total;
      }
      state.elapsed = (INTRO_HOLD_MS - state.holdRemaining) + state.playhead;
      renderFrame();
      return state;
    }

    function tick(dt) {
      return advance(dt);
    }

    function frameLoop(timestamp) {
      if (state.destroyed) return;
      state.frameHandle = 0;
      if (!state.playing || state.paused) return;
      var perf = win && win.performance ? win.performance.now : null;
      var now = finite(timestamp, perf ? perf.call(win.performance) : Date.now());
      if (state.lastTimestamp == null) state.lastTimestamp = now;
      var dt = Math.max(0, now - state.lastTimestamp);
      state.lastTimestamp = now;
      if (dt > 0) advance(dt);
      scheduleFrame();
    }

    function scheduleFrame() {
      if (state.destroyed || !state.playing || state.paused) return;
      if (win && typeof win.requestAnimationFrame === "function") {
        state.frameHandle = win.requestAnimationFrame(frameLoop);
      }
    }

    function pause() {
      state.playing = false;
      state.paused = true;
      state.lastTimestamp = null;
      stopFrame();
      ensureManualView();
      renderFrame();
      return controller;
    }

    function resume() {
      if (state.cityId) {
        state.cityId = null;
        state.cityHistory = [];
      }
      state.manualView = null;
      state.panAnchor = null;
      state.paused = false;
      state.playing = true;
      state.lastTimestamp = null;
      renderFrame();
      scheduleFrame();
      return controller;
    }

    function togglePause() {
      if (state.paused) return resume();
      return pause();
    }

    function seekToPlayhead(ms, seekOptions) {
      var seekOpts = isObject(seekOptions) ? seekOptions : {};
      state.holdRemaining = seekOpts.holdRemaining != null
        ? Math.max(0, finite(seekOpts.holdRemaining, 0)) : 0;
      state.playhead = clamp(finite(ms, 0), 0, scenes.totalMs || 0);
      state.manualView = null;
      state.panAnchor = null;
      if (!seekOpts.keepCity) state.cityId = null;
      state.lastTimestamp = null;
      renderFrame();
      return controller;
    }

    function seekToYear(yearValue, yearFrac) {
      var y = normalizeYear(yearValue);
      var frac = yearFrac == null ? 1 : clamp01(yearFrac);
      var scene = scenes[y - YEAR_MIN];
      var localMs = clamp(scene.travelMs + scene.readMs * frac, 0, Math.max(0, scene.dur - 1e-6));
      state.holdRemaining = 0;
      state.playhead = scene.start + localMs;
      state.elapsed = INTRO_HOLD_MS + state.playhead;
      state.manualView = null;
      state.panAnchor = null;
      state.cityId = null;
      state.lastTimestamp = null;
      renderFrame();
      return controller;
    }

    function seek(target, seekOptions) {
      var seekOpts = isObject(seekOptions) ? seekOptions : {};
      if (isObject(target)) {
        if (target.year != null) {
          return seekToYear(target.year, target.yearFrac != null ? target.yearFrac : 1);
        }
        if (target.playhead != null) return seekToPlayhead(target.playhead, target);
        if (target.ms != null) return seekToPlayhead(target.ms, target);
        return controller;
      }
      if (typeof target === "string" && /^\d+$/.test(target)) target = Number(target);
      if (typeof target === "number" && Number.isFinite(target)) {
        var treatAsYear = seekOpts.year === true ||
          (seekOpts.playhead !== true && seekOpts.ms !== true &&
            target >= YEAR_MIN && target <= YEAR_MAX);
        if (treatAsYear) {
          return seekToYear(target, seekOpts.yearFrac != null ? seekOpts.yearFrac : 1);
        }
        return seekToPlayhead(target, seekOpts);
      }
      return controller;
    }

    function selectCity(cityName) {
      var aliasMap = Routes.buildAliasMap(journey);
      var city = Routes.normalizeCityName(cityName, aliasMap);
      if (!Routes.CITY_COORDS[city]) return controller;
      state.playing = false;
      state.paused = true;
      state.lastTimestamp = null;
      stopFrame();
      state.cityId = city;
      ensureManualView();
      renderFrame();
      return controller;
    }

    function clearCity() {
      if (!state.cityId) return controller;
      state.cityId = null;
      state.cityHistory = [];
      renderFrame();
      return controller;
    }

    function seekTimelineFraction(fraction) {
      var target = timelineYearAt(fraction);
      return seekToYear(target.year, target.yearFrac);
    }

    function handleTimelinePosition(clientX) {
      if (!state.paused) return;
      var rect = shell.timeline.getBoundingClientRect
        ? shell.timeline.getBoundingClientRect() : { left: 0, width: 1000 };
      var width = Math.max(1, (Number(rect.width) || 1000) - 56);
      var fraction = clamp01((finite(clientX, 0) - finite(rect.left, 0) - 28) / width);
      seekTimelineFraction(fraction);
    }

    function onTimelinePointerDown(event) {
      if (!state.paused) return;
      if (event && typeof event.preventDefault === "function") event.preventDefault();
      state.timelineDrag = true;
      if (shell.timeline.setPointerCapture && event && event.pointerId != null) {
        try { shell.timeline.setPointerCapture(event.pointerId); } catch (error) { /* ignored */ }
      }
      handleTimelinePosition(event && event.clientX);
    }

    function onTimelinePointerMove(event) {
      if (!state.timelineDrag || !state.paused) return;
      if (event && typeof event.preventDefault === "function") event.preventDefault();
      handleTimelinePosition(event && event.clientX);
    }

    function onTimelinePointerUp() {
      state.timelineDrag = false;
    }

    function onWorldWheel(event) {
      if (!state.paused) return;
      if (event && typeof event.preventDefault === "function") event.preventDefault();
      var delta = finite(event && event.deltaY, 0);
      var factor = delta < 0 ? 1.12 : (delta > 0 ? 1 / 1.12 : 1);
      var current = ensureManualView();
      var next = Math.round(current.zoom * factor * 10000) / 10000;
      zoomAt(event && event.clientX, event && event.clientY, next);
    }

    function onWorldPointerDown(event) {
      if (!state.paused) return;
      if (event && event.button != null && event.button !== 0) return;
      state.drag = {
        startX: finite(event && event.clientX, 0),
        startY: finite(event && event.clientY, 0),
        base: ensureManualView()
      };
      state.panAnchor = { tx: state.drag.base.tx, ty: state.drag.base.ty };
      if (shell.world.setPointerCapture && event && event.pointerId != null) {
        try { shell.world.setPointerCapture(event.pointerId); } catch (error) { /* ignored */ }
      }
    }

    function onWorldPointerMove(event) {
      if (!state.drag || !state.paused) return;
      if (event && typeof event.preventDefault === "function") event.preventDefault();
      var dx = finite(event && event.clientX, 0) - state.drag.startX;
      var dy = finite(event && event.clientY, 0) - state.drag.startY;
      panBy(dx, dy);
    }

    function onWorldPointerUp() {
      state.drag = null;
    }

    function onNotesWheel(event) {
      if (event && typeof event.stopPropagation === "function") event.stopPropagation();
    }

    function noteClientHeight(box) {
      return Math.max(76, finite(box && box.clientHeight, 240));
    }

    function scrollNotes(box, delta, event) {
      if (!box) return;
      if (typeof box.scrollBy === "function") {
        box.scrollBy({ top: delta, behavior: "auto" });
      } else {
        box.scrollTop = Math.max(0, finite(box.scrollTop, 0) + delta);
      }
      if (event && typeof event.stopPropagation === "function") event.stopPropagation();
    }

    function onNotesKeyDown(event) {
      if (!event || !event.key) return;
      var notesBox = shell.notesBox;
      var page = noteClientHeight(notesBox);
      var unit = Notes.STEP_PX || 76;
      if (event.key === "ArrowDown") {
        event.preventDefault();
        scrollNotes(notesBox, unit, event);
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        scrollNotes(notesBox, -unit, event);
      } else if (event.key === "PageDown") {
        event.preventDefault();
        scrollNotes(notesBox, page, event);
      } else if (event.key === "PageUp") {
        event.preventDefault();
        scrollNotes(notesBox, -page, event);
      } else if (event.key === "Home") {
        event.preventDefault();
        notesBox.scrollTop = 0;
      } else if (event.key === "End") {
        event.preventDefault();
        notesBox.scrollTop = notesBox.scrollHeight || 9999;
      }
    }

    function resize(width, height) {
      var w = finite(width, finite(win && win.innerWidth, state.viewport.width));
      var h = finite(height, finite(win && win.innerHeight, state.viewport.height));
      if (!(w > 0) || !(h > 0)) return controller;
      state.viewport = parseViewport({ width: w, height: h });
      state.manualView = null;
      state.panAnchor = null;
      if (typeof shell.lines.setAttribute === "function") {
        shell.lines.setAttribute("viewBox", "0 0 " + state.viewport.width + " " + state.viewport.height);
      }
      renderFrame();
      return controller;
    }

    function onResizeEvent() {
      var timers = win || global;
      if (state.resizeTimer && timers && typeof timers.clearTimeout === "function") {
        timers.clearTimeout(state.resizeTimer);
      }
      var run = function () {
        state.resizeTimer = 0;
        resize();
      };
      if (timers && typeof timers.setTimeout === "function") {
        state.resizeTimer = timers.setTimeout(run, 120);
      } else if (typeof setTimeout === "function") {
        state.resizeTimer = setTimeout(run, 120);
      } else {
        run();
      }
    }

    function onPauseClick() {
      togglePause();
    }

    function onTimelineTickClick(event) {
      var target = event && (event.currentTarget || event.target);
      if (!target) return;
      var yearRaw = typeof target.getAttribute === "function" ? target.getAttribute("data-year") : null;
      if (yearRaw == null && target.dataset) yearRaw = target.dataset.year;
      if (yearRaw == null || !/^\d+$/.test(String(yearRaw))) return;
      if (event && typeof event.stopPropagation === "function") event.stopPropagation();
      seekToYear(Number(yearRaw));
    }

    function timelineTickNodes() {
      var list = [];
      if (shell.timeline.querySelectorAll) {
        var found = shell.timeline.querySelectorAll(".timeline-tick");
        if (found && found.length) list = Array.prototype.slice.call(found);
      }
      if (!list.length) {
        var trackNode = shell.timeline.children && shell.timeline.children[0];
        var nodes = trackNode && trackNode.children ? Array.prototype.slice.call(trackNode.children) : [];
        list = nodes.filter(function (node) {
          return node && node.className && String(node.className).split(/\s+/).indexOf("timeline-tick") >= 0;
        });
      }
      return list;
    }

    function onDetailClick(event) {
      if (!shell.detail) return;
      var target = event && event.target;
      if (target === shell.detail || target === shell.detailClose ||
        (target && target.id === "map-detail-close")) {
        if (shell.detail.classList && typeof shell.detail.classList.remove === "function") {
          shell.detail.classList.remove("open");
        }
      }
    }

    function getSnapshot() {
      return {
        year: state.year,
        residence: state.residence,
        displayResidence: state.frame ? state.frame.displayResidence : Routes.displayPlace(state.residence),
        age: state.year - YEAR_MIN + 1,
        phase: state.frame ? state.frame.phase : "read",
        playhead: state.playhead,
        holdRemaining: state.holdRemaining,
        elapsed: state.elapsed,
        mode: state.mode,
        playing: state.playing,
        paused: state.paused,
        cityId: state.cityId,
        cityMode: Boolean(state.cityId),
        yearFrac: state.yearFrac,
        viewport: state.viewport,
        camera: state.frame ? state.frame.camera : null,
        view: state.frame ? state.frame.view : null,
        cities: state.frame ? state.frame.cities : null,
        routes: state.frame ? state.frame.routes : null,
        notes: state.frame ? state.frame.notes : [],
        visibleNotes: state.frame ? state.frame.visibleNotes : [],
        leaders: state.leaders || [],
        cityHistory: state.cityHistory || [],
        timeline: {
          year: state.year,
          fraction: state.yearFrac
        }
      };
    }

    controller = {
      root: shell.root,
      shell: shell,
      state: state,
      scenes: scenes,
      noteCache: noteCache,
      tick: tick,
      pause: pause,
      resume: resume,
      togglePause: togglePause,
      seek: seek,
      seekToYear: seekToYear,
      seekYear: seekToYear,
      jumpToYear: seekToYear,
      seekToPlayhead: seekToPlayhead,
      seekTimelineFraction: seekTimelineFraction,
      timelineYearAt: timelineYearAt,
      selectCity: selectCity,
      clearCity: clearCity,
      exitCity: clearCity,
      zoomAt: zoomAt,
      panBy: panBy,
      resize: resize,
      render: renderFrame,
      redrawLeaders: renderLeadersOnly,
      getSnapshot: getSnapshot,
      validate: function () {
        if (!state.frame) return false;
        return validateMapResult(state.frame, {
          journey: journey,
          leaders: state.cityId ? undefined : state.leaders
        });
      },
      stop: function () {
        state.destroyed = true;
        state.playing = false;
        state.paused = true;
        stopFrame();
      }
    };

    on(shell.pause, "click", onPauseClick);
    timelineTickNodes().forEach(function (tickNode) {
      on(tickNode, "click", onTimelineTickClick);
    });
    on(shell.timeline, "pointerdown", onTimelinePointerDown);
    on(shell.timeline, "pointermove", onTimelinePointerMove);
    on(shell.timeline, "pointerup", onTimelinePointerUp);
    on(shell.timeline, "pointercancel", onTimelinePointerUp);
    on(shell.world, "wheel", onWorldWheel, { passive: false });
    on(shell.world, "pointerdown", onWorldPointerDown);
    on(shell.world, "pointermove", onWorldPointerMove);
    on(shell.world, "pointerup", onWorldPointerUp);
    on(shell.world, "pointercancel", onWorldPointerUp);
    on(shell.notesBox, "wheel", onNotesWheel, { passive: true });
    on(shell.notesBox, "keydown", onNotesKeyDown);
    on(shell.detail, "click", onDetailClick);
    if (win && typeof win.addEventListener === "function") {
      win.addEventListener("resize", onResizeEvent);
    }

    defineHidden(root, "__mapController", controller);

    renderFrame();
    if (state.playing && !state.paused) scheduleFrame();

    return controller;
  }

  function initMap(container, options) {
    return mountMap(container, options);
  }

  var api = {
    YEAR_MIN: YEAR_MIN,
    YEAR_MAX: YEAR_MAX,
    INTRO_HOLD_MS: INTRO_HOLD_MS,
    WORLD_WIDTH: WORLD_WIDTH,
    WORLD_HEIGHT: WORLD_HEIGHT,
    SIDE_WIDTH: SIDE_WIDTH,
    TIMELINE_HEIGHT: TIMELINE_HEIGHT,
    PAUSE_ZOOM_MIN: PAUSE_ZOOM_MIN,
    PAUSE_ZOOM_MAX: PAUSE_ZOOM_MAX,
    PAN_BOUNDARY_PX: PAN_BOUNDARY_PX,
    MAP_IMAGE: MAP_IMAGE,
    MAP_TITLE: MAP_TITLE,
    MAP_YEAR: MAP_YEAR,
    TIMELINE_TICKS: TIMELINE_TICKS,
    PERIOD_BANDS: PERIOD_BANDS,
    MAP_CSS: MAP_CSS,
    parseViewport: parseViewport,
    projectPoint: projectPoint,
    cityScreenPoint: cityScreenPoint,
    timelineYearAt: timelineYearAt,
    visibleCountFor: visibleCountFor,
    buildScenesWithNotes: buildScenesWithNotes,
    buildMapFrame: buildMapFrame,
    collectCityHistory: collectCityHistory,
    validateMapResult: validateMapResult,
    ensureStyles: ensureStyles,
    mountMap: mountMap,
    initMap: initMap,
    bindMap: mountMap
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (global) {
    global.HBHMap = api;
    global.HBH = global.HBH || {};
    global.HBH.map = api;
    Object.keys(api).forEach(function (key) {
      if (typeof global[key] === "undefined") global[key] = api[key];
    });
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
