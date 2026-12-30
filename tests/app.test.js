"use strict";

const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const App = require("../web/app.js");
const Store = require("../web/store.js");
const Assistant = require("../web/assistant.js");

const ROOT = path.join(__dirname, "..");
const SCREENS = ["prologue", "map", "atlas", "river", "brush"];

function loadGenerated(file, key) {
  const full = path.join(ROOT, "web", "data", file);
  const context = {};
  vm.runInNewContext(fs.readFileSync(full, "utf8"), context, { filename: full });
  return context[key];
}

const REAL_DATA = {
  journey: JSON.parse(fs.readFileSync(path.join(ROOT, "data", "life_journey.json"), "utf8")),
  river: loadGenerated("hbh_river_data.js", "HBH_RIVER"),
  atlas: loadGenerated("hbh_atlas_data.js", "HBH_ATLAS"),
  overview: loadGenerated("hbh_overview_data.js", "HBH_OVERVIEW"),
  brush: loadGenerated("hbh_brush_data.js", "HBH_BRUSH"),
  persons: JSON.parse(fs.readFileSync(path.join(ROOT, "data", "hbh_persons.json"), "utf8")).outputs.persons
};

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
          if (nextTask === null || task.at < nextTask.at ||
            (task.at === nextTask.at && id < nextId)) {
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
  constructor(owner) {
    this.owner = owner;
  }
  names() {
    return this.owner.className.split(/\s+/).filter(Boolean);
  }
  add(name) {
    const names = this.names();
    if (names.indexOf(name) < 0) names.push(name);
    this.owner.className = names.join(" ");
  }
  remove(name) {
    this.owner.className = this.names().filter(item => item !== name).join(" ");
  }
  contains(name) {
    return this.names().indexOf(name) >= 0;
  }
  toggle(name, force) {
    const has = this.contains(name);
    const next = force === undefined ? !has : Boolean(force);
    if (next) this.add(name);
    else this.remove(name);
    return next;
  }
}

class FakeElement {
  constructor(tagName, id) {
    this.tagName = String(tagName || "div").toUpperCase();
    this.id = id || "";
    this.className = "";
    this.classList = new FakeClassList(this);
    this.dataset = Object.create(null);
    this.attributes = Object.create(null);
    this.listeners = Object.create(null);
    this.children = [];
    this.textContent = "";
    this.inert = false;
    this.parentNode = null;
  }
  setAttribute(name, value) {
    const text = String(value);
    this.attributes[name] = text;
    if (name === "id") this.id = text;
    if (name === "class") this.className = text;
    if (name.indexOf("data-") === 0) {
      const key = name.slice(5).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
      this.dataset[key] = text;
    }
  }
  getAttribute(name) {
    if (name === "id") return this.id || null;
    if (name === "class") return this.className || null;
    return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null;
  }
  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }
  removeEventListener(type, fn) {
    const list = this.listeners[type] || [];
    const index = list.indexOf(fn);
    if (index >= 0) list.splice(index, 1);
  }
  dispatch(type, event) {
    const evt = Object.assign({}, event || {});
    if (!evt.target) evt.target = this;
    if (!evt.preventDefault) {
      evt.preventDefault = function () { evt.defaultPrevented = true; };
    }
    if (!evt.stopPropagation) {
      evt.stopPropagation = function () { evt.stopped = true; };
    }
    (this.listeners[type] || []).slice().forEach(fn => fn(evt));
    return evt;
  }
  appendChild(child) {
    if (!child) return child;
    if (child.parentNode) {
      const idx = child.parentNode.children.indexOf(child);
      if (idx >= 0) child.parentNode.children.splice(idx, 1);
    }
    child.parentNode = this;
    this.children.push(child);
    return child;
  }
}

class FakeDocument {
  constructor(elements) {
    this.elements = elements;
    this.body = new FakeElement("body", "body");
    this.head = new FakeElement("head", "head");
    this.readyState = "complete";
    this.defaultView = null;
  }
  getElementById(id) {
    return this.elements[id] || null;
  }
  querySelectorAll(selector) {
    if (selector === "[data-go]") return this.elements.__buttons || [];
    if (selector === ".screen") return SCREENS.map(name => this.elements[name]);
    return [];
  }
  querySelector(selector) {
    if (selector && selector.charAt(0) === "#") return this.getElementById(selector.slice(1));
    return null;
  }
}

