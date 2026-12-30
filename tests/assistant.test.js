"use strict";

const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const Assistant = require("../web/assistant.js");
const { createStore } = require("../web/store.js");

const ROOT = path.join(__dirname, "..");

function loadGenerated(file, key) {
  const full = path.join(ROOT, "web", "data", file);
  const context = {};
  vm.runInNewContext(fs.readFileSync(full, "utf8"), context, { filename: full });
  return context[key];
}

const JOURNEY = JSON.parse(fs.readFileSync(path.join(ROOT, "data", "life_journey.json"), "utf8"));
const RIVER = loadGenerated("hbh_river_data.js", "HBH_RIVER");
const ATLAS = loadGenerated("hbh_atlas_data.js", "HBH_ATLAS");
const PERSON_DATA = JSON.parse(fs.readFileSync(path.join(ROOT, "data", "hbh_persons.json"), "utf8"));
const SOURCES = {
  journey: JOURNEY,
  river: RIVER,
  atlas: ATLAS,
  persons: PERSON_DATA.outputs.persons
};

function jsonResponse(data, status) {
  const code = status == null ? 200 : status;
  return {
    ok: code >= 200 && code < 300,
    status: code,
    json: () => Promise.resolve(data)
  };
}

function makeVersionedFetch(version, answerFn) {
  const calls = [];
  const fetchImpl = (url, init) => {
    calls.push({ url, init });
    if (url === "/api/health") {
      return Promise.resolve(jsonResponse({
        status: "ok",
        index_version: version,
        retrieval: true,
        generation: false
      }));
    }
    if (url === "/api/ask") {
      const body = JSON.parse(init.body);
      const answer = answerFn ? answerFn(body) : {
        mode: "evidence",
        status: "ok",
        index_version: version,
        answer: body.question + "：[[人物:傅雷]] 与 [[地名:上海]]",
        mentions: [
          { type: "人物", id: "傅雷", display_name: "傅雷", claim_id: "fact-1" },
          { type: "地名", id: "place:上海", display_name: "上海", claim_id: "fact-1" }
        ]
      };
      return Promise.resolve(jsonResponse(answer));
    }
    return Promise.reject(new Error("unexpected url " + url));
  };
  return { fetchImpl, calls };
}

function newStore() {
  return createStore({
    window: null,
    document: null,
    location: null,
    history: null,
    autoBind: false
  });
}

function validateDragResult(result, input) {
  assert.ok(result && typeof result === "object", "drag result must be an object");
  assert.ok(Number.isFinite(result.left) && Number.isFinite(result.top), "position must be finite");
  assert.strictEqual(result.threshold, 4, "threshold must stay 4px");
  const distance = Math.abs(result.dx) + Math.abs(result.dy);
  assert.strictEqual(result.distance, distance, "distance must equal Manhattan displacement");
  assert.strictEqual(result.moved, distance > 4, "moved must be true only above 4px");
  if (input.viewportWidth > 0) {
    assert.ok(result.left >= 0 && result.left + result.width <= input.viewportWidth,
      "avatar left must stay inside viewport");
  }
  if (input.viewportHeight > 0) {
    assert.ok(result.top >= 0 && result.top + result.height <= input.viewportHeight,
      "avatar top must stay inside viewport");
  }
}

test("assistant CSS and constants preserve the frozen avatar and dialog contract", () => {
  const css = Assistant.ASSISTANT_CSS;
  assert.ok(css.includes("#assistant{position:fixed;right:24px;bottom:24px;z-index:100000;"),
    "默认右下角固定且层级 100000 缺失");
  assert.ok(css.includes("#assistant .sprite{height:152px"), "小像高度 152px 缺失");
  assert.ok(css.includes("image-rendering:pixelated"), "像素渲染缺失");
  assert.ok(css.includes("3.4s") && css.includes("-7px") && css.includes("7px"),
    "3.4s 上下 7px 轻浮缺失");
  assert.ok(css.includes("width:344px;height:476px"), "344×476 对话窗缺失");
  assert.ok(css.includes("#A92B22") && css.includes("#2D6670") && css.includes("dashed"),
    "朱红与青色虚线徽标样式缺失");
  assert.strictEqual(Assistant.BUBBLE_SHOW_MS, 1200);
  assert.strictEqual(Assistant.BUBBLE_HIDE_MS, 4200);
  assert.strictEqual(Assistant.HISTORY_ROUNDS, 6);
  assert.strictEqual(Assistant.HISTORY_MESSAGES, 12);
  assert.strictEqual(Assistant.DRAG_THRESHOLD, 4);
  assert.strictEqual(Assistant.DIALOG_WIDTH, 344);
  assert.strictEqual(Assistant.DIALOG_HEIGHT, 476);
});

