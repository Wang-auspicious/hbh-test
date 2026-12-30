"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const Atlas = require("../web/screens/atlas.js");

const ROOT = path.join(__dirname, "..");

function loadRealAtlas() {
  const file = path.join(ROOT, "web", "data", "hbh_atlas_data.js");
  const raw = fs.readFileSync(file, "utf8");
  const context = {};
  vm.runInNewContext(raw, context, { filename: file });
  const atlas = context.HBH_ATLAS ||
    (context.globalThis && context.globalThis.HBH_ATLAS);
  assert.ok(atlas && atlas.outputs && Array.isArray(atlas.outputs.places),
    "real atlas data must load from projected JS table");
  return atlas;
}

const REAL_ATLAS = loadRealAtlas();
const MANIFEST = JSON.parse(fs.readFileSync(path.join(ROOT, "assets", "manifest.json"), "utf8"));

const EXPECTED_PLACES = Object.freeze([
  "蜀游", "嘉陵江", "青城山", "泰山", "池州青玉峡", "黄山", "九华山",
  "惠山", "临安", "新安", "横槎江", "金华山", "雁山", "武夷九曲",
  "南岳", "八桂", "桂林", "漓江"
]);

const EXPECTED_CATEGORIES = Object.freeze([
  "名胜斋馆", "实景山水", "意笔山水", "花鸟画", "人物画", "书法",
  "篆刻印谱", "文献/记事/书论"
]);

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
    return String(this.owner._className || "").split(/\s+/).filter(Boolean);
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
  let rest = text;
  const tagMatch = rest.match(/^([a-zA-Z][a-zA-Z0-9-]*)/);
  if (tagMatch) {
    if (element.tagName !== tagMatch[1].toUpperCase()) return false;
    rest = rest.slice(tagMatch[0].length);
  }
  const idMatches = rest.match(/#[\w-]+/g) || [];
  for (const token of idMatches) {
    if (element.id !== token.slice(1)) return false;
  }
  const classMatches = rest.match(/\.[\w-]+/g) || [];
  for (const token of classMatches) {
    if (!element.classList.contains(token.slice(1))) return false;
  }
  const attrMatches = rest.match(/\[[^\]]+\]/g) || [];
  for (const token of attrMatches) {
    const attr = token.slice(1, -1).match(/^([^=\]]+)(?:=['"]?([^'"\]]+)['"]?)?$/);
    if (!attr) return false;
    const name = attr[1];
    const expected = attr[2];
    if (name.indexOf("data-") === 0 && element.dataset) {
      const key = name.slice(5).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
      if (!Object.prototype.hasOwnProperty.call(element.dataset, key)) return false;
      if (expected != null && String(element.dataset[key]) !== expected) return false;
    } else {
      const value = element.getAttribute(name);
      if (expected == null) {
        if (value == null) return false;
      } else if (String(value) !== expected) return false;
    }
  }
  return true;
}