function createEnvironment() {
  const timers = createFakeTimers();
  const elements = Object.create(null);
  for (const name of SCREENS) {
    elements[name] = new FakeElement("section", name);
    elements[name].className = name === "prologue" ? "screen active" : "screen";
  }
  const nav = new FakeElement("nav", "hbh-nav");
  nav.className = "";
  elements["hbh-nav"] = nav;
  const buttons = SCREENS.map(name => {
    const button = new FakeElement("button", "nav-" + name);
    button.dataset.go = name;
    elements["nav-" + name] = button;
    return button;
  });
  elements.__buttons = buttons;
  const assistantRoot = new FakeElement("div", "assistant");
  elements.assistant = assistantRoot;
  const doc = new FakeDocument(elements);
  const location = { hash: "" };
  const history = {
    replaceState(_state, _title, url) {
      if (typeof url === "string" && url.charAt(0) === "#") location.hash = url;
    }
  };
  const win = {
    document: doc,
    location: location,
    history: history,
    innerWidth: 1440,
    innerHeight: 900,
    listeners: Object.create(null),
    addEventListener(type, fn) {
      if (!this.listeners[type]) this.listeners[type] = [];
      this.listeners[type].push(fn);
    },
    removeEventListener(type, fn) {
      const list = this.listeners[type] || [];
      const index = list.indexOf(fn);
      if (index >= 0) list.splice(index, 1);
    },
    dispatch(type, event) {
      const evt = event || {};
      (this.listeners[type] || []).slice().forEach(fn => fn(evt));
      return evt;
    }
  };
  doc.defaultView = win;
  return { timers, elements, nav, buttons, assistantRoot, doc, location, history, win };
}

function createStoreFor(env) {
  return Store.createStore({
    window: env.win,
    document: env.doc,
    location: env.location,
    history: env.history,
    timers: env.timers,
    autoBind: false
  });
}

