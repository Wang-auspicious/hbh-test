"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const MapScreen = require("../web/screens/map.js");

const ROOT = path.join(__dirname, "..");

function loadGenerated(file, key) {
  const full = path.join(ROOT, "web", "data", file);
  const context = {};
  vm.runInNewContext(fs.readFileSync(full, "utf8"), context, { filename: full });
  return context[key];
}

const JOURNEY = JSON.parse(fs.readFileSync(path.join(ROOT, "data", "life_journey.json"), "utf8"));
const RIVER = loadGenerated("hbh_river_data.js", "HBH_RIVER");
const OVERVIEW = loadGenerated("hbh_overview_data.js", "HBH_OVERVIEW");

function sourceOptions() {
  return { river: RIVER, overview: OVERVIEW };
}

function isAssertionError(error, pattern) {
  if (!error) return false;
  const matchedType = error.name === "AssertionError" || error.code === "ERR_ASSERTION";
  if (!matchedType) return false;
  return pattern ? pattern.test(String(error.message || "")) : true;
}

class FakeClassList {
  constructor(owner) {
    this.owner = owner;
  }
  _names() {
    return this.owner._className.split(/\s+/).filter(Boolean);
  }
  add(name) {
    const names = this._names();
    if (names.indexOf(name) < 0) names.push(name);
    this.owner._className = names.join(" ");
  }
  remove(name) {
    this.owner._className = this._names().filter(item => item !== name).join(" ");
  }
  contains(name) {
    return this._names().indexOf(name) >= 0;
  }
  toggle(name, force) {
    const has = this.contains(name);
    const next = force === undefined ? !has : Boolean(force);
    if (next) this.add(name);
    else this.remove(name);
    return next;
  }
}

class FakeStyle {
  constructor() {
    this.cssText = "";
  }
  setProperty(name, value) {
    this[name] = String(value);
  }
  getPropertyValue(name) {
    return this[name] == null ? "" : String(this[name]);
  }
}

function matchSimple(element, selector) {
  const text = String(selector || "").trim();
  if (!text) return false;
  if (text.charAt(0) === "#") return element.id === text.slice(1);
  if (text.charAt(0) === ".") return element.classList.contains(text.slice(1));
  const attr = text.match(/^\[([^=\]]+)(?:=['"]?([^'"\]]+)['"]?)?\]$/);
  if (attr) {
    const name = attr[1];
    const expected = attr[2];
    if (name.indexOf("data-") === 0 && element.dataset) {
      const key = name.slice(5).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
      if (!Object.prototype.hasOwnProperty.call(element.dataset, key)) return false;
      return expected == null ? true : String(element.dataset[key]) === expected;
    }
    const value = element.getAttribute(name);
    return expected == null ? value != null : String(value) === expected;
  }
  return element.tagName === text.toUpperCase();
}

