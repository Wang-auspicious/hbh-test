"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const MapNotes = require("../web/screens/map_notes.js");

function loadGlobalData() {
  const files = {
    LIFE_JOURNEY: "life_journey.js",
    HBH_RIVER: "hbh_river_data.js",
    HBH_BRUSH: "hbh_brush_data.js",
    HBH_OVERVIEW: "hbh_overview_data.js"
  };
  const data = {};
  Object.keys(files).forEach(key => {
    const file = path.join(__dirname, "..", "web", "data", files[key]);
    const context = {};
    vm.runInNewContext(fs.readFileSync(file, "utf8"), context, { filename: file });
    data[key] = context[key];
  });
  return data;
}

const REAL_DATA = loadGlobalData();

function isAssertionError(error, pattern) {
  if (!error) return false;
  const matchedType = error.name === "AssertionError" || error.code === "ERR_ASSERTION";
  if (!matchedType) return false;
  return pattern ? pattern.test(String(error.message || "")) : true;
}

class FakeClassList {
  constructor() {
    this.values = new Set();
  }
  add(name) {
    this.values.add(name);
  }
  remove(name) {
    this.values.delete(name);
  }
  contains(name) {
    return this.values.has(name);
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
    if (force) this.values.add(name);
    else this.values.delete(name);
    return !!force;
  }
}

class FakeStyle {
  constructor() {
    this.zIndex = "";
  }
  setProperty(name, value) {
    this[name] = String(value);
  }
}

class FakeElement {
  constructor(tagName, ownerDocument) {
    this.tagName = String(tagName || "div").toUpperCase();
    this.ownerDocument = ownerDocument || null;
    this.className = "";
    this.id = "";
    this.dataset = Object.create(null);
    this.attrs = Object.create(null);
    this.style = new FakeStyle();
    this.classList = new FakeClassList();
    this.children = [];
    this.listeners = Object.create(null);
    this.textContent = "";
    this.rect = null;
    this._innerHTML = "";
  }
  set innerHTML(value) {
    this._innerHTML = String(value);
    this.children.length = 0;
  }
  get innerHTML() {
    return this._innerHTML;
  }
  setAttribute(name, value) {
    const text = String(value);
    this.attrs[name] = text;
    if (name === "class") this.className = text;
    if (name === "id") this.id = text;
  }
  getAttribute(name) {
    return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null;
  }
  appendChild(child) {
    this.children.push(child);
    return child;
  }
  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }
  dispatch(type, event) {
    const list = this.listeners[type] || [];
    list.forEach(fn => fn(event || {}));
  }
  querySelector(selector) {
    const targetClass = selector && selector.charAt(0) === "." ? selector.slice(1) : null;
    if (targetClass) {
      for (const child of this.children) {
        if (child.className === targetClass || child.classList.contains(targetClass)) return child;
        const nested = child.querySelector ? child.querySelector(selector) : null;
        if (nested) return nested;
      }
    }
    return null;
  }
  getBoundingClientRect() {
    return this.rect || { left: 0, top: 0, width: 0, height: 0 };
  }
}

class FakeDocument {
  constructor() {
    this.byId = Object.create(null);
  }
  createElement(name) {
    return new FakeElement(name, this);
  }
  createElementNS(_ns, name) {
    return new FakeElement(name, this);
  }
  getElementById(id) {
    return this.byId[id] || null;
  }
  register(id, tagName) {
    const element = new FakeElement(tagName || "div", this);
    element.id = id;
    this.byId[id] = element;
    return element;
  }
  querySelectorAll(selector) {
    if (selector === "#map-notes .note") {
      const box = this.byId["map-notes"];
      return box ? box.children.filter(child => child.className === "note") : [];
    }
    return [];
  }
}

function createFixture() {
  const doc = new FakeDocument();
  const notesBox = doc.register("map-notes", "div");
  const svg = doc.register("screenLines", "svg");
  const detail = doc.register("map-detail", "div");
  const detailTitle = doc.register("detail-title", "h2");
  const detailBody = doc.register("detail-body", "div");
  return { doc, notesBox, svg, detail, detailTitle, detailBody };
}

function setNoteRects(result, notesBox) {
  result.forEach((note, index) => {
    const element = notesBox.children[index];
    const top = 100 + index * MapNotes.STEP_PX;
    element.rect = { left: 1100, top: top, width: 340, height: 76 };
    const tag = element.querySelector(".tag");
    tag.rect = { left: 1100, top: top + 24, width: 28, height: 28 };
  });
}

