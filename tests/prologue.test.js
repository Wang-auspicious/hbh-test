"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const Prologue = require("../web/screens/prologue.js");

function loadOverview() {
  const file = path.join(__dirname, "..", "web", "data", "hbh_overview_data.js");
  const context = {};
  vm.runInNewContext(fs.readFileSync(file, "utf8"), context, { filename: file });
  return context.HBH_OVERVIEW;
}

function validateLayout(layout, width) {
  assert.equal(typeof layout, "object", "布局输出必须为对象");
  assert.ok(Number.isFinite(width) && width > 0, "视口宽必须为正数");
  const expectedColumns = width <= 900 ? 1 : 2;
  assert.equal(layout.columns, expectedColumns, `宽度 ${width} 列数不符`);
  assert.equal(layout.columnCount, expectedColumns, `宽度 ${width} columnCount 不符`);
  const expectedZoom = width > 900 && width < 1118 ? width / 1118 : 1;
  assert.ok(Math.abs(layout.zoom - expectedZoom) < 1e-12,
    `宽度 ${width} zoom 应为 ${expectedZoom}`);
  assert.equal(layout.baseWidth, 1118);
  assert.equal(layout.gap, 66);
  assert.equal(layout.padding, 60);
  assert.equal(layout.leftWidth, 392);
  assert.equal(layout.portraitHeight, 524);
  assert.equal(layout.rightWidth, 540);
  assert.equal(layout.scroll, expectedColumns === 1);
}