function createScreenStubs(log) {
  const calls = log || [];
  function record(name, data) {
    calls.push(Object.assign({ screen: name }, data || {}));
  }
  const prologue = {
    renderPrologue(options) {
      record("prologue.mount");
      const layouts = [];
      return {
        root: options.root,
        layouts: layouts,
        applyLayout(width) {
          layouts.push(width);
          record("prologue.layout", { width: width });
          return { width: width };
        },
        destroy() {}
      };
    }
  };

  const map = {
    mountMap(root, options) {
      record("map.mount", { year: options.year });
      const state = {
        year: Number(options.year) || 1865,
        playhead: 0,
        holdRemaining: options.holdRemaining == null ? 3000 : Number(options.holdRemaining),
        cityId: options.cityId == null ? null : options.cityId,
        paused: true,
        playing: false
      };
      const controller = {
        root: root,
        state: state,
        resized: [],
        isStubMap: true,
        pause() {
          state.playing = false;
          state.paused = true;
          record("map.pause");
          return controller;
        },
        resume() {
          state.paused = false;
          state.playing = true;
          record("map.resume");
          return controller;
        },
        togglePause() {
          return state.paused ? controller.resume() : controller.pause();
        },
        selectCity(city) {
          state.cityId = city;
          state.playing = false;
          state.paused = true;
          record("map.selectCity", { city: city });
          return controller;
        },
        clearCity() {
          state.cityId = null;
          record("map.clearCity");
          return controller;
        },
        seekToPlayhead(ms, seekOptions) {
          state.playhead = Number(ms) || 0;
          if (seekOptions && seekOptions.holdRemaining != null) {
            state.holdRemaining = Number(seekOptions.holdRemaining) || 0;
          }
          record("map.seekToPlayhead", { playhead: state.playhead });
          return controller;
        },
        seekToYear(year) {
          state.year = Number(year);
          record("map.seekToYear", { year: state.year });
          return controller;
        },
        tick(dt) {
          state.holdRemaining = Math.max(0, state.holdRemaining - dt);
          return state;
        },
        resize(width, height) {
          controller.resized.push({ width: width, height: height });
          record("map.resize", { width: width, height: height });
          return controller;
        },
        getSnapshot() {
          return {
            year: state.year,
            playhead: state.playhead,
            holdRemaining: state.holdRemaining,
            cityId: state.cityId,
            paused: state.paused,
            playing: state.playing
          };
        },
        stop() { state.playing = false; state.paused = true; }
      };
      return controller;
    }
  };

  const atlas = {
    mountAtlas(root, options) {
      record("atlas.mount");
      const outputs = options.atlas && options.atlas.outputs ? options.atlas.outputs : { works: [], places: [] };
      const workById = Object.create(null);
      (outputs.works || []).forEach(work => { workById[work.artwork_id] = work; });
      const places = (outputs.places || []).map(place => ({
        placeId: place.place_id || place.placeId,
        place_id: place.place_id || place.placeId,
        name: place.name
      }));
      const state = {
        visible: options.trailVisible !== false,
        modal: false,
        playing: false,
        openedWork: null,
        openedPlace: null
      };
      const controller = {
        root: root,
        state: state,
        model: {
          workById: workById,
          works: outputs.works || [],
          places: places,
          categories: []
        },
        replayCount: 0,
        resizeCount: 0,
        elements: {},
        replay() {
          controller.replayCount += 1;
          state.playing = state.visible;
          record("atlas.replay");
          return state;
        },
        pause() {
          state.playing = false;
          record("atlas.pause");
          return state;
        },
        play() {
          state.playing = state.visible && !state.modal;
          return state;
        },
        toggleTrail() {
          state.visible = !state.visible;
          record("atlas.toggleTrail", { visible: state.visible });
          return state.visible;
        },
        showTrail() {
          state.visible = true;
          return true;
        },
        hideTrail() {
          state.visible = false;
          return false;
        },
        openPlace(place) {
          state.modal = true;
          state.openedPlace = place && place.name;
          record("atlas.openPlace", { name: state.openedPlace });
          return { kind: "place", place: place };
        },
        openWork(work) {
          state.modal = true;
          state.openedWork = work && work.artwork_id;
          record("atlas.openWork", { id: state.openedWork });
          return { work: work };
        },
        openViewer(kind, payload) {
          state.modal = true;
          record("atlas.openViewer", { kind: kind });
          return payload;
        },
        closeModal() { state.modal = false; return state; },
        closeDetail() { state.modal = false; return state; },
        closeViewer() { state.modal = false; return state; },
        closeAll() { state.modal = false; state.openedWork = null; state.openedPlace = null; return state; },
        resize() {
          controller.resizeCount += 1;
          record("atlas.resize");
          return state;
        },
        destroy() {}
      };
      return controller;
    }
  };

  const river = {
    mountRiver(root, options) {
      record("river.mount");
      const initialState = options.state && options.state.river ? options.state.river : {};
      const state = {
        river: {
          view: initialState.view || "river",
          scope: initialState.scope || "all",
          cycle: initialState.cycle || null,
          circle: initialState.circle || initialState.cycle || null,
          personId: initialState.personId || null,
          deepRead: Boolean(initialState.deepRead)
        }
      };
      const controller = {
        root: root,
        state: state,
        resized: [],
        openPerson(id) {
          state.river.personId = id;
          state.river.deepRead = true;
          state.river.scope = "person";
          record("river.openPerson", { id: id });
          return controller;
        },
        selectPerson(id) {
          return controller.openPerson(id);
        },
        selectCircle(circle) {
          state.river.circle = circle;
          state.river.cycle = circle;
          state.river.scope = "circle";
          state.river.personId = null;
          state.river.deepRead = false;
          record("river.selectCircle", { circle: circle });
          return controller;
        },
        backToOverview() {
          state.river.personId = null;
          state.river.deepRead = false;
          state.river.circle = null;
          state.river.cycle = null;
          state.river.scope = "all";
          state.river.view = "river";
          record("river.backToOverview");
          return controller;
        },
        setView(view) {
          state.river.view = view === "life" ? "life" : "river";
          record("river.setView", { view: state.river.view });
          return controller;
        },
        resize(width, height) {
          controller.resized.push({ width: width, height: height });
          record("river.resize", { width: width, height: height });
          return controller;
        },
        destroy() {}
      };
      return controller;
    }
  };

  const brush = {
    mountBrush(root, options) {
      record("brush.mount");
      const initial = options.state && options.state.brush ? options.state.brush : {};
      const state = {
        brush: {
          passes: initial.passes == null ? 3 : Number(initial.passes),
          node: initial.node == null ? null : initial.node
        }
      };
      const controller = {
        root: root,
        state: state,
        events: { ink: {} },
        passCalls: [],
        reformCalls: [],
        updatePass(passes) {
          state.brush.passes = Number(passes);
          controller.passCalls.push(Number(passes));
          record("brush.updatePass", { passes: state.brush.passes });
          return state;
        },
        selectReform(node) {
          state.brush.node = node;
          controller.reformCalls.push(node);
          record("brush.selectReform", { node: node });
          return state;
        },
        destroy() {}
      };
      return controller;
    }
  };

  return { prologue, map, atlas, river, brush };
}

