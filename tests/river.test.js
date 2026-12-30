"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const River = require("../web/screens/river.js");

function loadRiver() {
  const file = path.join(__dirname, "..", "web", "data", "hbh_river_data.js");
  const context = {};
  vm.runInNewContext(fs.readFileSync(file, "utf8"), context, { filename: file });
  assert.ok(context.HBH_RIVER && Array.isArray(context.HBH_RIVER.persons));
  return context.HBH_RIVER;
}

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function isAssertionError(error, pattern) {
  if (!error) return false;
  const matched = error.name === "AssertionError" || error.code === "ERR_ASSERTION";
  if (!matched) return false;
  return pattern ? pattern.test(String(error.message || "")) : true;
}

function close(actual, expected, tolerance, message) {
  assert.ok(Math.abs(actual - expected) <= tolerance,
    `${message || "value"}: ${actual} not within ${tolerance} of ${expected}`);
}

class FakeClassList {
  constructor(owner) {
    this.owner = owner;
    this.values = new Set();
  }
  add(name) { this.values.add(name); }
  remove(name) { this.values.delete(name); }
  contains(name) { return this.values.has(name); }
  toggle(name, force) {
    if (force === undefined) {
      if (this.values.has(name)) this.values.delete(name);
      else this.values.add(name);
      return this.values.has(name);
    }
    if (force) this.values.add(name);
    else this.values.delete(name);
    return Boolean(force);
  }
}

class FakeElement {
  constructor(tagName, ownerDocument) {
    this.tagName = String(tagName || "div").toUpperCase();
    this.ownerDocument = ownerDocument || null;
    this.nodeType = 1;
    this.id = "";
    this._className = "";
    this.classList = new FakeClassList(this);
    this.attrs = Object.create(null);
    this.dataset = Object.create(null);
    this.style = Object.create(null);
    this.children = [];
    this.parentElement = null;
    this.listeners = Object.create(null);
    this._innerHTML = "";
    this._textContent = "";
    this.clientWidth = 0;
    this.clientHeight = 0;
  }
  get className() { return this._className; }
  set className(value) {
    this._className = String(value == null ? "" : value);
    this.classList.values = new Set(this._className.split(/\s+/).filter(Boolean));
  }
  get firstChild() { return this.children[0] || null; }
  get innerHTML() { return this._innerHTML; }
  set innerHTML(value) {
    this._innerHTML = String(value == null ? "" : value);
    this.children.length = 0;
  }
  get textContent() { return this._textContent; }
  set textContent(value) { this._textContent = String(value == null ? "" : value); }
  setAttribute(name, value) {
    const text = String(value);
    this.attrs[name] = text;
    if (name === "id") this.id = text;
    if (name === "class") this.className = text;
    if (name.indexOf("data-") === 0) {
      const key = name.slice(5).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
      this.dataset[key] = text;
    }
  }
  getAttribute(name) {
    if (name === "class") return this.className;
    if (name === "id") return this.id || null;
    return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null;
  }
  appendChild(child) {
    child.parentElement = this;
    this.children.push(child);
    return child;
  }
  removeChild(child) {
    const index = this.children.indexOf(child);
    if (index >= 0) this.children.splice(index, 1);
    return child;
  }
  addEventListener(type, handler) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(handler);
  }
  dispatch(type, event) {
    const list = (this.listeners[type] || []).slice();
    const ev = event || {};
    if (!ev.stopPropagation) ev.stopPropagation = () => { ev.propagationStopped = true; };
    if (!ev.preventDefault) ev.preventDefault = () => { ev.defaultPrevented = true; };
    list.forEach(handler => handler(ev));
  }
  matches(selector) {
    const text = String(selector || "").trim();
    if (!text) return false;
    if (text.charAt(0) === "#") return this.id === text.slice(1);
    if (text.charAt(0) === ".") return this.classList.contains(text.slice(1));
    const attr = text.match(/^\[([^=\]]+)(?:=['"]?([^'"\]]+)['"]?)?\]$/);
    if (attr) {
      const value = this.getAttribute(attr[1]);
      if (attr[2] === undefined) return value != null;
      return value === attr[2];
    }
    return this.tagName === text.toUpperCase();
  }
  querySelectorAll(selector) {
    const result = [];
    const walk = node => {
      node.children.forEach(child => {
        if (child.matches(selector)) result.push(child);
        walk(child);
      });
    };
    walk(this);
    return result;
  }
  querySelector(selector) {
    return this.querySelectorAll(selector)[0] || null;
  }
  getBoundingClientRect() {
    return { left: 0, top: 0, width: this.clientWidth || 1000, height: this.clientHeight || 800 };
  }
}