class FakeElement {
  constructor(tagName, ownerDocument) {
    this.tagName = String(tagName || "div").toUpperCase();
    this.ownerDocument = ownerDocument || null;
    this.parentNode = null;
    this._className = "";
    this.id = "";
    this.dataset = Object.create(null);
    this.attributes = Object.create(null);
    this.style = new FakeStyle();
    this.classList = new FakeClassList(this);
    this.children = [];
    this.listeners = Object.create(null);
    this.textContent = "";
    this.rect = null;
    this.scrollTop = 0;
    this.scrollHeight = 0;
    this.clientHeight = 240;
    this._innerHTML = "";
    this._textContent = "";
    this.ownerSVGElement = null;
  }
  get textContent() {
    if (this._textContent) return this._textContent;
    return this.children.map(child => child.textContent).join("");
  }
  set textContent(value) {
    this._textContent = String(value == null ? "" : value);
  }
  get className() {
    return this._className;
  }
  set className(value) {
    this._className = String(value == null ? "" : value);
  }
  get innerHTML() {
    return this._innerHTML;
  }
  set innerHTML(value) {
    this._innerHTML = String(value == null ? "" : value);
    this.children.length = 0;
  }
  get firstChild() {
    return this.children[0] || null;
  }
  setAttribute(name, value) {
    const text = String(value);
    this.attributes[name] = text;
    if (name === "class") this.className = text;
    if (name === "id") this.id = text;
    if (name.indexOf("data-") === 0) {
      const key = name.slice(5).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
      this.dataset[key] = text;
    }
  }
  getAttribute(name) {
    if (name === "class") return this.className || null;
    if (name === "id") return this.id || null;
    return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null;
  }
  appendChild(child) {
    if (!child) return child;
    if (child.parentNode && child.parentNode !== this) child.parentNode.removeChild(child);
    child.parentNode = this;
    const inheritedSvg = this.ownerSVGElement || (this.tagName === "SVG" ? this : null);
    if (inheritedSvg) child.ownerSVGElement = inheritedSvg;
    this.children.push(child);
    return child;
  }
  removeChild(child) {
    const index = this.children.indexOf(child);
    if (index >= 0) this.children.splice(index, 1);
    if (child) child.parentNode = null;
    return child;
  }
  replaceChildren() {
    this.children.forEach(child => { child.parentNode = null; });
    this.children.length = 0;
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
    const evt = event || {};
    if (!evt.target) evt.target = this;
    evt.currentTarget = this;
    evt.stopPropagation = evt.stopPropagation || function () { evt._stopped = true; };
    evt.preventDefault = evt.preventDefault || function () { evt.defaultPrevented = true; };
    (this.listeners[type] || []).slice().forEach(fn => fn(evt));
    if (!evt._stopped && this.parentNode && this.parentNode.dispatch) {
      this.parentNode.dispatch(type, evt);
    }
    return evt;
  }
  matches(selector) {
    return matchSimple(this, selector);
  }
  querySelectorAll(selector) {
    const parts = String(selector || "").trim().split(/\s+/);
    const last = parts[parts.length - 1];
    const results = [];
    const walk = node => {
      node.children.forEach(child => {
        if (matchSimple(child, last)) results.push(child);
        walk(child);
      });
    };
    walk(this);
    return results;
  }
  querySelector(selector) {
    const parts = String(selector || "").trim().split(/\s+/);
    if (parts.length > 1) {
      const descendants = this.querySelectorAll(selector);
      return descendants[0] || null;
    }
    const stack = this.children.slice();
    while (stack.length) {
      const node = stack.shift();
      if (node.matches(selector)) return node;
      stack.unshift.apply(stack, node.children);
    }
    return null;
  }
  getBoundingClientRect() {
    if (this.rect) return Object.assign({}, this.rect);
    return {
      left: 0,
      top: 0,
      width: this.clientWidth || 0,
      height: this.clientHeight || 0
    };
  }
  scrollBy(options) {
    const delta = typeof options === "number" ? options : Number(options && options.top) || 0;
    this.scrollTop = Math.max(0, this.scrollTop + delta);
  }
  focus() {}
}

class FakeDocument {
  constructor() {
    this.head = new FakeElement("head", this);
    this.body = new FakeElement("body", this);
    this.defaultView = null;
  }
  createElement(tag) {
    return new FakeElement(tag, this);
  }
  createElementNS(_ns, tag) {
    return new FakeElement(tag, this);
  }
  getElementById(id) {
    const hit = this.body.querySelector("#" + id);
    if (hit) return hit;
    return this.head.querySelector("#" + id);
  }
  querySelector(selector) {
    return this.body.querySelector(selector);
  }
  querySelectorAll(selector) {
    return this.body.querySelectorAll(selector);
  }
}

class FakeWindow {
  constructor(document) {
    this.document = document;
    this.innerWidth = 1440;
    this.innerHeight = 900;
    this.listeners = Object.create(null);
    this.timers = [];
  }
  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }
  removeEventListener() {}
  setTimeout(fn, ms) {
    const id = this.timers.length + 1;
    this.timers.push({ id, fn, ms, cleared: false });
    return id;
  }
  clearTimeout(id) {
    const timer = this.timers.find(item => item.id === id);
    if (timer) timer.cleared = true;
  }
}

function createEnvironment(width, height) {
  const doc = new FakeDocument();
  const win = new FakeWindow(doc);
  win.innerWidth = width || 1440;
  win.innerHeight = height || 900;
  doc.defaultView = win;
  const root = doc.createElement("section");
  root.id = "map";
  doc.body.appendChild(root);
  return { doc, win, root };
}

