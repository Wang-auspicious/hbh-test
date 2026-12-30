"use strict";

const test = require("node:test");
const assert = require("node:assert");
const {
  SCREENS,
  NAV_AUTO_HIDE_MS,
  INTRO_HOLD_MS,
  RESIZE_DEBOUNCE_MS,
  createInitialState,
  cloneState,
  reduce,
  selectState,
  createStore
} = require("../web/store.js");

const INVARIANTS = Object.freeze({
  NAV_AUTO_HIDE_MS: 2200,
  YEAR_MIN: 1865,
  YEAR_MAX: 1955,
  SCREEN_COUNT: 5
});

function createFakeTimers() {
  let now = 0;
  let sequence = 0;
  const tasks = new Map();
  return {
    setTimeout(fn, ms) {
      const id = ++sequence;
      tasks.set(id, { at: now + Math.max(0, Number(ms) || 0), fn });
      return id;
    },
    clearTimeout(id) {
      tasks.delete(id);
    },
    tick(ms) {
      const target = now + Math.max(0, Number(ms) || 0);
      while (true) {
        let nextId = null;
        let nextTask = null;
        for (const [id, task] of tasks) {
          if (task.at > target) continue;
          if (
            nextTask === null ||
            task.at < nextTask.at ||
            (task.at === nextTask.at && id < nextId)
          ) {
            nextId = id;
            nextTask = task;
          }
        }
        if (!nextTask) break;
        tasks.delete(nextId);
        now = nextTask.at;
        nextTask.fn();
      }
      now = target;
    },
    pending() {
      return tasks.size;
    }
  };
}

class FakeClassList {
  constructor() {
    this.values = new Set();
  }
  toggle(name, force) {
    if (force === undefined) {
      if (this.values.has(name)) {
        this.values.delete(name);
        return false;
      }
      this.values.add(name);
      return true;
    }
    if (force) {
      this.values.add(name);
      return true;
    }
    this.values.delete(name);
    return false;
  }
  contains(name) {
    return this.values.has(name);
  }
}

class FakeElement {
  constructor(id, tagName) {
    this.id = id || "";
    this.tagName = tagName || "DIV";
    this.classList = new FakeClassList();
    this.attrs = Object.create(null);
    this.dataset = Object.create(null);
    this.listeners = Object.create(null);
    this.inert = false;
  }
  setAttribute(name, value) {
    this.attrs[name] = String(value);
  }
  getAttribute(name) {
    return name in this.attrs ? this.attrs[name] : null;
  }
  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }
  dispatch(type, event) {
    const list = this.listeners[type] || [];
    for (const fn of list) fn(event || {});
  }
}

function createFakeBrowser(options) {
  const opts = options || {};
  const timers = opts.timers || createFakeTimers();
  const location = { hash: opts.hash || "" };
  const history = {
    replaceState(_state, _title, url) {
      if (typeof url === "string" && url.startsWith("#")) {
        location.hash = url;
      }
    }
  };
  const sections = Object.create(null);
  for (const name of SCREENS) sections[name] = new FakeElement(name, "SECTION");
  const nav = new FakeElement("hbh-nav", "NAV");
  const buttons = SCREENS.map((name) => {
    const button = new FakeElement("nav-" + name, "BUTTON");
    button.dataset.go = name;
    return button;
  });
  const doc = {
    getElementById(id) {
      if (id === "hbh-nav") return nav;
      return sections[id] || null;
    },
    querySelectorAll(selector) {
      if (selector === "[data-go]") return buttons;
      return [];
    }
  };
  const win = {
    document: doc,
    location: location,
    history: history,
    innerWidth: opts.width == null ? 1440 : opts.width,
    innerHeight: opts.height == null ? 900 : opts.height,
    listeners: Object.create(null),
    addEventListener(type, fn) {
      if (!this.listeners[type]) this.listeners[type] = [];
      this.listeners[type].push(fn);
    },
    dispatch(type, event) {
      const list = this.listeners[type] || [];
      for (const fn of list) fn(event || {});
    }
  };
  return { timers, location, history, sections, nav, buttons, doc, win };
}

function activeScreens(browser) {
  return SCREENS.filter((name) => browser.sections[name].classList.contains("active"));
}

function activeNavButtons(browser) {
  return SCREENS.filter((name) =>
    browser.buttons.find((button) => button.dataset.go === name).classList.contains("active")
  );
}

