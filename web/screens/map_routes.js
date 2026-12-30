/* Map city nodes and dual-track migration/travel routes for the life map screen. */
(function (global) {
  "use strict";

  var SVG_NS = "http://www.w3.org/2000/svg";
  var DRY_BRUSH_FILTER_ID = "dryBrush";
  var FILTER_URL = "url(#dryBrush)";

  var COLORS = Object.freeze({
    paper: "#F4F1EA",
    paperWarm: "#EFE7D8",
    ink: "#221B12",
    inkDeep: "#15120E",
    inkSoft: "#3A2E22",
    inkMuted: "#5A4F40",
    inkFaint: "#8A7757",
    red: "#9A3B25",
    redBright: "#A92B22",
    redOchre: "#9A4A2C",
    blue: "#2D6670",
    blue2: "#3F5E6E",
    trailGold: "#BFA77F"
  });

  var CITY_COORDS = Object.freeze({
    "金华": Object.freeze([1582, 908]),
    "歙县": Object.freeze([1490, 846]),
    "黄山": Object.freeze([1452, 805]),
    "杭州": Object.freeze([1700, 812]),
    "绍兴": Object.freeze([1748, 846]),
    "宁波": Object.freeze([1840, 884]),
    "嘉兴": Object.freeze([1766, 760]),
    "苏州": Object.freeze([1736, 724]),
    "上海": Object.freeze([1824, 720]),
    "无锡": Object.freeze([1694, 692]),
    "南京": Object.freeze([1588, 684]),
    "扬州": Object.freeze([1598, 628]),
    "镇江": Object.freeze([1616, 596]),
    "芜湖": Object.freeze([1512, 726]),
    "安庆": Object.freeze([1378, 778]),
    "武汉": Object.freeze([1288, 836]),
    "长沙": Object.freeze([1262, 1008]),
    "福州": Object.freeze([1685, 1050]),
    "武夷山": Object.freeze([1575, 998]),
    "桂林": Object.freeze([1160, 1112]),
    "广州": Object.freeze([1352, 1192]),
    "香港": Object.freeze([1418, 1254]),
    "北京": Object.freeze([1485, 250]),
    "天津": Object.freeze([1552, 318]),
    "济南": Object.freeze([1515, 470]),
    "泰山": Object.freeze([1520, 492]),
    "成都": Object.freeze([852, 878]),
    "重庆": Object.freeze([960, 960]),
    "峨眉山": Object.freeze([782, 936])
  });

  var CITY_NAMES = Object.freeze(Object.keys(CITY_COORDS));
  var IMPORTANT_CITIES = Object.freeze([
    "北京", "上海", "杭州", "金华", "歙县", "广州",
    "香港", "桂林", "南京", "苏州", "黄山", "福州"
  ]);
  var IMPORTANT_SET = Object.freeze(IMPORTANT_CITIES.reduce(function (acc, name) {
    acc[name] = true;
    return acc;
  }, {}));

  var STATIC_ALIASES = Object.freeze({
    "沪": "上海",
    "北平": "北京",
    "杭": "杭州",
    "西湖": "杭州",
    "徽州": "歙县",
    "潭渡": "歙县",
    "穗": "广州",
    "广东": "广州",
    "栖霞山": "南京",
    "金陵": "南京",
    "苏": "苏州",
    "福建": "福州",
    "泰安": "泰山",
    "武昌": "武汉",
    "汉口": "武汉"
  });

  var MIGRATION_ROUTES = Object.freeze([
    Object.freeze({
      id: 1, index: 0, from: "金华", to: "歙县",
      startYear: 1865, endYear: 1865, width: 4, bend: 0.18
    }),
    Object.freeze({
      id: 2, index: 1, from: "歙县", to: "上海",
      startYear: 1866, endYear: 1907, width: 6, bend: 0.18
    }),
    Object.freeze({
      id: 3, index: 2, from: "上海", to: "北京",
      startYear: 1908, endYear: 1937, width: 5, bend: -0.34
    }),
    Object.freeze({
      id: 4, index: 3, from: "北京", to: "杭州",
      startYear: 1938, endYear: 1948, width: 5, bend: 0.18
    })
  ]);

  var TRAVEL_BEND = 0.12;
  var TRAVEL_FUTURE_OPACITY = 0.025;
  var TRAVEL_PAST_OPACITY = 0.18;
  var TRAVEL_CURRENT_OPACITY = 0.44;
  var TRAVEL_CURRENT_WIDTH = 1.45;
  var TRAVEL_BASE_WIDTH = 1.05;
  var ACTIVE_WIDTH = 2.55;
  var ACTIVE_DOT_RADIUS = 5;
  var FADE_FRACTION = 0.16;

  var CITY_COUNT = CITY_NAMES.length;
  var IMPORTANT_COUNT = IMPORTANT_CITIES.length;

  function assertionFail(message) {
    if (typeof require === "function") {
      try {
        var nodeAssert = require("node:assert");
        throw new nodeAssert.AssertionError({ message: message });
      } catch (error) {
        if (error && (error.name === "AssertionError" || error.code === "ERR_ASSERTION")) {
          throw error;
        }
      }
    }
    var failure = new Error(message);
    failure.name = "AssertionError";
    failure.code = "ERR_ASSERTION";
    throw failure;
  }

  function invariant(condition, message) {
    if (!condition) assertionFail(message);
  }

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function clamp(value, min, max) {
    return Math.max(min, Math.min(max, value));
  }

  function clamp01(value) {
    var number = Number(value);
    if (!Number.isFinite(number)) return 0;
    return clamp(number, 0, 1);
  }

  function coordOf(value) {
    if (Array.isArray(value)) return { x: Number(value[0]), y: Number(value[1]) };
    if (value && typeof value === "object") {
      return { x: Number(value.x), y: Number(value.y) };
    }
    return null;
  }

  function cityCoord(name) {
    var raw = CITY_COORDS[name];
    return raw ? { x: raw[0], y: raw[1] } : null;
  }

  function hasCityCoord(name) {
    return Object.prototype.hasOwnProperty.call(CITY_COORDS, name);
  }

  function buildAliasMap(journey) {
    var map = {};
    var key;
    for (key in STATIC_ALIASES) {
      if (Object.prototype.hasOwnProperty.call(STATIC_ALIASES, key)) {
        map[key] = STATIC_ALIASES[key];
      }
    }
    CITY_NAMES.forEach(function (name) { map[name] = name; });
    var cities = journey && journey.cities;
    if (isObject(cities)) {
      Object.keys(cities).forEach(function (name) {
        if (!hasCityCoord(name)) return;
        map[name] = name;
        var row = cities[name];
        if (row && Array.isArray(row.aliases)) {
          row.aliases.forEach(function (alias) {
            if (alias && typeof alias === "string") map[alias] = name;
          });
        }
      });
    }
    return map;
  }

  function normalizeCityName(name, aliasMap) {
    if (name == null) return "";
    var text = String(name).trim();
    if (!text) return "";
    if (aliasMap && Object.prototype.hasOwnProperty.call(aliasMap, text)) {
      return aliasMap[text];
    }
    if (hasCityCoord(text)) return text;
    if (Object.prototype.hasOwnProperty.call(STATIC_ALIASES, text)) {
      return STATIC_ALIASES[text];
    }
    return text;
  }

  function emptyCounts() {
    var counts = {};
    CITY_NAMES.forEach(function (name) { counts[name] = 0; });
    return counts;
  }

  function countCities(journey) {
    var data = journey || {};
    var aliasMap = buildAliasMap(data);
    var counts = emptyCounts();
    function add(name) {
      var canonical = normalizeCityName(name, aliasMap);
      if (hasCityCoord(canonical)) counts[canonical] += 1;
    }
    (data.travels || []).forEach(function (travel) {
      if (travel) add(travel.place != null ? travel.place : travel.to);
    });
    (data.residences || []).forEach(function (residence) {
      if (residence) add(residence.place != null ? residence.place : residence.name);
    });
    (data.moves || []).forEach(function (move) {
      if (!move) return;
      if (move.from != null) add(move.from);
      if (move.to != null) add(move.to);
    });
    return counts;
  }

  function normalizeCounts(input, aliasMap) {
    var counts = emptyCounts();
    if (!isObject(input)) return counts;
    Object.keys(input).forEach(function (name) {
      var canonical = normalizeCityName(name, aliasMap);
      if (!hasCityCoord(canonical)) return;
      var value = Number(input[name]);
      if (!Number.isFinite(value) || value < 0) return;
      counts[canonical] += value;
    });
    return counts;
  }

  function cityRadius(count, important) {
    var c = Number(count);
    if (!Number.isFinite(c) || c <= 0) {
      return important ? 6.5 : 4;
    }
    var raw = 4.2 + Math.sqrt(c) * 1.18;
    return clamp(raw, 5, 13.5);
  }

  function radiusForCity(name, count, journey) {
    var canonical = journey
      ? normalizeCityName(name, buildAliasMap(journey))
      : normalizeCityName(name, null);
    return cityRadius(count, Boolean(IMPORTANT_SET[canonical]));
  }

  function cityLabelStyle(important) {
    return important
      ? { fontSize: 22, fontWeight: 800, strokeWidth: 5 }
      : { fontSize: 15, fontWeight: 600, strokeWidth: 4 };
  }

  function cityPulseRadius(radius) {
    return Number(radius) + 2.5;
  }

  function labelOffset(name) {
    if (name === "安庆") return { x: -11, y: 5, anchor: "end" };
    if (name === "黄山") return { x: 11, y: -12, anchor: "start" };
    if (name === "歙县") return { x: 10, y: 8, anchor: "start" };
    if (name === "泰山" || name === "武夷山") return { x: 11, y: 5, anchor: "start" };
    return { x: 10, y: 6, anchor: "start" };
  }

  function residenceOf(year, journey) {
    var data = journey || {};
    var aliasMap = buildAliasMap(data);
    var y = Number(year);
    var direct = (data.years || []).find(function (row) {
      return Number(row && row.year) === y;
    });
    if (direct && direct.place) {
      return normalizeCityName(direct.place, aliasMap);
    }
    var period = (data.periods || []).find(function (row) {
      return row && y >= Number(row.start_year) && y <= Number(row.end_year);
    });
    if (period && period.place) return normalizeCityName(period.place, aliasMap);
    if (period && period.period === "上海" && y >= 1907) return "上海";
    if (period && period.period === "北平" && y >= 1937) return "北京";
    if (period && period.period === "杭州" && y >= 1948) return "杭州";
    var place = "金华";
    (data.moves || []).forEach(function (move) {
      if (move && Number(move.year) <= y && move.to) place = move.to;
    });
    return normalizeCityName(place, aliasMap);
  }

  function displayPlace(name) {
    return name === "北京" ? "北平" : name;
  }

  function visitedCities(year, journey, aliasMap) {
    var data = journey || {};
    var visited = {};
    var y = Number(year);
    var current = residenceOf(y, data);
    if (current) visited[current] = true;
    (data.travels || []).forEach(function (travel) {
      if (travel && Number(travel.year) <= y) {
        visited[normalizeCityName(travel.place, aliasMap)] = true;
      }
    });
    (data.residences || []).forEach(function (residence) {
      if (residence && Number(residence.year) <= y) {
        visited[normalizeCityName(residence.place, aliasMap)] = true;
      }
    });
    (data.moves || []).forEach(function (move) {
      if (move && Number(move.year) <= y) {
        visited[normalizeCityName(move.from, aliasMap)] = true;
        visited[normalizeCityName(move.to, aliasMap)] = true;
      }
    });
    return visited;
  }

  function buildCities(journey, options) {
    var data = journey || {};
    var opts = options || {};
    var aliasMap = buildAliasMap(data);
    var year = opts.year != null && Number.isFinite(Number(opts.year))
      ? Number(opts.year) : 1955;
    var counts = opts.counts != null
      ? normalizeCounts(opts.counts, aliasMap)
      : countCities(data);
    var currentCity = opts.currentCity != null
      ? normalizeCityName(opts.currentCity, aliasMap)
      : residenceOf(year, data);
    var selectedRaw = opts.selectedCity != null ? opts.selectedCity
      : (opts.cityId != null ? opts.cityId : opts.city);
    var selectedCity = selectedRaw != null ? normalizeCityName(selectedRaw, aliasMap) : null;
    if (selectedCity && !hasCityCoord(selectedCity)) selectedCity = null;

    var visited;
    if (Array.isArray(opts.visited)) {
      visited = {};
      opts.visited.forEach(function (name) {
        var canonical = normalizeCityName(name, aliasMap);
        if (hasCityCoord(canonical)) visited[canonical] = true;
      });
    } else if (opts.allVisited === true || opts.year == null) {
      visited = {};
      CITY_NAMES.forEach(function (name) { visited[name] = true; });
    } else {
      visited = visitedCities(year, data, aliasMap);
    }
    if (opts.allVisited === true) {
      CITY_NAMES.forEach(function (name) { visited[name] = true; });
    }

    var cities = CITY_NAMES.map(function (name) {
      var coord = cityCoord(name);
      var important = Boolean(IMPORTANT_SET[name]);
      var count = counts[name] || 0;
      var radius = cityRadius(count, important);
      var isVisited = Boolean(visited[name]);
      var isCurrent = name === currentCity;
      var selected = name === selectedCity;
      var active = isCurrent || selected;
      var label = cityLabelStyle(important);
      var offset = labelOffset(name);
      return {
        name: name,
        cityId: "place:" + name,
        x: coord.x,
        y: coord.y,
        important: important,
        count: count,
        radius: radius,
        visited: isVisited,
        opacity: isVisited ? 1 : 0.24,
        current: isCurrent,
        selected: selected,
        active: active,
        dot: {
          r: radius,
          fill: COLORS.ink,
          stroke: COLORS.paper,
          strokeWidth: important ? 2.2 : 1.6
        },
        ring: {
          r: cityPulseRadius(radius),
          fill: "none",
          stroke: COLORS.red,
          strokeWidth: active ? 1.6 : 0,
          opacity: active ? 1 : 0,
          pulse: active,
          className: active ? "city-ring pulse" : "city-ring"
        },
        label: {
          text: name,
          x: offset.x,
          y: offset.y,
          textAnchor: offset.anchor,
          fontSize: label.fontSize,
          fontWeight: label.fontWeight,
          stroke: COLORS.paper,
          strokeWidth: label.strokeWidth,
          fill: COLORS.ink,
          paintOrder: "stroke"
        }
      };
    });

    return {
      year: year,
      currentCity: currentCity,
      selectedCity: selectedCity,
      counts: counts,
      visited: Object.keys(visited).filter(hasCityCoord),
      cities: cities,
      labels: cities.map(function (city) { return city.label.text; }),
      cityCount: cities.length,
      importantCount: cities.filter(function (city) { return city.important; }).length,
      aliasMap: aliasMap
    };
  }

  function createSvgElement(doc, tag, attrs) {
    if (!doc || typeof doc.createElementNS !== "function") return null;
    var el = doc.createElementNS(SVG_NS, tag);
    if (attrs && typeof el.setAttribute === "function") {
      Object.keys(attrs).forEach(function (key) {
        if (attrs[key] != null) el.setAttribute(key, String(attrs[key]));
      });
    }
    return el;
  }

  function appendChildSafe(parent, child) {
    if (!parent || !child) return;
    if (typeof parent.appendChild === "function") {
      parent.appendChild(child);
    } else if (Array.isArray(parent.children)) {
      parent.children.push(child);
    }
  }

  function clearContainer(container) {
    if (!container) return;
    if (typeof container.replaceChildren === "function") {
      container.replaceChildren();
    } else if (typeof container.innerHTML === "string") {
      container.innerHTML = "";
    } else if (Array.isArray(container.children)) {
      container.children.length = 0;
    } else {
      while (container.firstChild && typeof container.removeChild === "function") {
        container.removeChild(container.firstChild);
      }
    }
  }

  function resolveSvgLayer(container, layerId) {
    if (!container) return null;
    if (typeof container.querySelector === "function") {
      var found = container.querySelector("#" + layerId);
      if (found && found !== container) return found;
    }
    if (container.id === layerId) return container;
    return container;
  }

  function ensureDryBrushFilter(container, doc) {
    if (!container || !doc || typeof doc.getElementById !== "function") return null;
    var existing = doc.getElementById(DRY_BRUSH_FILTER_ID);
    if (existing) return existing;
    var svgRoot = container.ownerSVGElement || (container.tagName && String(container.tagName).toLowerCase() === "svg" ? container : null);
    if (!svgRoot || typeof svgRoot.querySelector !== "function") return null;
    var query = svgRoot.querySelector("#" + DRY_BRUSH_FILTER_ID);
    if (query) return query;
    if (typeof doc.createElementNS !== "function") return null;
    var defs = svgRoot.querySelector("defs");
    if (!defs) {
      defs = createSvgElement(doc, "defs", null);
      if (!defs) return null;
      if (typeof svgRoot.insertBefore === "function" && svgRoot.firstChild) {
        svgRoot.insertBefore(defs, svgRoot.firstChild);
      } else {
        appendChildSafe(svgRoot, defs);
      }
    }
    var filter = createSvgElement(doc, "filter", { id: DRY_BRUSH_FILTER_ID });
    var turbulence = createSvgElement(doc, "feTurbulence", {
      type: "fractalNoise", baseFrequency: "0.045", numOctaves: "2", result: "n"
    });
    var displacement = createSvgElement(doc, "feDisplacementMap", {
      "in": "SourceGraphic", "in2": "n", scale: "5",
      xChannelSelector: "R", yChannelSelector: "G"
    });
    appendChildSafe(filter, turbulence);
    appendChildSafe(filter, displacement);
    appendChildSafe(defs, filter);
    return filter;
  }

  function isDomContainer(value) {
    return Boolean(value) && typeof value === "object" &&
      (typeof value.appendChild === "function" ||
       typeof value.querySelector === "function" ||
       typeof value.innerHTML === "string" ||
       Array.isArray(value.children));
  }

  function looksLikeJourney(value) {
    return isObject(value) && (
      Array.isArray(value.travels) ||
      Array.isArray(value.residences) ||
      Array.isArray(value.moves) ||
      isObject(value.cities) ||
      Array.isArray(value.years)
    );
  }

  function drawCities(arg1, arg2, arg3) {
    var container = null;
    var journey = null;
    var options = {};
    if (isDomContainer(arg1)) {
      container = arg1;
      if (looksLikeJourney(arg2)) {
        journey = arg2;
        options = isObject(arg3) ? arg3 : {};
      } else if (isObject(arg2)) {
        options = arg2;
        journey = options.journey || options.data || null;
      }
    } else if (looksLikeJourney(arg1)) {
      journey = arg1;
      options = isObject(arg2) ? arg2 : {};
      container = options.container || options.root || options.layer || null;
    } else if (isObject(arg1)) {
      options = arg1;
      journey = arg2 && looksLikeJourney(arg2) ? arg2 : (options.journey || options.data || null);
      container = options.container || options.root || options.layer || arg2 && isDomContainer(arg2) ? arg2 : null;
    }
    if (!journey) {
      journey = global.LIFE_JOURNEY || {};
    }
    var result = buildCities(journey, options);

    if (container) {
      var layer = resolveSvgLayer(container, "cities");
      clearContainer(layer);
      var doc = options.document ||
        (container.ownerDocument) ||
        (typeof document !== "undefined" ? document : null);
      var cityEls = {};
      result.cities.forEach(function (city) {
        var grp = createSvgElement(doc, "g", {
          "class": "city",
          "data-city": city.name,
          "data-city-id": city.cityId,
          transform: "translate(" + city.x + "," + city.y + ")",
          opacity: city.opacity
        });
        var ring = createSvgElement(doc, "circle", {
          "class": city.ring.className,
          r: city.ring.r,
          fill: city.ring.fill,
          stroke: city.ring.stroke,
          "stroke-width": city.ring.strokeWidth,
          opacity: city.ring.opacity
        });
        var dot = createSvgElement(doc, "circle", {
          "class": "city-dot",
          r: city.dot.r,
          fill: city.dot.fill,
          stroke: city.dot.stroke,
          "stroke-width": city.dot.strokeWidth
        });
        var label = createSvgElement(doc, "text", {
          "class": "city-label",
          x: city.label.x,
          y: city.label.y,
          "text-anchor": city.label.textAnchor,
          "font-size": city.label.fontSize,
          "font-weight": city.label.fontWeight,
          fill: city.label.fill,
          stroke: city.label.stroke,
          "stroke-width": city.label.strokeWidth,
          "paint-order": city.label.paintOrder,
          style: "cursor:pointer;user-select:none"
        });
        if (label) label.textContent = city.label.text;
        appendChildSafe(grp, ring);
        appendChildSafe(grp, dot);
        appendChildSafe(grp, label);
        if (grp && typeof grp.addEventListener === "function" && typeof options.onCityClick === "function") {
          grp.addEventListener("click", function (event) {
            if (event && typeof event.stopPropagation === "function") event.stopPropagation();
            options.onCityClick(city.name, city, event);
          });
        }
        appendChildSafe(layer, grp);
        var entry = {
          grp: grp,
          dotEl: dot,
          labelEl: label,
          ringEl: ring,
          dot: dot,
          label: label,
          ring: ring,
          p: { x: city.x, y: city.y },
          r: city.radius,
          imp: city.important,
          minor: false,
          city: city
        };
        cityEls[city.name] = entry;
        city.el = grp;
        city.ringEl = ring;
        city.dotEl = dot;
        city.labelEl = label;
      });
      result.cityEls = cityEls;
      result.layer = layer;
    }
    return result;
  }

  function q(a, b, bend) {
    var pointA = coordOf(a);
    var pointB = coordOf(b);
    if (!pointA || !pointB) return null;
    var dx = pointB.x - pointA.x;
    var dy = pointB.y - pointA.y;
    var distance = Math.hypot(dx, dy);
    var safe = distance || 1;
    var nx = -dy / safe;
    var ny = dx / safe;
    var offset = Number(bend) || 0;
    var mx = (pointA.x + pointB.x) / 2;
    var my = (pointA.y + pointB.y) / 2;
    var cx = mx + nx * distance * offset;
    var cy = my + ny * distance * offset;
    return {
      a: pointA,
      b: pointB,
      c: { x: cx, y: cy },
      ctrl: { x: cx, y: cy },
      cx: cx,
      cy: cy,
      d: "M" + pointA.x + " " + pointA.y + " Q" + cx + " " + cy + " " + pointB.x + " " + pointB.y,
      len: distance * 1.15,
      distance: distance
    };
  }

  function pointOnQuadratic(curve, progress) {
    if (!curve) return { x: 0, y: 0 };
    var t = clamp01(progress);
    var u = 1 - t;
    var a = curve.a || curve;
    var c = curve.c || curve.ctrl || curve;
    var b = curve.b || curve;
    return {
      x: u * u * a.x + 2 * u * t * c.x + t * t * b.x,
      y: u * u * a.y + 2 * u * t * c.y + t * t * b.y
    };
  }

  function routeYearWeights(travels) {
    var weights = {};
    (travels || []).forEach(function (travel) {
      if (!travel) return;
      var year = Number(travel.year);
      if (!Number.isFinite(year)) return;
      weights[year] = (weights[year] || 0) + 1;
    });
    return weights;
  }

  function routeWeightForYear(year, travelsOrWeights) {
    var weights = Array.isArray(travelsOrWeights)
      ? routeYearWeights(travelsOrWeights)
      : (travelsOrWeights || {});
    return weights[Number(year)] || 0;
  }

  function routeTotalWeight(route, travelsOrWeights) {
    var weights = Array.isArray(travelsOrWeights)
      ? routeYearWeights(travelsOrWeights)
      : (travelsOrWeights || {});
    var total = 0;
    for (var year = route.startYear; year <= route.endYear; year += 1) {
      total += weights[year] || 0;
    }
    return total;
  }

  function routeProgress(route, year, travelsOrWeights, yearFrac) {
    var y = Number(year);
    var weights = Array.isArray(travelsOrWeights)
      ? routeYearWeights(travelsOrWeights)
      : (travelsOrWeights || {});
    var frac = yearFrac == null ? 1 : clamp01(yearFrac);
    if (!Number.isFinite(y) || y < route.startYear) return 0;
    if (y > route.endYear) return 1;
    if (route.startYear === route.endYear) return 1;
    var total = 0;
    var before = 0;
    for (var current = route.startYear; current <= route.endYear; current += 1) {
      var weight = weights[current] || 0;
      total += weight;
      if (current < y) before += weight;
    }
    if (total <= 0) return 0;
    var activeWeight = weights[y] || 0;
    return clamp01((before + activeWeight * frac) / total);
  }

  function activeFade(progress) {
    var p = clamp01(progress);
    return clamp(Math.min(p / FADE_FRACTION, (1 - p) / FADE_FRACTION), 0, 1);
  }

  function buildRoutes(journey, options) {
    var data = journey || {};
    var opts = options || {};
    var aliasMap = buildAliasMap(data);
    var year = opts.year != null && Number.isFinite(Number(opts.year))
      ? Number(opts.year) : 1955;
    var yearFrac = opts.yearFrac == null ? 1 : clamp01(opts.yearFrac);
    var travels = data.travels || [];
    var weights = routeYearWeights(travels);

    var migration = MIGRATION_ROUTES.map(function (def) {
      var a = cityCoord(def.from);
      var b = cityCoord(def.to);
      var curve = q(a, b, def.bend);
      var weight = routeTotalWeight(def, weights);
      var progress = routeProgress(def, year, weights, yearFrac);
      var state = year < def.startYear ? "future"
        : (year > def.endYear ? "past" : "current");
      var dashoffset = curve.len * (1 - progress);
      return {
        id: def.id,
        index: def.index,
        from: def.from,
        to: def.to,
        startYear: def.startYear,
        endYear: def.endYear,
        width: def.width,
        bend: def.bend,
        a: curve.a,
        b: curve.b,
        path: curve,
        d: curve.d,
        len: curve.len,
        weight: weight,
        progress: progress,
        state: state,
        phase: state,
        permanent: true,
        stroke: COLORS.red,
        strokeWidth: def.width,
        strokeLinecap: "round",
        opacity: 0.9,
        filter: FILTER_URL,
        dasharray: curve.len,
        dashoffset: dashoffset,
        trail: {
          d: curve.d,
          len: curve.len,
          stroke: COLORS.trailGold,
          strokeWidth: 10,
          strokeLinecap: "round",
          opacity: progress > 0 ? 0.14 : 0,
          dasharray: curve.len,
          dashoffset: dashoffset
        }
      };
    });

    var travelLines = [];
    travels.forEach(function (travel, index) {
      if (!travel) return;
      var travelYear = Number(travel.year);
      var residence = residenceOf(travelYear, data);
      var fromName = normalizeCityName(residence, aliasMap);
      var toName = normalizeCityName(travel.place, aliasMap);
      if (!hasCityCoord(fromName) || !hasCityCoord(toName)) return;
      var a = cityCoord(fromName);
      var b = cityCoord(toName);
      var curve = q(a, b, TRAVEL_BEND);
      var state = travelYear > year ? "future"
        : (travelYear < year ? "past" : "current");
      var opacity = state === "future" ? TRAVEL_FUTURE_OPACITY
        : (state === "past" ? TRAVEL_PAST_OPACITY : TRAVEL_CURRENT_OPACITY);
      var strokeWidth = state === "current" ? TRAVEL_CURRENT_WIDTH : TRAVEL_BASE_WIDTH;
      var stroke = state === "current" ? COLORS.blue : COLORS.blue2;
      travelLines.push({
        index: index,
        year: travelYear,
        from: fromName,
        to: toName,
        sourcePlace: travel.place,
        state: state,
        opacity: opacity,
        stroke: stroke,
        strokeWidth: strokeWidth,
        strokeLinecap: "round",
        path: curve,
        d: curve.d,
        len: curve.len
      });
    });

    var active = null;
    var dotInfo = opts.dotInfo || null;
    if (isObject(dotInfo)) {
      var activeA = coordOf(dotInfo.a);
      var activeB = coordOf(dotInfo.b);
      if (!activeA && dotInfo.from != null) {
        var fromName = normalizeCityName(dotInfo.from, aliasMap);
        if (hasCityCoord(fromName)) activeA = cityCoord(fromName);
      }
      if (!activeB && dotInfo.activeDest != null) {
        var destName = normalizeCityName(dotInfo.activeDest, aliasMap);
        if (hasCityCoord(destName)) activeB = cityCoord(destName);
      }
      if (!activeB && dotInfo.to != null) {
        var toName = normalizeCityName(dotInfo.to, aliasMap);
        if (hasCityCoord(toName)) activeB = cityCoord(toName);
      }
      if (activeA && activeB) {
        var activeCurve = q(activeA, activeB, TRAVEL_BEND);
        var legP = dotInfo.legP != null ? dotInfo.legP : dotInfo.p;
        var progress = clamp01(legP == null ? 0 : legP);
        var fade = activeFade(progress);
        var point = isObject(dotInfo.pt) ? coordOf(dotInfo.pt)
          : pointOnQuadratic(activeCurve, progress);
        active = {
          p: progress,
          legP: progress,
          fade: fade,
          a: activeCurve.a,
          b: activeCurve.b,
          pt: point,
          path: activeCurve,
          d: activeCurve.d,
          len: activeCurve.len,
          stroke: COLORS.blue,
          strokeWidth: ACTIVE_WIDTH,
          strokeLinecap: "round",
          opacity: 0.92 * fade,
          dasharray: activeCurve.len,
          dashoffset: activeCurve.len * (1 - progress),
          activeDest: dotInfo.activeDest != null
            ? normalizeCityName(dotInfo.activeDest, aliasMap) : null,
          dot: {
            cx: point.x,
            cy: point.y,
            r: ACTIVE_DOT_RADIUS,
            fill: COLORS.paper,
            stroke: COLORS.blue,
            strokeWidth: 2,
            opacity: fade
          }
        };
      }
    }

    return {
      year: year,
      yearFrac: yearFrac,
      residence: residenceOf(year, data),
      migration: migration,
      routes: migration,
      travelLines: travelLines,
      lines: migration.concat(travelLines),
      active: active,
      weights: weights,
      aliasMap: aliasMap
    };
  }

  function parseRouteRequest(arg1, arg2, arg3, arg4) {
    var request = {
      container: null,
      year: 1955,
      yearFrac: 1,
      dotInfo: null,
      journey: null,
      options: {}
    };
    function applyOptions(options) {
      if (!isObject(options)) return;
      request.options = options;
      if (options.year != null) request.year = Number(options.year);
      if (options.yearFrac != null) request.yearFrac = options.yearFrac;
      if (options.dotInfo != null) request.dotInfo = options.dotInfo;
      if (options.journey || options.data) request.journey = options.journey || options.data;
      if (isDomContainer(options.container)) request.container = options.container;
      else if (typeof options.container === "string" && typeof document !== "undefined" &&
               typeof document.getElementById === "function") {
        request.container = document.getElementById(options.container);
      }
    }
    function looksLikeDot(value) {
      return isObject(value) && (
        Object.prototype.hasOwnProperty.call(value, "pt") ||
        Object.prototype.hasOwnProperty.call(value, "a") ||
        Object.prototype.hasOwnProperty.call(value, "b") ||
        Object.prototype.hasOwnProperty.call(value, "legP") ||
        Object.prototype.hasOwnProperty.call(value, "activeDest") ||
        Object.prototype.hasOwnProperty.call(value, "idx")
      );
    }
    if (isDomContainer(arg1)) {
      request.container = arg1;
      if (typeof arg2 === "number" || typeof arg2 === "string") {
        request.year = Number(arg2);
        if (isObject(arg3)) {
          if (looksLikeDot(arg3) && !arg3.journey && !arg3.data && arg3.year == null) {
            request.dotInfo = arg3;
            if (typeof arg4 === "number") request.yearFrac = arg4;
            else if (isObject(arg4)) applyOptions(arg4);
          } else {
            applyOptions(arg3);
            if (looksLikeDot(arg3)) request.dotInfo = arg3;
          }
        }
      } else if (looksLikeJourney(arg2)) {
        request.journey = arg2;
        applyOptions(arg3);
      } else if (isObject(arg2)) {
        applyOptions(arg2);
        if (looksLikeDot(arg2)) request.dotInfo = arg2;
      }
      if (typeof arg3 === "number") request.yearFrac = arg3;
      return request;
    }
    if (looksLikeJourney(arg1)) {
      request.journey = arg1;
      if (isObject(arg2)) {
        applyOptions(arg2);
        if (looksLikeDot(arg2)) request.dotInfo = arg2;
      }
      return request;
    }
    if (typeof arg1 === "number" || typeof arg1 === "string") {
      request.year = Number(arg1);
      if (isObject(arg2)) {
        if (looksLikeDot(arg2)) {
          request.dotInfo = arg2;
          if (typeof arg3 === "number") request.yearFrac = arg3;
          else if (isObject(arg3)) applyOptions(arg3);
          if (isObject(arg4)) applyOptions(arg4);
        } else {
          applyOptions(arg2);
          if (typeof arg3 === "number") request.yearFrac = arg3;
        }
      } else if (isObject(arg3)) {
        applyOptions(arg3);
      }
      return request;
    }
    if (isObject(arg1)) {
      applyOptions(arg1);
      if (looksLikeDot(arg1)) request.dotInfo = arg1;
      if (looksLikeJourney(arg2)) request.journey = arg2;
    }
    return request;
  }

  function drawRoutes(arg1, arg2, arg3, arg4) {
    var request = parseRouteRequest(arg1, arg2, arg3, arg4);
    var journey = request.journey || global.LIFE_JOURNEY || {};
    var options = Object.assign({}, request.options || {}, {
      year: request.year,
      yearFrac: request.yearFrac,
      dotInfo: request.dotInfo
    });
    var result = buildRoutes(journey, options);
    var container = request.container;
    if (container) {
      var layer = resolveSvgLayer(container, "routes");
      clearContainer(layer);
      var doc = options.document ||
        (container.ownerDocument) ||
        (typeof document !== "undefined" ? document : null);
      ensureDryBrushFilter(container, doc);
      var migrationEls = [];
      result.migration.forEach(function (route) {
        var trail = createSvgElement(doc, "path", {
          "class": "route-trail",
          "data-route": route.id,
          d: route.d,
          fill: "none",
          stroke: route.trail.stroke,
          "stroke-width": route.trail.strokeWidth,
          "stroke-linecap": route.trail.strokeLinecap,
          opacity: route.trail.opacity,
          "stroke-dasharray": route.trail.dasharray,
          "stroke-dashoffset": route.trail.dashoffset
        });
        var path = createSvgElement(doc, "path", {
          "class": "route-red",
          "data-route": route.id,
          "data-from": route.from,
          "data-to": route.to,
          d: route.d,
          fill: "none",
          stroke: route.stroke,
          "stroke-width": route.strokeWidth,
          "stroke-linecap": route.strokeLinecap,
          opacity: route.opacity,
          filter: route.filter,
          "stroke-dasharray": route.dasharray,
          "stroke-dashoffset": route.dashoffset
        });
        appendChildSafe(layer, trail);
        appendChildSafe(layer, path);
        route.trailEl = trail;
        route.el = path;
        migrationEls.push({ trail: trail, path: path, route: route });
      });
      var travelEls = [];
      result.travelLines.forEach(function (line) {
        var path = createSvgElement(doc, "path", {
          "class": "route-cyan " + "is-" + line.state,
          "data-year": line.year,
          "data-from": line.from,
          "data-to": line.to,
          d: line.d,
          fill: "none",
          stroke: line.stroke,
          "stroke-width": line.strokeWidth,
          "stroke-linecap": line.strokeLinecap,
          opacity: line.opacity
        });
        appendChildSafe(layer, path);
        line.el = path;
        travelEls.push(path);
      });
      if (result.active) {
        var activePath = createSvgElement(doc, "path", {
          "class": "route-active",
          d: result.active.d,
          fill: "none",
          stroke: result.active.stroke,
          "stroke-width": result.active.strokeWidth,
          "stroke-linecap": result.active.strokeLinecap,
          opacity: result.active.opacity,
          "stroke-dasharray": result.active.dasharray,
          "stroke-dashoffset": result.active.dashoffset
        });
        var dot = createSvgElement(doc, "circle", {
          "class": "route-dot",
          cx: result.active.dot.cx,
          cy: result.active.dot.cy,
          r: result.active.dot.r,
          fill: result.active.dot.fill,
          stroke: result.active.dot.stroke,
          "stroke-width": result.active.dot.strokeWidth,
          opacity: result.active.dot.opacity
        });
        appendChildSafe(layer, activePath);
        appendChildSafe(layer, dot);
        result.active.el = activePath;
        result.active.dotEl = dot;
        result.activeEl = activePath;
        result.dotEl = dot;
      }
      result.migrationEls = migrationEls;
      result.travelEls = travelEls;
      result.layer = layer;
    }
    return result;
  }

  function validateCities(result) {
    invariant(result && Array.isArray(result.cities), "cities result missing");
    invariant(result.cities.length === CITY_COUNT, "must render 29 canonical cities");
    var seen = {};
    var important = 0;
    result.cities.forEach(function (city) {
      invariant(!seen[city.name], "duplicate city label: " + city.name);
      seen[city.name] = true;
      invariant(hasCityCoord(city.name), "unknown city node: " + city.name);
      var coord = CITY_COORDS[city.name];
      invariant(city.x === coord[0] && city.y === coord[1], "city coordinate shifted: " + city.name);
      var expectedImportant = Boolean(IMPORTANT_SET[city.name]);
      invariant(city.important === expectedImportant, "important flag mismatch: " + city.name);
      if (expectedImportant) important += 1;
      var expectedRadius = cityRadius(city.count, expectedImportant);
      invariant(Math.abs(city.radius - expectedRadius) < 1e-9, "city radius mismatch: " + city.name);
      invariant(city.label.text === city.name, "city label text mismatch: " + city.name);
      var style = cityLabelStyle(expectedImportant);
      invariant(city.label.fontSize === style.fontSize, "label size mismatch: " + city.name);
      invariant(city.label.strokeWidth === style.strokeWidth, "label stroke mismatch: " + city.name);
      invariant(city.opacity === (city.visited ? 1 : 0.24), "visited opacity mismatch: " + city.name);
      invariant(city.ring.r === city.radius + 2.5, "pulse ring radius mismatch: " + city.name);
      if (city.current || city.selected) {
        invariant(city.ring.pulse === true && city.ring.opacity === 1,
          "active city ring missing pulse: " + city.name);
      }
    });
    invariant(important === IMPORTANT_COUNT, "must contain 12 important cities");
    return true;
  }

  function validateRoutes(result) {
    invariant(result && Array.isArray(result.migration), "route result missing");
    invariant(result.migration.length === 4, "must contain four migration routes");
    result.migration.forEach(function (route, index) {
      var def = MIGRATION_ROUTES[index];
      invariant(route.from === def.from && route.to === def.to, "migration endpoints changed");
      invariant(route.width === def.width, "migration width changed");
      invariant(route.bend === def.bend, "migration bend changed");
      invariant(route.startYear === def.startYear && route.endYear === def.endYear,
        "migration year range changed");
      invariant(route.progress >= 0 && route.progress <= 1, "migration progress out of range");
      invariant(route.filter === FILTER_URL, "dry brush filter missing");
    });
    (result.travelLines || []).forEach(function (line) {
      var expected = line.state === "future" ? 0.025
        : (line.state === "past" ? 0.18 : 0.44);
      invariant(line.opacity === expected, "cyan line opacity mismatch");
      if (line.state === "current") invariant(line.strokeWidth === 1.45, "current cyan width mismatch");
    });
    if (result.active) {
      var expectedFade = activeFade(result.active.p);
      invariant(Math.abs(result.active.fade - expectedFade) < 1e-9, "active fade mismatch");
      invariant(result.active.strokeWidth === 2.55, "active cyan width mismatch");
      invariant(result.active.dot.r === 5, "active dot radius mismatch");
    }
    return true;
  }

  function mountMapRoutes(target, options) {
    var opts = options || {};
    var journey = opts.journey || opts.data || global.LIFE_JOURNEY || {};
    var year = opts.year != null ? opts.year : 1955;
    var cityResult = drawCities(target, journey, {
      year: year,
      currentCity: opts.currentCity,
      selectedCity: opts.selectedCity,
      allVisited: opts.allVisited,
      document: opts.document,
      onCityClick: opts.onCityClick
    });
    var routeResult = drawRoutes(year, {
      journey: journey,
      yearFrac: opts.yearFrac,
      dotInfo: opts.dotInfo,
      container: opts.routesContainer || target,
      document: opts.document
    });
    return { cities: cityResult, routes: routeResult };
  }

  var api = {
    SVG_NS: SVG_NS,
    DRY_BRUSH_FILTER_ID: DRY_BRUSH_FILTER_ID,
    FILTER_URL: FILTER_URL,
    COLORS: COLORS,
    CITY_COORDS: CITY_COORDS,
    MAP_COORDS: CITY_COORDS,
    CITY_NAMES: CITY_NAMES,
    IMPORTANT_CITIES: IMPORTANT_CITIES,
    CORE_CITIES: IMPORTANT_CITIES,
    STATIC_ALIASES: STATIC_ALIASES,
    MIGRATION_ROUTES: MIGRATION_ROUTES,
    ROUTES: MIGRATION_ROUTES,
    CITY_COUNT: CITY_COUNT,
    IMPORTANT_COUNT: IMPORTANT_COUNT,
    TRAVEL_BEND: TRAVEL_BEND,
    TRAVEL_FUTURE_OPACITY: TRAVEL_FUTURE_OPACITY,
    TRAVEL_PAST_OPACITY: TRAVEL_PAST_OPACITY,
    TRAVEL_CURRENT_OPACITY: TRAVEL_CURRENT_OPACITY,
    TRAVEL_CURRENT_WIDTH: TRAVEL_CURRENT_WIDTH,
    ACTIVE_WIDTH: ACTIVE_WIDTH,
    ACTIVE_DOT_RADIUS: ACTIVE_DOT_RADIUS,
    FADE_FRACTION: FADE_FRACTION,
    normalizeCityName: normalizeCityName,
    buildAliasMap: buildAliasMap,
    countCities: countCities,
    cityCounts: countCities,
    cityRadius: cityRadius,
    radiusForCity: radiusForCity,
    cityLabelStyle: cityLabelStyle,
    cityPulseRadius: cityPulseRadius,
    residenceOf: residenceOf,
    displayPlace: displayPlace,
    buildCities: buildCities,
    drawCities: drawCities,
    q: q,
    bez: q,
    pointOnQuadratic: pointOnQuadratic,
    routeYearWeights: routeYearWeights,
    routeWeightForYear: routeWeightForYear,
    routeTotalWeight: routeTotalWeight,
    routeProgress: routeProgress,
    activeFade: activeFade,
    buildRoutes: buildRoutes,
    drawRoutes: drawRoutes,
    validateCities: validateCities,
    validateRoutes: validateRoutes,
    ensureDryBrushFilter: ensureDryBrushFilter,
    mountMapRoutes: mountMapRoutes
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
  if (global) {
    global.HBHMapRoutes = api;
    Object.keys(api).forEach(function (key) {
      if (typeof global[key] === "undefined") global[key] = api[key];
    });
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
