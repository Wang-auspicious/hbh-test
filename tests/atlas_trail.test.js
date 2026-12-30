"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const AtlasTrail = require("../web/screens/atlas_trail.js");

const ROOT = path.join(__dirname, "..");

function loadRealAtlas() {
  const file = path.join(ROOT, "web", "data", "hbh_atlas_data.js");
  const raw = fs.readFileSync(file, "utf8");
  const context = {};
  vm.runInNewContext(raw, context, { filename: file });
  const atlas = context.HBH_ATLAS ||
    (context.globalThis && context.globalThis.HBH_ATLAS);
  assert.ok(atlas && atlas.outputs && Array.isArray(atlas.outputs.places),
    "real atlas data must load from the projected JS table");
  return atlas;
}

const REAL_ATLAS = loadRealAtlas();

const EXPECTED_COORDS = {
  "蜀游": [11, 28, 37],
  "嘉陵江": [22, 40, 48],
  "青城山": [12, 52, 61],
  "泰山": [64, 12, 21],
  "池州青玉峡": [54, 30, 39],
  "黄山": [70, 32, 41],
  "九华山": [60, 42, 51],
  "惠山": [86, 30, 39],
  "临安": [90, 50, 59],
  "新安": [74, 48, 57],
  "横槎江": [62, 53, 62],
  "金华山": [84, 62, 71],
  "雁山": [89, 73, 82],
  "武夷九曲": [74, 66, 75],
  "南岳": [48, 60, 69],
  "八桂": [26, 82, 90],
  "桂林": [38, 84, 92],
  "漓江": [50, 82, 90]
};

const EXPECTED_STOP_LABELS = {
  "黄山": "初登黄山",
  "嘉陵江": "溯江入蜀",
  "青城山": "青城坐雨·变法由此",
  "漓江": "渡漓写生",
  "武夷九曲": "九曲泛舟",
  "南岳": "晚岁登衡岳"
};

function isAssertionError(error, pattern) {
  if (!error) return false;
  const matchedType = error.name === "AssertionError" || error.code === "ERR_ASSERTION";
  if (!matchedType) return false;
  return pattern ? pattern.test(String(error.message || "")) : true;
}

function independentCatmullPath(points, tension) {
  if (points.length < 2) return "";
  let d = `M${points[0].x} ${points[0].y}`;
  for (let i = 0; i < points.length - 1; i += 1) {
    const p0 = points[Math.max(0, i - 1)];
    const p1 = points[i];
    const p2 = points[i + 1];
    const p3 = points[Math.min(points.length - 1, i + 2)];
    const c1x = p1.x + (p2.x - p0.x) * tension / 6;
    const c1y = p1.y + (p2.y - p0.y) * tension / 6;
    const c2x = p2.x - (p3.x - p1.x) * tension / 6;
    const c2y = p2.y - (p3.y - p1.y) * tension / 6;
    d += ` C${c1x} ${c1y} ${c2x} ${c2y} ${p2.x} ${p2.y}`;
  }
  return d;
}