test("真实同批数据按地友作世排序且最多五条，标题与正文来自实有记录", () => {
  const notes = MapNotes.buildNotes(1928, REAL_DATA);
  assert.ok(notes.length > 0 && notes.length <= MapNotes.MAX_NOTES);
  assert.doesNotThrow(() => MapNotes.validateNotes(notes));

  const ranks = notes.map(note => MapNotes.PRIORITY.indexOf(note.tag));
  for (let index = 1; index < ranks.length; index += 1) {
    assert.ok(ranks[index] >= ranks[index - 1], "条目必须遵循地友作世优先级");
  }
  assert.deepEqual(
    notes.filter(note => note.tag === "地").map(note => note.city),
    ["广州", "上海", "苏州"]
  );
  const guangzhouTravel = REAL_DATA.LIFE_JOURNEY.travels.find(item => item.year === 1928 && item.place === "广州");
  assert.ok(guangzhouTravel);
  assert.ok(notes.some(note => note.tag === "地" && note.city === "广州" && note.body.includes("游广州")));

  const friendsFromRiver = REAL_DATA.HBH_RIVER.persons
    .filter(person => Number(person.byYear && person.byYear["1928"]) > 0)
    .sort((a, b) => Number(b.byYear["1928"]) - Number(a.byYear["1928"])
      || String(a.person_id).localeCompare(String(b.person_id)));
  assert.ok(friendsFromRiver.length > 0);
  const firstFriend = friendsFromRiver[0];
  const count = Number(firstFriend.byYear["1928"]);
  assert.ok(notes.some(note => note.tag === "友"
    && note.body === `1928 年与${firstFriend.standard_name}往还${count}次。`));
  notes.forEach(note => {
    assert.ok(note.title.includes(note.city) || note.title.includes("｜"));
    assert.ok(note.body.length > 0);
  });
});

test("假地名与无动作动词的句子被二次校验排除，真实地名词句通过", () => {
  assert.equal(
    MapNotes.isValidPlaceNoteSentence("上海天气晴和，友人来访。", REAL_DATA.LIFE_JOURNEY),
    true
  );
  assert.equal(
    MapNotes.isValidPlaceNoteSentence("上海天气晴和，云淡风轻。", REAL_DATA.LIFE_JOURNEY),
    false
  );
  assert.equal(
    MapNotes.isValidPlaceNoteSentence("不存在城迁居某处。", REAL_DATA.LIFE_JOURNEY),
    false
  );
  assert.deepEqual(
    MapNotes.townsInText("自金华迁居歙县，后游上海。", REAL_DATA.LIFE_JOURNEY),
    ["金华", "歙县", "上海"]
  );
  assert.equal(MapNotes.canonicalPlace("北平", REAL_DATA.LIFE_JOURNEY), "北京");
  assert.equal(MapNotes.canonicalPlace("不存在城", REAL_DATA.LIFE_JOURNEY), "");
  assert.equal(MapNotes.resolveResidence(1907, REAL_DATA.LIFE_JOURNEY), "上海");
  assert.equal(MapNotes.resolveResidence(1937, REAL_DATA.LIFE_JOURNEY), "北京");
  assert.equal(MapNotes.resolveResidence(1948, REAL_DATA.LIFE_JOURNEY), "杭州");
});

test("renderNotes 按优先级逐显至多五条，步长 76px 且脏检查不重复重绘，点击打开详阅", () => {
  const fixture = createFixture();
  const source = [
    { tag: "世", city: "上海", year: 1928, title: "上海｜时事", body: "1928 年谱载时事。" },
    { tag: "作", city: "上海", year: 1928, title: "上海｜作画", body: "1928 年作《山水》。" },
    { tag: "友", city: "上海", year: 1928, title: "上海｜交游", body: "1928 年与陈柱往还。" },
    { tag: "地", city: "广州", year: 1928, title: "广州", body: "1928 年游广州。" },
    { tag: "地", city: "苏州", year: 1928, title: "苏州", body: "1928 年游苏州。" },
    { tag: "友", city: "上海", year: 1928, title: "上海｜交游", body: "1928 年与张善孖往还。" }
  ];
  const first = MapNotes.renderNotes(source, 3, null, {
    document: fixture.doc,
    year: 1928,
    lifeJourney: REAL_DATA.LIFE_JOURNEY
  });
  assert.equal(first.length, 3);
  assert.deepEqual(first.map(note => note.tag), ["地", "地", "友"]);
  assert.equal(first.rendered, true);
  assert.equal(fixture.notesBox.children.length, 3);
  assert.deepEqual(first.layout.map(row => row.y), [0, 76, 152]);
  assert.ok(fixture.notesBox.children.every(element => element.style.height === "76px"));
  assert.equal(fixture.notesBox.style["--note-step"], "76px");
  assert.doesNotThrow(() => MapNotes.validateNotes(first, { layout: true }));

  const firstChild = fixture.notesBox.children[0];
  const second = MapNotes.renderNotes(source, 3, null, {
    document: fixture.doc,
    year: 1928,
    lifeJourney: REAL_DATA.LIFE_JOURNEY
  });
  assert.equal(second.rendered, false);
  assert.equal(fixture.notesBox.children[0], firstChild);

  const expanded = MapNotes.renderNotes(source, 5, null, {
    document: fixture.doc,
    year: 1928,
    lifeJourney: REAL_DATA.LIFE_JOURNEY
  });
  assert.equal(expanded.length, 5);
  assert.equal(expanded.rendered, true);
  assert.deepEqual(expanded.map(note => note.tag), ["地", "地", "友", "友", "作"]);
  assert.equal(fixture.notesBox.children.length, 5);
  assert.deepEqual(expanded.layout.map(row => row.y), [0, 76, 152, 228, 304]);

  fixture.notesBox.children[0].dispatch("click");
  assert.equal(fixture.detail.classList.contains("open"), true);
  assert.equal(fixture.detailTitle.textContent, "广州");
  assert.ok(fixture.detailBody.innerHTML.includes("1928 年游广州。"));

  const capped = MapNotes.renderNotes(source, 9, null, { document: fixture.doc });
  assert.equal(capped.length, 5);
});

