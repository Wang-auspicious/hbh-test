"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const RiverLayout = require("../web/screens/river_layout.js");

const LAYERS = ["书画同道", "金石考古", "诗文师友", "出版传媒", "教育弟子", "政商护持"];
const COLORS = {
  "书画同道": "#B06A3A",
  "金石考古": "#3F5E6E",
  "诗文师友": "#9C4B43",
  "出版传媒": "#5E7E61",
  "教育弟子": "#45748A",
  "政商护持": "#A0823F"
};
const FEATURED = [
  "徐悲鸿", "傅雷", "齐白石", "黄节", "许承尧", "柳亚子",
  "潘天寿", "王一亭", "蔡守", "张大千", "张善孖", "李可染"
];

function loadRiver() {
  const file = path.join(__dirname, "..", "web", "data", "hbh_river_data.js");
  const context = {};
  vm.runInNewContext(fs.readFileSync(file, "utf8"), context, { filename: file });
  assert.ok(context.HBH_RIVER && Array.isArray(context.HBH_RIVER.persons));
  return context.HBH_RIVER;
}

function close(actual, expected, tolerance, message) {
  assert.ok(
    Math.abs(actual - expected) <= tolerance,
    `${message || "value"}: expected ${actual} within ${tolerance} of ${expected}`
  );
}

function isAssertionError(error) {
  return Boolean(error) &&
    (error.name === "AssertionError" || error.code === "ERR_ASSERTION");
}

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function independentSmooth(values) {
  const kernel = [1, 3, 5, 3, 1];
  let current = values.slice();
  for (let pass = 0; pass < 2; pass += 1) {
    const next = current.slice();
    for (let i = 0; i < current.length; i += 1) {
      let sum = 0;
      let weight = 0;
      for (let j = -2; j <= 2; j += 1) {
        const idx = Math.min(current.length - 1, Math.max(0, i + j));
        sum += current[idx] * kernel[j + 2];
        weight += kernel[j + 2];
      }
      next[i] = sum / weight;
    }
    current = next;
  }
  return current;
}

function independentOrder(river) {
  const totals = {};
  LAYERS.forEach(name => {
    totals[name] = river.persons
      .filter(person => person.primary_circle === name)
      .reduce((sum, person) => sum + person.total, 0);
  });
  const desc = LAYERS.slice().sort((a, b) => totals[b] - totals[a] || LAYERS.indexOf(a) - LAYERS.indexOf(b));
  const order = [];
  desc.forEach((name, index) => {
    if (index === 0) order.push(name);
    else if (index % 2 === 1) order.unshift(name);
    else order.push(name);
  });
  return order;
}

function independentValidateStack(stack, river) {
  assert.equal(stack.layerNames.length, 6, "six circles required");
  assert.equal(stack.years.length, 91, "91 years required");
  assert.deepEqual(stack.stackOrder, independentOrder(river), "inside-out stack order mismatch");
  const avail = Math.max(120, stack.bottom - stack.top);
  const center = (stack.top + stack.bottom) / 2;
  const smoothed = {};
  let maxStack = 1;
  LAYERS.forEach(name => {
    smoothed[name] = independentSmooth(river.years.map(row =>
      Math.sqrt(Math.max(0, Number((row.layers && row.layers[name]) || 0)))));
  });
  for (let i = 0; i < river.years.length; i += 1) {
    const total = stack.stackOrder.reduce((sum, name) => sum + smoothed[name][i], 0);
    if (total > maxStack) maxStack = total;
  }
  const expectedUnit = Math.max(18, Math.min(32, (avail * 0.64) / maxStack));
  close(stack.unit, expectedUnit, 1e-9, "unit scale");
  LAYERS.forEach((name, index) => {
    const band = stack.bands[name];
    assert.ok(band, `missing band ${name}`);
    assert.equal(band.color, COLORS[name], `mineral color mismatch for ${name}`);
    assert.equal(band.opacity, 0.95, "band base opacity must be 0.95");
    assert.equal(band.textureSize, 7, "band texture must be 7x7");
    assert.equal(band.patternId, `riverPat${index}`);
    assert.match(band.pattern, /<(path|circle)/, "band texture pattern body missing");
    for (let i = 0; i < river.years.length; i += 1) {
      const expectedH = Math.max(0, smoothed[name][i] * expectedUnit);
      close(band.hAt[i], expectedH, 1e-6, `smoothed height ${name}@${i}`);
      assert.ok(band.hAt[i] >= 0, "band heights must be nonnegative");
    }
  });
  for (let i = 0; i < river.years.length; i += 1) {
    let total = 0;
    stack.stackOrder.forEach(name => { total += stack.bands[name].hAt[i]; });
    let cursor = center - total / 2;
    stack.stackOrder.forEach(name => {
      const band = stack.bands[name];
      close(band.topAt[i], cursor, 1e-6, `stack discontinuity ${name}@${i}`);
      close(band.centerAt[i], cursor + band.hAt[i] / 2, 1e-6, `band center ${name}@${i}`);
      cursor += band.hAt[i];
    });
    close(cursor, center + total / 2, 1e-6, "centered symmetric baseline");
  }
}

