"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const MapRoutes = require("../web/screens/map_routes.js");

const ROOT = path.join(__dirname, "..");

function loadJourney() {
  const file = path.join(ROOT, "data", "life_journey.json");
  const raw = fs.readFileSync(file, "utf8");
  assert.ok(!raw.startsWith("\ufeff"), "journey JSON must not have BOM");
  return JSON.parse(raw);
}

const EXPECTED_COORDS = {
  "金华": [1582, 908],
  "歙县": [1490, 846],
  "黄山": [1452, 805],
  "杭州": [1700, 812],
  "绍兴": [1748, 846],
  "宁波": [1840, 884],
  "嘉兴": [1766, 760],
  "苏州": [1736, 724],
  "上海": [1824, 720],
  "无锡": [1694, 692],
  "南京": [1588, 684],
  "扬州": [1598, 628],
  "镇江": [1616, 596],
  "芜湖": [1512, 726],
  "安庆": [1378, 778],
  "武汉": [1288, 836],
  "长沙": [1262, 1008],
  "福州": [1685, 1050],
  "武夷山": [1575, 998],
  "桂林": [1160, 1112],
  "广州": [1352, 1192],
  "香港": [1418, 1254],
  "北京": [1485, 250],
  "天津": [1552, 318],
  "济南": [1515, 470],
  "泰山": [1520, 492],
  "成都": [852, 878],
  "重庆": [960, 960],
  "峨眉山": [782, 936]
};

const EXPECTED_IMPORTANT = [
  "北京", "上海", "杭州", "金华", "歙县", "广州",
  "香港", "桂林", "南京", "苏州", "黄山", "福州"
];

const EXPECTED_ROUTES = [
  { id: 1, from: "金华", to: "歙县", startYear: 1865, endYear: 1865, width: 4, bend: 0.18 },
  { id: 2, from: "歙县", to: "上海", startYear: 1866, endYear: 1907, width: 6, bend: 0.18 },
  { id: 3, from: "上海", to: "北京", startYear: 1908, endYear: 1937, width: 5, bend: -0.34 },
  { id: 4, from: "北京", to: "杭州", startYear: 1938, endYear: 1948, width: 5, bend: 0.18 }
];

const TEST_ALIASES = {
  "沪": "上海", "北平": "北京", "杭": "杭州", "西湖": "杭州",
  "徽州": "歙县", "潭渡": "歙县", "穗": "广州", "广东": "广州",
  "栖霞山": "南京", "金陵": "南京", "苏": "苏州", "福建": "福州",
  "泰安": "泰山", "武昌": "武汉", "汉口": "武汉"
};

function isAssertionError(error) {
  return Boolean(error) &&
    (error.name === "AssertionError" || error.code === "ERR_ASSERTION");
}

function independentCanonical(name, journey) {
  const map = Object.assign({}, TEST_ALIASES);
  Object.keys(EXPECTED_COORDS).forEach(nameKey => { map[nameKey] = nameKey; });
  Object.keys((journey && journey.cities) || {}).forEach(nameKey => {
    if (!Object.prototype.hasOwnProperty.call(EXPECTED_COORDS, nameKey)) return;
    const row = journey.cities[nameKey];
    (row && row.aliases || []).forEach(alias => { map[alias] = nameKey; });
  });
  return map[name] || name;
}

function independentCityCounts(journey) {
  const counts = {};
  Object.keys(EXPECTED_COORDS).forEach(name => { counts[name] = 0; });
  function add(name) {
    const canonical = independentCanonical(name, journey);
    if (Object.prototype.hasOwnProperty.call(counts, canonical)) counts[canonical] += 1;
  }
  (journey.travels || []).forEach(travel => add(travel.place));
  (journey.residences || []).forEach(residence => add(residence.place));
  (journey.moves || []).forEach(move => { add(move.from); add(move.to); });
  return counts;
}

function independentRadius(count, important) {
  if (count <= 0) return important ? 6.5 : 4;
  return Math.max(5, Math.min(13.5, 4.2 + Math.sqrt(count) * 1.18));
}

function independentResidence(year, journey) {
  const direct = (journey.years || []).find(row => Number(row.year) === Number(year));
  if (direct && direct.place) return independentCanonical(direct.place, journey);
  let place = "金华";
  (journey.moves || []).forEach(move => {
    if (Number(move.year) <= Number(year)) place = move.to;
  });
  return independentCanonical(place, journey);
}

