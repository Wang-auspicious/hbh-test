"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const Clock = require("../web/screens/map_clock.js");

function loadJourney() {
  const file = path.join(__dirname, "..", "data", "life_journey.json");
  return JSON.parse(fs.readFileSync(file, "utf8"));
}

function close(actual, expected, tolerance, message) {
  assert.ok(
    Math.abs(actual - expected) <= tolerance,
    `${message || "value"}: expected ${actual} to be within ${tolerance} of ${expected}`
  );
}

function clone(value) {
  const copy = JSON.parse(JSON.stringify(value));
  if (Array.isArray(value) && Array.isArray(value.offs)) {
    copy.offs = Array.from(value.offs);
    copy.totalMs = value.totalMs;
  }
  return copy;
}

function isAssertionError(error) {
  return Boolean(error) && (error.code === "ERR_ASSERTION" || error.name === "AssertionError");
}

function validateScenes(scenes, options) {
  const opts = options || {};
  assert.ok(Array.isArray(scenes), "buildScenes must return an array");
  assert.equal(scenes.length, 91, "1865-1955 must produce 91 scenes");
  assert.ok(Array.isArray(scenes.offs), "OFFS must be exposed as an array");
  assert.equal(scenes.offs.length, scenes.length + 1, "OFFS must include 0 and every prefix end");
  assert.equal(scenes.offs[0], 0, "OFFS must start at zero");
  assert.equal(scenes.offs[scenes.offs.length - 1], scenes.totalMs, "OFFS final entry must equal totalMs");

  let cursor = 0;
  scenes.forEach((scene, index) => {
    assert.equal(scene.year, 1865 + index, "years must be consecutive and ascending");
    assert.equal(scene.index, index, "scene index must match position");
    assert.equal(scene.start, cursor, "scene start must equal accumulated duration");
    assert.ok(scene.noteN >= 0 && scene.noteN <= 5, "noteN must stay in [0, 5]");
    assert.equal(scene.readMs, 620 + scene.noteN * 430, "readMs must equal 620 + noteN * 430");
    assert.ok(scene.readMs >= 620 && scene.readMs <= 2770, "readMs must stay in [620, 2770]");
    assert.ok(Array.isArray(scene.legs), "legs must be an array");
    let travelCursor = 0;
    scene.legs.forEach(leg => {
      assert.equal(leg.start, travelCursor, "leg start must accumulate within the year");
      assert.equal(leg.ms, Math.max(1300, leg.dist * 4.7), "legMs must be max(1300, dist * 4.7)");
      close(leg.dist, Math.hypot(leg.b.x - leg.a.x, leg.b.y - leg.a.y), 1e-9, "dist must be SVG Euclidean px");
      travelCursor += leg.ms;
      assert.equal(leg.end, travelCursor, "leg end must match accumulated travel time");
    });
    assert.equal(scene.travelMs, travelCursor, "travelMs must equal sum of leg durations");
    assert.equal(scene.dur, scene.travelMs + scene.readMs, "sceneDuration must equal travelMs + readMs");
    assert.equal(scene.durationMs, scene.dur, "durationMs alias must match dur");
    cursor += scene.dur;
    assert.equal(scene.end, cursor, "scene end must match accumulated duration");
    assert.equal(scenes.offs[index + 1], cursor, "OFFS prefix must match scene end");
  });
  if (opts.expectedNoteN) {
    scenes.forEach(scene => {
      assert.equal(scene.noteN, opts.expectedNoteN(scene.year), "noteN must honor supplied record count");
    });
  }
  return true;
}