function independentValidateTrail(trail, atlas) {
  assert.ok(trail && typeof trail === "object", "trail required");
  assert.equal(trail.width, 1200, "default atlas width must be 1200");
  assert.equal(trail.height, 900, "default atlas height must be 900");
  assert.equal(trail.tension, 0.82, "Catmull-Rom tension must be 0.82");

  const expectedOrder = Array.from(atlas.outputs.places).sort((a, b) =>
    a.firstVisit.year - b.firstVisit.year || a.sequence - b.sequence);
  assert.equal(trail.places.length, 18, "trail must carry 18 scenic places");
  assert.deepEqual(trail.places.map(place => place.name), expectedOrder.map(place => place.name),
    "places must follow the first-visit sequence");

  let previousYear = -Infinity;
  trail.places.forEach(place => {
    const coord = EXPECTED_COORDS[place.name];
    assert.ok(coord, `missing independent coordinate for ${place.name}`);
    assert.ok(place.firstVisit.year >= previousYear, "first visit years must ascend");
    previousYear = place.firstVisit.year;
    const sx = coord[0] / 100 * trail.width;
    const py = coord[1] / 100 * trail.height;
    const ay = coord[2] / 100 * trail.height;
    assert.ok(Math.abs(place.x - sx) < 1e-9, `x mismatch for ${place.name}`);
    assert.ok(Math.abs(place.anchorX - sx) < 1e-9, `anchor x must equal x for ${place.name}`);
    assert.ok(Math.abs(place.plaqueX - sx) < 1e-9, `plaque x must equal anchor x for ${place.name}`);
    assert.ok(Math.abs(place.plaqueY - py) < 1e-9, `plaque y mismatch for ${place.name}`);
    assert.ok(Math.abs(place.anchorY - ay) < 1e-9, `anchor y mismatch for ${place.name}`);
  });

  assert.equal(trail.d, independentCatmullPath(trail.places, 0.82),
    "path data must equal independent tension-0.82 Catmull-Rom cubic Bezier path");
  assert.equal((trail.d.match(/ C/g) || []).length, 17, "18 anchors need 17 cubic segments");

  assert.ok(Array.isArray(trail.samples), "samples array required");
  assert.equal(trail.samples.length, 700, "must pre-sample exactly 700 arc-length points");
  assert.ok(trail.length > 0, "curve length must be positive");
  const step = trail.length / 699;
  let previousL = -1;
  trail.samples.forEach((sample, index) => {
    const expectedL = step * index;
    assert.ok(Math.abs(sample.l - expectedL) < 1e-6,
      `sample ${index} must be equal arc-length spaced`);
    assert.ok(sample.l > previousL || index === 0, "sample arc length must advance");
    assert.ok(Number.isFinite(sample.x) && Number.isFinite(sample.y), "sample coordinates must be finite");
    previousL = sample.l;
  });
  assert.equal(trail.samples[0].l, 0, "first sample must start at 0");
  assert.ok(Math.abs(trail.samples[699].l - trail.length) < 1e-6, "last sample must end at curve length");

  assert.equal(trail.stops.length, 6, "must mark six key stop notes");
  assert.deepEqual(trail.stops.map(stop => stop.name).sort(),
    Object.keys(EXPECTED_STOP_LABELS).sort(), "six stop anchors must match frozen sites");
  trail.stops.forEach((stop, index) => {
    assert.equal(stop.label, EXPECTED_STOP_LABELS[stop.name], `stop label mismatch: ${stop.name}`);
    if (index > 0) assert.ok(stop.frac >= trail.stops[index - 1].frac, "stops must be ordered along path");
    assert.ok(stop.frac >= 0 && stop.frac <= 1, "stop fraction must be in [0,1]");
  });

  const schedule = trail.schedule;
  assert.equal(schedule.travelMs, 16500, "pure travel must be 16.5s");
  assert.equal(schedule.holdMs, 1600, "each stop hold must be 1.6s");
  assert.equal(schedule.finishHoldMs, 1000, "finish hold must be 1s");
  assert.equal(schedule.total, 27100, "total must be 16.5s + 6*1.6s + 1s");
  const holds = schedule.events.filter(event => event.type === "hold");
  assert.equal(holds.length, 6, "must schedule six holds");
  holds.forEach(hold => assert.equal(hold.dur, 1600, "every hold must last 1.6s"));
  const finish = schedule.events.filter(event => event.type === "finish");
  assert.equal(finish.length, 1, "must schedule one finish hold");
  assert.equal(finish[0].dur, 1000, "finish hold must last 1s");
  const travelSum = schedule.events
    .filter(event => event.type === "travel")
    .reduce((sum, event) => sum + event.dur, 0);
  assert.ok(Math.abs(travelSum - 16500) < 1e-6, "travel event durations must sum to 16.5s");
}

function createFakeElement(id) {
  const attrs = {};
  const classes = new Set();
  return {
    id,
    attrs,
    style: {},
    children: [],
    textContent: "",
    className: "",
    setAttribute(name, value) {
      attrs[name] = String(value);
      if (name === "class") this.className = String(value);
    },
    getAttribute(name) {
      return Object.prototype.hasOwnProperty.call(attrs, name) ? attrs[name] : null;
    },
    classList: {
      toggle(name, force) {
        if (force) classes.add(name);
        else classes.delete(name);
        return classes.has(name);
      },
      contains(name) { return classes.has(name); }
    },
    appendChild(child) {
      child.parentNode = this;
      this.children.push(child);
      return child;
    },
    removeChild(child) {
      this.children = this.children.filter(item => item !== child);
      return child;
    },
    querySelectorAll(selector) {
      if (selector !== ".trail-note") return [];
      return this.children.filter(child => String(child.className || "").includes("trail-note"));
    }
  };
}

