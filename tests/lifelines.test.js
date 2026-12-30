"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const Lifelines = require("../web/screens/lifelines.js");

function compareText(a, b) {
  const left = String(a == null ? "" : a);
  const right = String(b == null ? "" : b);
  return left < right ? -1 : left > right ? 1 : 0;
}

function loadRiver() {
  const file = path.join(__dirname, "..", "web", "data", "hbh_river_data.js");
  const context = {};
  vm.runInNewContext(fs.readFileSync(file, "utf8"), context, { filename: file });
  return context.HBH_RIVER;
}

function independentLifelineIds(persons, limit) {
  const chosen = persons.slice().sort((a, b) => {
    const total = Number(b.total) - Number(a.total);
    if (total) return total;
    return compareText(a.person_id, b.person_id);
  }).slice(0, limit);
  chosen.sort((a, b) => {
    const first = Number(a.firstInteraction) - Number(b.firstInteraction);
    if (first) return first;
    const last = Number(b.lastInteraction) - Number(a.lastInteraction);
    if (last) return last;
    const total = Number(b.total) - Number(a.total);
    if (total) return total;
    return compareText(a.person_id, b.person_id);
  });
  return chosen.map(person => person.person_id);
}

function independentFlowTotals(persons) {
  const typeTotals = {};
  const circleTotals = {};
  const circleCounts = {};
  const pairs = {};
  persons.forEach(person => {
    const circle = person.primary_circle;
    circleCounts[circle] = (circleCounts[circle] || 0) + 1;
    Object.entries(person.typeCounts || {}).forEach(([type, value]) => {
      if (!(value > 0)) return;
      typeTotals[type] = (typeTotals[type] || 0) + value;
      circleTotals[circle] = (circleTotals[circle] || 0) + value;
      const key = `${circle}\u0000${type}`;
      pairs[key] = (pairs[key] || 0) + value;
    });
  });
  return { typeTotals, circleTotals, circleCounts, pairs };
}

function isAssertionError(error) {
  return !!error && (error.name === "AssertionError" || error.code === "ERR_ASSERTION");
}

test("buildLifelines selects the top 48 by total and sorts by chronology", () => {
  const river = loadRiver();
  const life = Lifelines.buildLifelines(river);
  const expectedIds = independentLifelineIds(river.persons, 48);

  assert.equal(life.length, 48);
  assert.deepEqual(life.map(row => row.person_id), expectedIds);
  assert.deepEqual(life.rows.map(row => row.person_id), expectedIds);
  assert.ok(life.every(row => row.opacity === 1));
  assert.ok(life.badges.length === 3);
  assert.deepEqual(life.badges.map(badge => badge.ch), ["①", "②", "③"]);
  assert.deepEqual(life.badges.map(badge => badge.label), ["往来最密", "相伴最久", "晚岁新声"]);
  assert.equal(life.badges[0].person_id, life.slice().sort((a, b) => b.total - a.total || compareText(a.person_id, b.person_id))[0].person_id);
  assert.doesNotThrow(() => Lifelines.validateLifelines(life, river));
});

test("buildLifelines spotlights one person and dims the other 47 rows to 0.16", () => {
  const river = loadRiver();
  const base = Lifelines.buildLifelines(river);
  const selected = base[7].person_id;
  const life = Lifelines.buildLifelines(river, { selected });

  assert.equal(life.length, 48);
  const selectedRows = life.filter(row => row.person_id === selected);
  assert.equal(selectedRows.length, 1);
  assert.equal(selectedRows[0].opacity, 1);
  assert.equal(selectedRows[0].selected, true);
  const others = life.filter(row => row.person_id !== selected);
  assert.equal(others.length, 47);
  assert.ok(others.every(row => row.opacity === 0.16 && row.selected === false));
  assert.equal(Lifelines.lifelineRowOpacity(selected, selected), 1);
  assert.equal(Lifelines.lifelineRowOpacity(selected, others[0].person_id), 0.16);
  assert.doesNotThrow(() => Lifelines.validateLifelines(life, river, { selected }));
});