function independentValidateDots(dots, river) {
  const active = river.persons.filter(person => person.total > 0);
  assert.equal(dots.length, active.length, "dot count mismatch");
  const seen = new Set();
  dots.forEach(dot => {
    assert.ok(!seen.has(dot.person_id), `duplicate dot ${dot.person_id}`);
    seen.add(dot.person_id);
    assert.equal(dot.peakYear, dot.p.peakYear, `peakYear mismatch ${dot.person_id}`);
    const expectedR = Math.max(2.6, Math.min(6.2, 2.7 + (Math.sqrt(dot.total) - 1) * 0.27));
    close(dot.r, expectedR, 1e-9, `radius formula ${dot.person_id}`);
    assert.ok(Math.abs(dot.y - dot.baseY) <= dot.half + 2 + 1e-6,
      `dot escaped peak band ${dot.person_id}`);
    assert.ok(dot.x >= 0, "dot x must be nonnegative");
  });
  active.forEach(person => assert.ok(seen.has(person.person_id), `missing ${person.person_id}`));
}

function independentCardPairs(cards) {
  let pairs = 0;
  for (let i = 0; i < cards.length; i += 1) {
    for (let j = i + 1; j < cards.length; j += 1) {
      pairs += 1;
      const a = cards[i];
      const b = cards[j];
      const w = Math.min(a.left + a.width, b.left + b.width) - Math.max(a.left, b.left);
      const h = Math.min(a.top + a.height, b.top + b.height) - Math.max(a.top, b.top);
      if (w > 0 && h > 0) {
        assert.fail(`cards overlap: ${a.person_id} / ${b.person_id}`);
      }
    }
  }
  return pairs;
}