function createFakeDocument() {
  const byId = {
    "atlas-trail": createFakeElement("atlas-trail"),
    "atlas-lead": createFakeElement("atlas-lead"),
    "atlas-head-dot": createFakeElement("atlas-head-dot"),
    "atlas-head-halo": createFakeElement("atlas-head-halo"),
    "atlas-art": createFakeElement("atlas-art")
  };
  return {
    byId,
    getElementById(id) { return byId[id] || null; },
    createElement(tagName) {
      const element = createFakeElement("");
      element.tagName = String(tagName).toUpperCase();
      return element;
    }
  };
}

test("真实同批数据 buildTrail 按首访序列生成 18 锚点、700 等弧长采样与六处停笔标记", () => {
  const trail = AtlasTrail.buildTrail(REAL_ATLAS);
  independentValidateTrail(trail, REAL_ATLAS);
  assert.doesNotThrow(() => AtlasTrail.validateTrail(trail, { requireStops: 6 }));

  assert.equal(trail.places[0].name, "金华山");
  assert.equal(trail.places[17].name, "南岳");
  assert.deepEqual(trail.stops.map(stop => stop.label), [
    "初登黄山", "渡漓写生", "溯江入蜀", "青城坐雨·变法由此", "九曲泛舟", "晚岁登衡岳"
  ]);
  assert.equal(AtlasTrail.atlasCoordFor({ name: "雁荡山" }).join(","), "89,73,82");
  assert.equal(AtlasTrail.atlasStopLabel({ name: "衡山" }), "晚岁登衡岳");
});

test("advanceTrail 纯行进 16.5 秒、六停各 1.6 秒、终点 1 秒后收笔并保留浮注", () => {
  const trail = AtlasTrail.buildTrail(REAL_ATLAS);
  const schedule = trail.schedule;
  const holds = schedule.events.filter(event => event.type === "hold");
  const finish = schedule.events.find(event => event.type === "finish");

  const initial = AtlasTrail.advanceTrail(trail, 0);
  assert.equal(initial.elapsed, 0);
  assert.equal(initial.frac, 0);
  assert.equal(initial.finished, false);
  assert.equal(initial.showHead, false);
  assert.equal(initial.headDot.opacity, 0);
  assert.equal(initial.halo.opacity, 0);
  assert.equal(initial.shownStopCount, 0);

  holds.forEach((hold, index) => {
    const atStart = AtlasTrail.advanceTrail(trail, hold.start);
    assert.ok(Math.abs(atStart.frac - hold.frac) < 1e-9,
      `hold ${index + 1} must freeze progress at its anchor`);
    assert.equal(atStart.eventType, "hold");
    assert.ok(atStart.shownStopCount >= index + 1, `hold ${index + 1} must show its note`);
    const mid = AtlasTrail.advanceTrail(trail, hold.start + 800);
    assert.ok(Math.abs(mid.frac - hold.frac) < 1e-9, "progress must stay frozen during 1.6s hold");
    const late = AtlasTrail.advanceTrail(trail, hold.start + 1599);
    assert.ok(Math.abs(late.frac - hold.frac) < 1e-9, "hold must last the full 1.6s");
    if (index === 0) {
      const stop = atStart.stops.find(item => item.name === hold.stop.name);
      assert.equal(stop.shown, true);
      assert.equal(stop.label, EXPECTED_STOP_LABELS[stop.name]);
      assert.equal(atStart.shownStops.includes(stop.label), true);
    }
  });

  const travelEvent = schedule.events.find(event => event.type === "travel" && event.dur > 1000);
  const middleTime = travelEvent.start + travelEvent.dur / 2;
  const middle = AtlasTrail.advanceTrail(trail, middleTime);
  assert.ok(middle.frac > travelEvent.from && middle.frac < travelEvent.to,
    "travel must advance carry the brush along the curve");
  assert.equal(middle.showHead, true);
  assert.equal(middle.headDot.opacity, 1);
  assert.equal(middle.halo.opacity, 0.75);
  const expectedLead = Math.min(trail.length * 0.055, trail.length * middle.frac);
  assert.ok(Math.abs(middle.leadLength - expectedLead) < 1e-9,
    "leading dark stroke must occupy 5.5% of total path");
  assert.equal(middle.trailDasharray, String(trail.length));
  assert.ok(Math.abs(Number(middle.trailDashoffset) - trail.length * (1 - middle.frac)) < 1e-6,
    "main ink trail must retain already traveled arc via stroke-dashoffset");
  assert.equal(middle.leadDasharray, `${expectedLead} ${trail.length}`);
  const leadStart = trail.length * middle.frac - expectedLead;
  assert.ok(Math.abs(Number(middle.leadDashoffset) + leadStart) < 1e-6,
    "lead dashoffset must position the 5.5% segment at brush tip");

  const beforeFinish = AtlasTrail.advanceTrail(trail, finish.start);
  assert.equal(beforeFinish.frac, 1);
  assert.equal(beforeFinish.finished, false);
  assert.equal(beforeFinish.showHead, true, "brush tip stays at route end during 1s finish hold");
  const duringFinish = AtlasTrail.advanceTrail(trail, finish.start + 999);
  assert.equal(duringFinish.showHead, true);
  assert.equal(duringFinish.finished, false);
  const done = AtlasTrail.advanceTrail(trail, schedule.total);
  assert.equal(done.finished, true);
  assert.equal(done.frac, 1);
  assert.equal(done.showHead, false, "brush tip must retract after the 1s finish hold");
  assert.equal(done.headDot.opacity, 0);
  assert.equal(done.halo.opacity, 0);
  assert.equal(done.shownStopCount, 6, "all six notes persist after completion");
  assert.equal(done.trailDashoffset, "0");
  assert.equal(done.passedNodes.length, 18, "all 18 plaques remain traversed");

  const clamped = AtlasTrail.advanceTrail(trail, schedule.total + 5000);
  assert.equal(clamped.elapsed, schedule.total, "elapsed clamps to route duration");

  const rightStop = done.stops.find(stop => stop.name === "武夷九曲");
  assert.equal(rightStop.flip, true, "stop past 72% width must flip left");
  assert.equal(rightStop.noteLeft, rightStop.x - 10);
  assert.equal(rightStop.className, "trail-note flip show");
  const leftStop = done.stops.find(stop => stop.name === "黄山");
  assert.equal(leftStop.flip, false);
  assert.equal(leftStop.noteLeft, leftStop.x + 10);
  assert.equal(leftStop.className, "trail-note show");

  const huangshan = trail.places.find(place => place.name === "黄山");
  const bounce = AtlasTrail.advanceTrail(trail, huangshan.passAt + 10);
  assert.equal(bounce.bouncingNodes.includes("黄山"), true, "passing a node must trigger plaque bounce");
  const afterBounce = AtlasTrail.advanceTrail(trail, huangshan.passAt + 600);
  assert.equal(afterBounce.bouncingNodes.includes("黄山"), false);
  assert.doesNotThrow(() => AtlasTrail.validateTrailState(middle, trail));
  assert.doesNotThrow(() => AtlasTrail.validateTrailState(done, trail, { expectedShownCount: 6 }));
});