test("frozen clock and camera constants match REQ-17", () => {
  assert.equal(Clock.INTRO_HOLD_MS, 3000);
  assert.equal(Clock.LEG_MIN_MS, 1300);
  assert.equal(Clock.LEG_MS_PER_PX, 4.7);
  assert.equal(Clock.READ_BASE_MS, 620);
  assert.equal(Clock.READ_MS_PER_NOTE, 430);
  assert.equal(Clock.READ_MIN_MS, 620);
  assert.equal(Clock.READ_MAX_MS, 2770);
  assert.equal(Clock.NOTE_MAX, 5);
  assert.equal(Clock.CAMERA_DURATION_MS, 620);
  assert.equal(Clock.CAMERA_EASE, "cubic-bezier(.25,1,.5,1)");
  assert.deepEqual(Clock.CAMERA_EASE_POINTS, [0.25, 1, 0.5, 1]);
  assert.equal(Clock.FOCUS_X, 0.54);
  assert.equal(Clock.FOCUS_Y, 0.54);
  assert.equal(Clock.TRAVEL_LONG_PX, 520);
  assert.equal(Clock.TRAVEL_MID_PX, 360);
  assert.equal(Clock.TRAVEL_LONG_FACTOR, 0.72);
  assert.equal(Clock.TRAVEL_MID_FACTOR, 0.82);
  assert.equal(Clock.TRAVEL_NEAR_FACTOR, 0.95);
  assert.equal(Clock.TRAVEL_ZOOM_MIN, 0.82);
  assert.equal(Clock.TRAVEL_ZOOM_MAX, 1.42);
  assert.equal(Clock.PAUSE_ZOOM_MIN, 0.72);
  assert.equal(Clock.PAUSE_ZOOM_MAX, 2.45);
  assert.equal(Clock.PAN_BOUNDARY_PX, 90);
  assert.equal(Clock.CANONICAL_CITIES.length, 29);
  assert.equal(new Set(Clock.CANONICAL_CITIES).size, 29);
  assert.equal(Clock.IMPORTANT_CITIES.length, 12);
  assert.deepEqual(
    ["北京", "上海", "杭州", "金华", "歙县", "广州", "香港", "桂林", "南京", "苏州", "黄山", "福州"],
    Clock.IMPORTANT_CITIES.slice()
  );
  assert.ok(Clock.IMPORTANT_CITIES.every(name => Object.prototype.hasOwnProperty.call(Clock.CITY_COORDS, name)));
});

test("buildScenes computes all 91 OFFS, leg durations and note-based read durations from real journey", () => {
  const journey = loadJourney();
  const expectedNoteN = year => {
    if (year === 1865) return 0;
    if (year === 1955) return 5;
    return [0, 1, 2, 3, 4, 5][year % 6];
  };
  const notesByYear = {};
  for (let year = 1865; year <= 1955; year += 1) {
    const count = expectedNoteN(year);
    notesByYear[year] = Array.from({ length: count + (year === 1955 ? 2 : 0) }, (_, i) => ({ year, title: `记录${i}` }));
  }
  const scenes = Clock.buildScenes(journey, { notesByYear });
  assert.deepEqual(Array.from(scenes.offs), Clock.buildOffsets(scenes));
  assert.equal(scenes.offs.length, 92);
  assert.ok(validateScenes(scenes, { expectedNoteN }));
  assert.equal(scenes[0].year, 1865);
  assert.equal(scenes[0].travelMs, 0);
  assert.equal(scenes[0].readMs, 620);
  assert.equal(scenes[90].year, 1955);
  assert.equal(scenes[90].noteN, 5);
  assert.equal(scenes[90].readMs, 2770);
  assert.equal(scenes[90].dur, 2770);
  assert.ok(scenes[90].start > scenes[0].start);
});

test("buildScenes handles real multi-travel years, note clamping and explicit note input forms", () => {
  const journey = loadJourney();
  const counts = {};
  for (let year = 1865; year <= 1955; year += 1) counts[String(year)] = year === 1928 ? 99 : (year % 4);
  const scenes = Clock.buildScenes(journey, counts);
  validateScenes(scenes, { expectedNoteN: year => Math.min(5, year === 1928 ? 99 : year % 4) });
  const scene1928 = scenes.find(scene => scene.year === 1928);
  assert.equal(scene1928.residence, "上海");
  assert.equal(scene1928.legs.length, 3);
  assert.deepEqual(scene1928.legs.map(leg => leg.to), ["广州", "上海", "苏州"]);
  assert.equal(scene1928.noteN, 5);
  assert.equal(scene1928.readMs, 2770);

  const shortDistance = scene1928.legs[1];
  assert.equal(shortDistance.dist, 0);
  assert.equal(shortDistance.ms, 1300, "zero-distance travel still keeps the 1300ms floor");
  const longLeg = scene1928.legs[0];
  const expectedLongDist = Math.hypot(1352 - 1824, 1192 - 720);
  close(longLeg.dist, expectedLongDist, 1e-9, "Shanghai to Guangzhou distance");
  close(longLeg.ms, Math.max(1300, expectedLongDist * 4.7), 1e-9, "long leg duration");

  const negativeCounts = { 1900: -4 };
  const zeroClamped = Clock.buildScenes(journey, { notesByYear: negativeCounts });
  assert.equal(zeroClamped[1900 - 1865].noteN, 0);
  assert.equal(zeroClamped[1900 - 1865].readMs, 620);

  const arrayNotes = [
    { year: 1900, title: "地" },
    { year: 1900, title: "友" },
    { year: 1900, title: "作" },
    { year: 1900, title: "世" }
  ];
  const fourNotes = Clock.buildScenes(journey, arrayNotes, {});
  assert.equal(fourNotes[1900 - 1865].noteN, 4);
  assert.equal(fourNotes[1900 - 1865].readMs, 620 + 4 * 430);
  validateScenes(fourNotes);
});