function createBoundStore(options) {
  const opts = options || {};
  const browser = createFakeBrowser(opts);
  const canceledFrames = [];
  const store = createStore({
    window: browser.win,
    document: browser.doc,
    location: browser.location,
    history: browser.history,
    timers: browser.timers,
    cancelAnimationFrame(id) {
      canceledFrames.push(id);
    },
    autoBind: false
  });
  store.bindBrowser();
  return { store, browser, timers: browser.timers, canceledFrames };
}

function validateInvariants(state) {
  assert.strictEqual(INVARIANTS.NAV_AUTO_HIDE_MS, 2200);
  assert.ok(
    SCREENS.includes(state.screen),
    "unique active screen must be one of the five screens"
  );
  assert.strictEqual(
    state.nav.autoHideMs,
    INVARIANTS.NAV_AUTO_HIDE_MS,
    "nav auto-hide must stay at 2200ms"
  );
  assert.ok(
    Number.isInteger(state.map.year) &&
      state.map.year >= INVARIANTS.YEAR_MIN &&
      state.map.year <= INVARIANTS.YEAR_MAX,
    "selected year must stay within 1865-1955"
  );
  if (state.screen !== "map") {
    assert.strictEqual(
      state.map.frameActive,
      false,
      "offscreen map must not keep a frame active"
    );
    assert.strictEqual(
      state.map.playing,
      false,
      "offscreen map must not keep playing"
    );
  }
  if (state.screen !== "atlas") {
    assert.strictEqual(
      state.atlas.frameActive,
      false,
      "offscreen atlas must not keep a frame active"
    );
  }
  if (state.map.frameActive) {
    assert.strictEqual(state.screen, "map", "map frame may only run on map screen");
    assert.strictEqual(state.map.playing, true, "map frame requires playing state");
  }
  if (state.atlas.frameActive) {
    assert.strictEqual(
      state.screen,
      "atlas",
      "atlas frame may only run on atlas screen"
    );
    assert.strictEqual(
      state.atlas.playing,
      true,
      "atlas frame requires playing state"
    );
  }
}

test("initial state carries one current screen and all shared selections", () => {
  const state = createInitialState();
  assert.strictEqual(state.screen, "prologue");
  assert.strictEqual(SCREENS.length, INVARIANTS.SCREEN_COUNT);
  assert.deepStrictEqual(
    SCREENS.map((name) => state.initialized[name]),
    [true, false, false, false, false]
  );
  assert.strictEqual(state.map.year, 1865);
  assert.strictEqual(state.map.cityId, null);
  assert.strictEqual(state.atlas.placeId, null);
  assert.strictEqual(state.atlas.workId, null);
  assert.strictEqual(state.atlas.visible, true);
  assert.strictEqual(state.river.personId, null);
  assert.strictEqual(state.map.playing, false);
  assert.strictEqual(state.map.frameActive, false);
  assert.strictEqual(state.nav.open, false);
  assert.strictEqual(state.nav.autoHideMs, 2200);
  assert.strictEqual(state.map.holdRemaining, INTRO_HOLD_MS);
  validateInvariants(state);
});

test("reduce is the single writer and keeps selections shared across screens", () => {
  const initial = createInitialState();
  let state = reduce(initial, { type: "MAP_SELECT_YEAR", year: 1937 });
  assert.strictEqual(initial.map.year, 1865);
  assert.strictEqual(state.map.year, 1937);

  state = reduce(state, { type: "MAP_SELECT_CITY", cityId: "上海" });
  state = reduce(state, { type: "ATLAS_SELECT_PLACE", placeId: "黄山" });
  state = reduce(state, { type: "ATLAS_SELECT_WORK", workId: "work-212" });
  state = reduce(state, { type: "RIVER_SELECT_PERSON", personId: "傅雷" });
  state = reduce(state, { type: "ATLAS_TRAIL_VISIBLE", visible: false });
  state = reduce(state, { type: "BRUSH_PASSES", passes: 9 });

  assert.deepStrictEqual(selectState(state), {
    screen: "prologue",
    year: 1937,
    cityId: "上海",
    placeId: "黄山",
    workId: "work-212",
    personId: "傅雷",
    mapPlaying: false,
    mapPaused: false,
    atlasPlaying: false,
    trailVisible: false,
    navOpen: false
  });

  const onMap = reduce(state, { type: "NAVIGATE", screen: "map" });
  assert.strictEqual(onMap.screen, "map");
  assert.strictEqual(onMap.initialized.map, true);
  assert.strictEqual(selectState(onMap).year, 1937);
  assert.strictEqual(selectState(onMap).cityId, "上海");
  assert.strictEqual(selectState(onMap).placeId, "黄山");
  assert.strictEqual(selectState(onMap).workId, "work-212");
  assert.strictEqual(selectState(onMap).personId, "傅雷");
  assert.strictEqual(selectState(onMap).trailVisible, false);
  assert.strictEqual(onMap.brush.passes, 9);
  validateInvariants(onMap);

  const onAtlas = reduce(onMap, { type: "NAVIGATE", screen: "atlas" });
  assert.strictEqual(selectState(onAtlas).year, 1937);
  assert.strictEqual(selectState(onAtlas).cityId, "上海");
  assert.strictEqual(selectState(onAtlas).placeId, "黄山");
  assert.strictEqual(selectState(onAtlas).personId, "傅雷");
  assert.strictEqual(selectState(onAtlas).trailVisible, false);
  validateInvariants(onAtlas);
});

