/* Third-screen lifelines and Sankey helpers: verified data only, paper-ink UI. */
(function (global) {
  "use strict";

  const START_YEAR = 1865;
  const END_YEAR = 1955;
  const YEAR_SPAN = END_YEAR - START_YEAR;
  const DEFAULT_LIMIT = 48;
  const SPOT_DIM = 0.16;
  const FLOW_REST = 0.36;
  const FLOW_FOCUS = 0.78;
  const FLOW_DIM = 0.07;
  const NODE_DIM = 0.25;

  const DEFAULT_LAYERS = [
    "书画同道", "金石考古", "诗文师友",
    "出版传媒", "教育弟子", "政商护持"
  ];
  const COLORS = {
    ink: "#221B12",
    inkDeep: "#15120E",
    inkSoft: "#3A2E22",
    inkMuted: "#5A4F40",
    inkFaint: "#8A7757",
    paper: "#F4F1EA",
    red: "#9A3B25",
    redDeep: "#8F3421",
    redBright: "#A92B22"
  };
  const RIVER_COLORS = {
    "书画同道": "#B06A3A",
    "金石考古": "#3F5E6E",
    "诗文师友": "#9C4B43",
    "出版传媒": "#5E7E61",
    "教育弟子": "#45748A",
    "政商护持": "#A0823F"
  };
  const RIVER_TONES = {
    "书画同道": "书画往还，笔墨因缘",
    "金石考古": "金石同好，古印相证",
    "诗文师友": "诗文唱和，旧雨情深",
    "出版传媒": "编刊传艺，笔墨因缘",
    "教育弟子": "薪传画学，后生可畏",
    "政商护持": "护持艺事，往来有信"
  };
  const RIVER_NOTES = {
    "王一亭": "海上雅集赠画，沪上艺坛相扶",
    "傅雷": "主持八秩画展，编《观画答客问》",
    "徐悲鸿": "晚岁书札论画，北平往还论艺",
    "张大千": "大风堂题赠往还，海上谈艺",
    "张善孖": "大风堂长兄，沪上同游往还",
    "许承尧": "徽州金石诗文，数十载相交",
    "齐白石": "北平画坛唱和，题画相契",
    "黄节": "诗文唱和，旧雨相酬",
    "柳亚子": "南社诗文因缘，沪上往还",
    "潘天寿": "师友论画，浙沪传薪",
    "蔡守": "金石古印相证，岭南往还",
    "李可染": "晚岁弟子问学，画学薪传",
    "黄居素": "通信往还廿二通，政商护持艺事",
    "陈柱": "出版传媒引荐，通信廿载不辍",
    "陈中凡": "教育弟子通信，晚岁问学不断"
  };

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function compareText(left, right) {
    const a = String(left == null ? "" : left);
    const b = String(right == null ? "" : right);
    return a < b ? -1 : a > b ? 1 : 0;
  }

  function clonePlain(value) {
    if (Array.isArray(value)) return value.map(clonePlain);
    if (isObject(value)) {
      const out = {};
      Object.keys(value).forEach(key => { out[key] = clonePlain(value[key]); });
      return out;
    }
    return value;
  }

  function assertionFail(message) {
    if (typeof require === "function") {
      try {
        const nodeAssert = require("node:assert");
        throw new nodeAssert.AssertionError({ message });
      } catch (error) {
        if (error && error.name === "AssertionError") throw error;
      }
    }
    const error = new Error(message);
    error.name = "AssertionError";
    error.code = "ERR_ASSERTION";
    throw error;
  }

  function invariant(condition, message) {
    if (!condition) assertionFail(message);
  }

  function esc(value) {
    const text = String(value == null ? "" : value);
    return text
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function riverColor(name) {
    if (RIVER_COLORS[name]) return RIVER_COLORS[name];
    const index = DEFAULT_LAYERS.indexOf(name);
    const fallback = ["#B06A3A", "#3F5E6E", "#9C4B43", "#5E7E61", "#45748A", "#A0823F"];
    return fallback[(index < 0 ? 0 : index) % fallback.length];
  }

  function normalizeRiverData(input) {
    if (Array.isArray(input)) {
      return {
        persons: input,
        layerNames: DEFAULT_LAYERS.slice(),
        interactionTypes: [],
        years: []
      };
    }
    invariant(isObject(input), "river data must be an array or object");
    const persons = Array.isArray(input.persons) ? input.persons
      : Array.isArray(input.profiles) ? input.profiles : [];
    const layers = Array.isArray(input.layerNames) && input.layerNames.length
      ? input.layerNames.slice()
      : (Array.isArray(input.layers) && input.layers.length
        ? input.layers.slice() : DEFAULT_LAYERS.slice());
    return {
      persons,
      layerNames: layers,
      interactionTypes: Array.isArray(input.interactionTypes) ? input.interactionTypes.slice() : [],
      years: Array.isArray(input.years) ? input.years.slice() : []
    };
  }

  function compareTopPerson(a, b) {
    const totalDiff = (Number(b.total) || 0) - (Number(a.total) || 0);
    if (totalDiff) return totalDiff;
    return compareText(a.person_id, b.person_id);
  }

  function compareChronological(a, b) {
    const firstDiff = (Number(a.firstInteraction) || 0) - (Number(b.firstInteraction) || 0);
    if (firstDiff) return firstDiff;
    const lastDiff = (Number(b.lastInteraction) || 0) - (Number(a.lastInteraction) || 0);
    if (lastDiff) return lastDiff;
    const totalDiff = (Number(b.total) || 0) - (Number(a.total) || 0);
    if (totalDiff) return totalDiff;
    return compareText(a.person_id, b.person_id);
  }

  function orderLifelines(persons, limit) {
    const max = limit == null ? DEFAULT_LIMIT : limit;
    const selected = persons.slice().sort(compareTopPerson).slice(0, max);
    return selected.sort(compareChronological);
  }

  function pickBadges(people) {
    if (!people.length) return [];
    const dense = people.slice().sort((a, b) => {
      const diff = (Number(b.total) || 0) - (Number(a.total) || 0);
      if (diff) return diff;
      const first = (Number(a.firstInteraction) || 0) - (Number(b.firstInteraction) || 0);
      if (first) return first;
      return compareText(a.person_id, b.person_id);
    })[0];
    const long = people.slice().sort((a, b) => {
      const spanA = (Number(a.lastInteraction) || 0) - (Number(a.firstInteraction) || 0);
      const spanB = (Number(b.lastInteraction) || 0) - (Number(b.firstInteraction) || 0);
      const diff = spanB - spanA;
      if (diff) return diff;
      const total = (Number(b.total) || 0) - (Number(a.total) || 0);
      if (total) return total;
      return compareText(a.person_id, b.person_id);
    })[0];
    const latePool = people.filter(p => (Number(p.firstInteraction) || 0) >= 1945);
    let latePoolUse = latePool;
    if (!latePoolUse.length) {
      latePoolUse = people.slice().sort((a, b) => {
        const first = (Number(a.firstInteraction) || 0) - (Number(b.firstInteraction) || 0);
        if (first) return first;
        return compareText(a.person_id, b.person_id);
      }).slice(0, 6);
    }
    const late = latePoolUse.slice().sort((a, b) => {
      const diff = (Number(b.total) || 0) - (Number(a.total) || 0);
      if (diff) return diff;
      const first = (Number(a.firstInteraction) || 0) - (Number(b.firstInteraction) || 0);
      if (first) return first;
      return compareText(a.person_id, b.person_id);
    })[0];
    return [
      { key: "dense", ch: "①", label: "往来最密", person: dense },
      { key: "long", ch: "②", label: "相伴最久", person: long },
      { key: "late", ch: "③", label: "晚岁新声", person: late }
    ];
  }

  function lifelineRowOpacity(spotId, personId) {
    if (!spotId) return 1;
    return String(spotId) === String(personId) ? 1 : SPOT_DIM;
  }

  function yearToX(year, left, right) {
    const numeric = Math.max(START_YEAR, Math.min(END_YEAR, Number(year) || START_YEAR));
    return left + ((numeric - START_YEAR) / YEAR_SPAN) * (right - left);
  }

  function makeYearDots(person, left, right, cy) {
    const byYear = isObject(person.byYear) ? person.byYear : {};
    return Object.keys(byYear).map(Number).filter(year => Number.isFinite(year))
      .sort((a, b) => a - b)
      .map(year => {
        const count = Number(byYear[String(year)]) || 0;
        return {
          year,
          count,
          cx: yearToX(year, left, right),
          cy,
          r: Math.max(0.9, Math.min(3, 1 + Math.sqrt(Math.max(0, count)) * 0.85))
        };
      });
  }

  function defineHidden(target, key, value) {
    Object.defineProperty(target, key, {
      value,
      enumerable: false,
      configurable: true,
      writable: true
    });
  }

  function buildLifelines(input, options) {
    const opts = options || {};
    const data = normalizeRiverData(input);
    const limit = opts.limit == null ? DEFAULT_LIMIT : opts.limit;
    const people = orderLifelines(data.persons, limit);
    const width = Math.max(320, Number(opts.width) || 1200);
    const height = Math.max(300, Number(opts.height) || 800);
    const left = opts.left == null ? 88 : Number(opts.left);
    const right = opts.right == null ? width - 52 : Number(opts.right);
    const topH = height * 0.54;
    const rowTop = opts.rowTop == null ? 34 : Number(opts.rowTop);
    const rowBottom = opts.rowBottom == null ? topH - 30 : Number(opts.rowBottom);
    const rowH = Math.max(7.2, (rowBottom - rowTop) / Math.max(1, people.length));
    const spotId = opts.selected != null ? opts.selected
      : (opts.spot != null ? opts.spot : (opts.personId != null ? opts.personId : null));
    const rows = people.map((person, index) => {
      const y = rowTop + index * rowH;
      const cy = y + rowH / 2;
      const first = Number(person.firstInteraction) || START_YEAR;
      const last = Number(person.lastInteraction) || first;
      const x1 = yearToX(first, left, right);
      const x2 = Math.max(x1 + 2, yearToX(last, left, right));
      const dots = makeYearDots(person, left, right, cy);
      const opacity = lifelineRowOpacity(spotId, person.person_id);
      const row = Object.assign({}, person, {
        index,
        row: index,
        y,
        cy,
        rowHeight: rowH,
        firstX: x1,
        lastX: x2,
        x1,
        x2,
        nameX: left - 7,
        nameY: cy + 3,
        color: riverColor(person.primary_circle),
        dots,
        opacity,
        selected: !!spotId && String(spotId) === String(person.person_id)
      });
      row.bar = {
        x1,
        y1: cy,
        x2,
        y2: cy,
        stroke: row.color,
        strokeWidth: Math.max(1.8, rowH * 0.46)
      };
      return row;
    });
    const badges = pickBadges(rows).map(item => {
      const rowIndex = rows.indexOf(item.person);
      const row = rows[rowIndex];
      const x2 = row ? row.x2 : right;
      const flip = x2 > right - 96;
      const bx = row
        ? (flip ? Math.max(left + 12, x2 - 11) : Math.min(right - 12, x2 + 11))
        : left;
      const cy = row ? row.cy : rowTop;
      return {
        key: item.key,
        ch: item.ch,
        label: item.label,
        person: item.person,
        person_id: item.person ? item.person.person_id : null,
        name: item.person ? item.person.standard_name : "",
        rowIndex,
        x: bx,
        y: cy,
        bx,
        cy,
        flip,
        labelX: flip ? bx - 10 : bx + 10,
        labelY: cy + 3,
        anchor: flip ? "end" : "start"
      };
    });
    defineHidden(rows, "rows", rows);
    defineHidden(rows, "people", rows);
    defineHidden(rows, "items", rows);
    defineHidden(rows, "badges", badges);
    defineHidden(rows, "badgeA", badges[0] ? badges[0].person : null);
    defineHidden(rows, "badgeB", badges[1] ? badges[1].person : null);
    defineHidden(rows, "badgeC", badges[2] ? badges[2].person : null);
    defineHidden(rows, "spot", spotId);
    defineHidden(rows, "selected", spotId);
    defineHidden(rows, "limit", limit);
    defineHidden(rows, "width", width);
    defineHidden(rows, "height", height);
    defineHidden(rows, "topHeight", topH);
    defineHidden(rows, "rowTop", rowTop);
    defineHidden(rows, "rowBottom", rowBottom);
    defineHidden(rows, "rowHeight", rowH);
    defineHidden(rows, "left", left);
    defineHidden(rows, "right", right);
    defineHidden(rows, "yearStart", START_YEAR);
    defineHidden(rows, "yearEnd", END_YEAR);
    defineHidden(rows, "layerNames", data.layerNames);
    defineHidden(rows, "sourcePersons", data.persons);
    defineHidden(rows, "sourceData", data);
    defineHidden(rows, "total", rows.reduce((sum, row) => sum + (Number(row.total) || 0), 0));
    defineHidden(rows, "allPersons", data.persons);
    return rows;
  }

  function aggregateFlows(data) {
    const layerSet = new Set(data.layerNames);
    const typeTotals = {};
    const circleTotals = {};
    const circleCounts = {};
    data.layerNames.forEach(circle => {
      circleTotals[circle] = 0;
      circleCounts[circle] = 0;
    });
    const matrix = {};
    data.persons.forEach(person => {
      const circle = person.primary_circle;
      if (!layerSet.has(circle)) return;
      circleCounts[circle] += 1;
      const types = isObject(person.typeCounts) ? person.typeCounts : {};
      Object.keys(types).forEach(type => {
        const value = Number(types[type]) || 0;
        if (value <= 0) return;
        typeTotals[type] = (typeTotals[type] || 0) + value;
        circleTotals[circle] = (circleTotals[circle] || 0) + value;
        if (!matrix[circle]) matrix[circle] = {};
        matrix[circle][type] = (matrix[circle][type] || 0) + value;
      });
    });
    const layerIndex = {};
    data.layerNames.forEach((name, index) => { layerIndex[name] = index; });
    const circles = data.layerNames.slice().sort((a, b) => {
      const diff = (circleTotals[b] || 0) - (circleTotals[a] || 0);
      if (diff) return diff;
      return layerIndex[a] - layerIndex[b];
    });
    const types = Object.keys(typeTotals).sort((a, b) => {
      const diff = typeTotals[b] - typeTotals[a];
      if (diff) return diff;
      return compareText(a, b);
    });
    const total = Object.keys(typeTotals).reduce((sum, type) => sum + typeTotals[type], 0);
    return {
      matrix,
      typeTotals,
      circleTotals,
      circleCounts,
      circles,
      types,
      total
    };
  }

  function formatCoord(value) {
    const rounded = Math.round(value * 100) / 100;
    return String(Object.is(rounded, -0) ? 0 : rounded);
  }

  function flowOpacity(flow, focus) {
    if (!focus) return FLOW_REST;
    const c = flow.c != null ? flow.c : flow.source;
    const n = flow.n != null ? flow.n : flow.target;
    if (focus.kind === "flow") {
      return focus.c === c && focus.n === n ? FLOW_FOCUS : FLOW_DIM;
    }
    if (focus.kind === "circle") {
      return focus.c === c ? FLOW_FOCUS : FLOW_DIM;
    }
    if (focus.kind === "type") {
      return focus.n === n ? FLOW_FOCUS : FLOW_DIM;
    }
    return FLOW_REST;
  }

  function nodeOpacity(node, focus, flows) {
    if (!focus) return 1;
    const kind = node.kind || (node.type != null || node.n != null ? "type" : "circle");
    const id = node.id != null ? node.id : (kind === "circle" ? node.c : node.n);
    if (focus.kind === "flow") return 1;
    if (focus.kind === "circle") {
      if (kind === "circle") return focus.c === id ? 1 : NODE_DIM;
      const connected = (flows || []).some(flow => {
        const flowN = flow.n != null ? flow.n : flow.target;
        const flowC = flow.c != null ? flow.c : flow.source;
        return flowN === id && flowC === focus.c && (Number(flow.value) || 0) > 0;
      });
      return connected ? 1 : NODE_DIM;
    }
    if (focus.kind === "type") {
      if (kind === "type") return focus.n === id ? 1 : NODE_DIM;
      const connected = (flows || []).some(flow => {
        const flowN = flow.n != null ? flow.n : flow.target;
        const flowC = flow.c != null ? flow.c : flow.source;
        return flowC === id && flowN === focus.n && (Number(flow.value) || 0) > 0;
      });
      return connected ? 1 : NODE_DIM;
    }
    return 1;
  }

  function sankeyFocusState(flows, focus) {
    const links = (flows || []).map(flow => ({
      c: flow.c != null ? flow.c : flow.source,
      n: flow.n != null ? flow.n : flow.target,
      value: Number(flow.value) || 0,
      opacity: flowOpacity(flow, focus)
    }));
    const leftSource = flows && flows.leftNodes ? flows.leftNodes : [];
    const rightSource = flows && flows.rightNodes ? flows.rightNodes : [];
    return {
      focus: focus || null,
      flows: links,
      leftNodes: leftSource.map(node => ({
        id: node.id != null ? node.id : node.c,
        opacity: nodeOpacity(Object.assign({}, node, { kind: "circle" }), focus, flows)
      })),
      rightNodes: rightSource.map(node => ({
        id: node.id != null ? node.id : node.n,
        opacity: nodeOpacity(Object.assign({}, node, { kind: "type" }), focus, flows)
      }))
    };
  }

  function buildFlows(input, options) {
    const opts = options || {};
    const data = normalizeRiverData(input);
    const agg = aggregateFlows(data);
    const width = Math.max(320, Number(opts.width) || 1200);
    const available = Math.max(80, Number(opts.available != null ? opts.available : opts.height) || 360);
    const top = Number(opts.top) || 0;
    const gap = opts.gap == null ? 2 : Number(opts.gap);
    const lx = opts.lx == null ? 112 : Number(opts.lx);
    const rx = opts.rx == null ? width - 168 : Number(opts.rx);
    const usable = Math.max(20, available - (Math.max(agg.circles.length, agg.types.length) - 1) * gap - 4);
    const scale = agg.total > 0 ? usable / agg.total : 0;
    const leftNodes = [];
    const rightNodes = [];
    let leftY = top;
    agg.circles.forEach(circle => {
      const total = agg.circleTotals[circle] || 0;
      const height = total * scale;
      leftNodes.push({
        id: circle,
        c: circle,
        name: circle,
        label: `${circle} ${agg.circleCounts[circle] || 0}人 / ${total}次`,
        kind: "circle",
        total,
        value: total,
        count: agg.circleCounts[circle] || 0,
        x: lx - 9,
        y: leftY,
        width: 9,
        height,
        h: height,
        color: riverColor(circle),
        opacity: 1,
        labelX: lx - 14,
        labelY: leftY + height / 2 + 3,
        anchor: "end"
      });
      leftY += height + gap;
    });
    let rightY = top;
    agg.types.forEach(type => {
      const total = agg.typeTotals[type] || 0;
      const height = total * scale;
      rightNodes.push({
        id: type,
        n: type,
        name: type,
        label: `${type} ${total}次`,
        kind: "type",
        total,
        value: total,
        x: rx,
        y: rightY,
        width: 9,
        height,
        h: height,
        color: COLORS.inkMuted,
        opacity: 1,
        labelX: rx + 14,
        labelY: rightY + height / 2 + 3,
        anchor: "start"
      });
      rightY += height + gap;
    });
    const leftOffsets = {};
    const rightOffsets = {};
    leftNodes.forEach(node => { leftOffsets[node.id] = { y: node.y }; });
    rightNodes.forEach(node => { rightOffsets[node.id] = { y: node.y }; });
    const focus = opts.focus || opts.sankeyFocus || null;
    const flows = [];
    const mid = (lx + rx) / 2;
    agg.circles.forEach(circle => {
      agg.types.forEach(type => {
        const value = agg.matrix[circle] && agg.matrix[circle][type]
          ? agg.matrix[circle][type] : 0;
        if (value <= 0) return;
        const height = value * scale;
        const y1 = leftOffsets[circle].y;
        const y2 = rightOffsets[type].y;
        leftOffsets[circle].y += height;
        rightOffsets[type].y += height;
        const d = `M${formatCoord(lx)} ${formatCoord(y1)} ` +
          `C${formatCoord(mid)} ${formatCoord(y1)} ${formatCoord(mid)} ${formatCoord(y2)} ${formatCoord(rx)} ${formatCoord(y2)} ` +
          `L${formatCoord(rx)} ${formatCoord(y2 + height)} ` +
          `C${formatCoord(mid)} ${formatCoord(y2 + height)} ${formatCoord(mid)} ${formatCoord(y1 + height)} ${formatCoord(lx)} ${formatCoord(y1 + height)} Z`;
        const flow = {
          source: circle,
          target: type,
          c: circle,
          n: type,
          value,
          count: value,
          width: height,
          height,
          h: height,
          x1: lx,
          y1,
          x2: rx,
          y2,
          lx,
          rx,
          color: riverColor(circle),
          path: d,
          d,
          opacity: flowOpacity({ c: circle, n: type }, focus)
        };
        flows.push(flow);
      });
    });
    // Node opacities reflect the active focus so hover/click restore is deterministic.
    leftNodes.forEach(node => { node.opacity = nodeOpacity(node, focus, flows); });
    rightNodes.forEach(node => { node.opacity = nodeOpacity(node, focus, flows); });
    defineHidden(flows, "flows", flows);
    defineHidden(flows, "links", flows);
    defineHidden(flows, "leftNodes", leftNodes);
    defineHidden(flows, "rightNodes", rightNodes);
    defineHidden(flows, "nodes", { left: leftNodes, right: rightNodes });
    defineHidden(flows, "typeTotals", agg.typeTotals);
    defineHidden(flows, "circleTotals", agg.circleTotals);
    defineHidden(flows, "circleCounts", agg.circleCounts);
    defineHidden(flows, "scale", scale);
    defineHidden(flows, "total", agg.total);
    defineHidden(flows, "width", width);
    defineHidden(flows, "height", available);
    defineHidden(flows, "available", available);
    defineHidden(flows, "top", top);
    defineHidden(flows, "gap", gap);
    defineHidden(flows, "lx", lx);
    defineHidden(flows, "rx", rx);
    defineHidden(flows, "layers", agg.circles);
    defineHidden(flows, "types", agg.types);
    defineHidden(flows, "layerNames", data.layerNames);
    defineHidden(flows, "focus", focus);
    defineHidden(flows, "sourcePersons", data.persons);
    defineHidden(flows, "sourceData", data);
    return flows;
  }

  function isAssertion(error) {
    return !!error && (error.name === "AssertionError" || error.code === "ERR_ASSERTION");
  }

  function validateLifelines(layout, source, options) {
    const opts = options || {};
    invariant(Array.isArray(layout), "lifelines layout must be an array");
    const sourceData = source != null
      ? normalizeRiverData(source)
      : (layout.sourceData || { persons: layout.sourcePersons || [], layerNames: DEFAULT_LAYERS });
    const people = sourceData.persons;
    const limit = opts.limit != null ? opts.limit
      : (layout.limit != null ? layout.limit : DEFAULT_LIMIT);
    const expectedPeople = people.slice().sort((a, b) => {
      const total = (Number(b.total) || 0) - (Number(a.total) || 0);
      if (total) return total;
      return compareText(a.person_id, b.person_id);
    }).slice(0, limit);
    expectedPeople.sort((a, b) => {
      const first = (Number(a.firstInteraction) || 0) - (Number(b.firstInteraction) || 0);
      if (first) return first;
      const last = (Number(b.lastInteraction) || 0) - (Number(a.lastInteraction) || 0);
      if (last) return last;
      const total = (Number(b.total) || 0) - (Number(a.total) || 0);
      if (total) return total;
      return compareText(a.person_id, b.person_id);
    });
    invariant(layout.length === expectedPeople.length,
      `lifeline row count ${layout.length} != expected ${expectedPeople.length}`);
    const expectedIds = expectedPeople.map(person => person.person_id);
    const actualIds = layout.map(row => row && row.person_id);
    invariant(new Set(actualIds).size === actualIds.length, "duplicate lifeline person_id");
    for (let i = 0; i < actualIds.length; i += 1) {
      invariant(actualIds[i] === expectedIds[i],
        `lifeline top-48 selection/order mismatch at row ${i}: ${actualIds[i]} != ${expectedIds[i]}`);
    }
    if (people.length > limit) {
      const cutoff = Number(layout[layout.length - 1] && layout[layout.length - 1].total) || 0;
      const chosen = new Set(actualIds);
      people.forEach(person => {
        invariant(chosen.has(person.person_id) || (Number(person.total) || 0) <= cutoff,
          `higher-total person omitted from top 48: ${person.person_id}`);
      });
    }
    const spotId = opts.selected != null ? opts.selected
      : (opts.spot != null ? opts.spot : (layout.spot != null ? layout.spot : null));
    const width = Number(layout.width) || 1200;
    const height = Number(layout.height) || 800;
    const left = Number(layout.left);
    const right = Number(layout.right);
    const rowTop = Number(layout.rowTop);
    const rowH = Number(layout.rowHeight);
    invariant(Number.isFinite(left) && Number.isFinite(right) && right > left,
      "lifeline horizontal plot bounds invalid");
    invariant(Number.isFinite(rowTop) && Number.isFinite(rowH) && rowH > 0,
      "lifeline row geometry invalid");
    invariant(width > 0 && height > 0, "lifeline canvas size invalid");
    let dimCount = 0;
    layout.forEach((row, index) => {
      invariant(isObject(row), `lifeline row ${index} is not an object`);
      invariant(typeof row.person_id === "string" && row.person_id.length > 0,
        `lifeline row ${index} missing person_id`);
      invariant(Number.isInteger(row.total) && row.total > 0,
        `lifeline row ${row.person_id} total must be a positive integer`);
      invariant(Number.isInteger(row.firstInteraction) && Number.isInteger(row.lastInteraction),
        `lifeline row ${row.person_id} interaction years must be integers`);
      invariant(row.firstInteraction >= START_YEAR && row.lastInteraction <= END_YEAR &&
        row.firstInteraction <= row.lastInteraction,
        `lifeline row ${row.person_id} interaction span invalid`);
      if (isObject(row.byYear)) {
        const years = Object.keys(row.byYear);
        const sum = years.reduce((acc, year) => acc + (Number(row.byYear[year]) || 0), 0);
        invariant(sum === row.total, `lifeline row ${row.person_id} byYear sum != total`);
        const numericYears = years.map(Number).filter(Number.isFinite);
        invariant(Math.min.apply(null, numericYears) === row.firstInteraction &&
          Math.max.apply(null, numericYears) === row.lastInteraction,
          `lifeline row ${row.person_id} first/last disagrees with byYear`);
        if (row.peakYear != null) {
          let peakCount = -1;
          numericYears.forEach(year => {
            const count = Number(row.byYear[String(year)]) || 0;
            if (count > peakCount) peakCount = count;
          });
          const earliestPeak = Math.min.apply(null,
            numericYears.filter(year => (Number(row.byYear[String(year)]) || 0) === peakCount));
          invariant(row.peakYear === earliestPeak,
            `lifeline row ${row.person_id} peakYear disagrees with byYear`);
        }
        invariant(Array.isArray(row.dots) && row.dots.length === numericYears.length,
          `lifeline row ${row.person_id} annual dots missing`);
        row.dots.forEach(dot => {
          invariant(typeof dot.year === "number" && row.byYear[String(dot.year)] === dot.count,
            `lifeline row ${row.person_id} dot count/year mismatch`);
          const expX = yearToX(dot.year, left, right);
          invariant(Math.abs(dot.cx - expX) < 1e-6,
            `lifeline row ${row.person_id} dot x mismatch`);
          invariant(dot.cx >= left - 1e-6 && dot.cx <= right + 1e-6,
            `lifeline row ${row.person_id} dot outside plot`);
          invariant(dot.r > 0 && dot.r <= 3.000001,
            `lifeline row ${row.person_id} dot radius invalid`);
        });
      }
      if (isObject(row.typeCounts)) {
        const typeSum = Object.values(row.typeCounts)
          .reduce((acc, value) => acc + (Number(value) || 0), 0);
        invariant(typeSum === row.total, `lifeline row ${row.person_id} typeCounts sum != total`);
      }
      const expY = rowTop + index * rowH;
      invariant(Math.abs(row.y - expY) < 1e-6, `lifeline row ${row.person_id} y mismatch`);
      invariant(Math.abs(row.cy - (expY + rowH / 2)) < 1e-6,
        `lifeline row ${row.person_id} cy mismatch`);
      const expX1 = yearToX(row.firstInteraction, left, right);
      const expX2 = Math.max(expX1 + 2, yearToX(row.lastInteraction, left, right));
      invariant(Math.abs(row.x1 - expX1) < 1e-6 && Math.abs(row.x2 - expX2) < 1e-6,
        `lifeline row ${row.person_id} bar coordinates mismatch`);
      invariant(row.x2 >= row.x1 && row.x1 >= left - 1e-6 && row.x2 <= right + 1e-6,
        `lifeline row ${row.person_id} bar outside plot`);
      invariant(row.color === riverColor(row.primary_circle),
        `lifeline row ${row.person_id} circle color mismatch`);
      const expectedOpacity = spotId
        ? (String(spotId) === String(row.person_id) ? 1 : SPOT_DIM)
        : 1;
      invariant(Math.abs(row.opacity - expectedOpacity) < 1e-9,
        `lifeline row ${row.person_id} opacity ${row.opacity} != ${expectedOpacity}`);
      if (row.opacity === SPOT_DIM) dimCount += 1;
    });
    if (spotId && actualIds.includes(spotId)) {
      invariant(dimCount === layout.length - 1,
        `spotlight must dim remaining ${layout.length - 1} rows to 0.16, got ${dimCount}`);
    }
    const badges = layout.badges || [];
    invariant(Array.isArray(badges) && badges.length === 3,
      "lifeline layout must provide exactly three red badges");
    const expectedChars = ["①", "②", "③"];
    const expectedLabels = ["往来最密", "相伴最久", "晚岁新声"];
    const expectedBadgePeople = pickBadges(layout);
    badges.forEach((badge, index) => {
      invariant(badge.ch === expectedChars[index] && badge.label === expectedLabels[index],
        `lifeline badge ${index} label/chapter mismatch`);
      invariant(badge.person_id === expectedBadgePeople[index].person.person_id,
        `lifeline badge ${index} person mismatch`);
      invariant(badge.rowIndex >= 0 && badge.rowIndex < layout.length,
        `lifeline badge ${index} row index invalid`);
      const row = layout[badge.rowIndex];
      invariant(row && row.person_id === badge.person_id,
        `lifeline badge ${index} does not match its row`);
      invariant(badge.cy === row.cy, `lifeline badge ${index} y mismatch`);
      invariant(badge.flip === (row.x2 > right - 96),
        `lifeline badge ${index} boundary flip mismatch`);
    });
    if (layout.total != null) {
      const expectedTotal = layout.reduce((sum, row) => sum + (Number(row.total) || 0), 0);
      invariant(layout.total === expectedTotal, "lifeline total does not conserve row totals");
    }
    return layout;
  }

  function validateFlows(layout, source, options) {
    const opts = options || {};
    invariant(Array.isArray(layout), "flows layout must be an array");
    const sourceData = source != null
      ? normalizeRiverData(source)
      : (layout.sourceData || { persons: layout.sourcePersons || [], layerNames: layout.layerNames || DEFAULT_LAYERS });
    const expected = aggregateFlows(sourceData);
    const expectedPairs = [];
    expected.circles.forEach(circle => {
      expected.types.forEach(type => {
        const value = expected.matrix[circle] && expected.matrix[circle][type]
          ? expected.matrix[circle][type] : 0;
        if (value > 0) expectedPairs.push({ c: circle, n: type, value });
      });
    });
    invariant(layout.length === expectedPairs.length,
      `flow count ${layout.length} != expected ${expectedPairs.length}`);
    const expectedMap = new Map();
    expectedPairs.forEach(item => expectedMap.set(`${item.c}\u0000${item.n}`, item));
    const seen = new Set();
    const scale = Number(layout.scale);
    invariant(expected.total === 0 ? scale === 0 : (Number.isFinite(scale) && scale > 0),
      "flow scale must be positive for nonzero totals");
    let sumValues = 0;
    layout.forEach((flow, index) => {
      invariant(isObject(flow), `flow ${index} is not an object`);
      const key = `${flow.c}\u0000${flow.n}`;
      invariant(expectedMap.has(key), `unexpected or duplicate flow: ${flow.c} -> ${flow.n}`);
      invariant(!seen.has(key), `duplicate flow: ${flow.c} -> ${flow.n}`);
      seen.add(key);
      const wanted = expectedMap.get(key);
      invariant(flow.source === flow.c && flow.target === flow.n,
        `flow endpoints disagree for ${flow.c} -> ${flow.n}`);
      invariant(flow.value === wanted.value && flow.count === wanted.value,
        `flow value ${flow.value} != raw type count ${wanted.value} for ${flow.c} -> ${flow.n}`);
      invariant(flow.width > 0 && Math.abs(flow.width - flow.value * scale) < 1e-6,
        `flow width not strictly proportional for ${flow.c} -> ${flow.n}`);
      invariant(flow.height === flow.width && flow.h === flow.width,
        `flow height aliases disagree for ${flow.c} -> ${flow.n}`);
      invariant(typeof flow.path === "string" && flow.path === flow.d,
        `flow path missing for ${flow.c} -> ${flow.n}`);
      invariant(flow.path.startsWith("M") && flow.path.includes(" C") && flow.path.endsWith("Z"),
        `flow path is not a closed cubic Bezier band for ${flow.c} -> ${flow.n}`);
      invariant(flow.color === riverColor(flow.c),
        `flow color mismatch for ${flow.c} -> ${flow.n}`);
      invariant(flow.opacity >= 0 && flow.opacity <= 1,
        `flow opacity out of range for ${flow.c} -> ${flow.n}`);
      invariant(flow.y1 >= Number(layout.top) - 1e-6,
        `flow lies above Sankey area for ${flow.c} -> ${flow.n}`);
      sumValues += flow.value;
    });
    invariant(sumValues === expected.total,
      `flow values sum ${sumValues} != expected ${expected.total}`);
    if (layout.total != null) {
      invariant(layout.total === expected.total, "flow total mismatch");
    }
    const leftNodes = layout.leftNodes || [];
    const rightNodes = layout.rightNodes || [];
    invariant(leftNodes.length === sourceData.layerNames.length,
      "left Sankey node count mismatch");
    invariant(rightNodes.length === expected.types.length,
      "right Sankey node count mismatch");
    leftNodes.forEach(node => {
      invariant(expected.circleTotals[node.id] === node.total,
        `left node total mismatch: ${node.id}`);
      invariant(expected.circleCounts[node.id] === node.count,
        `left node person count mismatch: ${node.id}`);
      invariant(Math.abs(node.height - node.total * scale) < 1e-6,
        `left node height not proportional: ${node.id}`);
      invariant(node.label === `${node.id} ${node.count}人 / ${node.total}次`,
        `left node label mismatch: ${node.id}`);
      invariant(node.color === riverColor(node.id),
        `left node color mismatch: ${node.id}`);
      invariant(node.opacity >= NODE_DIM - 1e-9 && node.opacity <= 1,
        `left node opacity invalid: ${node.id}`);
    });
    rightNodes.forEach(node => {
      invariant(expected.typeTotals[node.id] === node.total,
        `right node total mismatch: ${node.id}`);
      invariant(Math.abs(node.height - node.total * scale) < 1e-6,
        `right node height not proportional: ${node.id}`);
      invariant(node.label === `${node.id} ${node.total}次`,
        `right node label mismatch: ${node.id}`);
      invariant(node.opacity >= NODE_DIM - 1e-9 && node.opacity <= 1,
        `right node opacity invalid: ${node.id}`);
    });
    const focus = opts.focus != null ? opts.focus : layout.focus;
    if (focus) {
      layout.forEach(flow => {
        const expectedOpacity = flowOpacity(flow, focus);
        invariant(Math.abs(flow.opacity - expectedOpacity) < 1e-9,
          `flow opacity does not match focus for ${flow.c} -> ${flow.n}`);
      });
      leftNodes.forEach(node => {
        const expectedOpacity = nodeOpacity(Object.assign({}, node, { kind: "circle" }), focus, layout);
        invariant(Math.abs(node.opacity - expectedOpacity) < 1e-9,
          `left node opacity does not match focus: ${node.id}`);
      });
      rightNodes.forEach(node => {
        const expectedOpacity = nodeOpacity(Object.assign({}, node, { kind: "type" }), focus, layout);
        invariant(Math.abs(node.opacity - expectedOpacity) < 1e-9,
          `right node opacity does not match focus: ${node.id}`);
      });
    }
    return layout;
  }

  const LIFELINES_CSS = `
.river-stage{position:absolute;inset:0;display:grid;grid-template-columns:minmax(0,1fr) 366px}
.river-main{position:relative;flex:1 1 0;min-width:0;height:100vh;overflow:hidden;background:transparent}
.river-main.life{overflow:hidden!important}
.river-main.life .river-head{display:none!important}
.river-main.life .river-cards{display:none!important}
.river-head{position:absolute;left:42px;top:28px;z-index:30;pointer-events:none;display:flex;gap:14px;align-items:flex-start;max-width:372px}
.river-head .river-seal{flex:0 0 36px;width:36px;height:64px;writing-mode:vertical-rl;text-orientation:upright;display:flex;align-items:center;justify-content:center;border:2px solid #9A3B25;color:#9A3B25;background:rgba(244,241,234,.35);font-family:"KaiTi","STKaiti",serif;font-size:19px;letter-spacing:.08em;line-height:1.05;border-radius:2px;transform:rotate(-1.5deg)}
.river-head .river-eyebrow{font-size:11.5px;letter-spacing:.28em;color:#A92B22;font-weight:700;margin-bottom:4px}
.river-head h2{margin:0 0 6px;font-family:"Noto Serif SC","Source Han Serif SC","Songti SC","SimSun",serif;font-size:42px;line-height:1.08;letter-spacing:.09em;color:#221B12;font-weight:800}
.river-head .river-sub{margin:0;padding-left:10px;border-left:3px solid #9A3B25;font-size:12.5px;line-height:1.65;color:#3A2E22;max-width:300px}
.river-toggle{position:absolute;top:22px;right:24px;left:auto;bottom:auto;z-index:42;display:flex;gap:6px}
.river-toggle button{border:1px solid rgba(58,46,34,.35);background:rgba(244,241,234,.9);padding:6px 12px;font-size:12px;border-radius:999px;cursor:pointer;color:#3A2E22;font-family:"Noto Serif SC","Source Han Serif SC","Songti SC","SimSun",serif;transition:background .16s,color .16s,border-color .16s}
.river-toggle button:hover{border-color:#9A3B25;color:#9A3B25}
.river-toggle button.active{background:#B86D4F;color:#fff;border-color:#B86D4F}
.river-cards{position:absolute;inset:0;pointer-events:none;z-index:8}
.river-side{width:366px;height:100vh;overflow:auto;overscroll-behavior:contain;padding:26px 24px 42px;background:linear-gradient(180deg,rgba(244,241,234,.96),rgba(239,231,216,.92) 58%,rgba(230,207,170,.88));border-left:1px solid rgba(58,46,34,.16);box-shadow:-12px 0 28px rgba(58,46,34,.12);position:relative;z-index:40;box-sizing:border-box}
.river-side .river-kicker{font-size:11.5px;letter-spacing:.3em;color:#A92B22;font-weight:700;margin-bottom:6px}
.river-side h2{font-family:"Noto Serif SC","Source Han Serif SC","Songti SC","SimSun",serif;font-size:31px;line-height:1.25;margin:0 0 12px;letter-spacing:.04em;color:#221B12}
.river-side h4{font-size:12px;letter-spacing:.16em;color:#9A3B25;margin:20px 0 8px;font-weight:700}
.river-side p{font-size:13px;line-height:1.85;color:#3A2E22}
.river-side .drop::first-letter{float:left;font-size:46px;line-height:.88;padding:4px 7px 0 0;color:#A92B22;font-family:Georgia,"Times New Roman",serif;font-weight:700}
.river-rule{height:1px;margin:16px 0;background:linear-gradient(90deg,rgba(58,46,34,.28),rgba(58,46,34,.08),transparent)}
.river-big4{display:grid;grid-template-columns:1fr 1fr;gap:14px 16px;margin:14px 0 4px}
.river-big4 div{border-top:1px solid rgba(90,79,64,.28);padding-top:7px;font-size:11px;color:#5A4F40}
.river-big4 b{display:block;font-family:Georgia,"Times New Roman",serif;font-size:30px;line-height:1.05;color:#221B12;margin-bottom:2px}
.river-best{list-style:none;padding:0;margin:6px 0 0}
.river-best li{display:flex;justify-content:space-between;gap:10px;border-bottom:1px solid rgba(90,79,64,.15);padding:7px 0;font-size:12px;color:#3A2E22}
.river-best li b{font-weight:800;color:#221B12}
.river-best li span{color:#8A7757;font-family:Georgia,"Times New Roman",serif}
.river-back{width:100%;border:1px solid rgba(122,43,28,.55);background:#8F3421;color:#F4F1EA;padding:9px 12px;font-size:12.5px;letter-spacing:.04em;border-radius:2px;cursor:pointer;font-family:"Noto Serif SC","Source Han Serif SC","Songti SC","SimSun",serif;margin:0 0 16px}
.river-back:hover{background:#7B2B1B}
.river-svg{display:block;width:100%;height:100%;background:transparent}
.life-title{font-family:"Noto Serif SC","Source Han Serif SC","Songti SC","SimSun",serif;font-size:14px;font-weight:800;fill:#221B12}
.life-sub{font-size:9.5px;fill:#8A7757}
.life-grid{stroke:rgba(90,79,64,.13);stroke-width:.7}
.life-axis-label{font-size:8px;fill:#8A7757}
.life-row{cursor:pointer;transition:opacity .16s ease}
.life-row:hover .life-name{fill:#9A3B25}
.life-bar{stroke-linecap:round;opacity:.88;transition:stroke-width .16s ease}
.life-row.selected .life-bar{opacity:1}
.life-row.selected .life-name{font-weight:800;fill:#221B12}
.life-name{font-size:8.5px;fill:#221B12;font-family:"Noto Serif SC","Source Han Serif SC","Songti SC","SimSun",serif}
.life-dot{fill:#15120E;stroke:#F4F1EA;stroke-width:.45;opacity:.88}
.life-badge{pointer-events:none}
.life-period{opacity:.42}
.life-period-label{font-size:8.5px;fill:#3A2E22;font-weight:700}
.sk-title{font-size:12.5px;font-weight:800;fill:#221B12;font-family:"Noto Serif SC","Source Han Serif SC","Songti SC","SimSun",serif}
.sk-note{font-size:9px;fill:#8A7757}
.sk-flow{cursor:pointer;transition:opacity .14s ease}
.sk-node-l,.sk-node-r{cursor:pointer;transition:opacity .14s ease}
.sk-node-label{font-size:9px;fill:#221B12;font-weight:600;font-family:"Noto Serif SC","Source Han Serif SC","Songti SC","SimSun",serif}
.sk-node-r .sk-node-label{fill:#3A2E22}
.life-tip{position:fixed;z-index:100002;background:rgba(30,22,14,.92);color:#F4F1EA;padding:5px 8px;font-size:11px;border-radius:3px;pointer-events:none;box-shadow:0 4px 12px rgba(21,18,14,.22)}
@media(max-width:1100px){.river-toggle{top:16px;right:16px}.river-side{padding:22px 18px 36px}}
@media(max-width:900px){.river-stage{grid-template-columns:1fr;grid-template-rows:60vh auto;overflow:auto}.river-main{height:60vh;min-height:420px}.river-side{width:100%;height:auto;min-height:50vh;border-left:0}}
`;

  function ensureStyles(doc) {
    if (!doc || !doc.head || doc.getElementById("hbh-lifelines-style")) return;
    const style = doc.createElement("style");
    style.id = "hbh-lifelines-style";
    style.textContent = LIFELINES_CSS;
    doc.head.appendChild(style);
  }

  function svgEl(doc, tag, attrs) {
    const el = doc.createElementNS("http://www.w3.org/2000/svg", tag);
    const map = attrs || {};
    Object.keys(map).forEach(key => {
      if (map[key] != null) el.setAttribute(key, String(map[key]));
    });
    return el;
  }

  let tipElement = null;
  function showTip(doc, event, text) {
    if (!doc || !doc.body) return;
    if (!tipElement || tipElement.ownerDocument !== doc) {
      tipElement = doc.createElement("div");
      tipElement.className = "life-tip";
      tipElement.style.display = "none";
      doc.body.appendChild(tipElement);
    }
    const clientX = event && typeof event.clientX === "number" ? event.clientX : 0;
    const clientY = event && typeof event.clientY === "number" ? event.clientY : 0;
    tipElement.textContent = text;
    tipElement.style.left = `${clientX + 12}px`;
    tipElement.style.top = `${clientY + 12}px`;
    tipElement.style.display = "block";
  }

  function hideTip() {
    if (tipElement) tipElement.style.display = "none";
  }

  function renderLifelineSide(life, riverData, options) {
    const opts = options || {};
    const people = life || [];
    const allPersons = riverData && Array.isArray(riverData.persons)
      ? riverData.persons : (life && life.allPersons ? life.allPersons : []);
    const totalAll = allPersons.reduce((sum, person) => sum + (Number(person.total) || 0), 0);
    const spot = opts.spot != null ? opts.spot : (life && life.spot != null ? life.spot : null);
    const badges = (life && life.badges) || [];
    const badgeA = badges[0] ? badges[0].person : null;
    const badgeB = badges[1] ? badges[1].person : null;
    const badgeC = badges[2] ? badges[2].person : null;
    return '<div class="river-kicker">生命线</div><h2>前48人 · 往来一束</h2>' +
      `<p class="drop">按相识之年从早到晚铺开往来最密的${people.length}位师友，一线一人，鼓点为当年往来频次；下半幅以桑基流带汇入往来形态。点击任一行开启聚光，点空白复原。</p>` +
      '<div class="river-rule"></div>' +
      `<div class="river-big4"><div><b>${people.length}</b><span>精选人物</span></div>` +
      `<div><b>${spot ? "1" : "0"}</b><span>聚光行</span></div>` +
      `<div><b>${allPersons.length}</b><span>核验人数</span></div>` +
      `<div><b>${totalAll}</b><span>往来总次</span></div></div>` +
      '<h4>读图提示</h4><ul class="river-best">' +
      `<li><b>① 往来最密</b><span>${esc(badgeA ? badgeA.standard_name : "—")}</span></li>` +
      `<li><b>② 相伴最久</b><span>${esc(badgeB ? badgeB.standard_name : "—")}</span></li>` +
      `<li><b>③ 晚岁新声</b><span>${esc(badgeC ? badgeC.standard_name : "—")}</span></li>` +
      '</ul><p style="font-size:11.5px;color:#5A4F40;margin-top:14px">上半幅生命线 48 人同屏收在 54% 高度，下半幅 42% 直陈桑基；流带宽度严格正比于未平滑的核验往来次数。</p>';
  }

  function setFocusStyles(svg, flows, focus, hover) {
    const active = hover || focus || null;
    svg.querySelectorAll(".sk-flow").forEach(el => {
      const c = el.getAttribute("data-c");
      const n = el.getAttribute("data-n");
      const flow = { c, n };
      let opacity = flowOpacity(flow, focus);
      if (hover) {
        let hit;
        if (hover.kind === "flow") hit = hover.c === c && hover.n === n;
        else if (hover.kind === "circle") hit = hover.c === c;
        else if (hover.kind === "type") hit = hover.n === n;
        else hit = false;
        opacity = hit ? FLOW_FOCUS : FLOW_DIM;
      }
      el.setAttribute("opacity", String(opacity));
    });
    svg.querySelectorAll(".sk-node-l").forEach(el => {
      const id = el.getAttribute("data-c");
      let opacity;
      if (hover) opacity = (!hover.c || hover.c === id) ? 1 : NODE_DIM;
      else opacity = nodeOpacity({ id, kind: "circle" }, focus, flows);
      el.setAttribute("opacity", String(opacity));
    });
    svg.querySelectorAll(".sk-node-r").forEach(el => {
      const id = el.getAttribute("data-n");
      let opacity;
      if (hover) opacity = (!hover.n || hover.n === id) ? 1 : NODE_DIM;
      else opacity = nodeOpacity({ id, kind: "type" }, focus, flows);
      el.setAttribute("opacity", String(opacity));
    });
    return active;
  }

  function renderLifelines(options) {
    const opts = options || {};
    const doc = opts.document || (typeof document !== "undefined" ? document : null);
    if (!doc) return null;
    ensureStyles(doc);
    let root = opts.root || null;
    if (typeof root === "string") root = doc.querySelector(root);
    if (!root) root = doc.querySelector(".river-stage") || doc.querySelector("#river") || doc.body;
    if (!root) return null;
    const scope = root.closest && root.closest(".river-stage")
      ? root.closest(".river-stage")
      : (root.querySelector && root.querySelector("#river-main") ? root : root.parentElement || root);
    const main = opts.main || root.querySelector("#river-main") ||
      (scope && scope.querySelector && scope.querySelector("#river-main")) || root;
    const svg = opts.svg || root.querySelector("#river-svg") ||
      (main && main.querySelector && main.querySelector("#river-svg"));
    if (!svg) return null;
    const side = opts.side || root.querySelector("#river-side") ||
      (scope && scope.querySelector && scope.querySelector("#river-side"));
    const cards = opts.cards || root.querySelector("#river-cards") ||
      (main && main.querySelector && main.querySelector("#river-cards"));
    const state = opts.state || {};
    const riverState = state.river || state;
    const riverData = opts.river || opts.data || state.riverData ||
      (typeof global !== "undefined" && global.HBH_RIVER) || null;
    const normalized = normalizeRiverData(riverData);
    const width = Math.max(320, Number(opts.width) || Number(main.clientWidth) ||
      (doc.defaultView && doc.defaultView.innerWidth ? doc.defaultView.innerWidth - 366 : 1000));
    const height = Math.max(300, Number(opts.height) || Number(main.clientHeight) ||
      (doc.defaultView && doc.defaultView.innerHeight ? doc.defaultView.innerHeight : 800));
    const spot = opts.selected != null ? opts.selected
      : (opts.spot != null ? opts.spot : (riverState.spot != null ? riverState.spot : null));
    const sankeyFocus = opts.sankeyFocus != null ? opts.sankeyFocus
      : (riverState.sankey != null ? riverState.sankey : null);
    const life = buildLifelines(normalized, {
      width, height, selected: spot, assets: opts.assets, notes: opts.notes
    });
    const topH = height * 0.54;
    const sankeyTop = height * 0.56;
    const sankeyH = height * 0.42;
    const sankeyBottom = Math.min(height - 8, sankeyTop + sankeyH - 6);
    const skTop = sankeyTop + 26;
    const avail = Math.max(120, sankeyBottom - skTop);
    const left = 88;
    const right = width - 52;
    const flows = buildFlows(normalized, {
      width, top: skTop, available: avail, lx: left + 96, rx: width - 168,
      focus: sankeyFocus
    });
    if (main) {
      main.classList.add("life");
      main.style.overflow = "hidden";
    }
    if (cards) cards.innerHTML = "";
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.style.width = "100%";
    svg.style.height = "100%";
    svg.classList.add("river-svg");
    while (svg.firstChild) svg.removeChild(svg.firstChild);

    const rerender = next => {
      const merged = Object.assign({}, opts, next || {});
      merged.state = state;
      merged.selected = riverState.spot != null ? riverState.spot : merged.selected;
      merged.sankeyFocus = riverState.sankey != null ? riverState.sankey : merged.sankeyFocus;
      return renderLifelines(merged);
    };

    const title = svgEl(doc, "text", {
      x: 44, y: 20, "font-size": 14, "font-weight": 800, fill: COLORS.ink, "class": "life-title"
    });
    title.textContent = "交游生命线";
    svg.appendChild(title);
    const sub = svgEl(doc, "text", {
      x: 132, y: 20, "font-size": 9.5, fill: COLORS.inkFaint, "class": "life-sub"
    });
    sub.textContent = "前48位师友 · 按初识年升序 / 末次年降序 / 总次降序 · 上幅往来瀑布，下幅六圈→形态";
    svg.appendChild(sub);

    const rowTop = life.rowTop;
    const rowBottom = life.rowBottom;
    for (let year = 1870; year <= 1950; year += 10) {
      const x = yearToX(year, left, right);
      svg.appendChild(svgEl(doc, "line", {
        x1: x, y1: rowTop - 4, x2: x, y2: rowBottom + 2,
        stroke: "rgba(90,79,64,.13)", "stroke-width": 0.7, "class": "life-grid"
      }));
      const tick = svgEl(doc, "text", {
        x, y: rowTop - 8, "text-anchor": "middle", "font-size": 8,
        fill: COLORS.inkFaint, "class": "life-axis-label"
      });
      tick.textContent = String(year);
      svg.appendChild(tick);
    }

    life.forEach(row => {
      const group = svgEl(doc, "g", {
        "class": "life-row" + (row.selected ? " selected" : ""),
        "data-person-id": row.person_id,
        "data-person": row.person_id,
        "data-circle": row.primary_circle,
        opacity: row.opacity,
        style: "cursor:pointer",
        tabindex: "0",
        role: "button",
        "aria-label": `${row.standard_name}｜${row.primary_circle}｜${row.total}次｜${row.firstInteraction}–${row.lastInteraction}`
      });
      const barH = Math.max(1.8, row.rowHeight * 0.46);
      const bar = svgEl(doc, "line", {
        x1: row.x1, y1: row.cy, x2: row.x2, y2: row.cy,
        stroke: row.color, "stroke-width": barH,
        "stroke-linecap": "round", opacity: 0.88, "class": "life-bar"
      });
      const name = svgEl(doc, "text", {
        x: left - 7, y: row.cy + 3, "text-anchor": "end", "font-size": 8.5,
        fill: COLORS.ink, "class": "life-name",
        "font-family": "Noto Serif SC, Source Han Serif SC, Songti SC, SimSun, serif"
      });
      name.textContent = row.standard_name;
      group.appendChild(bar);
      group.appendChild(name);
      row.dots.forEach(dot => {
        group.appendChild(svgEl(doc, "circle", {
          cx: dot.cx, cy: row.cy, r: dot.r, fill: COLORS.inkDeep,
          stroke: COLORS.paper, "stroke-width": 0.45, opacity: 0.88, "class": "life-dot"
        }));
      });
      const rowKey = row.person_id;
      const toggleSpot = event => {
        if (event) {
          event.stopPropagation();
          event.preventDefault();
        }
        if (typeof opts.onSpot === "function") {
          const next = riverState.spot === rowKey ? null : rowKey;
          opts.onSpot(next, row);
        }
        riverState.spot = riverState.spot === rowKey ? null : rowKey;
        if (state.river) state.river.spot = riverState.spot;
        if (typeof opts.onSelect === "function") opts.onSelect(riverState.spot, row);
        hideTip();
        rerender();
      };
      group.addEventListener("click", toggleSpot);
      group.addEventListener("keydown", event => {
        if (event.key === "Enter" || event.key === " ") toggleSpot(event);
      });
      const tipText = `${row.standard_name}｜${row.primary_circle}｜${row.total}次｜${row.firstInteraction}–${row.lastInteraction}`;
      group.addEventListener("mouseenter", event => showTip(doc, event, tipText));
      group.addEventListener("mousemove", event => showTip(doc, event, tipText));
      group.addEventListener("mouseleave", hideTip);
      svg.appendChild(group);
    });

    const periods = [
      { s: 1865, e: 1907, n: "徽州·金华", fill: "rgba(176,106,58,.42)" },
      { s: 1907, e: 1937, n: "上海", fill: "rgba(63,94,110,.42)" },
      { s: 1937, e: 1948, n: "北平", fill: "rgba(90,79,64,.36)" },
      { s: 1948, e: 1955, n: "杭州", fill: "rgba(156,75,67,.38)" }
    ];
    const bandY = topH - 14;
    periods.forEach(period => {
      const x1 = yearToX(period.s, left, right);
      const x2 = yearToX(period.e, left, right);
      svg.appendChild(svgEl(doc, "rect", {
        x: x1, y: bandY, width: Math.max(2, x2 - x1 - 1), height: 8,
        fill: period.fill, rx: 1, "class": "life-period"
      }));
      const label = svgEl(doc, "text", {
        x: x1 + 3, y: bandY - 2, "font-size": 8.5, fill: COLORS.inkMuted,
        "font-weight": 700, "class": "life-period-label"
      });
      label.textContent = period.n;
      svg.appendChild(label);
    });

    life.badges.forEach(badge => {
      const group = svgEl(doc, "g", {
        "class": "life-badge", "data-badge": badge.ch,
        "data-person-id": badge.person_id
      });
      group.appendChild(svgEl(doc, "circle", {
        cx: badge.bx, cy: badge.cy, r: 8.5, fill: COLORS.redBright,
        stroke: "rgba(244,241,234,.9)", "stroke-width": 1
      }));
      const ch = svgEl(doc, "text", {
        x: badge.bx, y: badge.cy + 3.5, "text-anchor": "middle",
        "font-size": 10, "font-weight": 700, fill: "#F4F1EA"
      });
      ch.textContent = badge.ch;
      group.appendChild(ch);
      const label = svgEl(doc, "text", {
        x: badge.flip ? badge.bx - 12 : badge.bx + 12, y: badge.cy + 3.5,
        "text-anchor": badge.flip ? "end" : "start", "font-size": 9.5,
        "font-weight": 700, fill: COLORS.redBright
      });
      label.textContent = badge.label;
      group.appendChild(label);
      svg.appendChild(group);
    });

    const skTitle = svgEl(doc, "text", {
      x: 44, y: sankeyTop + 16, "font-size": 14, "font-weight": 800,
      fill: COLORS.ink, "class": "sk-title"
    });
    skTitle.textContent = "六圈交游 → 往来形态";
    svg.appendChild(skTitle);
    const skNote = svgEl(doc, "text", {
      x: 180, y: sankeyTop + 16, "font-size": 9, fill: COLORS.inkFaint, "class": "sk-note"
    });
    skNote.textContent = "下图 · 六圈交游 → 往来之形态 · 流带宽度正比于核验往来次数 · 悬停或点击节点与流带联动高亮";
    svg.appendChild(skNote);

    const flowLayer = svgEl(doc, "g", { "class": "sk-flows" });
    flows.forEach(flow => {
      const path = svgEl(doc, "path", {
        d: flow.path, fill: flow.color, opacity: flow.opacity,
        stroke: "none", "data-c": flow.c, "data-n": flow.n,
        "class": "sk-flow", style: "cursor:pointer",
        "data-value": flow.value
      });
      const tip = `${flow.c} → ${flow.n}：${flow.value} 次`;
      path.addEventListener("mouseenter", event => {
        setFocusStyles(svg, flows, sankeyFocus, { kind: "flow", c: flow.c, n: flow.n });
        showTip(doc, event, tip);
      });
      path.addEventListener("mousemove", event => showTip(doc, event, tip));
      path.addEventListener("mouseleave", () => {
        hideTip();
        setFocusStyles(svg, flows, sankeyFocus, null);
      });
      path.addEventListener("click", event => {
        event.stopPropagation();
        const current = riverState.sankey;
        riverState.sankey = current && current.kind === "flow" &&
          current.c === flow.c && current.n === flow.n
          ? null : { kind: "flow", c: flow.c, n: flow.n };
        if (state.river) state.river.sankey = riverState.sankey;
        hideTip();
        rerender();
      });
      flowLayer.appendChild(path);
    });
    svg.appendChild(flowLayer);

    const leftLayer = svgEl(doc, "g", { "class": "sk-nodes-left" });
    flows.leftNodes.forEach(node => {
      const group = svgEl(doc, "g", {
        "class": "sk-node-l", "data-c": node.id, opacity: node.opacity,
        style: "cursor:pointer", tabindex: "0", role: "button",
        "aria-label": node.label
      });
      group.appendChild(svgEl(doc, "rect", {
        x: node.x, y: node.y, width: Math.max(2, node.width),
        height: Math.max(1, node.height), fill: node.color, rx: 1
      }));
      const text = svgEl(doc, "text", {
        x: node.labelX, y: node.labelY, "text-anchor": "end",
        "font-size": 9, fill: COLORS.ink, "font-weight": 600, "class": "sk-node-label"
      });
      text.textContent = node.label;
      group.appendChild(text);
      const tip = `${node.id}：${node.count} 人，往来 ${node.total} 次`;
      const activate = () => {
        const current = riverState.sankey;
        riverState.sankey = current && current.kind === "circle" && current.c === node.id
          ? null : { kind: "circle", c: node.id };
        if (state.river) state.river.sankey = riverState.sankey;
        hideTip();
        rerender();
      };
      group.addEventListener("mouseenter", event => {
        setFocusStyles(svg, flows, sankeyFocus, { kind: "circle", c: node.id });
        showTip(doc, event, tip);
      });
      group.addEventListener("mousemove", event => showTip(doc, event, tip));
      group.addEventListener("mouseleave", () => {
        hideTip();
        setFocusStyles(svg, flows, sankeyFocus, null);
      });
      group.addEventListener("click", event => { event.stopPropagation(); activate(); });
      group.addEventListener("keydown", event => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          activate();
        }
      });
      leftLayer.appendChild(group);
    });
    svg.appendChild(leftLayer);

    const rightLayer = svgEl(doc, "g", { "class": "sk-nodes-right" });
    flows.rightNodes.forEach(node => {
      const group = svgEl(doc, "g", {
        "class": "sk-node-r", "data-n": node.id, opacity: node.opacity,
        style: "cursor:pointer", tabindex: "0", role: "button",
        "aria-label": node.label
      });
      group.appendChild(svgEl(doc, "rect", {
        x: node.x, y: node.y, width: Math.max(2, node.width),
        height: Math.max(1, node.height), fill: COLORS.inkMuted, rx: 1
      }));
      const text = svgEl(doc, "text", {
        x: node.labelX, y: node.labelY, "text-anchor": "start",
        "font-size": 9, fill: COLORS.ink, "font-weight": 600, "class": "sk-node-label"
      });
      text.textContent = node.label;
      group.appendChild(text);
      const tip = `${node.id}：${node.total} 次`;
      const activate = () => {
        const current = riverState.sankey;
        riverState.sankey = current && current.kind === "type" && current.n === node.id
          ? null : { kind: "type", n: node.id };
        if (state.river) state.river.sankey = riverState.sankey;
        hideTip();
        rerender();
      };
      group.addEventListener("mouseenter", event => {
        setFocusStyles(svg, flows, sankeyFocus, { kind: "type", n: node.id });
        showTip(doc, event, tip);
      });
      group.addEventListener("mousemove", event => showTip(doc, event, tip));
      group.addEventListener("mouseleave", () => {
        hideTip();
        setFocusStyles(svg, flows, sankeyFocus, null);
      });
      group.addEventListener("click", event => { event.stopPropagation(); activate(); });
      group.addEventListener("keydown", event => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          activate();
        }
      });
      rightLayer.appendChild(group);
    });
    svg.appendChild(rightLayer);

    svg.onclick = () => {
      if (riverState.spot || riverState.sankey) {
        riverState.spot = null;
        riverState.sankey = null;
        if (state.river) {
          state.river.spot = null;
          state.river.sankey = null;
        }
        hideTip();
        rerender();
      }
    };

    if (side) {
      side.innerHTML = renderLifelineSide(life, normalized, { spot });
    }
    const scopeRoot = scope && scope.querySelector ? scope : root;
    syncViewButtons(scopeRoot, "life");
    return {
      life,
      flows,
      width,
      height,
      state,
      rerender,
      buildLifelines,
      buildFlows
    };
  }

  function syncViewButtons(root, view) {
    if (!root || !root.querySelector) return;
    const riverButton = root.querySelector("#view-river");
    const lifeButton = root.querySelector("#view-life");
    if (riverButton) {
      riverButton.classList.toggle("active", view !== "life");
      riverButton.setAttribute("aria-pressed", view !== "life" ? "true" : "false");
    }
    if (lifeButton) {
      lifeButton.classList.toggle("active", view === "life");
      lifeButton.setAttribute("aria-pressed", view === "life" ? "true" : "false");
    }
  }

  function ensureRiverShell(doc, container) {
    let main = container.querySelector("#river-main");
    if (main) return container.querySelector(".river-stage") || container;
    const stage = doc.createElement("div");
    stage.className = "river-stage";
    stage.innerHTML =
      '<div class="river-main" id="river-main">' +
      '<svg id="river-svg" class="river-svg" role="img" aria-label="交游生命线与往来形态桑基图"></svg>' +
      '<div class="river-cards" id="river-cards"></div>' +
      '<div class="river-toggle">' +
      '<button id="view-river" class="active" type="button" aria-pressed="true">长河</button>' +
      '<button id="view-life" type="button" aria-pressed="false">生命线</button>' +
      '</div></div>' +
      '<aside class="river-side" id="river-side" tabindex="0"></aside>';
    container.appendChild(stage);
    return stage;
  }

  function mountLifelines(container, options) {
    const opts = options || {};
    const doc = opts.document || (typeof document !== "undefined" ? document : null);
    if (!doc) return null;
    let root = container || opts.root || doc.querySelector(".river-stage") || doc.querySelector("#river");
    if (typeof root === "string") root = doc.querySelector(root);
    if (!root) return null;
    ensureStyles(doc);
    const scope = ensureRiverShell(doc, root);
    const state = opts.state || {
      river: { view: "life", spot: null, sankey: null, person: null, circle: null }
    };
    if (!state.river) state.river = { view: "life", spot: null, sankey: null, person: null, circle: null };
    const riverData = opts.river || opts.data || state.riverData ||
      (typeof global !== "undefined" && global.HBH_RIVER) || null;
    state.riverData = riverData;
    let lastRender = null;
    const renderCurrent = () => {
      if (state.river.view === "life") {
        lastRender = renderLifelines(Object.assign({}, opts, {
          root: scope, state, river: riverData
        }));
      }
      return lastRender;
    };
    const setView = view => {
      state.river.view = view === "life" ? "life" : "river";
      const main = scope.querySelector("#river-main");
      if (state.river.view === "life") {
        if (typeof opts.onViewChange === "function") opts.onViewChange("life", state);
        renderCurrent();
      } else {
        if (main) main.classList.remove("life");
        if (typeof opts.onViewChange === "function") opts.onViewChange("river", state);
        if (typeof opts.renderRiver === "function") opts.renderRiver(state, scope);
      }
      syncViewButtons(scope, state.river.view);
    };
    const riverButton = scope.querySelector("#view-river");
    const lifeButton = scope.querySelector("#view-life");
    if (riverButton) riverButton.addEventListener("click", () => setView("river"));
    if (lifeButton) lifeButton.addEventListener("click", () => setView("life"));
    const controller = {
      root: scope,
      state,
      getLife: () => lastRender && lastRender.life,
      getFlows: () => lastRender && lastRender.flows,
      render: renderCurrent,
      setView,
      showLife: () => setView("life"),
      showRiver: () => setView("river"),
      destroy: () => {
        if (riverButton) riverButton.replaceWith(riverButton.cloneNode(true));
        if (lifeButton) lifeButton.replaceWith(lifeButton.cloneNode(true));
        hideTip();
      }
    };
    defineHidden(scope, "__lifelinesController", controller);
    if (state.river.view === "life") renderCurrent();
    else syncViewButtons(scope, state.river.view);
    return controller;
  }

  function initLifelines(container, options) {
    return mountLifelines(container, options);
  }

  const api = {
    START_YEAR,
    END_YEAR,
    YEAR_SPAN,
    DEFAULT_LIMIT,
    SPOT_DIM,
    FLOW_REST,
    FLOW_FOCUS,
    FLOW_DIM,
    NODE_DIM,
    DEFAULT_LAYERS,
    COLORS,
    RIVER_COLORS,
    RIVER_TONES,
    RIVER_NOTES,
    LIFELINES_CSS,
    riverColor,
    yearToX,
    orderLifelines,
    buildLifelines,
    buildFlows,
    lifelineRowOpacity,
    flowOpacity,
    nodeOpacity,
    sankeyFocusState,
    validateLifelines,
    validateLifelinesLayout: validateLifelines,
    validateFlows,
    validateFlowsLayout: validateFlows,
    renderLifelineSide,
    renderLifelines,
    renderLifeline: renderLifelines,
    syncViewButtons,
    mountLifelines,
    initLifelines,
    bindLifelines: mountLifelines
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
    module.exports.buildLifelines = buildLifelines;
    module.exports.buildFlows = buildFlows;
    module.exports.orderLifelines = orderLifelines;
    module.exports.flowOpacity = flowOpacity;
    module.exports.nodeOpacity = nodeOpacity;
    module.exports.sankeyFocusState = sankeyFocusState;
    module.exports.validateLifelines = validateLifelines;
    module.exports.validateFlows = validateFlows;
    module.exports.renderLifelines = renderLifelines;
    module.exports.renderLifeline = renderLifelines;
    module.exports.renderLifelineSide = renderLifelineSide;
    module.exports.mountLifelines = mountLifelines;
    module.exports.initLifelines = initLifelines;
  }
  if (global) {
    global.HBHLifelines = api;
    Object.keys(api).forEach(key => {
      if (typeof global[key] === "undefined") global[key] = api[key];
    });
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
