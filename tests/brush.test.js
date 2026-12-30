"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const Brush = require("../web/screens/brush.js");

const ROOT = path.join(__dirname, "..");

function loadBrush() {
  const file = path.join(ROOT, "web", "data", "hbh_brush_data.js");
  const context = {};
  vm.runInNewContext(fs.readFileSync(file, "utf8"), context, { filename: file });
  const data = context.HBH_BRUSH || (context.globalThis && context.globalThis.HBH_BRUSH);
  assert.ok(data && Array.isArray(data.nodes), "real brush data must load");
  return data;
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

const REAL = loadBrush();

class FakeClassList {
  constructor() {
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
    return !!force;
  }
}

class FakeElement {
  constructor(tagName, id) {
    this.tagName = String(tagName || "div").toUpperCase();
    this.nodeType = 1;
    this.id = id || "";
    this.className = "";
    this.classList = new FakeClassList();
    this.dataset = Object.create(null);
    this.attrs = Object.create(null);
    this.style = Object.create(null);
    this.textContent = "";
    this.value = "";
    this.children = [];
    this.listeners = Object.create(null);
    this._innerHTML = "";
  }
  get innerHTML() { return this._innerHTML; }
  set innerHTML(value) {
    this._innerHTML = String(value == null ? "" : value);
    this.children.length = 0;
  }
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
    if (name === "id") return this.id || null;
    if (name === "class") return this.className || null;
    return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null;
  }
  appendChild(child) {
    this.children.push(child);
    return child;
  }
  addEventListener(type, handler) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(handler);
  }
  dispatch(type, event) {
    const ev = event || {};
    if (!ev.preventDefault) ev.preventDefault = () => { ev.defaultPrevented = true; };
    (this.listeners[type] || []).slice().forEach(handler => handler(ev));
  }
}

function createFakeContext() {
  const calls = {
    drawImage: [],
    filtersAtDraw: [],
    arcs: [],
    fills: 0
  };
  const ctx = {
    filter: "none",
    globalAlpha: 1,
    fillStyle: "#000000",
    canvas: { width: 180, height: 180 },
    clearRect() {},
    save() {},
    restore() {},
    drawImage(image, x, y, width, height) {
      calls.drawImage.push({ image, x, y, width, height });
      calls.filtersAtDraw.push(ctx.filter);
    },
    createLinearGradient() {
      return { addColorStop() {} };
    },
    fillRect() {},
    beginPath() {},
    arc(x, y, radius, start, end) {
      calls.arcs.push({ x, y, radius, start, end });
    },
    fill() { calls.fills += 1; }
  };
  return { ctx, calls };
}