function matchesChain(element, parts) {
  if (!element) return false;
  if (!matchSimple(element, parts[parts.length - 1])) return false;
  if (parts.length === 1) return true;
  let node = element.parentNode;
  for (let index = parts.length - 2; index >= 0; index -= 1) {
    while (node && !matchSimple(node, parts[index])) node = node.parentNode;
    if (!node) return false;
    node = node.parentNode;
  }
  return true;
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
    this._innerHTML = "";
    this._textContent = "";
    this.tabIndex = -1;
    this.scrollTop = 0;
    this.scrollHeight = 0;
    this.clientHeight = 0;
    this.clientWidth = 0;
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
    this.children.forEach(child => { child.parentNode = null; });
    this.children.length = 0;
  }
  get firstChild() {
    return this.children[0] || null;
  }
  setAttribute(name, value) {
    const text = String(value);
    this.attributes[name] = text;
    if (name === "class") this._className = text;
    if (name === "id") this.id = text;
    if (name.indexOf("data-") === 0) {
      const key = name.slice(5).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
      this.dataset[key] = text;
    }
  }
  getAttribute(name) {
    if (name === "class") return this._className || null;
    if (name === "id") return this.id || null;
    return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null;
  }
  appendChild(child) {
    if (!child) return child;
    if (child.parentNode && child.parentNode !== this) child.parentNode.removeChild(child);
    child.parentNode = this;
    this.children.push(child);
    return child;
  }
  insertBefore(child, reference) {
    if (!child) return child;
    if (child.parentNode) child.parentNode.removeChild(child);
    const index = reference ? this.children.indexOf(reference) : -1;
    child.parentNode = this;
    if (index >= 0) this.children.splice(index, 0, child);
    else this.children.push(child);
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
    this._innerHTML = "";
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
  matchesChain(selector) {
    return matchesChain(this, String(selector || "").trim().split(/\s+/));
  }
  closest(selector) {
    let node = this;
    while (node) {
      if (matchesChain(node, String(selector || "").trim().split(/\s+/))) return node;
      node = node.parentNode;
    }
    return null;
  }
  querySelectorAll(selector) {
    const parts = String(selector || "").trim().split(/\s+/);
    const results = [];
    const walk = node => {
      node.children.forEach(child => {
        if (matchesChain(child, parts)) results.push(child);
        walk(child);
      });
    };
    walk(this);
    return results;
  }
  querySelector(selector) {
    const matches = this.querySelectorAll(selector);
    return matches[0] || null;
  }
  scrollBy(options) {
    const delta = typeof options === "number" ? options : Number(options && options.top) || 0;
    this.scrollTop = Math.max(0, this.scrollTop + delta);
  }
  focus() {}
  getBoundingClientRect() {
    return {
      left: 0,
      top: 0,
      width: this.clientWidth || 0,
      height: this.clientHeight || 0
    };
  }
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
    const inHead = this.head.querySelector("#" + id);
    if (inHead) return inHead;
    return this.body.querySelector("#" + id);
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
    this.timerSeq = 0;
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
  setTimeout(fn, ms) {
    const id = ++this.timerSeq;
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
  root.id = "atlas";
  doc.body.appendChild(root);
  return { doc, win, root };
}

function mountFixture(options) {
  const env = createEnvironment(options && options.width, options && options.height);
  const controller = Atlas.renderAtlas(env.root, Object.assign({
    document: env.doc,
    window: env.win,
    atlas: REAL_ATLAS,
    assets: MANIFEST,
    autoplay: false,
    paused: true,
    width: 1200,
    height: 900
  }, options || {}));
  return { env, controller };
}

function qa(root, selector) {
  return root.querySelectorAll(selector);
}

function independentValidateAtlas(atlas) {
  assert.ok(atlas && typeof atlas === "object", "atlas table required");
  assert.ok(atlas.outputs && typeof atlas.outputs === "object", "atlas outputs required");
  const outputs = atlas.outputs;
  assert.equal(outputs.places.length, 18, "18 scenic places required");
  const placeNames = Array.from(outputs.places, place => place.name);
  assert.deepEqual(placeNames.slice().sort(), EXPECTED_PLACES.slice().sort(),
    "scenic place set must match frozen 18 places");
  assert.equal(new Set(placeNames).size, 18, "place names must be unique");
  assert.equal(new Set(Array.from(outputs.places, place => place.place_id)).size, 18,
    "place ids must be unique");
  let previousYear = -Infinity;
  outputs.places.forEach((place, index) => {
    assert.equal(place.sequence, index + 1, "place sequence must be contiguous");
    const year = Number(place.firstVisit && place.firstVisit.year);
    assert.ok(Number.isFinite(year), "first visit year required: " + place.name);
    assert.ok(year >= previousYear, "places must ascend by first visit year: " + place.name);
    previousYear = year;
    assert.ok(place.place_id, "place id required");
  });

  assert.deepEqual(Array.from(outputs.categories, category => category.name), EXPECTED_CATEGORIES,
    "eight categories must match frozen order");
  const catalog = new Map(Array.from(outputs.works, work => [work.artwork_id, work]));
  assert.equal(catalog.size, outputs.works.length, "catalog artwork ids must be unique");
  const sideIds = new Set();
  const byCategory = {};
  for (const category of outputs.categories) {
    assert.ok(Array.isArray(category.works) && category.works.length > 0,
      "category must not be empty: " + category.name);
    const inside = new Set();
    byCategory[category.name] = 0;
    for (const workId of category.works) {
      assert.ok(catalog.has(workId), "unknown work in side list: " + workId);
      assert.ok(!inside.has(workId), "duplicate inside category: " + workId);
      inside.add(workId);
      assert.ok(!sideIds.has(workId), "cross-category duplicate work id: " + workId);
      assert.equal(catalog.get(workId).category, category.name,
        "work category mismatch: " + workId);
      sideIds.add(workId);
      byCategory[category.name] += 1;
    }
  }
  assert.equal(sideIds.size, catalog.size, "side list must equal catalog set");
  assert.equal(atlas.counts.places, outputs.places.length, "place count mismatch");
  assert.equal(atlas.counts.categories, outputs.categories.length, "category count mismatch");
  assert.equal(atlas.counts.works, catalog.size, "work count mismatch");
  assert.equal(Object.keys(atlas.counts.byCategory).length, EXPECTED_CATEGORIES.length);
  EXPECTED_CATEGORIES.forEach(name => {
    assert.equal(atlas.counts.byCategory[name], byCategory[name], "byCategory count mismatch: " + name);
  });
  return catalog;
}

test("真实同批数据 renderAtlas 绘 18 竖牌与八类作品旁列，独立作品键集合唯一", () => {
  const catalog = independentValidateAtlas(REAL_ATLAS);
  assert.doesNotThrow(() => Atlas.validateAtlas(REAL_ATLAS));

  const { env, controller } = mountFixture();
  const model = controller.model;
  assert.deepEqual(model.categories.map(category => category.name), EXPECTED_CATEGORIES);
  const sideIds = new Set();
  let categorySum = 0;
  model.categories.forEach(category => {
    assert.ok(category.works.length > 0, "rendered category must not be empty: " + category.name);
    category.works.forEach(work => {
      assert.equal(sideIds.has(work.artwork_id), false, "side list work duplicated: " + work.artwork_id);
      sideIds.add(work.artwork_id);
    });
    categorySum += category.works.length;
  });
  assert.equal(categorySum, sideIds.size, "multi-image work must not be counted twice");
  assert.equal(sideIds.size, catalog.size, "side list must equal real catalog");
  assert.deepEqual(Array.from(sideIds).sort(), Array.from(catalog.keys()).sort());
  assert.equal(model.stats.works, REAL_ATLAS.counts.works);
  assert.equal(model.stats.works, catalog.size);
  assert.equal(model.stats.places, 18);
  assert.equal(model.stats.scenic, REAL_ATLAS.counts.byCategory["实景山水"]);

  const plaques = qa(env.root, ".atlas-plaque");
  const leaders = qa(env.root, ".atlas-leader");
  const anchors = qa(env.root, ".atlas-anchor");
  assert.equal(plaques.length, 18, "must draw 18 wooden plaques");
  assert.equal(leaders.length, 18, "each plaque needs one vertical leader");
  assert.equal(anchors.length, 18, "each place needs one anchor bead");
  const plaqueByName = new Map(plaques.map(plaque => [plaque.getAttribute("data-name"), plaque]));
  const leaderByName = new Map(leaders.map(line => [line.getAttribute("data-name"), line]));
  const anchorByName = new Map(anchors.map(circle => [circle.getAttribute("data-name"), circle]));
  assert.deepEqual(Array.from(plaqueByName.keys()).sort(), EXPECTED_PLACES.slice().sort(),
    "plaque names must match frozen 18 places");

  for (const name of EXPECTED_PLACES) {
    const plaque = plaqueByName.get(name);
    const leader = leaderByName.get(name);
    const anchor = anchorByName.get(name);
    assert.ok(plaque && leader && anchor, "missing plaque/leader/anchor for " + name);
    const x = Number(plaque.getAttribute("data-x"));
    const anchorX = Number(plaque.getAttribute("data-anchor-x"));
    assert.ok(Number.isFinite(x) && x > 0);
    assert.ok(Math.abs(x - anchorX) < 1e-9, "plaque and anchor x must match: " + name);
    assert.ok(Math.abs(Number(leader.getAttribute("x1")) - x) < 1e-9, "leader x1 must match plaque: " + name);
    assert.ok(Math.abs(Number(leader.getAttribute("x2")) - x) < 1e-9, "leader x2 must equal x1: " + name);
    assert.ok(Math.abs(Number(anchor.getAttribute("cx")) - x) < 1e-9, "anchor cx must match plaque x: " + name);
    assert.equal(plaque.style.left, x + "px");
    const seal = plaque.querySelector(".plaque-seal");
    const label = plaque.querySelector(".plaque-name");
    assert.ok(seal && label, "plaque must contain seal and vertical name: " + name);
    assert.ok(seal.textContent === "山" || seal.textContent === "水");
    assert.equal(label.textContent, name);
  }

  const sections = qa(env.root, ".atlas-cat");
  assert.equal(sections.length, 8, "must render eight category columns");
  assert.deepEqual(sections.map(section => section.getAttribute("data-category")), EXPECTED_CATEGORIES);
  const pills = qa(env.root, ".cat-pill");
  assert.equal(pills.length, 8);
  pills.forEach((pill, index) => {
    assert.equal(pill.getAttribute("data-category"), EXPECTED_CATEGORIES[index]);
    const count = pill.querySelector("b");
    assert.ok(count);
    assert.equal(Number(count.textContent), model.categories[index].works.length);
  });

  const cards = qa(env.root, ".aw-card");
  const worksWithImages = model.works.filter(work =>
    Boolean(work.thumb || (work.images && work.images.length)));
  assert.ok(worksWithImages.length > 0, "real manifest must supply artwork images");
  assert.equal(cards.length, worksWithImages.length,
    "image collage must show only works with real images");
  assert.equal(qa(env.root, ".aw-card.noimg").length, 0, "no blank text card allowed");
  const allowedShapes = new Set(["featured", "wide", "square", "tall", "fan"]);
  const shapesSeen = new Set();
  cards.forEach(card => {
    const img = card.querySelector("img");
    assert.ok(img, "every collage card must contain a real image");
    const src = img.getAttribute("src");
    assert.ok(src && src.startsWith("../assets/"), "image must use local relative asset path");
    assert.ok(img.getAttribute("alt"), "image alt must not be empty");
    const shape = card.getAttribute("data-shape");
    assert.ok(allowedShapes.has(shape), "unexpected card shape: " + shape);
    shapesSeen.add(shape);
  });
  assert.equal(shapesSeen.has("fan"), true, "collage must rotate fan-shaped crops");
  const featuredCard = cards.find(card => card.getAttribute("data-shape") === "featured");
  assert.ok(featuredCard, "featured real-image work must occupy a featured card");
  assert.equal(featuredCard.classList.contains("featured"), true);
  const star = featuredCard.querySelector(".aw-star");
  assert.ok(star && star.textContent === "★");

  const css = env.doc.getElementById("hbh-atlas-style").textContent;
  assert.ok(css.includes("#atlas{background"));
  assert.ok(css.includes("min(100vh * 1.3333,100vw - 360px)"));
  assert.ok(css.includes(".atlas-head .seal{flex:0 0 42px;width:42px;height:78px"));
  assert.ok(css.includes(".atlas-plaque .plaque-seal{"));
  assert.ok(css.includes("width:13px;height:13px"));
  assert.ok(css.includes("linear-gradient(180deg,#8b5a31 0%,#6d411f 52%,#4b2a13 100%)"));
  assert.ok(css.includes("grid-template-columns:repeat(12,1fr)"));
  assert.ok(css.includes("@media(max-width:900px){.atlas-grid{grid-template-columns:repeat(8,1fr)}"));
  assert.ok(css.includes(".aw-card.featured{grid-column:span 6;grid-row:span 3"));
  assert.ok(css.includes(".aw-card.fan img{border-radius:50%"));
  assert.ok(css.includes("#atlas-art") || css.includes(".atlas-art.trail-dim #atlas-ink{opacity:.22}"));
  assert.ok(css.includes(".viewer-frame .rod"));
  assert.ok(css.includes(".viewer-caption"));

  const guide = env.doc.getElementById("atlas-guide").textContent;
  assert.ok(guide.includes(String(model.stats.works)));
  assert.ok(guide.includes(String(model.stats.scenic)));
  const stats = env.doc.getElementById("atlas-stats").querySelectorAll("div");
  assert.equal(stats.length, 4);
  assert.equal(stats[0].querySelector("b").textContent, "18");
  assert.equal(stats[2].querySelector("b").textContent, String(catalog.size));

  const ticks = qa(env.root, ".atlas-year-tick");
  assert.equal(ticks.length, 19, "1899..1953 every three years yields 19 ticks");
  assert.equal(ticks[0].getAttribute("data-year"), "1899");
  assert.equal(ticks[ticks.length - 1].getAttribute("data-year"), "1953");
  assert.ok(ticks.some(tick => tick.getAttribute("data-year") === "1953" &&
    tick.classList.contains("major")));

  const seal = env.root.querySelector(".atlas-head .seal");
  assert.ok(seal && seal.textContent === "浑厚华滋");
  assert.ok(env.doc.getElementById("atlas-title").textContent.includes("何处山水中"));
  assert.equal(env.doc.getElementById("atlas-base").getAttribute("src"),
    "../assets/landscapes/shanshui_base.png");
  controller.destroy();
});

test("黄山地点窗、分类窗、单作多图与立轴窗联动暂停淡化 0.22 并在关闭后续播", () => {
  const { env, controller } = mountFixture();
  controller.seek(7200);
  controller.play();
  const before = controller.getState();
  assert.equal(before.playing, true);
  assert.ok(before.frac > 0 && before.frac < 1, "trail must be mid-route before opening window");
  const offsetBefore = env.doc.getElementById("atlas-trail").style.strokeDashoffset;

  const huangPlaque = qa(env.root, ".atlas-plaque")
    .find(plaque => plaque.getAttribute("data-name") === "黄山");
  assert.ok(huangPlaque, "Huangshan plaque must exist");
  huangPlaque.dispatch("click");

  assert.equal(env.doc.getElementById("atlas-modal").classList.contains("open"), true);
  assert.equal(qa(env.root, ".atlas-ripple").length, 2,
    "clicking a plaque must trigger two ripple rings");
  const modalBody = env.doc.getElementById("atlas-modal-body");
  assert.equal(modalBody.querySelector("h3").textContent, "黄山");

  const huangPlace = controller.model.places.find(place => place.name === "黄山");
  const expectedWorks = Atlas.worksForPlace(huangPlace, controller.model);
  assert.ok(expectedWorks.length > 0, "Huangshan must have related works");
  const rows = modalBody.querySelectorAll(".aw-list li");
  assert.equal(rows.length, expectedWorks.length);
  let lastYear = -Infinity;
  rows.forEach(row => {
    const title = row.querySelector(".li-meta b").textContent;
    const match = title.match(/(\d{4})/);
    assert.ok(match, "row title must carry year: " + title);
    const year = Number(match[1]);
    assert.ok(year >= lastYear, "place window works must ascend by year");
    lastYear = year;
  });
  assert.ok(rows.some(row => row.classList.contains("star") &&
    row.querySelector(".li-meta b").textContent.includes("★")),
    "featured works must use star row marker");
  assert.ok(modalBody.textContent.includes("年谱第"));

  let snap = controller.getState();
  assert.equal(snap.modal, true);
  assert.equal(snap.playing, false, "opening window must pause the trail");
  assert.equal(snap.inkOpacity, 0.22, "open window must fade trail ink to opacity 0.22");
  assert.equal(snap.elapsed, before.elapsed, "opening window must not reset progress");
  assert.equal(env.doc.getElementById("atlas-trail").style.strokeDashoffset, offsetBefore);
  assert.equal(env.doc.getElementById("atlas-art").classList.contains("trail-dim"), true);
  assert.equal(env.doc.getElementById("atlas-ink").style.opacity, "0.22");

  const imageRow = rows.find(row => row.querySelector("img.li-thumb"));
  assert.ok(imageRow, "Huangshan place window should include a work with a real image");
  const pickedWork = controller.model.workById[imageRow.getAttribute("data-work-id")];
  assert.ok(pickedWork && pickedWork.images.length > 0);
  imageRow.dispatch("click");
  assert.equal(env.doc.getElementById("atlas-modal").classList.contains("open"), false);
  assert.equal(env.doc.getElementById("atlas-viewer").classList.contains("open"), true);
  assert.equal(env.doc.getElementById("atlas-viewer-img").getAttribute("src"),
    pickedWork.images[0]);
  assert.ok(qa(env.root, ".viewer-frame .rod").length >= 2,
    "hanging scroll must have top and bottom wooden rods");
  const caption = env.doc.getElementById("atlas-viewer-caption").textContent;
  assert.ok(caption.includes(pickedWork.title));
  assert.ok(caption.includes(String(pickedWork.year)));
  assert.ok(caption.includes(pickedWork.category));
  assert.equal(controller.getState().modal, true);
  assert.equal(controller.getState().playing, false);
  assert.equal(controller.getState().inkOpacity, 0.22);

  env.doc.getElementById("atlas-viewer-close").dispatch("click");
  snap = controller.getState();
  assert.equal(env.doc.getElementById("atlas-viewer").classList.contains("open"), false);
  assert.equal(snap.modal, false);
  assert.equal(snap.playing, true, "closing window must resume the trail");
  assert.equal(snap.inkOpacity, 1);
  assert.equal(snap.elapsed, before.elapsed, "closing window must continue from prior progress");
  assert.equal(env.doc.getElementById("atlas-art").classList.contains("trail-dim"), false);
  assert.equal(env.doc.getElementById("atlas-ink").style.opacity, "1");
  controller.tick(100);
  assert.ok(controller.getState().elapsed > before.elapsed,
    "trail must advance from preserved progress after close");

  Atlas.openViewer("huangshan", {}, controller);
  assert.equal(env.doc.getElementById("atlas-modal").classList.contains("open"), true);
  assert.equal(env.doc.getElementById("atlas-modal-body").querySelector("h3").textContent, "黄山");
  assert.equal(controller.getState().modal, true);
  Atlas.closeAtlasModal(controller);
  assert.equal(controller.getState().modal, false);

  const category = controller.model.categories[0];
  const expectedCategoryCount = category.works.length;
  Atlas.openViewer("category", { category }, controller);
  assert.equal(env.doc.getElementById("atlas-modal").classList.contains("open"), true);
  assert.ok(modalBody.querySelector("h3").textContent.includes(
    category.name + " · 全部 " + expectedCategoryCount + " 件"));
  const categoryRows = modalBody.querySelectorAll(".aw-list li");
  assert.equal(categoryRows.length, expectedCategoryCount);
  let categoryLastYear = -Infinity;
  categoryRows.forEach(row => {
    const match = row.querySelector(".li-meta b").textContent.match(/(\d{4})/);
    assert.ok(match);
    const year = Number(match[1]);
    assert.ok(year >= categoryLastYear, "category window works must ascend by year");
    categoryLastYear = year;
  });
  modalBody.querySelector(".atlas-close-btn").dispatch("click");
  assert.equal(controller.getState().modal, false);

  const multi = controller.model.works.find(work => work.images.length > 1);
  assert.ok(multi, "real manifest must contain at least one multi-image work");
  const secondWork = controller.model.works.find(work => work.artwork_id !== multi.artwork_id);
  controller.openViewer("work", { work: multi, list: [multi, secondWork], index: 0 });
  const detail = env.doc.getElementById("atlas-detail");
  const detailBody = env.doc.getElementById("atlas-detail-body");
  assert.equal(detail.classList.contains("open"), true);
  assert.equal(controller.getState().modal, true);
  assert.equal(controller.getState().inkOpacity, 0.22);
  assert.equal(detailBody.querySelector("h3").textContent, multi.title);
  assert.equal(detailBody.querySelector("img.atlas-detail-img").getAttribute("src"),
    multi.images[0]);
  assert.equal(env.doc.getElementById("atlas-img-count").textContent,
    "1 / " + multi.images.length);
  env.doc.getElementById("atlas-img-next").dispatch("click");
  assert.equal(detailBody.querySelector("img.atlas-detail-img").getAttribute("src"),
    multi.images[1]);
  assert.equal(env.doc.getElementById("atlas-img-count").textContent,
    "2 / " + multi.images.length);

  detailBody.querySelector("img.atlas-detail-img").dispatch("click");
  assert.equal(env.doc.getElementById("atlas-viewer").classList.contains("open"), true);
  assert.equal(env.doc.getElementById("atlas-viewer-img").getAttribute("src"), multi.images[1]);
  assert.equal(detail.classList.contains("open"), true,
    "hanging scroll opened from detail should keep detail beneath it");
  env.doc.getElementById("atlas-viewer-close").dispatch("click");
  assert.equal(controller.getState().modal, true,
    "closing top window while detail remains open must stay paused and dimmed");
  assert.equal(controller.getState().inkOpacity, 0.22);

  const art = env.doc.getElementById("atlas-art");
  art.dispatch("click", { target: art });
  assert.equal(detail.classList.contains("open"), false);
  assert.equal(controller.getState().modal, false);
  assert.equal(controller.getState().playing, true);
  assert.equal(controller.getState().inkOpacity, 1);

  controller.seek(5000);
  env.doc.getElementById("atlas-replay").dispatch("click");
  assert.equal(controller.getState().elapsed, 0);
  assert.ok(controller.getState().epoch > 0);
  env.doc.getElementById("atlas-toggle").dispatch("click");
  assert.equal(controller.getState().visible, false);
  assert.equal(env.doc.getElementById("atlas-art").classList.contains("trail-hidden"), true);
  assert.equal(env.doc.getElementById("atlas-toggle-text").textContent, "显示游踪");
  env.doc.getElementById("atlas-toggle").dispatch("click");
  assert.equal(controller.getState().visible, true);
  assert.equal(env.doc.getElementById("atlas-toggle-text").textContent, "隐去游踪");

  const side = env.doc.getElementById("atlas-side");
  side.scrollTop = 0;
  side.dispatch("keydown", { key: "ArrowDown" });
  assert.equal(side.scrollTop, 76);
  side.dispatch("keydown", { key: "ArrowUp" });
  assert.equal(side.scrollTop, 0);
  controller.destroy();
});

test("反例：篡改输出违反作品键唯一与首访年份排序时独立校验器和模块校验均抛 AssertionError", () => {
  const badDuplicate = JSON.parse(JSON.stringify(REAL_ATLAS));
  const borrowed = badDuplicate.outputs.categories[0].works[0];
  badDuplicate.outputs.categories[1].works.push(borrowed);
  assert.throws(
    () => independentValidateAtlas(badDuplicate),
    error => isAssertionError(error, /cross-category duplicate|duplicate inside|side list/)
  );
  assert.throws(
    () => Atlas.validateAtlas(badDuplicate),
    error => isAssertionError(error, /cross-category duplicate/)
  );

  const badYears = JSON.parse(JSON.stringify(REAL_ATLAS));
  badYears.outputs.places[0].firstVisit.year = 1955;
  assert.throws(
    () => independentValidateAtlas(badYears),
    error => isAssertionError(error, /ascend by first visit year/)
  );
  assert.throws(
    () => Atlas.validateAtlas(badYears),
    error => isAssertionError(error, /sorted by first visit year/)
  );

  const badCounts = JSON.parse(JSON.stringify(REAL_ATLAS));
  badCounts.counts.works = badCounts.counts.works + 8;
  assert.throws(
    () => independentValidateAtlas(badCounts),
    error => isAssertionError(error, /work count mismatch/)
  );
  assert.throws(
    () => Atlas.validateAtlas(badCounts),
    error => isAssertionError(error, /counts works mismatch/)
  );
});

function createHtmlCollectionLike() {
  const items = [];
  const methods = {
    item(index) { return items[index] == null ? null : items[index]; },
    namedItem(name) {
      for (const item of items) {
        if (item.id === name) return item;
        if (typeof item.getAttribute === "function" && item.getAttribute("name") === name) return item;
      }
      return null;
    },
    push(...args) { return items.push(...args); },
    splice(...args) { return items.splice(...args); },
    indexOf(item) { return items.indexOf(item); },
    forEach(fn, thisArg) { return items.forEach(fn, thisArg); },
    map(fn, thisArg) { return items.map(fn, thisArg); }
  };
  return new Proxy(methods, {
    get(target, prop) {
      if (prop === "slice" || prop === "filter") return undefined;
      if (prop === "length") return items.length;
      if (prop === Symbol.iterator) return items[Symbol.iterator].bind(items);
      if (typeof prop === "string" && /^\d+$/.test(prop)) return items[Number(prop)];
      return target[prop];
    },
    set(target, prop, value) {
      if (prop === "length") { items.length = Number(value); return true; }
      if (typeof prop === "string" && /^\d+$/.test(prop)) { items[Number(prop)] = value; return true; }
      target[prop] = value;
      return true;
    }
  });
}

class BrowserCollectionElement extends FakeElement {
  constructor(tagName, ownerDocument) {
    super(tagName, ownerDocument);
    this.children = createHtmlCollectionLike();
  }
}

class BrowserSvgClassNameElement extends BrowserCollectionElement {
  get className() {
    return { baseVal: this._className, animVal: this._className };
  }
  set className(value) {
    throw new Error("direct SVGElement.className assignment is forbidden: " + value);
  }
}

test("回归：真实 HTMLCollection 与 SVGElement className 浏览器语义下 renderAtlas 安全渲染并可开窗", () => {
  const env = createEnvironment(1440, 900);
  env.doc.createElement = function (tag) {
    return new BrowserSvgClassNameElement(tag, env.doc);
  };
  env.doc.createElementNS = function (_ns, tag) {
    return new BrowserSvgClassNameElement(tag, env.doc);
  };

  const preStats = new BrowserSvgClassNameElement("div", env.doc);
  preStats.id = "atlas-stats";
  const staleOne = new BrowserSvgClassNameElement("span", env.doc);
  staleOne.textContent = "stale-one";
  const staleTwo = new BrowserSvgClassNameElement("span", env.doc);
  staleTwo.textContent = "stale-two";
  const legacyChildren = [staleOne, staleTwo];
  legacyChildren.slice = undefined;
  preStats.children = legacyChildren;
  preStats.replaceChildren = undefined;
  env.root.appendChild(preStats);

  assert.equal(Array.isArray(legacyChildren), true);
  assert.equal(typeof legacyChildren.slice, "undefined", "negative: legacy array must lack .slice");
  assert.equal(typeof preStats.replaceChildren, "undefined", "negative: replaceChildren unavailable");
  assert.equal(typeof preStats.className, "object", "SVGElement.className is an animated object, not string");

  const controller = Atlas.renderAtlas(env.root, {
    document: env.doc,
    window: env.win,
    atlas: REAL_ATLAS,
    assets: MANIFEST,
    autoplay: false,
    paused: true,
    width: 1200,
    height: 900
  });

  const stats = env.doc.getElementById("atlas-stats");
  assert.ok(stats);
  assert.equal(stats.children.length, 4);
  assert.equal(stats.textContent.includes("stale-one"), false, "old children must be cleared");
  assert.equal(stats.textContent.includes("stale-two"), false, "old children must be cleared");
  assert.equal(qa(stats, "[data-stat]").length, 4);

  const svg = env.doc.getElementById("atlas-svg");
  assert.ok(svg);
  assert.equal(typeof svg.className, "object", "negative: SVG className must stay non-string");
  assert.equal(typeof svg.className.baseVal, "string");

  const frame = env.doc.getElementById("atlas-viewer-frame");
  assert.ok(frame);
  assert.equal(Array.isArray(frame.children), false, "frame.children must be HTMLCollection-like, not Array");
  assert.equal(typeof frame.children.slice, "undefined", "negative: HTMLCollection has no .slice");
  assert.equal(typeof frame.children.filter, "undefined", "negative: HTMLCollection has no .filter");
  assert.ok(frame.children.length >= 3, "frame must retain close button, image, caption and rods");
  assert.equal(qa(frame, ".rod").length, 2, "top and bottom rods must be present");
  assert.equal(qa(frame, ".rod").filter(rod => rod.parentNode === frame).length, 2);

  const toggleText = env.doc.getElementById("atlas-toggle-text");
  assert.ok(toggleText);
  assert.equal(toggleText.getAttribute("class"), "toggle-text");
  assert.equal(toggleText.classList.contains("toggle-text"), true);

  const huangPlaque = qa(env.root, ".atlas-plaque")
    .find(plaque => plaque.getAttribute("data-name") === "黄山");
  assert.ok(huangPlaque, "Huangshan plaque must exist");
  huangPlaque.dispatch("click");
  const modal = env.doc.getElementById("atlas-modal");
  assert.equal(modal.classList.contains("open"), true);
  assert.ok(String(modal.getAttribute("class")).split(/\s+/).includes("open"),
    "class mutation must persist through setAttribute");
  assert.equal(controller.getState().modal, true);
  assert.equal(controller.getState().inkOpacity, 0.22);
  assert.equal(controller.getState().playing, false);

  controller.destroy();
});