test("moveAvatar classifies 4px as click and 5px or 21px as drag while clamping inside viewport", () => {
  const base = {
    left: 100,
    top: 200,
    width: 92,
    height: 152,
    viewportWidth: 1440,
    viewportHeight: 900
  };

  const atFour = Assistant.moveAvatar({ x: 100, y: 100 }, { x: 103, y: 101 }, base);
  validateDragResult(atFour, base);
  assert.strictEqual(atFour.distance, 4);
  assert.strictEqual(atFour.moved, false, "曼哈顿距离 4px 不得判为拖拽");
  assert.strictEqual(atFour.left, 100);
  assert.strictEqual(atFour.top, 200);

  const diagonalFour = Assistant.moveAvatar({ x: 100, y: 100 }, { x: 102, y: 102 }, base);
  validateDragResult(diagonalFour, base);
  assert.strictEqual(diagonalFour.distance, 4);
  assert.strictEqual(diagonalFour.moved, false);

  const atFive = Assistant.moveAvatar({ x: 100, y: 100 }, { x: 105, y: 100 }, base);
  validateDragResult(atFive, base);
  assert.strictEqual(atFive.distance, 5);
  assert.strictEqual(atFive.moved, true, "曼哈顿距离 5px 必须判为拖拽");
  assert.strictEqual(atFive.left, 105);

  const atTwentyOne = Assistant.moveAvatar({ x: 100, y: 100 }, { x: 121, y: 100 }, base);
  validateDragResult(atTwentyOne, base);
  assert.strictEqual(atTwentyOne.distance, 21);
  assert.strictEqual(atTwentyOne.moved, true);
  assert.strictEqual(atTwentyOne.left, 121);

  const beyondLeft = Assistant.moveAvatar({ x: 100, y: 100 }, { x: -500, y: -500 }, base);
  validateDragResult(beyondLeft, base);
  assert.strictEqual(beyondLeft.moved, true);
  assert.strictEqual(beyondLeft.left, 0);
  assert.strictEqual(beyondLeft.top, 0);
  assert.strictEqual(beyondLeft.clamped, true);

  const beyondRight = Assistant.moveAvatar({ x: 100, y: 100 }, { x: 5000, y: 5000 }, base);
  validateDragResult(beyondRight, base);
  assert.strictEqual(beyondRight.moved, true);
  assert.strictEqual(beyondRight.left, 1440 - 92);
  assert.strictEqual(beyondRight.top, 900 - 152);
  assert.strictEqual(beyondRight.clamped, true);

  const eventStyle = Assistant.moveAvatar({ clientX: 220, clientY: 230 }, {
    startX: 100,
    startY: 100,
    left: 40,
    top: 50,
    width: 92,
    height: 152,
    viewportWidth: 1440,
    viewportHeight: 900
  });
  validateDragResult(eventStyle, base);
  assert.strictEqual(eventStyle.moved, true);
  assert.strictEqual(eventStyle.left, 160);
  assert.strictEqual(eventStyle.top, 180);
});