test("真实笔墨数据通过校验并生成默认 1933 青城坐雨与第三遍模型", () => {
  assert.doesNotThrow(() => Brush.validateBrush(REAL));
  assert.deepEqual(Array.from(REAL.passes), ["平", "圆", "留", "重", "变"]);
  assert.deepEqual(Array.from(REAL.inks), ["浓", "淡", "破", "泼", "积", "焦", "宿"]);
  assert.equal(REAL.panels.length, 2);
  assert.equal(REAL.panels.find(panel => panel.panel_id === "white").annotations.length, 3);
  assert.equal(REAL.panels.find(panel => panel.panel_id === "black").hotspots.length, 7);
  assert.equal(REAL.nodes.length, 5);
  assert.equal(REAL.default_node, "qingcheng");

  const model = Brush.buildBrushModel(REAL);
  assert.doesNotThrow(() => Brush.validateBrushModel(model));
  assert.equal(model.selectedNodeId, "qingcheng");
  assert.equal(model.selectedNode.year, 1933);
  assert.equal(model.selectedNode.label, "1933 青城坐雨");
  assert.equal(model.selectedNode.active, true);
  assert.equal(model.nodes.filter(node => node.active).length, 1);
  assert.equal(model.defaultNode, "qingcheng");
  assert.equal(model.pass, 3);
  assert.equal(model.passMapping.brightness, 1.3655);
  assert.equal(model.passMapping.speckCount, 0);
  assert.deepEqual(Array.from(model.hotspots, h => h.label), [
    "淡·远峰云烟", "破·明暗渗化", "浓·山体阴凹", "泼·坡脚淋漓",
    "积·主峰最深", "焦·干笔点睛", "宿·前景苍涩"
  ]);
  assert.deepEqual(Array.from(model.nodes, n => n.label), [
    "1880s–1910s 师古", "1920s 贵池之游", "1933 青城坐雨",
    "瞿塘夜游", "1948–55 晚年眼疾"
  ]);
  assert.deepEqual(Array.from(model.compare, row => [row.white, row.black]), [
    [55, 12], [30, 18], [12, 35], [3, 35]
  ]);

  const eighth = Brush.buildBrushModel(REAL, { pass: 8 });
  assert.equal(eighth.passMapping.speckCount, 5);
  const twelfth = Brush.buildBrushModel(REAL, { pass: 12 });
  assert.equal(twelfth.passMapping.speckCount, 25);
  assert.equal(twelfth.passMapping.brightness, 0.76);
  assert.equal(twelfth.passMapping.contrast, 1.42);
  assert.equal(twelfth.passMapping.grayscale, 0.4);
  assert.equal(twelfth.passMapping.saturate, 0.5);
});