function mountFixture(options) {
  const env = createEnvironment(options && options.width, options && options.height);
  const controller = MapScreen.mountMap(env.root, Object.assign({
    document: env.doc,
    window: env.win,
    journey: JOURNEY,
    autoplay: false,
    paused: true
  }, sourceOptions(), options || {}));
  return { env, controller };
}

function setLeaderNoteRects(controller) {
  const notesBox = controller.shell.notesBox;
  controller.shell.sideHead.getBoundingClientRect = () => ({ left: 1100, top: 0, width: 340, height: 130 });
  notesBox.children.forEach((element, index) => {
    const top = 180 + index * 76;
    element.rect = { left: 1100, top, width: 340, height: 76 };
    const tag = element.querySelector(".tag");
    if (tag) tag.rect = { left: 1100, top: top + 24, width: 28, height: 28 };
  });
}

function independentValidateSnapshot(snapshot) {
  assert.ok(snapshot && typeof snapshot === "object", "snapshot must be an object");
  assert.ok(Number.isInteger(snapshot.year) && snapshot.year >= 1865 && snapshot.year <= 1955,
    "year must stay within 1865..1955");
  assert.ok(snapshot.view && Number.isFinite(snapshot.view.zoom), "view zoom must be finite");
  assert.ok(snapshot.view.zoom >= 0.72 - 1e-9 && snapshot.view.zoom <= 2.45 + 1e-9,
    "paused zoom must stay within 0.72..2.45");
  assert.equal(snapshot.cities.cities.length, 29, "city nodes must be 29");
  assert.equal(new Set(snapshot.cities.cities.map(city => city.name)).size, 29,
    "city labels must be deduplicated");
  assert.equal(snapshot.cities.cities.filter(city => city.important).length, 12,
    "important cities must be 12");
  assert.equal(snapshot.routes.migration.length, 4, "migration routes must be 4 segments");
  assert.ok(snapshot.visibleNotes.length <= 5, "visible notes must be at most 5");
  if (snapshot.cityMode) {
    assert.equal(snapshot.visibleNotes.length, 0, "city mode must clear annual notes");
    assert.equal(snapshot.leaders.length, 0, "city mode must clear annual leaders");
  }
}