test("navigate syncs five-screen hash, unique active layer and nav button", () => {
  const { store, browser } = createBoundStore();
  assert.strictEqual(browser.location.hash, "#prologue");
  assert.deepStrictEqual(activeScreens(browser), ["prologue"]);
  assert.deepStrictEqual(activeNavButtons(browser), ["prologue"]);
  assert.strictEqual(browser.sections.prologue.getAttribute("aria-hidden"), "false");
  assert.strictEqual(browser.sections.map.getAttribute("aria-hidden"), "true");
  assert.strictEqual(browser.sections.map.inert, true);

  for (const screen of SCREENS) {
    store.navigate(screen);
    assert.strictEqual(store.getState().screen, screen);
    assert.strictEqual(browser.location.hash, "#" + screen);
    assert.deepStrictEqual(activeScreens(browser), [screen]);
    assert.deepStrictEqual(activeNavButtons(browser), [screen]);
    assert.strictEqual(browser.sections[screen].inert, false);
    for (const other of SCREENS) {
      if (other === screen) continue;
      assert.strictEqual(browser.sections[other].classList.contains("active"), false);
      assert.strictEqual(browser.sections[other].inert, true);
    }
  }

  store.navigate("not-a-screen");
  assert.strictEqual(store.getState().screen, "prologue");
  assert.strictEqual(browser.location.hash, "#prologue");
  assert.deepStrictEqual(activeScreens(browser), ["prologue"]);

  const riverButton = browser.buttons.find((button) => button.dataset.go === "river");
  riverButton.dispatch("click", {});
  assert.strictEqual(store.getState().screen, "river");
  assert.strictEqual(browser.location.hash, "#river");
  assert.deepStrictEqual(activeNavButtons(browser), ["river"]);
});

test("hash changes drive screen state and illegal hash returns to prologue", () => {
  const { store, browser } = createBoundStore();
  browser.location.hash = "#brush";
  browser.win.dispatch("hashchange", {});
  assert.strictEqual(store.getState().screen, "brush");
  assert.deepStrictEqual(activeScreens(browser), ["brush"]);
  assert.deepStrictEqual(activeNavButtons(browser), ["brush"]);

  browser.location.hash = "#unknown";
  browser.win.dispatch("hashchange", {});
  assert.strictEqual(store.getState().screen, "prologue");
  assert.strictEqual(browser.location.hash, "#prologue");
  assert.deepStrictEqual(activeScreens(browser), ["prologue"]);
  validateInvariants(store.getState());
});

test("handleKey cycles with ] and Alt+Tab while honoring three editing exceptions", () => {
  const { store, browser } = createBoundStore();
  const visited = [];
  for (let i = 0; i < SCREENS.length; i += 1) {
    const event = {
      key: "]",
      code: "BracketRight",
      prevented: false,
      preventDefault() {
        this.prevented = true;
      }
    };
    assert.strictEqual(store.handleKey(event), true);
    assert.strictEqual(event.prevented, true);
    visited.push(store.getState().screen);
    assert.strictEqual(browser.location.hash, "#" + store.getState().screen);
  }
  assert.deepStrictEqual(visited, ["map", "atlas", "river", "brush", "prologue"]);

  const altTab = {
    key: "Tab",
    code: "Tab",
    altKey: true,
    shiftKey: true,
    prevented: false,
    preventDefault() {
      this.prevented = true;
    }
  };
  assert.strictEqual(store.handleKey(altTab), true);
  assert.strictEqual(store.getState().screen, "brush");
  assert.strictEqual(altTab.prevented, true);

  const altTabForward = {
    key: "Tab",
    code: "Tab",
    altKey: true,
    shiftKey: false,
    preventDefault() {}
  };
  assert.strictEqual(store.handleKey(altTabForward), true);
  assert.strictEqual(store.getState().screen, "prologue");

  const inputTarget = { tagName: "INPUT" };
  const inputEvent = {
    key: "]",
    target: inputTarget,
    preventDefault() {
      throw new Error("editing exception must not prevent default");
    }
  };
  assert.strictEqual(store.handleKey(inputEvent), false);
  assert.strictEqual(store.getState().screen, "prologue");

  const editableTarget = {
    tagName: "DIV",
    getAttribute(name) {
      return name === "contenteditable" ? "true" : null;
    }
  };
  assert.strictEqual(
    store.handleKey({ key: "]", target: editableTarget, preventDefault() {} }),
    false
  );
  assert.strictEqual(store.getState().screen, "prologue");

  const composingEvent = {
    key: "]",
    isComposing: true,
    target: { tagName: "DIV" },
    preventDefault() {
      throw new Error("composition exception must not prevent default");
    }
  };
  assert.strictEqual(store.handleKey(composingEvent), false);
  assert.strictEqual(store.getState().screen, "prologue");

  const altTabInInput = {
    key: "Tab",
    altKey: true,
    target: inputTarget,
    preventDefault() {}
  };
  assert.strictEqual(store.handleKey(altTabInInput), true);
  assert.strictEqual(store.getState().screen, "map");
});