function createAssistantStub(log) {
  const calls = log || [];
  return {
    createAssistant(options) {
      calls.push({ screen: "assistant.mount" });
      return {
        mounted: true,
        close() {
          calls.push({ screen: "assistant.close" });
          if (options.store) options.store.dispatch({ type: "ASSISTANT_CLOSE" });
        },
        onResize() {
          calls.push({ screen: "assistant.resize" });
        },
        destroy() {}
      };
    },
    onMention: Assistant.onMention
  };
}

function mountTestApp(extra) {
  const env = createEnvironment();
  const store = createStoreFor(env);
  const log = [];
  const options = Object.assign({
    document: env.doc,
    window: env.win,
    location: env.location,
    history: env.history,
    timers: env.timers,
    store: store,
    data: REAL_DATA,
    journey: REAL_DATA.journey,
    river: REAL_DATA.river,
    atlas: REAL_DATA.atlas,
    overview: REAL_DATA.overview,
    brush: REAL_DATA.brush,
    persons: REAL_DATA.persons,
    fetch: () => Promise.reject(new Error("offline")),
    modules: Object.assign({
      store: Store,
      assistant: createAssistantStub(log)
    }, createScreenStubs(log))
  }, extra || {});
  const app = App.mountApp(options);
  return { app, env, store, log, options };
}

function activeScreens(env) {
  return SCREENS.filter(name => env.elements[name].classList.contains("active"));
}

test("mountApp mounts five screens lazily on one shared store with unique active layer and aliases", () => {
  const originalError = console.error;
  const errors = [];
  console.error = function () { errors.push(Array.prototype.slice.call(arguments).join(" ")); };
  try {
    const { app, env, store, log } = mountTestApp();
    assert.strictEqual(app.store, store, "all screens must share one store instance");
    assert.strictEqual(store.getState().screen, "prologue");
    assert.deepStrictEqual(activeScreens(env), ["prologue"]);
    assert.strictEqual(env.location.hash, "#prologue");
    assert.strictEqual(app.controllers.prologue.layouts.length >= 0, true);
    assert.strictEqual(log.filter(item => item.screen === "prologue.mount").length, 1);
    assert.strictEqual(log.filter(item => item.screen === "map.mount").length, 0);
    assert.strictEqual(log.filter(item => item.screen === "atlas.mount").length, 0);

    const state0 = app.getState();
    assert.strictEqual(state0.activeScreen, "prologue");
    assert.strictEqual(state0.selectedYear, 1865);
    assert.strictEqual(state0.selectedPlace, null);
    assert.strictEqual(state0.selectedPerson, null);
    assert.strictEqual(state0.selectedWork, null);
    assert.strictEqual(state0.mapPaused, false);
    assert.strictEqual(state0.journeyHidden, false);
    assert.strictEqual(App.validateAppState(state0), true);
    assert.deepStrictEqual(App.selectAppState(state0), {
      activeScreen: "prologue",
      selectedYear: 1865,
      selectedPlace: null,
      selectedPerson: null,
      selectedWork: null,
      mapPaused: false,
      journeyHidden: false
    });

    app.dispatch({ type: "MAP_SELECT_YEAR", year: 1937 });
    app.navigate("atlas");
    app.dispatch({ type: "ATLAS_SELECT_PLACE", placeId: "scenic:黄山" });
    app.dispatch({ type: "ATLAS_SELECT_WORK", workId: "artwork:黄宾虹:1897:韬庐图" });
    app.dispatch({ type: "ATLAS_TRAIL_VISIBLE", visible: false });
    app.navigate("river");
    app.dispatch({ type: "RIVER_SELECT_PERSON", personId: "傅雷" });
    app.navigate("brush");
    app.dispatch({ type: "BRUSH_PASSES", passes: 9 });
    app.dispatch({ type: "BRUSH_NODE", node: "qingcheng" });
    app.navigate("map");

    const shared = app.getState();
    assert.strictEqual(shared.screen, "map");
    assert.strictEqual(shared.activeScreen, "map");
    assert.strictEqual(shared.selectedYear, 1937);
    assert.strictEqual(shared.selectedPlace, "scenic:黄山");
    assert.strictEqual(shared.selectedWork, "artwork:黄宾虹:1897:韬庐图");
    assert.strictEqual(shared.selectedPerson, "傅雷");
    assert.strictEqual(shared.journeyHidden, true);
    assert.strictEqual(shared.brush.passes, 9);
    assert.deepStrictEqual(activeScreens(env), ["map"]);

    for (const name of SCREENS) {
      app.navigate(name);
      assert.deepStrictEqual(activeScreens(env), [name], "only " + name + " may be active");
      assert.strictEqual(env.location.hash, "#" + name);
      assert.strictEqual(app.getState().selectedYear, 1937, "navigation must not reset selectedYear");
      assert.strictEqual(app.getState().selectedPlace, "scenic:黄山");
      assert.strictEqual(app.getState().selectedPerson, "傅雷");
      assert.strictEqual(app.getState().selectedWork, "artwork:黄宾虹:1897:韬庐图");
      assert.strictEqual(app.getState().journeyHidden, true);
      assert.strictEqual(App.validateAppState(app.getState()), true);
    }

    for (const name of ["map", "atlas", "river", "brush"]) {
      assert.strictEqual(log.filter(item => item.screen === name + ".mount").length, 1,
        name + " must mount exactly once");
    }
    const duplicate = App.mountApp({ document: env.doc, window: env.win, store: store });
    assert.strictEqual(duplicate, app, "second mount must return the existing controller");
    assert.strictEqual(log.filter(item => item.screen === "map.mount").length, 1);
    assert.strictEqual(errors.length, 0, "mount and navigation must not log console errors");
  } finally {
    console.error = originalError;
  }
});