test("OFFS supports millisecond binary search and AC-17 3000ms intro hold", () => {
  const journey = loadJourney();
  const scenes = Clock.buildScenes(journey, { noteCount: () => 1 });
  validateScenes(scenes, { expectedNoteN: () => 1 });
  const first = scenes[0];
  const second = scenes[1];

  assert.equal(Clock.findSceneAt(scenes, 0), first);
  assert.equal(Clock.findSceneAt(scenes, first.dur - 0.001), first);
  assert.equal(Clock.findSceneAt(scenes, first.dur), second);
  assert.equal(Clock.findSceneAt(scenes, second.start + second.dur / 2), second);
  assert.equal(Clock.findSceneAt(scenes, scenes.totalMs + 100), scenes[scenes.length - 1]);

  const mid = Clock.locateAt(scenes, second.start + second.travelMs + 100);
  assert.equal(mid.scene, second);
  assert.equal(mid.phase, "read");
  close(mid.readProgress, 100 / second.readMs, 1e-12, "read progress");
  const travelTime = second.travelMs > 0 ? 50 : 0;
  const travel = Clock.locateAt(scenes, second.start + travelTime);
  assert.equal(travel.phase, second.travelMs > 0 ? "travel" : "read");

  const holdBefore = Clock.clockAt(scenes, 2999);
  assert.equal(holdBefore.phase, "intro");
  assert.equal(holdBefore.year, 1865);
  assert.equal(holdBefore.remainingMs, 1);
  assert.equal(holdBefore.localMs, 0);
  const holdEnd = Clock.clockAt(scenes, 3000);
  assert.equal(holdEnd.phase, "read");
  assert.equal(holdEnd.year, 1865);
  assert.equal(holdEnd.localMs, 0);
  const firstSecond = Clock.clockAt(scenes, 3000 + first.dur + 1);
  assert.equal(firstSecond.year, second.year);
  assert.equal(firstSecond.localMs, 1);
});

test("cameraAt uses four period base zooms and stationarity focus at 0.54 of map area", () => {
  const viewport = { width: 1440, height: 900 };
  const journey = loadJourney();
  const scenes = Clock.buildScenes(journey, { noteCount: () => 4 });

  const cases = [
    [1865, "金华", 1.5],
    [1920, "上海", 1.48],
    [1940, "北京", 1.25],
    [1950, "杭州", 1.44]
  ];
  for (const [year, place, zoom] of cases) {
    const scene = scenes[year - 1865];
    assert.equal(scene.residence, place);
    const t = scene.travelMs + scene.readMs - 1;
    const cam = Clock.cameraAt(scenes, scene.start + t, viewport);
    assert.equal(cam.phase, "read");
    assert.equal(cam.baseZoom, zoom);
    assert.equal(cam.zoom, zoom);
    const point = Clock.projectCity(place);
    assert.equal(cam.x, point.x);
    assert.equal(cam.y, point.y);
    assert.equal(cam.mapW, 1100);
    assert.equal(cam.mapH, 808);
    assert.equal(cam.screenFocusX, 1100 * 0.54);
    assert.equal(cam.screenFocusY, 808 * 0.54);
    const baseScale = Math.max(1440 / 2400, 900 / 1400);
    close(cam.scale, baseScale * zoom, 1e-12, "view scale");
    close(cam.tx, 1100 * 0.54 - point.x * baseScale * zoom, 1e-9, "tx maps focus to 0.54 mapW");
    close(cam.ty, 808 * 0.54 - point.y * baseScale * zoom, 1e-9, "ty maps focus to 0.54 mapH");
    assert.equal(cam.transition, "none");
  }
  assert.equal(Clock.baseZoomFor(1920, "桂林"), 1.18);
  assert.equal(Clock.baseZoomFor(1936, "广州"), 1.18);
  assert.equal(Clock.baseZoomFor(1937, "桂林"), 1.25);
});

