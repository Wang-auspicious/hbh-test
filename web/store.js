(function (root, factory) {
  var api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.HBH_STORE = api;
    root.HBH = root.HBH || {};
    root.HBH.store = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var SCREENS = Object.freeze(["prologue", "map", "atlas", "river", "brush"]);
  var NAV_AUTO_HIDE_MS = 2200;
  var INTRO_HOLD_MS = 3000;
  var RESIZE_DEBOUNCE_MS = 120;
  var YEAR_MIN = 1865;
  var YEAR_MAX = 1955;

  function clone(value) {
    if (Array.isArray(value)) return value.map(clone);
    if (value && typeof value === "object") {
      var out = {};
      Object.keys(value).forEach(function (key) {
        out[key] = clone(value[key]);
      });
      return out;
    }
    return value;
  }

  function normalizeScreen(value, fallback) {
    var raw = String(value == null ? "" : value).replace(/^#/, "").trim().toLowerCase();
    if (SCREENS.indexOf(raw) !== -1) return raw;
    return fallback || "prologue";
  }

  function normalizeYear(value, fallback) {
    var n = Number(value);
    if (!Number.isFinite(n)) n = fallback == null ? YEAR_MIN : fallback;
    n = Math.trunc(n);
    if (n < YEAR_MIN) n = YEAR_MIN;
    if (n > YEAR_MAX) n = YEAR_MAX;
    return n;
  }

  function normalizeType(action) {
    return String(action && action.type ? action.type : "")
      .toLowerCase()
      .replace(/[^a-z0-9]/g, "");
  }

  function createInitialState() {
    return {
      screen: "prologue",
      initialized: {
        prologue: true,
        map: false,
        atlas: false,
        river: false,
        brush: false
      },
      viewport: { width: 0, height: 0, generation: 0 },
      nav: { open: false, hover: false, autoHideMs: NAV_AUTO_HIDE_MS },
      map: {
        year: YEAR_MIN,
        cityId: null,
        playhead: 0,
        holdRemaining: INTRO_HOLD_MS,
        epoch: 0,
        mode: "intro",
        trans: null,
        playing: false,
        paused: false,
        manualPaused: false,
        suspended: true,
        resumeOnReturn: true,
        frameActive: false,
        frameId: 0,
        durationMs: 0
      },
      atlas: {
        placeId: null,
        workId: null,
        elapsed: 0,
        visible: true,
        modal: false,
        playing: false,
        frameActive: false,
        suspended: true,
        epoch: 0,
        redraw: 0,
        durationMs: 0
      },
      river: {
        view: "river",
        scope: "all",
        cycle: null,
        personId: null,
        deepRead: false,
        epoch: 0
      },
      brush: { passes: 3, node: null },
      assistant: {
        position: { left: null, top: null },
        open: false,
        history: [],
        health: "unknown",
        epoch: 0
      }
    };
  }

  function setMapPlay(state, shouldPlay) {
    var map = state.map;
    if (shouldPlay) {
      map.manualPaused = false;
      map.resumeOnReturn = true;
      map.playing = true;
      map.paused = false;
      if (state.screen === "map") {
        map.suspended = false;
        map.frameActive = true;
        map.mode = map.holdRemaining > 0 ? "intro" : "play";
      } else {
        map.suspended = true;
        map.frameActive = false;
      }
      return;
    }
    map.manualPaused = true;
    map.resumeOnReturn = false;
    map.playing = false;
    map.paused = true;
    map.frameActive = false;
    map.suspended = state.screen !== "map";
  }

  function applyPayload(state, payload) {
    if (!payload || typeof payload !== "object") return state;

    if ("year" in payload) state.map.year = normalizeYear(payload.year, state.map.year);
    if ("selectedYear" in payload) state.map.year = normalizeYear(payload.selectedYear, state.map.year);
    if ("cityId" in payload || "city" in payload) {
      var city = "cityId" in payload ? payload.cityId : payload.city;
      state.map.cityId = city == null || city === "" ? null : city;
    }

    if ("placeId" in payload || "place" in payload) {
      var place = "placeId" in payload ? payload.placeId : payload.place;
      state.atlas.placeId = place == null || place === "" ? null : place;
    }
    if ("workId" in payload || "work" in payload) {
      var work = "workId" in payload ? payload.workId : payload.work;
      state.atlas.workId = work == null || work === "" ? null : work;
    }
    if ("trailVisible" in payload) state.atlas.visible = Boolean(payload.trailVisible);
    if ("visible" in payload) state.atlas.visible = Boolean(payload.visible);
    if ("modal" in payload) state.atlas.modal = Boolean(payload.modal);

    if ("personId" in payload || "person" in payload) {
      var person = "personId" in payload ? payload.personId : payload.person;
      state.river.personId = person == null || person === "" ? null : person;
    }
    if ("deepRead" in payload) state.river.deepRead = Boolean(payload.deepRead);
    if ("riverView" in payload) state.river.view = payload.riverView === "life" ? "life" : "river";
    if ("scope" in payload) state.river.scope = payload.scope == null ? "all" : payload.scope;
    if ("circle" in payload) state.river.cycle = payload.circle == null ? null : payload.circle;

    if ("passes" in payload) {
      var passes = Number(payload.passes);
      if (Number.isFinite(passes)) state.brush.passes = Math.max(1, Math.min(12, Math.trunc(passes)));
    }
    if ("node" in payload) state.brush.node = payload.node == null ? null : payload.node;

    if ("play" in payload) setMapPlay(state, Boolean(payload.play));
    if ("pause" in payload) setMapPlay(state, !payload.pause);

    return state;
  }

  function transitionScreen(state, nextScreen) {
    var next = normalizeScreen(nextScreen, "prologue");
    var previous = state.screen;
    state.screen = next;
    state.initialized[next] = true;

    if (previous !== next) {
      if (previous === "map") {
        state.map.resumeOnReturn = Boolean(
          state.map.playing && !state.map.paused && !state.map.manualPaused
        );
        state.map.playing = false;
        state.map.paused = true;
        state.map.suspended = true;
        state.map.frameActive = false;
        state.map.frameId = 0;
      }
      if (previous === "atlas") {
        state.atlas.playing = false;
        state.atlas.frameActive = false;
        state.atlas.suspended = true;
      }

      if (next === "map") {
        var shouldPlay = Boolean(state.map.resumeOnReturn && !state.map.manualPaused);
        state.map.suspended = false;
        state.map.playing = shouldPlay;
        state.map.paused = !shouldPlay;
        state.map.frameActive = shouldPlay;
        state.map.mode = shouldPlay ? (state.map.holdRemaining > 0 ? "intro" : "play") : state.map.mode;
      }
      if (next === "atlas") {
        state.atlas.suspended = false;
        state.atlas.elapsed = 0;
        state.atlas.playing = true;
        state.atlas.frameActive = true;
        state.atlas.epoch += 1;
        state.atlas.redraw += 1;
      }
      if (next === "river") {
        state.river.epoch += 1;
      }
    }

    state.nav.open = false;
    state.nav.hover = false;
    return state;
  }

  function advanceMap(state, dt) {
    var map = state.map;
    if (state.screen !== "map" || !map.playing || map.paused || !map.frameActive) {
      return state;
    }
    var delta = Number(dt);
    if (!Number.isFinite(delta) || delta <= 0) return state;

    var remaining = delta;
    if (map.holdRemaining > 0) {
      var used = Math.min(map.holdRemaining, remaining);
      map.holdRemaining -= used;
      remaining -= used;
    }
    if (remaining > 0) {
      map.playhead += remaining;
      if (map.durationMs > 0) map.playhead = Math.min(map.playhead, map.durationMs);
      map.mode = "play";
    } else if (map.holdRemaining === 0) {
      map.mode = "play";
    }
    return state;
  }

  function advanceAtlas(state, dt) {
    var atlas = state.atlas;
    if (state.screen !== "atlas" || !atlas.playing || !atlas.frameActive) {
      return state;
    }
    var delta = Number(dt);
    if (!Number.isFinite(delta) || delta <= 0) return state;
    atlas.elapsed += delta;
    if (atlas.durationMs > 0) atlas.elapsed = Math.min(atlas.elapsed, atlas.durationMs);
    return state;
  }

  function reduce(state, action) {
    if (!state || typeof state !== "object") {
      state = createInitialState();
    }
    if (!action || typeof action !== "object") return state;

    var kind = normalizeType(action);
    var next;

    switch (kind) {
      case "navigate":
      case "screen":
      case "setscreen":
      case "goscreen":
        next = clone(state);
        transitionScreen(next, action.screen != null ? action.screen : action.to);
        applyPayload(next, action.payload || action);
        return next;

      case "initscreen":
      case "initialize":
        next = clone(state);
        var target = normalizeScreen(action.screen, next.screen);
        next.initialized[target] = true;
        return next;

      case "setviewport":
      case "viewport":
      case "resize":
        next = clone(state);
        var width = Number(action.width);
        var height = Number(action.height);
        if (Number.isFinite(width) && width >= 0) next.viewport.width = width;
        if (Number.isFinite(height) && height >= 0) next.viewport.height = height;
        next.viewport.generation += 1;
        return next;

      case "navshow":
      case "opennav":
        next = clone(state);
        next.nav.open = true;
        return next;

      case "navhide":
      case "closenav":
        next = clone(state);
        next.nav.open = false;
        next.nav.hover = false;
        return next;

      case "navhover":
      case "naventer":
        next = clone(state);
        next.nav.open = true;
        next.nav.hover = true;
        return next;

      case "navleave":
        next = clone(state);
        next.nav.hover = false;
        return next;

      case "mapselectyear":
      case "selectyear":
      case "mapyear":
      case "year":
        next = clone(state);
        next.map.year = normalizeYear(
          action.year != null ? action.year : action.value,
          next.map.year
        );
        return next;

      case "mapselectcity":
      case "selectcity":
      case "mapcity":
      case "city":
        next = clone(state);
        var city = action.cityId != null ? action.cityId : action.city;
        if (city == null) city = action.value;
        next.map.cityId = city == null || city === "" ? null : city;
        return next;

      case "mapseek":
      case "seek":
        next = clone(state);
        var seek = Number(action.playhead != null ? action.playhead : action.ms);
        if (Number.isFinite(seek)) {
          next.map.playhead = Math.max(0, seek);
          if (!("holdRemaining" in action)) next.map.holdRemaining = 0;
          next.map.mode = "play";
        }
        if ("holdRemaining" in action) {
          var hold = Number(action.holdRemaining);
          if (Number.isFinite(hold)) next.map.holdRemaining = Math.max(0, hold);
        }
        return next;

      case "mapplay":
      case "play":
        next = clone(state);
        if (kind === "play" && state.screen === "atlas") {
          next.atlas.playing = true;
          next.atlas.frameActive = true;
          next.atlas.suspended = false;
        } else {
          setMapPlay(next, true);
        }
        return next;

      case "mappause":
      case "pause":
        next = clone(state);
        if (kind === "pause" && state.screen === "atlas") {
          next.atlas.playing = false;
          next.atlas.frameActive = false;
        } else {
          setMapPlay(next, false);
        }
        return next;

      case "maptoggle":
      case "toggleplay":
        next = clone(state);
        if (state.screen === "atlas") {
          var atlasOn = !next.atlas.playing;
          next.atlas.playing = atlasOn;
          next.atlas.frameActive = atlasOn;
          next.atlas.suspended = !atlasOn;
        } else {
          setMapPlay(next, !state.map.playing);
        }
        return next;

      case "maptick":
      case "maptime":
      case "advanceclock":
        next = clone(state);
        return advanceMap(next, action.dt != null ? action.dt : action.deltaMs != null ? action.deltaMs : action.ms);

      case "atlasselectplace":
      case "selectplace":
      case "atlasplace":
      case "place":
        next = clone(state);
        var place = action.placeId != null ? action.placeId : action.place;
        if (place == null) place = action.value;
        next.atlas.placeId = place == null || place === "" ? null : place;
        return next;

      case "atlasselectwork":
      case "selectwork":
      case "atlaswork":
      case "work":
        next = clone(state);
        var work = action.workId != null ? action.workId : action.work;
        if (work == null) work = action.value;
        next.atlas.workId = work == null || work === "" ? null : work;
        return next;

      case "atlastrailvisible":
      case "atlasvisible":
      case "trailvisible":
      case "trailvisibility":
        next = clone(state);
        var visible = action.visible != null ? action.visible : action.value;
        if ("trailVisible" in action) visible = action.trailVisible;
        next.atlas.visible = Boolean(visible);
        return next;

      case "atlasmodal":
      case "modal":
        next = clone(state);
        next.atlas.modal = Boolean(action.open != null ? action.open : action.modal != null ? action.modal : action.value);
        return next;

      case "atlastick":
      case "atlastime":
        next = clone(state);
        return advanceAtlas(next, action.dt != null ? action.dt : action.deltaMs != null ? action.deltaMs : action.ms);

      case "atlasreplay":
      case "replayatlas":
        next = clone(state);
        next.atlas.elapsed = 0;
        next.atlas.epoch += 1;
        next.atlas.redraw += 1;
        if (state.screen === "atlas") {
          next.atlas.playing = true;
          next.atlas.frameActive = true;
          next.atlas.suspended = false;
        }
        return next;

      case "riverview":
      case "riverpanel":
        next = clone(state);
        next.river.view = action.view === "life" || action.value === "life" ? "life" : "river";
        return next;

      case "riverscope":
        next = clone(state);
        next.river.scope = action.scope == null ? "all" : action.scope;
        return next;

      case "rivercircle":
        next = clone(state);
        next.river.cycle = action.circle == null ? null : action.circle;
        return next;

      case "riverselectperson":
      case "selectperson":
      case "riverperson":
      case "person":
        next = clone(state);
        var person = action.personId != null ? action.personId : action.person;
        if (person == null) person = action.value;
        next.river.personId = person == null || person === "" ? null : person;
        next.river.deepRead = Boolean(person);
        return next;

      case "brushpasses":
      case "passes":
        next = clone(state);
        var passes = Number(action.passes != null ? action.passes : action.value);
        if (Number.isFinite(passes)) {
          next.brush.passes = Math.max(1, Math.min(12, Math.trunc(passes)));
        }
        return next;

      case "brushnode":
      case "node":
        next = clone(state);
        next.brush.node = action.node == null ? null : action.node;
        return next;

      case "assistantopen":
        next = clone(state);
        next.assistant.open = true;
        return next;

      case "assistantclose":
        next = clone(state);
        next.assistant.open = false;
        return next;

      case "assistantposition":
        next = clone(state);
        next.assistant.position = {
          left: Number.isFinite(Number(action.left)) ? Number(action.left) : null,
          top: Number.isFinite(Number(action.top)) ? Number(action.top) : null
        };
        return next;

      case "assistanthealth":
        next = clone(state);
        next.assistant.health = action.health == null ? "unknown" : action.health;
        return next;

      case "reset":
        return createInitialState();

      default:
        return state;
    }
  }

  function selectState(state) {
    return {
      screen: state.screen,
      year: state.map.year,
      cityId: state.map.cityId,
      placeId: state.atlas.placeId,
      workId: state.atlas.workId,
      personId: state.river.personId,
      mapPlaying: Boolean(state.map.playing && !state.map.paused),
      mapPaused: Boolean(state.map.paused),
      atlasPlaying: Boolean(state.atlas.playing),
      trailVisible: Boolean(state.atlas.visible),
      navOpen: Boolean(state.nav.open)
    };
  }

  function cycleScreen(current, delta) {
    var index = SCREENS.indexOf(normalizeScreen(current, "prologue"));
    if (index < 0) index = 0;
    var step = delta < 0 ? -1 : 1;
    return SCREENS[(index + step + SCREENS.length) % SCREENS.length];
  }

  function isEditableTarget(target) {
    if (!target) return false;
    var tag = String(target.tagName || "").toUpperCase();
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
    if (target.isContentEditable === true) return true;
    if (typeof target.getAttribute === "function") {
      var editable = target.getAttribute("contenteditable");
      if (editable !== null && String(editable).toLowerCase() !== "false") return true;
    }
    if (typeof target.closest === "function") {
      if (target.closest("input,textarea,select,[contenteditable]:not([contenteditable='false'])")) {
        return true;
      }
    }
    return false;
  }

  function isComposing(event) {
    if (!event) return false;
    return Boolean(
      event.isComposing === true ||
      event.keyCode === 229 ||
      event.which === 229 ||
      event.key === "Process"
    );
  }

  function keyDecision(event) {
    if (!event || event.defaultPrevented) return { handled: false };

    var key = event.key;
    var isTab = key === "Tab" || event.code === "Tab" || event.keyCode === 9;
    if (isTab && event.altKey) {
      return {
        handled: true,
        delta: event.shiftKey ? -1 : 1,
        reason: "alt-tab"
      };
    }

    var isBracket = key === "]" || (key == null && event.code === "BracketRight");
    if (!isBracket) return { handled: false, reason: "other" };
    if (isComposing(event)) return { handled: false, reason: "composing" };
    if (isEditableTarget(event.target)) return { handled: false, reason: "editable" };
    return { handled: true, delta: 1, reason: "bracket" };
  }

  function handleKeyWith(store, event) {
    var decision = keyDecision(event);
    if (!decision.handled) return false;
    if (typeof event.preventDefault === "function") event.preventDefault();
    var current = store.getState().screen;
    store.navigate(cycleScreen(current, decision.delta));
    return true;
  }

  function resolveEnvironment(options) {
    var win = options && Object.prototype.hasOwnProperty.call(options, "window")
      ? options.window
      : (typeof window !== "undefined" ? window : null);
    var doc = options && Object.prototype.hasOwnProperty.call(options, "document")
      ? options.document
      : (win && win.document ? win.document : (typeof document !== "undefined" ? document : null));
    var location = options && Object.prototype.hasOwnProperty.call(options, "location")
      ? options.location
      : (win && win.location ? win.location : (typeof location !== "undefined" ? location : null));
    var history = options && Object.prototype.hasOwnProperty.call(options, "history")
      ? options.history
      : (win && win.history ? win.history : (typeof history !== "undefined" ? history : null));
    return { win: win, doc: doc, location: location, history: history };
  }

  function createStore(options) {
    options = options || {};
    var env = resolveEnvironment(options);
    var timerApi = options.timers || {
      setTimeout: function (fn, ms) {
        if (env.win && typeof env.win.setTimeout === "function") {
          return env.win.setTimeout(fn, ms);
        }
        return setTimeout(fn, ms);
      },
      clearTimeout: function (id) {
        if (env.win && typeof env.win.clearTimeout === "function") {
          env.win.clearTimeout(id);
          return;
        }
        clearTimeout(id);
      }
    };
    var cancelFrame = options.cancelAnimationFrame || function (id) {
      if (env.win && typeof env.win.cancelAnimationFrame === "function") {
        env.win.cancelAnimationFrame(id);
      } else if (typeof cancelAnimationFrame === "function") {
        cancelAnimationFrame(id);
      }
    };

    var state = createInitialState();
    var listeners = [];
    var navTimer = null;
    var resizeTimer = null;
    var frameHandles = { map: 0, atlas: 0 };
    var bound = false;
    var applyingHash = false;

    function getState() {
      return state;
    }

    function subscribe(listener) {
      if (typeof listener !== "function") return function () {};
      listeners.push(listener);
      return function () {
        var index = listeners.indexOf(listener);
        if (index !== -1) listeners.splice(index, 1);
      };
    }

    function emit(previous, action) {
      var snapshot = listeners.slice();
      for (var i = 0; i < snapshot.length; i += 1) {
        snapshot[i](state, previous, action);
      }
    }

    function clearNavTimer() {
      if (navTimer !== null) {
        timerApi.clearTimeout(navTimer);
        navTimer = null;
      }
    }

    function scheduleNavHide(delay) {
      clearNavTimer();
      var wait = delay == null ? (state.nav.autoHideMs || NAV_AUTO_HIDE_MS) : delay;
      navTimer = timerApi.setTimeout(function () {
        navTimer = null;
        if (!state.nav.hover) dispatch({ type: "NAV_HIDE" });
      }, wait);
    }

    function syncHash(screen) {
      if (!env.location) return;
      var target = "#" + screen;
      if (env.location.hash === target) return;
      try {
        if (env.history && typeof env.history.replaceState === "function") {
          applyingHash = true;
          env.history.replaceState(null, "", target);
          applyingHash = false;
          if (env.location.hash !== target) env.location.hash = target;
        } else {
          applyingHash = true;
          env.location.hash = target;
          applyingHash = false;
        }
      } catch (error) {
        applyingHash = false;
        try {
          env.location.hash = target;
        } catch (ignored) {
          return;
        }
      }
    }

    function renderDom() {
      var doc = env.doc;
      if (!doc) return;

      var activeCount = 0;
      SCREENS.forEach(function (name) {
        var section = typeof doc.getElementById === "function" ? doc.getElementById(name) : null;
        if (!section) return;
        var active = state.screen === name;
        if (active) activeCount += 1;
        if (section.classList && typeof section.classList.toggle === "function") {
          section.classList.toggle("active", active);
        }
        if (typeof section.setAttribute === "function") {
          section.setAttribute("aria-hidden", active ? "false" : "true");
        }
        try {
          section.inert = !active;
        } catch (ignored) {}
      });

      var nav = typeof doc.getElementById === "function" ? doc.getElementById("hbh-nav") : null;
      if (nav && nav.classList && typeof nav.classList.toggle === "function") {
        nav.classList.toggle("open", Boolean(state.nav.open));
      }

      var buttons = typeof doc.querySelectorAll === "function" ? doc.querySelectorAll("[data-go]") : [];
      for (var i = 0; i < buttons.length; i += 1) {
        var button = buttons[i];
        var go = button && button.dataset ? button.dataset.go : null;
        if (!go) continue;
        var isActive = go === state.screen;
        if (button.classList && typeof button.classList.toggle === "function") {
          button.classList.toggle("active", isActive);
        }
        if (typeof button.setAttribute === "function") {
          button.setAttribute("aria-current", isActive ? "page" : "false");
        }
      }
      return activeCount;
    }

    function cancelScreenFrame(screen) {
      var id = frameHandles[screen];
      if (id) {
        cancelFrame(id);
        frameHandles[screen] = 0;
      }
    }

    function dispatch(action) {
      var previous = state;
      var previousScreen = previous.screen;
      var next = reduce(previous, action);
      if (next === previous) return state;
      state = next;

      if (state.screen !== previousScreen) {
        clearNavTimer();
        if (previousScreen === "map" || state.screen !== "map") cancelScreenFrame("map");
        if (previousScreen === "atlas" || state.screen !== "atlas") cancelScreenFrame("atlas");
        syncHash(state.screen);
      }
      renderDom();
      emit(previous, action);
      return state;
    }

    function navigate(screen, payload) {
      dispatch({
        type: "NAVIGATE",
        screen: normalizeScreen(screen, "prologue"),
        payload: payload
      });
      syncHash(state.screen);
      renderDom();
      return state;
    }

    function handleKey(event) {
      return handleKeyWith(api, event);
    }

    function showNav(autoHide) {
      clearNavTimer();
      dispatch({ type: "NAV_SHOW" });
      if (state.nav.hover) return state;
      if (autoHide !== false) scheduleNavHide();
      return state;
    }

    function hideNav() {
      clearNavTimer();
      dispatch({ type: "NAV_HIDE" });
      return state;
    }

    function hoverNav() {
      clearNavTimer();
      dispatch({ type: "NAV_HOVER" });
      return state;
    }

    function leaveNav() {
      clearNavTimer();
      dispatch({ type: "NAV_LEAVE" });
      scheduleNavHide();
      return state;
    }

    function onHashChange() {
      if (applyingHash) return;
      var raw = env.location && env.location.hash ? env.location.hash.replace(/^#/, "") : "";
      var target = SCREENS.indexOf(raw) !== -1 ? raw : "prologue";
      if (target !== state.screen) {
        dispatch({ type: "NAVIGATE", screen: target, source: "hash" });
      } else if (raw !== target) {
        syncHash(target);
      }
    }

    function onKeyDown(event) {
      handleKey(event);
    }

    function onResize() {
      if (resizeTimer !== null) {
        timerApi.clearTimeout(resizeTimer);
        resizeTimer = null;
      }
      resizeTimer = timerApi.setTimeout(function () {
        resizeTimer = null;
        var width = env.win && Number.isFinite(Number(env.win.innerWidth))
          ? Number(env.win.innerWidth)
          : env.win && Number.isFinite(Number(env.win.clientWidth))
            ? Number(env.win.clientWidth)
            : 0;
        var height = env.win && Number.isFinite(Number(env.win.innerHeight))
          ? Number(env.win.innerHeight)
          : env.win && Number.isFinite(Number(env.win.clientHeight))
            ? Number(env.win.clientHeight)
            : 0;
        dispatch({ type: "SET_VIEWPORT", width: width, height: height });
      }, RESIZE_DEBOUNCE_MS);
    }

    function onPointerMove(event) {
      if (!event) return;
      var y = Number(event.clientY);
      if (!Number.isFinite(y)) return;
      if (y <= 64) {
        if (!state.nav.open || !state.nav.hover) hoverNav();
      } else if (state.nav.hover) {
        leaveNav();
      }
    }

    function bindBrowser() {
      if (bound) return api;
      bound = true;

      var win = env.win;
      var doc = env.doc;
      if (win && typeof win.addEventListener === "function") {
        win.addEventListener("keydown", onKeyDown);
        win.addEventListener("resize", onResize);
        win.addEventListener("hashchange", onHashChange);
        win.addEventListener("pointermove", onPointerMove);
        win.addEventListener("mousemove", onPointerMove);
      }

      var nav = doc && typeof doc.getElementById === "function" ? doc.getElementById("hbh-nav") : null;
      if (nav && typeof nav.addEventListener === "function") {
        nav.addEventListener("mouseenter", hoverNav);
        nav.addEventListener("pointerenter", hoverNav);
        nav.addEventListener("mouseleave", leaveNav);
        nav.addEventListener("pointerleave", leaveNav);
      }

      var buttons = doc && typeof doc.querySelectorAll === "function" ? doc.querySelectorAll("[data-go]") : [];
      for (var i = 0; i < buttons.length; i += 1) {
        (function (button) {
          if (!button || typeof button.addEventListener !== "function") return;
          button.addEventListener("click", function () {
            var target = button.dataset ? button.dataset.go : null;
            if (target) navigate(target);
          });
        })(buttons[i]);
      }

      if (win) {
        var width = Number(win.innerWidth);
        var height = Number(win.innerHeight);
        if (Number.isFinite(width) && Number.isFinite(height)) {
          dispatch({ type: "SET_VIEWPORT", width: width, height: height });
        }
      }

      if (env.location) {
        var initial = String(env.location.hash || "").replace(/^#/, "");
        if (initial && SCREENS.indexOf(initial) === -1) {
          navigate("prologue");
        } else if (initial && initial !== state.screen) {
          navigate(initial);
        } else {
          syncHash(state.screen);
          renderDom();
        }
      } else {
        renderDom();
      }

      showNav(true);
      return api;
    }

    function setFrameHandle(screen, id) {
      var key = normalizeScreen(screen, "");
      if (key !== "map" && key !== "atlas") return false;
      var active = key === "map" ? state.map.frameActive : state.atlas.frameActive;
      if (!active) {
        if (id) cancelFrame(id);
        frameHandles[key] = 0;
        return false;
      }
      frameHandles[key] = id || 0;
      return true;
    }

    var api = {
      getState: getState,
      subscribe: subscribe,
      dispatch: dispatch,
      navigate: navigate,
      handleKey: handleKey,
      showNav: showNav,
      hideNav: hideNav,
      hoverNav: hoverNav,
      leaveNav: leaveNav,
      bindBrowser: bindBrowser,
      syncHash: function () { syncHash(state.screen); },
      renderDom: renderDom,
      setFrameHandle: setFrameHandle,
      cancelFrame: cancelScreenFrame,
      reset: function () {
        clearNavTimer();
        if (resizeTimer !== null) {
          timerApi.clearTimeout(resizeTimer);
          resizeTimer = null;
        }
        cancelScreenFrame("map");
        cancelScreenFrame("atlas");
        state = createInitialState();
        renderDom();
        return state;
      }
    };

    if (options.autoBind) bindBrowser();
    return api;
  }

  var defaultStore = createStore({
    autoBind: false
  });

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", function () {
        defaultStore.bindBrowser();
      });
    } else {
      defaultStore.bindBrowser();
    }
  }

  var api = {
    SCREENS: SCREENS,
    NAV_AUTO_HIDE_MS: NAV_AUTO_HIDE_MS,
    INTRO_HOLD_MS: INTRO_HOLD_MS,
    RESIZE_DEBOUNCE_MS: RESIZE_DEBOUNCE_MS,
    YEAR_MIN: YEAR_MIN,
    YEAR_MAX: YEAR_MAX,
    createInitialState: createInitialState,
    cloneState: clone,
    reduce: reduce,
    selectState: selectState,
    normalizeScreen: normalizeScreen,
    normalizeYear: normalizeYear,
    cycleScreen: cycleScreen,
    keyDecision: keyDecision,
    createStore: createStore,
    getState: function () { return defaultStore.getState(); },
    subscribe: function (listener) { return defaultStore.subscribe(listener); },
    dispatch: function (action) { return defaultStore.dispatch(action); },
    navigate: function (screen, payload) { return defaultStore.navigate(screen, payload); },
    handleKey: function (event) { return defaultStore.handleKey(event); },
    showNav: function (autoHide) { return defaultStore.showNav(autoHide); },
    hideNav: function () { return defaultStore.hideNav(); },
    hoverNav: function () { return defaultStore.hoverNav(); },
    leaveNav: function () { return defaultStore.leaveNav(); },
    bindBrowser: function () { return defaultStore.bindBrowser(); },
    renderDom: function () { return defaultStore.renderDom(); },
    setFrameHandle: function (screen, id) { return defaultStore.setFrameHandle(screen, id); },
    resetStore: function () { return defaultStore.reset(); }
  };

  return api;
});