test("drawLeaders 从城市圆心连到标签中线，友作世连定居城，镜头缩放平移实时重绘且一记录一线", () => {
  const fixture = createFixture();
  const notes = [
    { tag: "地", city: "广州", year: 1928, title: "广州", body: "1928 年游广州。" },
    { tag: "友", city: "广州", year: 1928, title: "上海｜交游", body: "1928 年与陈柱往还。" },
    { tag: "作", city: "广州", year: 1928, title: "上海｜作画", body: "1928 年作《山水》。" },
    { tag: "世", city: "广州", year: 1928, title: "上海｜时事", body: "1928 年谱载记事。" }
  ];
  const rendered = MapNotes.renderNotes(notes, 4, null, {
    document: fixture.doc,
    year: 1928,
    lifeJourney: REAL_DATA.LIFE_JOURNEY
  });
  setNoteRects(rendered, fixture.notesBox);
  const projected = {
    "广州": { x: 1352, y: 1192 },
    "上海": { x: 1824, y: 720 }
  };
  const baseOptions = {
    document: fixture.doc,
    projected: projected,
    lifeJourney: REAL_DATA.LIFE_JOURNEY,
    year: 1928
  };
  const leaders = MapNotes.drawLeaders(rendered, Object.assign({}, baseOptions, {
    view: { scale: 1, ox: 0, oy: 0 }
  }));
  assert.equal(leaders.length, 4);
  assert.equal(fixture.svg.children.length, 8);
  assert.equal(fixture.svg.style.zIndex, "29");

  assert.equal(leaders[0].sx, 1352);
  assert.equal(leaders[0].sy, 1192);
  assert.equal(leaders[1].sx, 1824);
  assert.equal(leaders[1].sy, 720);
  assert.equal(leaders[2].sx, 1824);
  assert.equal(leaders[2].sy, 720);
  assert.equal(leaders[3].sx, 1824);
  assert.equal(leaders[3].sy, 720);

  const expectedTargets = notes.map((note, index) => ({
    x: 1114,
    y: 138 + index * MapNotes.STEP_PX
  }));
  leaders.forEach((leader, index) => {
    const target = expectedTargets[index];
    const dx = target.x - leader.sx;
    assert.equal(leader.tx, target.x);
    assert.equal(leader.ty, target.y);
    assert.ok(Math.abs(leader.c1x - (leader.sx + dx * 0.42)) < 1e-9);
    assert.equal(leader.c1y, leader.sy);
    assert.ok(Math.abs(leader.c2x - (target.x - Math.max(26, Math.abs(dx) * 0.30))) < 1e-9);
    assert.equal(leader.c2y, target.y);
  });
  assert.doesNotThrow(() => MapNotes.validateLeaders(leaders, {
    expectedCount: 4,
    targets: expectedTargets
  }));

  const zoomed = MapNotes.drawLeaders(rendered, Object.assign({}, baseOptions, {
    view: { scale: 1.5, ox: -40, oy: 15 }
  }));
  assert.equal(zoomed.length, 4);
  assert.equal(fixture.svg.children.length, 8);
  assert.equal(zoomed[0].sx, 1352 * 1.5 - 40);
  assert.equal(zoomed[0].sy, 1192 * 1.5 + 15);
  assert.equal(zoomed[1].sx, 1824 * 1.5 - 40);
  assert.equal(zoomed[1].sy, 720 * 1.5 + 15);
  assert.doesNotThrow(() => MapNotes.validateLeaders(zoomed, {
    expectedCount: 4,
    targets: expectedTargets
  }));

  const cleared = MapNotes.drawLeaders(rendered, Object.assign({}, baseOptions, {
    cityMode: true
  }));
  assert.equal(cleared.length, 0);
  assert.equal(fixture.svg.children.length, 0);
});