test("leaving map pauses and stores progress while returning resumes, and atlas replays trail on reentry", () => {
  const { app, env, store, log } = mountTestApp();
  app.navigate("map");
  assert.strictEqual(app.getState().screen, "map");
  assert.strictEqual(app.getState().map.playing, true);
  assert.strictEqual(app.getState().map.frameActive, true);
  assert.strictEqual(app.controllers.map.state.playing, true);
  assert.strictEqual(app.controllers.map.state.paused, false);

  store.dispatch({ type: "MAP_TICK", dt: 1000 });
  let state = app.getState();
  assert.strictEqual(state.map.holdRemaining, 2000);
  assert.strictEqual(state.map.playhead, 0);
  assert.strictEqual(app.controllers.map.state.holdRemaining, 2000);

  app.controllers.map.state.playhead = 1000;
  app.controllers.map.state.holdRemaining = 1000;
  app.navigate("atlas");
  state = app.getState();
  assert.strictEqual(state.screen, "atlas");
  assert.strictEqual(state.map.playing, false);
  assert.strictEqual(state.map.paused, true);
  assert.strictEqual(state.map.frameActive, false);
  assert.strictEqual(state.map.playhead, 1000, "map progress must survive leaving the screen");
  assert.strictEqual(state.map.holdRemaining, 1000);
  assert.strictEqual(app.controllers.map.state.paused, true);
  assert.strictEqual(app.controllers.map.state.playing, false);
  assert.strictEqual(app.controllers.map.state.playhead, 1000);
  assert.strictEqual(App.validateAppState(state), true);

  assert.strictEqual(app.controllers.atlas.replayCount, 1);
  assert.strictEqual(app.controllers.atlas.state.playing, true);
  app.navigate("river");
  assert.strictEqual(app.controllers.atlas.state.playing, false, "atlas must pause offscreen");
  app.navigate("atlas");
  assert.strictEqual(app.controllers.atlas.replayCount, 2, "reentering atlas must replay trail");
  assert.ok(store.getState().atlas.epoch >= 2);
  assert.strictEqual(App.validateAppState(store.getState()), true);

  app.dispatch({ type: "ATLAS_TRAIL_VISIBLE", visible: false });
  assert.strictEqual(app.getState().journeyHidden, true);
  assert.strictEqual(app.controllers.atlas.state.visible, false);
  app.navigate("brush");
  app.navigate("atlas");
  assert.strictEqual(app.getState().journeyHidden, true, "trail visibility persists across screens");
  assert.strictEqual(app.controllers.atlas.state.visible, false);

  app.navigate("map");
  state = app.getState();
  assert.strictEqual(state.map.playing, true, "returning map restores playing state");
  assert.strictEqual(state.map.paused, false);
  assert.strictEqual(state.map.frameActive, true);
  assert.strictEqual(state.map.playhead, 1000, "returning map keeps progress");
  assert.strictEqual(state.map.holdRemaining, 1000);
  assert.strictEqual(app.controllers.map.state.playhead, 1000);
  assert.strictEqual(app.controllers.map.state.playing, true);
  assert.ok(log.some(item => item.screen === "atlas.replay"));
  assert.strictEqual(App.validateAppState(state), true);
});