function independentValidateCards(cards, river, dots) {
  assert.equal(cards.length, 12, "exactly 12 leader cards required");
  const people = new Set();
  const slots = new Set();
  cards.forEach(card => {
    assert.ok(!people.has(card.person_id), `duplicate card person ${card.person_id}`);
    people.add(card.person_id);
    assert.ok(!slots.has(card.slotIndex), `duplicate slot ${card.slotIndex}`);
    slots.add(card.slotIndex);
    assert.ok(card.dot, `card ${card.person_id} missing dot`);
    assert.equal(card.dot.person_id, card.person_id, "card/dot coupling mismatch");
    assert.equal(dots.indexOf(card.dot) >= 0, true, "card dot is not in layout");
    assert.ok(Math.abs(card.leader.x1 - Math.max(card.left, Math.min(card.left + card.width, card.dot.x))) < 1e-6,
      "leader x does not start at nearest card edge");
    assert.ok(Math.abs(card.leader.y1 - Math.max(card.top, Math.min(card.top + card.height, card.dot.y))) < 1e-6,
      "leader y does not start at nearest card edge");
    close(card.leader.x2, card.dot.x, 1e-6, "leader endpoint x");
    close(card.leader.y2, card.dot.y, 1e-6, "leader endpoint y");
    close(card.ring.cx, card.dot.x, 1e-6, "ring center x");
    close(card.ring.cy, card.dot.y, 1e-6, "ring center y");
    close(card.ring.r, card.dot.r + 3.6, 1e-6, "ring radius");
  });
  assert.equal(independentCardPairs(cards), 66, "12 cards must produce 66 pairs");

  const expectedFeatured = [];
  const used = new Set();
  FEATURED.forEach(name => {
    const person = river.persons.find(p => (p.standard_name === name || p.person_id === name) && !used.has(p.person_id));
    if (person) {
      expectedFeatured.push(person);
      used.add(person.person_id);
    }
  });
  river.persons.slice().sort((a, b) =>
    b.total - a.total ||
    a.firstInteraction - b.firstInteraction ||
    String(a.person_id).localeCompare(String(b.person_id))
  ).forEach(person => {
    if (expectedFeatured.length < 12 && !used.has(person.person_id)) {
      expectedFeatured.push(person);
      used.add(person.person_id);
    }
  });
  assert.deepEqual(cards.map(card => card.person_id),
    expectedFeatured.slice(0, 12).map(person => person.person_id),
    "featured card selection/order mismatch");

  const slotSource = cards.slice().sort((a, b) => a.slotIndex - b.slotIndex)
    .map(card => card.slot);
  const taken = new Set();
  expectedFeatured.slice(0, 12).forEach((person, order) => {
    const card = cards[order];
    const dot = dots.find(item => item.person_id === person.person_id);
    let best = -1;
    let bestDistance = Infinity;
    slotSource.forEach((slot, index) => {
      if (taken.has(index)) return;
      const nx = Math.max(slot.x, Math.min(slot.x + slot.width, dot.x));
      const ny = Math.max(slot.y, Math.min(slot.y + slot.height, dot.y));
      const distance = Math.hypot(nx - dot.x, ny - dot.y);
      if (distance < bestDistance) {
        bestDistance = distance;
        best = index;
      }
    });
    taken.add(best);
    assert.equal(card.slotIndex, best, `greedy slot mismatch for ${person.person_id}`);
    close(card.distance, bestDistance, 1e-6, `greedy distance ${person.person_id}`);
  });
}

function makeFixture(count) {
  const persons = [];
  for (let i = 0; i < count; i += 1) {
    const year = 1865 + ((i * 17) % 91);
    const total = 1 + (i % 13);
    const name = i < FEATURED.length ? FEATURED[i] : `人物${String(i).padStart(3, "0")}`;
    persons.push({
      person_id: name,
      standard_name: name,
      primary_circle: LAYERS[i % LAYERS.length],
      firstInteraction: year,
      lastInteraction: year,
      peakYear: year,
      byYear: { [String(year)]: total },
      typeCounts: { "通信": total },
      total
    });
  }
  return { layerNames: LAYERS.slice(), persons, years: [] };
}

test("stackRiver smooths square-root annual counts into six centered mineral bands", () => {
  const river = loadRiver();
  const options = { width: 1200, height: 800 };
  const stack = RiverLayout.stackRiver(river, options);

  assert.equal(stack.bandList.length, 6);
  assert.equal(stack.years.length, 91);
  assert.equal(stack.xs.length, 91);
  assert.deepEqual(Object.keys(stack.bands), LAYERS);
  independentValidateStack(stack, river);
  assert.doesNotThrow(() => RiverLayout.validateStack(stack, river, options));

  const maxBand = stack.bandList.slice().sort((a, b) => b.maxH - a.maxH)[0];
  assert.ok(maxBand.maxH > 0 && maxBand.maxIdx >= 0 && maxBand.maxIdx < 91);
  assert.match(RiverLayout.bandPath(maxBand, stack.xs), /^M[\d.]+ [\d.-]+ L.*Z$/);
  assert.match(RiverLayout.bandEdgePath(maxBand, stack.xs), /^M[\d.]+ [\d.-]+ L/);
});