class FakeDocument {
  constructor() {
    this.head = new FakeElement("head", this);
    this.body = new FakeElement("body", this);
    this.defaultView = { innerWidth: 1440, innerHeight: 900 };
  }
  createElement(tag) { return new FakeElement(tag, this); }
  createElementNS(_ns, tag) { return new FakeElement(tag, this); }
  getElementById(id) {
    return this.body.querySelector("#" + id) || this.head.querySelector("#" + id);
  }
  querySelector(selector) { return this.body.querySelector(selector); }
  querySelectorAll(selector) { return this.body.querySelectorAll(selector); }
}

function createRiverDom(width, height) {
  const doc = new FakeDocument();
  const section = doc.createElement("section");
  section.id = "river";
  section.className = "screen";
  doc.body.appendChild(section);
  const stage = doc.createElement("div");
  stage.className = "river-stage";
  section.appendChild(stage);
  const main = doc.createElement("div");
  main.className = "river-main";
  main.id = "river-main";
  main.clientWidth = width;
  main.clientHeight = height;
  stage.appendChild(main);
  const svg = doc.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.id = "river-svg";
  main.appendChild(svg);
  const cards = doc.createElement("div");
  cards.id = "river-cards";
  cards.className = "river-cards";
  main.appendChild(cards);
  const toggle = doc.createElement("div");
  toggle.className = "river-toggle";
  const viewRiver = doc.createElement("button");
  viewRiver.id = "view-river";
  viewRiver.className = "active";
  const viewLife = doc.createElement("button");
  viewLife.id = "view-life";
  toggle.appendChild(viewRiver);
  toggle.appendChild(viewLife);
  main.appendChild(toggle);
  const side = doc.createElement("aside");
  side.id = "river-side";
  side.className = "river-side";
  stage.appendChild(side);
  return { doc, section, stage, main, svg, cards, side, viewRiver, viewLife };
}

function independentCardPairs(cards) {
  let pairs = 0;
  for (let i = 0; i < cards.length; i += 1) {
    for (let j = i + 1; j < cards.length; j += 1) {
      pairs += 1;
      const a = cards[i];
      const b = cards[j];
      const overlapW = Math.min(a.left + a.width, b.left + b.width) - Math.max(a.left, b.left);
      const overlapH = Math.min(a.top + a.height, b.top + b.height) - Math.max(a.top, b.top);
      assert.ok(!(overlapW > 0 && overlapH > 0),
        `cards overlap: ${a.person_id} / ${b.person_id}`);
    }
  }
  return pairs;
}