test("placeDialog anchors inward by avatar half and stays inside viewport", () => {
  const left = Assistant.placeDialog(
    { left: 80, top: 300, width: 92, height: 152 },
    { width: 1440, height: 900 }
  );
  assert.strictEqual(left.side, "left");
  assert.strictEqual(left.width, 344);
  assert.strictEqual(left.height, 476);
  assert.strictEqual(left.left, 24);
  assert.strictEqual(left.right, 368);
  assert.ok(left.right <= 1440 && left.bottom <= 900);
  assert.ok(left.left >= 0 && left.top >= 0);

  const right = Assistant.placeDialog(
    { left: 1300, top: 300, width: 92, height: 152 },
    { width: 1440, height: 900 }
  );
  assert.strictEqual(right.side, "right");
  assert.strictEqual(right.left, 1440 - 344 - 24);
  assert.strictEqual(right.right, 1440 - 24);
  assert.ok(right.bottom <= 900);

  const resized = Assistant.placeDialog(
    { left: 900, top: 300, width: 92, height: 152 },
    { width: 1100, height: 800 }
  );
  assert.strictEqual(resized.side, "right");
  assert.strictEqual(resized.left, 1100 - 344 - 24);
  assert.ok(resized.right <= 1100 && resized.bottom <= 800);

  const narrow = Assistant.placeDialog(
    { left: 10, top: 100, width: 92, height: 152 },
    { width: 320, height: 500 }
  );
  assert.ok(narrow.left >= 0 && narrow.right <= 320, "窄视口不得横向越界");
  assert.ok(narrow.top >= 0 && narrow.bottom <= 500, "矮视口不得纵向越界");
  assert.strictEqual(narrow.fits, false);
});

test("renderAnswer emits only evidenced same-version badges and protects text", () => {
  const response = {
    answer: "见 [[人物:傅雷]] 与 [[地名:北平]]，另有 [[作品:韬庐图]] 与 [[地点:黄山]]。",
    index_version: "idx-1",
    mentions: [
      { type: "人物", id: "傅雷", display_name: "傅雷", claim_id: "fact-1" },
      { type: "地名", id: "place:北京", display_name: "北京", claim_id: "fact-2" },
      { type: "作品", id: "artwork:黄宾虹:1897:韬庐图", display_name: "韬庐图", claim_id: "fact-3" },
      { type: "地点", id: "scenic:黄山", display_name: "黄山", claim_id: "fact-4" }
    ]
  };
  const rendered = Assistant.renderAnswer(response, Object.assign({}, SOURCES, {
    expectedVersion: "idx-1"
  }));
  assert.strictEqual(rendered.badges.length, 4);
  assert.deepStrictEqual(rendered.badges.map(item => item.type),
    ["人物", "地名", "作品", "地点"]);
  assert.strictEqual(rendered.badges[0].id, "傅雷");
  assert.strictEqual(rendered.badges[1].id, "北京", "北平必须归一到稳定城市 ID 北京");
  assert.ok(rendered.badges[2].id.includes("韬庐图"));
  assert.strictEqual(rendered.badges[3].id, "scenic:黄山");
  assert.strictEqual(rendered.suppressed.length, 0);
  assert.ok(rendered.html.includes('class="mention person"'));
  assert.ok(rendered.html.includes('class="mention place"'));
  assert.ok(!rendered.html.includes("[[人物:"));
  assert.ok(rendered.html.includes('data-id="北京"'));
  assert.ok(rendered.html.includes('data-id="scenic:黄山"'));

  const invalid = Assistant.renderAnswer({
    answer: "[[人物:王伯敏]] [[人物:傅雷]] [[地名:金华山]] [[作品:不存在之画]] [[地点:不存在之地]]",
    index_version: "idx-1",
    mentions: [
      { type: "人物", id: "傅雷", display_name: "傅雷" }
    ]
  }, Object.assign({}, SOURCES, { expectedVersion: "idx-1" }));
  assert.strictEqual(invalid.badges.length, 1, "只有有据且档案唯一的傅雷可发徽标");
  assert.strictEqual(invalid.badges[0].id, "傅雷");
  const reasons = Object.fromEntries(invalid.suppressed.map(item => [item.label, item.reason]));
  assert.ok(/无核验交往档案/.test(reasons["王伯敏"]));
  assert.ok(/非29城/.test(reasons["金华山"]));
  assert.ok(/无对应/.test(reasons["不存在之画"]));
  assert.ok(/无对应/.test(reasons["不存在之地"]));
  assert.ok(invalid.html.includes("未发徽标"));

  const noEvidence = Assistant.renderAnswer({
    answer: "[[人物:傅雷]] [[地名:上海]]",
    index_version: "idx-1",
    mentions: []
  }, Object.assign({}, SOURCES, { expectedVersion: "idx-1" }));
  assert.strictEqual(noEvidence.badges.length, 0, "无检索证据不得发徽标");
  assert.ok(noEvidence.suppressed.every(item => /无检索依据/.test(item.reason)));

  const wrongVersion = Assistant.renderAnswer({
    answer: "[[人物:傅雷]]",
    index_version: "idx-old",
    mentions: [{ type: "人物", id: "傅雷", display_name: "傅雷" }]
  }, Object.assign({}, SOURCES, { expectedVersion: "idx-new" }));
  assert.strictEqual(wrongVersion.badges.length, 0, "索引版本不一致不得发徽标");
  assert.ok(/索引版本不一致/.test(wrongVersion.suppressed[0].reason));

  const unsafe = Assistant.renderAnswer({
    answer: "<img src=x onerror=alert(1)> [[人物:傅雷]]",
    index_version: "idx-1",
    mentions: [{ type: "人物", id: "傅雷", display_name: "傅雷" }]
  }, Object.assign({}, SOURCES, { expectedVersion: "idx-1" }));
  assert.ok(!unsafe.html.includes("<img"));
  assert.ok(unsafe.html.includes("&lt;img"));
  assert.ok(!unsafe.text.includes("[["), "不应残留原始徽标标记");
});

