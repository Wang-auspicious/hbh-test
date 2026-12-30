/* Application shell: mounts five screens, shared store, navigation, assistant and resize. */
(function (global, factory) {
  var api = factory(global);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (global) {
    global.HBH = global.HBH || {};
    global.HBH.app = api;
    global.HBH.mountApp = api.mountApp;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (global) {
  "use strict";

  var SCREENS = Object.freeze(["prologue", "map", "atlas", "river", "brush"]);
  var RESIZE_DEBOUNCE_MS = 120;
  var YEAR_MIN = 1865;
  var YEAR_MAX = 1955;

  function hasOwn(value, key) {
    return Object.prototype.hasOwnProperty.call(value, key);
  }

  function isObject(value) {
    return Boolean(value) && typeof value === "object" && !Array.isArray(value);
  }

  function finite(value, fallback) {
    var n = Number(value);
    return Number.isFinite(n) ? n : fallback;
  }

  function assertionError(message) {
    var error = new Error(message);
    error.name = "AssertionError";
    error.code = "ERR_ASSERTION";
    return error;
  }

  function invariant(condition, message) {
    if (!condition) throw assertionError(String(message || "assertion failed"));
  }

  function isEditable(target) {
    if (!target || typeof target !== "object") return false;
    var tag = target.tagName ? String(target.tagName).toUpperCase() : "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
    if (target.isContentEditable === true) return true;
    if (typeof target.getAttribute === "function") {
      var editable = target.getAttribute("contenteditable");
      if (editable != null && String(editable).toLowerCase() !== "false") return true;
    }
    if (typeof target.closest === "function") {
      try {
        if (target.closest("input,textarea,select,[contenteditable]:not([contenteditable='false'])")) {
          return true;
        }
      } catch (error) { /* ignore selector limitations */ }
    }
    return false;
  }

  function isComposing(event) {
    if (!event) return false;
    return event.isComposing === true || event.keyCode === 229 || event.which === 229 ||
      event.key === "Process";
  }

  function decorateState(state) {
    if (!state || typeof state !== "object") return state;
    if (state.__hbhAppAliases) return state;
    var aliases = {
      activeScreen: function () { return this.screen; },
      selectedYear: function () { return this.map ? this.map.year : null; },
      selectedPlace: function () { return this.atlas ? this.atlas.placeId : null; },
      selectedPerson: function () { return this.river ? this.river.personId : null; },
      selectedWork: function () { return this.atlas ? this.atlas.workId : null; },
      mapPaused: function () { return this.map ? Boolean(this.map.paused) : false; },
      journeyHidden: function () { return this.atlas ? !this.atlas.visible : false; }
    };
    try {
      Object.defineProperty(state, "__hbhAppAliases", {
        value: true,
        enumerable: false,
        configurable: true
      });
      Object.keys(aliases).forEach(function (name) {
        if (hasOwn(state, name)) return;
        Object.defineProperty(state, name, {
          enumerable: false,
          configurable: true,
          get: aliases[name]
        });
      });
    } catch (error) { /* ignore non-extensible states */ }
    return state;
  }

  function validateAppState(state) {
    invariant(state && typeof state === "object", "app state must be an object");
    invariant(SCREENS.indexOf(state.screen) !== -1,
      "exactly one active screen must be one of the five screens: " + String(state.screen));
    invariant(isObject(state.map) && isObject(state.atlas) && isObject(state.river) &&
      isObject(state.brush) && isObject(state.nav),
      "shared app state must carry map, atlas, river, brush and nav slices");
    invariant(Number.isInteger(state.map.year) && state.map.year >= YEAR_MIN &&
      state.map.year <= YEAR_MAX,
      "selectedYear must be an integer within 1865-1955");
    if (hasOwn(state, "activeScreen")) {
      invariant(state.activeScreen === state.screen,
        "activeScreen alias must match the single active screen");
    }
    if (hasOwn(state, "selectedYear")) {
      invariant(state.selectedYear === state.map.year,
        "selectedYear alias must match map year");
    }
    if (hasOwn(state, "selectedPlace")) {
      invariant(state.selectedPlace === state.atlas.placeId,
        "selectedPlace alias must match atlas place selection");
    }
    if (hasOwn(state, "selectedPerson")) {
      invariant(state.selectedPerson === state.river.personId,
        "selectedPerson alias must match river person selection");
    }
    if (hasOwn(state, "selectedWork")) {
      invariant(state.selectedWork === state.atlas.workId,
        "selectedWork alias must match atlas work selection");
    }
    if (hasOwn(state, "mapPaused")) {
      invariant(Boolean(state.mapPaused) === Boolean(state.map.paused),
        "mapPaused alias must match map paused state");
    }
    if (hasOwn(state, "journeyHidden")) {
      invariant(Boolean(state.journeyHidden) === !state.atlas.visible,
        "journeyHidden alias must mirror hidden atlas trail");
    }
    if (state.screen !== "map") {
      invariant(!state.map.frameActive, "offscreen map must not keep an active animation frame");
      invariant(!state.map.playing, "offscreen map must not keep playing");
    }
    if (state.screen !== "atlas") {
      invariant(!state.atlas.frameActive, "offscreen atlas must not keep an active animation frame");
    }
    if (state.map.frameActive) {
      invariant(state.screen === "map" && state.map.playing === true &&
        state.map.paused === false,
        "active map frame requires the map screen and playing state");
    }
    if (state.atlas.frameActive) {
      invariant(state.screen === "atlas" && state.atlas.playing === true,
        "active atlas frame requires the atlas screen and playing state");
    }
    return true;
  }

  function moduleFrom(options, explicitKey, globalKeys, requestPath) {
    if (options.modules && options.modules[explicitKey]) return options.modules[explicitKey];
    var keys = globalKeys || [];
    for (var i = 0; i < keys.length; i += 1) {
      if (global && global[keys[i]]) return global[keys[i]];
    }
    if (global && global.HBH) {
      for (var j = 0; j < keys.length; j += 1) {
        if (global.HBH[keys[j]]) return global.HBH[keys[j]];
      }
    }
    if (typeof require === "function") {
      try { return require(requestPath); } catch (error) { /* optional in minimal harness */ }
    }
    return null;
  }

  function loadNodeData() {
    if (typeof require !== "function") return;
    if (global && global.LIFE_JOURNEY && global.HBH_ATLAS && global.HBH_RIVER &&
      global.HBH_BRUSH && global.HBH_OVERVIEW) return;
    ["life_journey.js", "hbh_overview_data.js", "hbh_atlas_data.js",
      "hbh_river_data.js", "hbh_brush_data.js", "hbh_custom_labels.js"].forEach(function (file) {
      try { require("./data/" + file); } catch (error) { /* data may be injected */ }
    });
  }

  var DEFAULT_ARTWORK_PAIRS = [
    ["artwork:黄宾虹:1884:黄宾虹题跋《白门清凉山》","work_001.jpg"],
    ["artwork:黄宾虹:1897:韬庐图","work_002.jpg"],
    ["artwork:黄宾虹:1900:黄宾虹题跋《九华山图》","work_004.jpg"],
    ["artwork:黄宾虹:1908:疏林淡山图","work_008.jpg"],
    ["artwork:黄宾虹:1909:雪味厂图","work_009.jpg"],
    ["artwork:黄宾虹:1909:蒹葭图","work_011.jpg"],
    ["artwork:黄宾虹:1909:惠山访听松石图","work_013.jpg"],
    ["artwork:黄宾虹:1909:西泠泛櫂图","work_014.jpg"],
    ["artwork:黄宾虹:1911:广雅书院图","work_020.jpg"],
    ["artwork:黄宾虹:1911:宝铁研斋图","work_021.jpg"],
    ["artwork:黄宾虹:1912:黄宾虹题跋《泰岱图》","work_022.jpg"],
    ["artwork:黄宾虹:1914:黄宾虹题跋《冲雪访碑图》","work_025.jpg"],
    ["artwork:黄宾虹:1914:分湖吊梦图","work_026.jpg"],
    ["artwork:黄宾虹:1914:近游图","work_029.jpg"],
    ["artwork:黄宾虹:1914:黄宾虹题跋《汉印菁华》","work_030.jpg"],
    ["artwork:黄宾虹:1915:分湖归隐图","work_033.jpg"],
    ["artwork:黄宾虹:1917:泰岳图","work_037.jpg"],
    ["artwork:黄宾虹:1917:涧水林木图","work_039.jpg"],
    ["artwork:黄宾虹:1917:黄宾虹","work_040.jpg"],
    ["artwork:黄宾虹:1918:校碑图","work_041.jpg"],
    ["artwork:黄宾虹:1918:杨华图","work_042.jpg"],
    ["artwork:黄宾虹:1921:校碑图","work_047.jpg"],
    ["artwork:黄宾虹:1925:嘉陵山水图","work_052.jpg"],
    ["artwork:黄宾虹:1925:登高望远图","work_053.jpg"],
    ["artwork:黄宾虹:1925:黄山文殊台图","work_055.jpg"],
    ["artwork:黄宾虹:1926:红树室图","work_058.jpg"],
    ["artwork:黄宾虹:1926:拟李晞古江寺图","work_060.jpg"],
    ["artwork:黄宾虹:1927:篝镫纺读图","work_061.jpg"],
    ["artwork:黄宾虹:1927:黄宾虹题跋《勘书图》","work_062.jpg"],
    ["artwork:黄宾虹:1927:黄宾虹题跋《练滨草堂图》","work_063.jpg"],
    ["artwork:黄宾虹:1927:池州青玉峡","work_065.jpg"],
    ["artwork:黄宾虹:1928:漓江山色图","work_068.jpg"],
    ["artwork:黄宾虹:1929:漓江纪游","work_073.jpg"],
    ["artwork:黄宾虹:1930:澹远楼图","work_076.jpg"],
    ["artwork:黄宾虹:1930:风轩水槛图","work_078.jpg"],
    ["artwork:黄宾虹:1930:黄宾虹题跋《金华山图》","work_079.jpg"],
    ["artwork:黄宾虹:1930:石雨草堂图","work_081.jpg"],
    ["artwork:黄宾虹:1931:黄宾虹题跋《桂林山水图卷》","work_082.jpg"],
    ["artwork:黄宾虹:1931:雁山梯云谷图","work_085.jpg"],
    ["artwork:黄宾虹:1932:湖荷忆昨图","work_087.jpg"],
    ["artwork:黄宾虹:1932:听帆图","work_089.jpg"],
    ["artwork:黄宾虹:1933:黄宾虹题跋《岁朝图》","work_093.jpg"],
    ["artwork:黄宾虹:1933:青城山图","work_095.jpg"],
    ["artwork:黄宾虹:1933:蜀游山水册","work_097.jpg"],
    ["artwork:黄宾虹:1933:嘉陵江山水图","work_098.jpg"],
    ["artwork:黄宾虹:1933:蜀中纪游图","work_100.jpg"],
    ["artwork:黄宾虹:1934:梅石图","work_104.jpg"],
    ["artwork:黄宾虹:1934:江行杂咏诗意图","work_105.jpg"],
    ["artwork:黄宾虹:1934:听帆楼图卷","work_106.jpg"],
    ["artwork:黄宾虹:1935:桂林八景图","work_108.jpg"],
    ["artwork:黄宾虹:1935:九龙潭图","work_110.jpg"],
    ["artwork:黄宾虹:1935:云归图","work_111.jpg"],
    ["artwork:黄宾虹:1935:北流萝村陈柱尊山屋图","work_114.jpg"],
    ["artwork:黄宾虹:1935:秋山烟树图","work_115.jpg"],
    ["artwork:黄宾虹:1935:黄宾虹题跋《秋山烟树图》","work_116.jpg"],
    ["artwork:黄宾虹:1936:青山浮云图","work_117.jpg"],
    ["artwork:黄宾虹:1936:横槎江上图","work_120.jpg"],
    ["artwork:黄宾虹:1937:寒月行窝图","work_122.jpg"],
    ["artwork:黄宾虹:1937:城南草堂勘书图","work_123.jpg"],
    ["artwork:黄宾虹:1937:柏园图","work_124.jpg"],
    ["artwork:黄宾虹:1937:黄宾虹题跋《碧峰禅师山水图》","work_125.jpg"],
    ["artwork:黄宾虹:1938:金华洞风景","work_129.jpg"],
    ["artwork:黄宾虹:1938:宋故行宫图","work_131.jpg"],
    ["artwork:黄宾虹:1938:黄山图","work_132.jpg"],
    ["artwork:黄宾虹:1939:仿倪云林图册","work_133.jpg"],
    ["artwork:黄宾虹:1939:东涯老屋图","work_139.jpg"],
    ["artwork:黄宾虹:1939:双树居图","work_141.jpg"],
    ["artwork:黄宾虹:1940:松籁阁图卷","work_143.jpg"],
    ["artwork:黄宾虹:1940:山居清话图卷","work_144.jpg"],
    ["artwork:黄宾虹:1940:黄宾虹题跋《松籁阁图卷》","work_145.jpg"],
    ["artwork:黄宾虹:1940:林衡者诗意图","work_147.jpg"],
    ["artwork:黄宾虹:1941:风雨勘诗图","work_148.jpg"],
    ["artwork:黄宾虹:1941:碧山草堂图卷","work_149.jpg"],
    ["artwork:黄宾虹:1942:黄宾虹题跋《家庆图》","work_150.jpg"],
    ["artwork:黄宾虹:1942:杨铁厓诗意图","work_151.jpg"],
    ["artwork:黄宾虹:1942:燕郊纪游图","work_153.jpg"],
    ["artwork:黄宾虹:1942:李空同词意图","work_154.jpg"],
    ["artwork:黄宾虹:1943:万松峦翠图","work_159.jpg"],
    ["artwork:黄宾虹:1944:闲闲山庄图","work_161.jpg"],
    ["artwork:黄宾虹:1944:怀旧楼校书图","work_162.jpg"],
    ["artwork:黄宾虹:1944:江淮纪游图","work_165.jpg"],
    ["artwork:黄宾虹:1945:财神图","work_169.jpg"],
    ["artwork:黄宾虹:1946:海印盦图卷","work_170.jpg"],
    ["artwork:黄宾虹:1946:萱花百合图","work_171.jpg"],
    ["artwork:黄宾虹:1946:黄宾虹题跋《蜀游山水》","work_172.jpg"],
    ["artwork:黄宾虹:1946:挹翠阁图","work_173.jpg"],
    ["artwork:黄宾虹:1947:武彝九曲图","work_174.jpg"],
    ["artwork:黄宾虹:1947:秋江冷艳图","work_175.jpg"],
    ["artwork:黄宾虹:1948:桂林纪游册","work_178.jpg"],
    ["artwork:黄宾虹:1948:黄宾虹题跋《桂林纪游册》","work_179.jpg"],
    ["artwork:黄宾虹:1948:尘甸晴初图","work_180.jpg"],
    ["artwork:黄宾虹:1948:山溪泛舟图","work_182.jpg"],
    ["artwork:黄宾虹:1948:竹北栘图卷","work_183.jpg"],
    ["artwork:黄宾虹:1948:虞山纪游图","work_184.jpg"],
    ["artwork:黄宾虹:1948:水仙梅花图","work_185.jpg"],
    ["artwork:黄宾虹:1948:山水图","work_186.jpg"],
    ["artwork:黄宾虹:1948:湖山图","work_187.jpg"],
    ["artwork:黄宾虹:1948:黄宾虹题跋《江南春树图》","work_189.jpg"],
    ["artwork:黄宾虹:1949:黄宾虹题跋《梅竹双清图》","work_190.jpg"],
    ["artwork:黄宾虹:1949:月轮楼校词图","work_192.jpg"],
    ["artwork:黄宾虹:1950:晓望图","work_193.jpg"],
    ["artwork:黄宾虹:1951:湖山爽气图","work_195.jpg"],
    ["artwork:黄宾虹:1951:临安山色图","work_196.jpg"],
    ["artwork:黄宾虹:1951:黄宾虹题跋《临安山色图卷》","work_197.jpg"],
    ["artwork:黄宾虹:1953:画学篇","work_201.jpg"],
    ["artwork:黄宾虹:1953:南岳山水图","work_202.jpg"]
  ];

  function buildDefaultAssets() {
    var artworks = [];
    var thumbnails = [];
    for (var i = 0; i < DEFAULT_ARTWORK_PAIRS.length; i += 1) {
      var pair = DEFAULT_ARTWORK_PAIRS[i];
      artworks.push({ object_id: pair[0], path: "assets/artworks/" + pair[1], status: "ok" });
      thumbnails.push({ object_id: pair[0], path: "assets/thumbnails/" + pair[1], status: "ok" });
    }
    return {
      artworks: artworks,
      thumbnails: thumbnails,
      portraits: {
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
      }
    };
  }

  function resolveData(options) {
    loadNodeData();
    var sources = isObject(options.data) ? options.data : (isObject(options.views) ? options.views : {});
    var journey = options.journey || options.lifeJourney || sources.journey ||
      sources.lifeJourney || (global && global.LIFE_JOURNEY) || null;
    var overview = options.overview || sources.overview ||
      (global && global.HBH_OVERVIEW) || null;
    var atlas = options.atlas || sources.atlas || (global && global.HBH_ATLAS) || null;
    var river = options.river || sources.river || (global && global.HBH_RIVER) || null;
    var brush = options.brush || sources.brush || (global && global.HBH_BRUSH) || null;
    var labels = options.labels || sources.labels || (global && global.HBH_CUSTOM_LABELS) || null;
    var persons = options.persons || sources.persons || null;
    if (!persons && isObject(options.personData)) persons = options.personData;
    return {
      journey: journey,
      overview: overview,
      atlas: atlas,
      river: river,
      brush: brush,
      labels: labels,
      persons: persons,
      assets: options.assets || (global && global.HBH_ASSETS) || buildDefaultAssets(),
      portrait: options.portrait || null
    };
  }

  function makeElement(doc, tag, id, className) {
    if (!doc || typeof doc.createElement !== "function") return null;
    var element = doc.createElement(tag);
    if (id) element.id = id;
    if (className) element.className = className;
    return element;
  }

  function append(parent, child) {
    if (parent && child && typeof parent.appendChild === "function") parent.appendChild(child);
  }

  function ensureScreenSections(doc) {
    if (!doc) return;
    for (var i = 0; i < SCREENS.length; i += 1) {
      var name = SCREENS[i];
      var existing = typeof doc.getElementById === "function" ? doc.getElementById(name) : null;
      if (existing) continue;
      var section = makeElement(doc, "section", name, name === "prologue" ? "screen active" : "screen");
      if (section && section.setAttribute) section.setAttribute("aria-label", name);
      append(doc.body, section);
    }
  }

  function ensureNavigation(doc) {
    if (!doc) return null;
    var nav = typeof doc.getElementById === "function" ? doc.getElementById("hbh-nav") : null;
    if (nav) return nav;
    if (typeof doc.createElement !== "function" || !doc.body) return null;
    nav = makeElement(doc, "nav", "hbh-nav", "");
    if (nav.setAttribute) nav.setAttribute("aria-label", "五卷导航");
    var brand = makeElement(doc, "span", "", "brand");
    if (brand) brand.textContent = "数字黄宾虹";
    append(nav, brand);
    var list = makeElement(doc, "div", "", "navs");
    var labels = { prologue: "卷首", map: "舆图", atlas: "山水", river: "长河", brush: "笔墨" };
    SCREENS.forEach(function (name) {
      var button = makeElement(doc, "button", "", "");
      if (!button) return;
      if (button.setAttribute) button.setAttribute("type", "button");
      if (button.setAttribute) button.setAttribute("data-go", name);
      if (!button.dataset) button.dataset = {};
      button.dataset.go = name;
      button.textContent = labels[name] || name;
      append(list, button);
    });
    append(nav, list);
    var hint = makeElement(doc, "span", "", "hint");
    if (hint) hint.textContent = "] / [ · Alt+Tab";
    append(nav, hint);
    append(doc.body, nav);
    return nav;
  }

  function mountApp(options) {
    var opts = isObject(options) ? options : {};
    var doc = opts.document || (opts.window && opts.window.document) ||
      (typeof document !== "undefined" ? document : null);
    var win = opts.window || (doc && doc.defaultView) ||
      (typeof window !== "undefined" ? window : null);
    var location = opts.location || (win && win.location) || null;
    var history = opts.history || (win && win.history) || null;

    var existing = (doc && doc.__hbhAppController) ||
      (opts.store && opts.store.__hbhAppController) ||
      (win && win.__hbhAppController) || null;
    if (existing && !existing.destroyed) return existing;

    var mods = {
      store: moduleFrom(opts, "store", ["HBH_STORE"], "./store.js"),
      prologue: moduleFrom(opts, "prologue", ["HBHPrologue", "HBH_Prologue"], "./screens/prologue.js"),
      map: moduleFrom(opts, "map", ["HBHMap"], "./screens/map.js"),
      atlas: moduleFrom(opts, "atlas", ["HBHAtlas"], "./screens/atlas.js"),
      river: moduleFrom(opts, "river", ["HBHRiver"], "./screens/river.js"),
      brush: moduleFrom(opts, "brush", ["HBHBrush"], "./screens/brush.js"),
      assistant: moduleFrom(opts, "assistant", ["HBHAssistant"], "./assistant.js")
    };
    var data = resolveData(opts);

    var store = opts.store || null;
    if (!store) {
      var Store = mods.store;
      if (Store && typeof Store.createStore === "function") {
        var canUseDefault = typeof document !== "undefined" && doc === document &&
          typeof Store.getState === "function" && typeof Store.subscribe === "function";
        if (canUseDefault) {
          store = Store;
        } else {
          store = Store.createStore({
            window: win,
            document: doc,
            location: location,
            history: history,
            timers: opts.timers,
            autoBind: false
          });
        }
      } else if (Store && typeof Store.getState === "function") {
        store = Store;
      }
    }
    if (!store || typeof store.getState !== "function" || typeof store.dispatch !== "function") {
      throw assertionError("mountApp requires a shared store with getState and dispatch");
    }

    var timers = opts.timers || {
      setTimeout: function (fn, ms) {
        if (win && typeof win.setTimeout === "function") return win.setTimeout(fn, ms);
        return setTimeout(fn, ms);
      },
      clearTimeout: function (id) {
        if (win && typeof win.clearTimeout === "function") {
          win.clearTimeout(id);
          return;
        }
        clearTimeout(id);
      }
    };

    ensureScreenSections(doc);
    ensureNavigation(doc);

    var controllers = { prologue: null, map: null, atlas: null, river: null, brush: null, assistant: null };
    var mounted = { prologue: false, map: false, atlas: false, river: false, brush: false };
    var applying = 0;
    var syncingFromController = 0;
    var destroyed = false;
    var unsubscribe = null;
    var resizeTimer = null;
    var lastAtlasOpenKey = "";
    var previousMention = global && global.HBH ? global.HBH.onMention : null;
    var listeners = [];
    var controller = null;
    var boundMention = null;

    function screenRoot(name) {
      if (!doc) return null;
      if (typeof doc.getElementById === "function") {
        var found = doc.getElementById(name);
        if (found) return found;
      }
      if (typeof doc.querySelector === "function") {
        try { return doc.querySelector("#" + name); } catch (error) { /* ignore */ }
      }
      return null;
    }

    function withApplying(fn) {
      applying += 1;
      try { return fn(); } finally { applying -= 1; }
    }

    function quietDispatch(action) {
      syncingFromController += 1;
      try { return store.dispatch(action); } finally { syncingFromController -= 1; }
    }

    function viewportSize(state) {
      var width = finite(win && win.innerWidth,
        finite(state && state.viewport && state.viewport.width,
          finite(doc && doc.defaultView && doc.defaultView.innerWidth, 1440)));
      var height = finite(win && win.innerHeight,
        finite(state && state.viewport && state.viewport.height,
          finite(doc && doc.defaultView && doc.defaultView.innerHeight, 900)));
      return { width: Math.max(1, width), height: Math.max(1, height) };
    }

    function addListener(target, type, handler, capture) {
      if (!target || typeof target.addEventListener !== "function") return;
      target.addEventListener(type, handler, Boolean(capture));
      listeners.push({ target: target, type: type, handler: handler, capture: Boolean(capture) });
    }

    function bindRootEvents(root, handler) {
      if (!root) return;
      ["click", "keydown", "pointerup", "wheel", "input", "change"].forEach(function (type) {
        addListener(root, type, function () {
          if (applying > 0 || syncingFromController > 0) return;
          handler();
        }, false);
      });
    }

    function mapSnapshot(ctrl) {
      if (ctrl && typeof ctrl.getSnapshot === "function") return ctrl.getSnapshot();
      var ls = ctrl && ctrl.state ? ctrl.state : {};
      return {
        year: ls.year,
        playhead: ls.playhead,
        holdRemaining: ls.holdRemaining,
        cityId: ls.cityId == null ? null : ls.cityId,
        paused: ls.paused,
        playing: ls.playing
      };
    }

    function syncMapFromController() {
      var ctrl = controllers.map;
      if (!ctrl || applying > 0 || syncingFromController > 0) return;
      var snap = mapSnapshot(ctrl);
      var st = store.getState();
      syncingFromController += 1;
      try {
        var snapCity = snap.cityId == null ? null : snap.cityId;
        if ((st.map.cityId || null) !== snapCity) {
          store.dispatch({ type: "MAP_SELECT_CITY", cityId: snapCity });
        }
        if (Number.isFinite(Number(snap.year)) && st.map.year !== Number(snap.year)) {
          store.dispatch({ type: "MAP_SELECT_YEAR", year: Number(snap.year) });
        }
        if (snap.playhead != null && Number.isFinite(Number(snap.playhead)) &&
          (st.map.playhead !== Number(snap.playhead) ||
            (snap.holdRemaining != null && st.map.holdRemaining !== Number(snap.holdRemaining)))) {
          store.dispatch({
            type: "MAP_SEEK",
            playhead: Number(snap.playhead),
            holdRemaining: snap.holdRemaining == null ? st.map.holdRemaining : Number(snap.holdRemaining)
          });
        }
        if (typeof snap.paused === "boolean" && Boolean(st.map.paused) !== snap.paused) {
          store.dispatch({ type: snap.paused ? "MAP_PAUSE" : "MAP_PLAY" });
        }
      } finally {
        syncingFromController -= 1;
      }
    }

    function bindMapController(ctrl) {
      if (!ctrl) return;
      ["pause", "resume", "togglePause", "selectCity", "clearCity", "seek", "seekToYear",
        "seekToPlayhead", "seekTimelineFraction", "tick"].forEach(function (name) {
        if (typeof ctrl[name] !== "function") return;
        var original = ctrl[name];
        ctrl[name] = function () {
          var result = original.apply(ctrl, arguments);
          if (applying === 0 && syncingFromController === 0) syncMapFromController();
          return result;
        };
      });
      bindRootEvents(ctrl.root || screenRoot("map"), syncMapFromController);
    }

    function atlasOverlayOpen(element) {
      if (!element) return false;
      if (element.classList && typeof element.classList.contains === "function") {
        if (element.classList.contains("open")) return true;
      }
      if (typeof element.getAttribute === "function" && element.getAttribute("aria-hidden") === "false") {
        return true;
      }
      return false;
    }

    function syncAtlasFromController() {
      var ctrl = controllers.atlas;
      if (!ctrl || applying > 0 || syncingFromController > 0) return;
      var st = store.getState();
      var visible = !(ctrl.state && ctrl.state.visible === false);
      var modalOpen = Boolean(ctrl.state && ctrl.state.modal);
      syncingFromController += 1;
      try {
        if (visible !== Boolean(st.atlas.visible)) {
          store.dispatch({ type: "ATLAS_TRAIL_VISIBLE", visible: visible });
        }
        if (modalOpen !== Boolean(st.atlas.modal)) {
          store.dispatch({ type: "ATLAS_MODAL", open: modalOpen });
        }
        if (!modalOpen && (st.atlas.placeId != null || st.atlas.workId != null)) {
          store.dispatch({ type: "ATLAS_SELECT_PLACE", placeId: null });
          store.dispatch({ type: "ATLAS_SELECT_WORK", workId: null });
          lastAtlasOpenKey = "";
        }
      } finally {
        syncingFromController -= 1;
      }
    }

    function bindAtlasController(ctrl) {
      if (!ctrl) return;
      ["toggleTrail", "replay", "showTrail", "hideTrail", "openPlace", "openCategory",
        "openWork", "openViewer", "closeModal", "closeDetail", "closeViewer", "closeAll"].forEach(function (name) {
        if (typeof ctrl[name] !== "function") return;
        var original = ctrl[name];
        ctrl[name] = function () {
          var result = original.apply(ctrl, arguments);
          if (applying === 0 && syncingFromController === 0) syncAtlasFromController();
          return result;
        };
      });
      bindRootEvents(ctrl.root || screenRoot("atlas"), syncAtlasFromController);
    }

    function riverLocalState(ctrl) {
      if (ctrl && ctrl.state && isObject(ctrl.state.river)) return ctrl.state.river;
      if (ctrl && isObject(ctrl.river)) return ctrl.river;
      return {};
    }

    function syncRiverFromController() {
      var ctrl = controllers.river;
      if (!ctrl || applying > 0 || syncingFromController > 0) return;
      var rs = riverLocalState(ctrl);
      var st = store.getState();
      syncingFromController += 1;
      try {
        if (rs.view && rs.view !== st.river.view) {
          store.dispatch({ type: "RIVER_VIEW", view: rs.view });
        }
        var personId = rs.personId != null ? String(rs.personId) : null;
        if (personId !== st.river.personId) {
          store.dispatch({ type: "RIVER_SELECT_PERSON", personId: personId });
        } else if (personId && st.river.deepRead !== Boolean(rs.deepRead)) {
          store.dispatch({ type: "RIVER_SELECT_PERSON", personId: personId, deepRead: Boolean(rs.deepRead) });
        }
        var circle = rs.circle != null ? rs.circle : (rs.cycle != null ? rs.cycle : null);
        if (circle !== st.river.cycle) {
          store.dispatch({ type: "RIVER_CIRCLE", circle: circle });
        }
        if (rs.scope && rs.scope !== st.river.scope) {
          store.dispatch({ type: "RIVER_SCOPE", scope: rs.scope });
        }
      } finally {
        syncingFromController -= 1;
      }
    }

    function bindRiverController(ctrl, localState) {
      if (!ctrl) return;
      ["selectPerson", "openPerson", "backToOverview", "selectCircle", "setView",
        "showRiver", "showLife", "selectScope"].forEach(function (name) {
        if (typeof ctrl[name] !== "function") return;
        var original = ctrl[name];
        ctrl[name] = function () {
          var result = original.apply(ctrl, arguments);
          if (applying === 0 && syncingFromController === 0) syncRiverFromController();
          return result;
        };
      });
      ctrl.__appRiverState = localState;
      bindRootEvents(ctrl.root || screenRoot("river"), syncRiverFromController);
    }

    function brushLocalState(ctrl) {
      if (ctrl && ctrl.state && isObject(ctrl.state.brush)) return ctrl.state.brush;
      return {};
    }

    function syncBrushFromController() {
      var ctrl = controllers.brush;
      if (!ctrl || applying > 0 || syncingFromController > 0) return;
      var bs = brushLocalState(ctrl);
      var st = store.getState();
      syncingFromController += 1;
      try {
        var passes = Number(bs.passes != null ? bs.passes : bs.pass);
        if (Number.isFinite(passes) && passes !== st.brush.passes) {
          store.dispatch({ type: "BRUSH_PASSES", passes: passes });
        }
        if (bs.node !== st.brush.node) {
          store.dispatch({ type: "BRUSH_NODE", node: bs.node == null ? null : bs.node });
        }
      } finally {
        syncingFromController -= 1;
      }
    }

    function bindBrushController(ctrl) {
      if (!ctrl) return;
      if (typeof ctrl.selectReform === "function") {
        var originalSelect = ctrl.selectReform;
        ctrl.selectReform = function () {
          var result = originalSelect.apply(ctrl, arguments);
          if (applying === 0 && syncingFromController === 0) syncBrushFromController();
          return result;
        };
      }
      if (typeof ctrl.updatePass === "function") {
        var originalPass = ctrl.updatePass;
        var wrappedPass = function () {
          var result = originalPass.apply(ctrl, arguments);
          if (applying === 0 && syncingFromController === 0) syncBrushFromController();
          return result;
        };
        ctrl.updatePass = wrappedPass;
        if (ctrl.events && ctrl.events.ink) ctrl.events.ink.updatePass = wrappedPass;
      }
      bindRootEvents(ctrl.root || screenRoot("brush"), syncBrushFromController);
    }

    function ensureScreenMounted(name) {
      if (mounted[name]) return controllers[name];
      if (name === "prologue") {
        mounted.prologue = true;
        if (!mods.prologue) return null;
        var proRoot = screenRoot("prologue");
        var state = store.getState();
        var vp = viewportSize(state);
        var render = mods.prologue.renderPrologue || mods.prologue.mountPrologue;
        if (typeof render === "function") {
          controllers.prologue = render({
            root: proRoot,
            document: doc,
            window: win,
            overview: data.overview,
            width: vp.width,
            state: state,
            getScreen: function () { return store.getState().screen; },
            navigate: function (screen, payload) { return store.navigate(screen, payload); },
            bind: true
          });
        }
        return controllers.prologue;
      }
      if (name === "map") {
        mounted.map = true;
        if (!mods.map) return null;
        var mapRoot = screenRoot("map");
        var mountMap = mods.map.mountMap || mods.map.initMap;
        if (typeof mountMap !== "function") return null;
        var mstate = store.getState();
        var mvp = viewportSize(mstate);
        controllers.map = mountMap(mapRoot, {
          document: doc,
          window: win,
          journey: data.journey,
          river: data.river,
          overview: data.overview,
          brush: data.brush,
          labels: data.labels,
          persons: data.persons,
          assets: data.assets,
          viewport: mvp,
          width: mvp.width,
          height: mvp.height,
          year: mstate.map.year,
          holdRemaining: mstate.map.holdRemaining,
          cityId: mstate.map.cityId,
          paused: true,
          autoplay: false,
          timers: timers
        });
        if (controllers.map) bindMapController(controllers.map);
        return controllers.map;
      }
      if (name === "atlas") {
        mounted.atlas = true;
        if (!mods.atlas) return null;
        var atlasRoot = screenRoot("atlas");
        var mountAtlas = mods.atlas.mountAtlas || mods.atlas.initAtlas;
        if (typeof mountAtlas !== "function") return null;
        var astate = store.getState();
        controllers.atlas = mountAtlas(atlasRoot, {
          document: doc,
          window: win,
          atlas: data.atlas,
          assets: data.assets,
          labels: data.labels,
          trailVisible: astate.atlas.visible,
          paused: true,
          autoplay: false,
          timers: timers
        });
        if (controllers.atlas) bindAtlasController(controllers.atlas);
        return controllers.atlas;
      }
      if (name === "river") {
        mounted.river = true;
        if (!mods.river) return null;
        var riverRoot = screenRoot("river");
        var mountRiver = mods.river.mountRiver || mods.river.initRiver;
        if (typeof mountRiver !== "function") return null;
        var rstate = store.getState();
        var riverState = {
          river: {
            view: rstate.river.view === "life" ? "life" : "river",
            scope: "all",
            cycle: null,
            circle: null,
            personId: null,
            deepRead: false,
            epoch: rstate.river.epoch
          }
        };
        controllers.river = mountRiver(riverRoot, {
          document: doc,
          window: win,
          river: data.river,
          data: data.river,
          persons: data.persons,
          labels: data.labels,
          assets: data.assets,
          state: riverState,
          width: viewportSize(rstate).width,
          height: viewportSize(rstate).height,
          timers: timers
        });
        if (controllers.river) bindRiverController(controllers.river, riverState);
        return controllers.river;
      }
      if (name === "brush") {
        mounted.brush = true;
        if (!mods.brush) return null;
        var brushRoot = screenRoot("brush");
        var mountBrush = mods.brush.mountBrush || mods.brush.initBrush;
        if (typeof mountBrush !== "function") return null;
        var bstate = store.getState();
        var brushState = {
          brush: { passes: bstate.brush.passes, node: bstate.brush.node }
        };
        controllers.brush = mountBrush(brushRoot, {
          document: doc,
          window: win,
          brush: data.brush,
          data: data.brush,
          labels: data.labels,
          assets: data.assets,
          state: brushState,
          pass: bstate.brush.passes,
          timers: timers
        });
        if (controllers.brush) bindBrushController(controllers.brush);
        return controllers.brush;
      }
      return null;
    }

    function withController(screen, method, args) {
      var ctrl = controllers[screen];
      if (!ctrl) {
        ensureScreenMounted(screen);
        ctrl = controllers[screen];
      }
      if (!ctrl || typeof ctrl[method] !== "function") return null;
      return withApplying(function () { return ctrl[method].apply(ctrl, args || []); });
    }

    var mapProxy = {
      pause: function () {
        withController("map", "pause");
        return mapProxy;
      },
      resume: function () {
        withController("map", "resume");
        return mapProxy;
      },
      selectCity: function (city) {
        withController("map", "selectCity", [city]);
        return mapProxy;
      },
      clearCity: function () {
        withController("map", "clearCity");
        return mapProxy;
      }
    };

    var riverProxy = {
      openPerson: function (person) {
        withController("river", "openPerson", [person]);
        return riverProxy;
      },
      selectPerson: function (person) {
        withController("river", "openPerson", [person]);
        return riverProxy;
      }
    };

    function ensureAssistant() {
      if (!mods.assistant) return null;
      if (controllers.assistant) return controllers.assistant;
      var root = doc && typeof doc.getElementById === "function" ? doc.getElementById("assistant") : null;
      if (root && root.__assistantController && typeof root.__assistantController.destroy === "function") {
        try { root.__assistantController.destroy(); } catch (error) { /* ignore prior mount */ }
      }
      var create = mods.assistant.createAssistant || mods.assistant.mountAssistant ||
        mods.assistant.initAssistant;
      if (typeof create !== "function") return null;
      var fetchImpl = opts.fetch;
      if (typeof fetchImpl !== "function") {
        if (win && typeof win.fetch === "function") fetchImpl = win.fetch.bind(win);
        else fetchImpl = function () { return Promise.reject(new Error("offline")); };
      }
      controllers.assistant = create({
        document: doc,
        window: win,
        store: store,
        journey: data.journey,
        river: data.river,
        atlas: data.atlas,
        overview: data.overview,
        persons: data.persons,
        labels: data.labels,
        fetch: fetchImpl,
        timers: opts.timers,
        mapController: mapProxy,
        riverController: riverProxy,
        onNavigate: function (screen) {
          if (screen && !mounted[screen]) ensureScreenMounted(screen);
        }
      });
      return controllers.assistant;
    }

    function onMention(type, id, callOptions) {
      if (!mods.assistant || typeof mods.assistant.onMention !== "function") {
        return { ok: false, type: type, id: id, reason: "问答模块未加载" };
      }
      var merged = Object.assign({
        store: store,
        document: doc,
        window: win,
        journey: data.journey,
        river: data.river,
        atlas: data.atlas,
        overview: data.overview,
        persons: data.persons,
        mapController: mapProxy,
        riverController: riverProxy
      }, isObject(callOptions) ? callOptions : {});
      if (!merged.store) merged.store = store;
      if (!merged.mapController) merged.mapController = mapProxy;
      if (!merged.riverController) merged.riverController = riverProxy;
      return mods.assistant.onMention(type, id, merged);
    }

    function handleEscape() {
      var state = store.getState();
      if (state.assistant && state.assistant.open) {
        if (controllers.assistant && typeof controllers.assistant.close === "function") {
          controllers.assistant.close();
        } else {
          quietDispatch({ type: "ASSISTANT_CLOSE" });
        }
        return true;
      }
      if (state.screen === "atlas" && controllers.atlas) {
        var ctrl = controllers.atlas;
        var elements = ctrl.elements || {};
        var modalOpen = atlasOverlayOpen(elements.modal) || atlasOverlayOpen(elements.detail) ||
          atlasOverlayOpen(elements.viewer) || Boolean(ctrl.state && ctrl.state.modal);
        if (modalOpen) {
          withApplying(function () {
            if (atlasOverlayOpen(elements.viewer)) {
              if (typeof ctrl.closeViewer === "function") ctrl.closeViewer();
              else if (typeof ctrl.closeAll === "function") ctrl.closeAll();
            } else if (atlasOverlayOpen(elements.detail)) {
              if (typeof ctrl.closeDetail === "function") ctrl.closeDetail();
              else if (typeof ctrl.closeAll === "function") ctrl.closeAll();
            } else if (atlasOverlayOpen(elements.modal)) {
              if (typeof ctrl.closeModal === "function") ctrl.closeModal();
              else if (typeof ctrl.closeAll === "function") ctrl.closeAll();
            } else if (typeof ctrl.closeAll === "function") {
              ctrl.closeAll();
            }
          });
          syncingFromController += 1;
          try {
            store.dispatch({ type: "ATLAS_MODAL", open: false });
            store.dispatch({ type: "ATLAS_SELECT_PLACE", placeId: null });
            store.dispatch({ type: "ATLAS_SELECT_WORK", workId: null });
          } finally {
            syncingFromController -= 1;
          }
          lastAtlasOpenKey = "";
          return true;
        }
        if (!state.atlas.visible) {
          withApplying(function () {
            if (typeof ctrl.showTrail === "function") ctrl.showTrail();
            else if (typeof ctrl.toggleTrail === "function") ctrl.toggleTrail();
          });
          quietDispatch({ type: "ATLAS_TRAIL_VISIBLE", visible: true });
          return true;
        }
        return false;
      }
      if (state.screen === "map" && state.map.cityId != null) {
        if (controllers.map && typeof controllers.map.clearCity === "function") {
          withApplying(function () { controllers.map.clearCity(); });
        }
        quietDispatch({ type: "MAP_SELECT_CITY", cityId: null });
        return true;
      }
      if (state.screen === "river" &&
        (state.river.personId != null || state.river.cycle != null || state.river.scope !== "all")) {
        if (controllers.river && typeof controllers.river.backToOverview === "function") {
          withApplying(function () { controllers.river.backToOverview(); });
        }
        syncingFromController += 1;
        try {
          store.dispatch({ type: "RIVER_SELECT_PERSON", personId: null });
          store.dispatch({ type: "RIVER_CIRCLE", circle: null });
          store.dispatch({ type: "RIVER_SCOPE", scope: "all" });
          store.dispatch({ type: "RIVER_VIEW", view: "river" });
        } finally {
          syncingFromController -= 1;
        }
        return true;
      }
      return false;
    }

    function cycleFromStore(delta) {
      var current = store.getState().screen;
      var index = SCREENS.indexOf(current);
      if (index < 0) index = 0;
      var next = SCREENS[(index + (delta < 0 ? -1 : 1) + SCREENS.length) % SCREENS.length];
      store.navigate(next);
      return next;
    }

    function onKeyDown(event) {
      if (!event || event.defaultPrevented || destroyed) return;
      var key = event.key;
      var isLeftBracket = key === "[" || (key == null && event.code === "BracketLeft");
      if (isLeftBracket) {
        if (isComposing(event) || isEditable(event.target)) return;
        if (typeof event.preventDefault === "function") event.preventDefault();
        cycleFromStore(-1);
        return;
      }
      var isSpace = key === " " || key === "Spacebar" || event.code === "Space";
      if (isSpace) {
        if (isComposing(event) || isEditable(event.target)) return;
        if (store.getState().screen !== "map") return;
        if (typeof event.preventDefault === "function") event.preventDefault();
        store.dispatch({ type: "MAP_TOGGLE" });
        return;
      }
      if (key === "Escape" || key === "Esc") {
        if (handleEscape() && typeof event.preventDefault === "function") event.preventDefault();
      }
    }

    function onWheel(event) {
      if (!event) return;
      var y = Number(event.clientY);
      var deltaY = Number(event.deltaY);
      if ((Number.isFinite(deltaY) && deltaY < 0) || (Number.isFinite(y) && y <= 64)) {
        if (typeof store.showNav === "function") store.showNav(true);
      }
    }

    function applyResize(width, height) {
      if (destroyed) return store.getState();
      var state = store.getState();
      var vp = viewportSize(state);
      var w = Number.isFinite(Number(width)) && Number(width) > 0 ? Number(width) : vp.width;
      var h = Number.isFinite(Number(height)) && Number(height) > 0 ? Number(height) : vp.height;
      if (controllers.prologue && typeof controllers.prologue.applyLayout === "function") {
        withApplying(function () { controllers.prologue.applyLayout(w); });
      }
      if (controllers.map && typeof controllers.map.resize === "function") {
        withApplying(function () { controllers.map.resize(w, h); });
      }
      if (controllers.atlas && typeof controllers.atlas.resize === "function") {
        withApplying(function () { controllers.atlas.resize(); });
      }
      if (controllers.river && typeof controllers.river.resize === "function") {
        withApplying(function () { controllers.river.resize(w, h); });
      }
      if (controllers.brush) {
        if (typeof controllers.brush.resize === "function") {
          withApplying(function () { controllers.brush.resize(w, h); });
        } else if (typeof controllers.brush.updatePass === "function") {
          var passes = store.getState().brush.passes;
          withApplying(function () { controllers.brush.updatePass(passes); });
        }
      }
      if (controllers.assistant && typeof controllers.assistant.onResize === "function") {
        withApplying(function () { controllers.assistant.onResize(); });
      }
      return store.getState();
    }

    function scheduleResize() {
      if (destroyed) return;
      if (resizeTimer !== null) {
        timers.clearTimeout(resizeTimer);
        resizeTimer = null;
      }
      resizeTimer = timers.setTimeout(function () {
        resizeTimer = null;
        if (destroyed) return;
        var state = store.getState();
        var vp = viewportSize(state);
        applyResize(vp.width, vp.height);
      }, RESIZE_DEBOUNCE_MS);
    }

    function applyMapState(state, actionKind, entered) {
      var ctrl = controllers.map;
      if (!ctrl) return;
      var desiredCity = state.map.cityId == null ? null : state.map.cityId;
      var syncClock = entered || ["maptick", "maptime", "advanceclock", "mapseek", "seek",
        "mapselectyear", "selectyear", "mapyear", "year", "reset"].indexOf(actionKind) !== -1;
      withApplying(function () {
        var localCity = ctrl.state && ctrl.state.cityId != null ? ctrl.state.cityId : null;
        if (desiredCity && localCity !== desiredCity && typeof ctrl.selectCity === "function") {
          ctrl.selectCity(desiredCity);
        } else if (!desiredCity && localCity && typeof ctrl.clearCity === "function") {
          ctrl.clearCity();
        }
        if (syncClock && !desiredCity && typeof ctrl.seekToPlayhead === "function") {
          var local = ctrl.state || {};
          if (Number(local.playhead) !== Number(state.map.playhead) ||
            Number(local.holdRemaining) !== Number(state.map.holdRemaining)) {
            ctrl.seekToPlayhead(state.map.playhead, {
              holdRemaining: state.map.holdRemaining,
              keepCity: true
            });
          }
        }
        if (syncClock && Number.isFinite(Number(state.map.year)) && ctrl.state &&
          Number(ctrl.state.year) !== Number(state.map.year)) {
          if (typeof ctrl.seekToYear === "function") ctrl.seekToYear(state.map.year);
        }
        var shouldPlay = Boolean(state.map.playing && !state.map.paused);
        if (shouldPlay) {
          if (typeof ctrl.resume === "function" && (!ctrl.state || ctrl.state.paused || !ctrl.state.playing)) {
            ctrl.resume();
          }
        } else if (typeof ctrl.pause === "function" && ctrl.state &&
          (!ctrl.state.paused || ctrl.state.playing)) {
          ctrl.pause();
        }
      });
      if (desiredCity && actionKind === "navigate" && ctrl && typeof ctrl.getSnapshot === "function") {
        var snap = mapSnapshot(ctrl);
        if (snap && Number.isFinite(Number(snap.playhead))) {
          syncingFromController += 1;
          try {
            if (store.getState().map.playhead !== Number(snap.playhead)) {
              store.dispatch({
                type: "MAP_SEEK",
                playhead: Number(snap.playhead),
                holdRemaining: snap.holdRemaining == null
                  ? store.getState().map.holdRemaining : Number(snap.holdRemaining)
              });
            }
          } finally {
            syncingFromController -= 1;
          }
        }
      }
    }

    function findAtlasWork(ctrl, workId) {
      if (!ctrl || workId == null) return null;
      var key = String(workId);
      if (ctrl.model && ctrl.model.workById && ctrl.model.workById[key]) {
        return ctrl.model.workById[key];
      }
      var lists = [];
      if (ctrl.model && Array.isArray(ctrl.model.works)) lists.push(ctrl.model.works);
      if (ctrl.model && Array.isArray(ctrl.model.categories)) {
        ctrl.model.categories.forEach(function (category) {
          if (category && Array.isArray(category.works)) lists.push(category.works);
        });
      }
      for (var i = 0; i < lists.length; i += 1) {
        for (var j = 0; j < lists[i].length; j += 1) {
          var work = lists[i][j];
          if (work && (String(work.artwork_id) === key || String(work.id) === key ||
            String(work.title) === key)) return work;
        }
      }
      return null;
    }

    function findAtlasPlace(ctrl, placeId) {
      if (!ctrl || placeId == null) return null;
      var key = String(placeId);
      var places = ctrl.model && Array.isArray(ctrl.model.places) ? ctrl.model.places : [];
      for (var i = 0; i < places.length; i += 1) {
        var place = places[i];
        if (place && (String(place.placeId) === key || String(place.name) === key ||
          String(place.place_id) === key)) return place;
      }
      return null;
    }

    function applyAtlasState(state, actionKind, entered) {
      var ctrl = controllers.atlas;
      if (!ctrl) return;
      withApplying(function () {
        var visible = Boolean(state.atlas.visible);
        if (ctrl.state && Boolean(ctrl.state.visible) !== visible &&
          typeof ctrl.toggleTrail === "function") {
          ctrl.toggleTrail();
        }
        if (entered && typeof ctrl.replay === "function" && state.atlas.playing) {
          ctrl.replay();
        }
        var workId = state.atlas.workId;
        var placeId = state.atlas.placeId;
        var wantsModal = Boolean(state.atlas.modal && (workId != null || placeId != null));
        if (wantsModal) {
          var openKey = (workId != null ? "work:" + workId : "") +
            (placeId != null ? "|place:" + placeId : "");
          if (openKey !== lastAtlasOpenKey) {
            if (workId != null && typeof ctrl.openWork === "function") {
              var work = findAtlasWork(ctrl, workId);
              if (work) {
                var list = [work];
                if (placeId != null) {
                  var placeForWorks = findAtlasPlace(ctrl, placeId);
                  if (placeForWorks && mods.atlas && typeof mods.atlas.worksForPlace === "function") {
                    try { list = mods.atlas.worksForPlace(placeForWorks, ctrl.model); } catch (error) { /* leave single */ }
                  }
                }
                ctrl.openWork(work, list, 0, "");
                lastAtlasOpenKey = openKey;
              }
            } else if (placeId != null && typeof ctrl.openPlace === "function") {
              var place = findAtlasPlace(ctrl, placeId);
              if (place) {
                ctrl.openPlace(place);
                lastAtlasOpenKey = openKey;
              }
            }
          }
        } else if (!state.atlas.modal && ctrl.state && ctrl.state.modal &&
          typeof ctrl.closeAll === "function") {
          ctrl.closeAll();
          lastAtlasOpenKey = "";
        }
      });
    }

    function applyRiverState(state, actionKind, entered) {
      var ctrl = controllers.river;
      if (!ctrl) return;
      withApplying(function () {
        var local = riverLocalState(ctrl);
        var desiredPerson = state.river.personId == null ? null : state.river.personId;
        var desiredView = state.river.view === "life" ? "life" : "river";
        if (desiredPerson && (String(local.personId || "") !== String(desiredPerson) ||
          !local.deepRead)) {
          if (typeof ctrl.openPerson === "function") ctrl.openPerson(desiredPerson);
          else if (typeof ctrl.selectPerson === "function") ctrl.selectPerson(desiredPerson);
        } else if (!desiredPerson) {
          if (state.river.cycle != null) {
            if (typeof ctrl.selectCircle === "function" && local.circle !== state.river.cycle) {
              ctrl.selectCircle(state.river.cycle);
            }
          } else if ((local.personId != null || local.circle != null) &&
            typeof ctrl.backToOverview === "function") {
            ctrl.backToOverview();
          }
        }
        if (local.view !== desiredView && typeof ctrl.setView === "function") {
          ctrl.setView(desiredView);
        }
      });
    }

    function applyBrushState(state, actionKind, entered) {
      var ctrl = controllers.brush;
      if (!ctrl) return;
      withApplying(function () {
        var local = brushLocalState(ctrl);
        var desiredPass = Number(state.brush.passes);
        if (Number.isFinite(desiredPass) &&
          Number(local.passes != null ? local.passes : local.pass) !== desiredPass) {
          if (typeof ctrl.updatePass === "function") ctrl.updatePass(desiredPass);
        }
        var desiredNode = state.brush.node;
        if (desiredNode != null && local.node !== desiredNode &&
          typeof ctrl.selectReform === "function") {
          ctrl.selectReform(desiredNode);
        }
      });
    }

    function syncScreenState(screen, state, previous, action, entered) {
      var actionKind = action && action.type
        ? String(action.type).toLowerCase().replace(/[^a-z0-9]/g, "")
        : "";
      if (screen === "map") applyMapState(state, actionKind, entered);
      else if (screen === "atlas") applyAtlasState(state, actionKind, entered);
      else if (screen === "river") applyRiverState(state, actionKind, entered);
      else if (screen === "brush") applyBrushState(state, actionKind, entered);
    }

    function stopControllerFrame(screen) {
      var ctrl = controllers[screen];
      if (!ctrl) return;
      withApplying(function () {
        if (screen === "map" && typeof ctrl.pause === "function") ctrl.pause();
        if (screen === "atlas" && typeof ctrl.pause === "function") ctrl.pause();
      });
    }

    function onScreenLeave(screen, state, previous) {
      if (screen === "map" && controllers.map) {
        var snap = mapSnapshot(controllers.map);
        stopControllerFrame("map");
        if (snap && Number.isFinite(Number(snap.year))) {
          syncingFromController += 1;
          try {
            if (store.getState().map.playhead !== Number(snap.playhead)) {
              store.dispatch({
                type: "MAP_SEEK",
                playhead: Number(snap.playhead),
                holdRemaining: snap.holdRemaining == null
                  ? store.getState().map.holdRemaining : Number(snap.holdRemaining)
              });
            }
            if (Number.isFinite(Number(snap.year)) &&
              store.getState().map.year !== Number(snap.year)) {
              store.dispatch({ type: "MAP_SELECT_YEAR", year: Number(snap.year) });
            }
          } finally {
            syncingFromController -= 1;
          }
        }
      } else if (screen === "atlas" && controllers.atlas) {
        stopControllerFrame("atlas");
      }
    }

    function onScreenEnter(screen, state, previous, action) {
      ensureScreenMounted(screen);
      syncScreenState(screen, state, previous, action, true);
    }

    function onStoreChange(state, previous, action) {
      if (destroyed) return;
      decorateState(state);
      var prevScreen = previous && previous.screen;
      var nextScreen = state.screen;
      if (prevScreen && prevScreen !== nextScreen) {
        onScreenLeave(prevScreen, state, previous);
      }
      if (syncingFromController > 0) {
        if (!mounted[nextScreen]) ensureScreenMounted(nextScreen);
        return;
      }
      if (!prevScreen || prevScreen !== nextScreen) {
        onScreenEnter(nextScreen, state, previous, action);
      } else {
        if (!mounted[nextScreen]) ensureScreenMounted(nextScreen);
        var actionKind = action && action.type
          ? String(action.type).toLowerCase().replace(/[^a-z0-9]/g, "")
          : "";
        syncScreenState(nextScreen, state, previous, action, false);
        if (nextScreen === "atlas" && actionKind === "atlasmodal" && !state.atlas.modal) {
          lastAtlasOpenKey = "";
        }
      }
    }

    function handleEscapeInternal() {
      return handleEscape();
    }

    controller = {
      destroyed: false,
      store: store,
      document: doc,
      window: win,
      data: data,
      modules: mods,
      controllers: controllers,
      mounted: mounted,
      getState: function () { return decorateState(store.getState()); },
      selectState: function () { return decorateState(store.getState()); },
      navigate: function (screen, payload) {
        var result = store.navigate(screen, payload);
        decorateState(result);
        return result;
      },
      dispatch: function (action) {
        var result = store.dispatch(action);
        decorateState(result);
        return result;
      },
      handleKey: function (event) { onKeyDown(event); },
      onMention: onMention,
      handleEscape: handleEscapeInternal,
      resize: applyResize,
      scheduleResize: scheduleResize,
      ensureScreenMounted: ensureScreenMounted,
      validate: function () { return validateAppState(store.getState()); },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        controller.destroyed = true;
        if (unsubscribe) {
          try { unsubscribe(); } catch (error) { /* ignore */ }
          unsubscribe = null;
        }
        if (resizeTimer !== null) {
          timers.clearTimeout(resizeTimer);
          resizeTimer = null;
        }
        listeners.forEach(function (entry) {
          if (entry.target && typeof entry.target.removeEventListener === "function") {
            try {
              entry.target.removeEventListener(entry.type, entry.handler, entry.capture);
            } catch (error) { /* ignore */ }
          }
        });
        listeners.length = 0;
        Object.keys(controllers).forEach(function (name) {
          var ctrl = controllers[name];
          if (!ctrl) return;
          try {
            if (typeof ctrl.destroy === "function") ctrl.destroy();
            else if (typeof ctrl.stop === "function") ctrl.stop();
          } catch (error) { /* ignore teardown errors */ }
        });
        if (doc && doc.__hbhAppController === controller) doc.__hbhAppController = null;
        if (win && win.__hbhAppController === controller) win.__hbhAppController = null;
        if (store && store.__hbhAppController === controller) store.__hbhAppController = null;
        if (global && global.HBH) {
          if (previousMention) global.HBH.onMention = previousMention;
          else if (global.HBH.onMention === boundMention) delete global.HBH.onMention;
        }
      }
    };

    boundMention = function (type, id, callOptions) {
      return onMention(type, id, callOptions);
    };

    if (doc) {
      try { doc.__hbhAppController = controller; } catch (error) { /* ignore */ }
    }
    if (win) {
      try { win.__hbhAppController = controller; } catch (error) { /* ignore */ }
    }
    try { store.__hbhAppController = controller; } catch (error) { /* ignore */ }

    decorateState(store.getState());
    if (typeof store.subscribe === "function") {
      unsubscribe = store.subscribe(onStoreChange);
    }

    ensureScreenMounted("prologue");
    if (typeof store.bindBrowser === "function") {
      try { store.bindBrowser(); } catch (error) { /* ignore */ }
    }
    var initialState = store.getState();
    decorateState(initialState);
    if (initialState.screen !== "prologue") {
      ensureScreenMounted(initialState.screen);
      syncScreenState(initialState.screen, initialState, null, null, true);
    }
    if (global) {
      try { global.HBH_STORE_INSTANCE = store; } catch (error) { /* ignore */ }
    }
    if (global) {
      global.HBH = global.HBH || {};
      global.HBH.onMention = boundMention;
      global.HBH.appController = controller;
    }

    ensureAssistant();

    addListener(win, "keydown", onKeyDown, true);
    addListener(win, "wheel", onWheel, true);
    addListener(win, "resize", scheduleResize, false);

    if (typeof store.showNav === "function") {
      try { store.showNav(true); } catch (error) { /* ignore */ }
    }

    return controller;
  }

  function selectAppState(state) {
    if (!state) return null;
    decorateState(state);
    return {
      activeScreen: state.screen,
      selectedYear: state.map ? state.map.year : null,
      selectedPlace: state.atlas ? state.atlas.placeId : null,
      selectedPerson: state.river ? state.river.personId : null,
      selectedWork: state.atlas ? state.atlas.workId : null,
      mapPaused: state.map ? Boolean(state.map.paused) : false,
      journeyHidden: state.atlas ? !state.atlas.visible : false
    };
  }

  var api = {
    SCREENS: SCREENS,
    RESIZE_DEBOUNCE_MS: RESIZE_DEBOUNCE_MS,
    mountApp: mountApp,
    initApp: mountApp,
    decorateState: decorateState,
    validateAppState: validateAppState,
    selectAppState: selectAppState,
    buildDefaultAssets: buildDefaultAssets
  };

  if (typeof document !== "undefined") {
    var autoMount = function () {
      try {
        if (document.__hbhAppController && !document.__hbhAppController.destroyed) return;
        if (!document.getElementById("hbh-nav") && !document.getElementById("prologue")) return;
        var win = typeof window !== "undefined" ? window : null;
        mountApp({ document: document, window: win });
      } catch (error) { /* entry may mount explicitly */ }
    };
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", autoMount);
    } else {
      autoMount();
    }
  }

  return api;
});