test("selectScope 联动全景、圈层、个人态且筛圈余带 0.24、余点 0.12", () => {
  const data = loadRiver();
  const state = {
    river: {
      view: "river",
      scope: "all",
      mode: "overview",
      circle: null,
      cycle: null,
      person: null,
      personId: null,
      deepRead: false
    }
  };
  const returned = River.selectScope(state, "circle", "书画同道", { river: data });
  assert.equal(returned, state);
  assert.equal(state.river.scope, "circle");
  assert.equal(state.river.mode, "circle");
  assert.equal(state.river.circle, "书画同道");
  assert.equal(state.river.cycle, "书画同道");
  assert.equal(state.river.person, null);
  assert.equal(state.river.personId, null);
  assert.equal(state.river.deepRead, false);
  assert.equal(state.river.view, "river");
  assert.equal(state.bandOpacities["书画同道"], 1);
  data.layerNames.filter(name => name !== "书画同道").forEach(name => {
    assert.equal(state.bandOpacities[name], 0.24, `ircle dim band ${name}`);
  });
  data.persons.forEach(person => {
    const expected = person.primary_circle === "书画同道" ? 0.9 : 0.12;
    assert.equal(state.dotOpacities[person.person_id], expected,
      `dot opacity ${person.person_id}`);
  });
  assert.doesNotThrow(() => River.validateSelection(state, data));

  River.selectScope(state, "person", "傅雷", { river: data });
  assert.equal(state.river.scope, "person");
  assert.equal(state.river.mode, "person");
  assert.equal(state.river.personId, "傅雷");
  assert.equal(state.river.person.person_id, "傅雷");
  assert.equal(state.river.deepRead, true);
  assert.equal(state.river.view, "river");
  assert.equal(state.dotOpacities["傅雷"], 0.9);
  data.persons.filter(person => person.person_id !== "傅雷").forEach(person => {
    assert.equal(state.dotOpacities[person.person_id], 0.12,
      `person dim dot ${person.person_id}`);
  });
  assert.doesNotThrow(() => River.validateSelection(state, data));

  River.selectScope(state, "all", null, { river: data });
  assert.equal(state.river.scope, "all");
  assert.equal(state.river.mode, "overview");
  assert.equal(state.river.circle, null);
  assert.equal(state.river.cycle, null);
  assert.equal(state.river.person, null);
  assert.equal(state.river.personId, null);
  assert.equal(state.river.deepRead, false);
  data.layerNames.forEach(name => assert.equal(state.bandOpacities[name], 1));
  data.persons.forEach(person => assert.equal(state.dotOpacities[person.person_id], 0.9));

  const shorthand = River.selectScope("书画同道", { river: data });
  assert.equal(shorthand.river.scope, "circle");
  assert.equal(shorthand.river.circle, "书画同道");
});

test("renderProfile 从真实往来生成档案、前六形态条与逐年直方图且不编造", () => {
  const data = loadRiver();
  const person = data.persons.slice().sort((a, b) =>
    (b.lastInteraction - b.firstInteraction) - (a.lastInteraction - a.firstInteraction) ||
    b.total - a.total
  )[0];
  const model = River.buildProfile(person, data);
  const first = person.firstInteraction;
  const last = person.lastInteraction;
  assert.equal(model.years.length, last - first + 1, "histogram covers first-last inclusive");
  assert.equal(model.histogram.firstYear, first);
  assert.equal(model.histogram.lastYear, last);
  let sum = 0;
  model.years.forEach((row, index) => {
    assert.equal(row.year, first + index, "consecutive years");
    assert.equal(row.count, Number(person.byYear[String(row.year)] || 0), "real byYear count");
    assert.ok(row.height >= 1 && row.height <= 40, "bar height clamped 1..40");
    sum += row.count;
  });
  assert.equal(sum, person.total, "histogram sums to real total");
  const expectedTypes = Object.entries(person.typeCounts)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 6);
  assert.deepEqual(model.types.map(item => [item.type, item.count]), expectedTypes);
  assert.equal(model.bio, River.objectiveBio(person));
  assert.equal(model.narrative, River.riverPersonNarrative(person));
  assert.doesNotThrow(() => River.validateProfile(model, person));

  const html = River.renderProfile(person, data);
  assert.ok(html.includes("← 看完了，回长河全景"), "back button copy");
  assert.ok(html.includes("class=\"dossier-portrait\""), "96x118 portrait slot");
  assert.ok(html.includes("class=\"year-chart\""), "histogram svg");
  assert.equal((html.match(/<rect /g) || []).length, model.years.length, "one rect per year");
  expectedTypes.forEach(([type, count]) => {
    assert.ok(html.includes(`data-type="${type}"`), `type bar ${type}`);
    assert.ok(html.includes(`data-count="${count}"`), `type count ${count}`);
  });
  assert.ok(html.includes(String(person.firstInteraction)), "first year shown");
  assert.ok(html.includes(String(person.lastInteraction)), "last year shown");
  assert.ok(html.includes(String(person.peakYear)), "peak year shown");
  assert.ok(html.includes(River.objectiveBio(person)), "objective bio from real stats");

  const withPortrait = River.renderProfile(person, data, {
    assets: { portraits: { [person.person_id]: "../assets/portraits/test.png" } }
  });
  assert.ok(withPortrait.includes("../assets/portraits/test.png"));
  const fallback = River.renderProfile(person, data);
  if (!/:/.test(path.sep) || true) {
    assert.ok(fallback.includes(person.standard_name.slice(0, 1)), "no-portrait falls back to surname glyph");
  }
  assert.ok(River.RIVER_CSS.includes("width:96px;height:118px"), "portrait 96x118 CSS");
  assert.ok(River.RIVER_CSS.includes(".river-toggle{position:absolute;top:22px;right:24px;left:auto;bottom:auto"),
    "toggle sits upper-right clear of names");
  assert.ok(River.RIVER_CSS.includes(".river-main{position:relative;flex:1 1 0;min-width:0;height:100vh"),
    "life/river view uses single 100vh stage");
  assert.ok(River.RIVER_CSS.includes(".river-stage{position:absolute;inset:0;display:grid;grid-template-columns:minmax(0,1fr) 366px}"),
    "left main with fixed 366px side");
  assert.ok(River.RIVER_CSS.includes(".river-main.life .river-head{display:none!important}"),
    "life view hides heading");
});