test("keyboard navigation, Space map toggle, Escape layers and wheel nav auto-hide all wire through app", () => {
  const { app, env, store, log } = mountTestApp();
  const timers = env.timers;

  assert.strictEqual(store.getState().nav.open, true);
  timers.tick(2199);
  assert.strictEqual(store.getState().nav.open, true);
  timers.tick(1);
  assert.strictEqual(store.getState().nav.open, false, "first nav reveal must auto-hide after 2.2s");

  env.win.dispatch("wheel", { deltaY: -1, clientY: 200 });
  assert.strictEqual(store.getState().nav.open, true, "wheel up reveals navigation");
  timers.tick(2200);
  assert.strictEqual(store.getState().nav.open, false, "wheel-revealed nav auto-hides when idle");

  env.win.dispatch("keydown", { key: "]", code: "BracketRight" });
  assert.strictEqual(store.getState().screen, "map");
  env.win.dispatch("keydown", { key: "[", code: "BracketLeft" });
  assert.strictEqual(store.getState().screen, "prologue");

  env.win.dispatch("keydown", { key: "[", target: { tagName: "INPUT" } });
  assert.strictEqual(store.getState().screen, "prologue", "[ in input must not switch screens");
  env.win.dispatch("keydown", { key: "[", isComposing: true });
  assert.strictEqual(store.getState().screen, "prologue", "[ during composition must not switch");

  env.win.dispatch("keydown", { key: "Tab", code: "Tab", altKey: true });
  assert.strictEqual(store.getState().screen, "map");
  env.win.dispatch("keydown", { key: "Tab", code: "Tab", altKey: true, shiftKey: true });
  assert.strictEqual(store.getState().screen, "prologue");

  app.navigate("map");
  assert.strictEqual(store.getState().map.playing, true);
  env.win.dispatch("keydown", { key: " ", code: "Space", target: { tagName: "DIV" } });
  assert.strictEqual(store.getState().map.paused, true);
  assert.strictEqual(app.controllers.map.state.paused, true);
  env.win.dispatch("keydown", { key: " ", code: "Space", target: { tagName: "DIV" } });
  assert.strictEqual(store.getState().map.paused, false);
  assert.strictEqual(app.controllers.map.state.paused, false);
  env.win.dispatch("keydown", { key: " ", code: "Space", target: { tagName: "INPUT" } });
  assert.strictEqual(store.getState().map.paused, false, "Space in input must not toggle map");

  const person = Assistant.onMention("人物", "傅雷", Object.assign({ store: store, mapController: app.controllers.map }, REAL_DATA));
  assert.strictEqual(person.ok, true);
  assert.strictEqual(store.getState().screen, "river");
  assert.strictEqual(store.getState().river.personId, "傅雷");
  env.win.dispatch("keydown", { key: "Escape", code: "Escape" });
  assert.strictEqual(store.getState().river.personId, null);
  assert.strictEqual(store.getState().river.scope, "all");
  assert.strictEqual(app.controllers.river.state.river.personId, null);

  app.navigate("atlas");
  app.controllers.atlas.state.modal = true;
  app.dispatch({ type: "ATLAS_MODAL", open: true });
  app.dispatch({ type: "ATLAS_SELECT_PLACE", placeId: "scenic:黄山" });
  env.win.dispatch("keydown", { key: "Escape", code: "Escape" });
  assert.strictEqual(store.getState().atlas.modal, false);
  assert.strictEqual(store.getState().atlas.placeId, null);
  assert.strictEqual(app.controllers.atlas.state.modal, false);

  store.dispatch({ type: "ASSISTANT_OPEN" });
  env.win.dispatch("keydown", { key: "Escape", code: "Escape" });
  assert.strictEqual(store.getState().assistant.open, false);
  assert.ok(log.some(item => item.screen === "assistant.close"));
  assert.strictEqual(App.validateAppState(store.getState()), true);
});