test("隐显不重置进度，开窗暂停淡化至 0.22，关窗续播，重游归零", () => {
  const trail = AtlasTrail.buildTrail(REAL_ATLAS);
  const progress = AtlasTrail.advanceTrail(trail, 7200);
  assert.ok(progress.elapsed === 7200 && progress.frac > 0 && progress.finished === false);

  const hidden = AtlasTrail.setTrailVisible(progress, false);
  assert.equal(hidden.elapsed, 7200, "hiding trail must not reset progress");
  assert.equal(hidden.frac, progress.frac, "hiding trail must preserve brush fraction");
  assert.equal(hidden.visible, false);
  assert.equal(hidden.hidden, true);
  assert.equal(hidden.playing, false);
  const shown = AtlasTrail.setTrailVisible(hidden, true);
  assert.equal(shown.elapsed, 7200, "showing trail must not reset progress");
  assert.equal(shown.frac, progress.frac);
  assert.equal(shown.visible, true);
  assert.equal(shown.playing, true);
  const toggled = AtlasTrail.toggleTrailVisibility(shown);
  assert.equal(toggled.visible, false);
  assert.equal(toggled.elapsed, 7200);

  const dimmed = AtlasTrail.setTrailModal(progress, true);
  assert.equal(dimmed.elapsed, 7200, "opening modal must not reset progress");
  assert.equal(dimmed.modal, true);
  assert.equal(dimmed.dim, true);
  assert.equal(dimmed.inkOpacity, 0.22, "open modal must fade trail ink to opacity 0.22");
  assert.equal(dimmed.playing, false, "open modal must pause trail");
  assert.equal(dimmed.paused, true);
  const resumed = AtlasTrail.setTrailModal(dimmed, false);
  assert.equal(resumed.elapsed, 7200);
  assert.equal(resumed.modal, false);
  assert.equal(resumed.dim, false);
  assert.equal(resumed.inkOpacity, 1);
  assert.equal(resumed.playing, true, "closing modal must resume trail");
  assert.equal(resumed.paused, false);

  const replayed = AtlasTrail.replayTrail(trail, { epoch: 4 });
  assert.equal(replayed.elapsed, 0, "replay must restart from the beginning");
  assert.equal(replayed.frac, 0);
  assert.equal(replayed.finished, false);
  assert.equal(replayed.playing, true);
  assert.equal(replayed.visible, true);
  assert.equal(replayed.hidden, false);
  assert.equal(replayed.modal, false);
  assert.equal(replayed.epoch, 5, "replay must bump epoch for navigation return");
  assert.equal(replayed.shownStopCount, 0);

  const container = createFakeElement("atlas-art");
  AtlasTrail.applyTrailVisibility(container, false);
  assert.equal(container.classList.contains("trail-hidden"), true);
  AtlasTrail.applyTrailVisibility(container, true);
  assert.equal(container.classList.contains("trail-hidden"), false);
  AtlasTrail.applyTrailDim(container, true);
  assert.equal(container.classList.contains("trail-dim"), true);
  AtlasTrail.applyTrailDim(container, false);
  assert.equal(container.classList.contains("trail-dim"), false);
});