test("renderRiverCanvas 输出六带、全量墨点、12 独立短评卡与时期锚点", () => {
  const data = loadRiver();
  const dom = createRiverDom(1200, 800);
  const state = {
    river: {
      view: "river", scope: "all", mode: "overview",
      circle: null, cycle: null, person: null, personId: null, deepRead: false
    }
  };
  const result = River.renderRiverCanvas({
    document: dom.doc, root: dom.stage, state, river: data, width: 1200, height: 800
  });
  assert.equal(result.bands.length, 6, "six river bands");
  assert.equal(result.dots.length, data.persons.length, "one dot per active person");
  assert.equal(new Set(result.dots.map(dot => dot.person_id)).size, data.persons.length);
  assert.equal(result.cards.length, 12, "12 leader cards");
  assert.equal(independentCardPairs(result.cards), 66, "66 card pairs, zero overlap");
  assert.equal(new Set(result.cards.map(card => card.note)).size, 12,
    "12 independent real short reviews");
  result.cards.forEach(card => {
    const person = data.persons.find(item => item.person_id === card.person_id);
    assert.ok(person);
    assert.equal(card.note, River.RIVER_NOTES[person.standard_name],
      `real note for ${person.standard_name}`);
    assert.ok(card.element.innerHTML.includes(River.RIVER_NOTES[person.standard_name]));
  });

  const patterns = dom.svg.querySelectorAll("pattern");
  assert.equal(patterns.length, 6, "six 7x7 SVG textures");
  patterns.forEach(pattern => {
    assert.equal(pattern.getAttribute("width"), "7");
    assert.equal(pattern.getAttribute("height"), "7");
  });
  const periods = dom.svg.querySelectorAll(".river-period");
  assert.deepEqual(periods.map(el => el.getAttribute("data-period")),
    ["徽州·金华", "上海", "北平", "杭州"]);
  const anchors = dom.svg.querySelectorAll(".river-anchor");
  assert.deepEqual(anchors.map(el => Number(el.getAttribute("data-year"))), [1907, 1928, 1937]);
  assert.ok(anchors.every(el => el.getAttribute("stroke-dasharray") === "3 3"),
    "three red vertical dashed anchors");
  const legend = dom.svg.querySelectorAll(".river-legend-item");
  assert.equal(legend.length, 6);

  const html = dom.side.innerHTML;
  assert.ok(html.includes("一生，画成一条河"), "overview title");
  assert.ok(html.includes("class=\"river-big4\""), "2x2 four big numbers");
  assert.equal((html.match(/<div><b>/g) || []).length, 4, "four overview metrics");
  assert.ok(html.includes("交游人数") && html.includes("往来总次"));
  assert.ok(html.includes("长河之最") && html.includes("往来最密") &&
    html.includes("相伴最久") && html.includes("晚岁新声"), "three summaries");
  const cloud = River.buildWordCloud(data);
  assert.ok(cloud.length === data.interactionTypes.length);
  const minSize = Math.min(...cloud.map(item => item.size));
  const maxSize = Math.max(...cloud.map(item => item.size));
  close(minSize, 14, 1e-9, "word cloud min size");
  close(maxSize, 36, 1e-9, "word cloud max size");
  for (let i = 1; i < cloud.length; i += 1) {
    assert.ok(cloud[i - 1].total >= cloud[i].total, "cloud sorted by frequency");
    assert.ok(cloud[i - 1].size >= cloud[i].size, "size monotone in frequency");
  }
});