test("1892 ancient map, full-bleed shell, title, city nodes, routes and notes remain coupled", () => {
  const frame = MapScreen.buildMapFrame(JOURNEY, Object.assign({
    year: 1892,
    yearFrac: 1,
    viewport: { width: 1440, height: 900 }
  }, sourceOptions()));
  assert.doesNotThrow(() => MapScreen.validateMapResult(frame, { journey: JOURNEY }));
  assert.equal(frame.year, 1892);
  assert.equal(frame.residence, "歙县");
  assert.equal(frame.mapW, 1100);
  assert.equal(frame.mapH, 808);
  assert.equal(frame.title.mapYear, 1892);
  assert.equal(frame.title.mapTitle, "清光绪十八年古今地舆全图");
  assert.equal(frame.title.image, "../assets/maps/china_1892_liumingjie_2560.jpg");
  assert.equal(frame.cities.cities.length, 29);
  assert.equal(frame.cities.cities.filter(city => city.important).length, 12);
  assert.equal(frame.routes.migration.length, 4);
  assert.ok(frame.notes.length > 0 && frame.notes.length <= 5);
  assert.equal(frame.visibleNotes.length, frame.notes.length);

  const { env, controller } = mountFixture({ width: 1440, height: 900 });
  const world = env.doc.getElementById("world");
  const image = env.doc.getElementById("map-base");
  const title = env.doc.getElementById("map-title");
  assert.equal(world.style.width, "2400px");
  assert.equal(world.style.height, "1400px");
  assert.equal(image.src, "../assets/maps/china_1892_liumingjie_2560.jpg");
  assert.equal(image.dataset.year, "1892");
  assert.equal(image.style.opacity, "0.34");
  assert.equal(image.style.filter, "sepia(.52) saturate(.58) contrast(.72) brightness(.92)");
  assert.equal(image.style.mixBlendMode, "multiply");
  assert.equal(title.dataset.mapYear, "1892");
  assert.equal(title.getAttribute("data-map-title"), "清光绪十八年古今地舆全图");
  assert.ok(title.textContent.includes("黄宾虹"));
  assert.ok(title.textContent.includes("生命舆图"));
  assert.ok(title.textContent.includes("1865—1955"));
  const seal = title.querySelector(".map-seal");
  assert.equal(seal.textContent, "虹");
  const css = env.doc.getElementById("hbh-map-style").textContent;
  assert.ok(css.includes(".map-title{position:absolute;left:58px;top:42px;width:265px;z-index:10;pointer-events:none;background:transparent;border:0;box-shadow:none"));
  assert.ok(css.includes(".map-side{position:absolute;right:0;top:0;bottom:92px;width:340px;z-index:25"));
  assert.ok(css.includes(".map-timeline{position:absolute;left:0;right:0;bottom:0;height:92px;z-index:24"));
  assert.ok(css.includes(".map-lines{position:absolute;left:0;top:0;width:100%;height:100%;z-index:29"));
  assert.equal(env.doc.getElementById("screenLines").style.zIndex, "29");
  assert.equal(env.doc.getElementById("cities").children.length, 29);
  assert.equal(env.doc.getElementById("routes").children.length > 0, true);

  controller.seek(1892);
  const snap = controller.getSnapshot();
  assert.equal(snap.year, 1892);
  assert.equal(snap.residence, "歙县");
  assert.equal(snap.cities.labels.length, 29);
  assert.equal(new Set(snap.cities.labels).size, 29);
  assert.equal(env.doc.getElementById("map-year").textContent, "1892");
  assert.ok(env.doc.getElementById("map-residence").textContent.includes("定居 歙县"));
  assert.equal(env.doc.getElementById("map-side-title").textContent.includes("1892"), true);
  assert.ok(env.doc.getElementById("map-notes").children.length > 0);
  assert.doesNotThrow(() => MapScreen.validateMapResult(controller.state.frame, {
    journey: JOURNEY,
    leaders: snap.leaders
  }));
  controller.stop();
});

test("AC-17 four years seek synchronized residence, camera, routes, notes and leaders", () => {
  const expected = [
    { year: 1907, residence: "上海", display: "上海" },
    { year: 1937, residence: "北京", display: "北平" },
    { year: 1948, residence: "杭州", display: "杭州" },
    { year: 1955, residence: "杭州", display: "杭州" }
  ];
  const { env, controller } = mountFixture({ width: 1440, height: 900 });
  for (const row of expected) {
    controller.seek(row.year);
    const snap = controller.getSnapshot();
    assert.equal(snap.year, row.year);
    assert.equal(snap.residence, row.residence);
    assert.equal(snap.displayResidence, row.display);
    assert.equal(env.doc.getElementById("map-year").textContent, String(row.year));
    assert.ok(env.doc.getElementById("map-residence").textContent.includes("定居 " + row.display));
    assert.equal(snap.routes.year, row.year);
    assert.equal(snap.routes.residence, row.residence);
    assert.equal(snap.notes.every(note => Number(note.year) === row.year), true);
    assert.equal(snap.visibleNotes.length, snap.notes.length);
    assert.equal(snap.cities.currentCity, row.residence);
    assert.ok(snap.camera.zoom >= 0.72 && snap.camera.zoom <= 2.45);
    independentValidateSnapshot(snap);
    assert.doesNotThrow(() => MapScreen.validateMapResult(controller.state.frame, {
      journey: JOURNEY,
      leaders: snap.leaders
    }));
  }
  controller.stop();
});