test("AC-19 named spotlight works for a top-48 张善孖 row fixture", () => {
  const people = [];
  for (let i = 0; i < 49; i += 1) {
    const name = i === 0 ? "张善孖" : `师友${String(i).padStart(2, "0")}`;
    const total = i === 0 ? 50 : 49 - i;
    const year = 1900 + (i % 40);
    people.push({
      person_id: name,
      standard_name: name,
      primary_circle: Lifelines.DEFAULT_LAYERS[i % 6],
      firstInteraction: year,
      lastInteraction: year,
      peakYear: year,
      byYear: { [String(year)]: total },
      typeCounts: { "通信": total },
      total
    });
  }
  const life = Lifelines.buildLifelines(people, { selected: "张善孖" });
  assert.equal(life.length, 48);
  assert.ok(life.some(row => row.person_id === "张善孖"));
  const target = life.find(row => row.person_id === "张善孖");
  assert.equal(target.opacity, 1);
  assert.equal(life.filter(row => row.person_id !== "张善孖").length, 47);
  assert.ok(life.filter(row => row.person_id !== "张善孖").every(row => row.opacity === 0.16));
  assert.doesNotThrow(() => Lifelines.validateLifelines(life, people, { selected: "张善孖" }));
});

test("buildFlows uses raw unsmoothed typeCounts and strictly proportional Bezier widths", () => {
  const river = loadRiver();
  const expected = independentFlowTotals(river.persons);
  const flows = Lifelines.buildFlows(river);

  const expectedPairs = Object.keys(expected.pairs);
  assert.equal(flows.length, expectedPairs.length);
  assert.ok(flows.scale > 0);
  assert.equal(flows.length, flows.flows.length);
  assert.equal(flows.leftNodes.length, river.layerNames.length);
  assert.equal(flows.rightNodes.length, Object.keys(expected.typeTotals).length);

  let sum = 0;
  flows.forEach(flow => {
    const wanted = expected.pairs[`${flow.c}\u0000${flow.n}`];
    assert.equal(flow.value, wanted);
    assert.equal(flow.count, wanted);
    assert.ok(Math.abs(flow.width - flow.value * flows.scale) < 1e-9);
    assert.ok(flow.width > 0);
    assert.match(flow.path, /^M[\d.-]+ [\d.-]+ C/);
    assert.ok(flow.path.endsWith("Z"));
    assert.equal(flow.source, flow.c);
    assert.equal(flow.target, flow.n);
    sum += flow.value;
  });
  assert.equal(sum, Object.values(expected.typeTotals).reduce((a, b) => a + b, 0));
  assert.equal(sum, river.persons.reduce((a, p) => a + p.total, 0));
  assert.equal(sum, flows.total);

  Object.entries(expected.typeTotals).forEach(([type, total]) => {
    const right = flows.rightNodes.find(node => node.id === type);
    assert.ok(right);
    assert.equal(right.total, total);
    assert.ok(Math.abs(right.height - total * flows.scale) < 1e-9);
    assert.equal(right.label, `${type} ${total}次`);
  });
  Object.entries(expected.circleTotals).forEach(([circle, total]) => {
    const left = flows.leftNodes.find(node => node.id === circle);
    assert.ok(left);
    assert.equal(left.total, total);
    assert.equal(left.count, expected.circleCounts[circle]);
    assert.equal(left.label, `${circle} ${expected.circleCounts[circle]}人 / ${total}次`);
  });
  assert.doesNotThrow(() => Lifelines.validateFlows(flows, river));
});