test("筛圈后河带 0.24、余点 0.12，个人态放大目标点并切档案", () => {
  const data = loadRiver();
  const dom = createRiverDom(1200, 800);
  const state = {
    river: {
      view: "river", scope: "all", mode: "overview",
      circle: null, cycle: null, person: null, personId: null, deepRead: false
    }
  };
  River.selectScope(state, "circle", "金石考古", { river: data, view: "river" });
  River.renderRiverCanvas({ document: dom.doc, root: dom.stage, state, river: data, width: 1200, height: 800 });
  const bandGroups = dom.svg.querySelectorAll(".river-band");
  assert.equal(bandGroups.length, 6);
  bandGroups.forEach(group => {
    const circle = group.getAttribute("data-circle");
    const opacity = Number(group.getAttribute("opacity"));
    assert.equal(opacity, circle === "金石考古" ? 1 : 0.24, `band opacity ${circle}`);
  });
  const dotEls = dom.svg.querySelectorAll(".river-dot");
  assert.equal(dotEls.length, data.persons.length);
  dotEls.forEach(dot => {
    const person = data.persons.find(item => item.person_id === dot.getAttribute("data-person-id"));
    assert.equal(Number(dot.getAttribute("opacity")),
      person.primary_circle === "金石考古" ? 0.9 : 0.12,
      `dot opacity ${person.person_id}`);
  });
  assert.ok(dom.side.innerHTML.includes("交游之圈") && dom.side.innerHTML.includes("金石考古"));
  assert.ok(dom.side.innerHTML.includes("← 回长河全景"));
  assert.ok(dom.side.innerHTML.includes("前十二位核心人物"));

  const target = data.persons.find(person => person.primary_circle === "书画同道");
  River.selectScope(state, "person", target.person_id, { river: data, view: "river" });
  const personal = River.renderRiverCanvas({
    document: dom.doc, root: dom.stage, state, river: data, width: 1200, height: 800
  });
  assert.equal(personal.cards.length, 0, "person mode hides leader cards");
  const personalDots = dom.svg.querySelectorAll(".river-dot");
  personalDots.forEach(dot => {
    const id = dot.getAttribute("data-person-id");
    if (id === target.person_id) {
      assert.equal(Number(dot.getAttribute("opacity")), 1, "selected dot bright");
      assert.ok(dot.getAttribute("class").includes("selected"));
      assert.equal(Number(dot.getAttribute("stroke-width")), 1.8);
    } else {
      assert.equal(Number(dot.getAttribute("opacity")), 0.12, `dimmed dot ${id}`);
    }
  });
  assert.ok(dom.side.innerHTML.includes("← 看完了，回长河全景"));
  assert.ok(dom.side.innerHTML.includes(target.standard_name));
  assert.ok(dom.side.innerHTML.includes("class=\"dossier-portrait\""));
  assert.ok(dom.side.innerHTML.includes("class=\"river-bars\""));
  assert.ok(dom.side.innerHTML.includes("class=\"year-chart\""));
});

test("生命线视图保持单屏 48 行甘特、时期带与桑基图", () => {
  const data = loadRiver();
  const dom = createRiverDom(1200, 800);
  const state = {
    river: {
      view: "river", scope: "all", mode: "overview",
      circle: null, cycle: null, person: null, personId: null,
      deepRead: false, spot: null, sankey: null
    }
  };
  const result = River.renderLifeline({
    document: dom.doc, root: dom.stage, main: dom.main, side: dom.side,
    svg: dom.svg, state, river: data, width: 1200, height: 800
  });
  assert.ok(result && Array.isArray(result.life));
  assert.equal(result.life.length, 48, "top 48 lifelines");
  assert.equal(dom.main.classList.contains("life"), true);
  assert.equal(dom.svg.querySelectorAll(".life-row").length, 48, "48 compact Gantt rows");
  assert.equal(dom.svg.querySelectorAll(".life-period").length, 4, "four period bands");
  assert.equal(dom.svg.querySelectorAll(".life-badge").length, 3, "three badges");
  assert.ok(dom.svg.querySelectorAll(".sk-flow").length > 0, "sankey flows");
  assert.equal(dom.svg.querySelectorAll(".sk-node-l").length, 6, "six circle nodes");
  assert.ok(dom.svg.querySelectorAll(".sk-node-r").length > 0, "form nodes");
  assert.ok(dom.side.innerHTML.includes("前48人 · 往来一束"));
  assert.equal(dom.viewLife.classList.contains("active"), true);
  assert.equal(dom.viewRiver.classList.contains("active"), false);
});

