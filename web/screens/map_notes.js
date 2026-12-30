(function (global) {
  "use strict";

  const STEP_PX = 76;
  const MAX_NOTES = 5;
  const PRIORITY = Object.freeze(["地", "友", "作", "世"]);
  const PRIORITY_RANK = Object.freeze({ "地": 0, "友": 1, "作": 2, "世": 3 });
  const LEADER_STROKE = 0.8;
  const LEADER_DOT_RADIUS = 1.7;
  const LEADER_INK = "#3A2E22";
  const SCREEN_LINES_Z = 29;
  const SVG_NS = "http://www.w3.org/2000/svg";

  const CANONICAL_CITIES = Object.freeze([
    "金华", "歙县", "黄山", "杭州", "绍兴", "宁波", "嘉兴", "苏州", "上海",
    "无锡", "南京", "扬州", "镇江", "芜湖", "安庆", "武汉", "长沙", "福州",
    "武夷山", "桂林", "广州", "香港", "北京", "天津", "济南", "泰山",
    "成都", "重庆", "峨眉山"
  ]);

  const CITY_ALIASES = Object.freeze({
    "上海": ["沪"],
    "北京": ["北平"],
    "南京": ["栖霞山", "金陵"],
    "广州": ["广东", "穗"],
    "杭州": ["杭", "西湖"],
    "歙县": ["徽州", "潭渡"],
    "武汉": ["武昌", "汉口"],
    "泰山": ["泰安"],
    "福州": ["福建"],
    "苏州": ["苏"]
  });

  const ACTION_RE = /迁居|迁徙|移居|定居|居住|寓居|寄居|暂居|居|游历|游|赴|至|到|返回|返|抵|往|经过|过|入|出|登|泛舟|写生|讲学|讲演|展览|观展|作画|赠画|题画|题跋|通信|往还|会晤|来访|拜访|寻访|勘书|纪游|觅画|购画/;

  const PLACE_THEMES = Object.freeze([
    ["迁居", "迁居"], ["迁徙", "迁居"], ["移居", "迁居"],
    ["写生", "写生"], ["泛舟", "泛舟"], ["登山", "登山"],
    ["题画", "题画"], ["题跋", "题画"], ["纪游", "纪游"],
    ["勘书", "勘书"], ["讲学", "讲学"], ["讲演", "讲学"],
    ["展览", "观展"], ["观展", "观展"], ["觅画", "觅画"],
    ["画学", "画学"]
  ]);

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function assertionError(message, actual, expected) {
    if (typeof require === "function") {
      try {
        const nodeAssert = require("node:assert");
        return new nodeAssert.AssertionError({ message, actual, expected });
      } catch (error) {
        if (error && error.name === "AssertionError") return error;
      }
    }
    const error = new Error(message);
    error.name = "AssertionError";
    error.code = "ERR_ASSERTION";
    return error;
  }

  function invariant(condition, message, actual, expected) {
    if (!condition) throw assertionError(message, actual, expected);
  }

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function cleanText(value) {
    return String(value == null ? "" : value)
      .replace(/para_\d+:\d+:\d+/g, "")
      .replace(/\s+/g, " ")
      .trim();
  }

  function truncateText(value, limit) {
    const text = cleanText(value);
    const max = limit == null ? 96 : limit;
    if (text.length <= max) return text;
    return text.slice(0, Math.max(1, max - 1)).replace(/[，,、；;：:\s]+$/g, "") + "…";
  }

  function displayPlace(name) {
    const text = cleanText(name);
    return text === "北京" ? "北平" : text;
  }

  function canonicalPlace(name, lifeJourney) {
    const raw = cleanText(name);
    if (!raw) return "";
    if (CANONICAL_CITIES.indexOf(raw) >= 0) return raw;
    const aliases = Object.assign({}, CITY_ALIASES);
    const source = isObject(lifeJourney) && isObject(lifeJourney.cities)
      ? lifeJourney.cities : null;
    if (source) {
      Object.keys(source).forEach(nameKey => {
        const city = source[nameKey];
        if (CANONICAL_CITIES.indexOf(nameKey) < 0) return;
        const list = Array.isArray(city && city.aliases) ? city.aliases : [];
        list.forEach(alias => {
          if (typeof alias === "string" && alias.length >= 2 && !aliases[alias]) {
            aliases[alias] = nameKey;
          }
        });
      });
    }
    if (aliases[raw]) return aliases[raw];
    if (raw === "北平") return "北京";
    return "";
  }

  function buildAliasPairs(lifeJourney) {
    const pairs = [];
    CANONICAL_CITIES.forEach(city => {
      pairs.push([city, city]);
      const aliases = CITY_ALIASES[city] || [];
      aliases.forEach(alias => pairs.push([alias, city]));
    });
    if (isObject(lifeJourney) && isObject(lifeJourney.cities)) {
      Object.keys(lifeJourney.cities).forEach(cityName => {
        if (CANONICAL_CITIES.indexOf(cityName) < 0) return;
        const aliases = lifeJourney.cities[cityName].aliases;
        if (!Array.isArray(aliases)) return;
        aliases.forEach(alias => {
          if (typeof alias === "string" && alias.length >= 2) pairs.push([alias, cityName]);
        });
      });
    }
    const seen = new Set();
    return pairs.filter(pair => {
      const key = pair[0] + "\u0000" + pair[1];
      if (seen.has(key)) return false;
      seen.add(key);
      return pair[0] && pair[0].length >= 2;
    }).sort((a, b) => b[0].length - a[0].length || (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
  }

  function townsInText(text, lifeJourney) {
    const source = String(text == null ? "" : text);
    const pairs = buildAliasPairs(lifeJourney);
    const hits = [];
    pairs.forEach(pair => {
      const position = source.indexOf(pair[0]);
      if (position < 0) return;
      hits.push({ position: position, length: pair[0].length, city: pair[1] });
    });
    hits.sort((left, right) => {
      if (left.position !== right.position) return left.position - right.position;
      return right.length - left.length;
    });
    const found = [];
    hits.forEach(hit => {
      if (found.indexOf(hit.city) < 0) found.push(hit.city);
    });
    return found;
  }

  function hasActionVerb(text) {
    return ACTION_RE.test(String(text == null ? "" : text));
  }

  function isValidPlaceNoteSentence(sentence, lifeJourney) {
    const text = cleanText(sentence);
    if (text.length < 4) return false;
    if (/存考|未详|待考|假名|按：/.test(text)) return false;
    return hasActionVerb(text) && townsInText(text, lifeJourney).length > 0;
  }

  function splitSentences(text) {
    const cleaned = cleanText(text);
    if (!cleaned) return [];
    const withoutTitles = cleaned.replace(/《[^》]{0,40}》[：:]?/g, "");
    return withoutTitles
      .split(/[。！？；\n]/)
      .map(part => part.replace(/^[\s　“”"'：:，,、（）()—…]+/g, "")
        .replace(/[\s　“”"'：:，,、（）()—…]+$/g, ""))
      .filter(part => part.length >= 8 && part.length <= 100)
      .filter(part => !/存考|按：|同批|条事件/.test(part));
  }

  function normalizeSources(input, options) {
    const explicit = isObject(input) ? input : {};
    const opts = isObject(options) ? options : {};
    const merged = isObject(opts.sources) ? Object.assign({}, opts.sources, explicit) : explicit;
    const rawEvents = merged.events || (merged.rawEvents && merged.rawEvents.outputs
      ? merged.rawEvents.outputs.events : null);
    const rawInteractions = merged.interactions
      || (merged.rawInteractions && merged.rawInteractions.outputs
        ? merged.rawInteractions.outputs.interactions : null);
    const rawArtworks = merged.artworks
      || (merged.rawArtworks && merged.rawArtworks.outputs
        ? merged.rawArtworks.outputs.artworks : null);
    return {
      lifeJourney: merged.lifeJourney || merged.LJ || merged.LIFE_JOURNEY
        || opts.lifeJourney || opts.LJ || opts.LIFE_JOURNEY
        || (global && global.LIFE_JOURNEY) || null,
      river: merged.river || merged.RV || merged.HBH_RIVER
        || opts.river || opts.RV || opts.HBH_RIVER
        || (global && global.HBH_RIVER) || null,
      brush: merged.brush || merged.BR || merged.HBH_BRUSH
        || opts.brush || opts.BR || opts.HBH_BRUSH
        || (global && global.HBH_BRUSH) || null,
      overview: merged.overview || merged.OV || merged.HBH_OVERVIEW
        || opts.overview || opts.OV || opts.HBH_OVERVIEW
        || (global && global.HBH_OVERVIEW) || null,
      events: Array.isArray(rawEvents) ? rawEvents
        : (Array.isArray(merged.events) ? merged.events : []),
      interactions: Array.isArray(rawInteractions) ? rawInteractions
        : (Array.isArray(merged.interactions) ? merged.interactions : []),
      artworks: Array.isArray(rawArtworks) ? rawArtworks
        : (Array.isArray(merged.artworks) ? merged.artworks : [])
    };
  }

  function resolveResidence(year, lifeJourney) {
    const y = Number(year);
    const lj = isObject(lifeJourney) ? lifeJourney : {};
    const years = Array.isArray(lj.years) ? lj.years : [];
    const periods = Array.isArray(lj.periods) ? lj.periods : [];
    const moves = Array.isArray(lj.moves) ? lj.moves.slice().sort((a, b) => {
      return (Number(a.year) || 0) - (Number(b.year) || 0);
    }) : [];

    const exact = years.find(row => Number(row.year) === y && row.place);
    const periodPlaces = periods.filter(row => {
      const start = Number(row.start_year);
      return Number.isFinite(start) && start <= y && row.period !== "歙县/金华";
    }).sort((a, b) => (Number(a.start_year) || 0) - (Number(b.start_year) || 0));
    if (periodPlaces.length) {
      const latest = periodPlaces[periodPlaces.length - 1];
      const mapped = latest.period === "北平" ? "北京"
        : (latest.period === "上海" ? "上海"
          : (latest.period === "杭州" ? "杭州" : latest.period));
      const canonical = canonicalPlace(mapped, lj);
      if (canonical) return canonical;
    }
    if (exact && canonicalPlace(exact.place, lj)) {
      return canonicalPlace(exact.place, lj);
    }
    if (y >= 1948) return "杭州";
    if (y >= 1937) return "北京";
    if (y >= 1907) return "上海";
    let place = "金华";
    moves.forEach(move => {
      if (Number(move.year) <= y && move.to) place = move.to;
    });
    return canonicalPlace(place, lj) || "金华";
  }

  function noteTheme(city, tag, body, topic) {
    if (tag === "友") return "交游";
    if (tag === "作") {
      const cleaned = cleanText(topic);
      if (cleaned && cleaned !== "其他") return cleaned.slice(0, 8);
      return "作画";
    }
    if (tag === "世") return "时事";
    const text = String(body == null ? "" : body);
    for (let index = 0; index < PLACE_THEMES.length; index += 1) {
      const pair = PLACE_THEMES[index];
      if (text.indexOf(pair[0]) >= 0) return pair[1];
    }
    return "";
  }

  function shortTitle(city, tag, body, topic) {
    const name = displayPlace(canonicalPlace(city, null) || city || "");
    const theme = noteTheme(city, tag, body, topic);
    if (!theme) return name || (tag === "世" ? "时事" : tag);
    return (name ? name + "｜" : "") + theme;
  }

  function makeNote(fields) {
    const tag = fields.tag;
    const city = fields.city || "";
    const body = truncateText(fields.body || fields.raw || "", fields.limit || 100);
    const raw = cleanText(fields.raw || fields.body || body);
    const year = Number(fields.year);
    return {
      tag: tag,
      city: city,
      year: year,
      title: fields.title || shortTitle(city, tag, body, fields.topic),
      body: body,
      raw: raw || body,
      source: fields.source || "data"
    };
  }

  function collectPlaceCandidates(year, sources) {
    const lj = sources.lifeJourney;
    const out = [];
    const seen = new Set();
    const add = note => {
      if (!note || !note.city || !CANONICAL_CITIES.includes(note.city)) return;
      const key = note.tag + "\u0000" + note.city + "\u0000" + note.body;
      if (seen.has(key)) return;
      seen.add(key);
      out.push(note);
    };

    if (sources.events.length) {
      sources.events.forEach(event => {
        if (Number(event.year) !== year) return;
        splitSentences(event.text || event.raw || event.body || "").forEach(sentence => {
          if (!isValidPlaceNoteSentence(sentence, lj)) return;
          townsInText(sentence, lj).slice(0, 2).forEach(city => {
            add(makeNote({
              tag: "地",
              city: city,
              year: year,
              body: sentence,
              raw: sentence,
              source: "event"
            }));
          });
        });
      });
    }

    if (isObject(lj)) {
      const travels = Array.isArray(lj.travels) ? lj.travels : [];
      travels.forEach(travel => {
        if (Number(travel.year) !== year) return;
        const city = canonicalPlace(travel.place, lj);
        if (!city) return;
        const rawDate = cleanText(travel.date_raw);
        const prefix = rawDate ? rawDate : "";
        const body = `${year} 年${prefix ? prefix : ""}游${displayPlace(city)}。`;
        add(makeNote({
          tag: "地",
          city: city,
          year: year,
          body: body,
          raw: body,
          source: "travel"
        }));
      });

      const moves = Array.isArray(lj.moves) ? lj.moves : [];
      moves.forEach(move => {
        if (Number(move.year) !== year) return;
        const from = canonicalPlace(move.from, lj);
        const to = canonicalPlace(move.to, lj);
        if (!from || !to) return;
        const body = `${year} 年自${displayPlace(from)}迁居${displayPlace(to)}。`;
        add(makeNote({
          tag: "地",
          city: to,
          year: year,
          body: body,
          raw: body,
          source: "move"
        }));
      });

      const residences = Array.isArray(lj.residences) ? lj.residences : [];
      residences.forEach(residence => {
        if (Number(residence.year) !== year) return;
        const city = canonicalPlace(residence.place, lj);
        if (!city) return;
        const date = cleanText(residence.date);
        const body = `${date || year} 年居${displayPlace(city)}。`;
        add(makeNote({
          tag: "地",
          city: city,
          year: year,
          body: body,
          raw: body,
          source: "residence"
        }));
      });
    }

    if (!out.length && isObject(lj)) {
      const home = resolveResidence(year, lj);
      if (home && CANONICAL_CITIES.includes(home)) {
        const body = `${year} 年居于${displayPlace(home)}。`;
        add(makeNote({
          tag: "地",
          city: home,
          year: year,
          body: body,
          raw: body,
          source: "residence-year"
        }));
      }
    }
    return out;
  }

  function collectFriendCandidates(year, sources) {
    const lj = sources.lifeJourney;
    const home = resolveResidence(year, lj);
    const out = [];
    const seen = new Set();

    if (sources.interactions.length) {
      sources.interactions.forEach(interaction => {
        if (Number(interaction.year) !== year) return;
        const name = cleanText(interaction.standard_name || interaction.person_id || "");
        if (!name) return;
        const keyName = year + "\u0000" + name;
        if (seen.has(keyName)) return;
        seen.add(keyName);
        const parts = splitSentences(interaction.context || interaction.text || "");
        let body = parts.find(sentence => sentence.indexOf(name) >= 0) || parts[0] || "";
        if (!body) body = `${year} 年与${name}往还。`;
        const cities = townsInText(body, lj);
        const city = cities.length ? cities[0] : (home || "金华");
        out.push(makeNote({
          tag: "友",
          city: city,
          year: year,
          body: truncateText(body, 100),
          raw: interaction.context || interaction.text || body,
          source: "interaction"
        }));
      });
    }

    if (out.length) return out;

    const persons = isObject(sources.river) && Array.isArray(sources.river.persons)
      ? sources.river.persons : [];
    const active = persons.map(person => {
      const count = Number(person && person.byYear && person.byYear[String(year)]);
      return { person, count: Number.isFinite(count) ? count : 0 };
    }).filter(item => item.count > 0).sort((a, b) => {
      if (b.count !== a.count) return b.count - a.count;
      const left = cleanText(a.person && a.person.person_id);
      const right = cleanText(b.person && b.person.person_id);
      return left < right ? -1 : left > right ? 1 : 0;
    });
    const cap = Math.min(active.length, 5);
    for (let index = 0; index < cap; index += 1) {
      const item = active[index];
      const person = item.person;
      const name = cleanText(person.standard_name || person.person_id || "");
      if (!name) continue;
      const body = `${year} 年与${name}往还${item.count}次。`;
      out.push(makeNote({
        tag: "友",
        city: home || "金华",
        year: year,
        body: body,
        raw: body,
        topic: person.primary_circle,
        source: "river"
      }));
    }
    return out;
  }

  function collectCreationCandidates(year, sources) {
    const lj = sources.lifeJourney;
    const home = resolveResidence(year, lj);
    const out = [];
    const seen = new Set();

    if (sources.artworks.length) {
      sources.artworks.forEach(work => {
        if (Number(work.year) !== year) return;
        const title = cleanText(work.title || "");
        if (!title) return;
        const key = year + "\u0000" + title;
        if (seen.has(key)) return;
        seen.add(key);
        const placeIds = Array.isArray(work.place_ids) ? work.place_ids : [];
        const rawPlace = placeIds.length ? String(placeIds[0]).split(":").pop() : "";
        const city = canonicalPlace(rawPlace, lj) || home || "金华";
        const body = `${year} 年作《${title}》（${cleanText(work.genre) || "书画"}）。`;
        out.push(makeNote({
          tag: "作",
          city: city,
          year: year,
          body: body,
          raw: body,
          topic: work.genre,
          source: "artwork"
        }));
      });
    }

    if (out.length) return out;

    const quotes = isObject(sources.brush) && Array.isArray(sources.brush.quotes)
      ? sources.brush.quotes : [];
    quotes.forEach(quote => {
      if (Number(quote.year) !== year) return;
      const line = truncateText(quote.lineText || quote.quote || "", 96);
      if (!line) return;
      const key = year + "\u0000" + line;
      if (seen.has(key)) return;
      seen.add(key);
      const city = home || "金华";
      out.push(makeNote({
        tag: "作",
        city: city,
        year: year,
        body: line,
        raw: cleanText(quote.lineText || quote.quote || line),
        topic: cleanText(quote.topic) || "作画",
        source: "brush"
      }));
    });
    return out;
  }

  function collectWorldCandidates(year, sources) {
    const lj = sources.lifeJourney;
    const home = resolveResidence(year, lj);
    const out = [];
    const explicit = isObject(sources.overview) && isObject(sources.overview.worldNotes)
      ? sources.overview.worldNotes[String(year)] : null;
    if (Array.isArray(explicit)) {
      explicit.forEach(item => {
        const body = truncateText(item.body || item.raw || item.title || "", 96);
        if (!body) return;
        out.push(makeNote({
          tag: "世",
          city: canonicalPlace(item.city, lj) || home || "金华",
          year: year,
          body: body,
          raw: cleanText(item.raw || item.body || body),
          title: cleanText(item.title) || undefined,
          source: "world"
        }));
      });
      if (out.length) return out;
    }
    const timeline = isObject(sources.overview) && Array.isArray(sources.overview.timeline)
      ? sources.overview.timeline : [];
    const row = timeline.find(item => Number(item.year) === year);
    if (row && Number(row.events) > 0) {
      const body = `${year} 年谱载 ${Number(row.events)} 条记事。`;
      out.push(makeNote({
        tag: "世",
        city: home || "金华",
        year: year,
        body: body,
        raw: body,
        source: "overview"
      }));
    }
    return out;
  }

  function orderNotes(notes) {
    return notes.map((note, index) => ({ note, index })).sort((left, right) => {
      const rankLeft = PRIORITY_RANK[left.note.tag] == null ? 99 : PRIORITY_RANK[left.note.tag];
      const rankRight = PRIORITY_RANK[right.note.tag] == null ? 99 : PRIORITY_RANK[right.note.tag];
      if (rankLeft !== rankRight) return rankLeft - rankRight;
      return left.index - right.index;
    }).map(item => item.note);
  }

  function dedupeNotes(notes) {
    const seen = new Set();
    return notes.filter(note => {
      if (!note || PRIORITY_RANK[note.tag] == null) return false;
      const key = note.tag + "\u0000" + cleanText(note.city) + "\u0000" + cleanText(note.body);
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  }

  function buildNotes(year, input, options) {
    const y = Number(year);
    invariant(Number.isInteger(y) && y >= 1865 && y <= 1955, "year must be an integer in 1865..1955");
    const sources = normalizeSources(input, options);
    const place = collectPlaceCandidates(y, sources);
    const friend = collectFriendCandidates(y, sources);
    const creation = collectCreationCandidates(y, sources);
    const world = collectWorldCandidates(y, sources);
    const merged = dedupeNotes(orderNotes(place.concat(friend, creation, world)));
    const selected = merged.slice(0, MAX_NOTES).map((note, index) => Object.assign({}, note, {
      index: index,
      step: STEP_PX,
      y: index * STEP_PX
    }));
    return selected;
  }

  function prioritySort(inputNotes) {
    const notes = Array.isArray(inputNotes) ? inputNotes : [];
    return orderNotes(dedupeNotes(notes.map(note => {
      if (!isObject(note)) return note;
      return Object.assign({}, note, {
        tag: note.tag == null ? "" : String(note.tag),
        title: note.title == null ? "" : String(note.title),
        body: note.body == null ? (note.raw == null ? "" : String(note.raw)) : String(note.body),
        raw: note.raw == null ? String(note.body == null ? "" : note.body) : String(note.raw),
        city: note.city == null ? "" : String(note.city),
        year: Number(note.year)
      });
    })));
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

  function resolveDocument(options) {
    const opts = isObject(options) ? options : {};
    return opts.document || opts.doc || (global && global.document) || null;
  }

  function resolveRuntime(options) {
    const opts = isObject(options) ? options : {};
    const state = opts.state || opts.mapState || (global && global.state) || null;
    const map = opts.map || opts.MAP || (global && global.MAP) || null;
    return { state, map };
  }

  function getById(doc, id) {
    if (!doc) return null;
    if (typeof doc.getElementById === "function") {
      const found = doc.getElementById(id);
      if (found) return found;
    }
    if (typeof doc.querySelector === "function") return doc.querySelector("#" + id);
    return null;
  }

  function getNotesBox(doc, options) {
    const opts = isObject(options) ? options : {};
    return opts.notesBox || opts.notesContainer || opts.box
      || getById(doc, "map-notes");
  }

  function getLeaderSvg(doc, options) {
    const opts = isObject(options) ? options : {};
    return opts.leaderSvg || opts.svg || opts.screenLines
      || getById(doc, "screenLines");
  }

  function setData(element, name, value) {
    if (!element) return;
    if (element.dataset && typeof element.dataset === "object") {
      element.dataset[name] = String(value);
    } else if (typeof element.setAttribute === "function") {
      element.setAttribute("data-" + name, String(value));
    }
  }

  function getData(element, name) {
    if (!element) return "";
    if (element.dataset && element.dataset[name] !== undefined) {
      return String(element.dataset[name]);
    }
    if (typeof element.getAttribute === "function") {
      const value = element.getAttribute("data-" + name);
      return value == null ? "" : String(value);
    }
    return "";
  }

  function clearElement(element) {
    if (!element) return;
    if (typeof element.replaceChildren === "function") {
      element.replaceChildren();
      return;
    }
    if ("innerHTML" in element) {
      element.innerHTML = "";
      if (Array.isArray(element.children)) element.children.length = 0;
      return;
    }
    if (Array.isArray(element.children)) {
      element.children.length = 0;
    }
  }

  function childCount(element) {
    if (!element) return 0;
    if (element.children && typeof element.children.length === "number") {
      return element.children.length;
    }
    if (typeof element.childElementCount === "number") return element.childElementCount;
    return 0;
  }

  function stencilToString(meta) {
    const lines = [];
    lines.push("tag=" + meta.tag);
    lines.push("city=" + meta.city);
    lines.push("year=" + meta.year);
    lines.push("title=" + meta.title);
    lines.push("body=" + meta.body);
    lines.push("step=" + meta.step);
    lines.push("visible=" + meta.visible);
    return lines.join("\n");
  }

  function openDetail(note, options) {
    const opts = isObject(options) ? options : {};
    if (typeof opts.onOpen === "function") opts.onOpen(note);
    const doc = resolveDocument(opts);
    if (!doc) return null;
    const title = getById(doc, "detail-title");
    const body = getById(doc, "detail-body");
    const detail = getById(doc, "map-detail") || getById(doc, "detail");
    if (title) title.textContent = note.title || "原文详阅";
    if (body) {
      const tag = note.tag || "地";
      const year = note.year == null ? "" : String(note.year);
      const raw = note.raw || note.body || "";
      body.innerHTML = `<p class="detail-meta">${esc(tag)} · ${esc(year)}</p>`
        + `<p class="detail-raw">${esc(raw)}</p>`
        + `<p class="detail-source">来源：年谱原段与核验事件。</p>`;
    }
    if (detail && detail.classList && typeof detail.classList.add === "function") {
      detail.classList.add("open");
    }
    return detail;
  }

  function resolveCallArgs(yearOrNotes, visibleCount, highlightPlace, options) {
    let input = yearOrNotes;
    let count = visibleCount;
    let highlight = highlightPlace;
    let opts = isObject(options) ? options : {};
    if (isObject(input) && !Array.isArray(input)) {
      opts = Object.assign({}, input, opts);
      if (input.notes || input.items) {
        input = input.notes || input.items;
      } else {
        if (input.year != null) input = input.year;
        else if (input.notesByYear) input = null;
      }
    }
    if (isObject(count)) {
      opts = Object.assign({}, opts, count);
      count = opts.visibleCount != null ? opts.visibleCount : opts.visible;
    }
    if (isObject(highlight)) {
      opts = Object.assign({}, opts, highlight);
      highlight = opts.highlightPlace != null ? opts.highlightPlace : opts.place;
    }
    if (count == null && opts.visibleCount != null) count = opts.visibleCount;
    if (count == null && opts.visible != null) count = opts.visible;
    if (highlight == null && opts.highlightPlace != null) highlight = opts.highlightPlace;
    return { input, count, highlight, opts };
  }

  function isCityMode(opts, runtime) {
    if (opts.cityMode != null) return !!opts.cityMode;
    if (opts.selectedCity) return true;
    const state = runtime && runtime.state;
    if (state && isObject(state.map) && state.map.city) return true;
    const map = runtime && runtime.map;
    if (map && map.city) return true;
    return false;
  }

  function resolveShownNotes(input, opts, runtime) {
    let year = opts.year != null ? Number(opts.year) : null;
    let sourceNotes = [];
    if (Array.isArray(input)) {
      sourceNotes = input;
    } else if (typeof input === "number" || (typeof input === "string" && /^\d+$/.test(input))) {
      year = Number(input);
      const notesByYear = opts.notesByYear
        || (runtime.map && runtime.map.notesByYear)
        || (runtime.state && runtime.state.map && runtime.state.map.notesByYear)
        || null;
      if (notesByYear && Array.isArray(notesByYear[String(year)])) {
        sourceNotes = notesByYear[String(year)];
      } else if (notesByYear && Array.isArray(notesByYear[year])) {
        sourceNotes = notesByYear[year];
      } else {
        sourceNotes = buildNotes(year, opts.sources || opts.data || opts, opts);
      }
    } else if (input == null && opts.notes) {
      sourceNotes = opts.notes;
    }
    const ranked = prioritySort(sourceNotes).slice(0, MAX_NOTES);
    return { year, notes: ranked };
  }

  function appendNoteElement(doc, box, note, index, options) {
    const opts = isObject(options) ? options : {};
    const element = doc.createElement("div");
    element.className = "note";
    if (element.dataset) {
      element.dataset.tag = note.tag;
      element.dataset.city = note.city || "";
      element.dataset.year = note.year == null ? "" : String(note.year);
      element.dataset.index = String(index);
    } else if (typeof element.setAttribute === "function") {
      element.setAttribute("data-tag", note.tag);
      element.setAttribute("data-city", note.city || "");
      element.setAttribute("data-year", note.year == null ? "" : String(note.year));
      element.setAttribute("data-index", String(index));
    }
    if (element.style && typeof element.style === "object") {
      element.style.height = STEP_PX + "px";
      element.style.minHeight = STEP_PX + "px";
      element.style.maxHeight = STEP_PX + "px";
      element.style.setProperty("--note-step", STEP_PX + "px");
    }
    const tag = doc.createElement("div");
    tag.className = "tag";
    tag.textContent = note.tag;
    if (tag.style && typeof tag.style === "object") {
      tag.style.width = "28px";
      tag.style.height = "28px";
    }
    const body = doc.createElement("div");
    body.className = "note-body";
    const title = doc.createElement("b");
    title.textContent = note.title;
    const copy = doc.createElement("span");
    copy.textContent = note.body;
    body.appendChild(title);
    body.appendChild(copy);
    element.appendChild(tag);
    element.appendChild(body);
    element._mapNote = note;
    if (typeof element.addEventListener === "function") {
      element.addEventListener("click", function () {
        openDetail(note, opts);
      });
    }
    if (box && typeof box.appendChild === "function") box.appendChild(element);
    return element;
  }

  function renderNotes(yearOrNotes, visibleCount, highlightPlace, options) {
    const parsed = resolveCallArgs(yearOrNotes, visibleCount, highlightPlace, options);
    const opts = parsed.opts;
    const doc = resolveDocument(opts);
    const runtime = resolveRuntime(opts);
    const box = getNotesBox(doc, opts);
    const shownYear = parsed.input;
    const resolved = resolveShownNotes(parsed.input, opts, runtime);
    let notes = resolved.notes;
    const limit = Math.min(MAX_NOTES, notes.length);
    let visible = parsed.count == null ? limit : Number(parsed.count);
    if (!Number.isFinite(visible)) visible = limit;
    visible = Math.max(0, Math.min(limit, Math.floor(visible)));
    const cityMode = isCityMode(opts, runtime);
    const shown = cityMode ? [] : notes.slice(0, visible);
    const stepRows = shown.map((note, index) => ({
      index: index,
      tag: note.tag,
      city: note.city,
      year: note.year,
      y: index * STEP_PX,
      height: STEP_PX
    }));

    const result = shown.slice();
    defineHidden(result, "notes", shown);
    defineHidden(result, "allNotes", notes);
    defineHidden(result, "visible", visible);
    defineHidden(result, "year", resolved.year);
    defineHidden(result, "step", STEP_PX);
    defineHidden(result, "height", STEP_PX);
    defineHidden(result, "layout", stepRows);
    defineHidden(result, "cityMode", cityMode);
    defineHidden(result, "highlightPlace", parsed.highlight || null);
    defineHidden(result, "skipped", cityMode || !shown.length);

    if (runtime.map) {
      runtime.map.currentNotes = shown;
      if (runtime.map.notesByYear && resolved.year != null && Array.isArray(runtime.map.notesByYear[resolved.year])) {
        runtime.map.notesByYear[resolved.year] = notes;
      }
    }
    if (runtime.state && runtime.state.map) runtime.state.map.currentNotes = shown;

    const key = [
      String(resolved.year == null ? "notes" : resolved.year),
      String(parsed.highlight || ""),
      cityMode ? "city" : "year",
      JSON.stringify(shown.map(note => [note.tag, note.city, note.title, note.body]))
    ].join("|");

    let rendered = false;
    if (box) {
      if (box.style && typeof box.style.setProperty === "function") {
        box.style.setProperty("--note-step", STEP_PX + "px");
      }
      const unchanged = getData(box, "key") === key
        && childCount(box) === shown.length
        && !cityMode;
      if (!unchanged) {
        clearElement(box);
        if (typeof doc !== "undefined" && doc && typeof doc.createElement === "function") {
          shown.forEach((note, index) => appendNoteElement(doc, box, note, index, opts));
        }
        setData(box, "key", key);
        rendered = true;
      }
    }
    defineHidden(result, "key", key);
    defineHidden(result, "rendered", rendered);

    const leaders = drawLeaders(shown, Object.assign({}, opts, {
      document: doc || opts.document,
      notesBox: box || opts.notesBox,
      year: resolved.year != null ? resolved.year : opts.year,
      cityMode: cityMode,
      notes: shown
    }));
    defineHidden(result, "leaders", leaders);
    return result;
  }

  function parseTaggedDigits(value) {
    return String(value == null ? "" : value).replace(/[^0-9.-]/g, "");
  }

  function fmt(value) {
    const number = Number(value);
    if (!Number.isFinite(number)) return "0";
    const rounded = Math.round(number * 10000) / 10000;
    return String(Object.is(rounded, -0) ? 0 : rounded);
  }

  function validRect(rect) {
    return rect && Number.isFinite(Number(rect.left)) && Number.isFinite(Number(rect.top))
      && Number.isFinite(Number(rect.width)) && Number.isFinite(Number(rect.height));
  }

  function elementRect(element) {
    if (!element) return null;
    if (typeof element.getBoundingClientRect === "function") {
      const rect = element.getBoundingClientRect();
      if (validRect(rect)) return {
        left: Number(rect.left),
        top: Number(rect.top),
        width: Number(rect.width),
        height: Number(rect.height)
      };
    }
    if (isObject(element.rect) && validRect(element.rect)) return element.rect;
    return null;
  }

  function targetFromElement(element) {
    if (!element) return null;
    let tag = element.tag || null;
    if (!tag && typeof element.querySelector === "function") {
      tag = element.querySelector(".tag");
    }
    const tagRect = elementRect(tag);
    if (tagRect) {
      return {
        x: tagRect.left + tagRect.width / 2,
        y: tagRect.top + tagRect.height / 2,
        source: "tag"
      };
    }
    const rect = elementRect(element);
    if (!rect) return null;
    return {
      x: rect.left + 14,
      y: rect.top + rect.height / 2,
      source: "note"
    };
  }

  function resolveTargets(doc, box, opts) {
    if (Array.isArray(opts.targets)) {
      return opts.targets.map(target => {
        if (isObject(target) && Number.isFinite(Number(target.x)) && Number.isFinite(Number(target.y))) {
          return { x: Number(target.x), y: Number(target.y), source: target.source || "explicit" };
        }
        return targetFromElement(target);
      });
    }
    if (Array.isArray(opts.labels)) {
      return opts.labels.map(target => {
        if (isObject(target) && Number.isFinite(Number(target.x)) && Number.isFinite(Number(target.y))) {
          return { x: Number(target.x), y: Number(target.y), source: target.source || "label" };
        }
        return targetFromElement(target);
      });
    }
    let elements = [];
    if (Array.isArray(opts.elements)) {
      elements = opts.elements;
    } else if (box && box.children && typeof box.children.length === "number") {
      elements = Array.prototype.slice.call(box.children).filter(element => {
        return element && (element.className === "note"
          || (element.classList && typeof element.classList.contains === "function"
            && element.classList.contains("note")));
      });
    } else if (doc && typeof doc.querySelectorAll === "function") {
      const found = doc.querySelectorAll("#map-notes .note");
      elements = found ? Array.prototype.slice.call(found) : [];
    }
    return elements.map(targetFromElement);
  }

  function resolveView(opts, runtime) {
    const optsView = opts.view || opts.camera || opts.transform || null;
    if (isObject(optsView)) {
      const scale = optsView.scale != null ? optsView.scale
        : (optsView.s != null ? optsView.s : optsView.zoom);
      const ox = optsView.ox != null ? optsView.ox
        : (optsView.x != null && optsView.scale != null ? optsView.x : (optsView.tx != null ? optsView.tx : 0));
      const oy = optsView.oy != null ? optsView.oy
        : (optsView.y != null && optsView.scale != null ? optsView.y : (optsView.ty != null ? optsView.ty : 0));
      if (scale != null || optsView.ox != null || optsView.oy != null) {
        return { scale: Number(scale == null ? 1 : scale), ox: Number(ox || 0), oy: Number(oy || 0) };
      }
    }
    if (opts.scale != null || opts.s != null || opts.ox != null || opts.oy != null) {
      return {
        scale: Number(opts.scale != null ? opts.scale : (opts.s != null ? opts.s : 1)),
        ox: Number(opts.ox || 0),
        oy: Number(opts.oy || 0)
      };
    }
    const state = runtime && runtime.state;
    const map = runtime && runtime.map;
    const source = state && isObject(state.map) ? state.map : (isObject(map) ? map : null);
    if (source) {
      const win = opts.window || (global && global.window) || null;
      const vw = opts.viewportWidth != null ? Number(opts.viewportWidth)
        : (win && Number(win.innerWidth) ? Number(win.innerWidth) : 1440);
      const vh = opts.viewportHeight != null ? Number(opts.viewportHeight)
        : (win && Number(win.innerHeight) ? Number(win.innerHeight) : 900);
      const base = Number(source.baseScale) || Math.max(vw / 2400, vh / 1400);
      const zoom = source.zoom != null ? Number(source.zoom) : (source.cam && source.cam.z != null ? Number(source.cam.z) : 1);
      const scale = Math.max((Number.isFinite(zoom) ? zoom : 1) * base, Math.max(vw / 2400, vh / 1400));
      return {
        scale: scale,
        ox: Number(source.ox || 0),
        oy: Number(source.oy || 0)
      };
    }
    return { scale: 1, ox: 0, oy: 0 };
  }

  function projectWorldPoint(point, view) {
    const scale = Number(view && view.scale);
    const ox = Number(view && view.ox);
    const oy = Number(view && view.oy);
    return {
      x: Number(point.x) * (Number.isFinite(scale) ? scale : 1) + (Number.isFinite(ox) ? ox : 0),
      y: Number(point.y) * (Number.isFinite(scale) ? scale : 1) + (Number.isFinite(oy) ? oy : 0)
    };
  }

  function cityWorldOrScreenPoint(city, opts, runtime, view) {
    const canonical = city;
    if (typeof opts.project === "function") {
      const projected = opts.project(canonical, view, opts);
      if (isObject(projected) && Number.isFinite(Number(projected.x)) && Number.isFinite(Number(projected.y))) {
        return { x: Number(projected.x), y: Number(projected.y) };
      }
    }
    if (typeof opts.projectPoint === "function") {
      const found = opts.projectPoint(canonical, opts, view);
      if (isObject(found) && Number.isFinite(Number(found.x)) && Number.isFinite(Number(found.y))) {
        return { x: Number(found.x), y: Number(found.y) };
      }
    }
    const screenMaps = [opts.screenPoints, opts.cityScreenPoints, opts.screenCities];
    for (let index = 0; index < screenMaps.length; index += 1) {
      const map = screenMaps[index];
      if (!isObject(map)) continue;
      const point = map[canonical] || (canonical === "北京" ? map["北平"] : null);
      if (isObject(point) && Number.isFinite(Number(point.x)) && Number.isFinite(Number(point.y))) {
        return { x: Number(point.x), y: Number(point.y) };
      }
      if (Array.isArray(point) && point.length >= 2
          && Number.isFinite(Number(point[0])) && Number.isFinite(Number(point[1]))) {
        return { x: Number(point[0]), y: Number(point[1]) };
      }
    }
    const projectedMaps = [opts.projected, opts.cityPoints, opts.projectedCities];
    for (let index = 0; index < projectedMaps.length; index += 1) {
      const map = projectedMaps[index];
      if (!isObject(map)) continue;
      const point = map[canonical] || (canonical === "北京" ? map["北平"] : null);
      if (isObject(point) && Number.isFinite(Number(point.x)) && Number.isFinite(Number(point.y))) {
        return projectWorldPoint(point, view);
      }
      if (Array.isArray(point) && point.length >= 2
          && Number.isFinite(Number(point[0])) && Number.isFinite(Number(point[1]))) {
        return projectWorldPoint({ x: Number(point[0]), y: Number(point[1]) }, view);
      }
    }
    if (isObject(opts.cityCoords)) {
      const point = opts.cityCoords[canonical] || (canonical === "北京" ? opts.cityCoords["北平"] : null);
      if (isObject(point) && Number.isFinite(Number(point.x)) && Number.isFinite(Number(point.y))) {
        return projectWorldPoint(point, view);
      }
    }
    const runtimeMap = runtime && runtime.map;
    if (runtimeMap && isObject(runtimeMap.projected)) {
      const point = runtimeMap.projected[canonical] || (canonical === "北京" ? runtimeMap.projected["北平"] : null);
      if (isObject(point) && Number.isFinite(Number(point.x)) && Number.isFinite(Number(point.y))) {
        return projectWorldPoint(point, view);
      }
      if (Array.isArray(point) && point.length >= 2) {
        return projectWorldPoint({ x: Number(point[0]), y: Number(point[1]) }, view);
      }
    }
    return null;
  }

  function resolveNoteSourceCity(note, homeCity, opts, runtime) {
    if (note.tag === "地") {
      const candidates = [note.city, note.destination, note.place, opts.destination];
      for (let index = 0; index < candidates.length; index += 1) {
        const canonical = canonicalPlace(candidates[index], opts.lifeJourney || (opts.sources && opts.sources.lifeJourney));
        if (canonical) return canonical;
      }
      return homeCity;
    }
    const explicit = [opts.residenceCity, opts.residence, note.residenceCity, note.home, note.settledCity];
    for (let index = 0; index < explicit.length; index += 1) {
      const canonical = canonicalPlace(explicit[index], opts.lifeJourney || (opts.sources && opts.sources.lifeJourney));
      if (canonical) return canonical;
    }
    return homeCity;
  }

  function makeLeader(note, index, target, point, sourceCity, tag) {
    const sx = Number(point.x);
    const sy = Number(point.y);
    const tx = Number(target.x);
    const ty = Number(target.y);
    const dx = tx - sx;
    const c1x = sx + dx * 0.42;
    const c1y = sy;
    const c2x = tx - Math.max(26, Math.abs(dx) * 0.30);
    const c2y = ty;
    const d = "M" + fmt(sx) + " " + fmt(sy)
      + " C" + fmt(c1x) + " " + fmt(c1y)
      + " " + fmt(c2x) + " " + fmt(c2y)
      + " " + fmt(tx) + " " + fmt(ty);
    return {
      index: index,
      tag: tag,
      city: sourceCity,
      noteCity: note.city || "",
      sx: sx,
      sy: sy,
      tx: tx,
      ty: ty,
      dx: dx,
      c1x: c1x,
      c1y: c1y,
      c2x: c2x,
      c2y: c2y,
      d: d,
      strokeWidth: LEADER_STROKE,
      dotRadius: LEADER_DOT_RADIUS,
      color: LEADER_INK,
      targetSource: target.source,
      point: point,
      target: target
    };
  }

  function createSvgElement(doc, svg, name) {
    if (typeof doc.createElementNS === "function") return doc.createElementNS(SVG_NS, name);
    if (typeof doc.createElement === "function") return doc.createElement(name);
    return null;
  }

  function appendLeaderToSvg(doc, svg, leader) {
    if (!svg) return;
    const path = createSvgElement(doc, svg, "path");
    if (path) {
      if (typeof path.setAttribute === "function") {
        path.setAttribute("class", "map-leader");
        path.setAttribute("d", leader.d);
        path.setAttribute("fill", "none");
        path.setAttribute("stroke", leader.color);
        path.setAttribute("stroke-width", String(leader.strokeWidth));
        path.setAttribute("opacity", "0.38");
        path.setAttribute("data-tag", leader.tag);
        path.setAttribute("data-city", leader.city);
        path.setAttribute("data-index", String(leader.index));
      }
      if (typeof svg.appendChild === "function") svg.appendChild(path);
      leader.pathElement = path;
    }
    const dot = createSvgElement(doc, svg, "circle");
    if (dot) {
      if (typeof dot.setAttribute === "function") {
        dot.setAttribute("class", "map-leader-dot");
        dot.setAttribute("cx", fmt(leader.sx));
        dot.setAttribute("cy", fmt(leader.sy));
        dot.setAttribute("r", String(leader.dotRadius));
        dot.setAttribute("fill", leader.color);
        dot.setAttribute("data-index", String(leader.index));
      }
      if (typeof svg.appendChild === "function") svg.appendChild(dot);
      leader.dotElement = dot;
    }
  }

  function drawLeaders(notes, arg2, arg3) {
    let inputNotes = notes;
    let opts = {};
    if (isObject(arg2)) {
      opts = Object.assign({}, arg2, isObject(arg3) ? arg3 : {});
      if (Array.isArray(arg2.notes)) inputNotes = arg2.notes;
    } else if (typeof arg2 === "number") {
      opts = Object.assign({ year: arg2 }, isObject(arg3) ? arg3 : {});
    } else if (isObject(arg3)) {
      opts = arg3;
    }
    const doc = resolveDocument(opts);
    const runtime = resolveRuntime(opts);
    const svg = getLeaderSvg(doc, opts);
    if (svg && svg.style && typeof svg.style === "object") {
      svg.style.zIndex = String(SCREEN_LINES_Z);
      if (typeof svg.style.setProperty === "function") {
        svg.style.setProperty("z-index", String(SCREEN_LINES_Z));
      }
    }
    clearElement(svg);

    const leaders = [];
    const cityMode = isCityMode(opts, runtime);
    if (cityMode) {
      defineHidden(leaders, "cityMode", true);
      defineHidden(leaders, "cleared", true);
      return leaders;
    }

    let list = [];
    if (Array.isArray(inputNotes)) {
      list = inputNotes;
    } else if (Array.isArray(opts.notes)) {
      list = opts.notes;
    } else if (runtime.map && Array.isArray(runtime.map.currentNotes)) {
      list = runtime.map.currentNotes;
    } else if (runtime.state && runtime.state.map && Array.isArray(runtime.state.map.currentNotes)) {
      list = runtime.state.map.currentNotes;
    }
    list = list.slice(0, MAX_NOTES);
    if (!list.length) {
      defineHidden(leaders, "cleared", true);
      return leaders;
    }

    const box = getNotesBox(doc, opts);
    const targets = resolveTargets(doc, box, opts);
    const view = resolveView(opts, runtime);
    const sources = normalizeSources(opts.sources || opts.data || opts, opts);
    const lifeJourney = opts.lifeJourney || sources.lifeJourney;
    const yearOption = opts.year != null ? Number(opts.year) : null;

    for (let index = 0; index < list.length; index += 1) {
      const note = list[index];
      if (!isObject(note)) continue;
      const target = targets[index];
      if (!target || !Number.isFinite(target.x) || !Number.isFinite(target.y)) continue;
      const year = yearOption != null ? yearOption
        : (Number.isFinite(Number(note.year)) ? Number(note.year) : null);
      const homeCity = canonicalPlace(opts.residenceCity || opts.residence, lifeJourney)
        || resolveResidence(year == null ? 1865 : year, lifeJourney);
      const sourceCity = resolveNoteSourceCity(note, homeCity, opts, runtime);
      let point = null;
      if (isObject(note.pt) && Number.isFinite(Number(note.pt.x)) && Number.isFinite(Number(note.pt.y))) {
        point = { x: Number(note.pt.x), y: Number(note.pt.y) };
      }
      if (!point) point = cityWorldOrScreenPoint(sourceCity, opts, runtime, view);
      if (!point && opts.fallbackPoint && Number.isFinite(Number(opts.fallbackPoint.x))
          && Number.isFinite(Number(opts.fallbackPoint.y))) {
        point = { x: Number(opts.fallbackPoint.x), y: Number(opts.fallbackPoint.y) };
      }
      if (!point) continue;
      const leader = makeLeader(note, index, target, point, sourceCity, note.tag);
      appendLeaderToSvg(doc, svg, leader);
      leaders.push(leader);
    }
    defineHidden(leaders, "targets", targets);
    defineHidden(leaders, "view", view);
    defineHidden(leaders, "cityMode", false);
    return leaders;
  }

  function validateNotes(notes, options) {
    const opts = isObject(options) ? options : {};
    const list = Array.isArray(notes) ? notes : [];
    invariant(Array.isArray(notes), "notes must be an array");
    invariant(list.length <= MAX_NOTES, "notes exceed max 5", list.length, MAX_NOTES);
    const cities = Array.isArray(opts.validCities) ? opts.validCities : CANONICAL_CITIES;
    let previousRank = -1;
    const seen = new Set();
    list.forEach((note, index) => {
      invariant(isObject(note), "note must be an object at index " + index);
      invariant(PRIORITY_RANK[note.tag] != null, "invalid note tag at index " + index, note.tag);
      const rank = PRIORITY_RANK[note.tag];
      invariant(rank >= previousRank, "notes must follow 地友作世 priority order", note.tag, previousRank);
      previousRank = rank;
      invariant(typeof note.title === "string" && note.title.trim().length > 0,
        "note title must be non-empty at index " + index);
      invariant(typeof note.body === "string" && note.body.trim().length > 0,
        "note body must be non-empty at index " + index);
      if (note.city) {
        invariant(cities.indexOf(note.city) >= 0, "unknown city in note at index " + index, note.city);
      }
      if (opts.year != null) {
        invariant(Number(note.year) === Number(opts.year), "note year mismatch at index " + index, note.year, opts.year);
      }
      if (note.y != null) {
        invariant(Number(note.y) === index * STEP_PX,
          "note y must follow 76px step", note.y, index * STEP_PX);
      }
      if (note.step != null) {
        invariant(Number(note.step) === STEP_PX,
          "note step must be 76px", note.step, STEP_PX);
      }
      invariant(!seen.has(note.body), "duplicate note body at index " + index);
      seen.add(note.body);
    });
    const layout = opts.layout || notes.layout;
    if (Array.isArray(layout)) {
      invariant(layout.length === list.length, "layout length must match notes", layout.length, list.length);
      layout.forEach((row, index) => {
        invariant(isObject(row), "layout row must be an object");
        invariant(Number(row.y) === index * STEP_PX,
          "note layout step must be 76px", row.y, index * STEP_PX);
        invariant(Number(row.height) === STEP_PX,
          "note height must be 76px", row.height, STEP_PX);
      });
    }
    if (notes && Array.isArray(notes.layout) && layout !== notes.layout) {
      invariant(notes.layout.length === list.length, "result layout length must match notes");
      notes.layout.forEach((row, index) => {
        invariant(Number(row.y) === index * STEP_PX,
          "result layout step must be 76px", row.y, index * STEP_PX);
        invariant(Number(row.height) === STEP_PX,
          "result height must be 76px", row.height, STEP_PX);
      });
    }
    return true;
  }

  function parseLeaderPath(d) {
    const match = String(d || "").trim().match(
      /^M(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+C(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)$/
    );
    if (!match) return null;
    return match.slice(1).map(Number);
  }

  function validateLeaders(leaders, options) {
    const opts = isObject(options) ? options : {};
    invariant(Array.isArray(leaders), "leaders must be an array");
    if (opts.expectedCount != null) {
      invariant(leaders.length === Number(opts.expectedCount),
        "leader count must equal visible notes", leaders.length, opts.expectedCount);
    }
    invariant(leaders.length <= MAX_NOTES, "leaders exceed max 5", leaders.length, MAX_NOTES);
    const targets = Array.isArray(opts.targets) ? opts.targets : null;
    leaders.forEach((leader, index) => {
      invariant(isObject(leader), "leader must be an object at index " + index);
      invariant(PRIORITY_RANK[leader.tag] != null, "leader tag invalid at index " + index, leader.tag);
      invariant(leader.strokeWidth === LEADER_STROKE,
        "leader stroke width must be 0.8", leader.strokeWidth, LEADER_STROKE);
      invariant(leader.dotRadius === LEADER_DOT_RADIUS,
        "leader dot radius must be 1.7", leader.dotRadius, LEADER_DOT_RADIUS);
      const parsed = parseLeaderPath(leader.d);
      invariant(parsed, "leader path must be a cubic Bezier M/C path", leader.d);
      const sx = parsed[0];
      const sy = parsed[1];
      const c1x = parsed[2];
      const c1y = parsed[3];
      const c2x = parsed[4];
      const c2y = parsed[5];
      const tx = parsed[6];
      const ty = parsed[7];
      const dx = tx - sx;
      const expectedC1x = sx + dx * 0.42;
      const expectedC2x = tx - Math.max(26, Math.abs(dx) * 0.30);
      invariant(Math.abs(c1x - expectedC1x) < 0.001,
        "leader C1x must equal sx + dx * 0.42", c1x, expectedC1x);
      invariant(Math.abs(c1y - sy) < 0.001,
        "leader C1y must equal sy", c1y, sy);
      invariant(Math.abs(c2x - expectedC2x) < 0.001,
        "leader C2x must equal tx - max(26, |dx| * 0.30)", c2x, expectedC2x);
      invariant(Math.abs(c2y - ty) < 0.001,
        "leader C2y must equal ty", c2y, ty);
      invariant(Math.abs(leader.sx - sx) < 0.001 && Math.abs(leader.sy - sy) < 0.001,
        "leader start point must match path", [leader.sx, leader.sy], [sx, sy]);
      invariant(Math.abs(leader.tx - tx) < 0.001 && Math.abs(leader.ty - ty) < 0.001,
        "leader target point must match path", [leader.tx, leader.ty], [tx, ty]);
      invariant(CANONICAL_CITIES.indexOf(leader.city) >= 0,
        "leader city must be canonical", leader.city);
      if (targets) {
        const target = targets[index];
        invariant(isObject(target), "missing expected leader target at index " + index);
        invariant(Math.abs(tx - Number(target.x)) < 0.001 && Math.abs(ty - Number(target.y)) < 0.001,
          "leader target must equal label centerline", [tx, ty], [target.x, target.y]);
      }
    });
    return true;
  }

  const api = {
    STEP_PX: STEP_PX,
    MAX_NOTES: MAX_NOTES,
    PRIORITY: PRIORITY,
    CANONICAL_CITIES: CANONICAL_CITIES,
    LEADER_STROKE: LEADER_STROKE,
    LEADER_DOT_RADIUS: LEADER_DOT_RADIUS,
    SCREEN_LINES_Z: SCREEN_LINES_Z,
    canonicalPlace: canonicalPlace,
    townsInText: townsInText,
    isValidPlaceNoteSentence: isValidPlaceNoteSentence,
    resolveResidence: resolveResidence,
    buildNotes: buildNotes,
    renderNotes: renderNotes,
    drawLeaders: drawLeaders,
    drawScreenLines: drawLeaders,
    openDetail: openDetail,
    validateNotes: validateNotes,
    validateLeaders: validateLeaders,
    prioritySort: prioritySort
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (global) {
    global.HBHMapNotes = api;
    if (!global.MapNotes) global.MapNotes = api;
    Object.keys(api).forEach(key => {
      if (typeof global[key] === "undefined") global[key] = api[key];
    });
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