test("applyTrail 写入主轨、5.5% 领头笔锋、脉冲笔尖与六处浮注 DOM 且不重复叠加", () => {
  const trail = AtlasTrail.buildTrail(REAL_ATLAS);
  const doc = createFakeDocument();
  const state = AtlasTrail.advanceTrail(trail, trail.schedule.total);
  AtlasTrail.applyTrail(trail, state, { document: doc, elements: doc.byId });

  assert.equal(doc.byId["atlas-trail"].getAttribute("d"), trail.d);
  assert.equal(doc.byId["atlas-trail"].style.strokeDasharray, String(trail.length));
  assert.equal(doc.byId["atlas-trail"].style.strokeDashoffset, "0");
  assert.equal(doc.byId["atlas-lead"].getAttribute("d"), trail.d);
  assert.equal(doc.byId["atlas-lead"].style.strokeDasharray,
    `${trail.length * 0.055} ${trail.length}`);
  assert.equal(doc.byId["atlas-head-dot"].getAttribute("opacity"), "0");
  assert.equal(doc.byId["atlas-head-halo"].getAttribute("opacity"), "0");
  assert.equal(doc.byId["atlas-art"].children.length, 6);
  assert.deepEqual(doc.byId["atlas-art"].children.map(child => child.textContent),
    ["初登黄山", "渡漓写生", "溯江入蜀", "青城坐雨·变法由此", "九曲泛舟", "晚岁登衡岳"]);

  AtlasTrail.applyTrail(trail, state, { document: doc, elements: doc.byId });
  assert.equal(doc.byId["atlas-art"].children.length, 6, "reapplying must update notes in place");

  const early = AtlasTrail.advanceTrail(trail, 0);
  AtlasTrail.applyTrail(trail, early, { document: doc, elements: doc.byId });
  assert.equal(doc.byId["atlas-art"].children.length, 0, "notes before their stop time must be removed");
});

test("反例：篡改输出违反 700 等弧长、5.5% 笔锋与 1.6s 停顿不变量时独立校验器抛出 AssertionError", () => {
  const trail = AtlasTrail.buildTrail(REAL_ATLAS);
  const badSpacing = JSON.parse(JSON.stringify(trail));
  badSpacing.samples[12].l += 3.5;
  assert.throws(
    () => independentValidateTrail(badSpacing, REAL_ATLAS),
    error => isAssertionError(error, /equal arc-length|arc-length spaced/)
  );

  const badTension = JSON.parse(JSON.stringify(trail));
  badTension.tension = 0.5;
  assert.throws(
    () => independentValidateTrail(badTension, REAL_ATLAS),
    error => isAssertionError(error, /tension/)
  );

  const badHold = JSON.parse(JSON.stringify(trail));
  const hold = badHold.schedule.events.find(event => event.type === "hold");
  hold.dur = 1500;
  assert.throws(
    () => independentValidateTrail(badHold, REAL_ATLAS),
    error => isAssertionError(error, /1\.6s|1600/)
  );

  const validState = AtlasTrail.advanceTrail(trail, 4000);
  const badState = JSON.parse(JSON.stringify(validState));
  badState.leadLength = trail.length * 0.2;
  assert.throws(
    () => AtlasTrail.validateTrailState(badState, trail),
    error => isAssertionError(error, /lead length/)
  );
});