test("top nav opens on reveal and hover, then collapses 2.2s after leave", () => {
  const { store, browser, timers } = createBoundStore();
  assert.strictEqual(store.getState().nav.open, true);
  assert.strictEqual(browser.nav.classList.contains("open"), true);
  timers.tick(NAV_AUTO_HIDE_MS - 1);
  assert.strictEqual(store.getState().nav.open, true);
  timers.tick(1);
  assert.strictEqual(store.getState().nav.open, false);
  assert.strictEqual(browser.nav.classList.contains("open"), false);

  browser.win.dispatch("pointermove", { clientY: 64 });
  assert.strictEqual(store.getState().nav.open, true);
  assert.strictEqual(store.getState().nav.hover, true);
  timers.tick(5000);
  assert.strictEqual(store.getState().nav.open, true);

  store.leaveNav();
  assert.strictEqual(store.getState().nav.hover, false);
  assert.strictEqual(store.getState().nav.open, true);
  timers.tick(NAV_AUTO_HIDE_MS - 1);
  assert.strictEqual(store.getState().nav.open, true);
  timers.tick(1);
  assert.strictEqual(store.getState().nav.open, false);

  browser.nav.dispatch("mouseenter", {});
  assert.strictEqual(store.getState().nav.open, true);
  browser.nav.dispatch("mouseleave", {});
  assert.strictEqual(store.getState().nav.hover, false);
  timers.tick(NAV_AUTO_HIDE_MS);
  assert.strictEqual(store.getState().nav.open, false);
});

test("leaving map stops its frame and pauses clock, returning restores progress", () => {
  const { store, browser, timers, canceledFrames } = createBoundStore();
  store.navigate("map");
  let state = store.getState();
  assert.strictEqual(state.map.playing, true);
  assert.strictEqual(state.map.paused, false);
  assert.strictEqual(state.map.frameActive, true);
  assert.strictEqual(store.setFrameHandle("map", 77), true);

  state = store.dispatch({ type: "MAP_TICK", dt: 1000 });
  assert.strictEqual(state.map.holdRemaining, 2000);
  assert.strictEqual(state.map.playhead, 0);
  assert.strictEqual(state.map.mode, "intro");

  store.navigate("atlas");
  state = store.getState();
  assert.strictEqual(state.map.playing, false);
  assert.strictEqual(state.map.paused, true);
  assert.strictEqual(state.map.frameActive, false);
  assert.deepStrictEqual(canceledFrames, [77]);
  validateInvariants(state);

  const offscreen = store.dispatch({ type: "MAP_TICK", dt: 5000 });
  assert.strictEqual(offscreen.map.playhead, 0);
  assert.strictEqual(offscreen.map.holdRemaining, 2000);

  store.dispatch({ type: "MAP_TICK", dt: 5000 });
  store.navigate("map");
  state = store.getState();
  assert.strictEqual(state.map.playing, true);
  assert.strictEqual(state.map.paused, false);
  assert.strictEqual(state.map.frameActive, true);
  assert.strictEqual(state.map.holdRemaining, 2000);
  assert.strictEqual(state.map.playhead, 0);

  state = store.dispatch({ type: "MAP_TICK", dt: 2000 });
  assert.strictEqual(state.map.holdRemaining, 0);
  assert.strictEqual(state.map.mode, "play");
  state = store.dispatch({ type: "MAP_TICK", dt: 500 });
  assert.strictEqual(state.map.playhead, 500);

  store.dispatch({ type: "MAP_PAUSE" });
  assert.strictEqual(store.getState().map.playing, false);
  assert.strictEqual(store.getState().map.paused, true);
  store.navigate("river");
  timers.tick(NAV_AUTO_HIDE_MS);
  store.navigate("map");
  assert.strictEqual(store.getState().map.playing, false);
  assert.strictEqual(store.getState().map.paused, true);
  assert.strictEqual(store.getState().map.frameActive, false);
  assert.strictEqual(store.getState().map.playhead, 500);
  store.dispatch({ type: "MAP_PLAY" });
  assert.strictEqual(store.getState().map.playing, true);
  assert.strictEqual(store.getState().map.frameActive, true);
  validateInvariants(store.getState());
  assert.ok(browser.location.hash === "#map");
});