test("introduction holds 1865 for 3000ms then advances through weighted scenes; timeline maps linearly", () => {
  const { env, controller } = mountFixture({ width: 1440, height: 900, paused: false, autoplay: true });
  assert.equal(controller.getSnapshot().year, 1865);
  assert.equal(controller.getSnapshot().holdRemaining, 3000);
  controller.tick(2999);
  assert.equal(controller.getSnapshot().year, 1865);
  assert.equal(controller.getSnapshot().holdRemaining, 1);
  assert.equal(controller.getSnapshot().playhead, 0);
  controller.tick(1);
  assert.equal(controller.getSnapshot().holdRemaining, 0);
  assert.equal(controller.getSnapshot().playhead, 0);
  const first = controller.getSnapshot();
  assert.equal(first.year, 1865);
  const firstScene = controller.scenes[1865 - 1865];
  controller.tick(firstScene.dur + 1);
  assert.equal(controller.getSnapshot().year, 1866);
  assert.equal(controller.getSnapshot().playhead > firstScene.dur, true);

  const zero = MapScreen.timelineYearAt(0);
  assert.deepEqual([zero.year, zero.yearFrac], [1865, 0]);
  const last = MapScreen.timelineYearAt(1);
  assert.deepEqual([last.year, last.yearFrac], [1955, 1]);
  const mid = MapScreen.timelineYearAt((1907 - 1865) / (1955 - 1865));
  assert.equal(mid.year, 1907);
  assert.ok(Math.abs(mid.yearFrac) < 1e-9);
  controller.pause();
  controller.seekTimelineFraction((1948 - 1865) / (1955 - 1865));
  assert.equal(controller.getSnapshot().residence, "杭州");
  assert.equal(controller.getSnapshot().paused, true);
  assert.ok(env.doc.getElementById("timeline-progress-fill").style.width.endsWith("%"));
  controller.stop();
});

test("selectCity pauses and shows deduplicated ascending full history with cleared leaders and list isolation", () => {
  const { env, controller } = mountFixture({ width: 1440, height: 900 });
  controller.seek(1937);
  const before = controller.getSnapshot();
  assert.equal(before.paused, true);

  controller.selectCity("上海");
  const snap = controller.getSnapshot();
  assert.equal(snap.paused, true);
  assert.equal(snap.playing, false);
  assert.equal(snap.cityId, "上海");
  assert.equal(snap.cityMode, true);
  assert.equal(env.doc.getElementById("map-side-title").textContent, "上海｜全部事件");
  assert.equal(snap.visibleNotes.length, 0);
  assert.equal(snap.leaders.length, 0);
  assert.equal(env.doc.getElementById("screenLines").children.length, 0);
  assert.ok(snap.cityHistory.length > 1);
  for (let index = 1; index < snap.cityHistory.length; index += 1) {
    assert.ok(snap.cityHistory[index].year >= snap.cityHistory[index - 1].year,
      "city history must be sorted ascending by year");
  }
  const keys = snap.cityHistory.map(note => `${note.year}|${note.tag}|${note.body}`);
  assert.equal(new Set(keys).size, keys.length, "city history must not duplicate entries");
  const cityRows = env.doc.getElementById("map-notes").children;
  assert.equal(cityRows.length, snap.cityHistory.length);
  assert.equal(cityRows.every(row => row.className.includes("city-note")), true);
  const activeCities = snap.cities.cities.filter(city => city.active);
  assert.equal(activeCities.length, 1);
  assert.equal(activeCities[0].name, "上海");
  assert.equal(activeCities[0].ring.pulse, true);

  controller.selectCity("黄山");
  const huangshan = controller.getSnapshot();
  assert.equal(env.doc.getElementById("map-side-title").textContent, "黄山｜全部事件");
  assert.ok(huangshan.cityHistory.length > 0);
  assert.ok(huangshan.cityHistory.every(note => note.city === "黄山"));

  controller.selectCity("上海");
  const notesBox = env.doc.getElementById("map-notes");
  const zoomBefore = controller.getSnapshot().view.zoom;
  const wheelEvent = notesBox.dispatch("wheel", { deltaY: -240, clientX: 1200, clientY: 400 });
  assert.equal(wheelEvent._stopped, true, "notes wheel must not propagate to map zoom");
  assert.equal(controller.getSnapshot().view.zoom, zoomBefore);
  notesBox.scrollTop = 0;
  notesBox.dispatch("keydown", { key: "ArrowDown" });
  assert.equal(notesBox.scrollTop, 76);
  notesBox.dispatch("keydown", { key: "PageDown" });
  assert.ok(notesBox.scrollTop > 76);
  notesBox.dispatch("keydown", { key: "ArrowUp" });
  assert.ok(notesBox.scrollTop < 316);

  const cityRow = notesBox.children[0];
  cityRow.dispatch("click");
  assert.equal(env.doc.getElementById("map-detail").classList.contains("open"), true);
  assert.ok(env.doc.getElementById("detail-title").textContent.length > 0);

  controller.seek(1948);
  const resumed = controller.getSnapshot();
  assert.equal(resumed.cityMode, false);
  assert.equal(resumed.year, 1948);
  assert.equal(resumed.residence, "杭州");
  assert.ok(resumed.visibleNotes.length > 0);
  controller.stop();
});