test("sankey focus and spotlight opacities follow the documented highlight values", () => {
  assert.equal(Lifelines.flowOpacity({ c: "书画同道", n: "通信" }, null), 0.36);
  assert.equal(
    Lifelines.flowOpacity({ c: "书画同道", n: "通信" }, { kind: "flow", c: "书画同道", n: "通信" }),
    0.78
  );
  assert.equal(
    Lifelines.flowOpacity({ c: "书画同道", n: "通信" }, { kind: "flow", c: "书画同道", n: "处理" }),
    0.07
  );
  assert.equal(
    Lifelines.flowOpacity({ c: "书画同道", n: "通信" }, { kind: "circle", c: "书画同道" }),
    0.78
  );
  assert.equal(
    Lifelines.flowOpacity({ c: "金石考古", n: "通信" }, { kind: "circle", c: "书画同道" }),
    0.07
  );
  assert.equal(
    Lifelines.flowOpacity({ c: "金石考古", n: "通信" }, { kind: "type", n: "通信" }),
    0.78
  );

  const river = loadRiver();
  const focused = Lifelines.buildFlows(river, { focus: { kind: "circle", c: "书画同道" } });
  const state = Lifelines.sankeyFocusState(focused, focused.focus);
  assert.equal(state.focus.kind, "circle");
  const active = state.flows.filter(flow => flow.opacity === 0.78);
  const dim = state.flows.filter(flow => flow.opacity === 0.07);
  assert.ok(active.length > 0 && dim.length > 0);
  assert.ok(active.every(flow => flow.c === "书画同道"));
  const left = state.leftNodes.find(node => node.id === "书画同道");
  const otherLeft = state.leftNodes.find(node => node.id !== "书画同道");
  assert.equal(left.opacity, 1);
  for (const node of state.leftNodes) {
    if (node.id !== "书画同道") {
      const connected = state.flows.some(flow =>
        flow.c === "书画同道" && flow.n === node.id && flow.value > 0);
      assert.equal(node.opacity, connected ? 1 : 0.25);
    }
  }
  assert.ok(otherLeft);
  assert.doesNotThrow(() => Lifelines.validateFlows(focused, river, { focus: focused.focus }));
});

test("renderLifelineSide shows real counts, badges and paper-ink instructions", () => {
  const river = loadRiver();
  const topId = river.persons.slice()
    .sort((a, b) => b.total - a.total || compareText(a.person_id, b.person_id))[0].person_id;
  const life = Lifelines.buildLifelines(river, { selected: topId });
  const html = Lifelines.renderLifelineSide(life, river, { spot: life.spot });
  assert.match(html, /生命线/);
  assert.match(html, /前48人 · 往来一束/);
  assert.match(html, /<b>48<\/b><span>精选人物<\/span>/);
  assert.match(html, /<b>1<\/b><span>聚光行<\/span>/);
  assert.match(html, /① 往来最密/);
  assert.match(html, /② 相伴最久/);
  assert.match(html, /③ 晚岁新声/);
  assert.match(html, /54% 高度，下半幅 42% 直陈桑基/);
});

test("independent validators reject mutated lifeline and flow invariants", () => {
  const river = loadRiver();
  const life = Lifelines.buildLifelines(river);
  const swapped = Lifelines.buildLifelines(river);
  const first = swapped[0];
  swapped[0] = swapped[1];
  swapped[1] = first;
  assert.throws(
    () => Lifelines.validateLifelines(swapped, river),
    error => isAssertionError(error) && /order|mismatch/.test(error.message)
  );

  const selected = life[3].person_id;
  const spotted = Lifelines.buildLifelines(river, { selected });
  const dimRow = spotted.find(row => row.person_id !== selected);
  dimRow.opacity = 1;
  assert.throws(
    () => Lifelines.validateLifelines(spotted, river, { selected }),
    error => isAssertionError(error) && /opacity/.test(error.message)
  );

  const flows = Lifelines.buildFlows(river);
  const skewed = Lifelines.buildFlows(river);
  skewed[0].width += 3;
  assert.throws(
    () => Lifelines.validateFlows(skewed, river),
    error => isAssertionError(error) && /proportional/.test(error.message)
  );

  const missing = Lifelines.buildFlows(river);
  const raw = Object.assign({}, missing[0]);
  raw.value += 1;
  Object.assign(missing[0], raw);
  assert.throws(
    () => Lifelines.validateFlows(missing, river),
    error => isAssertionError(error) && /value|raw type count/.test(error.message)
  );
});