function independentVisited(year, journey) {
  const visited = new Set();
  visited.add(independentCanonical(independentResidence(year, journey), journey));
  (journey.travels || []).forEach(travel => {
    if (Number(travel.year) <= Number(year)) visited.add(independentCanonical(travel.place, journey));
  });
  (journey.residences || []).forEach(residence => {
    if (Number(residence.year) <= Number(year)) visited.add(independentCanonical(residence.place, journey));
  });
  (journey.moves || []).forEach(move => {
    if (Number(move.year) <= Number(year)) {
      visited.add(independentCanonical(move.from, journey));
      visited.add(independentCanonical(move.to, journey));
    }
  });
  return visited;
}

function independentYearWeights(journey) {
  const weights = {};
  (journey.travels || []).forEach(travel => {
    const year = Number(travel.year);
    weights[year] = (weights[year] || 0) + 1;
  });
  return weights;
}

function independentProgress(def, year, yearFrac, weights) {
  const y = Number(year);
  const frac = Math.max(0, Math.min(1, Number(yearFrac)));
  if (y < def.startYear) return 0;
  if (y > def.endYear) return 1;
  if (def.startYear === def.endYear) return 1;
  let total = 0;
  let before = 0;
  for (let current = def.startYear; current <= def.endYear; current += 1) {
    const weight = weights[current] || 0;
    total += weight;
    if (current < y) before += weight;
  }
  if (total <= 0) return 0;
  return Math.max(0, Math.min(1, (before + (weights[y] || 0) * frac) / total));
}

function independentFade(progress) {
  const p = Math.max(0, Math.min(1, Number(progress)));
  return Math.max(0, Math.min(1, p / 0.16, (1 - p) / 0.16));
}

function validateCitiesResult(result, journey, expectedYear) {
  assert.ok(result && Array.isArray(result.cities), "cities array required");
  assert.equal(result.cities.length, 29, "must contain 29 canonical city nodes");
  const names = result.cities.map(city => city.name);
  assert.equal(new Set(names).size, 29, "city labels must be unique");
  assert.deepEqual(names.slice().sort(), Object.keys(EXPECTED_COORDS).sort(),
    "city set must equal the 29 canonical coordinates");

  const labels = result.cities.map(city => city.label.text);
  assert.equal(new Set(labels).size, 29, "rendered labels must be unique");
  assert.equal(result.labels.length, 29, "label list must contain 29 entries");

  const important = result.cities.filter(city => city.important).map(city => city.name);
  assert.equal(important.length, 12, "must contain 12 important cities");
  assert.deepEqual(important.slice().sort(), EXPECTED_IMPORTANT.slice().sort(),
    "important city set must match the frozen list");

  const counts = independentCityCounts(journey);
  const visited = independentVisited(expectedYear, journey);
  const current = independentResidence(expectedYear, journey);

  result.cities.forEach(city => {
    assert.deepEqual([city.x, city.y], EXPECTED_COORDS[city.name],
      "city coordinate must stay at the 1892 map position: " + city.name);
    assert.equal(city.count, counts[city.name], "count mismatch: " + city.name);
    const expectedRadius = independentRadius(counts[city.name], city.important);
    assert.ok(Math.abs(city.radius - expectedRadius) < 1e-9,
      "radius formula mismatch: " + city.name);
    assert.equal(city.label.fontSize, city.important ? 22 : 15,
      "label size mismatch: " + city.name);
    assert.equal(city.label.strokeWidth, city.important ? 5 : 4,
      "label stroke mismatch: " + city.name);
    assert.equal(city.label.fontWeight, city.important ? 800 : 600,
      "label weight mismatch: " + city.name);
    assert.equal(city.label.text, city.name, "label text mismatch: " + city.name);
    assert.equal(city.visited, visited.has(city.name), "visited flag mismatch: " + city.name);
    assert.equal(city.opacity, visited.has(city.name) ? 1 : 0.24,
      "visited opacity mismatch: " + city.name);
    assert.equal(city.current, city.name === current, "current city mismatch: " + city.name);
    if (city.current || city.selected) {
      assert.ok(Math.abs(city.ring.r - (city.radius + 2.5)) < 1e-9,
        "pulse ring must be r + 2.5: " + city.name);
      assert.equal(city.ring.stroke, "#9A3B25", "pulse ring must be cinnabar: " + city.name);
      assert.equal(city.ring.opacity, 1, "active pulse ring must be visible: " + city.name);
      assert.equal(city.ring.pulse, true, "active city must pulse: " + city.name);
    }
  });
}