test("pause wheel zoom clamps 0.72..2.45 around cursor and pan clamps 90px while redrawing leaders", () => {
  const { env, controller } = mountFixture({ width: 1440, height: 900 });
  controller.seek(1928);
  assert.equal(controller.getSnapshot().paused, true);
  setLeaderNoteRects(controller);
  controller.redrawLeaders();
  const initial = controller.getSnapshot();
  assert.ok(initial.leaders.length > 0);
  assert.doesNotThrow(() => MapScreen.validateMapResult(controller.state.frame, {
    journey: JOURNEY,
    leaders: initial.leaders
  }));

  const cursor = { x: 640, y: 420 };
  const viewBefore = Object.assign({}, initial.view);
  const worldBefore = (cursor.x - viewBefore.tx) / viewBefore.scale;
  const worldBeforeY = (cursor.y - viewBefore.ty) / viewBefore.scale;
  controller.zoomAt(cursor.x, cursor.y, 99);
  const maxed = controller.getSnapshot();
  assert.equal(maxed.view.zoom, 2.45);
  assert.ok(Math.abs((cursor.x - maxed.view.tx) / maxed.view.scale - worldBefore) < 1e-9);
  assert.ok(Math.abs((cursor.y - maxed.view.ty) / maxed.view.scale - worldBeforeY) < 1e-9);
  assert.ok(env.doc.getElementById("world").style.transform.includes("scale(" + maxed.view.scale + ")"));
  assert.ok(maxed.leaders.length > 0);
  const firstMax = maxed.leaders[0];
  const cityPoint = MapScreen.cityScreenPoint(firstMax.city, maxed.view, JOURNEY);
  assert.ok(Math.abs(firstMax.sx - cityPoint.x) < 1e-9);
  assert.ok(Math.abs(firstMax.sy - cityPoint.y) < 1e-9);
  assert.notEqual(maxed.leaders[0].sx, initial.leaders[0].sx);

  controller.zoomAt(cursor.x, cursor.y, 0.01);
  const mined = controller.getSnapshot();
  assert.equal(mined.view.zoom, 0.72);
  assert.ok(mined.leaders.length > 0);

  controller.panBy(500, -500);
  const panned = controller.getSnapshot();
  const expectedTx = controller.state.frame.baseView.tx + 90;
  const expectedTy = controller.state.frame.baseView.ty - 90;
  assert.ok(Math.abs(panned.view.tx - expectedTx) < 1e-9);
  assert.ok(Math.abs(panned.view.ty - expectedTy) < 1e-9);
  assert.ok(panned.leaders.length > 0);
  const cityAfter = MapScreen.cityScreenPoint(panned.leaders[0].city, panned.view, JOURNEY);
  assert.ok(Math.abs(panned.leaders[0].sx - cityAfter.x) < 1e-9);
  assert.ok(Math.abs(panned.leaders[0].sy - cityAfter.y) < 1e-9);
  assert.doesNotThrow(() => MapScreen.validateMapResult(controller.state.frame, {
    journey: JOURNEY,
    leaders: panned.leaders
  }));

  const wheel = env.doc.getElementById("world").dispatch("wheel", { deltaY: -120, clientX: 500, clientY: 300 });
  assert.equal(wheel.defaultPrevented, true);
  assert.ok(controller.getSnapshot().view.zoom >= 0.72 && controller.getSnapshot().view.zoom <= 2.45);
  controller.stop();
});