test("placeDots anchors every real person at peakYear with clamped radius", () => {
  const river = loadRiver();
  const options = { width: 1200, height: 800 };
  const stack = RiverLayout.stackRiver(river, options);
  const dots = RiverLayout.placeDots(river, stack, options);

  assert.equal(dots.length, river.persons.length);
  assert.equal(new Set(dots.map(dot => dot.person_id)).size, river.persons.length);
  independentValidateDots(dots, river);
  assert.doesNotThrow(() => RiverLayout.validateDots(dots, river, stack, options));

  dots.forEach(dot => {
    const yearIndex = dot.peakYear - 1865;
    close(dot.x, stack.xAt(yearIndex), 1e-9, `peak year x ${dot.person_id}`);
    assert.equal(dot.color, COLORS[dot.primary_circle]);
    assert.ok(dot.x >= stack.left && dot.x <= stack.right);
    assert.ok(dot.y >= stack.top + 4 && dot.y <= stack.bottom - 4);
  });
  const joined = dots.every(dot => {
    const expected = Math.max(2.6, Math.min(6.2, 2.7 + (Math.sqrt(dot.total) - 1) * 0.27));
    return Math.abs(dot.r - expected) < 1e-9;
  });
  assert.equal(joined, true);
});

test("assignSlots greedily gives 12 featured leaders zero intersecting pairs with coupled rings", () => {
  const river = loadRiver();
  const options = { width: 1200, height: 800 };
  const layoutResult = RiverLayout.buildRiverLayout(river, options);
  const { stack, dots, cards } = layoutResult;

  assert.equal(cards.length, 12);
  assert.equal(cards.usedSlots.length, 12);
  independentValidateCards(cards, river, dots);
  assert.doesNotThrow(() => RiverLayout.validateCards(cards, dots, river, options));
  assert.doesNotThrow(() => RiverLayout.validateRiverLayout(layoutResult, river, options));
  assert.equal(cards.filter(card => card.person_id === "张善孖").length,
    FEATURED.indexOf("张善孖") >= 0 ? 1 : 0, "featured card coupling check for 张善孖");
  assert.equal(stack.stackOrder.length, 6);
  assert.equal(layoutResult.bands["书画同道"].patternId, "riverPat0");
});

test("AC-19 fixture with 295 persons yields 295 unique dots and 12 non-overlapping cards", () => {
  const fixture = makeFixture(295);
  const options = { width: 1200, height: 800 };
  const stack = RiverLayout.stackRiver(fixture, options);
  const dots = RiverLayout.placeDots(fixture, stack, options);
  const cards = RiverLayout.assignSlots(fixture.persons, dots, {
    width: options.width, height: options.height, stack
  });

  assert.equal(dots.length, 295, "AC-19 requires 295 ink dots");
  assert.equal(new Set(dots.map(dot => dot.person_id)).size, 295, "295 unique person ids");
  assert.equal(cards.length, 12, "12 leader cards");
  assert.equal(cards.usedSlots.length, 12);
  independentValidateDots(dots, fixture);
  independentValidateCards(cards, fixture, dots);
  assert.equal(independentCardPairs(cards), 66, "66 card pairs checked with zero intersections");
});

test("independent validators reject mutated frozen stack, dot and card invariants", () => {
  const river = loadRiver();
  const options = { width: 1200, height: 800 };
  const stack = RiverLayout.stackRiver(river, options);
  const dots = RiverLayout.placeDots(river, stack, options);
  const cards = RiverLayout.assignSlots(river.persons, dots, {
    width: options.width, height: options.height, stack
  });

  const badStack = clone(stack);
  badStack.bands["书画同道"].hAt[30] += 2;
  assert.throws(
    () => independentValidateStack(badStack, river),
    error => isAssertionError(error) && /smoothed height|band|stack/.test(error.message)
  );

  const badDots = clone(dots);
  badDots[0].r += 0.75;
  assert.throws(
    () => independentValidateDots(badDots, river),
    error => isAssertionError(error) && /radius|height|peak|band/.test(error.message)
  );

  const badCards = clone(cards);
  badCards[1].left = badCards[0].left;
  badCards[1].top = badCards[0].top;
  assert.throws(
    () => independentValidateCards(badCards, river, dots),
    error => isAssertionError(error)
  );

  const badLeader = clone(cards);
  badLeader[0].leader.x2 += 5;
  assert.throws(
    () => RiverLayout.validateCards(badLeader, dots, river, options),
    error => isAssertionError(error) && /leader/.test(error.message)
  );
});