function validateRoutesResult(result, journey, year, yearFrac) {
  assert.ok(result && Array.isArray(result.migration), "migration routes required");
  assert.equal(result.migration.length, 4, "must contain four migration segments");
  const weights = independentYearWeights(journey);

  result.migration.forEach((route, index) => {
    const expected = EXPECTED_ROUTES[index];
    assert.equal(route.id, expected.id, "route id mismatch");
    assert.equal(route.from, expected.from, "route from mismatch");
    assert.equal(route.to, expected.to, "route to mismatch");
    assert.equal(route.startYear, expected.startYear, "route start year mismatch");
    assert.equal(route.endYear, expected.endYear, "route end year mismatch");
    assert.equal(route.width, expected.width, "route width mismatch");
    assert.equal(route.bend, expected.bend, "route bend mismatch");
    assert.equal(route.stroke, "#9A3B25", "migration route must be cinnabar");
    assert.equal(route.filter, "url(#dryBrush)", "dry brush filter required");
    const progress = independentProgress(expected, year, yearFrac, weights);
    assert.ok(Math.abs(route.progress - progress) < 1e-9,
      "red route progress mismatch on segment " + route.id);
    assert.ok(route.progress >= 0 && route.progress <= 1,
      "red route progress must stay in [0, 1]");
    assert.ok(Math.abs(route.dashoffset - route.len * (1 - route.progress)) < 1e-6,
      "stroke-dashoffset must retain traveled trace");
    assert.ok(route.phase === undefined || typeof route.phase === "string");
  });

  assert.ok(Array.isArray(result.travelLines), "travel lines required");
  result.travelLines.forEach(line => {
    const expectedState = line.year > year ? "future" : (line.year < year ? "past" : "current");
    assert.equal(line.state, expectedState, "travel line state mismatch");
    const expectedOpacity = expectedState === "future" ? 0.025
      : (expectedState === "past" ? 0.18 : 0.44);
    assert.equal(line.opacity, expectedOpacity, "travel line opacity mismatch");
    assert.equal(line.strokeWidth, expectedState === "current" ? 1.45 : 1.05,
      "travel line width mismatch");
    if (expectedState === "current") {
      assert.equal(line.stroke, "#2D6670", "current travel line must be bright cyan");
    } else {
      assert.equal(line.stroke, "#3F5E6E", "past/future travel line must be muted cyan");
    }
  });

  if (result.active) {
    const expectedFade = independentFade(result.active.p);
    assert.ok(Math.abs(result.active.fade - expectedFade) < 1e-9, "active fade mismatch");
    assert.equal(result.active.strokeWidth, 2.55, "active travel overlay width mismatch");
    assert.equal(result.active.stroke, "#2D6670", "active travel overlay must be bright cyan");
    assert.ok(Math.abs(result.active.opacity - 0.92 * expectedFade) < 1e-9,
      "active fade opacity mismatch");
    assert.equal(result.active.dot.r, 5, "moving dot radius mismatch");
    assert.equal(result.active.dot.fill, "#F4F1EA", "moving dot paper fill mismatch");
    assert.equal(result.active.dot.stroke, "#2D6670", "moving dot cyan stroke mismatch");
    assert.ok(Math.abs(result.active.dot.opacity - expectedFade) < 1e-9,
      "moving dot opacity mismatch");
  }
}

function createFakeDocument() {
  return {
    createElementNS(ns, tagName) {
      return {
        namespaceURI: ns,
        tagName,
        attributes: {},
        children: [],
        textContent: "",
        parentNode: null,
        setAttribute(name, value) { this.attributes[name] = String(value); },
        getAttribute(name) { return this.attributes[name]; },
        appendChild(child) {
          this.children.push(child);
          child.parentNode = this;
          return child;
        },
        replaceChildren() { this.children.length = 0; },
        querySelector() { return null; },
        addEventListener() {}
      };
    },
    getElementById() { return null; }
  };
}