test("resize debounces and recomputes mounted screen geometry, nav viewport and assistant placement", () => {
  const { app, env, store, log } = mountTestApp();
  app.navigate("map");
  app.navigate("atlas");
  app.navigate("river");
  app.navigate("brush");

  const beforeMapResize = app.controllers.map.resized.length;
  const beforeAtlasResize = app.controllers.atlas.resizeCount;
  const beforeRiverResize = app.controllers.river.resized.length;
  const beforePrologueLayout = app.controllers.prologue.layouts.length;
  const beforeAssistantResize = log.filter(item => item.screen === "assistant.resize").length;
  const beforePassCalls = app.controllers.brush.passCalls.length;

  env.win.innerWidth = 1100;
  env.win.innerHeight = 800;
  env.win.dispatch("resize", {});
  env.win.dispatch("resize", {});
  env.timers.tick(119);
  assert.strictEqual(app.controllers.map.resized.length, beforeMapResize, "resize must be debounced");
  assert.strictEqual(store.getState().viewport.width, 1440);

  env.timers.tick(1);
  assert.strictEqual(app.controllers.map.resized.length, beforeMapResize + 1);
  assert.deepStrictEqual(app.controllers.map.resized[beforeMapResize], { width: 1100, height: 800 });
  assert.strictEqual(app.controllers.atlas.resizeCount, beforeAtlasResize + 1);
  assert.strictEqual(app.controllers.river.resized.length, beforeRiverResize + 1);
  assert.deepStrictEqual(app.controllers.river.resized[beforeRiverResize], { width: 1100, height: 800 });
  assert.strictEqual(app.controllers.prologue.layouts.length, beforePrologueLayout + 1);
  assert.strictEqual(app.controllers.prologue.layouts[app.controllers.prologue.layouts.length - 1], 1100);
  assert.strictEqual(log.filter(item => item.screen === "assistant.resize").length,
    beforeAssistantResize + 1, "assistant dialog placement must recompute on resize");
  assert.strictEqual(app.controllers.brush.passCalls.length, beforePassCalls + 1);
  assert.strictEqual(store.getState().viewport.width, 1100);
  assert.strictEqual(store.getState().viewport.height, 800);
  assert.strictEqual(App.validateAppState(store.getState()), true);
});