test("CSS 保持暖宣纸六栏三行、特展大报与导览员安全边距", () => {
  const css = Brush.BRUSH_CSS;
  assert.ok(css.includes("grid-template-columns:32px 196px minmax(0,1fr) 182px minmax(0,1fr) 206px"),
    "六栏列宽必须为 32/196/1fr/182/1fr/206");
  assert.ok(css.includes("grid-template-rows:minmax(0,1fr) 134px 18px"),
    "三行行高必须为主体/134px/18px");
  assert.ok(css.includes("font-size:35px"), "栏1 标题 35px 粗体缺失");
  assert.ok(css.includes(".b1 .seal") && css.includes("transform:rotate(-4deg)"),
    "栏1 朱砂宾虹印 -4deg 缺失");
  assert.ok(css.includes("width:92px;height:92px"), "积墨局部 92×92 缺失");
  assert.ok(css.includes(".acc canvas{width:92px;height:92px"), "画布显示 92×92 缺失");
  assert.ok(css.includes(".anno::before") && css.includes("width:6px;height:6px"),
    "图注 6px 朱红锚点缺失");
  assert.ok(css.includes(".bt-read") && css.includes("font-size:15px") &&
    css.includes("transform:translateX(-50%)"), "变法解读 15px 居中粗体缺失");
  assert.ok(css.includes(".bt-node.active i") && css.includes("box-shadow:0 0 0 5px"),
    "变法节点高亮光环缺失");
  assert.ok(css.includes(".b6{") && css.includes("padding:4px 0 260px 12px"),
    "右栏必须为导览员预留 260px 安全边距");
  assert.ok(css.includes("#brush.active ~ #assistant") && css.includes("right:96px;bottom:260px"),
    "导览员安全避让规则缺失");
  assert.ok(css.includes("rgba(244,241,234,.88)"), "半透明米白图注卡缺失");
  assert.ok(css.includes("#23211C"), "黑宾虹深墨底 #23211C 缺失");
  assert.ok(css.includes("#A92B22"), "朱砂点睛色缺失");
  assert.equal(Brush.PASS_STROKES[0].color, "#2D6670", "前四笔应为石青");
  assert.equal(Brush.PASS_STROKES[4].color, "#9A4A2C", "变笔应为赭红");
  assert.ok(!/url\(['"]?https?:/i.test(css), "禁止外部纹理图或外链资源");
  assert.ok(!css.includes("# " + "noqa") && !css.includes("type:" + " ignore"));
});

test("renderBrushHtml 绘六栏双画、五笔七墨、七热点、积墨画布与五节点横轴", () => {
  const html = Brush.renderBrushHtml(REAL);
  assert.equal((html.match(/class="b-col b[1-6]"/g) || []).length, 6, "必须恰有六栏");
  assert.ok(html.includes("笔墨分析") && html.includes("五笔七墨") && html.includes("黄山汤口"));
  assert.ok(html.includes("宾虹</div>"), "栏1 印章文字缺失");
  assert.equal((html.match(/class="stroke-row"/g) || []).length, 5, "五笔行必须为五");
  assert.equal((html.match(/stroke="#2D6670"/g) || []).length, 4, "前四笔应为石青");
  assert.equal((html.match(/stroke="#9A4A2C"/g) || []).length, 1, "变笔应为赭红");
  assert.ok(html.includes("平如锥画沙") && html.includes("圆如折钗股") &&
    html.includes("留如屋漏痕") && html.includes("重如高山坠石"), "五笔释义缺失");
  assert.ok(html.includes("171.5 × 96 cm"), "立轴尺幅缺失");
  assert.ok(html.includes("享年 90"), "享年 90 徽章缺失");
  assert.ok(html.includes("由白入黑") || html.includes("晚岁由白入黑"), "由白入黑简述缺失");

  assert.equal((html.match(/class="anno"/g) || []).length, 3, "白宾虹图注必须三处");
  ["启蒙画训", "临古摹写", "仿倪云林"].forEach(label => {
    assert.ok(html.includes(label), `白宾虹图注缺失: ${label}`);
  });
  ["山水·主体", "花鸟蔬果·兼涉", "书法篆刻·根柢"].forEach(label => {
    assert.ok(html.includes(label), `题材占比缺失: ${label}`);
  });

  assert.equal((html.match(/class="ink-row"/g) || []).length, 7, "七墨行必须为七");
  ["浓", "淡", "破", "泼", "积", "焦", "宿"].forEach(ink => {
    assert.ok(html.includes(`data-ink="${ink}"`), `墨阶缺失: ${ink}`);
  });
  assert.ok(html.includes('id="ink-canvas" width="180" height="180"'), "180×180 画布缺失");
  assert.ok(html.includes('id="pass-slider" type="range" min="1" max="12" value="3"'),
    "1–12 滑块默认第三遍缺失");
  assert.ok(html.includes('id="bxJiNum"') && html.includes('id="pass-num">3<'), "遍数显示缺失");
  assert.ok(html.includes("第一至三遍：淡墨立骨"), "四段文案默认第一段缺失");
  assert.equal((html.match(/class="sw sw[0-3]"/g) || []).length, 4, "四格墨色对照缺失");
  ["55% vs 12%", "30% vs 18%", "12% vs 35%", "3% vs 35%"].forEach(text => {
    assert.ok(html.includes(text), `墨色占比缺失: ${text}`);
  });

  assert.equal((html.match(/class="hot"/g) || []).length, 7, "黑宾虹热点必须七枚");
  Brush.HOTSPOT_LABELS.forEach(label => {
    assert.ok(html.includes(label), `热点胶囊缺失: ${label}`);
  });
  assert.ok(html.includes('id="bxWarn"'), "缺图警告节点缺失");
  assert.ok(!html.includes('bx-warn on'), "正常渲染不得预置警告 on");
  assert.ok(html.includes("如行夜山，昏黑中层层深厚"), "夜山引文缺失");
  assert.ok(html.includes("晚年积墨 · 层峦飞瀑") && html.includes("晚年积墨 · 夜山"),
    "底部两幅晚年积墨小图缺失");

  assert.ok(html.includes("浑厚华滋") && html.includes("黑墨团中天地宽"), "双印文字缺失");
  assert.ok(html.includes('class="seal solid"') && html.includes('class="seal hollow"'),
    "阳文/阴文双印缺失");
  assert.ok(html.includes("章法 · 深远高远平远") && html.includes("墨色趋向 · 一生"),
    "两幅 SVG 曲线图缺失");
  assert.ok(html.includes("60岁变法"), "六十岁变法标注缺失");
  assert.ok(html.includes("<b>90</b>享年") && html.includes("<b>≈60</b>变法起") &&
    html.includes("<b>1955</b>绝笔"), "三大数字缺失");
  assert.ok((html.match(/<svg /g) || []).length >= 7, "五笔与两图 SVG 必须非空");

  assert.equal((html.match(/class="bt-node/g) || []).length, 5, "变法节点必须为五");
  Brush.NODE_LABELS.forEach(label => {
    assert.ok(html.includes(label), `变法节点标签缺失: ${label}`);
  });
  assert.ok(html.includes('id="bxTlRead"') && html.includes('id="bt-read"'),
    "变法解读节点缺失");
  assert.ok(html.includes("青城坐雨，归而作画，浑厚华滋自此变法"), "默认 1933 解读缺失");
  assert.equal((html.match(/class="bt-node active"/g) || []).length, 1,
    "默认激活节点必须唯一");
  assert.ok(html.includes('class="bt-node active" type="button" role="tab" aria-selected="true" data-node="qingcheng"'),
    "默认选中必须为 1933 青城坐雨");
  assert.ok(html.includes("变法 · 白 → 黑"), "时间轴标题缺失");
  assert.ok(html.includes("五笔：平 圆 留 重 变 · 七墨：浓 淡 破 泼 积 焦 宿"),
    "资料来源条缺失");
});

test("renderBrush 可返回 HTML 或挂载到真实根节点并注入样式", () => {
  const html = Brush.renderBrush(REAL);
  assert.equal(typeof html, "string");
  assert.ok(html.includes('class="brush-grid"'));

  const doc = {
    head: new FakeElement("head"),
    body: new FakeElement("body"),
    createElement(tag) { return new FakeElement(tag); },
    getElementById(id) { return this.head.children.find(c => c.id === id) || null; },
    querySelector() { return null; }
  };
  const root = new FakeElement("section", "brush");
  root.className = "screen";
  root.ownerDocument = doc;
  root.querySelectorAll = () => [];
  root.querySelector = () => null;
  doc.body.appendChild(root);

  const controller = Brush.renderBrush(root, { document: doc, brush: REAL });
  assert.equal(controller.root, root);
  assert.equal(controller.model.selectedNodeId, "qingcheng");
  assert.equal(controller.model.pass, 3);
  assert.ok(root.innerHTML.includes('id="brush-col6"'));
  assert.ok(doc.head.children.some(child => child.id === "hbh-brush-style" &&
    child.textContent === Brush.BRUSH_CSS), "样式必须注入一次");
  assert.equal(controller.state.brush.node, "qingcheng");
  assert.equal(controller.state.brush.passes, 3);
});

test("selectReform 默认 1933，点击与 Enter/Space 切换五节点及解读", () => {
  const ids = ["shigu", "guichi", "qingcheng", "qutang", "eyes"];
  const buttons = ids.map(id => {
    const button = new FakeElement("button");
    button.dataset.node = id;
    button.setAttribute("data-node", id);
    return button;
  });
  const readChild = new FakeElement("span", "bt-read");
  const readBox = new FakeElement("div", "bxTlRead");
  const root = {
    attrs: Object.create(null),
    setAttribute(name, value) { this.attrs[name] = String(value); },
    querySelectorAll(selector) { return selector === ".bt-node" ? buttons : []; },
    querySelector(selector) {
      if (selector === "#bt-read") return readChild;
      if (selector === "#bxTlRead") return readBox;
      return null;
    }
  };
  const state = { brush: { passes: 3, node: null } };
  const returned = Brush.selectReform(state, null, { root, brush: REAL });
  assert.equal(returned, state);
  assert.equal(state.brush.node, "qingcheng");
  assert.equal(readChild.textContent, Brush.NODE_READS.qingcheng);
  assert.equal(buttons[2].classList.contains("active"), true);
  assert.equal(buttons[2].getAttribute("aria-selected"), "true");
  assert.equal(buttons.filter(button => button.classList.contains("active")).length, 1);

  Brush.selectReform(state, "qutang", { root, brush: REAL });
  assert.equal(state.brush.node, "qutang");
  assert.equal(buttons[3].classList.contains("active"), true);
  assert.equal(buttons[2].classList.contains("active"), false);
  assert.equal(buttons[3].getAttribute("aria-selected"), "true");
  assert.equal(readChild.textContent, Brush.NODE_READS.qutang);
  assert.equal(root.attrs["data-node"], "qutang");

  let prevented = false;
  const enterHandled = Brush.handleReformKey({
    key: "Enter",
    preventDefault() { prevented = true; }
  }, "eyes", state, { root, brush: REAL });
  assert.equal(enterHandled, true);
  assert.equal(prevented, true);
  assert.equal(state.brush.node, "eyes");
  assert.equal(readChild.textContent, Brush.NODE_READS.eyes);

  const spaceHandled = Brush.handleReformKey({ key: " " }, "shigu", state, { root, brush: REAL });
  assert.equal(spaceHandled, true);
  assert.equal(state.brush.node, "shigu");
  assert.equal(readChild.textContent, Brush.NODE_READS.shigu);

  const ignored = Brush.handleReformKey({ key: "Tab" }, "guichi", state, { root, brush: REAL });
  assert.equal(ignored, false);
  assert.equal(state.brush.node, "shigu");

  const invalid = Brush.selectReform(state, "not-a-node", { root, brush: REAL });
  assert.equal(invalid.brush.node, "qingcheng");
  assert.equal(buttons[2].classList.contains("active"), true);
});

test("积墨画布每遍单次映射、滤镜递增且 7/8/12 遍微点为 0/5/25", () => {
  const source = {
    naturalWidth: 180,
    naturalHeight: 180,
    width: 180,
    height: 180,
    src: "brush_heibinhong_shanshui.jpg"
  };
  const expected = [[1, 0], [3, 0], [7, 0], [8, 5], [12, 25]];
  let previousBrightness = Infinity;
  expected.forEach(([pass, specks]) => {
    const { ctx, calls } = createFakeContext();
    const canvas = { width: 180, height: 180, getContext: () => ctx };
    const state = Brush.paintBrushInk(canvas, source, pass, { width: 180, height: 180 });
    assert.equal(state.pass, pass);
    assert.equal(calls.drawImage.length, 1, `第 ${pass} 遍只能从原图单次映射`);
    assert.equal(calls.drawImage[0].image, source);
    assert.equal(calls.drawImage[0].width, 180);
    assert.equal(calls.drawImage[0].height, 180);
    assert.equal(calls.arcs.length, specks, `第 ${pass} 遍微点数量不符`);
    assert.equal(calls.fills, specks, `第 ${pass} 遍微点填充次数不符`);
    assert.ok(state.brightness <= previousBrightness, "亮度必须随遍数递减");
    previousBrightness = state.brightness;
    assert.equal((state.filter.match(/brightness\(/g) || []).length, 1);
    assert.equal((state.filter.match(/contrast\(/g) || []).length, 1);
    assert.equal((state.filter.match(/grayscale\(/g) || []).length, 1);
    assert.equal((state.filter.match(/saturate\(/g) || []).length, 1);
    calls.arcs.forEach(arc => {
      assert.ok(arc.x >= 0 && arc.x <= 180 && arc.y >= 0 && arc.y <= 180,
        "微点必须落在 180×180 画布内");
      assert.ok(arc.radius > 0);
    });
  });
});

test("updateInkCanvas 同步遍数、四段文案、滑块与积墨画布", () => {
  const { ctx, calls } = createFakeContext();
  const canvas = new FakeElement("canvas", "ink-canvas");
  canvas.width = 180;
  canvas.height = 180;
  canvas.getContext = () => ctx;
  const slider = new FakeElement("input", "pass-slider");
  const passNum = new FakeElement("span", "pass-num");
  const bxNum = new FakeElement("span", "bxJiNum");
  const passLabel = new FakeElement("span", "pass-label");
  const passCopy = new FakeElement("div", "pass-copy");
  const root = {
    querySelector(selector) {
      return {
        "#ink-canvas": canvas,
        "#pass-slider": slider,
        "#pass-num": passNum,
        "#bxJiNum": bxNum,
        "#pass-label": passLabel,
        "#pass-copy": passCopy
      }[selector] || null;
    }
  };
  const state = { brush: { passes: 3, node: "qingcheng" } };
  const source = { naturalWidth: 180, naturalHeight: 180, width: 180, height: 180 };
  const result = Brush.updateInkCanvas({
    root,
    state,
    pass: 12,
    inkImage: source,
    document: null
  });
  assert.equal(result.pass, 12);
  assert.equal(state.brush.passes, 12);
  assert.equal(state.brush.pass, 12);
  assert.equal(passNum.textContent, "12");
  assert.equal(bxNum.textContent, "12");
  assert.equal(passLabel.textContent, "12");
  assert.equal(passCopy.textContent, "第十至十二遍：宿墨苍涩，昏黑深厚，如行夜山。");
  assert.equal(slider.value, "12");
  assert.equal(slider.getAttribute("aria-valuenow"), "12");
  assert.equal(calls.drawImage.length, 1);
  assert.equal(calls.arcs.length, 25);

  Brush.updateInkCanvas({ root, state, pass: 8, inkImage: source });
  assert.equal(passCopy.textContent, "第七至九遍：积墨加深，焦墨点醒，黑里透亮。");
  assert.equal(calls.arcs.length, 25 + 5);
});

test("反例：篡改冻结不变量时独立校验器必须以 AssertionError 拒绝", () => {
  const model = Brush.buildBrushModel(REAL);
  assert.doesNotThrow(() => Brush.validateBrushModel(model));

  const missingHotspot = clone(model);
  missingHotspot.hotspots.pop();
  assert.throws(
    () => Brush.validateBrushModel(missingHotspot),
    error => isAssertionError(error, /hotspots must contain exactly 7/)
  );

  const wrongLabel = clone(model);
  wrongLabel.hotspots[0].label = "淡·伪造热点";
  assert.throws(
    () => Brush.validateBrushModel(wrongLabel),
    error => isAssertionError(error, /hotspot label mismatch/)
  );

  const wrongPass = clone(model);
  wrongPass.pass = 13;
  assert.throws(
    () => Brush.validateBrushModel(wrongPass),
    error => isAssertionError(error, /pass must be an integer within 1\.\.12/)
  );

  const eighth = clone(Brush.buildBrushModel(REAL, { pass: 8 }));
  eighth.passMapping.speckCount = 0;
  assert.throws(
    () => Brush.validateBrushModel(eighth),
    error => isAssertionError(error, /speck count mismatch/)
  );

  const duplicateFilter = clone(Brush.buildBrushModel(REAL, { pass: 12 }));
  duplicateFilter.passMapping.filter =
    "brightness(0.76) brightness(0.76) contrast(1.42) grayscale(0.4) saturate(0.5)";
  assert.throws(
    () => Brush.validateBrushModel(duplicateFilter),
    error => isAssertionError(error, /exactly once/)
  );

  const wrongCompare = clone(model);
  wrongCompare.compare[0].white = 54;
  assert.throws(
    () => Brush.validateBrushModel(wrongCompare),
    error => isAssertionError(error, /compare percentages mismatch/)
  );

  const tamperedData = clone(REAL);
  tamperedData.panels[1].hotspots[0].label = "淡·伪造热点";
  tamperedData.hotspots[0].label = "淡·伪造热点";
  assert.throws(
    () => Brush.validateBrush(tamperedData),
    error => isAssertionError(error, /hotspot label mismatch/)
  );
});