test("sendQuestion keeps same-origin protocol and retains only the latest six rounds after seven turns", async () => {
  const session = Assistant.createAssistantSession();
  const fixture = makeVersionedFetch("idx-seven");
  for (let turn = 1; turn <= 7; turn += 1) {
    const result = await Assistant.sendQuestion("第" + turn + "问", {
      session,
      fetch: fixture.fetchImpl,
      journey: SOURCES.journey,
      river: SOURCES.river,
      atlas: SOURCES.atlas,
      persons: SOURCES.persons
    });
    assert.strictEqual(result.ok, true);
    assert.strictEqual(result.stale, false);
    assert.ok(result.rendered.badges.length >= 1);
  }
  assert.strictEqual(session.history.length, 12, "七轮后必须只保留六轮=12条消息");
  assert.strictEqual(Assistant.historyRounds(session.history), 6);
  assert.strictEqual(session.rounds.length, 6);
  assert.deepStrictEqual(session.rounds.map(item => item.question),
    ["第2问", "第3问", "第4问", "第5问", "第6问", "第7问"]);
  const userContents = session.history.filter(item => item.role === "user").map(item => item.content);
  assert.deepStrictEqual(userContents, ["第2问", "第3问", "第4问", "第5问", "第6问", "第7问"]);
  assert.ok(session.history.every(item => item.index_version === "idx-seven"));

  const healthCall = fixture.calls[0];
  assert.strictEqual(healthCall.url, "/api/health");
  assert.strictEqual(healthCall.init.method, "GET");
  assert.ok(fixture.calls.slice(1).every(call => call.url === "/api/ask" && call.init.method === "POST"));
  assert.ok(fixture.calls.every(call => call.url.startsWith("/") && !call.url.includes("://")),
    "只能请求同源相对路径");
  const lastAsk = fixture.calls[fixture.calls.length - 1];
  const body = JSON.parse(lastAsk.init.body);
  assert.deepStrictEqual(Object.keys(body).sort(), ["history", "index_version", "question"]);
  assert.strictEqual(body.index_version, "idx-seven");
  assert.strictEqual(body.history.length, 12, "第七轮请求前应携带前六轮十二消息");
  assert.ok(!body.upstream && !body.api_origin && !body.origin, "请求不得包含客户端上游字段");
});

test("sendQuestion degrades offline with startup command and local evidence badges", async () => {
  const session = Assistant.createAssistantSession();
  const result = await Assistant.sendQuestion("黄宾虹晚年与上海、傅雷的交往", {
    session,
    fetch: () => { throw new Error("connection refused"); },
    journey: SOURCES.journey,
    river: SOURCES.river,
    atlas: SOURCES.atlas,
    persons: SOURCES.persons
  });
  assert.strictEqual(result.degraded, true);
  assert.strictEqual(result.mode, "offline");
  assert.ok(result.answer.includes("python -m service.entry"), "必须给出明确启动指令");
  assert.ok(result.answer.includes("离线检索证据模式"));
  const types = result.badges.map(item => item.type);
  assert.ok(types.includes("地名"), "本地年谱命中上海应发地名徽标");
  assert.ok(types.includes("人物"), "本地交游命中傅雷应发人物徽标");
  const placeBadge = result.badges.find(item => item.type === "地名");
  assert.strictEqual(placeBadge.id, "上海");
  const personBadge = result.badges.find(item => item.type === "人物");
  assert.strictEqual(personBadge.id, "傅雷");
  assert.ok(result.answer.includes("1909"), "上海证据应来自年谱迁居年份");
  assert.ok(result.answer.includes("23"), "傅雷证据应来自核验往来次数");
  assert.strictEqual(session.history.length, 2);
  assert.strictEqual(session.health, "offline");
});