test("returning to atlas replays trail and preserves trail visibility", () => {
  const { store } = createBoundStore();
  store.navigate("atlas");
  let state = store.getState();
  assert.strictEqual(state.atlas.epoch, 1);
  assert.strictEqual(state.atlas.redraw, 1);
  assert.strictEqual(state.atlas.elapsed, 0);
  assert.strictEqual(state.atlas.playing, true);
  assert.strictEqual(state.atlas.frameActive, true);

  state = store.dispatch({ type: "ATLAS_TICK", dt: 500 });
  assert.strictEqual(state.atlas.elapsed, 500);

  state = store.dispatch({ type: "ATLAS_TRAIL_VISIBLE", visible: false });
  assert.strictEqual(state.atlas.visible, false);

  store.navigate("river");
  state = store.getState();
  assert.strictEqual(state.atlas.frameActive, false);
  assert.strictEqual(state.atlas.playing, false);
  const stopped = store.dispatch({ type: "ATLAS_TICK", dt: 1000 });
  assert.strictEqual(stopped.atlas.elapsed, 500);
  validateInvariants(state);

  const canceled = store.dispatch({ type: "ATLAS_TICK", dt: 1000 });
  assert.strictEqual(canceled.atlas.elapsed, 500);

  store.navigate("atlas");
  state = store.getState();
  assert.strictEqual(state.atlas.epoch, 2);
  assert.strictEqual(state.atlas.redraw, 2);
  assert.strictEqual(state.atlas.elapsed, 0);
  assert.strictEqual(state.atlas.playing, true);
  assert.strictEqual(state.atlas.frameActive, true);
  assert.strictEqual(state.atlas.visible, false);
  state = store.dispatch({ type: "ATLAS_TICK", dt: 200 });
  assert.strictEqual(state.atlas.elapsed, 200);
  validateInvariants(state);
});

test("window resize is debounced and updates shared viewport once", () => {
  const { store, browser, timers } = createBoundStore({ width: 1440, height: 900 });
  const initialGeneration = store.getState().viewport.generation;
  assert.strictEqual(store.getState().viewport.width, 1440);
  assert.strictEqual(store.getState().viewport.height, 900);

  browser.win.innerWidth = 1100;
  browser.win.innerHeight = 800;
  browser.win.dispatch("resize", {});
  browser.win.dispatch("resize", {});
  timers.tick(RESIZE_DEBOUNCE_MS - 1);
  assert.strictEqual(store.getState().viewport.generation, initialGeneration);

  timers.tick(1);
  const state = store.getState();
  assert.strictEqual(state.viewport.width, 1100);
  assert.strictEqual(state.viewport.height, 800);
  assert.strictEqual(state.viewport.generation, initialGeneration + 1);
  validateInvariants(state);
});

test("independent validator rejects a mutated output that breaks offscreen stop invariant", () => {
  const initial = createInitialState();
  const output = reduce(initial, { type: "NAVIGATE", screen: "map" });
  validateInvariants(output);

  const tampered = cloneState(output);
  tampered.screen = "atlas";
  assert.throws(
    () => validateInvariants(tampered),
    (error) =>
      error &&
      error.name === "AssertionError" &&
      /offscreen map must not keep/.test(error.message)
  );

  const tamperedPlaying = cloneState(output);
  tamperedPlaying.screen = "atlas";
  tamperedPlaying.map.frameActive = false;
  tamperedPlaying.map.playing = true;
  assert.throws(
    () => validateInvariants(tamperedPlaying),
    (error) =>
      error &&
      error.name === "AssertionError" &&
      /offscreen map must not keep playing/.test(error.message)
  );
});

test("unknown actions leave state untouched without mutating prior output", () => {
  const initial = createInitialState();
  const next = reduce(initial, { type: "NOT_A_REAL_ACTION" });
  assert.strictEqual(next, initial);
  assert.deepStrictEqual(initial, createInitialState());
});