test("查城清线与新年替换清除旧年记录及旧引线", () => {
  const fixture = createFixture();
  const year1928 = [
    { tag: "地", city: "广州", year: 1928, title: "广州", body: "1928 年游广州。" },
    { tag: "友", city: "上海", year: 1928, title: "上海｜交游", body: "1928 年与陈柱往还。" }
  ];
  const year1948 = [
    { tag: "地", city: "杭州", year: 1948, title: "杭州｜迁居", body: "1948 年自北平迁居杭州。" }
  ];
  const first = MapNotes.renderNotes(year1928, 2, null, {
    document: fixture.doc,
    year: 1928,
    lifeJourney: REAL_DATA.LIFE_JOURNEY
  });
  setNoteRects(first, fixture.notesBox);
  MapNotes.drawLeaders(first, {
    document: fixture.doc,
    year: 1928,
    lifeJourney: REAL_DATA.LIFE_JOURNEY,
    projected: { "广州": { x: 1352, y: 1192 }, "上海": { x: 1824, y: 720 } },
    view: { scale: 1, ox: 0, oy: 0 }
  });
  assert.equal(fixture.svg.children.length, 4);

  const second = MapNotes.renderNotes(year1948, 1, null, {
    document: fixture.doc,
    year: 1948,
    lifeJourney: REAL_DATA.LIFE_JOURNEY,
    projected: { "杭州": { x: 1700, y: 812 } },
    view: { scale: 1, ox: 0, oy: 0 }
  });
  assert.equal(second.length, 1);
  assert.equal(fixture.notesBox.children.length, 1);
  assert.equal(fixture.notesBox.children[0].querySelector(".tag").textContent, "地");
  assert.ok(!fixture.notesBox.children[0].querySelector(".note-body").children[0].textContent.includes("广州"));

  const state = { map: { city: "上海", paused: true } };
  const cityMode = MapNotes.renderNotes(year1948, 1, null, {
    document: fixture.doc,
    year: 1948,
    state: state,
    lifeJourney: REAL_DATA.LIFE_JOURNEY
  });
  assert.equal(cityMode.length, 0);
  assert.equal(cityMode.cityMode, true);
  assert.equal(fixture.notesBox.children.length, 0);
  assert.equal(fixture.svg.children.length, 0);
});

test("反例：篡改输出违反 76px 步长和贝塞尔引线不变量时独立校验器抛出 AssertionError", () => {
  const fixture = createFixture();
  const source = [
    { tag: "地", city: "广州", year: 1928, title: "广州", body: "1928 年游广州。" },
    { tag: "友", city: "上海", year: 1928, title: "上海｜交游", body: "1928 年与陈柱往还。" }
  ];
  const rendered = MapNotes.renderNotes(source, 2, null, {
    document: fixture.doc,
    year: 1928,
    lifeJourney: REAL_DATA.LIFE_JOURNEY
  });
  rendered.layout[1].y = 75;
  assert.throws(
    () => MapNotes.validateNotes(rendered, { layout: true }),
    error => isAssertionError(error, /76px|step/)
  );

  const swapped = [source[1], source[0]];
  assert.throws(
    () => MapNotes.validateNotes(swapped),
    error => isAssertionError(error, /priority|地友作世/)
  );

  setNoteRects(rendered, fixture.notesBox);
  const leaders = MapNotes.drawLeaders(source, {
    document: fixture.doc,
    year: 1928,
    lifeJourney: REAL_DATA.LIFE_JOURNEY,
    projected: { "广州": { x: 1352, y: 1192 }, "上海": { x: 1824, y: 720 } },
    view: { scale: 1, ox: 0, oy: 0 }
  });
  assert.doesNotThrow(() => MapNotes.validateLeaders(leaders, { expectedCount: 2 }));
  leaders[0].c1x += 3;
  leaders[0].d = leaders[0].d.replace(/C(-?\d+(?:\.\d+)?)/, (match, value) => {
    return "C" + (Number(value) + 3);
  });
  assert.throws(
    () => MapNotes.validateLeaders(leaders, { expectedCount: 2 }),
    error => isAssertionError(error, /C1x|0\.42/)
  );

  const badDot = MapNotes.drawLeaders(source, {
    document: fixture.doc,
    year: 1928,
    lifeJourney: REAL_DATA.LIFE_JOURNEY,
    projected: { "广州": { x: 1352, y: 1192 }, "上海": { x: 1824, y: 720 } },
    view: { scale: 1, ox: 0, oy: 0 }
  });
  badDot[0].dotRadius = 2;
  assert.throws(
    () => MapNotes.validateLeaders(badDot, { expectedCount: 2 }),
    error => isAssertionError(error, /dot radius|1\.7/)
  );
});