test("stale response is discarded once a direct mention advances the epoch", async () => {
  const session = Assistant.createAssistantSession();
  let releaseAsk = null;
  const fetchImpl = (url, init) => {
    if (url === "/api/health") {
      return Promise.resolve(jsonResponse({ status: "ok", index_version: "idx-stale" }));
    }
    if (url === "/api/ask") {
      return new Promise(resolve => {
        releaseAsk = () => resolve(jsonResponse({
          mode: "evidence",
          status: "ok",
          index_version: "idx-stale",
          answer: "迟到回答 [[地名:上海]]",
          mentions: [{ type: "地名", id: "place:上海", display_name: "上海" }]
        }));
      });
    }
    return Promise.reject(new Error("unexpected url"));
  };
  const store = newStore();
  const pending = Assistant.sendQuestion("上海在哪里", {
    session,
    fetch: fetchImpl,
    store,
    journey: SOURCES.journey,
    river: SOURCES.river,
    atlas: SOURCES.atlas,
    persons: SOURCES.persons
  });
  await new Promise(resolve => setTimeout(resolve, 0));
  assert.strictEqual(typeof releaseAsk, "function", "问答请求应已发出等待响应");
  const mention = Assistant.onMention("地名", "上海", {
    store,
    journey: SOURCES.journey,
    river: SOURCES.river,
    atlas: SOURCES.atlas
  });
  assert.strictEqual(mention.ok, true);
  assert.strictEqual(store.getState().screen, "map");
  assert.strictEqual(store.getState().map.cityId, "上海");
  releaseAsk();
  const result = await pending;
  assert.strictEqual(result.stale, true);
  assert.strictEqual(result.discarded, true);
  assert.strictEqual(session.history.length, 0, "过期响应不得写入会话历史");
});