test("cameraAt linearly follows travel and applies distance factors with zoom clamps", () => {
  const journey = {
    years: [
      { year: 1920, place: "上海" }
    ],
    periods: [{ period: "上海", start_year: 1865, end_year: 1955 }],
    moves: [],
    travels: [
      { year: 1920, place: "成都" },
      { year: 1920, place: "武夷山" },
      { year: 1920, place: "杭州" }
    ]
  };
  const scenes = Clock.buildScenes(journey, { noteCount: () => 1 });
  const scene = scenes[1920 - 1865];
  assert.equal(scene.legs.length, 3);
  const longLeg = scene.legs[0];
  const midLeg = scene.legs[1];
  const shortLeg = scene.legs[2];
  assert.ok(longLeg.dist > 520);
  assert.ok(midLeg.dist > 360 && midLeg.dist <= 520);
  assert.ok(shortLeg.dist < 360);
  const expectedMid = Math.hypot(1575 - 1824, 998 - 720);
  close(midLeg.dist, expectedMid, 1e-9, "Shanghai to Wuyishan distance");

  const longCam = Clock.cameraAt(scenes, scene.start + longLeg.start + longLeg.ms * 0.25, { width: 1440, height: 900 });
  assert.equal(longCam.phase, "travel");
  assert.equal(longCam.transition, "none");
  assert.equal(longCam.legIndex, 0);
  close(longCam.legProgress, 0.25, 1e-12, "travel progress");
  close(longCam.x, longLeg.a.x + (longLeg.b.x - longLeg.a.x) * 0.25, 1e-9, "linear x focus");
  close(longCam.y, longLeg.a.y + (longLeg.b.y - longLeg.a.y) * 0.25, 1e-9, "linear y focus");
  close(longCam.zoom, Math.max(0.82, Math.min(1.42, 1.48 * 0.72)), 1e-12, "long distance zoom");

  const midCam = Clock.cameraAt(scenes, scene.start + midLeg.start + midLeg.ms * 0.5, { width: 1440, height: 900 });
  close(midCam.zoom, 1.48 * 0.82, 1e-12, "mid distance zoom");
  assert.equal(midCam.dist, midLeg.dist);

  const shortCam = Clock.cameraAt(scenes, scene.start + shortLeg.start + shortLeg.ms * 0.5, { width: 1440, height: 900 });
  close(shortCam.zoom, 1.48 * 0.95, 1e-12, "near distance zoom");

  assert.equal(Clock.distanceZoomFactor(520), 0.82);
  assert.equal(Clock.distanceZoomFactor(520.0001), 0.72);
  assert.equal(Clock.distanceZoomFactor(360), 0.95);
  assert.equal(Clock.distanceZoomFactor(360.0001), 0.82);
  const clampedLow = Clock.travelZoomFor(1900, "金华", "金华", 0);
  close(clampedLow.zoom, 1.42, 1e-12, "early near zoom clamps to 1.42");
  assert.ok(Clock.travelZoomFor(1900, "金华", "桂林", 1000).zoom >= 0.82);
  assert.ok(Clock.travelZoomFor(1900, "金华", "桂林", 1000).zoom <= 1.42);
  assert.equal(Clock.travelZoomFor(1920, "金华", "桂林", 1000).baseZoom, 1.18);

  const lingnanCam = Clock.cameraAt(scenes, scene.start + longLeg.start + longLeg.ms * 0.5, { width: 1440, height: 900 });
  assert.equal(lingnanCam.phase, "travel");
});