function createFakeContainer(document) {
  return {
    ownerDocument: document,
    children: [],
    appendChild(child) {
      this.children.push(child);
      child.parentNode = this;
      return child;
    },
    replaceChildren() { this.children.length = 0; },
    querySelector() { return null; }
  };
}

test("drawCities renders 29 canonical cities with 12 important nodes and full-history counts", () => {
  const journey = loadJourney();
  const result = MapRoutes.drawCities(journey, { year: 1865, selectedCity: "沪" });

  validateCitiesResult(result, journey, 1865);
  const counts = independentCityCounts(journey);
  assert.equal(counts["上海"], 17, "sample data must keep 17 Shanghai records");
  assert.equal(counts["杭州"], 11, "sample data must keep 11 Hangzhou records");
  assert.equal(counts["镇江"], 0, "unvisited ordinary fixture must have zero count");

  const jinhua = result.cities.find(city => city.name === "金华");
  const shanghai = result.cities.find(city => city.name === "上海");
  const hongkong = result.cities.find(city => city.name === "香港");
  const zhenjiang = result.cities.find(city => city.name === "镇江");
  const beijing = result.cities.find(city => city.name === "北京");

  assert.equal(jinhua.current, true, "1865 residence must be Jinhua");
  assert.equal(shanghai.selected, true, "alias 沪 must select canonical 上海 without duplicate label");
  assert.equal(shanghai.name, "上海");
  assert.equal(result.cities.filter(city => city.name === "上海").length, 1);
  assert.equal(hongkong.radius, 6.5, "zero-count important city radius must be 6.5");
  assert.equal(zhenjiang.radius, 4, "zero-count ordinary city radius must be 4");
  assert.ok(Math.abs(shanghai.radius - independentRadius(17, true)) < 1e-9);
  assert.equal(beijing.radius, independentRadius(8, true));
  assert.ok(result.cities.filter(city => city.name !== "金华").every(city => city.opacity === 0.24));
  assert.equal(result.cities.filter(city => city.important && city.label.fontSize === 22).length, 12);
  assert.equal(result.cities.filter(city => !city.important && city.label.fontSize === 15).length, 17);
});

test("drawCities merges dynamic aliases, avoids duplicate labels, and renders DOM groups", () => {
  const journey = loadJourney();
  journey.cities["上海"].aliases = Array.from(new Set([...(journey.cities["上海"].aliases || []), "申城"]));
  journey.travels.push({ year: 1890, place: "申城" });
  journey.travels.push({ year: 1890, place: "北平" });
  const document = createFakeDocument();
  const container = createFakeContainer(document);
  const result = MapRoutes.drawCities(container, journey, { year: 1955, onCityClick() {} });

  validateCitiesResult(result, journey, 1955);
  const counts = independentCityCounts(journey);
  assert.equal(result.cities.find(city => city.name === "上海").count, counts["上海"]);
  assert.equal(result.cities.find(city => city.name === "上海").count, 18);
  assert.equal(result.cities.find(city => city.name === "北京").count, 9);
  assert.equal(result.cities.find(city => city.name === "北京").label.text, "北京");
  assert.equal(container.children.length, 29, "DOM must contain exactly 29 city groups");
  const domLabels = container.children.map(group =>
    group.children.filter(child => child.tagName === "text").map(child => child.textContent));
  assert.equal(domLabels.length, 29);
  assert.ok(domLabels.every(labels => labels.length === 1), "each DOM group has one label");
  const flattened = domLabels.map(labels => labels[0]);
  assert.equal(new Set(flattened).size, 29, "DOM labels must be deduplicated");
  assert.ok(flattened.includes("上海"));
  assert.ok(flattened.includes("北京"));
  assert.ok(!flattened.includes("沪"));
});