test("反例：篡改筛选态不变量与直方图时独立校验器抛出 AssertionError", () => {
  const data = loadRiver();
  const state = {
    river: {
      view: "river", scope: "all", mode: "overview",
      circle: null, cycle: null, person: null, personId: null, deepRead: false
    }
  };
  River.selectScope(state, "circle", "书画同道", { river: data });
  const badBand = clone(state);
  badBand.river.bandOpacities["金石考古"] = 0.5;
  assert.throws(
    () => River.validateSelection(badBand, data),
    error => isAssertionError(error, /band opacity/)
  );

  const badDot = clone(state);
  const outsider = data.persons.find(person => person.primary_circle !== "书画同道");
  badDot.river.dotOpacities[outsider.person_id] = 0.4;
  assert.throws(
    () => River.validateSelection(badDot, data),
    error => isAssertionError(error, /dot opacity/)
  );

  const person = data.persons.find(item => item.person_id === "傅雷");
  const model = River.buildProfile(person, data);
  const badHistogram = clone(model);
  badHistogram.years[0].count += 2;
  assert.throws(
    () => River.validateProfile(badHistogram, person),
    error => isAssertionError(error, /histogram count|histogram total/)
  );

  const badBio = clone(model);
  badBio.bio += "（臆造逸闻）";
  assert.throws(
    () => River.validateProfile(badBio, person),
    error => isAssertionError(error, /derived from real statistics|bio/)
  );
});

function withReadOnlySvgClassName(doc) {
  doc.createElementNS = function (ns, tag) {
    const el = new FakeElement(tag, doc);
    let classValue = "";
    el.namespaceURI = ns;
    Object.defineProperty(el, "className", {
      configurable: true,
      enumerable: true,
      get() { return { baseVal: classValue, animVal: classValue }; },
      set() { throw new TypeError("SVGElement.className is read-only"); }
    });
    el.setAttribute = function (name, value) {
      const text = String(value);
      el.attrs[name] = text;
      if (name === "id") el.id = text;
      if (name === "class") {
        classValue = text;
        el.classList.values = new Set(text.split(/\s+/).filter(Boolean));
      }
      if (name.indexOf("data-") === 0) {
        const key = name.slice(5).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
        el.dataset[key] = text;
      }
    };
    el.getAttribute = function (name) {
      if (name === "class") return classValue || null;
      if (name === "id") return el.id || null;
      return Object.prototype.hasOwnProperty.call(el.attrs, name) ? el.attrs[name] : null;
    };
    return el;
  };
  return doc;
}

function createReadOnlyRiverDom(width, height) {
  const doc = withReadOnlySvgClassName(new FakeDocument());
  const section = doc.createElement("section");
  section.id = "river";
  section.className = "screen";
  doc.body.appendChild(section);
  const stage = doc.createElement("div");
  stage.className = "river-stage";
  section.appendChild(stage);
  const main = doc.createElement("div");
  main.className = "river-main";
  main.id = "river-main";
  main.clientWidth = width;
  main.clientHeight = height;
  stage.appendChild(main);
  const svg = doc.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("id", "river-svg");
  svg.setAttribute("class", "river-svg");
  main.appendChild(svg);
  const cards = doc.createElement("div");
  cards.id = "river-cards";
  cards.className = "river-cards";
  main.appendChild(cards);
  const toggle = doc.createElement("div");
  toggle.className = "river-toggle";
  const viewRiver = doc.createElement("button");
  viewRiver.id = "view-river";
  viewRiver.className = "active";
  const viewLife = doc.createElement("button");
  viewLife.id = "view-life";
  toggle.appendChild(viewRiver);
  toggle.appendChild(viewLife);
  main.appendChild(toggle);
  const side = doc.createElement("aside");
  side.id = "river-side";
  side.className = "river-side";
  stage.appendChild(side);
  return { doc, section, stage, main, svg, cards, side, viewRiver, viewLife };
}