test("negative: mutating zoom outside 0.72..2.45 or dropping city labels is caught by independent validator", () => {
  const frame = MapScreen.buildMapFrame(JOURNEY, Object.assign({
    year: 1948,
    yearFrac: 1,
    viewport: { width: 1440, height: 900 }
  }, sourceOptions()));
  const validSnapshot = {
    year: frame.year,
    view: Object.assign({}, frame.view),
    cities: frame.cities,
    routes: frame.routes,
    visibleNotes: frame.visibleNotes,
    cityMode: frame.cityMode,
    leaders: []
  };
  assert.doesNotThrow(() => independentValidateSnapshot(validSnapshot));

  const badZoom = Object.assign({}, validSnapshot, {
    view: Object.assign({}, frame.view, { zoom: 2.7 })
  });
  assert.throws(
    () => independentValidateSnapshot(badZoom),
    error => isAssertionError(error, /0\.72\.\.2\.45|zoom/)
  );

  const badCities = JSON.parse(JSON.stringify(frame.cities));
  badCities.cities[0].name = badCities.cities[1].name;
  const badSnapshot = Object.assign({}, validSnapshot, { cities: badCities });
  assert.throws(
    () => independentValidateSnapshot(badSnapshot),
    error => isAssertionError(error, /29|deduplicated/)
  );

  const badFrame = JSON.parse(JSON.stringify({
    year: frame.year,
    residence: frame.residence,
    cities: frame.cities,
    routes: frame.routes,
    notes: frame.notes,
    visibleNotes: frame.visibleNotes,
    visibleCount: frame.visibleCount,
    cityMode: frame.cityMode,
    camera: frame.camera,
    view: Object.assign({}, frame.view, { zoom: 3.0 }),
    viewport: frame.viewport,
    mapW: frame.mapW,
    mapH: frame.mapH
  }));
  assert.throws(
    () => MapScreen.validateMapResult(badFrame, { journey: JOURNEY }),
    error => isAssertionError(error, /0\.72, 2\.45|zoom/)
  );
});

test("browser regression: cities and routes layers are created in SVG namespace under map-svg", () => {
  const SVG_NS = "http://www.w3.org/2000/svg";
  const HTML_NS = "http://www.w3.org/1999/xhtml";
  const env = createEnvironment(1440, 900);
  env.doc.createElement = function (tag) {
    const el = FakeDocument.prototype.createElement.call(this, tag);
    el.namespaceURI = HTML_NS;
    return el;
  };
  env.doc.createElementNS = function (ns, tag) {
    const el = FakeDocument.prototype.createElementNS.call(this, ns, tag);
    el.namespaceURI = String(ns);
    return el;
  };
  const controller = MapScreen.mountMap(env.root, Object.assign({
    document: env.doc,
    window: env.win,
    journey: JOURNEY,
    autoplay: false,
    paused: true
  }, sourceOptions()));

  const svg = env.doc.getElementById("map-svg");
  const cities = env.doc.getElementById("cities");
  const routes = env.doc.getElementById("routes");
  assert.equal(svg.namespaceURI, SVG_NS);
  assert.equal(cities.tagName, "G");
  assert.equal(routes.tagName, "G");
  assert.equal(cities.namespaceURI, SVG_NS);
  assert.equal(routes.namespaceURI, SVG_NS);
  assert.equal(cities.parentNode, svg);
  assert.equal(routes.parentNode, svg);
  assert.equal(cities.getAttribute("class"), "city-layer");
  assert.equal(routes.getAttribute("class"), "route-layer");
  assert.equal(cities.children.length, 29);
  assert.ok(routes.children.length > 0);
  assert.equal(cities.children.every(node => node.namespaceURI === SVG_NS), true);

  const htmlG = env.doc.createElement("g");
  assert.equal(htmlG.namespaceURI, HTML_NS);
  assert.notEqual(htmlG.namespaceURI, cities.namespaceURI);
  assert.notEqual(htmlG.namespaceURI, routes.namespaceURI);
  assert.equal(cities.namespaceURI === HTML_NS, false);
  assert.equal(routes.namespaceURI === HTML_NS, false);
  controller.stop();
});