test("drawRoutes keeps four weighted cinnabar segments and their exact geometry", () => {
  const journey = loadJourney();
  const result = MapRoutes.drawRoutes(journey, { year: 1865, yearFrac: 1 });

  validateRoutesResult(result, journey, 1865, 1);
  assert.equal(result.migration[0].progress, 1, "1865 Jinhua-Shexian segment must be traced");
  assert.equal(result.migration[1].progress, 0, "future 1866-1907 segment starts from zero");
  assert.equal(result.migration[2].progress, 0);
  assert.equal(result.migration[3].progress, 0);
  result.migration.forEach(route => {
    assert.equal(route.permanent, true, "migration trails must persist");
    assert.equal(route.strokeLinecap, "round");
    assert.ok(route.d.indexOf(" Q") > 0, "migration path must be a quadratic Bezier curve");
  });
  assert.equal(result.migration[0].a.x, EXPECTED_COORDS["金华"][0]);
  assert.equal(result.migration[0].a.y, EXPECTED_COORDS["金华"][1]);
  assert.equal(result.migration[0].b.x, EXPECTED_COORDS["歙县"][0]);
  assert.equal(result.migration[0].b.y, EXPECTED_COORDS["歙县"][1]);

  const curve = MapRoutes.q({ x: 0, y: 0 }, { x: 100, y: 0 }, 0.18);
  assert.equal(curve.d, "M0 0 Q50 18 100 0");
  assert.ok(Math.abs(curve.len - 115) < 1e-9);
  assert.ok(MapRoutes.q({ x: 0, y: 0 }, { x: 100, y: 0 }, -0.34).cy < 0,
    "negative bend must flip to the opposite normal side");
});

test("drawRoutes renders three-state cyan lines and sequential active travel dot", () => {
  const journey = loadJourney();
  const result = MapRoutes.drawRoutes(journey, { year: 1932, yearFrac: 0.5 });

  validateRoutesResult(result, journey, 1932, 0.5);
  const states = new Set(result.travelLines.map(line => line.state));
  assert.ok(states.has("future"), "future travel lines must exist");
  assert.ok(states.has("past"), "past travel lines must exist");
  assert.ok(states.has("current"), "current-year travel lines must exist");
  assert.ok(result.travelLines.filter(line => line.state === "current").length >= 3);
  assert.ok(result.travelLines.filter(line => line.state === "future")
    .every(line => line.opacity === 0.025));
  assert.ok(result.travelLines.filter(line => line.state === "past")
    .every(line => line.opacity === 0.18));
  assert.ok(result.travelLines.filter(line => line.state === "current")
    .every(line => line.opacity === 0.44 && line.strokeWidth === 1.45));
  assert.equal(result.active, null, "reading phase must not leave an active moving dot");

  const early = MapRoutes.drawRoutes(journey, {
    year: 1928,
    yearFrac: 0.2,
    dotInfo: { from: "上海", activeDest: "广州", legP: 0.08 }
  });
  validateRoutesResult(early, journey, 1928, 0.2);
  assert.ok(early.active, "travel phase must include active overlay");
  assert.ok(Math.abs(early.active.fade - 0.5) < 1e-9, "first 16% fades in linearly");
  assert.ok(Math.abs(early.active.opacity - 0.46) < 1e-9);
  assert.equal(early.active.strokeWidth, 2.55);
  assert.equal(early.active.dot.r, 5);
  assert.ok(early.travelLines.some(line => line.year === 1928 && line.state === "current" && line.opacity === 0.44),
    "current-year cyan base line must remain under active overlay");

  const middle = MapRoutes.drawRoutes(journey, {
    year: 1928,
    yearFrac: 0.2,
    dotInfo: { from: "上海", activeDest: "广州", legP: 0.5 }
  });
  assert.equal(middle.active.fade, 1, "middle of leg stays fully visible");
  assert.ok(Math.abs(middle.active.p - 0.5) < 1e-9);
  const curve = MapRoutes.q(EXPECTED_COORDS["上海"], EXPECTED_COORDS["广州"], 0.12);
  const point = MapRoutes.pointOnQuadratic(curve, 0.5);
  assert.ok(Math.abs(middle.active.dot.cx - point.x) < 1e-9);
  assert.ok(Math.abs(middle.active.dot.cy - point.y) < 1e-9);

  const late = MapRoutes.drawRoutes(journey, {
    year: 1928,
    yearFrac: 0.2,
    dotInfo: { from: "上海", activeDest: "广州", legP: 0.92 }
  });
  assert.ok(Math.abs(late.active.fade - 0.5) < 1e-9, "last 16% fades out linearly");
  const end = MapRoutes.drawRoutes(journey, {
    year: 1928,
    yearFrac: 0.2,
    dotInfo: { from: "上海", activeDest: "广州", legP: 1 }
  });
  assert.equal(end.active.fade, 0, "end of travel fades highlight and dot out");
  assert.equal(end.active.dot.opacity, 0);
  assert.ok(end.travelLines.some(line => line.year === 1928 && line.opacity === 0.44),
    "completed leg leaves the current-year cyan trace");
});