test("HBH.onMention navigates entity keys, preserves map progress and opens matching archive or modal", () => {
  const { app, env, store } = mountTestApp();
  assert.strictEqual(typeof globalThis.HBH.onMention, "function");

  app.navigate("map");
  store.dispatch({ type: "MAP_TICK", dt: 1000 });
  assert.strictEqual(store.getState().map.holdRemaining, 2000);
  assert.strictEqual(app.controllers.map.state.holdRemaining, 2000);
  const epochBefore = store.getState().map.epoch;

  const city = globalThis.HBH.onMention("地名", "上海");
  assert.strictEqual(city.ok, true);
  assert.strictEqual(store.getState().screen, "map");
  assert.strictEqual(store.getState().map.cityId, "上海");
  assert.strictEqual(store.getState().map.paused, true);
  assert.strictEqual(store.getState().map.playing, false);
  assert.strictEqual(store.getState().map.holdRemaining, 2000, "city direct lookup must not consume intro hold");
  assert.strictEqual(store.getState().map.playhead, 0);
  assert.ok(store.getState().map.epoch > epochBefore);
  assert.strictEqual(app.controllers.map.state.cityId, "上海");
  assert.strictEqual(app.controllers.map.state.paused, true);
  assert.strictEqual(app.controllers.map.state.holdRemaining, 2000);
  assert.strictEqual(App.validateAppState(store.getState()), true);

  const resumed = Assistant.continueMap({ store: store });
  assert.strictEqual(resumed.ok, true);
  assert.strictEqual(store.getState().map.cityId, null);
  assert.strictEqual(store.getState().map.playing, true);
  assert.strictEqual(store.getState().map.paused, false);
  assert.strictEqual(store.getState().map.playhead, 0);
  assert.strictEqual(app.controllers.map.state.cityId, null);
  assert.strictEqual(app.controllers.map.state.playing, true);
  store.dispatch({ type: "MAP_TICK", dt: 2000 });
  store.dispatch({ type: "MAP_TICK", dt: 500 });
  assert.strictEqual(store.getState().map.playhead, 500);

  const aliasCity = globalThis.HBH.onMention("地名", "北平");
  assert.strictEqual(aliasCity.ok, true);
  assert.strictEqual(store.getState().map.cityId, "北京");
  assert.strictEqual(app.controllers.map.state.playhead, 500, "alias city lookup keeps progress");
  const nonCity = globalThis.HBH.onMention("地名", "金华山");
  assert.strictEqual(nonCity.ok, false);
  assert.ok(/非29城/.test(nonCity.reason));

  const person = globalThis.HBH.onMention("人物", "傅雷");
  assert.strictEqual(person.ok, true);
  assert.strictEqual(store.getState().screen, "river");
  assert.strictEqual(store.getState().river.personId, "傅雷");
  assert.strictEqual(store.getState().river.deepRead, true);
  assert.strictEqual(app.controllers.river.state.river.personId, "傅雷");
  assert.strictEqual(app.controllers.river.state.river.deepRead, true);

  const noArchive = globalThis.HBH.onMention("人物", "王伯敏");
  assert.strictEqual(noArchive.ok, false);
  assert.ok(/无核验交往档案/.test(noArchive.reason));

  const artwork = (REAL_DATA.atlas.outputs.works || []).find(item => item.title === "韬庐图");
  assert.ok(artwork);
  const workResult = globalThis.HBH.onMention("作品", "韬庐图");
  assert.strictEqual(workResult.ok, true);
  assert.strictEqual(store.getState().screen, "atlas");
  assert.strictEqual(store.getState().atlas.workId, artwork.artwork_id);
  assert.strictEqual(store.getState().atlas.modal, true);
  assert.strictEqual(app.controllers.atlas.state.openedWork, artwork.artwork_id);
  assert.strictEqual(app.controllers.atlas.state.modal, true);

  const location = (REAL_DATA.atlas.outputs.places || []).find(item => item.name === "黄山");
  assert.ok(location);
  const placeResult = globalThis.HBH.onMention("地点", "黄山");
  assert.strictEqual(placeResult.ok, true);
  assert.strictEqual(store.getState().screen, "atlas");
  assert.strictEqual(store.getState().atlas.placeId, location.place_id);
  assert.strictEqual(store.getState().atlas.modal, true);
  assert.strictEqual(app.controllers.atlas.state.openedPlace, "黄山");
  assert.strictEqual(App.validateAppState(store.getState()), true);

  const missing = globalThis.HBH.onMention("未知", "上海");
  assert.strictEqual(missing.ok, false);
  assert.strictEqual(env.win.innerWidth, 1440);
});

test("independent validator rejects mutated app state that violates unique active and offscreen frame invariants", () => {
  const { app, store } = mountTestApp();
  app.navigate("map");
  const output = app.getState();
  assert.strictEqual(App.validateAppState(output), true);

  const tamperedScreen = Store.cloneState(output);
  App.decorateState(tamperedScreen);
  tamperedScreen.screen = "atlas";
  tamperedScreen.map.frameActive = false;
  tamperedScreen.map.playing = true;
  assert.throws(
    () => App.validateAppState(tamperedScreen),
    error => error && error.name === "AssertionError" &&
      /offscreen map must not keep playing/.test(error.message)
  );

  const tamperedFrame = Store.cloneState(output);
  App.decorateState(tamperedFrame);
  tamperedFrame.screen = "atlas";
  tamperedFrame.map.frameActive = true;
  tamperedFrame.map.playing = false;
  tamperedFrame.map.paused = true;
  assert.throws(
    () => App.validateAppState(tamperedFrame),
    error => error && error.code === "ERR_ASSERTION" &&
      /offscreen map must not keep an active animation frame/.test(error.message)
  );

  const tamperedAlias = Store.cloneState(output);
  App.decorateState(tamperedAlias);
  Object.defineProperty(tamperedAlias, "activeScreen", {
    value: "river",
    enumerable: false,
    configurable: true
  });
  assert.throws(
    () => App.validateAppState(tamperedAlias),
    error => error && error.name === "AssertionError" &&
      /activeScreen alias must match/.test(error.message)
  );

  const tamperedJourney = Store.cloneState(output);
  App.decorateState(tamperedJourney);
  Object.defineProperty(tamperedJourney, "journeyHidden", {
    value: true,
    enumerable: false,
    configurable: true
  });
  assert.throws(
    () => App.validateAppState(tamperedJourney),
    error => error && error.code === "ERR_ASSERTION" &&
      /journeyHidden alias must mirror/.test(error.message)
  );

  assert.strictEqual(store.getState().screen, "map");
  assert.strictEqual(App.validateAppState(store.getState()), true);
});
