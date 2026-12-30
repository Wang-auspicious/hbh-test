(function (global, factory) {
  var api = factory(global);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (global) {
    global.HBHAssistant = api;
    global.HBH = global.HBH || {};
    global.HBH.assistant = api;
    global.HBH.onMention = api.onMention;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (global) {
  "use strict";

  var DRAG_THRESHOLD = 4;
  var DIALOG_WIDTH = 344;
  var DIALOG_HEIGHT = 476;
  var DIALOG_MARGIN = 24;
  var BUBBLE_SHOW_MS = 1200;
  var BUBBLE_HIDE_MS = 4200;
  var BUBBLE_TEXT = "问问黄宾虹 · ｜点我聊聊";
  var HEARTBEAT_MS = 15000;
  var HISTORY_ROUNDS = 6;
  var HISTORY_MESSAGES = HISTORY_ROUNDS * 2;
  var ASSISTANT_Z_INDEX = 100000;
  var ASK_PATH = "/api/ask";
  var HEALTH_PATH = "/api/health";
  var SPRITE_SRC = "../assets/avatar/hbh_sprite.png";
  var AVATAR_WIDTH = 92;
  var AVATAR_HEIGHT = 152;
  var STARTUP_COMMAND = "python -m service.entry";

  var CITY_COORDS = Object.freeze({
    "金华": [1582, 908], "歙县": [1490, 846], "黄山": [1452, 805],
    "杭州": [1700, 812], "绍兴": [1748, 846], "宁波": [1840, 884],
    "嘉兴": [1766, 760], "苏州": [1736, 724], "上海": [1824, 720],
    "无锡": [1694, 692], "南京": [1588, 684], "扬州": [1598, 628],
    "镇江": [1616, 596], "芜湖": [1512, 726], "安庆": [1378, 778],
    "武汉": [1288, 836], "长沙": [1262, 1008], "福州": [1685, 1050],
    "武夷山": [1575, 998], "桂林": [1160, 1112], "广州": [1352, 1192],
    "香港": [1418, 1254], "北京": [1485, 250], "天津": [1552, 318],
    "济南": [1515, 470], "泰山": [1520, 492], "成都": [852, 878],
    "重庆": [960, 960], "峨眉山": [782, 936]
  });

  var CITY_ALIASES = Object.freeze({
    "北平": "北京", "沪": "上海", "申": "上海", "杭": "杭州", "西湖": "杭州",
    "徽州": "歙县", "潭渡": "歙县", "穗": "广州", "广东": "广州",
    "栖霞山": "南京", "金陵": "南京", "苏": "苏州", "泰安": "泰山",
    "武昌": "武汉", "汉口": "武汉", "渝": "重庆", "蓉": "成都",
    "榕": "福州", "桂": "桂林", "漓江": "桂林"
  });

  var ASSISTANT_CSS = [
    "#assistant{position:fixed;right:24px;bottom:24px;z-index:" + ASSISTANT_Z_INDEX + ";user-select:none;touch-action:none;cursor:grab}",
    "#assistant.dragging{cursor:grabbing}",
    "#assistant .sprite{height:" + AVATAR_HEIGHT + "px;width:auto;display:block;image-rendering:pixelated;image-rendering:crisp-edges;cursor:grab;filter:drop-shadow(0 6px 10px rgba(30,22,14,.32));animation:assistantFloat 3.4s ease-in-out infinite}",
    "#assistant .pixel{height:" + AVATAR_HEIGHT + "px;width:auto;display:block;image-rendering:pixelated;cursor:grab;filter:drop-shadow(0 6px 10px rgba(30,22,14,.32));animation:assistantFloat 3.4s ease-in-out infinite}",
    "@keyframes assistantFloat{0%,100%{transform:translateY(-7px)}50%{transform:translateY(7px)}}",
    "#assistant .bubble{position:absolute;right:0;bottom:calc(" + AVATAR_HEIGHT + "px + 12px);background:rgba(30,22,14,.9);color:#F4F1EA;padding:8px 12px;border-radius:8px;font-size:12px;white-space:nowrap;opacity:0;transform:translateY(6px);transition:.35s;pointer-events:none}",
    "#assistant .bubble.show{opacity:1;transform:translateY(0)}",
    "#brush.active ~ #assistant{bottom:154px}",
    "#chat-win{position:fixed;z-index:" + (ASSISTANT_Z_INDEX + 1) + ";width:" + DIALOG_WIDTH + "px;height:" + DIALOG_HEIGHT + "px;max-width:calc(100vw - 16px);max-height:calc(100vh - 16px);background:var(--paper2,#EFE7D8);border:1px solid rgba(58,46,34,.4);box-shadow:0 18px 50px rgba(21,18,14,.35);display:none;flex-direction:column;box-sizing:border-box}",
    "#chat-win.open{display:flex}",
    "#chat-win header{padding:10px 14px;background:rgba(30,22,14,.88);color:#F4F1EA;font-size:13px;display:flex;align-items:center;justify-content:space-between;gap:8px}",
    "#chat-body{flex:1;overflow:auto;padding:12px;font-size:12px;line-height:1.65}",
    "#chat-body .msg{margin-bottom:8px;padding:7px 9px;background:rgba(244,241,234,.8);border:1px solid rgba(90,79,64,.16);white-space:pre-wrap;word-break:break-word}",
    "#chat-body .msg.user{background:rgba(230,207,170,.45)}",
    ".mention{border-bottom:1px dashed #A92B22;color:#A92B22;cursor:pointer;font-weight:700}",
    ".mention.place,.mention.location{border-bottom-color:#2D6670;color:#2D6670}",
    ".mention.person,.mention.artwork{border-bottom-color:#A92B22;color:#A92B22}",
    "#chat-form{display:flex;gap:4px;padding:8px;border-top:1px solid rgba(90,79,64,.25)}",
    "#chat-form input{flex:1;min-width:0;padding:7px;border:1px solid rgba(90,79,64,.3);background:#fffaf0}",
    "#chat-form button{border:0;background:#9A3B25;color:#fff;padding:0 12px;cursor:pointer}"
  ].join("\n");

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function finite(value, fallback) {
    var n = Number(value);
    return Number.isFinite(n) ? n : fallback;
  }

  function clamp(value, min, max) {
    if (max < min) return min;
    return Math.max(min, Math.min(max, value));
  }

  function trimText(value) {
    return String(value == null ? "" : value).trim();
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" }[ch];
    });
  }

  function stripPrefix(value, prefix) {
    var text = trimText(value);
    var lower = text.toLowerCase();
    var p = String(prefix || "").toLowerCase();
    if (p && lower.indexOf(p) === 0) {
      text = text.slice(prefix.length);
      text = text.replace(/^[:：\s]+/, "");
    }
    return text;
  }

  function canonicalType(value) {
    var raw = trimText(value).toLowerCase();
    if (raw === "人物" || raw === "person" || raw === "people" || raw === "figure") return "人物";
    if (raw === "地名" || raw === "place" || raw === "city" || raw === "map") return "地名";
    if (raw === "作品" || raw === "artwork" || raw === "work" || raw === "opu") return "作品";
    if (raw === "地点" || raw === "location" || raw === "site" || raw === "scenic" || raw === "atlas") return "地点";
    return "";
  }

  function defineHidden(target, key, value) {
    Object.defineProperty(target, key, {
      value: value,
      enumerable: false,
      configurable: true,
      writable: true
    });
    return target;
  }

  function resolveSources(options) {
    var opts = isObject(options) ? options : {};
    var root = global || {};
    var journey = opts.journey || opts.lifeJourney || opts.life_journey || root.LIFE_JOURNEY || {};
    var river = opts.river || opts.riverData || opts.HBH_RIVER || root.HBH_RIVER || null;
    var atlas = opts.atlas || opts.atlasData || opts.HBH_ATLAS || root.HBH_ATLAS || null;
    var overview = opts.overview || opts.HBH_OVERVIEW || root.HBH_OVERVIEW || null;
    var persons = opts.persons || opts.personData || opts.HBH_PERSONS || root.HBH_PERSONS || null;
    return { journey: journey, river: river, atlas: atlas, overview: overview, persons: persons };
  }

  function addIndex(index, key, value) {
    if (!key) return;
    var map = index[key];
    if (!map) {
      index[key] = [value];
    } else if (map.indexOf(value) < 0) {
      map.push(value);
    }
  }

  function buildPersonIndexes(sources) {
    var archive = Object.create(null);
    var all = Object.create(null);
    function addEntry(entry, isArchive) {
      if (!isObject(entry)) return;
      var id = entry.person_id != null ? String(entry.person_id) : "";
      var name = entry.standard_name != null ? String(entry.standard_name) : "";
      if (!id && !name) return;
      if (isArchive) {
        addIndex(archive, id, entry);
        addIndex(archive, name, entry);
      }
      addIndex(all, id, entry);
      addIndex(all, name, entry);
    }
    var river = sources && sources.river;
    if (river && Array.isArray(river.persons)) {
      river.persons.forEach(function (entry) { addEntry(entry, true); });
    } else if (river && river.outputs && Array.isArray(river.outputs.persons)) {
      river.outputs.persons.forEach(function (entry) { addEntry(entry, true); });
    }
    var persons = sources && sources.persons;
    if (Array.isArray(persons)) {
      persons.forEach(function (entry) { addEntry(entry, false); });
    } else if (persons && persons.outputs && Array.isArray(persons.outputs.persons)) {
      persons.outputs.persons.forEach(function (entry) { addEntry(entry, false); });
    }
    return { archive: archive, all: all };
  }

  function resolvePersonTarget(raw, sources, indexes) {
    var idx = indexes || buildPersonIndexes(sources);
    var key = stripPrefix(raw, "人物");
    key = stripPrefix(key, "person");
    if (!key) return { ok: false, reason: "无据实体" };
    var archiveHits = idx.archive[key] || [];
    var allHits = idx.all[key] || [];
    if (archiveHits.length !== 1) {
      if (archiveHits.length > 1) return { ok: false, reason: "人物档案不唯一" };
      if (allHits.length > 0) {
        return { ok: false, reason: "无核验交往档案", known: true, id: allHits[0].person_id || key };
      }
      return { ok: false, reason: "无核验交往档案", known: false, id: key };
    }
    var person = archiveHits[0];
    var pid = person.person_id != null ? String(person.person_id) : key;
    var name = person.standard_name != null ? String(person.standard_name) : pid;
    if (pid === "黄宾虹" || name === "黄宾虹") {
      return { ok: false, reason: "谱主本人不设交游直达", id: pid };
    }
    if (person.is_scholar_source === true || !(Number(person.total) > 0)) {
      return { ok: false, reason: "无核验交往档案", known: true, id: pid };
    }
    return {
      ok: true,
      type: "人物",
      id: pid,
      label: name,
      displayName: name,
      person: person
    };
  }

  function buildCityAliasMap(sources) {
    var aliases = {};
    Object.keys(CITY_COORDS).forEach(function (name) { aliases[name] = name; });
    Object.keys(CITY_ALIASES).forEach(function (alias) { aliases[alias] = CITY_ALIASES[alias]; });
    var journey = sources && sources.journey;
    if (journey && isObject(journey.cities)) {
      Object.keys(journey.cities).forEach(function (name) {
        var row = journey.cities[name];
        if (!CITY_COORDS[name]) return;
        aliases[name] = name;
        var list = row && Array.isArray(row.aliases) ? row.aliases : [];
        list.forEach(function (alias) {
          if (alias) aliases[String(alias)] = name;
        });
      });
    }
    return aliases;
  }

  function resolveCityTarget(raw, sources) {
    var key = stripPrefix(raw, "地名");
    key = stripPrefix(key, "place");
    key = stripPrefix(key, "place:");
    if (!key) return { ok: false, reason: "非29城" };
    var aliases = buildCityAliasMap(sources);
    var canonical = aliases[key] || key;
    if (!CITY_COORDS[canonical]) {
      return { ok: false, reason: "非29城", id: key };
    }
    return {
      ok: true,
      type: "地名",
      id: canonical,
      navId: canonical,
      label: canonical,
      displayName: canonical,
      placeId: "place:" + canonical
    };
  }

  function atlasWorkList(atlas) {
    if (!atlas) return [];
    if (Array.isArray(atlas)) return atlas;
    if (atlas.outputs && Array.isArray(atlas.outputs.works)) return atlas.outputs.works;
    if (Array.isArray(atlas.works)) return atlas.works;
    return [];
  }

  function atlasPlaceList(atlas) {
    if (!atlas) return [];
    if (Array.isArray(atlas)) return atlas;
    if (atlas.outputs && Array.isArray(atlas.outputs.places)) return atlas.outputs.places;
    if (Array.isArray(atlas.places)) return atlas.places;
    return [];
  }

  function resolveArtworkTarget(raw, sources) {
    var key = stripPrefix(raw, "作品");
    key = stripPrefix(key, "artwork");
    if (!key) return { ok: false, reason: "无对应作品档案" };
    var works = atlasWorkList(sources && sources.atlas);
    var hits = works.filter(function (work) {
      if (!isObject(work)) return false;
      var id = work.artwork_id != null ? String(work.artwork_id) : "";
      var title = work.title != null ? String(work.title) : "";
      return id === key || title === key;
    });
    if (hits.length !== 1) {
      return { ok: false, reason: hits.length > 1 ? "作品档案不唯一" : "无对应作品档案", id: key };
    }
    var work = hits[0];
    return {
      ok: true,
      type: "作品",
      id: String(work.artwork_id || work.title || key),
      navId: String(work.artwork_id || work.title || key),
      label: String(work.title || key),
      displayName: String(work.title || key),
      work: work
    };
  }

  function resolveLocationTarget(raw, sources) {
    var key = stripPrefix(raw, "地点");
    key = stripPrefix(key, "location");
    var bare = stripPrefix(key, "scenic:");
    if (!bare) return { ok: false, reason: "无对应地点档案" };
    var places = atlasPlaceList(sources && sources.atlas);
    var hits = places.filter(function (place) {
      if (!isObject(place)) return false;
      var id = place.place_id != null ? String(place.place_id) : (place.placeId ? String(place.placeId) : "");
      var name = place.name != null ? String(place.name) : "";
      var aliases = Array.isArray(place.aliases) ? place.aliases : [];
      return id === key || id === "scenic:" + bare || name === bare || aliases.indexOf(bare) >= 0;
    });
    if (hits.length !== 1) {
      return { ok: false, reason: hits.length > 1 ? "地点档案不唯一" : "无对应地点档案", id: key };
    }
    var place = hits[0];
    var name = String(place.name || bare);
    var id = place.place_id != null ? String(place.place_id) : ("scenic:" + name);
    return {
      ok: true,
      type: "地点",
      id: id,
      navId: id,
      label: name,
      displayName: name,
      place: place
    };
  }

  function resolveMentionTarget(type, raw, sources, indexes) {
    var kind = canonicalType(type);
    if (kind === "人物") return resolvePersonTarget(raw, sources, indexes);
    if (kind === "地名") return resolveCityTarget(raw, sources);
    if (kind === "作品") return resolveArtworkTarget(raw, sources);
    if (kind === "地点") return resolveLocationTarget(raw, sources);
    return { ok: false, reason: "未知直达类型" };
  }

  function mentionNames(entry) {
    var names = [];
    if (!isObject(entry)) return names;
    ["display_name", "displayName", "name", "label", "id", "person_id", "place_id", "artwork_id"].forEach(function (key) {
      if (entry[key] != null && trimText(entry[key])) names.push(trimText(entry[key]));
    });
    return names;
  }

  function mentionMatches(entry, type, rawLabel, resolved, sources) {
    if (!isObject(entry)) return false;
    var entryType = canonicalType(entry.type || entry.kind || entry.category);
    if (entryType && entryType !== type) return false;
    var names = mentionNames(entry);
    var expected = trimText(rawLabel);
    if (resolved && resolved.label) names.push(trimText(resolved.label));
    if (resolved && resolved.id) names.push(trimText(resolved.id));
    for (var i = 0; i < names.length; i += 1) {
      var candidate = names[i];
      if (candidate === expected) return true;
      if (type === "地名") {
        var city = resolveCityTarget(candidate, sources);
        if (city.ok && resolved && resolved.ok && city.id === resolved.id) return true;
      } else if (type === "人物") {
        var person = resolvePersonTarget(candidate, sources);
        if (person.ok && resolved && resolved.ok && person.id === resolved.id) return true;
      } else if (type === "作品") {
        var art = resolveArtworkTarget(candidate, sources);
        if (art.ok && resolved && resolved.ok && art.id === resolved.id) return true;
      } else if (type === "地点") {
        var loc = resolveLocationTarget(candidate, sources);
        if (loc.ok && resolved && resolved.ok && loc.id === resolved.id) return true;
      }
    }
    return false;
  }

  function normalizeViewport(viewport) {
    if (typeof viewport === "number") {
      return { width: Math.max(0, finite(viewport, 0)), height: 0 };
    }
    if (isObject(viewport)) {
      var width = viewport.width != null ? viewport.width
        : viewport.innerWidth != null ? viewport.innerWidth
          : viewport.w != null ? viewport.w : 0;
      var height = viewport.height != null ? viewport.height
        : viewport.innerHeight != null ? viewport.innerHeight
          : viewport.h != null ? viewport.h : 0;
      return { width: Math.max(0, finite(width, 0)), height: Math.max(0, finite(height, 0)) };
    }
    return { width: 0, height: 0 };
  }

  function normalizeRect(rect) {
    if (!rect) return { left: 0, top: 0, width: 0, height: 0, right: 0, bottom: 0 };
    var source = rect;
    if (typeof rect.getBoundingClientRect === "function") {
      source = rect.getBoundingClientRect() || {};
    }
    var left = finite(source.left != null ? source.left : source.x, 0);
    var top = finite(source.top != null ? source.top : source.y, 0);
    var width = source.width != null ? finite(source.width, 0)
      : source.right != null ? Math.max(0, finite(source.right, 0) - left) : 0;
    var height = source.height != null ? finite(source.height, 0)
      : source.bottom != null ? Math.max(0, finite(source.bottom, 0) - top) : 0;
    return {
      left: left,
      top: top,
      width: Math.max(0, width),
      height: Math.max(0, height),
      right: left + Math.max(0, width),
      bottom: top + Math.max(0, height)
    };
  }

  function pointFrom(value) {
    if (!value) return { x: 0, y: 0 };
    if (Array.isArray(value)) return { x: finite(value[0], 0), y: finite(value[1], 0) };
    if (isObject(value)) {
      var x = value.x != null ? value.x
        : value.clientX != null ? value.clientX
          : value.pageX != null ? value.pageX
            : value.left != null ? value.left : 0;
      var y = value.y != null ? value.y
        : value.clientY != null ? value.clientY
          : value.pageY != null ? value.pageY
            : value.top != null ? value.top : 0;
      return { x: finite(x, 0), y: finite(y, 0) };
    }
    return { x: 0, y: 0 };
  }

  function moveAvatar(a, b, c) {
    var startPoint;
    var endPoint;
    var opts = {};
    if (isObject(a) && (isObject(a.start) || isObject(a.origin)) &&
        (isObject(a.current) || isObject(a.point) || isObject(a.end)) &&
        a.clientX == null && a.x == null) {
      var originObj = isObject(a.start) ? a.start : a.origin;
      var endObj = isObject(a.current) ? a.current : (isObject(a.point) ? a.point : a.end);
      startPoint = pointFrom(originObj);
      endPoint = pointFrom(endObj);
      opts = a;
    } else if (isObject(a) && isObject(b) && !isObject(b.current) &&
      (b.start != null || b.startX != null || b.origin != null)) {
      endPoint = pointFrom(a);
      if (isObject(b.start)) startPoint = pointFrom(b.start);
      else if (isObject(b.origin) && b.origin.clientX != null) startPoint = pointFrom(b.origin);
      else startPoint = {
        x: finite(b.startX != null ? b.startX : b.x, 0),
        y: finite(b.startY != null ? b.startY : b.y, 0)
      };
      opts = b;
    } else if (isObject(a) && a.clientX != null && a.startX != null) {
      startPoint = { x: finite(a.startX, 0), y: finite(a.startY, 0) };
      endPoint = { x: finite(a.clientX, 0), y: finite(a.clientY, 0) };
      opts = Object.assign({}, a, isObject(c) ? c : {});
    } else {
      startPoint = pointFrom(a);
      endPoint = pointFrom(b);
      opts = isObject(c) ? c : {};
    }

    var dx = endPoint.x - startPoint.x;
    var dy = endPoint.y - startPoint.y;
    var distance = Math.abs(dx) + Math.abs(dy);
    var moved = distance > DRAG_THRESHOLD;

    var originLeft = finite(opts.left != null ? opts.left
      : opts.originLeft != null ? opts.originLeft
        : opts.ox != null ? opts.ox
          : opts.startLeft != null ? opts.startLeft : 0, 0);
    var originTop = finite(opts.top != null ? opts.top
      : opts.originTop != null ? opts.originTop
        : opts.oy != null ? opts.oy
          : opts.startTop != null ? opts.startTop : 0, 0);
    var avatarWidth = Math.max(0, finite(opts.avatarWidth != null ? opts.avatarWidth
      : opts.width != null ? opts.width : opts.elementWidth, AVATAR_WIDTH));
    var avatarHeight = Math.max(0, finite(opts.avatarHeight != null ? opts.avatarHeight
      : opts.height != null ? opts.height : opts.elementHeight, AVATAR_HEIGHT));
    var viewport = normalizeViewport(opts.viewport || {
      width: opts.viewportWidth != null ? opts.viewportWidth : opts.innerWidth,
      height: opts.viewportHeight != null ? opts.viewportHeight : opts.innerHeight
    });
    var rawLeft = originLeft + dx;
    var rawTop = originTop + dy;
    var maxLeft = viewport.width > 0 ? Math.max(0, viewport.width - avatarWidth) : Math.max(0, rawLeft);
    var maxTop = viewport.height > 0 ? Math.max(0, viewport.height - avatarHeight) : Math.max(0, rawTop);
    var candidateLeft = viewport.width > 0 ? clamp(rawLeft, 0, maxLeft) : Math.max(0, rawLeft);
    var candidateTop = viewport.height > 0 ? clamp(rawTop, 0, maxTop) : Math.max(0, rawTop);
    var nextLeft = moved ? candidateLeft : originLeft;
    var nextTop = moved ? candidateTop : originTop;
    var clamped = moved && (nextLeft !== rawLeft || nextTop !== rawTop);

    return {
      moved: moved,
      dragging: moved,
      threshold: DRAG_THRESHOLD,
      distance: distance,
      dx: dx,
      dy: dy,
      start: startPoint,
      current: endPoint,
      origin: { left: originLeft, top: originTop },
      left: nextLeft,
      top: nextTop,
      width: avatarWidth,
      height: avatarHeight,
      viewport: viewport,
      clamped: clamped,
      candidate: { left: candidateLeft, top: candidateTop },
      position: { left: nextLeft, top: nextTop }
    };
  }

  function placeDialog(avatar, viewport, options) {
    var opts = isObject(options) ? options : {};
    var rect;
    var view;
    if (isObject(avatar) && (avatar.avatar != null || avatar.avatarRect != null) &&
        (avatar.viewport != null || avatar.width != null || avatar.height != null)) {
      rect = normalizeRect(avatar.avatar != null ? avatar.avatar : avatar.avatarRect);
      view = normalizeViewport(avatar.viewport || avatar);
      opts = Object.assign({}, avatar, opts);
    } else {
      rect = normalizeRect(avatar);
      view = normalizeViewport(viewport);
    }
    var dialogWidth = Math.max(0, finite(opts.dialogWidth != null ? opts.dialogWidth
      : opts.width, DIALOG_WIDTH));
    var dialogHeight = Math.max(0, finite(opts.dialogHeight != null ? opts.dialogHeight
      : opts.height, DIALOG_HEIGHT));
    var margin = Math.max(0, finite(opts.margin != null ? opts.margin : opts.gap, DIALOG_MARGIN));
    var viewportWidth = view.width;
    var viewportHeight = view.height;
    var effectiveWidth = viewportWidth > 0 ? Math.min(dialogWidth, viewportWidth) : dialogWidth;
    var effectiveHeight = viewportHeight > 0 ? Math.min(dialogHeight, viewportHeight) : dialogHeight;
    var centerX = rect.left + rect.width / 2;
    var side = centerX < viewportWidth / 2 ? "left" : "right";
    var preferredLeft = side === "left" ? margin : viewportWidth - effectiveWidth - margin;
    var maxLeft = Math.max(0, viewportWidth - effectiveWidth);
    var left = viewportWidth > 0 ? clamp(preferredLeft, 0, maxLeft) : Math.max(0, preferredLeft);
    var maxTop = Math.max(0, viewportHeight - effectiveHeight);
    var bottomTop = viewportHeight - effectiveHeight - margin;
    var top = viewportHeight > 0 ? clamp(bottomTop, 0, maxTop) : margin;
    return {
      side: side,
      left: left,
      top: top,
      width: effectiveWidth,
      height: effectiveHeight,
      right: left + effectiveWidth,
      bottom: top + effectiveHeight,
      margin: margin,
      viewport: { width: viewportWidth, height: viewportHeight },
      fits: viewportWidth >= dialogWidth && viewportHeight >= dialogHeight
    };
  }

  function currentDocument(options) {
    if (options && options.document) return options.document;
    if (options && options.doc) return options.doc;
    return typeof document !== "undefined" ? document : null;
  }

  function currentWindow(options) {
    if (options && options.window) return options.window;
    if (options && options.win) return options.win;
    if (typeof window !== "undefined") return window;
    return global && global.window ? global.window : null;
  }

  function isContainerLike(value) {
    if (!value) return false;
    if (typeof value === "string") return /^[#.\[]/.test(value.trim());
    return typeof value === "object" &&
      (typeof value.appendChild === "function" || typeof value.createElement === "function");
  }

  function resolveContainer(container, doc) {
    if (!container) return null;
    if (typeof container === "string") {
      if (!doc || typeof doc.querySelector !== "function") return null;
      var selector = container.charAt(0) === "#" || container.charAt(0) === "." ||
        container.charAt(0) === "[" ? container : "#" + container;
      return doc.querySelector(selector);
    }
    return container;
  }

  function renderSegments(model, options) {
    var opts = isObject(options) ? options : {};
    var doc = currentDocument(opts);
    if (!doc || typeof doc.createElement !== "function") return null;
    var container = resolveContainer(opts.container, doc);
    if (!container) return null;
    var wrap = doc.createElement("div");
    wrap.className = "msg " + (opts.role === "user" ? "user" : "assistant");
    if (model && Array.isArray(model.segments)) {
      model.segments.forEach(function (segment) {
        if (!segment) return;
        if (segment.kind === "badge") {
          var span = doc.createElement("span");
          span.className = segment.className || "mention";
          if (typeof span.setAttribute === "function") {
            span.setAttribute("data-type", segment.type || "");
            span.setAttribute("data-id", String(segment.id == null ? "" : segment.id));
            span.setAttribute("data-name", String(segment.label == null ? "" : segment.label));
            span.setAttribute("role", "button");
            span.setAttribute("tabindex", "0");
            span.setAttribute("title", segment.type + "：" + segment.label);
          }
          if (span.dataset) {
            span.dataset.type = segment.type || "";
            span.dataset.id = String(segment.id == null ? "" : segment.id);
            span.dataset.name = String(segment.label == null ? "" : segment.label);
          }
          span.textContent = String(segment.label == null ? "" : segment.label);
          var activate = function (event) {
            if (event && typeof event.preventDefault === "function") event.preventDefault();
            var handler = opts.onMention || api.onMention;
            if (typeof handler === "function") handler(segment.type, segment.id, opts);
          };
          if (typeof span.addEventListener === "function") {
            span.addEventListener("click", activate);
            span.addEventListener("keydown", function (event) {
              if (event && (event.key === "Enter" || event.key === " ")) activate(event);
            });
          }
          wrap.appendChild(span);
        } else {
          wrap.appendChild(doc.createTextNode(String(segment.text == null ? "" : segment.text)));
        }
      });
    } else if (model && typeof model.text === "string") {
      wrap.appendChild(doc.createTextNode(model.text));
    }
    if (typeof container.appendChild === "function") container.appendChild(wrap);
    if (opts.scroll !== false) {
      var scroller = opts.scrollContainer || container;
      if (scroller && ("scrollTop" in scroller || "scrollHeight" in scroller)) {
        scroller.scrollTop = scroller.scrollHeight || scroller.scrollTop;
      }
    }
    return wrap;
  }

  function renderAnswer(first, second, third) {
    var input = first;
    var options = {};
    var container = null;
    if (isContainerLike(first)) {
      container = first;
      input = second;
      options = isObject(third) ? Object.assign({}, third) : {};
    } else if (isContainerLike(second) && (typeof second === "string" || second.nodeType === 1 ||
      typeof second.appendChild === "function" || typeof second.querySelector === "function")) {
      input = first;
      container = second;
      options = isObject(third) ? Object.assign({}, third) : {};
    } else if (isObject(second)) {
      options = Object.assign({}, second);
    } else {
      options = isObject(third) ? Object.assign({}, third) : {};
    }
    if (options.container != null) container = options.container;

    var answerText;
    var mentions;
    var inputVersion;
    if (isObject(input)) {
      answerText = input.answer != null ? String(input.answer)
        : input.text != null ? String(input.text)
          : input.message != null ? String(input.message) : "";
      mentions = Object.prototype.hasOwnProperty.call(input, "mentions") ? input.mentions : options.mentions;
      inputVersion = input.index_version != null ? input.index_version : options.index_version;
    } else {
      answerText = String(input == null ? "" : input);
      mentions = options.mentions;
      inputVersion = options.index_version;
    }
    var evidenceList = Array.isArray(mentions) ? mentions : null;
    var expectedVersion = options.expectedVersion != null ? options.expectedVersion
      : options.requiredVersion != null ? options.requiredVersion : null;
    var versionOk = true;
    if (expectedVersion != null) {
      versionOk = inputVersion != null && String(inputVersion) === String(expectedVersion);
    }
    var sources = resolveSources(options);
    var indexes = buildPersonIndexes(sources);
    var tokenPattern = /\[\[(人物|地名|作品|地点)[:：]([^\]]+)\]\]/g;
    var segments = [];
    var badges = [];
    var suppressed = [];
    var htmlParts = [];
    var plainParts = [];
    var lastIndex = 0;
    var match;

    function pushText(text) {
      if (!text) return;
      segments.push({ kind: "text", text: text });
      htmlParts.push(escapeHtml(text).replace(/\n/g, "<br>"));
      plainParts.push(text);
    }

    while ((match = tokenPattern.exec(answerText)) !== null) {
      pushText(answerText.slice(lastIndex, match.index));
      var type = canonicalType(match[1]);
      var rawLabel = trimText(match[2]);
      var resolved = resolveMentionTarget(type, rawLabel, sources, indexes);
      var reason = "";
      if (!versionOk) {
        reason = "索引版本不一致";
      } else if (!resolved || !resolved.ok) {
        reason = resolved && resolved.reason ? resolved.reason : "无据实体";
      } else if (evidenceList !== null) {
        var supported = evidenceList.some(function (entry) {
          return mentionMatches(entry, type, rawLabel, resolved, sources);
        });
        if (!supported) reason = "无检索依据";
      }
      if (!reason) {
        var classMap = {
          "人物": "mention person",
          "地名": "mention place",
          "作品": "mention artwork",
          "地点": "mention location"
        };
        var badgeId = resolved.navId != null ? resolved.navId : resolved.id;
        var badgeLabel = resolved.label || rawLabel;
        segments.push({
          kind: "badge",
          type: type,
          id: badgeId,
          label: badgeLabel,
          className: classMap[type] || "mention"
        });
        badges.push({
          type: type,
          id: badgeId,
          label: badgeLabel,
          className: classMap[type] || "mention"
        });
        htmlParts.push('<span class="' + (classMap[type] || "mention") +
          '" data-type="' + escapeHtml(type) + '" data-id="' + escapeHtml(String(badgeId)) +
          '" data-name="' + escapeHtml(badgeLabel) + '" role="button" tabindex="0">' +
          escapeHtml(badgeLabel) + "</span>");
        plainParts.push(badgeLabel);
      } else {
        var note = "（" + reason + "，未发徽标）";
        suppressed.push({ type: type, label: rawLabel, reason: reason });
        var plainToken = rawLabel + note;
        segments.push({ kind: "text", text: plainToken });
        htmlParts.push(escapeHtml(rawLabel) + '<span class="mention-note">' + escapeHtml(note) + "</span>");
        plainParts.push(plainToken);
      }
      lastIndex = match.index + match[0].length;
    }
    pushText(answerText.slice(lastIndex));

    var model = {
      rawText: answerText,
      text: plainParts.join(""),
      html: htmlParts.join(""),
      segments: segments,
      badges: badges,
      suppressed: suppressed,
      mentions: mentions,
      index_version: inputVersion,
      versionOk: versionOk
    };
    if (container) {
      var renderOpts = Object.assign({}, options, { container: container });
      if (options.role == null) renderOpts.role = isObject(input) && input.role ? input.role : "assistant";
      model.node = renderSegments(model, renderOpts);
    }
    return model;
  }

  function renderPlainMessage(text, options) {
    var opts = isObject(options) ? options : {};
    var doc = currentDocument(opts);
    if (!doc || typeof doc.createElement !== "function") return null;
    var container = resolveContainer(opts.container, doc);
    if (!container) return null;
    var wrap = doc.createElement("div");
    wrap.className = "msg " + (opts.role === "assistant" ? "assistant" : "user");
    wrap.textContent = String(text == null ? "" : text);
    if (typeof container.appendChild === "function") container.appendChild(wrap);
    if (opts.scroll !== false) {
      var scroller = opts.scrollContainer || container;
      if (scroller && ("scrollTop" in scroller || "scrollHeight" in scroller)) {
        scroller.scrollTop = scroller.scrollHeight || scroller.scrollTop;
      }
    }
    return wrap;
  }

  function createAssistantSession() {
    return {
      history: [],
      rounds: [],
      epoch: 0,
      indexVersion: null,
      health: "unknown",
      pending: null,
      lastError: null
    };
  }

  var defaultSession = createAssistantSession();
  var activeSession = defaultSession;
  var mentionGeneration = 0;

  function trimHistory(history) {
    if (!Array.isArray(history)) return [];
    if (history.length <= HISTORY_MESSAGES) return history.slice();
    return history.slice(history.length - HISTORY_MESSAGES);
  }

  function historyRounds(historyOrSession) {
    var hist = Array.isArray(historyOrSession) ? historyOrSession
      : historyOrSession && Array.isArray(historyOrSession.history) ? historyOrSession.history : [];
    var count = 0;
    for (var i = 0; i < hist.length; i += 1) {
      if (hist[i] && hist[i].role === "user") count += 1;
    }
    return count;
  }

  function trimRounds(rounds) {
    if (!Array.isArray(rounds)) return [];
    return rounds.length > HISTORY_ROUNDS ? rounds.slice(-HISTORY_ROUNDS) : rounds.slice();
  }

  function appendHistoryEntry(session, role, content, version) {
    var entry = { role: role, content: String(content == null ? "" : content) };
    if (version != null && version !== "") entry.index_version = version;
    var list = Array.isArray(session.history) ? session.history.concat([entry]) : [entry];
    session.history = trimHistory(list);
    return entry;
  }

  function appendRoundRecord(session, record) {
    var rounds = Array.isArray(session.rounds) ? session.rounds.concat([record]) : [record];
    session.rounds = trimRounds(rounds);
    return session.rounds;
  }

  function getFetch(options) {
    var opts = isObject(options) ? options : {};
    if (typeof opts.fetch === "function") return opts.fetch;
    if (typeof opts.fetchImpl === "function") return opts.fetchImpl;
    var win = currentWindow(opts);
    if (win && typeof win.fetch === "function") return win.fetch.bind(win);
    if (global && typeof global.fetch === "function") return global.fetch.bind(global);
    return null;
  }

  function isSameOriginPath(path) {
    return typeof path === "string" && path.charAt(0) === "/" &&
      path.charAt(1) !== "/" && !/^\/[a-z]+:/i.test(path);
  }

  function readResponseJson(response) {
    if (!response) throw new Error("missing response");
    if (typeof response.json === "function") return response.json();
    if (response.body != null && typeof response.body === "string") {
      return Promise.resolve(JSON.parse(response.body));
    }
    return Promise.resolve(response);
  }

  function responseOk(response) {
    if (!response) return false;
    if (typeof response.ok === "boolean") return response.ok;
    if (response.status != null) return Number(response.status) >= 200 && Number(response.status) < 300;
    return true;
  }

  function checkHealth(options) {
    var opts = isObject(options) ? options : {};
    var fetchImpl = getFetch(opts);
    var session = opts.session || activeSession;
    if (!fetchImpl) {
      if (session) session.health = "offline";
      return Promise.resolve({ ok: false, status: 0, health: "offline", error: "fetch unavailable" });
    }
    if (!isSameOriginPath(HEALTH_PATH)) {
      return Promise.resolve({ ok: false, status: 0, health: "offline", error: "invalid path" });
    }
    var result;
    try {
      result = fetchImpl(HEALTH_PATH, {
        method: "GET",
        headers: { "Accept": "application/json" },
        credentials: "same-origin",
        cache: "no-store",
        redirect: "error"
      });
    } catch (error) {
      if (session) session.health = "offline";
      return Promise.resolve({ ok: false, status: 0, health: "offline", error: String(error && error.message || error) });
    }
    return Promise.resolve(result).then(function (response) {
      var status = response && response.status != null ? Number(response.status) : 0;
      if (!responseOk(response)) {
        if (session) session.health = "offline";
        return { ok: false, status: status, health: "offline", error: "health status " + status };
      }
      return readResponseJson(response).then(function (data) {
        if (!isObject(data) || data.index_version == null) {
          if (session) session.health = "degraded";
          return { ok: false, status: status, health: "degraded", error: "invalid health payload" };
        }
        if (session) {
          session.indexVersion = data.index_version;
          session.health = data.status === "degraded" ? "degraded" : "ok";
        }
        return {
          ok: true,
          status: status,
          health: data.status === "degraded" ? "degraded" : "ok",
          data: data,
          index_version: data.index_version
        };
      });
    }).catch(function (error) {
      if (session) session.health = "offline";
      return { ok: false, status: 0, health: "offline", error: String(error && error.message || error) };
    });
  }

  function addOfflineMentions(mentions, type, id, display, claimId) {
    mentions.push({
      type: type,
      id: id,
      display_name: display,
      claim_id: claimId
    });
  }

  function offlineAnswer(question, options) {
    var opts = isObject(options) ? options : {};
    var q = trimText(question);
    var sources = resolveSources(opts);
    var journey = sources.journey || {};
    var river = sources.river || {};
    var persons = Array.isArray(river.persons) ? river.persons : [];
    var cities = isObject(journey.cities) ? journey.cities : {};
    var moves = Array.isArray(journey.moves) ? journey.moves : [];
    var works = atlasWorkList(sources.atlas);
    var places = atlasPlaceList(sources.atlas);
    var mentions = [];
    var lines = [];
    var startup = opts.startReason === "ask"
      ? "本地问答服务暂不可用，已降级为离线检索证据模式。请按当次配置运行 python -m service.api --entry-origin <入口源> --api-origin <后端源>，或运行 " + STARTUP_COMMAND + " 启动同源入口。"
      : "本地问答服务未启动，已切换离线检索证据模式。请运行 " + STARTUP_COMMAND + " 启动同源入口。";
    lines.push(startup);

    var cityHit = null;
    var cityNames = Object.keys(cities).concat(Object.keys(CITY_COORDS));
    cityNames.forEach(function (name) {
      if (cityHit) return;
      var row = cities[name] || {};
      var aliases = [name].concat(Array.isArray(row.aliases) ? row.aliases : []);
      aliases.forEach(function (alias) {
        if (cityHit) return;
        if (alias && q.indexOf(alias) >= 0) cityHit = { canonical: CITY_ALIASES[alias] || alias, alias: alias };
      });
    });
    if (cityHit) {
      var resolvedCity = resolveCityTarget(cityHit.canonical, sources);
      if (resolvedCity && resolvedCity.ok) {
        var move = moves.find(function (row) {
          return row && (row.to === resolvedCity.id || row.place === resolvedCity.id);
        });
        var placeRow = places.find(function (row) {
          return row && (row.name === resolvedCity.id || row.name === cityHit.alias);
        });
        var text = "年谱与图谱证据：";
        if (move && move.year != null) text += move.year + "年迁徙或居留" + resolvedCity.label + "；";
        if (placeRow) {
          text += resolvedCity.label + "相关游历见第" + (placeRow.sequence || 1) + "处行程；";
        }
        if (!move && !placeRow) text += "年谱有" + resolvedCity.label + "相关条目；";
        text += "可点 [[地名:" + resolvedCity.label + "]] 定位该城全史。";
        lines.push(text);
        addOfflineMentions(mentions, "地名", resolvedCity.navId || resolvedCity.id, resolvedCity.label, "offline-" + mentions.length);
      }
    }

    var personHit = null;
    persons.forEach(function (person) {
      if (personHit || !isObject(person)) return;
      var name = person.standard_name || person.person_id;
      if (name && q.indexOf(name) >= 0 && Number(person.total) > 0 && !person.is_scholar_source &&
          name !== "黄宾虹") {
        personHit = person;
      }
    });
    if (personHit) {
      var pname = personHit.standard_name || personHit.person_id;
      var ptext = "年谱交游证据：" + pname + "属" + (personHit.primary_circle || "交游圈") +
        "，核验往来" + personHit.total + "次（" + personHit.firstInteraction + "–" +
        personHit.lastInteraction + "，峰年" + personHit.peakYear + "）。可点 [[人物:" +
        pname + "]] 进入深读档案。";
      lines.push(ptext);
      addOfflineMentions(mentions, "人物", personHit.person_id || pname, pname, "offline-" + mentions.length);
    }

    var workHit = null;
    works.forEach(function (work) {
      if (workHit || !isObject(work)) return;
      var title = work.title != null ? String(work.title) : "";
      if (title && q.indexOf(title) >= 0) workHit = work;
    });
    if (workHit) {
      lines.push("年谱创作证据：" + workHit.year + "年《" + workHit.title + "》，类别" +
        (workHit.category || workHit.genre || "未分类") + "。可点 [[作品:" + workHit.title +
        "]] 打开第二屏作品弹层。");
      addOfflineMentions(mentions, "作品", workHit.artwork_id || workHit.title, workHit.title, "offline-" + mentions.length);
    }

    var locationHit = null;
    places.forEach(function (place) {
      if (locationHit || !isObject(place)) return;
      var pname = place.name != null ? String(place.name) : "";
      if (pname && q.indexOf(pname) >= 0) locationHit = place;
    });
    if (locationHit) {
      var lname = String(locationHit.name);
      var lid = locationHit.place_id || ("scenic:" + lname);
      lines.push("年谱游历证据：" + lname + "首访见第" +
        ((locationHit.firstVisit && locationHit.firstVisit.page) || "—") + "页。可点 [[地点:" +
        lname + "]] 直达第二屏地点弹层。");
      addOfflineMentions(mentions, "地点", lid, lname, "offline-" + mentions.length);
    }

    if (q.indexOf("画") >= 0 && !personHit && !workHit) {
      lines.push("离线画学条目：五笔为平、圆、留、重、变；七墨为浓、淡、破、泼、积、焦、宿。");
    }

    if (lines.length === 1) {
      lines.push("离线检索未命中相关证据，不能断言史料未载。");
    }

    return {
      ok: false,
      degraded: true,
      mode: "offline",
      status: "degraded",
      answer: lines.join("\n"),
      mentions: mentions,
      claims: [],
      triples: [],
      chunks: [],
      cards: [],
      warnings: ["offline-evidence"],
      startupCommand: STARTUP_COMMAND
    };
  }

  function resolveSession(options) {
    if (isObject(options) && options.session && isObject(options.session)) return options.session;
    if (isObject(options) && Array.isArray(options.history)) return options;
    if (activeSession) return activeSession;
    defaultSession = createAssistantSession();
    activeSession = defaultSession;
    return defaultSession;
  }

  function dispatchStore(options, action) {
    if (!options) return null;
    var store = options.store;
    if (!store || typeof store.dispatch !== "function") return null;
    try {
      return store.dispatch(action);
    } catch (error) {
      return null;
    }
  }

  function isEpochStale(session, startedEpoch, startedMention) {
    if (!session) return false;
    if (Number(session.epoch) !== Number(startedEpoch)) return true;
    if (Number(mentionGeneration) !== Number(startedMention)) return true;
    return false;
  }

  function sendQuestion(question, options) {
    var opts = isObject(options) ? options : {};
    var q = trimText(question);
    if (!q) {
      return Promise.reject(new Error("empty question"));
    }
    var session = resolveSession(opts);
    if (opts.activate !== false) activeSession = session;
    session.pending = null;
    session.epoch = (Number(session.epoch) || 0) + 1;
    var startedEpoch = session.epoch;
    var startedMention = mentionGeneration;
    var sources = resolveSources(opts);
    var fetchImpl = getFetch(opts);
    var ui = opts.ui || null;
    var doc = currentDocument(opts);
    var container = ui && ui.body ? ui.body : resolveContainer(opts.container, doc);
    var scrollContainer = ui && ui.scroll ? ui.scroll : container;
    if (container) {
      renderPlainMessage(q, {
        document: doc,
        container: container,
        scrollContainer: scrollContainer,
        role: "user"
      });
    }

    function staleResult() {
      return {
        ok: false,
        stale: true,
        discarded: true,
        status: "stale",
        mode: "stale",
        answer: "",
        error: "stale response discarded"
      };
    }

    function finishOffline(reason, status) {
      if (isEpochStale(session, startedEpoch, startedMention)) return staleResult();
      var offline = offlineAnswer(q, {
        journey: sources.journey,
        river: sources.river,
        atlas: sources.atlas,
        persons: sources.persons,
        startReason: status === 503 || status === 504 || status === 0 || !status ? "ask" : "startup"
      });
      var rendered = renderAnswer(offline, {
        journey: sources.journey,
        river: sources.river,
        atlas: sources.atlas,
        persons: sources.persons,
        mentions: offline.mentions,
        container: container,
        document: doc,
        scrollContainer: scrollContainer,
        role: "assistant",
        onMention: opts.onMention
      });
      var version = session.indexVersion;
      appendHistoryEntry(session, "user", q, version);
      appendHistoryEntry(session, "assistant", offline.answer, version);
      appendRoundRecord(session, { question: q, answer: offline.answer, mode: "offline", stale: false });
      session.lastError = reason ? String(reason) : "offline";
      session.health = "offline";
      if (opts.store) dispatchStore(opts, { type: "ASSISTANT_HEALTH", health: "offline" });
      var output = Object.assign({}, offline, {
        rendered: rendered,
        badges: rendered.badges,
        suppressed: rendered.suppressed,
        history: session.history.slice(),
        rounds: session.rounds.slice(),
        error: reason ? String(reason.message || reason) : "offline",
        statusCode: status || 0,
        epoch: startedEpoch
      });
      if (typeof opts.onAssistant === "function") opts.onAssistant(output);
      return output;
    }

    var healthPromise;
    if (session.indexVersion != null && opts.refreshHealth !== true) {
      healthPromise = Promise.resolve({
        ok: true,
        health: session.health || "ok",
        index_version: session.indexVersion
      });
    } else {
      healthPromise = checkHealth({
        fetch: fetchImpl,
        session: session,
        window: opts.window
      });
    }

    return Promise.resolve(healthPromise).then(function (health) {
      if (isEpochStale(session, startedEpoch, startedMention)) return staleResult();
      if (!health || !health.ok) {
        return finishOffline(health && health.error ? health.error : "health unavailable", health && health.status);
      }
      var version = health.index_version != null ? health.index_version : session.indexVersion;
      if (!fetchImpl || !isSameOriginPath(ASK_PATH)) {
        return finishOffline("fetch unavailable", 0);
      }
      var priorHistory = trimHistory(session.history).map(function (entry) {
        var row = { role: entry.role, content: entry.content };
        if (entry.index_version != null) row.index_version = entry.index_version;
        else if (version != null) row.index_version = version;
        return row;
      });
      var body = JSON.stringify({
        question: q,
        history: priorHistory,
        index_version: version
      });
      var fetchResult;
      try {
        fetchResult = fetchImpl(ASK_PATH, {
          method: "POST",
          headers: { "Content-Type": "application/json", "Accept": "application/json" },
          body: body,
          credentials: "same-origin",
          cache: "no-store",
          redirect: "error"
        });
      } catch (error) {
        return finishOffline(error, 0);
      }
      return Promise.resolve(fetchResult).then(function (response) {
        if (isEpochStale(session, startedEpoch, startedMention)) return staleResult();
        var status = response && response.status != null ? Number(response.status) : 0;
        if (!responseOk(response)) {
          return finishOffline("ask status " + status, status);
        }
        return readResponseJson(response).then(function (data) {
          if (isEpochStale(session, startedEpoch, startedMention)) return staleResult();
          if (!isObject(data) || typeof data.answer !== "string") {
            return finishOffline("invalid answer payload", status);
          }
          if (data.index_version == null || String(data.index_version) !== String(version)) {
            return staleResult();
          }
          var rendered = renderAnswer(data, {
            journey: sources.journey,
            river: sources.river,
            atlas: sources.atlas,
            persons: sources.persons,
            mentions: data.mentions,
            expectedVersion: version,
            index_version: data.index_version,
            container: container,
            document: doc,
            scrollContainer: scrollContainer,
            role: "assistant",
            onMention: opts.onMention
          });
          appendHistoryEntry(session, "user", q, version);
          appendHistoryEntry(session, "assistant", data.answer, version);
          appendRoundRecord(session, { question: q, answer: data.answer, mode: data.mode || "evidence", stale: false });
          session.health = data.status === "degraded" ? "degraded" : "ok";
          session.lastError = null;
          if (opts.store) dispatchStore(opts, { type: "ASSISTANT_HEALTH", health: session.health });
          var output = Object.assign({}, data, {
            ok: true,
            stale: false,
            rendered: rendered,
            badges: rendered.badges,
            suppressed: rendered.suppressed,
            history: session.history.slice(),
            rounds: session.rounds.slice(),
            epoch: startedEpoch
          });
          if (typeof opts.onAssistant === "function") opts.onAssistant(output);
          return output;
        });
      }).catch(function (error) {
        return finishOffline(error, 0);
      });
    }).catch(function (error) {
      return finishOffline(error, 0);
    });
  }

  function resolveStore(options) {
    if (options && options.store) return options.store;
    var candidates = [
      global && global.HBH_STORE,
      global && global.HBH_STORE_INSTANCE,
      global && global.HBH && global.HBH.store,
      global && global.store
    ];
    for (var i = 0; i < candidates.length; i += 1) {
      var candidate = candidates[i];
      if (candidate && typeof candidate.navigate === "function" &&
          typeof candidate.getState === "function") return candidate;
    }
    return null;
  }

  function resolveMapController(options) {
    if (options && (options.mapController || options.controller)) {
      return options.mapController || options.controller;
    }
    var doc = currentDocument(options);
    if (doc && typeof doc.getElementById === "function") {
      var root = doc.getElementById("map");
      if (root && root.__mapController) return root.__mapController;
    }
    if (global && global.__mapController) return global.__mapController;
    return null;
  }

  function bumpEpochs(store, options) {
    mentionGeneration += 1;
    if (activeSession) activeSession.epoch = (Number(activeSession.epoch) || 0) + 1;
    if (options && options.session) options.session.epoch = (Number(options.session.epoch) || 0) + 1;
    if (options && options.onEpoch) {
      try { options.onEpoch(mentionGeneration); } catch (error) {}
    }
    var st = store && typeof store.getState === "function" ? store.getState() : null;
    if (st && isObject(st)) {
      if (isObject(st.map)) st.map.epoch = (Number(st.map.epoch) || 0) + 1;
      if (isObject(st.assistant)) st.assistant.epoch = (Number(st.assistant.epoch) || 0) + 1;
    }
    return { generation: mentionGeneration, state: st };
  }

  function navigatePerson(raw, options) {
    var sources = resolveSources(options);
    var target = resolvePersonTarget(raw, sources);
    if (!target.ok) return { ok: false, type: "人物", id: trimText(raw), reason: target.reason };
    var store = resolveStore(options);
    var epochInfo = bumpEpochs(store, options);
    if (store) {
      store.navigate("river", {
        personId: target.id,
        deepRead: true,
        riverView: "river",
        scope: "all"
      });
    }
    var controller = options && (options.riverController || options.river);
    if (controller && typeof controller.openPerson === "function") {
      try { controller.openPerson(target.id); } catch (error) {}
    }
    if (typeof options.onNavigate === "function") {
      try { options.onNavigate("river", target.id, "人物"); } catch (error) {}
    }
    var st = store && typeof store.getState === "function" ? store.getState() : null;
    return {
      ok: true,
      type: "人物",
      id: target.id,
      navId: target.id,
      screen: "river",
      deepRead: true,
      epoch: epochInfo.generation,
      state: st
    };
  }

  function navigateCity(raw, options) {
    var sources = resolveSources(options);
    var target = resolveCityTarget(raw, sources);
    if (!target.ok) return { ok: false, type: "地名", id: trimText(raw), reason: target.reason };
    var store = resolveStore(options);
    var controller = resolveMapController(options);
    mentionGeneration += 1;
    if (activeSession) activeSession.epoch = (Number(activeSession.epoch) || 0) + 1;
    if (options && options.session) options.session.epoch = (Number(options.session.epoch) || 0) + 1;
    if (store) {
      if (typeof store.cancelFrame === "function") {
        try { store.cancelFrame("map"); } catch (error) {}
      }
      store.navigate("map", {
        play: false,
        cityId: target.navId
      });
      var stAfter = store.getState();
      if (stAfter && isObject(stAfter.map)) stAfter.map.epoch = (Number(stAfter.map.epoch) || 0) + 1;
      if (stAfter && isObject(stAfter.assistant)) stAfter.assistant.epoch = (Number(stAfter.assistant.epoch) || 0) + 1;
    }
    if (controller) {
      if (typeof controller.pause === "function") {
        try { controller.pause(); } catch (error) {}
      }
      if (typeof controller.selectCity === "function") {
        try { controller.selectCity(target.navId); } catch (error) {}
      }
    }
    if (typeof options.onNavigate === "function") {
      try { options.onNavigate("map", target.navId, "地名"); } catch (error) {}
    }
    var st = store && typeof store.getState === "function" ? store.getState() : null;
    var history = st && st.map ? st.map.cityHistory : undefined;
    return {
      ok: true,
      type: "地名",
      id: target.navId,
      navId: target.navId,
      screen: "map",
      cityId: target.navId,
      cityHistory: history,
      epoch: mentionGeneration,
      state: st
    };
  }

  function navigateArtwork(raw, options) {
    var sources = resolveSources(options);
    var target = resolveArtworkTarget(raw, sources);
    if (!target.ok) return { ok: false, type: "作品", id: trimText(raw), reason: target.reason };
    var store = resolveStore(options);
    var epochInfo = bumpEpochs(store, options);
    if (store) {
      store.navigate("atlas", {
        workId: target.navId,
        placeId: null,
        modal: true
      });
    }
    if (typeof options.onNavigate === "function") {
      try { options.onNavigate("atlas", target.navId, "作品"); } catch (error) {}
    }
    var st = store && typeof store.getState === "function" ? store.getState() : null;
    return {
      ok: true,
      type: "作品",
      id: target.navId,
      navId: target.navId,
      label: target.label,
      screen: "atlas",
      workId: target.navId,
      modal: true,
      epoch: epochInfo.generation,
      state: st
    };
  }

  function navigateLocation(raw, options) {
    var sources = resolveSources(options);
    var target = resolveLocationTarget(raw, sources);
    if (!target.ok) return { ok: false, type: "地点", id: trimText(raw), reason: target.reason };
    var store = resolveStore(options);
    var epochInfo = bumpEpochs(store, options);
    if (store) {
      store.navigate("atlas", {
        placeId: target.navId,
        workId: null,
        modal: true
      });
    }
    if (typeof options.onNavigate === "function") {
      try { options.onNavigate("atlas", target.navId, "地点"); } catch (error) {}
    }
    var st = store && typeof store.getState === "function" ? store.getState() : null;
    return {
      ok: true,
      type: "地点",
      id: target.navId,
      navId: target.navId,
      label: target.label,
      screen: "atlas",
      placeId: target.navId,
      modal: true,
      epoch: epochInfo.generation,
      state: st
    };
  }

  function onMention(type, id, options) {
    var opts = isObject(options) ? options : {};
    var kind = canonicalType(type);
    if (kind === "人物") return navigatePerson(id, opts);
    if (kind === "地名") return navigateCity(id, opts);
    if (kind === "作品") return navigateArtwork(id, opts);
    if (kind === "地点") return navigateLocation(id, opts);
    return { ok: false, type: trimText(type), id: trimText(id), reason: "未知直达类型" };
  }

  function continueMap(options) {
    var opts = isObject(options) ? options : {};
    var store = resolveStore(opts);
    var controller = resolveMapController(opts);
    if (controller && typeof controller.resume === "function") {
      try { controller.resume(); } catch (error) {}
    }
    if (store) {
      var st = store.getState();
      if (st && st.map && st.map.cityId != null) {
        store.dispatch({ type: "MAP_SELECT_CITY", cityId: null });
      }
      store.dispatch({ type: "MAP_PLAY" });
      var after = store.getState();
      return {
        ok: true,
        screen: after ? after.screen : "map",
        cityId: after && after.map ? after.map.cityId : null,
        playing: Boolean(after && after.map && after.map.playing),
        paused: Boolean(after && after.map && after.map.paused),
        playhead: after && after.map ? after.map.playhead : undefined,
        holdRemaining: after && after.map ? after.map.holdRemaining : undefined,
        state: after
      };
    }
    return { ok: Boolean(controller), screen: "map" };
  }

  function ensureStyle(doc) {
    if (!doc || typeof doc.createElement !== "function") return null;
    var existing = typeof doc.getElementById === "function" ? doc.getElementById("assistant-style") : null;
    if (existing) {
      if (existing.textContent !== ASSISTANT_CSS) existing.textContent = ASSISTANT_CSS;
      return existing;
    }
    var style = doc.createElement("style");
    style.id = "assistant-style";
    style.textContent = ASSISTANT_CSS;
    var head = doc.head || doc.documentElement;
    if (head && typeof head.appendChild === "function") head.appendChild(style);
    return style;
  }

  function ensureAssistantDom(doc) {
    if (!doc) return { root: null, bubble: null, win: null, body: null, form: null, input: null };
    ensureStyle(doc);
    var root = typeof doc.getElementById === "function" ? doc.getElementById("assistant") : null;
    if (!root && typeof doc.createElement === "function" && doc.body) {
      root = doc.createElement("div");
      root.id = "assistant";
      root.setAttribute("aria-label", "书童黄宾虹");
      var bubble = doc.createElement("div");
      bubble.className = "bubble";
      bubble.id = "assistant-bubble";
      bubble.textContent = BUBBLE_TEXT;
      var img = doc.createElement("img");
      img.className = "sprite";
      img.setAttribute("src", SPRITE_SRC);
      img.setAttribute("alt", "黄宾虹小像");
      img.setAttribute("draggable", "false");
      root.appendChild(bubble);
      root.appendChild(img);
      doc.body.appendChild(root);
    }
    var win = typeof doc.getElementById === "function" ? doc.getElementById("chat-win") : null;
    if (!win && typeof doc.createElement === "function" && doc.body) {
      win = doc.createElement("div");
      win.id = "chat-win";
      win.setAttribute("role", "dialog");
      win.setAttribute("aria-label", "离线书童问答");
      win.innerHTML =
        '<header><span>书童黄宾虹 · 离线证据</span>' +
        '<button id="chat-close" type="button" aria-label="关闭">×</button></header>' +
        '<div id="chat-body"></div>' +
        '<form id="chat-form"><input id="chat-input" placeholder="问年谱、人物或地点…" autocomplete="off">' +
        '<button type="submit">问</button></form>';
      doc.body.appendChild(win);
    }
    var bubbleEl = root && root.querySelector ? root.querySelector(".bubble") :
      (typeof doc.getElementById === "function" ? doc.getElementById("assistant-bubble") : null);
    if (!bubbleEl && typeof doc.getElementById === "function") bubbleEl = doc.getElementById("assistant-bubble");
    if (bubbleEl && !bubbleEl.textContent) bubbleEl.textContent = BUBBLE_TEXT;
    var body = typeof doc.getElementById === "function" ? doc.getElementById("chat-body") : null;
    var form = typeof doc.getElementById === "function" ? doc.getElementById("chat-form") : null;
    var input = typeof doc.getElementById === "function" ? doc.getElementById("chat-input") : null;
    var close = typeof doc.getElementById === "function" ? doc.getElementById("chat-close") : null;
    return { root: root, bubble: bubbleEl, win: win, body: body, form: form, input: input, close: close };
  }

  function createAssistant(options) {
    var opts = isObject(options) ? options : {};
    var doc = currentDocument(opts);
    var win = currentWindow(opts);
    var session = opts.session || createAssistantSession();
    activeSession = session;
    var dom = ensureAssistantDom(doc);
    if (!dom.root) {
      return {
        session: session,
        mounted: false,
        open: function () { return this; },
        close: function () { return this; },
        toggle: function () { return this; },
        ask: function (q) { return sendQuestion(q, Object.assign({}, opts, { session: session })); },
        destroy: function () {}
      };
    }
    var controller = {
      session: session,
      root: dom.root,
      bubble: dom.bubble,
      win: dom.win,
      body: dom.body,
      mounted: true,
      drag: null,
      timers: [],
      placement: null,
      avatarPlacement: null,
      dialogPlacement: null,
      dragged: false
    };
    var timers = opts.timers || {
      setTimeout: function (fn, ms) { return (win && win.setTimeout ? win.setTimeout : setTimeout)(fn, ms); },
      clearTimeout: function (id) { return (win && win.clearTimeout ? win.clearTimeout : clearTimeout)(id); },
      setInterval: function (fn, ms) { return (win && win.setInterval ? win.setInterval : setInterval)(fn, ms); },
      clearInterval: function (id) { return (win && win.clearInterval ? win.clearInterval : clearInterval)(id); }
    };

    function viewport() {
      var width = win && win.innerWidth != null ? Number(win.innerWidth) : 1440;
      var height = win && win.innerHeight != null ? Number(win.innerHeight) : 900;
      return { width: finite(width, 1440), height: finite(height, 900) };
    }

    function rootRect() {
      if (dom.root && typeof dom.root.getBoundingClientRect === "function") {
        var r = dom.root.getBoundingClientRect();
        if (r && (r.width || r.height || r.left || r.top)) return r;
      }
      if (controller.dragged && controller.avatarPlacement) {
        return {
          left: controller.avatarPlacement.left,
          top: controller.avatarPlacement.top,
          width: controller.avatarPlacement.width || AVATAR_WIDTH,
          height: controller.avatarPlacement.height || AVATAR_HEIGHT
        };
      }
      var vp = viewport();
      return {
        left: Math.max(0, vp.width - 24 - AVATAR_WIDTH),
        top: Math.max(0, vp.height - 24 - AVATAR_HEIGHT),
        width: AVATAR_WIDTH,
        height: AVATAR_HEIGHT
      };
    }

    function applyDialogPlacement() {
      if (!dom.win) return null;
      var placement = placeDialog(rootRect(), viewport(), {
        dialogWidth: DIALOG_WIDTH,
        dialogHeight: DIALOG_HEIGHT,
        margin: DIALOG_MARGIN
      });
      controller.dialogPlacement = placement;
      if (dom.win.style) {
        dom.win.style.left = placement.left + "px";
        dom.win.style.top = placement.top + "px";
        dom.win.style.right = "auto";
        dom.win.style.bottom = "auto";
      }
      return placement;
    }

    function applyRootPosition(left, top) {
      controller.dragged = true;
      var rect = rootRect();
      controller.avatarPlacement = {
        left: left,
        top: top,
        width: rect.width || AVATAR_WIDTH,
        height: rect.height || AVATAR_HEIGHT
      };
      if (dom.root.style) {
        dom.root.style.left = left + "px";
        dom.root.style.top = top + "px";
        dom.root.style.right = "auto";
        dom.root.style.bottom = "auto";
      }
      if (opts.store) {
        dispatchStore(opts, { type: "ASSISTANT_POSITION", left: left, top: top });
      }
    }

    function open() {
      if (dom.win && dom.win.classList) dom.win.classList.add("open");
      dispatchStore(opts, { type: "ASSISTANT_OPEN" });
      if (dom.body && (!dom.body.children || dom.body.children.length === 0)) {
        renderPlainMessage("我是离线书童。可直接问年谱人物、地点或交游；点击姓名与地名可跨屏定位。", {
          document: doc,
          container: dom.body,
          scrollContainer: dom.body,
          role: "assistant"
        });
      }
      applyDialogPlacement();
      if (session.indexVersion == null) heartbeat();
      return controller;
    }

    function close() {
      if (dom.win && dom.win.classList) dom.win.classList.remove("open");
      dispatchStore(opts, { type: "ASSISTANT_CLOSE" });
      return controller;
    }

    function toggle() {
      var isOpen = dom.win && dom.win.classList && dom.win.classList.contains("open");
      return isOpen ? close() : open();
    }

    function heartbeat() {
      return checkHealth({
        fetch: getFetch(opts),
        session: session,
        window: win
      }).then(function (result) {
        if (opts.store) {
          dispatchStore(opts, { type: "ASSISTANT_HEALTH", health: result.ok ? result.health : "offline" });
        }
        return result;
      });
    }

    function ask(question) {
      return sendQuestion(question, Object.assign({}, opts, {
        session: session,
        store: opts.store,
        ui: { body: dom.body, scroll: dom.body },
        onMention: function (type, id) {
          return api.onMention(type, id, opts);
        }
      }));
    }

    function onPointerDown(event) {
      if (!event) return;
      if (event.button != null && Number(event.button) !== 0) return;
      var rect = rootRect();
      controller.drag = {
        pointerId: event.pointerId,
        startX: finite(event.clientX, 0),
        startY: finite(event.clientY, 0),
        left: rect.left,
        top: rect.top,
        width: rect.width || AVATAR_WIDTH,
        height: rect.height || AVATAR_HEIGHT,
        moved: false,
        active: true
      };
      if (dom.root.classList) dom.root.classList.add("dragging");
      if (dom.root.setPointerCapture && event.pointerId != null) {
        try { dom.root.setPointerCapture(event.pointerId); } catch (error) {}
      }
      if (event.preventDefault) event.preventDefault();
    }

    function onPointerMove(event) {
      var drag = controller.drag;
      if (!drag || !drag.active) return;
      if (drag.pointerId != null && event && event.pointerId != null &&
          event.pointerId !== drag.pointerId) return;
      var vp = viewport();
      var result = moveAvatar(
        { x: drag.startX, y: drag.startY },
        {
          x: event && event.clientX != null ? event.clientX : drag.startX,
          y: event && event.clientY != null ? event.clientY : drag.startY
        },
        {
          left: drag.left,
          top: drag.top,
          width: drag.width,
          height: drag.height,
          viewportWidth: vp.width,
          viewportHeight: vp.height
        }
      );
      if (result.moved) drag.moved = true;
      if (drag.moved) {
        var target = result.moved ? result : result.candidate;
        applyRootPosition(target.left, target.top);
        applyDialogPlacement();
      }
      if (event && event.preventDefault) event.preventDefault();
    }

    function endPointer(event, cancelled) {
      var drag = controller.drag;
      if (!drag || !drag.active) return;
      if (drag.pointerId != null && event && event.pointerId != null &&
          event.pointerId !== drag.pointerId) return;
      drag.active = false;
      if (dom.root.releasePointerCapture && drag.pointerId != null) {
        try { dom.root.releasePointerCapture(drag.pointerId); } catch (error) {}
      }
      if (dom.root.classList) dom.root.classList.remove("dragging");
      controller.drag = null;
      if (!cancelled && !drag.moved) toggle();
      applyDialogPlacement();
    }

    function onResize() {
      var vp = viewport();
      if (controller.dragged) {
        var rect = rootRect();
        var result = moveAvatar(
          { x: rect.left, y: rect.top },
          { x: rect.left, y: rect.top },
          {
            left: rect.left,
            top: rect.top,
            width: rect.width || AVATAR_WIDTH,
            height: rect.height || AVATAR_HEIGHT,
            viewportWidth: vp.width,
            viewportHeight: vp.height
          }
        );
        applyRootPosition(result.candidate.left, result.candidate.top);
      }
      applyDialogPlacement();
    }

    function onSubmit(event) {
      if (event && event.preventDefault) event.preventDefault();
      if (!dom.input) return;
      var q = trimText(dom.input.value);
      if (!q) return;
      dom.input.value = "";
      ask(q).catch(function () {});
    }

    if (dom.root && typeof dom.root.addEventListener === "function") {
      dom.root.addEventListener("pointerdown", onPointerDown);
      dom.root.addEventListener("pointermove", onPointerMove);
      dom.root.addEventListener("pointerup", function (event) { endPointer(event, false); });
      dom.root.addEventListener("pointercancel", function (event) { endPointer(event, true); });
    }
    if (win && typeof win.addEventListener === "function") {
      win.addEventListener("resize", onResize);
    }
    if (dom.close && typeof dom.close.addEventListener === "function") {
      dom.close.addEventListener("click", function (event) {
        if (event && event.preventDefault) event.preventDefault();
        close();
      });
    }
    if (dom.form && typeof dom.form.addEventListener === "function") {
      dom.form.addEventListener("submit", onSubmit);
    }

    if (dom.bubble && dom.bubble.classList) {
      var showTimer = timers.setTimeout(function () {
        dom.bubble.classList.add("show");
      }, BUBBLE_SHOW_MS);
      var hideTimer = timers.setTimeout(function () {
        dom.bubble.classList.remove("show");
      }, BUBBLE_HIDE_MS);
      controller.timers.push(showTimer, hideTimer);
    }

    var heartbeatTimer = null;
    if (typeof timers.setInterval === "function" && opts.heartbeat !== false) {
      heartbeatTimer = timers.setInterval(function () { heartbeat(); }, HEARTBEAT_MS);
      controller.heartbeatTimer = heartbeatTimer;
    }
    if (opts.autoHealth !== false) heartbeat();

    controller.open = open;
    controller.close = close;
    controller.toggle = toggle;
    controller.ask = ask;
    controller.heartbeat = heartbeat;
    controller.applyDialogPlacement = applyDialogPlacement;
    controller.onResize = onResize;
    controller.destroy = function () {
      controller.timers.forEach(function (id) { timers.clearTimeout(id); });
      if (heartbeatTimer != null && typeof timers.clearInterval === "function") {
        timers.clearInterval(heartbeatTimer);
      }
      if (win && typeof win.removeEventListener === "function") {
        win.removeEventListener("resize", onResize);
      }
      if (dom.root && typeof dom.root.removeEventListener === "function") {
        dom.root.removeEventListener("pointerdown", onPointerDown);
        dom.root.removeEventListener("pointermove", onPointerMove);
      }
    };
    defineHidden(dom.root, "__assistantController", controller);
    return controller;
  }

  function mountAssistant(options) {
    return createAssistant(options);
  }

  function initAssistant(options) {
    return createAssistant(options);
  }

  var api = {
    DRAG_THRESHOLD: DRAG_THRESHOLD,
    DIALOG_WIDTH: DIALOG_WIDTH,
    DIALOG_HEIGHT: DIALOG_HEIGHT,
    DIALOG_MARGIN: DIALOG_MARGIN,
    BUBBLE_SHOW_MS: BUBBLE_SHOW_MS,
    BUBBLE_HIDE_MS: BUBBLE_HIDE_MS,
    BUBBLE_TEXT: BUBBLE_TEXT,
    HEARTBEAT_MS: HEARTBEAT_MS,
    HISTORY_ROUNDS: HISTORY_ROUNDS,
    HISTORY_MESSAGES: HISTORY_MESSAGES,
    ASSISTANT_Z_INDEX: ASSISTANT_Z_INDEX,
    ASK_PATH: ASK_PATH,
    HEALTH_PATH: HEALTH_PATH,
    STARTUP_COMMAND: STARTUP_COMMAND,
    AVATAR_WIDTH: AVATAR_WIDTH,
    AVATAR_HEIGHT: AVATAR_HEIGHT,
    CITY_COORDS: CITY_COORDS,
    CITY_ALIASES: CITY_ALIASES,
    ASSISTANT_CSS: ASSISTANT_CSS,
    moveAvatar: moveAvatar,
    placeDialog: placeDialog,
    renderAnswer: renderAnswer,
    renderPlainMessage: renderPlainMessage,
    sendQuestion: sendQuestion,
    checkHealth: checkHealth,
    offlineAnswer: offlineAnswer,
    createAssistantSession: createAssistantSession,
    createAssistant: createAssistant,
    mountAssistant: mountAssistant,
    initAssistant: initAssistant,
    trimHistory: trimHistory,
    historyRounds: historyRounds,
    resolvePersonTarget: resolvePersonTarget,
    resolveCityTarget: resolveCityTarget,
    resolveArtworkTarget: resolveArtworkTarget,
    resolveLocationTarget: resolveLocationTarget,
    resolveMentionTarget: resolveMentionTarget,
    canonicalType: canonicalType,
    onMention: onMention,
    navigatePerson: navigatePerson,
    navigateCity: navigateCity,
    navigateArtwork: navigateArtwork,
    navigateLocation: navigateLocation,
    continueMap: continueMap,
    continueFromCity: continueMap,
    exitCity: continueMap,
    escapeHtml: escapeHtml
  };

  if (typeof document !== "undefined") {
    var autoMount = function () {
      try {
        if (!document.getElementById("assistant")) return;
        var existing = document.getElementById("assistant").__assistantController;
        if (!existing) createAssistant({ document: document, window: window });
      } catch (error) {}
    };
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", autoMount);
    } else {
      autoMount();
    }
  }

  return api;
});