test("silent years keep red migration progress frozen while travel years advance by count", () => {
  const journey = loadJourney();
  const low = MapRoutes.drawRoutes(journey, { year: 1890, yearFrac: 0.2 });
  const high = MapRoutes.drawRoutes(journey, { year: 1890, yearFrac: 0.8 });
  validateRoutesResult(low, journey, 1890, 0.2);
  validateRoutesResult(high, journey, 1890, 0.8);
  assert.equal(low.migration[1].progress, high.migration[1].progress,
    "silent year weight zero must freeze red line regardless of year fraction");

  const previousSilent = MapRoutes.drawRoutes(journey, { year: 1889, yearFrac: 1 });
  validateRoutesResult(previousSilent, journey, 1889, 1);
  assert.ok(Math.abs(previousSilent.migration[1].progress - low.migration[1].progress) < 1e-9,
    "consecutive silent years must not advance red line");

  const travelYear = MapRoutes.drawRoutes(journey, { year: 1892, yearFrac: 1 });
  validateRoutesResult(travelYear, journey, 1892, 1);
  assert.ok(travelYear.migration[1].progress > low.migration[1].progress,
    "a travel-bearing year must advance the weighted red line");
  const weights = independentYearWeights(journey);
  let segmentTotal = 0;
  for (let y = 1866; y <= 1907; y += 1) segmentTotal += weights[y] || 0;
  assert.ok(segmentTotal > 1, "fixture must contain multiple travels in 1866-1907");
  assert.ok(Math.abs(travelYear.migration[1].progress - low.migration[1].progress - 1 / segmentTotal) < 1e-9,
    "1892 travel advances by its yearly count weight in 1866-1907");

  const past = MapRoutes.drawRoutes(journey, { year: 1955, yearFrac: 1 });
  validateRoutesResult(past, journey, 1955, 1);
  assert.ok(past.migration.every(route => route.progress === 1),
    "all four migration trails remain fully traced after their periods");
});

test("drawRoutes renders DOM paths with dry-brush filter and dash offsets", () => {
  const journey = loadJourney();
  const document = createFakeDocument();
  const container = createFakeContainer(document);
  const result = MapRoutes.drawRoutes(container, 1928, {
    journey,
    yearFrac: 0.5,
    dotInfo: { from: "上海", activeDest: "广州", legP: 0.5 }
  });

  validateRoutesResult(result, journey, 1928, 0.5);
  assert.equal(result.migrationEls.length, 4);
  assert.equal(result.travelEls.length, result.travelLines.length);
  assert.ok(container.children.some(child => child.tagName === "path" && child.attributes.filter === "url(#dryBrush)"));
  assert.ok(container.children.filter(child => child.attributes.class === "route-red").length === 4);
  assert.ok(container.children.some(child => child.attributes.class === "route-active" && child.attributes["stroke-width"] === "2.55"));
  assert.ok(container.children.some(child => child.attributes.class === "route-dot" && child.attributes.r === "5"));
  assert.ok(container.children.filter(child => child.tagName === "path" && child.attributes.class === "route-red")
    .every(child => Number(child.attributes["stroke-dashoffset"]) >= 0));
});

test("negative: independent validators reject mutated city radius and silent-year red progress", () => {
  const journey = loadJourney();
  const cityResult = MapRoutes.buildCities(journey, { year: 1865 });
  const mutatedCities = JSON.parse(JSON.stringify(cityResult));
  const target = mutatedCities.cities.find(city => city.name === "上海");
  target.radius += 1;
  assert.throws(
    () => validateCitiesResult(mutatedCities, journey, 1865),
    error => isAssertionError(error)
  );

  const silentResult = MapRoutes.buildRoutes(journey, { year: 1890, yearFrac: 0.5 });
  const mutatedRoutes = JSON.parse(JSON.stringify(silentResult));
  mutatedRoutes.migration[1].progress += 0.1;
  mutatedRoutes.migration[1].dashoffset = mutatedRoutes.migration[1].len * (1 - mutatedRoutes.migration[1].progress);
  assert.throws(
    () => validateRoutesResult(mutatedRoutes, journey, 1890, 0.5),
    error => isAssertionError(error)
  );
});