function validatePrologueMarkup(html, model, css) {
  assert.equal(typeof html, "string", "卷首标记必须为字符串");
  assert.ok(html.length > 0, "卷首标记不能为空");
  assert.ok(css.includes(".pro-wrap{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding:0 60px;overflow:auto}"),
    "全屏居中与 60px 水平内边距缺失");
  assert.ok(css.includes("gap:66px;width:1118px"), "66px 列距与 1118px 基准宽缺失");
  assert.ok(css.includes(".pro-left{position:relative;flex:0 0 392px;width:392px}"),
    "左列 392px 缺失");
  assert.ok(css.includes("width:392px;height:524px;padding:14px"),
    "392×524 肖像框与 14px 内边距缺失");
  assert.ok(css.includes(".pro-right{width:540px;flex:0 0 540px"),
    "右列 540px 缺失");
  assert.ok(css.includes("object-position:center 12%"), "肖像裁切中心 12% 缺失");
  assert.ok(css.includes("filter:grayscale(1) sepia(.16) contrast(1.04)"),
    "肖像黑白微棕做旧滤镜缺失");
  assert.ok(css.includes("radial-gradient(ellipse at 50% 42%,rgba(35,28,18,0) 48%,rgba(35,28,18,.34) 100%)"),
    "肖像柔和暗角缺失");
  assert.ok(css.includes(".pro-seal-main{position:absolute;right:42px;top:44px;width:58px;height:58px;transform:rotate(2deg)"),
    "右上 42/44 旋转 2° 58×58 阳文印缺失");
  assert.ok(css.includes(".pro-seal-frame{position:absolute;right:-13px;bottom:34px;width:52px;height:64px;transform:rotate(-3deg)"),
    "外缘突出 13px 旋转 -3° 52×64 阴文印缺失");
  assert.ok(css.includes(".pro-cap{text-align:center;font-size:11px"), "11px 图注缺失");
  assert.ok(css.includes(".pro-right>*{opacity:0;transform:translateY(22px);animation:proRise .7s forwards}"),
    "22px 上浮入场缺失");
  Prologue.DELAYS.forEach((delay, index) => {
    const rule = `.pro-right>*:nth-child(${index + 1}){animation-delay:${delay.toFixed(2)}s}`;
    assert.ok(css.includes(rule), `八层错峰延迟缺失: ${rule}`);
  });
  assert.ok(css.includes(".pro-eyebrow{font-size:12.5px;letter-spacing:.42em"),
    "眉题 12.5px/0.42em 缺失");
  assert.ok(css.includes(".pro-title{margin:0;font-size:88px"), "88px 标题缺失");
  assert.ok(css.includes(".pro-dates .line{height:1px;width:40px"), "40px 渐隐细线缺失");
  assert.ok(css.includes(".pro-meta{display:grid;grid-template-columns:1fr 1fr"),
    "2×2 元信息格缺失");
  assert.ok(css.includes("border-left:2px solid var(--red"), "元信息左 2px 朱砂竖线缺失");
  assert.ok(css.includes(".pro-bio{text-align:justify"), "简介两端对齐缺失");
  assert.ok(css.includes(".pro-quote{margin:0;padding-left:14px;border-left:3px solid var(--red"),
    "引文左 3px 朱砂竖线缺失");
  assert.ok(css.includes("@media(max-width:900px)") && css.includes("flex-direction:column"),
    "≤900px 单列规则缺失");

  assert.ok(html.includes('class="seal pro-seal-main"') && html.includes(">浑厚华滋<"),
    "阳文印浑厚华滋缺失");
  assert.ok(html.includes('class="seal pro-seal-frame"') && html.includes(">宾虹<"),
    "阴文印宾虹缺失");
  assert.equal((html.match(/class="seal pro-seal-/g) || []).length, 2, "双印数量必须恰为 2");
  assert.ok(html.includes('src="../assets/portraits/hbh_portrait.png"'),
    "晚年肖像资源路径缺失");
  assert.ok(html.includes('alt="黄宾虹晚年留影"'), "肖像替代文字缺失");
  assert.ok(html.includes('class="pro-cap">黄宾虹晚年留影<'), "图注黄宾虹晚年留影缺失");
  assert.ok(html.includes("object-position:center 12%"), "肖像内联裁切位置不符");

  const layerNumbers = Array.from(html.matchAll(/data-layer="(\d+)"/g))
    .map(match => Number(match[1]));
  assert.deepEqual(layerNumbers, [1, 2, 3, 4, 5, 6, 7, 8], "八层文字必须按 1–8 顺序各一次");
  const rightMatch = html.match(/<div class="pro-right">([\s\S]*?)<\/div><\/div><\/div>$/);
  assert.ok(rightMatch, "缺少右列八层容器");
  assert.equal((rightMatch[1].match(/data-layer="/g) || []).length, 8,
    "右列直接子层必须恰为 8 层");

  assert.ok(html.includes("年谱数字人文 · 卷首"), "眉题文案缺失");
  assert.ok(html.includes('<span class="red">黄</span>宾虹'), "标题黄朱砂/宾虹浓墨缺失");
  assert.ok(html.includes("一八六五 — 一九五五"), "生卒年缺失");
  assert.ok(html.includes('class="line"'), "生卒渐隐细线缺失");
  assert.ok(html.includes("浙江金华生 · 安徽歙县籍"), "籍贯缺失");
  ["山水画家", "金石学者", "美术史家", "鉴藏家"].forEach(role => {
    assert.ok(html.includes(`<span>${role}</span>`), `身份缺失: ${role}`);
  });
  ["本名", "质 · 字朴存", "号", "宾虹 · 别署予向、虹叟", "画论", "五笔七墨", "并称", "南黄北齐"]
    .forEach(text => assert.ok(html.includes(text), `元信息缺失: ${text}`));
  assert.equal((html.match(/class="pro-meta"[\s\S]*?<div><b>/g) || []).length, 1,
    "元信息容器缺失");
  const metaBlock = html.match(/<div class="pro-meta" data-layer="5">([\s\S]*?)<\/div><\/div>/);
  assert.ok(metaBlock, "元信息块缺失");
  assert.equal((metaBlock[1].match(/<div><b>/g) || []).length, 4, "元信息必须为 2×2 四格");
  const emTexts = Array.from(html.matchAll(/<em>([^<]*)<\/em>/g)).map(match => match[1]);
  assert.deepEqual(emTexts, ["山水画一代宗师", "四卷"], "简介朱砂重点标注不符");
  assert.ok(html.includes("中华大地，无山不美，无水不秀。"), "引文内容缺失");
  assert.ok(html.includes("—— 黄宾虹"), "引文署名缺失");
  assert.ok(html.includes("启卷 入「生命舆图」▸"), "主按钮文案缺失");
  assert.ok(html.includes("或移鼠标至屏幕顶端，择卷而读"), "旁注缺失");
  assert.ok(html.includes('id="enter-map"'), "启卷按钮 id 缺失");

  assert.ok(model && model.portrait && model.seals && Array.isArray(model.layers));
  assert.equal(model.layers.length, 8, "模型八层数量不符");
  assert.deepEqual(model.layers.map(layer => layer.delay), Prologue.DELAYS);
  validateLayout(model.layout, model.layout.width);
}

class FakeClassList {
  constructor(initial) {
    this.values = new Set(initial || []);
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
    return !!force;
  }
}

class FakeElement {
  constructor(tagName, id, classes) {
    this.tagName = String(tagName || "div").toUpperCase();
    this.nodeType = 1;
    this.id = id || "";
    this.classList = new FakeClassList(classes);
    this.attrs = Object.create(null);
    this.style = Object.create(null);
    this.listeners = Object.create(null);
    this.innerHTML = "";
    this.textContent = "";
  }
  addEventListener(type, handler) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(handler);
  }
  removeEventListener(type, handler) {
    const list = this.listeners[type] || [];
    const index = list.indexOf(handler);
    if (index !== -1) list.splice(index, 1);
  }
  dispatch(type, event) {
    const list = (this.listeners[type] || []).slice();
    list.forEach(handler => handler(event || {}));
  }
  setAttribute(name, value) {
    this.attrs[name] = String(value);
  }
  getAttribute(name) {
    return Object.prototype.hasOwnProperty.call(this.attrs, name)
      ? this.attrs[name] : null;
  }
  querySelector(selector) {
    if (selector === "#enter-map") return this.enterMapButton || null;
    if (selector === ".pro-cols") return this.colsElement || null;
    if (selector === ".pro-wrap") return this.wrapElement || null;
    return null;
  }
}

class FakeDocument {
  constructor() {
    this.defaultView = null;
    this.headChildren = [];
    this.listeners = Object.create(null);
    this.prologue = new FakeElement("section", "prologue", ["screen", "active"]);
    this.map = new FakeElement("section", "map", ["screen"]);
    this.button = new FakeElement("button", "enter-map");
    this.cols = new FakeElement("div", "", ["pro-cols"]);
    this.wrap = new FakeElement("div", "", ["pro-wrap"]);
    this.prologue.enterMapButton = this.button;
    this.prologue.colsElement = this.cols;
    this.prologue.wrapElement = this.wrap;
    this.cols.enterMapButton = this.button;
    this.cols.colsElement = this.cols;
    this.cols.wrapElement = this.wrap;
    this.head = {
      appendChild: child => {
        this.headChildren.push(child);
        return child;
      }
    };
  }
  createElement(tag) {
    const element = new FakeElement(tag);
    element.ownerDocument = this;
    return element;
  }
  getElementById(id) {
    return this.headChildren.find(child => child.id === id) || null;
  }
  querySelector(selector) {
    if (selector === "#prologue") return this.prologue;
    if (selector === "#enter-map") return this.button;
    if (selector === ".pro-cols") return this.cols;
    if (selector === ".pro-wrap") return this.wrap;
    if (selector === ".screen.active") {
      if (this.prologue.classList.contains("active")) return this.prologue;
      if (this.map.classList.contains("active")) return this.map;
      return null;
    }
    return null;
  }
  querySelectorAll(selector) {
    if (selector === ".screen") return [this.prologue, this.map];
    return [];
  }
  addEventListener(type, handler) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(handler);
  }
  removeEventListener(type, handler) {
    const list = this.listeners[type] || [];
    const index = list.indexOf(handler);
    if (index !== -1) list.splice(index, 1);
  }
  dispatch(type, event) {
    const list = (this.listeners[type] || []).slice();
    list.forEach(handler => handler(event || {}));
  }
}

function resetScreens(doc) {
  doc.prologue.classList.add("active");
  doc.map.classList.remove("active");
}

test("renderPrologue 据概览绘制肖像、双印与八层文字", () => {
  const overview = loadOverview();
  const html = Prologue.renderPrologue(overview, { width: 1440 });
  const model = Prologue.buildPrologueModel(overview, { width: 1440 });
  validatePrologueMarkup(html, model, Prologue.PROLOGUE_CSS);
  assert.equal(model.version, overview.meta.version);
  assert.equal(model.metrics.persons, overview.meta.metrics.persons);
  assert.equal(model.metrics.interactions, overview.meta.metrics.interactions);
  assert.ok(html.includes(`data-version="${overview.meta.version}"`), "概览版本未写入卷首");
  assert.ok(html.includes(`data-persons="${overview.meta.metrics.persons}"`), "概览人数未写入卷首");
  assert.ok(html.includes(`data-interactions="${overview.meta.metrics.interactions}"`), "概览往来数未写入卷首");
  assert.ok(html.includes(`data-layout-mode="dual"`), "1440 应为原尺寸双列");
  assert.deepEqual(
    Array.from(html.matchAll(/data-layer="(\d+)"/g)).map(m => Number(m[1])),
    [1, 2, 3, 4, 5, 6, 7, 8]
  );
});

test("AC-16 四宽布局列数为 2/2/2/1 且 901–1117 统一 zoom=W/1118", () => {
  const cases = [[1440, 2], [1100, 2], [901, 2], [900, 1]];
  for (const [width, columns] of cases) {
    const layout = Prologue.layoutPrologue(width);
    validateLayout(layout, width);
    assert.equal(layout.columns, columns);
  }
  assert.ok(Math.abs(Prologue.layoutPrologue(1100).zoom - 1100 / 1118) < 1e-12);
  assert.ok(Math.abs(Prologue.layoutPrologue(901).zoom - 901 / 1118) < 1e-12);
  assert.equal(Prologue.layoutPrologue(1118).zoom, 1);
  assert.equal(Prologue.layoutPrologue(1118).columns, 2);
  assert.equal(Prologue.layoutPrologue(1117).columns, 2);
  assert.ok(Math.abs(Prologue.layoutPrologue(1117).zoom - 1117 / 1118) < 1e-12);
  assert.equal(Prologue.layoutPrologue(900).zoom, 1);
  assert.equal(Prologue.layoutPrologue(900).scroll, true);
});

test("layoutPrologue 应用 DOM zoom 与列数属性", () => {
  const doc = new FakeDocument();
  const layout = Prologue.layoutPrologue(1100, { document: doc, root: doc.prologue });
  assert.equal(layout.columns, 2);
  assert.equal(doc.cols.style.zoom, String(1100 / 1118));
  assert.equal(doc.cols.getAttribute("data-columns"), "2");
  assert.equal(doc.cols.getAttribute("data-zoom"), String(1100 / 1118));
  assert.equal(doc.wrap.style.overflowY, "auto");

  const narrow = Prologue.layoutPrologue(900, { document: doc, root: doc.prologue });
  assert.equal(narrow.columns, 1);
  assert.equal(doc.cols.style.zoom, "1");
  assert.equal(doc.cols.getAttribute("data-columns"), "1");
  assert.equal(doc.wrap.getAttribute("data-scroll"), "vertical");
});

test("renderPrologue 挂载 DOM、注入样式并绑定启卷按钮进入 #map", () => {
  const overview = loadOverview();
  const doc = new FakeDocument();
  const location = { hash: "#prologue" };
  const events = [];
  const mounted = Prologue.renderPrologue(overview, {
    document: doc,
    root: doc.prologue,
    width: 1440,
    location,
    onOpenMap: detail => events.push(detail)
  });
  assert.equal(typeof mounted, "object");
  assert.ok(doc.headChildren.some(child => child.id === "hbh-prologue-style"), "样式未注入");
  assert.ok(doc.prologue.innerHTML.includes("启卷 入「生命舆图」▸"));
  assert.equal(mounted.layers.length, 8);
  assert.equal(mounted.portrait.src, "../assets/portraits/hbh_portrait.png");
  assert.equal(mounted.seals.main.text, "浑厚华滋");
  assert.equal(mounted.seals.frame.text, "宾虹");

  let prevented = false;
  doc.button.dispatch("click", { preventDefault() { prevented = true; } });
  assert.equal(prevented, true, "按钮点击应阻止默认行为");
  assert.equal(doc.map.classList.contains("active"), true, "#map 未激活");
  assert.equal(doc.prologue.classList.contains("active"), false, "#prologue 未隐藏");
  assert.equal(location.hash, "#map", "未进入 #map");
  assert.equal(events.length, 1);
  assert.equal(events[0].screen, "map");
  assert.equal(events[0].source, "click");
  mounted.destroy();
});

test("openMap 支持 Enter 进入第一屏，忽略可编辑态、组字与已离卷首", () => {
  const doc = new FakeDocument();
  doc.prologue.enterMapButton = doc.button;
  const location = { hash: "#prologue" };
  const state = { screen: "prologue" };
  const opened = [];
  const binding = Prologue.openMap({
    root: doc.prologue,
    document: doc,
    button: doc.button,
    keyTarget: doc,
    state,
    location,
    onOpenMap: detail => opened.push(detail)
  });
  resetScreens(doc);
  state.screen = "prologue";
  location.hash = "#prologue";

  let prevented = false;
  const entered = { key: "Enter", target: { tagName: "BODY" }, preventDefault() { prevented = true; } };
  const handled = binding.handleKey(entered);
  assert.equal(handled, true);
  assert.equal(prevented, true);
  assert.equal(doc.map.classList.contains("active"), true);
  assert.equal(location.hash, "#map");
  assert.equal(opened.length, 1);
  assert.equal(opened[0].source, "key");

  resetScreens(doc);
  state.screen = "prologue";
  location.hash = "#prologue";
  const inputEvent = { key: "Enter", target: { tagName: "INPUT" }, preventDefault() {} };
  assert.equal(binding.handleKey(inputEvent), false, "输入框 Enter 不应启卷");
  const editableEvent = {
    key: "Enter",
    target: { tagName: "DIV", isContentEditable: true },
    preventDefault() {}
  };
  assert.equal(binding.handleKey(editableEvent), false, "可编辑区 Enter 不应启卷");
  const composingEvent = {
    key: "Enter",
    isComposing: true,
    target: { tagName: "BODY" },
    preventDefault() {}
  };
  assert.equal(binding.handleKey(composingEvent), false, "输入法组字 Enter 不应启卷");
  state.screen = "map";
  const awayEvent = { key: "Enter", target: { tagName: "BODY" }, preventDefault() {} };
  assert.equal(binding.handleKey(awayEvent), false, "非卷首 Enter 不应触发启卷");
  assert.equal(opened.length, 1);
  binding.destroy();
});

test("openMap 通过真实 keydown 监听触发启卷并在销毁后解绑", () => {
  const doc = new FakeDocument();
  const location = { hash: "#prologue" };
  const binding = Prologue.openMap({
    root: doc.prologue,
    document: doc,
    button: doc.button,
    documentOverride: doc,
    location
  });
  // keyTarget 默认使用 doc（defaultView 为空），直接派发 keydown
  doc.dispatch("keydown", {
    key: "Enter",
    target: { tagName: "BODY" },
    preventDefault() {}
  });
  assert.equal(doc.map.classList.contains("active"), true);
  assert.equal(location.hash, "#map");
  binding.destroy();
  resetScreens(doc);
  location.hash = "#prologue";
  doc.dispatch("keydown", {
    key: "Enter",
    target: { tagName: "BODY" },
    preventDefault() {}
  });
  assert.equal(doc.map.classList.contains("active"), false, "destroy 后 keydown 仍被响应");
});

test("反例：篡改八层/布局/间距输出违反冻结不变量时独立校验器抛出 AssertionError", () => {
  const overview = loadOverview();
  const html = Prologue.renderPrologue(overview, { width: 1440 });
  const model = Prologue.buildPrologueModel(overview, { width: 1440 });
  assert.doesNotThrow(() => validatePrologueMarkup(html, model, Prologue.PROLOGUE_CSS));

  const missingLayer = html.replace(' data-layer="8"', "");
  assert.notEqual(missingLayer, html);
  assert.throws(
    () => validatePrologueMarkup(missingLayer, model, Prologue.PROLOGUE_CSS),
    error => !!error && error.name === "AssertionError" && error.code === "ERR_ASSERTION"
  );

  const wrongLayout = Object.assign({}, model.layout, { columns: 1, columnCount: 1 });
  assert.throws(
    () => validateLayout(wrongLayout, 1440),
    error => !!error && error.name === "AssertionError"
  );

  const wrongDelayCss = Prologue.PROLOGUE_CSS.replace(
    ".pro-right>*:nth-child(8){animation-delay:0.60s}",
    ".pro-right>*:nth-child(8){animation-delay:1.80s}"
  );
  assert.notEqual(wrongDelayCss, Prologue.PROLOGUE_CSS);
  assert.throws(
    () => validatePrologueMarkup(html, model, wrongDelayCss),
    error => !!error && error.name === "AssertionError"
  );

  const wrongGapCss = Prologue.PROLOGUE_CSS.replace("gap:66px", "gap:20px");
  assert.throws(
    () => validatePrologueMarkup(html, model, wrongGapCss),
    error => !!error && error.name === "AssertionError"
  );
});
