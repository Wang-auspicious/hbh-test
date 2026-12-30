/* Integrated third-screen river: six-circle time river, lifelines and three reading states. */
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

  var Layout = loadDep("river_layout.js", "HBHRiverLayout");
  var Lifelines = loadDep("lifelines.js", "HBHLifelines");
  if (!Layout || !Lifelines) {
    throw new Error("river.js requires river_layout.js and lifelines.js");
  }

  var START_YEAR = 1865;
  var END_YEAR = 1955;
  var YEAR_SPAN = 90;

  var RIVER_COLORS = Object.freeze({
    "书画同道": "#B06A3A",
    "金石考古": "#3F5E6E",
    "诗文师友": "#9C4B43",
    "出版传媒": "#5E7E61",
    "教育弟子": "#45748A",
    "政商护持": "#A0823F"
  });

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

  var PERIODS = Object.freeze([
    Object.freeze({ start: 1865, end: 1907, name: "徽州·金华", color: "rgba(176,106,58,.42)" }),
    Object.freeze({ start: 1907, end: 1937, name: "上海", color: "rgba(63,94,110,.42)" }),
    Object.freeze({ start: 1937, end: 1948, name: "北平", color: "rgba(90,79,64,.36)" }),
    Object.freeze({ start: 1948, end: 1955, name: "杭州", color: "rgba(156,75,67,.38)" })
  ]);

  var ANCHORS = Object.freeze([
    Object.freeze({ year: 1907, label: "迁居海上" }),
    Object.freeze({ year: 1928, label: "海上鼎盛" }),
    Object.freeze({ year: 1937, label: "困居北平" })
  ]);

  var BAND_DIM = 0.24;
  var DOT_DIM = 0.12;
  var DOT_REST = 0.9;

  var COLORS = Object.freeze({
    ink: "#221B12",
    inkDeep: "#15120E",
    paper: "#F4F1EA",
    red: "#9A3B25",
    redBright: "#A92B22",
    inkMuted: "#5A4F40",
    inkFaint: "#8A7757"
  });

  var RIVER_CSS = [
    "#river{background:radial-gradient(ellipse at 30% 36%,rgba(244,241,234,.74),rgba(239,231,216,.42) 46%,rgba(230,207,170,.36) 76%,rgba(216,203,175,.56)),linear-gradient(180deg,#EFE7D8,#E9DFC9 58%,#E6CFAA)}",
    ".river-stage{position:absolute;inset:0;display:grid;grid-template-columns:minmax(0,1fr) 366px}",
    ".river-main{position:relative;flex:1 1 0;min-width:0;height:100vh;overflow:hidden;background:transparent}",
    "#river-svg{position:absolute;inset:0;width:100%;height:100%;z-index:2}",
    ".river-head{position:absolute;left:42px;top:28px;z-index:30;pointer-events:none;display:flex;gap:14px;align-items:flex-start;max-width:372px}",
    ".river-head .river-seal{flex:0 0 36px;width:36px;height:64px;writing-mode:vertical-rl;text-orientation:upright;display:flex;align-items:center;justify-content:center;border:2px solid #9A3B25;color:#9A3B25;background:rgba(244,241,234,.35);font-family:'KaiTi','STKaiti',serif;font-size:19px;letter-spacing:.08em;line-height:1.05;border-radius:2px;transform:rotate(-1.5deg)}",
    ".river-head .river-eyebrow{font-size:11.5px;letter-spacing:.28em;color:#A92B22;font-weight:700;margin-bottom:4px}",
    ".river-head h2{margin:0 0 6px;font-family:'Noto Serif SC','Source Han Serif SC','Songti SC','SimSun',serif;font-size:42px;line-height:1.08;letter-spacing:.09em;color:#221B12;font-weight:800}",
    ".river-head .river-sub{margin:0;padding-left:10px;border-left:3px solid #9A3B25;font-size:12.5px;line-height:1.65;color:#3A2E22;max-width:300px}",
    ".river-cards{position:absolute;inset:0;pointer-events:none;z-index:8}",
    ".p-card{position:absolute;width:140px;display:flex;gap:7px;align-items:flex-start;background:rgba(244,241,234,.88);border:1px solid rgba(90,79,64,.2);padding:5px 6px;cursor:pointer;pointer-events:auto;box-shadow:0 2px 7px rgba(58,46,34,.1);transition:transform .18s,box-shadow .18s,opacity .18s}",
    ".p-card:hover{transform:translateY(-2px);box-shadow:0 6px 14px rgba(58,46,34,.18);z-index:12}",
    ".p-card.dim{opacity:.32}",
    ".p-card.sel{border-color:rgba(169,43,34,.55);box-shadow:0 0 0 2px rgba(169,43,34,.1)}",
    ".p-card .face{flex:0 0 40px;width:40px;height:48px;overflow:hidden;background:linear-gradient(150deg,#D8CBAF,#8C7E68);display:flex;align-items:center;justify-content:center;font-size:23px;color:#3A2E22;font-family:'KaiTi','STKaiti',serif;filter:grayscale(1) sepia(.28) contrast(1.04)}",
    ".p-card .face img{width:100%;height:100%;object-fit:cover;object-position:center 15%;display:block;filter:grayscale(1) sepia(.22) contrast(1.05)}",
    ".p-card .face.seal-face{filter:none;color:#F4F1EA;font-size:26px;border:1px solid rgba(58,46,34,.18)}",
    ".p-card .pc-body{min-width:0;flex:1 1 auto}",
    ".p-card .pc-name{display:block;font-size:12.5px;font-weight:800;color:#221B12;line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}",
    ".p-card .pc-note{font-size:10px;line-height:1.4;color:#5A4F40;margin-top:2px;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}",
    ".river-toggle{position:absolute;top:22px;right:24px;left:auto;bottom:auto;z-index:42;display:flex;gap:6px}",
    ".river-toggle button{border:1px solid rgba(58,46,34,.35);background:rgba(244,241,234,.9);padding:6px 12px;font-size:12px;border-radius:999px;cursor:pointer;color:#3A2E22;font-family:'Noto Serif SC','Source Han Serif SC','Songti SC','SimSun',serif}",
    ".river-toggle button.active{background:#B86D4F;color:#fff;border-color:#B86D4F}",
    ".river-side{width:366px;height:100vh;overflow:auto;overscroll-behavior:contain;padding:26px 24px 42px;background:linear-gradient(180deg,rgba(244,241,234,.96),rgba(239,231,216,.92) 58%,rgba(230,207,170,.88));border-left:1px solid rgba(58,46,34,.16);box-shadow:-12px 0 28px rgba(58,46,34,.12);position:relative;z-index:40;box-sizing:border-box}",
    ".river-side .river-kicker{font-size:11.5px;letter-spacing:.3em;color:#A92B22;font-weight:700;margin-bottom:6px}",
    ".river-side h2{font-family:'Noto Serif SC','Source Han Serif SC','Songti SC','SimSun',serif;font-size:31px;line-height:1.25;margin:0 0 12px;letter-spacing:.04em;color:#221B12}",
    ".river-side h4{font-size:12px;letter-spacing:.16em;color:#9A3B25;margin:20px 0 8px;font-weight:700}",
    ".river-side p{font-size:13px;line-height:1.85;color:#3A2E22}",
    ".river-side .drop::first-letter{float:left;font-size:46px;line-height:.88;padding:4px 7px 0 0;color:#A92B22;font-family:Georgia,'Times New Roman',serif;font-weight:700}",
    ".river-rule{height:1px;margin:16px 0;background:linear-gradient(90deg,rgba(58,46,34,.28),rgba(58,46,34,.08),transparent)}",
    ".river-big4{display:grid;grid-template-columns:1fr 1fr;gap:14px 16px;margin:14px 0 4px}",
    ".river-big4 div{border-top:1px solid rgba(90,79,64,.28);padding-top:7px;font-size:11px;color:#5A4F40}",
    ".river-big4 b{display:block;font-family:Georgia,'Times New Roman',serif;font-size:30px;line-height:1.05;color:#221B12;margin-bottom:2px}",
    ".river-cloud{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 9px;margin:6px 0 4px}",
    ".river-cloud .cloud-word{line-height:1.25;font-family:'Noto Serif SC','Source Han Serif SC','Songti SC','SimSun',serif}",
    ".river-best{list-style:none;padding:0;margin:6px 0 0}",
    ".river-best li{display:flex;justify-content:space-between;gap:10px;border-bottom:1px solid rgba(90,79,64,.15);padding:7px 0;font-size:12px;color:#3A2E22}",
    ".river-best li b{font-weight:800;color:#221B12}",
    ".river-best li span{color:#8A7757;font-family:Georgia,'Times New Roman',serif}",
    ".river-back{width:100%;border:1px solid rgba(122,43,28,.55);background:#8F3421;color:#F4F1EA;padding:9px 12px;font-size:12.5px;letter-spacing:.04em;border-radius:2px;cursor:pointer;font-family:'Noto Serif SC','Source Han Serif SC','Songti SC','SimSun',serif;margin:0 0 16px}",
    ".river-back:hover{background:#7B2B1B}",
    ".dossier-head{display:flex;gap:12px;align-items:flex-start;margin-bottom:8px}",
    ".dossier-head>div:first-child{flex:1 1 auto;min-width:0}",
    ".dossier-kicker{font-size:11px;letter-spacing:.24em;color:#A92B22;font-weight:700}",
    ".dossier-head h2{font-size:30px;margin:4px 0 6px;line-height:1.15}",
    ".dossier-meta{font-size:11.5px;color:#5A4F40;line-height:1.6}",
    ".dossier-meta b{font-family:Georgia,'Times New Roman',serif;font-size:16px;color:#9A3B25}",
    ".dossier-portrait{flex:0 0 96px;width:96px;height:118px;overflow:hidden;background:linear-gradient(150deg,#D8CBAF,#8C7E68);display:flex;align-items:center;justify-content:center;font-size:44px;font-family:'KaiTi','STKaiti',serif;color:#3A2E22;border:1px solid rgba(58,46,34,.24);filter:grayscale(1) sepia(.26) contrast(1.04)}",
    ".dossier-portrait img,.dossier-large img{width:100%;height:100%;object-fit:cover;object-position:center 15%;display:block}",
    ".river-bars{display:flex;flex-direction:column;gap:6px;margin:4px 0 2px}",
    ".river-bar-row{display:flex;align-items:center;gap:7px;font-size:11px;color:#3A2E22}",
    ".river-bar-row span{flex:0 0 62px;white-space:nowrap}",
    ".river-bar-row i{display:block;height:8px;background:linear-gradient(90deg,#9C4B43,#A92B22);border-radius:1px;min-width:2px}",
    ".river-bar-row b{margin-left:auto;font-family:Georgia,'Times New Roman',serif;color:#221B12}",
    ".year-chart-wrap{border:1px solid rgba(90,79,64,.16);background:rgba(244,241,234,.45);padding:6px 6px 4px}",
    ".year-chart{display:block;width:100%;height:56px}",
    ".year-chart-axis{display:flex;justify-content:space-between;font-size:10px;color:#8A7757;font-family:Georgia,'Times New Roman',serif;margin-top:2px}",
    ".dossier-note{background:rgba(244,241,234,.5);border-top:1px solid rgba(90,79,64,.16);border-bottom:1px solid rgba(90,79,64,.16);padding:9px 2px;font-size:12px;line-height:1.85;color:#3A2E22;text-align:justify}",
    ".dossier-large{height:220px;margin:14px 0 0;overflow:hidden;background:linear-gradient(150deg,#D8CBAF,#8C7E68);display:flex;align-items:center;justify-content:center;font-size:72px;font-family:'KaiTi','STKaiti',serif;color:#3A2E22;border:1px solid rgba(58,46,34,.24);filter:grayscale(1) sepia(.26) contrast(1.04)}",
    ".river-circle-people{display:flex;flex-wrap:wrap;gap:6px;margin-top:4px}",
    ".river-circle-people button{border:1px solid rgba(58,46,34,.28);background:rgba(244,241,234,.7);padding:4px 8px;font-size:11px;border-radius:999px;cursor:pointer;color:#221B12;font-family:'Noto Serif SC','Source Han Serif SC','Songti SC','SimSun',serif}",
    ".river-circle-people button:hover{border-color:#9A3B25;color:#9A3B25}",
    ".river-life-stat{font-family:Georgia,'Times New Roman',serif;font-size:13px;color:#9A3B25}",
    ".river-main.life .river-head{display:none!important}",
    ".river-main.life{overflow:hidden!important}",
    ".river-main.life .river-cards{display:none!important}",
    "@media(max-width:1100px){.river-head{left:24px;top:20px;max-width:330px}.river-head h2{font-size:34px}.river-head .river-sub{font-size:11.5px}.river-side{padding:22px 18px 36px}.river-toggle{top:16px;right:16px;left:auto;bottom:auto}}",
    "@media(max-width:900px){.river-stage{grid-template-columns:1fr;grid-template-rows:60vh auto;overflow:auto}.river-main{height:60vh;min-height:420px}.river-side{width:100%;height:auto;min-height:50vh;border-left:0}}"
  ].join("\n");

  function assertionError(message, actual, expected) {
    if (typeof module !== "undefined" && module.exports && typeof require === "function") {
      try {
        var nodeAssert = require("node:assert");
        return new nodeAssert.AssertionError({ message: message, actual: actual, expected: expected });
      } catch (error) {
        if (error && (error.name === "AssertionError" || error.code === "ERR_ASSERTION")) return error;
      }
    }
    var failure = new Error(message);
    failure.name = "AssertionError";
    failure.code = "ERR_ASSERTION";
    failure.actual = actual;
    failure.expected = expected;
    return failure;
  }

  function invariant(condition, message, actual, expected) {
    if (!condition) throw assertionError(message, actual, expected);
  }

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function finite(value, fallback) {
    var number = Number(value);
    return Number.isFinite(number) ? number : fallback;
  }

  function clamp(value, low, high) {
    return Math.max(low, Math.min(high, value));
  }

  function compareText(left, right) {
    var a = String(left == null ? "" : left);
    var b = String(right == null ? "" : right);
    return a < b ? -1 : a > b ? 1 : 0;
  }

  function clone(value) {
    if (Array.isArray(value)) return value.map(clone);
    if (isObject(value)) {
      var out = {};
      Object.keys(value).forEach(function (key) { out[key] = clone(value[key]); });
      return out;
    }
    return value;
  }

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function riverColor(name) {
    if (RIVER_COLORS[name]) return RIVER_COLORS[name];
    return Layout.riverColor ? Layout.riverColor(name) : "#B06A3A";
  }

  function normalizeRiverData(input, options) {
    var opts = options || {};
    var source = input;
    if (source == null) source = opts.river || opts.data || (global && global.HBH_RIVER) || null;
    if (Array.isArray(source)) source = { persons: source };
    if (!isObject(source)) source = { persons: [] };
    var persons = Array.isArray(source.persons) ? source.persons.slice()
      : (Array.isArray(source.profiles) ? source.profiles.slice() : []);
    var layers = Array.isArray(source.layerNames) && source.layerNames.length
      ? source.layerNames.slice()
      : (Array.isArray(source.layers) && source.layers.length ? source.layers.slice() : Layout.DEFAULT_LAYERS.slice());
    var years = Array.isArray(source.years) ? source.years.slice() : [];
    return {
      persons: persons,
      layerNames: layers,
      layers: layers,
      years: years,
      interactionTypes: Array.isArray(source.interactionTypes) ? source.interactionTypes.slice() : [],
      meta: source.meta || null
    };
  }

  function findPerson(data, personId) {
    if (!data || !Array.isArray(data.persons) || personId == null) return null;
    if (isObject(personId)) {
      if (personId.person_id) {
        var direct = data.persons.find(function (person) {
          return person && person.person_id === personId.person_id;
        });
        if (direct) return direct;
      }
      return personId;
    }
    var id = String(personId);
    return data.persons.find(function (person) {
      return person && (String(person.person_id) === id || String(person.standard_name) === id);
    }) || null;
  }

  function isRiverStateLike(value) {
    if (!isObject(value)) return false;
    if (isObject(value.river)) {
      if (Array.isArray(value.river.persons) || Array.isArray(value.river.layerNames)) return false;
      return true;
    }
    if (Array.isArray(value.persons)) return false;
    return Object.prototype.hasOwnProperty.call(value, "view") ||
      Object.prototype.hasOwnProperty.call(value, "scope") ||
      Object.prototype.hasOwnProperty.call(value, "personId") ||
      Object.prototype.hasOwnProperty.call(value, "deepRead") ||
      Object.prototype.hasOwnProperty.call(value, "cycle") ||
      Object.prototype.hasOwnProperty.call(value, "spot");
  }

  function ensureRiverState(state) {
    if (!isObject(state)) state = { river: {} };
    if (!isObject(state.river)) state.river = {};
    var river = state.river;
    if (!river.view) river.view = "river";
    if (river.scope == null) river.scope = "all";
    if (river.epoch === undefined) river.epoch = 0;
    return river;
  }

  function defineDirectAliases(state) {
    if (!isObject(state)) return state;
    var river = state.river || state;
    [
      "scope", "mode", "circle", "cycle", "person", "personId",
      "person_id", "deepRead", "view", "spot", "sankey"
    ].forEach(function (key) {
      try {
        if (Object.prototype.hasOwnProperty.call(state, key)) return;
        Object.defineProperty(state, key, {
          enumerable: false,
          configurable: true,
          get: function () { return river[key]; }
        });
      } catch (ignored) { /* frozen objects keep nested state only */ }
    });
    return state;
  }

  function bandOpacity(circle, selectedCircle) {
    return selectedCircle && selectedCircle !== circle ? BAND_DIM : 1;
  }

  function dotOpacity(person, selection) {
    var info = selection || {};
    var circle = info.circle || info.selectedCircle || null;
    var personId = info.personId || info.selectedPersonId || null;
    var personCircle = person && (person.primary_circle || person.circle);
    var pid = person && person.person_id;
    if (circle && personCircle !== circle) return DOT_DIM;
    if (personId && String(pid) !== String(personId)) return DOT_DIM;
    return DOT_REST;
  }

  function normalizeScopeKind(scope, data) {
    var text = String(scope == null ? "" : scope).trim();
    if (!text) return { kind: "all", value: null };
    var lower = text.toLowerCase();
    if (["all", "overview", "panorama", "full", "全景", "全景态", "总览"].indexOf(lower) >= 0 ||
        ["all", "overview", "panorama", "full", "全景", "全景态", "总览"].indexOf(text) >= 0) {
      return { kind: "all", value: null };
    }
    if (["circle", "cycle", "圈层", "交游之圈"].indexOf(lower) >= 0 ||
        ["circle", "cycle", "圈层", "交游之圈"].indexOf(text) >= 0) {
      return { kind: "circle", value: null };
    }
    if (["person", "profile", "personal", "deep", "deepread", "个人", "个人态", "深读"].indexOf(lower) >= 0 ||
        ["person", "profile", "personal", "deep", "deepread", "个人", "个人态", "深读"].indexOf(text) >= 0) {
      return { kind: "person", value: null };
    }
    var layers = data && data.layerNames ? data.layerNames : Layout.DEFAULT_LAYERS;
    if (layers.indexOf(text) >= 0) return { kind: "circle", value: text };
    if (findPerson(data, text)) return { kind: "person", value: text };
    return { kind: "raw", value: text };
  }

  function computeSelection(data, kind, value) {
    var normalized = normalizeRiverData(data);
    var layers = normalized.layerNames;
    var circle = null;
    var person = null;
    if (kind === "circle") {
      circle = value;
      if (!circle || layers.indexOf(circle) < 0) {
        invariant(false, "unknown circle scope: " + String(value));
      }
    } else if (kind === "person") {
      person = findPerson(normalized, value);
      if (!person) {
        invariant(false, "unknown person scope: " + String(value));
      }
      circle = null;
    } else if (kind === "raw") {
      if (layers.indexOf(value) >= 0) {
        kind = "circle";
        circle = value;
      } else if (findPerson(normalized, value)) {
        kind = "person";
        person = findPerson(normalized, value);
      } else {
        invariant(false, "unknown river scope: " + String(value));
      }
    }
    var scopeKind = kind === "all" ? "all" : (kind === "circle" ? "circle" : "person");
    var mode = scopeKind === "all" ? "overview" : (scopeKind === "circle" ? "circle" : "person");
    var personId = person ? person.person_id : null;
    var bandOpacities = {};
    layers.forEach(function (name) {
      bandOpacities[name] = bandOpacity(name, circle);
    });
    var dotOpacities = {};
    normalized.persons.forEach(function (item) {
      dotOpacities[item.person_id] = dotOpacity(item, { circle: circle, personId: personId });
    });
    return {
      scope: scopeKind,
      mode: mode,
      circle: circle,
      cycle: circle,
      selectedCircle: circle,
      person: person,
      personId: personId,
      person_id: personId,
      selectedPersonId: personId,
      deepRead: Boolean(person),
      bandOpacities: bandOpacities,
      dotOpacities: dotOpacities
    };
  }

  function selectScope(first, second, third, fourth) {
    var state = null;
    var data = null;
    var scopeArg = null;
    var valueArg = null;
    var options = {};
    var args = [first, second, third, fourth];
    for (var i = 0; i < args.length; i += 1) {
      var arg = args[i];
      if (arg == null) continue;
      if (isObject(arg) && isRiverStateLike(arg) && !state) {
        state = arg;
      } else if ((Array.isArray(arg) && (!arg.length || isObject(arg[0]))) ||
                 (isObject(arg) && Array.isArray(arg.persons) && !state)) {
        if (!data) data = arg;
      } else if (isObject(arg) && !state && !isGenericOptions(arg)) {
        state = arg;
      } else if (isObject(arg) && isGenericOptions(arg)) {
        options = arg;
      } else if (typeof arg === "string") {
        if (scopeArg == null) scopeArg = arg;
        else if (valueArg == null) valueArg = arg;
      }
    }
    if (isObject(scopeArg)) {
      options = scopeArg;
      scopeArg = null;
    }
    if (!data && options.river) data = options.river;
    if (!data && options.data) data = options.data;
    if (!data && state && state.riverData) data = state.riverData;
    if (!data && global && global.HBH_RIVER) data = global.HBH_RIVER;
    var normalized = normalizeRiverData(data);
    if (scopeArg == null) {
      if (options.scope != null) scopeArg = options.scope;
      else if (options.kind != null) scopeArg = options.kind;
      else if (options.mode != null) scopeArg = options.mode;
      else if (options.circle != null || options.cycle != null) scopeArg = "circle";
      else if (options.person != null || options.personId != null) scopeArg = "person";
    }
    var kindInfo = normalizeScopeKind(scopeArg == null ? "all" : scopeArg, normalized);
    var kind = kindInfo.kind;
    var value = kindInfo.value != null ? kindInfo.value : valueArg;
    if (kind === "circle" && value == null) {
      if (isObject(options.circle)) value = options.circle.primary_circle || options.circle.name;
      else if (isObject(options.cycle)) value = options.cycle.primary_circle || options.cycle.name;
      else if (options.circle != null) value = options.circle;
      else if (options.cycle != null) value = options.cycle;
      else if (state && isObject(state.river) && state.river.circle) value = state.river.circle;
      else if (state && isObject(state.river) && state.river.cycle) value = state.river.cycle;
    }
    if (kind === "person" && value == null) {
      if (isObject(options.person)) value = options.person.person_id || options.person;
      else if (options.person != null) value = options.person;
      else if (options.personId != null) value = options.personId;
      else if (state && isObject(state.river) && state.river.personId) value = state.river.personId;
      else if (state && isObject(state.river) && state.river.person) value = state.river.person;
    }
    if (kind === "raw" && value == null && valueArg == null) {
      invariant(false, "unknown river scope: " + String(scopeArg));
    }
    var computed = computeSelection(normalized, kind, value);
    if (!state) {
      state = { river: {} };
    }
    var river = ensureRiverState(state);
    state.riverData = normalized;

    var desiredView = options.view != null ? (options.view === "life" ? "life" : "river")
      : (computed.mode === "overview" ? (river.view || "river") : "river");

    river.scope = computed.scope;
    river.mode = computed.mode;
    river.circle = computed.circle;
    river.cycle = computed.cycle;
    river.person = computed.person;
    river.personId = computed.personId;
    river.person_id = computed.personId;
    river.deepRead = computed.deepRead;
    river.view = desiredView;
    if (computed.mode === "person") {
      river.spot = computed.personId;
    } else if (computed.mode === "circle" || computed.mode === "overview") {
      river.spot = null;
    }
    if (options.sankey !== undefined) river.sankey = options.sankey;
    else if (computed.mode === "person" && river.sankey && river.sankey.kind === "circle") {
      river.sankey = null;
    }

    defineDirectAliases(state);
    try {
      Object.defineProperty(state, "bandOpacities", {
        value: computed.bandOpacities,
        enumerable: true,
        configurable: true,
        writable: true
      });
      Object.defineProperty(state, "dotOpacities", {
        value: computed.dotOpacities,
        enumerable: true,
        configurable: true,
        writable: true
      });
      Object.defineProperty(river, "bandOpacities", {
        value: computed.bandOpacities,
        enumerable: true,
        configurable: true,
        writable: true
      });
      Object.defineProperty(river, "dotOpacities", {
        value: computed.dotOpacities,
        enumerable: true,
        configurable: true,
        writable: true
      });
    } catch (ignored) { /* ignore frozen state */ }
    if (typeof options.onChange === "function") options.onChange(state);
    return state;
  }

  function isGenericOptions(value) {
    if (!isObject(value)) return false;
    var keys = Object.keys(value);
    if (!keys.length) return false;
    return keys.every(function (key) {
      return ["view", "river", "data", "circle", "cycle", "person", "personId",
        "scope", "mode", "kind", "selectedCircle", "selectedPersonId",
        "sankey", "document", "root", "assets", "notes", "onChange",
        "render", "width", "height", "portrait", "portraits"].indexOf(key) >= 0;
    });
  }

  function validateSelection(selection, data) {
    invariant(selection && isObject(selection), "selection must be an object");
    var river = selection.river || selection;
    var scope = river.scope || selection.scope;
    invariant(["all", "circle", "person"].indexOf(scope) >= 0,
      "invalid selection scope: " + String(scope));
    var mode = river.mode || selection.mode;
    var expectedMode = scope === "all" ? "overview" : scope;
    invariant(mode === expectedMode,
      "selection mode mismatch: " + String(mode) + " != " + expectedMode);
    if (scope === "circle") {
      invariant(river.circle && river.circle === river.cycle,
        "circle selection requires circle and cycle");
    } else if (scope === "person") {
      invariant(river.personId, "person selection requires personId");
      invariant(river.deepRead === true, "person selection requires deepRead=true");
    }
    var bandMaps = [];
    if (isObject(selection.bandOpacities)) bandMaps.push(selection.bandOpacities);
    if (isObject(river.bandOpacities) && bandMaps.indexOf(river.bandOpacities) < 0) {
      bandMaps.push(river.bandOpacities);
    }
    var normalized = bandMaps.length ? normalizeRiverData(data) : null;
    bandMaps.forEach(function (bandMap) {
      normalized.layerNames.forEach(function (name) {
        var wanted = scope === "circle" && river.circle !== name ? BAND_DIM : 1;
        invariant(Math.abs(Number(bandMap[name]) - wanted) < 1e-12,
          "band opacity mismatch for " + name + ": expected " + wanted);
      });
    });
    var dotMaps = [];
    if (isObject(selection.dotOpacities)) dotMaps.push(selection.dotOpacities);
    if (isObject(river.dotOpacities) && dotMaps.indexOf(river.dotOpacities) < 0) {
      dotMaps.push(river.dotOpacities);
    }
    var normalizedDots = dotMaps.length ? normalizeRiverData(data) : null;
    dotMaps.forEach(function (dotMap) {
      normalizedDots.persons.forEach(function (person) {
        var wantedDot = scope === "circle" && person.primary_circle !== river.circle
          ? DOT_DIM
          : (scope === "person" && String(person.person_id) !== String(river.personId)
            ? DOT_DIM : DOT_REST);
        invariant(Math.abs(Number(dotMap[person.person_id]) - wantedDot) < 1e-12,
          "dot opacity mismatch for " + person.person_id + ": expected " + wantedDot);
      });
    });
    return selection;
  }

  function objectiveBio(person) {
    if (!person) return "";
    var types = Object.entries(person.typeCounts || {});
    types.sort(function (a, b) { return finite(b[1], 0) - finite(a[1], 0); });
    var top = types[0];
    var name = person.standard_name || person.person_id || "";
    return name + "，主要归入" + (person.primary_circle || "交游之圈") +
      "。与黄宾虹往来共" + finite(person.total, 0) + "次，始于" +
      finite(person.firstInteraction, START_YEAR) + "年，讫于" +
      finite(person.lastInteraction, END_YEAR) + "年，峰年在" +
      finite(person.peakYear, person.firstInteraction || START_YEAR) + "年" +
      (top ? "，往来的主要形态为" + top[0] + "（" + top[1] + "次）" : "") + "。";
  }

  function riverPersonNarrative(person) {
    if (!person) return "";
    var types = Object.entries(person.typeCounts || {});
    types.sort(function (a, b) { return finite(b[1], 0) - finite(a[1], 0); });
    var top = types[0];
    var first = finite(person.firstInteraction, person.peakYear || START_YEAR);
    var last = finite(person.lastInteraction, person.peakYear || first);
    var span = Math.max(1, last - first + 1);
    var tone = RIVER_TONES[person.primary_circle] || "往还绵长";
    var name = person.standard_name || person.person_id || "";
    return name + "归入" + (person.primary_circle || "交游之圈") + "。" + first +
      "年与黄宾虹相识，至" + last + "年仍有往还，前后" + span + "年，共" +
      finite(person.total, 0) + "次" +
      (top ? "，其中" + top[0] + "最多（" + top[1] + "次）" : "") + "。" + tone + "。";
  }

  var LOCAL_PORTRAITS = Object.freeze({
    "蔡守": "../assets/portraits/cai-shou.jpg",
    "陈去病": "../assets/portraits/chen-qubing.jpg",
    "傅雷": "../assets/portraits/fu-lei.jpg",
    "黄节": "../assets/portraits/huang-jie.jpg",
    "柳亚子": "../assets/portraits/liu-yazi.jpg",
    "齐白石": "../assets/portraits/qi-baishi.jpg",
    "王一亭": "../assets/portraits/wang-yiting.jpg",
    "徐悲鸿": "../assets/portraits/xu-beihong.jpg",
    "许承尧": "../assets/portraits/xu-chengyao.jpg",
    "叶恭绰": "../assets/portraits/ye-gongchuo.jpg",
    "俞剑华": "../assets/portraits/yu-jianhua.jpg",
    "张大千": "../assets/portraits/zhang-daqian.jpg",
    "张善孖": "../assets/portraits/zhang-shanzi.jpg"
  });

  function normalizePortraitPath(value) {
    var path = String(value == null ? "" : value).trim();
    if (!path) return "";
    if (/^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(path)) return path;
    if (path.charAt(0) === "/" || path.charAt(0) === "\\") return path;
    if (path.indexOf("../") === 0) return path;
    if (path.indexOf("assets/") === 0) return "../" + path;
    if (path.indexOf("./") === 0) return "../" + path.slice(2);
    return path;
  }

  function portraitStatusAllowed(status) {
    if (status == null) return true;
    var text = String(status).trim().toLowerCase();
    return text === "" || text === "ok" || text === "approved";
  }

  function findManifestPortrait(portraits, person) {
    if (!Array.isArray(portraits)) return "";
    var id = person.person_id != null ? String(person.person_id) : "";
    var name = person.standard_name != null ? String(person.standard_name) : "";
    var keys = [id, name, id.replace(/^person:/, "")];
    for (var i = 0; i < portraits.length; i += 1) {
      var item = portraits[i];
      if (!isObject(item)) continue;
      if (!portraitStatusAllowed(item.status)) continue;
      var objectId = item.object_id != null ? String(item.object_id) : "";
      if (!objectId || keys.indexOf(objectId) < 0) continue;
      var path = normalizePortraitPath(item.path);
      if (path) return path;
    }
    return "";
  }

  function portraitFor(person, options) {
    if (!person) return "";
    var opts = options || {};
    var assets = opts.assets || {};
    var portraits = assets.portraits || opts.portraits || {};
    var id = person.person_id != null ? String(person.person_id) : "";
    var name = person.standard_name != null ? String(person.standard_name) : "";
    if (Array.isArray(portraits)) {
      var manifestPortrait = findManifestPortrait(portraits, person);
      if (manifestPortrait) return manifestPortrait;
    } else if (portraits && isObject(portraits)) {
      var candidates = [id, name, id.replace(/^person:/, ""), person.standard_name, person.person_id];
      for (var i = 0; i < candidates.length; i += 1) {
        var key = candidates[i];
        if (key && portraits[key]) {
          if (typeof portraits[key] === "string") return portraits[key];
          var mapped = normalizePortraitPath(portraits[key].path);
          if (mapped) return mapped;
        }
      }
    }
    if (name && LOCAL_PORTRAITS[name]) return LOCAL_PORTRAITS[name];
    if (opts.portrait) return opts.portrait;
    if (person.portrait) return person.portrait;
    if (person.portrait_src) return person.portrait_src;
    return "";
  }

  function buildProfileModel(personArg, dataArg, optionsArg) {
    var options = optionsArg || {};
    var data = normalizeRiverData(dataArg != null ? dataArg : options.river);
    var person = isObject(personArg) ? findPerson(data, personArg) || personArg : findPerson(data, personArg);
    if (!person) return null;
    var first = finite(person.firstInteraction, START_YEAR);
    var last = finite(person.lastInteraction, first);
    if (last < first) last = first;
    var byYear = isObject(person.byYear) ? person.byYear : {};
    var yearRows = [];
    var maxYearCount = 1;
    var allYears = Object.keys(byYear).map(Number).filter(Number.isFinite).sort(function (a, b) { return a - b; });
    if (!allYears.length) allYears = [first];
    var minYear = Math.min(first, allYears[0]);
    var maxYear = Math.max(last, allYears[allYears.length - 1]);
    for (var year = minYear; year <= maxYear; year += 1) {
      var count = finite(byYear[String(year)], 0);
      if (count > maxYearCount) maxYearCount = count;
      yearRows.push({ year: year, count: count });
    }
    var chartWidth = Math.max(80, Math.min(300, (maxYear - minYear + 1) * 7));
    var step = chartWidth / Math.max(1, yearRows.length);
    yearRows.forEach(function (row, index) {
      row.index = index;
      row.x = index * step;
      row.width = Math.max(1.5, step - 1.2);
      row.height = Math.max(1, Math.round((row.count / maxYearCount) * 40));
      row.y = 44 - row.height;
      row.active = row.count > 0;
    });
    var types = Object.entries(person.typeCounts || {})
      .filter(function (entry) { return finite(entry[1], 0) > 0; })
      .sort(function (a, b) { return finite(b[1], 0) - finite(a[1], 0); })
      .slice(0, 6)
      .map(function (entry) { return { type: entry[0], count: finite(entry[1], 0) }; });
    var maxType = Math.max(1, types.reduce(function (max, item) {
      return Math.max(max, item.count);
    }, 1));
    types.forEach(function (item) {
      item.percent = Math.round((item.count / maxType) * 100);
    });
    var portrait = portraitFor(person, options);
    var bio = objectiveBio(person);
    var narrative = riverPersonNarrative(person);
    var firstYear = yearRows.length ? yearRows[0].year : first;
    var lastYear = yearRows.length ? yearRows[yearRows.length - 1].year : last;
    var chartId = options.chartId || "river-profile-histogram";
    return {
      person: person,
      person_id: person.person_id,
      standard_name: person.standard_name,
      primary_circle: person.primary_circle,
      firstInteraction: first,
      lastInteraction: last,
      peakYear: finite(person.peakYear, first),
      total: finite(person.total, 0),
      typeCounts: Object.assign({}, person.typeCounts || {}),
      byYear: Object.assign({}, byYear),
      years: yearRows,
      yearRows: yearRows,
      histogramBars: yearRows,
      histogram: {
        id: chartId,
        firstYear: firstYear,
        lastYear: lastYear,
        width: chartWidth,
        height: 44,
        maxCount: maxYearCount,
        bars: yearRows
      },
      types: types,
      portrait: portrait,
      bio: bio,
      narrative: narrative
    };
  }

  function renderProfileHtml(model, options) {
    if (!model) return "";
    var person = model.person;
    var portrait = model.portrait;
    var portraitTop = portrait
      ? '<div class="dossier-portrait"><img src="' + esc(portrait) + '" alt="' + esc(person.standard_name) + '"></div>'
      : '<div class="dossier-portrait">' + esc(String(person.standard_name || "").slice(0, 1)) + "</div>";
    var portraitBig = portrait
      ? '<div class="dossier-large"><img src="' + esc(portrait) + '" alt="' + esc(person.standard_name) + '"></div>'
      : '<div class="dossier-large">' + esc(String(person.standard_name || "").slice(0, 1)) + "</div>";
    var bars = model.types.map(function (item) {
      return '<div class="river-bar-row" data-type="' + esc(item.type) + '" data-count="' + item.count +
        '"><span>' + esc(item.type) + '</span><i style="width:' + item.percent + '%"></i><b>' +
        item.count + "</b></div>";
    }).join("");
    var rects = model.years.map(function (row) {
      var fill = row.count > 0 ? "#9A3B25" : "rgba(90,79,64,.18)";
      return '<rect x="' + row.x.toFixed(1) + '" y="' + row.y + '" width="' +
        row.width.toFixed(1) + '" height="' + row.height + '" fill="' + fill +
        '" data-year="' + row.year + '" data-count="' + row.count + '"></rect>';
    }).join("");
    var chart = '<div class="year-chart-wrap"><svg class="year-chart" id="' +
      esc(model.histogram.id) + '" viewBox="0 0 ' + model.histogram.width +
      ' 44" preserveAspectRatio="none" role="img" aria-label="往来年表逐年直方图">' + rects +
      '<line x1="0" y1="43.5" x2="' + model.histogram.width +
      '" y2="43.5" stroke="rgba(58,46,34,.28)" stroke-width=".7"></line></svg>' +
      '<div class="year-chart-axis"><span>' + model.histogram.firstYear + "</span><span>" +
      model.histogram.lastYear + "</span></div></div>";
    return '<button class="river-back" id="river-back" type="button">← 看完了，回长河全景</button>' +
      '<div class="dossier-head"><div><div class="dossier-kicker">' +
      esc(person.primary_circle || "") + '</div><h2>' + esc(person.standard_name || person.person_id) +
      '</h2><div class="dossier-meta"><b>' + model.total + "</b> 往来次数 · " +
      model.firstInteraction + "–" + model.lastInteraction + " · 峰年 " +
      model.peakYear + '</div></div>' + portraitTop + '</div>' +
      '<p class="drop">' + esc(model.bio) + '</p>' +
      '<h4>往来的形态</h4><div class="river-bars">' + (bars || "") + '</div>' +
      '<h4>往来年表</h4>' + chart +
      '<h4>交游一束</h4><p class="dossier-note">' + esc(model.narrative) + '</p>' +
      portraitBig;
  }

  function renderProfile(first, second, third) {
    var personArg = first;
    var dataArg = second;
    var optionsArg = third || {};
    if (isRiverStateLike(first)) {
      var st = first;
      var stData = Array.isArray(second && second.persons) ? second
        : ((second && second.river && Array.isArray(second.river.persons)) ? second.river
          : (st.riverData || (third && Array.isArray(third.persons) ? third : null)));
      personArg = (st.river && (st.river.person || st.river.personId)) || st.person || st.personId;
      dataArg = stData;
      optionsArg = isObject(second) && !Array.isArray(second.persons) && !isRiverStateLike(second)
        ? second : (third || {});
    } else if (isObject(first) && Array.isArray(first.persons) && !first.person_id &&
               isRiverStateLike(second)) {
      dataArg = first;
      personArg = (second.river && (second.river.person || second.river.personId)) ||
        second.person || second.personId;
      optionsArg = third || {};
    } else if (isObject(first) && Array.isArray(first.persons) && !first.person_id) {
      dataArg = first;
      personArg = second;
      optionsArg = third || {};
    } else if (isObject(first) && isGenericOptions(first) && !first.person_id && second != null) {
      optionsArg = first;
      personArg = second;
      dataArg = first.river || first.data || third;
    } else if (isObject(second) && isGenericOptions(second) && !second.persons) {
      optionsArg = second;
      dataArg = second.river || second.data || null;
    }
    if (typeof personArg === "string" && isObject(second) && !Array.isArray(second.persons) &&
        !second.river) {
      optionsArg = second;
    }
    var model = buildProfileModel(personArg, dataArg, optionsArg);
    return model ? renderProfileHtml(model, optionsArg) : "";
  }

  function validateProfile(profile, person) {
    invariant(profile && isObject(profile), "profile must be an object");
    var p = person || profile.person;
    invariant(p && p.person_id != null, "profile requires source person");
    var source = p.person || p;
    var byYear = isObject(source.byYear) ? source.byYear : {};
    var first = finite(source.firstInteraction, START_YEAR);
    var last = finite(source.lastInteraction, first);
    var rows = profile.years || profile.yearRows || (profile.histogram && profile.histogram.bars) || [];
    invariant(Array.isArray(rows) && rows.length === Math.max(1, last - first + 1),
      "profile histogram year span mismatch");
    var sum = 0;
    rows.forEach(function (row, index) {
      var expectedYear = first + index;
      invariant(row.year === expectedYear, "profile histogram year mismatch at " + index);
      var expectedCount = finite(byYear[String(expectedYear)], 0);
      invariant(row.count === expectedCount, "profile histogram count mismatch for " + expectedYear);
      var expectedHeight = Math.max(1, Math.round((expectedCount /
        Math.max(1, finite(profile.histogram && profile.histogram.maxCount, 1))) * 40));
      if (row.height != null) {
        invariant(row.height === expectedHeight,
          "profile histogram height mismatch for " + expectedYear);
      }
      sum += row.count;
    });
    invariant(sum === finite(source.total, sum), "profile histogram total mismatch");
    var types = profile.types || [];
    var expectedTypes = Object.entries(source.typeCounts || {})
      .filter(function (entry) { return finite(entry[1], 0) > 0; })
      .sort(function (a, b) { return finite(b[1], 0) - finite(a[1], 0); })
      .slice(0, 6);
    invariant(types.length === expectedTypes.length, "profile type count mismatch");
    types.forEach(function (item, index) {
      invariant(item.type === expectedTypes[index][0] &&
        item.count === finite(expectedTypes[index][1], 0),
        "profile type bar mismatch at " + index);
    });
    invariant(profile.bio === objectiveBio(source), "profile bio must derive from real statistics");
    invariant(profile.narrative === riverPersonNarrative(source),
      "profile narrative must derive from real statistics");
    return profile;
  }

  function wordCloudColor(t) {
    var low = [90, 79, 64];
    var high = [21, 18, 14];
    var rgb = low.map(function (value, index) {
      return Math.round(value + (high[index] - value) * t);
    });
    return "#" + rgb.map(function (value) {
      return value.toString(16).padStart(2, "0");
    }).join("");
  }

  function buildWordCloud(data) {
    var normalized = normalizeRiverData(data);
    var totals = {};
    if (normalized.interactionTypes.length) {
      normalized.interactionTypes.forEach(function (item) {
        if (item && item.type != null) totals[item.type] = finite(item.total, 0);
      });
    } else {
      normalized.persons.forEach(function (person) {
        Object.keys(person.typeCounts || {}).forEach(function (type) {
          totals[type] = (totals[type] || 0) + finite(person.typeCounts[type], 0);
        });
      });
    }
    var entries = Object.keys(totals).filter(function (type) {
      return totals[type] > 0;
    }).map(function (type) {
      return { type: type, total: totals[type] };
    });
    if (!entries.length) return [];
    entries.sort(function (a, b) {
      return b.total - a.total || compareText(a.type, b.type);
    });
    var minSqrt = Math.sqrt(Math.min.apply(null, entries.map(function (entry) { return entry.total; })));
    var maxSqrt = Math.sqrt(Math.max.apply(null, entries.map(function (entry) { return entry.total; })));
    entries.forEach(function (entry) {
      var t = maxSqrt === minSqrt ? 1 : (Math.sqrt(entry.total) - minSqrt) / (maxSqrt - minSqrt);
      entry.t = clamp(t, 0, 1);
      entry.size = Math.round((14 + entry.t * 22) * 100) / 100;
      entry.fontSize = entry.size;
      entry.color = wordCloudColor(entry.t);
    });
    return entries;
  }

  function riverExtremes(data) {
    var persons = normalizeRiverData(data).persons;
    var byTotal = null;
    var longest = null;
    var late = null;
    persons.forEach(function (person) {
      if (!byTotal || finite(person.total, 0) > finite(byTotal.total, 0) ||
          (finite(person.total, 0) === finite(byTotal.total, 0) &&
            finite(person.firstInteraction, 0) < finite(byTotal.firstInteraction, 0))) {
        byTotal = person;
      }
      var span = finite(person.lastInteraction, 0) - finite(person.firstInteraction, 0);
      var longSpan = longest ? finite(longest.lastInteraction, 0) - finite(longest.firstInteraction, 0) : -1;
      if (!longest || span > longSpan || (span === longSpan &&
          finite(person.total, 0) > finite(longest.total, 0))) {
        longest = person;
      }
    });
    var latePool = persons.filter(function (person) {
      return finite(person.firstInteraction, 0) >= 1945;
    });
    if (!latePool.length) {
      latePool = persons.slice().sort(function (a, b) {
        return finite(a.firstInteraction, 0) - finite(b.firstInteraction, 0);
      }).slice(0, 8);
    }
    latePool.forEach(function (person) {
      if (!late || finite(person.total, 0) > finite(late.total, 0)) late = person;
    });
    return { byTotal: byTotal, longest: longest, late: late };
  }

  function renderOverviewSide(data) {
    var normalized = normalizeRiverData(data);
    var persons = normalized.persons;
    var total = persons.reduce(function (sum, person) { return sum + finite(person.total, 0); }, 0);
    var cloud = buildWordCloud(normalized);
    var cloudHtml = cloud.map(function (item) {
      return '<span class="cloud-word" data-type="' + esc(item.type) + '" data-total="' +
        item.total + '" style="font-size:' + item.size.toFixed(2) + 'px;color:' +
        item.color + '">' + esc(item.type) + "</span>";
    }).join("");
    var extremes = riverExtremes(normalized);
    var longest = extremes.longest;
    var late = extremes.late;
    return '<div class="river-kicker">交游小传</div><h2>一生，画成一条河</h2>' +
      '<p class="drop">黄宾虹一生交游遍及书画、金石、诗文、出版、教育与政商六圈。河流以年为经，以圈为纬，每一条支流都是他与友人的真实往还；墨点依人物高峰之年落定，大小随往来频次而变。</p>' +
      '<div class="river-rule"></div><div class="river-big4">' +
      '<div><b>' + persons.length + '</b><span>交游人数</span></div>' +
      '<div><b>' + total + '</b><span>往来总次</span></div>' +
      '<div><b>91</b><span>春秋之间</span></div>' +
      '<div><b>6</b><span>交游之圈</span></div></div>' +
      '<h4>交游的形态</h4><div class="river-cloud">' + cloudHtml + '</div>' +
      '<h4>长河之最</h4><ul class="river-best">' +
      '<li><b>往来最密</b><span>' + esc(extremes.byTotal ? extremes.byTotal.standard_name : "—") +
      ' · ' + (extremes.byTotal ? finite(extremes.byTotal.total, 0) : 0) + '次</span></li>' +
      '<li><b>相伴最久</b><span>' + esc(longest ? longest.standard_name : "—") + ' · ' +
      (longest ? finite(longest.lastInteraction, 0) - finite(longest.firstInteraction, 0) : 0) +
      '年</span></li>' +
      '<li><b>晚岁新声</b><span>' + esc(late ? late.standard_name : "—") + ' · ' +
      (late ? finite(late.firstInteraction, START_YEAR) : "") + '年起</span></li></ul>';
  }

  function renderCircleSide(data, circle) {
    var normalized = normalizeRiverData(data);
    var persons = normalized.persons.filter(function (person) {
      return person.primary_circle === circle;
    });
    var total = persons.reduce(function (sum, person) { return sum + finite(person.total, 0); }, 0);
    var typeTotals = {};
    persons.forEach(function (person) {
      Object.keys(person.typeCounts || {}).forEach(function (type) {
        var value = finite(person.typeCounts[type], 0);
        if (value > 0) typeTotals[type] = (typeTotals[type] || 0) + value;
      });
    });
    var topTypes = Object.keys(typeTotals).map(function (type) {
      return { type: type, count: typeTotals[type] };
    }).sort(function (a, b) {
      return b.count - a.count || compareText(a.type, b.type);
    }).slice(0, 5);
    var maxType = Math.max(1, topTypes.reduce(function (max, item) {
      return Math.max(max, item.count);
    }, 1));
    topTypes.forEach(function (item) {
      item.percent = Math.round((item.count / maxType) * 100);
    });
    var bars = topTypes.map(function (item) {
      return '<div class="river-bar-row" data-type="' + esc(item.type) + '" data-count="' +
        item.count + '"><span>' + esc(item.type) + '</span><i style="width:' +
        item.percent + '%"></i><b>' + item.count + "</b></div>";
    }).join("");
    var years = [];
    persons.forEach(function (person) {
      if (person.firstInteraction != null) years.push(finite(person.firstInteraction, 0));
      if (person.lastInteraction != null) years.push(finite(person.lastInteraction, 0));
    });
    var span = years.length
      ? Math.min.apply(null, years) + "–" + Math.max.apply(null, years) : "—";
    var core = persons.slice().sort(function (a, b) {
      return finite(b.total, 0) - finite(a.total, 0) || compareText(a.person_id, b.person_id);
    }).slice(0, 12).map(function (person) {
      return '<button type="button" data-p="' + esc(person.person_id) + '">' +
        esc(person.standard_name) + " · " + finite(person.total, 0) + "</button>";
    }).join("");
    return '<button class="river-back" id="river-back" type="button">← 回长河全景</button>' +
      '<div class="river-kicker">交游之圈</div><h2>' + esc(circle) + '</h2>' +
      '<p>' + esc(RIVER_TONES[circle] || "往还绵长") +
      '。此圈核验人物 <span class="river-life-stat">' + persons.length +
      '</span> 人，往来 <span class="river-life-stat">' + total +
      '</span> 次，跨度 ' + span + '。</p><div class="river-rule"></div>' +
      '<h4>往来形态 · 前五</h4><div class="river-bars">' +
      (bars || '<span style="font-size:12px;color:#5A4F40">暂无形态统计</span>') + '</div>' +
      '<h4>前十二位核心人物</h4><div class="river-circle-people">' + core + "</div>";
  }

  function parseSideArgs(first, second, third) {
    var data = null;
    var state = null;
    var options = {};
    [first, second, third].forEach(function (arg) {
      if (arg == null) return;
      if (isObject(arg) && Array.isArray(arg.persons)) data = arg;
      else if (isObject(arg) && isRiverStateLike(arg)) state = arg;
      else if (isObject(arg)) options = arg;
    });
    if (!data && state && state.riverData) data = state.riverData;
    if (!data && global && global.HBH_RIVER) data = global.HBH_RIVER;
    return { data: normalizeRiverData(data), state: state, options: options };
  }

  function renderRiverSide(first, second, third) {
    var parsed = parseSideArgs(first, second, third);
    var data = parsed.data;
    var state = parsed.state;
    var options = parsed.options || {};
    var river = state ? (state.river || state) : {};
    if (isObject(first) && first.person_id && !state) {
      return renderProfile(first, data, options);
    }
    var mode = options.mode || river.mode || river.scope || "overview";
    if (mode === "all") mode = "overview";
    if (mode === "person" || river.person || river.personId) {
      var personArg = options.person || river.person || river.personId;
      if (personArg) return renderProfile(personArg, data, options);
    }
    var circle = options.circle || river.circle || river.cycle || null;
    if ((mode === "circle" || circle) && circle) {
      return renderCircleSide(data, circle);
    }
    return renderOverviewSide(data);
  }

  function ensureStyles(doc) {
    if (!doc || !doc.head || typeof doc.getElementById !== "function") return;
    if (doc.getElementById("hbh-river-style")) return;
    if (typeof doc.createElement !== "function") return;
    var style = doc.createElement("style");
    style.id = "hbh-river-style";
    style.textContent = RIVER_CSS;
    doc.head.appendChild(style);
  }

  function svgEl(doc, tag, attrs) {
    var el = doc.createElementNS
      ? doc.createElementNS("http://www.w3.org/2000/svg", tag)
      : doc.createElement(tag);
    var map = attrs || {};
    Object.keys(map).forEach(function (key) {
      if (map[key] != null) el.setAttribute(key, String(map[key]));
    });
    return el;
  }

  function ensureSvgClass(el, name) {
    if (!el) return;
    var current = typeof el.getAttribute === "function" ? el.getAttribute("class") : null;
    var tokens = String(current == null ? "" : current).split(/\s+/).filter(Boolean);
    if (tokens.indexOf(name) >= 0) return;
    tokens.push(name);
    if (typeof el.setAttribute === "function") {
      el.setAttribute("class", tokens.join(" "));
      return;
    }
    if (el.classList && typeof el.classList.add === "function") el.classList.add(name);
  }

  function clearElement(element) {
    if (!element) return;
    if (typeof element.replaceChildren === "function") {
      try { element.replaceChildren(); return; } catch (ignored) { /* fall through */ }
    }
    if (typeof element.removeChild === "function") {
      while (element.firstChild) element.removeChild(element.firstChild);
      return;
    }
    element.innerHTML = "";
  }

  var tipElement = null;

  function showTip(doc, event, text) {
    if (!doc || !doc.body || typeof doc.createElement !== "function") return;
    if (!tipElement || tipElement.ownerDocument !== doc) {
      tipElement = doc.createElement("div");
      tipElement.className = "river-tip";
      tipElement.style.position = "fixed";
      tipElement.style.zIndex = "100002";
      tipElement.style.background = "rgba(30,22,14,.9)";
      tipElement.style.color = "#F4F1EA";
      tipElement.style.padding = "5px 8px";
      tipElement.style.fontSize = "11px";
      tipElement.style.borderRadius = "3px";
      tipElement.style.pointerEvents = "none";
      doc.body.appendChild(tipElement);
    }
    var clientX = event && typeof event.clientX === "number" ? event.clientX : 0;
    var clientY = event && typeof event.clientY === "number" ? event.clientY : 0;
    tipElement.textContent = text;
    tipElement.style.left = (clientX + 12) + "px";
    tipElement.style.top = (clientY + 12) + "px";
    tipElement.style.display = "block";
  }

  function hideTip() {
    if (tipElement) tipElement.style.display = "none";
  }

  function syncViewButtons(root, view) {
    if (typeof Lifelines.syncViewButtons === "function") {
      Lifelines.syncViewButtons(root, view);
      return;
    }
    if (!root || !root.querySelector) return;
    var riverButton = root.querySelector("#view-river");
    var lifeButton = root.querySelector("#view-life");
    if (riverButton) {
      riverButton.classList.toggle("active", view !== "life");
      riverButton.setAttribute("aria-pressed", view !== "life" ? "true" : "false");
    }
    if (lifeButton) {
      lifeButton.classList.toggle("active", view === "life");
      lifeButton.setAttribute("aria-pressed", view === "life" ? "true" : "false");
    }
  }

  function ensureRiverShell(doc, container) {
    var existing = container.querySelector && container.querySelector("#river-main");
    if (existing) {
      return (container.querySelector && container.querySelector(".river-stage")) || container;
    }
    var stage = doc.createElement("div");
    stage.className = "river-stage";
    var main = doc.createElement("div");
    main.className = "river-main";
    main.setAttribute("id", "river-main");
    stage.appendChild(main);

    var head = doc.createElement("div");
    head.className = "river-head";
    var seal = doc.createElement("div");
    seal.className = "river-seal";
    seal.textContent = "交游";
    head.appendChild(seal);
    var headBody = doc.createElement("div");
    var eyebrow = doc.createElement("div");
    eyebrow.className = "river-eyebrow";
    eyebrow.textContent = "数字黄宾虹 · 第三章";
    var title = doc.createElement("h2");
    title.textContent = "交游长河";
    var sub = doc.createElement("p");
    sub.className = "river-sub";
    sub.textContent = "早岁徽州金石，中年海上鬻画，晚境西湖传薪。";
    headBody.appendChild(eyebrow);
    headBody.appendChild(title);
    headBody.appendChild(sub);
    head.appendChild(headBody);
    main.appendChild(head);

    var svg = doc.createElementNS
      ? doc.createElementNS("http://www.w3.org/2000/svg", "svg")
      : doc.createElement("svg");
    svg.setAttribute("id", "river-svg");
    svg.setAttribute("class", "river-svg");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "交游长河与往来形态");
    main.appendChild(svg);

    var cards = doc.createElement("div");
    cards.className = "river-cards";
    cards.setAttribute("id", "river-cards");
    main.appendChild(cards);

    var toggle = doc.createElement("div");
    toggle.className = "river-toggle";
    var viewRiver = doc.createElement("button");
    viewRiver.setAttribute("id", "view-river");
    viewRiver.className = "active";
    viewRiver.setAttribute("type", "button");
    viewRiver.setAttribute("aria-pressed", "true");
    viewRiver.textContent = "长河";
    var viewLife = doc.createElement("button");
    viewLife.setAttribute("id", "view-life");
    viewLife.setAttribute("type", "button");
    viewLife.setAttribute("aria-pressed", "false");
    viewLife.textContent = "生命线";
    toggle.appendChild(viewRiver);
    toggle.appendChild(viewLife);
    main.appendChild(toggle);

    var side = doc.createElement("aside");
    side.className = "river-side";
    side.setAttribute("id", "river-side");
    side.setAttribute("tabindex", "0");
    stage.appendChild(side);
    container.appendChild(stage);
    return stage;
  }

  function resolveRenderArgs(first, second, third) {
    var data = null;
    var state = null;
    var options = {};
    [first, second, third].forEach(function (arg) {
      if (arg == null) return;
      if (isObject(arg) && Array.isArray(arg.persons)) data = arg;
      else if (isObject(arg) && isRiverStateLike(arg)) state = arg;
      else if (isObject(arg)) options = arg;
    });
    if (isObject(first) && (first.document || first.root || first.width != null)) options = first;
    if (!data && options.river) data = options.river;
    if (!data && options.data) data = options.data;
    if (!data && state && state.riverData) data = state.riverData;
    if (!data && global && global.HBH_RIVER) data = global.HBH_RIVER;
    return { data: normalizeRiverData(data), state: state, options: options };
  }

  function renderRiverCanvas(first, second, third) {
    var parsed = resolveRenderArgs(first, second, third);
    var options = parsed.options;
    var state = parsed.state || (options.state || null);
    var data = parsed.data;
    var doc = options.document || (typeof document !== "undefined" ? document : null);
    if (!doc) return null;
    var root = options.root || null;
    if (typeof root === "string") root = doc.querySelector(root);
    if (!root) root = doc.querySelector("#river-main") || doc.querySelector(".river-main") || doc.querySelector("#river");
    if (!root) return null;
    ensureStyles(doc);
    var main = root.id === "river-main" || (root.classList && root.classList.contains("river-main"))
      ? root : (root.querySelector && root.querySelector("#river-main")) || root;
    var svg = options.svg || (root.querySelector && root.querySelector("#river-svg")) ||
      (main.querySelector && main.querySelector("#river-svg")) || null;
    var side = options.side || (root.querySelector && root.querySelector("#river-side")) ||
      (doc.querySelector && doc.querySelector("#river-side")) || null;
    var cardsBox = options.cards || (root.querySelector && root.querySelector("#river-cards")) ||
      (main.querySelector && main.querySelector("#river-cards")) || null;
    if (!svg) return null;
    if (main.classList && typeof main.classList.remove === "function") main.classList.remove("life");
    var width = Math.max(320, finite(options.width, finite(main.clientWidth,
      finite(doc.defaultView && doc.defaultView.innerWidth, 0) > 366
        ? doc.defaultView.innerWidth - 366 : 1200)));
    var height = Math.max(300, finite(options.height, finite(main.clientHeight,
      finite(doc.defaultView && doc.defaultView.innerHeight, 800))));
    var layout = Layout.buildRiverLayout(data, { width: width, height: height });
    var river = state ? ensureRiverState(state) : {
      view: "river", scope: "all", mode: "overview", circle: null, cycle: null,
      person: null, personId: null, deepRead: false
    };
    if (river.scope === "all" && !river.circle && !river.person && !river.personId) {
      river.mode = "overview";
    }
    var selectedCircle = river.circle || river.cycle || null;
    var selectedPersonId = river.personId || river.person_id || null;
    if (selectedPersonId && !river.person) river.person = findPerson(data, selectedPersonId);
    if (!selectedPersonId && river.person) {
      selectedPersonId = river.person.person_id;
      river.personId = selectedPersonId;
    }
    var mode = river.mode || (selectedPersonId ? "person" : (selectedCircle ? "circle" : "overview"));

    var selectPersonFn = function (person) {
      var id = isObject(person) ? person.person_id : person;
      if (typeof options.selectPerson === "function") return options.selectPerson(id, person);
      if (typeof options.onPerson === "function") return options.onPerson(id, person);
      if (state) {
        selectScope(state, "person", id, { river: data });
        if (typeof options.rerender === "function") options.rerender();
      }
    };
    var selectCircleFn = function (circle) {
      if (typeof options.selectCircle === "function") return options.selectCircle(circle);
      if (typeof options.onCircle === "function") return options.onCircle(circle);
      if (state) {
        selectScope(state, circle ? "circle" : "all", circle || null, { river: data });
        if (typeof options.rerender === "function") options.rerender();
      }
    };
    var backFn = function () {
      if (typeof options.back === "function") return options.back();
      if (state) {
        selectScope(state, "all", null, { river: data });
        if (typeof options.rerender === "function") options.rerender();
      }
    };

    svg.setAttribute("viewBox", "0 0 " + width + " " + height);
    svg.style.width = "100%";
    svg.style.height = "100%";
    ensureSvgClass(svg, "river-svg");
    clearElement(svg);

    var defs = svgEl(doc, "defs", {});
    layout.bandList.forEach(function (band, index) {
      var pattern = svgEl(doc, "pattern", {
        id: band.patternId || ("riverPat" + index),
        width: band.textureSize || 7,
        height: band.textureSize || 7,
        patternUnits: "userSpaceOnUse"
      });
      pattern.innerHTML = band.pattern;
      defs.appendChild(pattern);
    });
    svg.appendChild(defs);

    var bands = [];
    layout.layerNames.forEach(function (circle, index) {
      var band = layout.bands[circle];
      if (!band) return;
      var opacity = bandOpacity(circle, selectedCircle);
      var group = svgEl(doc, "g", {
        "class": "river-band",
        "data-circle": circle,
        "data-opacity": opacity,
        opacity: opacity,
        style: "cursor:pointer"
      });
      var pathD = Layout.bandPath(band, layout.stack.xs);
      var edgeD = Layout.bandEdgePath(band, layout.stack.xs);
      group.appendChild(svgEl(doc, "path", {
        d: pathD, fill: band.color, opacity: 0.95,
        stroke: "none", "class": "river-band-base"
      }));
      group.appendChild(svgEl(doc, "path", {
        d: pathD, fill: "url(#" + (band.patternId || ("riverPat" + index)) + ")",
        opacity: 0.62, stroke: "none", "pointer-events": "none", "class": "river-band-texture"
      }));
      group.appendChild(svgEl(doc, "path", {
        d: edgeD, fill: "none", stroke: "rgba(255,255,255,.42)",
        "stroke-width": 0.9, opacity: 0.85, "pointer-events": "none", "class": "river-band-edge"
      }));
      group.addEventListener("click", function (event) {
        if (event && event.stopPropagation) event.stopPropagation();
        selectCircleFn(selectedCircle === circle ? null : circle);
      });
      svg.appendChild(group);
      bands.push({ circle: circle, opacity: opacity, element: group });

      if (band.maxH >= 30) {
        var labelX = clamp(layout.stack.xAt(band.maxIdx), layout.stack.left + 52, layout.stack.right - 52);
        var labelY = band.centerAt[band.maxIdx];
        var labelWidth = Math.max(72, circle.length * 13 + 34);
        var cap = svgEl(doc, "g", {
          "class": "river-band-label",
          "data-circle": circle,
          style: "cursor:pointer"
        });
        cap.appendChild(svgEl(doc, "rect", {
          x: labelX - labelWidth / 2, y: labelY - 10,
          width: labelWidth, height: 20, rx: 10,
          fill: "rgba(244,241,234,.94)", stroke: "rgba(58,46,34,.18)", "stroke-width": 0.7
        }));
        var labelText = svgEl(doc, "text", {
          x: labelX, y: labelY + 4, "text-anchor": "middle",
          "font-size": 11, "font-weight": 700, fill: COLORS.ink
        });
        labelText.textContent = "● " + circle;
        cap.appendChild(labelText);
        cap.addEventListener("click", function (event) {
          if (event && event.stopPropagation) event.stopPropagation();
          selectCircleFn(selectedCircle === circle ? null : circle);
        });
        svg.appendChild(cap);
      }
    });

    var dotLayer = svgEl(doc, "g", { "class": "river-dots" });
    var dots = [];
    layout.dots.forEach(function (dot) {
      var person = dot.p || findPerson(data, dot.person_id) || {};
      var selected = selectedPersonId && String(dot.person_id) === String(selectedPersonId);
      var opacity = selected ? 1 : dotOpacity(person, { circle: selectedCircle, personId: selectedPersonId });
      var radius = selected ? dot.r + 2.2 : dot.r;
      var circleEl = svgEl(doc, "circle", {
        cx: dot.x.toFixed(1),
        cy: dot.y.toFixed(1),
        r: radius.toFixed(2),
        fill: dot.color || riverColor(person.primary_circle),
        stroke: selected ? COLORS.redBright : "rgba(244,241,234,.92)",
        "stroke-width": selected ? 1.8 : 0.75,
        opacity: opacity,
        "data-opacity": opacity,
        "data-person-id": dot.person_id,
        "data-circle": person.primary_circle || "",
        "data-year": dot.peakYear,
        style: "cursor:pointer",
        "class": "river-dot" + (selected ? " selected" : "")
      });
      var title = svgEl(doc, "title", {});
      title.textContent = (person.standard_name || dot.person_id) + " · " +
        (person.primary_circle || "") + " · " + finite(person.total, 0) + "次 · " +
        finite(person.firstInteraction, START_YEAR) + "–" + finite(person.lastInteraction, END_YEAR);
      circleEl.appendChild(title);
      var tip = title.textContent;
      circleEl.addEventListener("mouseenter", function (event) { showTip(doc, event, tip); });
      circleEl.addEventListener("mousemove", function (event) { showTip(doc, event, tip); });
      circleEl.addEventListener("mouseleave", function () { hideTip(); });
      circleEl.addEventListener("click", function (event) {
        if (event && event.stopPropagation) event.stopPropagation();
        selectPersonFn(person);
      });
      dotLayer.appendChild(circleEl);
      dots.push({
        person_id: dot.person_id,
        opacity: opacity,
        r: radius,
        element: circleEl
      });
    });
    svg.appendChild(dotLayer);

    var cards = [];
    if (cardsBox) clearElement(cardsBox);
    if (cardsBox && mode !== "person") {
      layout.cards.forEach(function (card) {
        var person = card.person || card.p || findPerson(data, card.person_id) || {};
        var dim = selectedCircle && person.primary_circle !== selectedCircle;
        var selected = selectedPersonId && String(person.person_id) === String(selectedPersonId);
        var el = doc.createElement("div");
        el.className = "p-card" + (dim ? " dim" : "") + (selected ? " sel" : "");
        el.style.left = card.left + "px";
        el.style.top = card.top + "px";
        el.dataset.person = person.person_id;
        el.setAttribute("data-person", person.person_id);
        if (dim) el.setAttribute("data-dim", "true");
        var portrait = portraitFor(person, options);
        var face = portrait
          ? '<div class="face"><img src="' + esc(portrait) + '" alt="' + esc(person.standard_name) + '"></div>'
          : '<div class="face seal-face" style="background:' + esc(riverColor(person.primary_circle)) +
            '33;color:' + esc(riverColor(person.primary_circle)) + ';border:1px solid ' +
            esc(riverColor(person.primary_circle)) + '55">' + esc(String(person.standard_name || "").slice(0, 1)) + "</div>";
        var tone = RIVER_NOTES[person.standard_name] || card.tone ||
          RIVER_TONES[person.primary_circle] || "往还绵长，情谊如初";
        el.innerHTML = face + '<div class="pc-body"><span class="pc-name">' +
          esc(person.standard_name) + '</span><span class="pc-note">' + esc(tone) +
          "<br>" + finite(person.firstInteraction, START_YEAR) + "–" +
          finite(person.lastInteraction, END_YEAR) + " · " + finite(person.total, 0) + "次</span></div>";
        el.addEventListener("click", function (event) {
          if (event && event.stopPropagation) event.stopPropagation();
          selectPersonFn(person);
        });
        cardsBox.appendChild(el);
        cards.push({
          person_id: person.person_id,
          left: card.left,
          top: card.top,
          width: card.width,
          height: card.height,
          note: tone,
          dim: Boolean(dim),
          element: el
        });
        var nx = Math.max(card.left, Math.min(card.left + card.width, card.dot.x));
        var ny = Math.max(card.top, Math.min(card.top + card.height, card.dot.y));
        svg.appendChild(svgEl(doc, "line", {
          x1: nx.toFixed(1), y1: ny.toFixed(1),
          x2: card.dot.x.toFixed(1), y2: card.dot.y.toFixed(1),
          stroke: "rgba(58,46,34,.36)", "stroke-width": 0.7,
          opacity: dim ? 0.18 : 0.8, "pointer-events": "none",
          "data-person-id": person.person_id, "class": "river-leader"
        }));
        svg.appendChild(svgEl(doc, "circle", {
          cx: card.dot.x.toFixed(1), cy: card.dot.y.toFixed(1),
          r: (card.dot.r + 3.6).toFixed(2), fill: "none", stroke: COLORS.redBright,
          "stroke-width": 1.1, opacity: dim ? 0.2 : 0.82, "pointer-events": "none",
          "data-person-id": person.person_id, "class": "river-card-ring"
        }));
      });
    }

    var axisY = height - 120;
    PERIODS.forEach(function (period) {
      var x = layout.stack.left + ((period.start - START_YEAR) / YEAR_SPAN) * (layout.stack.right - layout.stack.left);
      var w = ((period.end - period.start) / YEAR_SPAN) * (layout.stack.right - layout.stack.left);
      svg.appendChild(svgEl(doc, "rect", {
        x: x.toFixed(1), y: axisY, width: Math.max(2, w).toFixed(1), height: 9,
        fill: period.color, rx: 1, "data-period": period.name, "class": "river-period"
      }));
      var periodLabel = svgEl(doc, "text", {
        x: (x + 4).toFixed(1), y: axisY - 5, "font-size": 10.5,
        fill: "#3A2E22", "font-weight": 700, "class": "river-period-label"
      });
      periodLabel.textContent = period.name;
      svg.appendChild(periodLabel);
    });

    ANCHORS.forEach(function (anchor) {
      var x = layout.stack.left + ((anchor.year - START_YEAR) / YEAR_SPAN) * (layout.stack.right - layout.stack.left);
      svg.appendChild(svgEl(doc, "line", {
        x1: x.toFixed(1), y1: layout.stack.top,
        x2: x.toFixed(1), y2: axisY + 9,
        stroke: COLORS.redBright, "stroke-width": 1,
        "stroke-dasharray": "3 3", opacity: 0.72,
        "data-year": anchor.year, "data-label": anchor.label,
        "class": "river-anchor"
      }));
      var anchorLabel = svgEl(doc, "text", {
        x: x.toFixed(1), y: axisY - 18, "text-anchor": "middle",
        "font-size": 9.5, "font-weight": 700, fill: COLORS.redBright,
        "data-year": anchor.year, "class": "river-anchor-label"
      });
      anchorLabel.textContent = anchor.year + " " + anchor.label;
      svg.appendChild(anchorLabel);
    });

    for (var tickYear = 1870; tickYear <= 1950; tickYear += 10) {
      var tickX = layout.stack.left + ((tickYear - START_YEAR) / YEAR_SPAN) * (layout.stack.right - layout.stack.left);
      svg.appendChild(svgEl(doc, "line", {
        x1: tickX.toFixed(1), y1: axisY + 12, x2: tickX.toFixed(1), y2: axisY + 17,
        stroke: "rgba(58,46,34,.38)", "stroke-width": 0.8, "class": "river-tick"
      }));
      var tickText = svgEl(doc, "text", {
        x: tickX.toFixed(1), y: axisY + 29, "font-size": 9.5,
        fill: "#5A4F40", "text-anchor": "middle", "class": "river-tick-label"
      });
      tickText.textContent = String(tickYear);
      svg.appendChild(tickText);
    }

    var legends = svgEl(doc, "g", { "class": "river-legend" });
    var legendX = layout.stack.left;
    layout.layerNames.forEach(function (circle) {
      var group = svgEl(doc, "g", {
        style: "cursor:pointer", "data-circle": circle, "class": "river-legend-item"
      });
      group.appendChild(svgEl(doc, "rect", {
        x: legendX, y: height - 72, width: 11, height: 8, rx: 1.5,
        fill: riverColor(circle), "data-circle": circle
      }));
      var legendText = svgEl(doc, "text", {
        x: legendX + 15, y: height - 64, "font-size": 10, fill: "#3A2E22"
      });
      legendText.textContent = circle;
      group.appendChild(legendText);
      group.addEventListener("click", function (event) {
        if (event && event.stopPropagation) event.stopPropagation();
        selectCircleFn(selectedCircle === circle ? null : circle);
      });
      legends.appendChild(group);
      legendX += circle.length * 10.5 + 34;
    });
    svg.appendChild(legends);

    var personsTotal = data.persons.reduce(function (sum, person) {
      return sum + finite(person.total, 0);
    }, 0);
    var footer = svgEl(doc, "text", {
      x: layout.stack.left, y: height - 36, "font-size": 10, fill: "#5A4F40"
    });
    footer.textContent = "核验交游人物 " + data.persons.length + " 人 · 往来共 " + personsTotal +
      " 次 · 六圈依年谱核验交游记录展开";
    svg.appendChild(footer);
    var hint = svgEl(doc, "text", {
      x: layout.stack.right, y: height - 36, "font-size": 10,
      fill: "#5A4F40", "text-anchor": "end"
    });
    hint.textContent = "点河带或图例聚焦圈层 · 点墨点或人物卡深读";
    svg.appendChild(hint);

    svg.onclick = function () {
      if (selectedCircle || selectedPersonId) backFn();
    };

    if (side) {
      side.innerHTML = renderRiverSide(data, state, {
        mode: mode,
        circle: selectedCircle,
        person: river.person,
        personId: selectedPersonId,
        assets: options.assets,
        portraits: options.portraits
      });
    }
    syncViewButtons(root, "river");
    return {
      layout: layout,
      layoutResult: layout,
      stack: layout.stack,
      bands: bands,
      dots: dots,
      cards: cards,
      data: data,
      state: state,
      width: width,
      height: height,
      mode: mode,
      selectedCircle: selectedCircle,
      selectedPersonId: selectedPersonId
    };
  }

  function renderLifelineView(options) {
    var opts = options || {};
    var root = opts.root;
    var doc = opts.document || (typeof document !== "undefined" ? document : null);
    if (!doc) return null;
    ensureStyles(doc);
    var main = opts.main || (root && root.querySelector && root.querySelector("#river-main"));
    if (main && main.classList && typeof main.classList.add === "function") {
      main.classList.add("life");
      main.style.overflow = "hidden";
    }
    var state = opts.state || {};
    if (!state.river) state.river = { view: "life", spot: null, sankey: null };
    state.river.view = "life";
    var result = Lifelines.renderLifelines({
      root: root,
      document: doc,
      state: state,
      river: opts.river || opts.data || state.riverData,
      width: opts.width,
      height: opts.height,
      assets: opts.assets,
      notes: opts.notes,
      onSelect: opts.onSelect,
      onSpot: opts.onSpot
    });
    syncViewButtons(root, "life");
    return result;
  }

  function renderRiver(first, second, third) {
    var parsed = resolveRenderArgs(first, second, third);
    var options = parsed.options;
    var state = parsed.state || options.state || null;
    var data = parsed.data;
    var doc = options.document || (typeof document !== "undefined" ? document : null);
    if (!doc) return null;
    var root = options.root || null;
    if (typeof root === "string") root = doc.querySelector(root);
    if (!root) root = doc.querySelector(".river-stage") || doc.querySelector("#river") || doc.body;
    if (!root) return null;
    var stage = root.classList && root.classList.contains("river-stage")
      ? root : (root.querySelector && root.querySelector(".river-stage")) || ensureRiverShell(doc, root);
    if (!state) state = { river: { view: "river", scope: "all", circle: null, cycle: null, person: null, personId: null, deepRead: false } };
    var river = ensureRiverState(state);
    state.riverData = data;
    if (!river.view) river.view = "river";
    if (!river.scope) river.scope = river.personId ? "person" : (river.circle || river.cycle ? "circle" : "all");
    if (!river.mode) river.mode = river.personId ? "person" : (river.circle || river.cycle ? "circle" : "overview");
    var main = stage.querySelector && stage.querySelector("#river-main");
    var width = finite(options.width, finite(main && main.clientWidth,
      finite(doc.defaultView && doc.defaultView.innerWidth, 0) > 366
        ? doc.defaultView.innerWidth - 366 : 1200));
    var height = finite(options.height, finite(main && main.clientHeight,
      finite(doc.defaultView && doc.defaultView.innerHeight, 800)));
    var rerender = function () {
      return renderRiver(Object.assign({}, options, {
        document: doc, root: stage, state: state, river: data, width: width, height: height
      }));
    };
    var common = Object.assign({}, options, {
      document: doc,
      root: stage,
      state: state,
      river: data,
      width: width,
      height: height,
      rerender: rerender,
      selectPerson: function (id, person) {
        var targetId = id != null ? id : (isObject(person) ? person.person_id : null);
        selectScope(state, "person", targetId, { river: data, view: "river" });
        return rerender();
      },
      selectCircle: function (circle) {
        selectScope(state, circle ? "circle" : "all", circle, { river: data, view: "river" });
        return rerender();
      },
      back: function () {
        selectScope(state, "all", null, { river: data, view: "river" });
        return rerender();
      }
    });
    if (river.view === "life") {
      return renderLifelineView(common);
    }
    if (main && main.classList && typeof main.classList.remove === "function") main.classList.remove("life");
    return renderRiverCanvas(common);
  }

  function bindSideHandlers(side, state, data, rerender) {
    if (!side || typeof side.querySelector !== "function") return;
    try {
      var back = side.querySelector("#river-back");
      if (back && typeof back.addEventListener === "function") {
        back.addEventListener("click", function (event) {
          if (event && event.preventDefault) event.preventDefault();
          selectScope(state, "all", null, { river: data, view: "river" });
          rerender();
        });
      }
      if (typeof side.querySelectorAll === "function") {
        var buttons = side.querySelectorAll("[data-p]");
        for (var i = 0; i < buttons.length; i += 1) {
          (function (button) {
            if (!button || typeof button.addEventListener !== "function") return;
            button.addEventListener("click", function (event) {
              if (event && event.preventDefault) event.preventDefault();
              selectScope(state, "person", button.dataset ? button.dataset.p : button.getAttribute("data-p"), {
                river: data,
                view: "river"
              });
              rerender();
            });
          })(buttons[i]);
        }
      }
    } catch (ignored) { /* fake DOMs may not implement selectors */ }
  }

  function mountRiver(container, options) {
    var opts = options || {};
    var doc = opts.document || (typeof document !== "undefined" ? document : null);
    if (!doc) return null;
    ensureStyles(doc);
    var root = container || opts.root || doc.querySelector("#river") || doc.querySelector(".river-stage");
    if (typeof root === "string") root = doc.querySelector(root);
    if (!root) {
      root = doc.createElement("section");
      root.id = "river";
      root.className = "screen";
      if (doc.body && doc.body.appendChild) doc.body.appendChild(root);
    }
    var stage = ensureRiverShell(doc, root);
    var state = opts.state || { river: {
      view: "river", scope: "all", mode: "overview", circle: null, cycle: null,
      person: null, personId: null, deepRead: false, epoch: 0, spot: null, sankey: null
    } };
    var river = ensureRiverState(state);
    var data = normalizeRiverData(opts.river || opts.data || state.riverData ||
      (global && global.HBH_RIVER) || null);
    state.riverData = data;
    if (river.personId && !river.person) river.person = findPerson(data, river.personId);
    if (river.person && !river.personId) river.personId = river.person.person_id;
    if (river.circle && !river.cycle) river.cycle = river.circle;
    if (river.cycle && !river.circle) river.circle = river.cycle;
    if (!river.mode) {
      river.mode = river.personId ? "person" : (river.circle ? "circle" : "overview");
    }
    if (!river.scope) {
      river.scope = river.personId ? "person" : (river.circle ? "circle" : "all");
    }
    var main = stage.querySelector && stage.querySelector("#river-main");
    var side = stage.querySelector && stage.querySelector("#river-side");
    var svg = stage.querySelector && stage.querySelector("#river-svg");
    var lastResult = null;

    function dimensions() {
      var width = Math.max(320, finite(opts.width, finite(main && main.clientWidth,
        finite(doc.defaultView && doc.defaultView.innerWidth, 0) > 366
          ? doc.defaultView.innerWidth - 366 : 1200)));
      var height = Math.max(300, finite(opts.height, finite(main && main.clientHeight,
        finite(doc.defaultView && doc.defaultView.innerHeight, 800))));
      return { width: width, height: height };
    }

    function renderCurrent() {
      if (river.view === "life") {
        var dim = dimensions();
        lastResult = renderLifelineView({
          document: doc,
          root: stage,
          main: main,
          side: side,
          svg: svg,
          state: state,
          river: data,
          width: dim.width,
          height: dim.height,
          assets: opts.assets,
          notes: opts.notes,
          onSelect: function (spot, row) {
            if (spot) {
              river.personId = spot;
              river.person = findPerson(data, spot) || row;
              river.deepRead = true;
            } else {
              river.personId = null;
              river.person = null;
              river.deepRead = false;
            }
          }
        });
        return lastResult;
      }
      if (main && main.classList && typeof main.classList.remove === "function") {
        main.classList.remove("life");
      }
      var dim2 = dimensions();
      lastResult = renderRiverCanvas({
        document: doc,
        root: stage,
        main: main,
        svg: svg,
        side: side,
        state: state,
        river: data,
        width: dim2.width,
        height: dim2.height,
        assets: opts.assets,
        notes: opts.notes,
        rerender: renderCurrent,
        selectPerson: function (id, person) {
          var targetId = id != null ? id : (isObject(person) ? person.person_id : null);
          selectScope(state, "person", targetId, { river: data, view: "river" });
          renderCurrent();
          return controller;
        },
        selectCircle: function (circle) {
          selectScope(state, circle ? "circle" : "all", circle, { river: data, view: "river" });
          renderCurrent();
          return controller;
        },
        back: function () {
          selectScope(state, "all", null, { river: data, view: "river" });
          renderCurrent();
          return controller;
        }
      });
      bindSideHandlers(side, state, data, renderCurrent);
      return lastResult;
    }

    function setView(view) {
      river.view = view === "life" ? "life" : "river";
      renderCurrent();
      syncViewButtons(stage, river.view);
      return controller;
    }

    var riverButton = stage.querySelector ? stage.querySelector("#view-river") : null;
    var lifeButton = stage.querySelector ? stage.querySelector("#view-life") : null;
    if (riverButton) riverButton.addEventListener("click", function () { setView("river"); });
    if (lifeButton) lifeButton.addEventListener("click", function () { setView("life"); });

    var controller = {
      root: stage,
      main: main,
      side: side,
      svg: svg,
      state: state,
      riverData: data,
      render: renderCurrent,
      rerender: renderCurrent,
      setView: setView,
      showRiver: function () { return setView("river"); },
      showLife: function () { return setView("life"); },
      selectScope: function (scope, value, options2) {
        var opts2 = Object.assign({ river: data }, options2 || {});
        if (scope != null && isObject(scope) && !Array.isArray(scope) &&
            (isRiverStateLike(scope) || scope.river)) {
          return selectScope(scope, value, options2);
        }
        selectScope(state, scope, value, opts2);
        renderCurrent();
        return controller;
      },
      selectCircle: function (circle) {
        var next = circle === undefined ? null : circle;
        selectScope(state, next ? "circle" : "all", next, { river: data, view: "river" });
        renderCurrent();
        return controller;
      },
      selectPerson: function (person) {
        var targetId = isObject(person) ? (person.person_id != null ? person.person_id : person.standard_name) : person;
        selectScope(state, targetId ? "person" : "all", targetId || null, { river: data, view: "river" });
        renderCurrent();
        return controller;
      },
      openPerson: function (person) { return controller.selectPerson(person); },
      backToOverview: function () {
        selectScope(state, "all", null, { river: data, view: "river" });
        renderCurrent();
        return controller;
      },
      getLayout: function () { return lastResult && (lastResult.layout || lastResult.layoutResult); },
      getResult: function () { return lastResult; },
      getLife: function () {
        if (Lifelines && typeof Lifelines.buildLifelines === "function") {
          return Lifelines.buildLifelines(data, {
            width: dimensions().width,
            height: dimensions().height,
            selected: river.spot || river.personId
          });
        }
        return null;
      },
      getFlows: function () {
        if (Lifelines && typeof Lifelines.buildFlows === "function") {
          return Lifelines.buildFlows(data);
        }
        return null;
      },
      getProfile: function (person) {
        var target = person || river.person || river.personId;
        if (!target) return null;
        return buildProfileModel(target, data, { assets: opts.assets, portraits: opts.portraits });
      },
      renderProfile: function (person) {
        return renderProfile(person || river.person || river.personId, data, { assets: opts.assets, portraits: opts.portraits });
      },
      resize: function (width, height) {
        if (width != null) opts.width = width;
        if (height != null) opts.height = height;
        renderCurrent();
        return controller;
      },
      destroy: function () {
        hideTip();
      }
    };

    try {
      Object.defineProperty(stage, "__riverController", {
        value: controller, enumerable: false, configurable: true, writable: true
      });
    } catch (ignored) { /* ignore non-extensible roots */ }

    renderCurrent();
    syncViewButtons(stage, river.view);
    return controller;
  }

  function initRiver(container, options) {
    return mountRiver(container, options);
  }

  var api = {
    START_YEAR: START_YEAR,
    END_YEAR: END_YEAR,
    YEAR_SPAN: YEAR_SPAN,
    BAND_DIM: BAND_DIM,
    DOT_DIM: DOT_DIM,
    DOT_REST: DOT_REST,
    COLORS: COLORS,
    RIVER_COLORS: RIVER_COLORS,
    RIVER_TONES: RIVER_TONES,
    RIVER_NOTES: RIVER_NOTES,
    RIVER_FEATURED: RIVER_FEATURED,
    PERIODS: PERIODS,
    ANCHORS: ANCHORS,
    RIVER_CSS: RIVER_CSS,
    RIVER_STYLE: RIVER_CSS,
    riverColor: riverColor,
    normalizeRiverData: normalizeRiverData,
    findPerson: findPerson,
    bandOpacity: bandOpacity,
    dotOpacity: dotOpacity,
    selectScope: selectScope,
    validateSelection: validateSelection,
    objectiveBio: objectiveBio,
    riverPersonNarrative: riverPersonNarrative,
    buildProfile: buildProfileModel,
    buildProfileModel: buildProfileModel,
    renderProfileHtml: renderProfileHtml,
    renderProfile: renderProfile,
    validateProfile: validateProfile,
    buildWordCloud: buildWordCloud,
    riverExtremes: riverExtremes,
    renderOverviewSide: renderOverviewSide,
    renderCircleSide: renderCircleSide,
    renderRiverSide: renderRiverSide,
    renderRiverCanvas: renderRiverCanvas,
    renderRiverCanvasView: renderRiverCanvas,
    renderLifeline: renderLifelineView,
    renderLifelines: renderLifelineView,
    renderRiver: renderRiver,
    ensureStyles: ensureStyles,
    ensureRiverShell: ensureRiverShell,
    syncViewButtons: syncViewButtons,
    mountRiver: mountRiver,
    initRiver: initRiver,
    bindRiver: mountRiver
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (global) {
    global.HBHRiver = api;
    global.HBH = global.HBH || {};
    global.HBH.river = api;
    Object.keys(api).forEach(function (key) {
      if (typeof global[key] === "undefined") global[key] = api[key];
    });
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