test("browser regression: timeline bands update with HTMLCollection lacking forEach and filter", () => {
  const { env, controller } = mountFixture({ width: 1440, height: 900 });
  const timeline = env.doc.getElementById("map-timeline");
  const track = timeline.children[0];
  const originalChildren = track.children.slice();
  const collection = { length: originalChildren.length };
  originalChildren.forEach((child, index) => {
    collection[index] = child;
  });
  assert.equal(typeof collection.forEach, "undefined");
  assert.equal(typeof collection.filter, "undefined");
  assert.throws(() => collection.forEach(() => {}), /not a function/);

  track.children = collection;
  timeline.querySelectorAll = undefined;
  assert.doesNotThrow(() => controller.seek(1907));
  const snap = controller.getSnapshot();
  assert.equal(snap.year, 1907);
  assert.equal(snap.residence, "上海");
  const bands = originalChildren.filter(node => node.className.includes("timeline-band"));
  assert.equal(bands.length, 4);
  const activeBands = bands.filter(node => node.classList.contains("active"));
  assert.equal(activeBands.length, 1);
  assert.ok(Number(activeBands[0].getAttribute("data-start")) <= 1907);
  assert.ok(Number(activeBands[0].getAttribute("data-end")) >= 1907);
  assert.equal(timeline.getAttribute("data-year"), "1907");
  controller.stop();
});

test("browser regression: clicking timeline tick spans seeks exact years while drag, wheel and city selection still work", () => {
  const { env, controller } = mountFixture({ width: 1440, height: 900 });
  const timeline = env.doc.getElementById("map-timeline");
  const ticks = timeline.querySelectorAll(".timeline-tick");
  assert.equal(ticks.length, 9);
  assert.equal(ticks.every(tick => tick.tagName === "SPAN"), true);
  assert.equal(ticks.every(tick => /^\d{4}$/.test(tick.getAttribute("data-year") || "")), true);
  assert.ok(env.doc.getElementById("hbh-map-style").textContent.includes("#map .timeline-tick{"));

  const tick1907 = ticks.find(tick => tick.getAttribute("data-year") === "1907");
  tick1907.dispatch("click");
  let snap = controller.getSnapshot();
  assert.equal(snap.year, 1907);
  assert.equal(snap.residence, "上海");
  assert.equal(snap.paused, true);
  assert.equal(snap.cityMode, false);

  const tick1937 = ticks.find(tick => tick.getAttribute("data-year") === "1937");
  tick1937.dispatch("click");
  snap = controller.getSnapshot();
  assert.equal(snap.year, 1937);
  assert.equal(snap.displayResidence, "北平");

  const invalidTick = env.doc.createElement("span");
  invalidTick.className = "timeline-tick";
  invalidTick.dispatch("click");
  assert.equal(controller.getSnapshot().year, 1937, "tick without data-year must not change year");

  const tick1955 = ticks.find(tick => tick.getAttribute("data-year") === "1955");
  tick1955.dispatch("click");
  snap = controller.getSnapshot();
  assert.equal(snap.year, 1955);
  assert.equal(snap.residence, "杭州");
  assert.equal(snap.paused, true);

  timeline.rect = { left: 0, top: 808, width: 1000, height: 92 };
  timeline.dispatch("pointerdown", { clientX: 400, pointerId: 1 });
  timeline.dispatch("pointermove", { clientX: 600, pointerId: 1 });
  const dragged = controller.getSnapshot();
  assert.ok(dragged.year >= 1865 && dragged.year <= 1955);
  assert.equal(dragged.paused, true);
  timeline.dispatch("pointerup", { clientX: 600, pointerId: 1 });

  const zoomBefore = controller.getSnapshot().view.zoom;
  env.doc.getElementById("world").dispatch("wheel", { deltaY: -120, clientX: 500, clientY: 300 });
  const zoomed = controller.getSnapshot();
  assert.ok(zoomed.view.zoom !== zoomBefore);
  assert.ok(zoomed.view.zoom >= 0.72 && zoomed.view.zoom <= 2.45);

  controller.selectCity("上海");
  const citySnap = controller.getSnapshot();
  assert.equal(citySnap.paused, true);
  assert.equal(citySnap.cityId, "上海");
  assert.equal(citySnap.cityMode, true);
  assert.equal(env.doc.getElementById("map-side-title").textContent, "上海｜全部事件");
  assert.equal(citySnap.leaders.length, 0);
  controller.stop();
});