test("onMention navigates city, person deep read, artwork and location with epoch and resume semantics", () => {
  const store = newStore();
  store.navigate("map");
  let state = store.dispatch({ type: "MAP_TICK", dt: 1000 });
  assert.strictEqual(state.map.holdRemaining, 2000);
  assert.strictEqual(state.map.playhead, 0);

  const firstEpoch = state.map.epoch;
  const cityResult = Assistant.onMention("地名", "上海", {
    store,
    journey: SOURCES.journey,
    river: SOURCES.river,
    atlas: SOURCES.atlas
  });
  assert.strictEqual(cityResult.ok, true);
  state = store.getState();
  assert.strictEqual(state.screen, "map");
  assert.strictEqual(state.map.cityId, "上海");
  assert.strictEqual(state.map.playing, false);
  assert.strictEqual(state.map.paused, true);
  assert.strictEqual(state.map.holdRemaining, 2000, "直达查城不得消耗定帧");
  assert.strictEqual(state.map.playhead, 0);
  assert.ok(state.map.epoch > firstEpoch, "直达必须递增 epoch 作废旧回调");

  state = store.dispatch({ type: "MAP_TICK", dt: 3100 });
  assert.strictEqual(state.map.cityId, "上海", "等待 3100ms 后仍暂停查城");
  assert.strictEqual(state.map.holdRemaining, 2000);
  assert.strictEqual(state.map.playhead, 0);

  const resumed = Assistant.continueMap({ store });
  assert.strictEqual(resumed.ok, true);
  state = store.getState();
  assert.strictEqual(state.map.cityId, null, "继续前必须先退出查城");
  assert.strictEqual(state.map.playing, true);
  assert.strictEqual(state.map.paused, false);
  assert.strictEqual(state.map.holdRemaining, 2000);
  state = store.dispatch({ type: "MAP_TICK", dt: 2000 });
  assert.strictEqual(state.map.holdRemaining, 0);
  assert.strictEqual(state.map.playhead, 0);
  state = store.dispatch({ type: "MAP_TICK", dt: 500 });
  assert.strictEqual(state.map.playhead, 500);

  const aliasCity = Assistant.onMention("地名", "北平", {
    store,
    journey: SOURCES.journey,
    river: SOURCES.river,
    atlas: SOURCES.atlas
  });
  assert.strictEqual(aliasCity.ok, true);
  assert.strictEqual(store.getState().map.cityId, "北京");
  const nonCity = Assistant.onMention("地名", "金华山", {
    store,
    journey: SOURCES.journey
  });
  assert.strictEqual(nonCity.ok, false);
  assert.ok(/非29城/.test(nonCity.reason));

  store.dispatch({ type: "RESET" });
  store.navigate("map");
  store.dispatch({ type: "MAP_TICK", dt: 4000 });
  const beforeCityPlayhead = store.getState().map.playhead;
  assert.strictEqual(beforeCityPlayhead, 1000);
  Assistant.onMention("地名", "上海", { store, journey: SOURCES.journey });
  assert.strictEqual(store.getState().map.playhead, beforeCityPlayhead,
    "行进中查城必须保留 playhead");
  Assistant.continueMap({ store });
  assert.strictEqual(store.getState().map.playhead, beforeCityPlayhead,
    "继续播放保留原有进度");
  store.dispatch({ type: "MAP_TICK", dt: 250 });
  assert.strictEqual(store.getState().map.playhead, beforeCityPlayhead + 250);

  const personResult = Assistant.onMention("人物", "傅雷", {
    store,
    journey: SOURCES.journey,
    river: SOURCES.river,
    atlas: SOURCES.atlas
  });
  assert.strictEqual(personResult.ok, true);
  state = store.getState();
  assert.strictEqual(state.screen, "river");
  assert.strictEqual(state.river.personId, "傅雷");
  assert.strictEqual(state.river.deepRead, true);

  const noArchive = Assistant.onMention("人物", "王伯敏", {
    store,
    journey: SOURCES.journey,
    river: SOURCES.river,
    atlas: SOURCES.atlas,
    persons: SOURCES.persons
  });
  assert.strictEqual(noArchive.ok, false);
  assert.ok(/无核验交往档案/.test(noArchive.reason));

  const artwork = ATLAS.outputs.works.find(item => item.title === "韬庐图");
  assert.ok(artwork, "测试数据应含韬庐图");
  const artworkResult = Assistant.onMention("作品", "韬庐图", {
    store,
    journey: SOURCES.journey,
    river: SOURCES.river,
    atlas: SOURCES.atlas
  });
  assert.strictEqual(artworkResult.ok, true);
  state = store.getState();
  assert.strictEqual(state.screen, "atlas");
  assert.strictEqual(state.atlas.workId, artwork.artwork_id);
  assert.strictEqual(state.atlas.modal, true);

  const location = ATLAS.outputs.places.find(item => item.name === "黄山");
  assert.ok(location, "测试数据应含黄山地点");
  const locationResult = Assistant.onMention("地点", "黄山", {
    store,
    journey: SOURCES.journey,
    river: SOURCES.river,
    atlas: SOURCES.atlas
  });
  assert.strictEqual(locationResult.ok, true);
  state = store.getState();
  assert.strictEqual(state.screen, "atlas");
  assert.strictEqual(state.atlas.placeId, location.place_id);
  assert.strictEqual(state.atlas.modal, true);
});

test("independent validator rejects mutated drag outputs violating threshold and clamp invariants", () => {
  const input = {
    left: 100,
    top: 200,
    width: 92,
    height: 152,
    viewportWidth: 1440,
    viewportHeight: 900
  };
  const output = Assistant.moveAvatar({ x: 100, y: 100 }, { x: 105, y: 100 }, input);
  validateDragResult(output, input);

  const tamperedThreshold = Object.assign({}, output, { moved: false });
  assert.throws(
    () => validateDragResult(tamperedThreshold, input),
    error => (error && (error.name === "AssertionError" || error.code === "ERR_ASSERTION")) &&
      /moved must be true only above 4px/.test(String(error.message))
  );

  const tamperedClamp = Object.assign({}, output, { left: 5000 });
  assert.throws(
    () => validateDragResult(tamperedClamp, input),
    error => (error && (error.name === "AssertionError" || error.code === "ERR_ASSERTION")) &&
      /avatar left must stay inside viewport/.test(String(error.message))
  );
});