test("cameraAt eases year transition over 620ms with cubic-bezier(.25,1,.5,1) and no transit easing", () => {
  const journey = {
    years: [
      { year: 1930, place: "上海" },
      { year: 1931, place: "北京" }
    ],
    periods: [],
    moves: [],
    travels: []
  };
  const scenes = Clock.buildScenes(journey, { noteCount: () => 5 });
  const scene1930 = scenes[1930 - 1865];
  const scene1931 = scenes[1931 - 1865];
  assert.equal(scene1931.travelMs, 0);
  const from = Clock.projectCity("上海");
  const to = Clock.projectCity("北京");

  const startCam = Clock.cameraAt(scenes, scene1931.start, { width: 1440, height: 900 });
  close(startCam.x, from.x, 1e-9, "transition starts at previous residence");
  close(startCam.y, from.y, 1e-9, "transition starts at previous residence");
  assert.equal(startCam.transition, Clock.CAMERA_EASE);
  const midCam = Clock.cameraAt(scenes, scene1931.start + 310, { width: 1440, height: 900 });
  const midEase = Clock.cubicBezierEase(310 / 620);
  assert.ok(midEase > 0.5 && midEase < 1, "cubic bezier must ease out quickly");
  close(midCam.x, from.x + (to.x - from.x) * midEase, 1e-9, "mid transition x");
  close(midCam.y, from.y + (to.y - from.y) * midEase, 1e-9, "mid transition y");
  const endCam = Clock.cameraAt(scenes, scene1931.start + 620, { width: 1440, height: 900 });
  close(endCam.x, to.x, 1e-9, "transition settles on current residence");
  close(endCam.y, to.y, 1e-9, "transition settles on current residence");
  assert.equal(endCam.transition, "none");
  assert.equal(Clock.cubicBezierEase(0), 0);
  assert.equal(Clock.cubicBezierEase(1), 1);
  assert.ok(scene1930.dur > 0);
});

test("pause camera helpers keep wheel zoom cursor-centred and drag within 90px", () => {
  const view = {
    zoom: 1.5,
    baseScale: 0.6428571428571429,
    scale: 0.6428571428571429 * 1.5,
    tx: -120,
    ty: -80
  };
  const cursor = { x: 640, y: 420 };
  const beforeWorldX = (cursor.x - view.tx) / view.scale;
  const beforeWorldY = (cursor.y - view.ty) / view.scale;
  const zoomed = Clock.zoomAtPoint(view, cursor.x, cursor.y, 2.9);
  assert.equal(zoomed.zoom, 2.45);
  const afterWorldX = (cursor.x - zoomed.tx) / zoomed.scale;
  const afterWorldY = (cursor.y - zoomed.ty) / zoomed.scale;
  close(afterWorldX, beforeWorldX, 1e-9, "cursor world x stays fixed");
  close(afterWorldY, beforeWorldY, 1e-9, "cursor world y stays fixed");
  assert.equal(Clock.zoomAtPoint(view, cursor.x, cursor.y, 0.1).zoom, 0.72);
  assert.equal(Clock.clampZoom(1.2), 1.2);
  assert.equal(Clock.clampPan(400), 90);
  assert.equal(Clock.clampPan(-400), -90);
  assert.equal(Clock.clampPan(37), 37);
  const pan = Clock.panBy({ tx: 70, ty: -80 }, 50, -40);
  assert.equal(pan.tx, 90);
  assert.equal(pan.ty, -90);
});

test("negative case: tampered scene output violates frozen invariants and validator throws AssertionError", () => {
  const journey = loadJourney();
  const scenes = Clock.buildScenes(journey, { noteCount: () => 2 });
  assert.ok(validateScenes(scenes, { expectedNoteN: () => 2 }));

  const tamperedRead = clone(scenes);
  tamperedRead[10].readMs += 1;
  assert.throws(
    () => validateScenes(tamperedRead, { expectedNoteN: () => 2 }),
    error => isAssertionError(error) && /readMs must equal/.test(error.message)
  );

  const tamperedNote = clone(scenes);
  tamperedNote[20].noteN = 6;
  assert.throws(
    () => validateScenes(tamperedNote),
    error => isAssertionError(error) && /noteN must stay/.test(error.message)
  );

  const tamperedOffs = clone(scenes);
  tamperedOffs.offs[30] += 5;
  assert.throws(
    () => validateScenes(tamperedOffs),
    error => isAssertionError(error) && /OFFS prefix must match/.test(error.message)
  );
});