test("回归：只读 SVGElement.className 下 ensureRiverShell 用 setAttribute 写入 river-svg", () => {
  const doc = withReadOnlySvgClassName(new FakeDocument());
  const container = doc.createElement("section");
  container.id = "river";
  doc.body.appendChild(container);
  const stage = River.ensureRiverShell(doc, container);
  assert.ok(stage, "shell stage created");
  const svg = container.querySelector("#river-svg");
  assert.ok(svg, "shell svg created");
  assert.equal(svg.namespaceURI, "http://www.w3.org/2000/svg");
  assert.equal(svg.getAttribute("class"), "river-svg");
  assert.equal(svg.classList.contains("river-svg"), true);
  assert.throws(() => { svg.className = "mutated"; }, TypeError,
    "read-only className setter rejects direct assignment");
  assert.equal(svg.getAttribute("class"), "river-svg", "class attribute unchanged after rejected write");
});

test("回归：只读 SVGElement.className 下双视图全部 SVG 节点仅用 setAttribute 写 class", () => {
  const data = loadRiver();
  const dom = createReadOnlyRiverDom(1200, 800);
  const state = {
    river: {
      view: "river", scope: "all", mode: "overview",
      circle: null, cycle: null, person: null, personId: null,
      deepRead: false, spot: null, sankey: null
    }
  };
  assert.doesNotThrow(() => River.renderRiverCanvas({
    document: dom.doc, root: dom.stage, state, river: data, width: 1200, height: 800
  }));
  assert.equal(dom.svg.getAttribute("class").includes("river-svg"), true);
  const patterns = dom.svg.querySelectorAll("pattern");
  assert.equal(patterns.length, 6, "six patterns rendered");
  assert.equal(dom.svg.querySelectorAll(".river-dot").length, data.persons.length);
  const firstDot = dom.svg.querySelectorAll(".river-dot")[0];
  assert.ok(firstDot.getAttribute("class").includes("river-dot"));
  assert.throws(() => { firstDot.className = "mutated"; }, TypeError,
    "child SVGElement className is read-only");
  assert.equal(firstDot.getAttribute("class").includes("river-dot"), true,
    "child class attribute unchanged after rejected write");
  const allNodes = [dom.svg].concat(dom.svg.querySelectorAll("*"));
  allNodes.forEach(node => {
    assert.equal(node.namespaceURI, "http://www.w3.org/2000/svg",
      `svg namespace for ${node.tagName}`);
  });

  assert.doesNotThrow(() => River.renderLifeline({
    document: dom.doc, root: dom.stage, main: dom.main, side: dom.side,
    svg: dom.svg, state, river: data, width: 1200, height: 800
  }));
  const lifeRows = dom.svg.querySelectorAll(".life-row");
  assert.equal(lifeRows.length, 48, "48 life rows rendered");
  assert.ok(lifeRows[0].getAttribute("class").includes("life-row"));
  assert.throws(() => { lifeRows[0].className = "mutated"; }, TypeError,
    "life SVGElement className is read-only");
  assert.equal(lifeRows[0].getAttribute("class").includes("life-row"), true,
    "life row class attribute unchanged after rejected write");
  const lifeNodes = [dom.svg].concat(dom.svg.querySelectorAll("*"));
  lifeNodes.forEach(node => {
    assert.equal(node.namespaceURI, "http://www.w3.org/2000/svg",
      `life svg namespace for ${node.tagName}`);
  });
});

test("回归：只读 SVGElement.className 下画布补齐缺失的 river-svg 类且不改直写 className", () => {
  const data = loadRiver();
  const dom = createReadOnlyRiverDom(1200, 800);
  dom.svg.setAttribute("class", "other-class");
  const state = {
    river: {
      view: "river", scope: "all", mode: "overview",
      circle: null, cycle: null, person: null, personId: null, deepRead: false
    }
  };
  assert.doesNotThrow(() => River.renderRiverCanvas({
    document: dom.doc, root: dom.stage, state, river: data, width: 1200, height: 800
  }));
  const classAttr = dom.svg.getAttribute("class");
  assert.ok(classAttr.split(/\s+/).includes("other-class"), "existing class preserved");
  assert.ok(classAttr.split(/\s+/).includes("river-svg"), "missing river-svg class added");
  assert.throws(() => { dom.svg.className = "mutated"; }, TypeError);
  assert.equal(dom.svg.getAttribute("class"), classAttr);
});
