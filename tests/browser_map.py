import sys

sys.dont_write_bytecode = True

import functools
import http.server
import json
import math
import os
import re
import shutil
import threading
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENTRY_REL = "web/index.html"
INTRO_HOLD_MS = 3000
YEAR_MIN = 1865
YEAR_MAX = 1955
SIDE_WIDTH = 340
TIMELINE_HEIGHT = 92
WORLD_WIDTH = 2400
WORLD_HEIGHT = 1400
PAUSE_ZOOM_MIN = 0.72
PAUSE_ZOOM_MAX = 2.45
MAP_IMAGE_ATTR = "../assets/maps/china_1892_liumingjie_2560.jpg"
MAP_IMAGE_SUFFIX = "assets/maps/china_1892_liumingjie_2560.jpg"

CANONICAL_CITIES = (
    "金华", "歙县", "黄山", "杭州", "绍兴", "宁波", "嘉兴", "苏州", "上海",
    "无锡", "南京", "扬州", "镇江", "芜湖", "安庆", "武汉", "长沙", "福州",
    "武夷山", "桂林", "广州", "香港", "北京", "天津", "济南", "泰山",
    "成都", "重庆", "峨眉山",
)
IMPORTANT_CITIES = (
    "北京", "上海", "杭州", "金华", "歙县", "广州",
    "香港", "桂林", "南京", "苏州", "黄山", "福州",
)
CITY_COORDS = {
    "金华": (1582, 908), "歙县": (1490, 846), "黄山": (1452, 805),
    "杭州": (1700, 812), "绍兴": (1748, 846), "宁波": (1840, 884),
    "嘉兴": (1766, 760), "苏州": (1736, 724), "上海": (1824, 720),
    "无锡": (1694, 692), "南京": (1588, 684), "扬州": (1598, 628),
    "镇江": (1616, 596), "芜湖": (1512, 726), "安庆": (1378, 778),
    "武汉": (1288, 836), "长沙": (1262, 1008), "福州": (1685, 1050),
    "武夷山": (1575, 998), "桂林": (1160, 1112), "广州": (1352, 1192),
    "香港": (1418, 1254), "北京": (1485, 250), "天津": (1552, 318),
    "济南": (1515, 470), "泰山": (1520, 492), "成都": (852, 878),
    "重庆": (960, 960), "峨眉山": (782, 936),
}
MIGRATION_ROUTES = (
    {"id": 1, "from": "金华", "to": "歙县", "width": 4},
    {"id": 2, "from": "歙县", "to": "上海", "width": 6},
    {"id": 3, "from": "上海", "to": "北京", "width": 5},
    {"id": 4, "from": "北京", "to": "杭州", "width": 5},
)
TAKEOVER_YEARS = (
    (1907, "上海", "上海"),
    (1937, "北京", "北平"),
    (1948, "杭州", "杭州"),
    (1955, "杭州", "杭州"),
)
LEADER_STROKE = 0.8
LEADER_DOT_RADIUS = 1.7
NOTE_STEP_PX = 76
LEADER_RE = re.compile(
    r"^M(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+C"
    r"(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+"
    r"(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+"
    r"(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)$"
)
TRANSFORM_RE = re.compile(
    r"translate\(([-\d.]+)px,\s*([-\d.]+)px\)\s+scale\(([-\d.]+)\)"
)


class MapValidationError(AssertionError):
    code = "ERR_ASSERTION"

    def __init__(self, message):
        super().__init__(message)
        self.code = "ERR_ASSERTION"


def _require(condition, message):
    if not condition:
        raise MapValidationError(message)


def _configure_nodejs_path():
    bundled = None
    try:
        import playwright

        bundled = Path(playwright.__file__).resolve().parent / "driver" / "node.exe"
    except Exception:
        bundled = None
    if bundled is None or not bundled.exists():
        node = shutil.which("node")
        if node:
            os.environ.setdefault("PLAYWRIGHT_NODEJS_PATH", node)


_configure_nodejs_path()
from playwright.sync_api import sync_playwright


def launch_browser(playwright):
    try:
        return playwright.chromium.launch(channel="msedge", headless=True)
    except Exception as first_error:
        try:
            return playwright.chromium.launch(headless=True)
        except Exception as second_error:
            raise AssertionError(
                "headless Chromium launch failed: msedge=%s; chromium=%s"
                % (first_error, second_error)
            )


class StaticSiteServer:
    def __init__(self, root=None):
        self.root = Path(root or PROJECT_ROOT)
        self._httpd = None
        self._thread = None
        self.port = None

    def start(self):
        handler = functools.partial(_QuietStaticHandler, directory=str(self.root))
        self._httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self._httpd.daemon_threads = True
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            name="hbh-static-loopback",
            daemon=True,
        )
        self._thread.start()
        return self.entry_url()

    def entry_url(self):
        return "http://127.0.0.1:%d/%s" % (self.port, ENTRY_REL)

    def stop(self):
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
            finally:
                self._httpd.server_close()
                self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc, tb):
        self.stop()


class _QuietStaticHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


MANUAL_FRAME_CLOCK_JS = r"""
(() => {
  if (window.__hbhTestFrameClock) return;
  let now = 0;
  let nextId = 1;
  const queue = new Map();
  window.requestAnimationFrame = function (callback) {
    const id = nextId++;
    queue.set(id, callback);
    return id;
  };
  window.cancelAnimationFrame = function (id) {
    queue.delete(id);
  };
  function flushAt(timestamp) {
    now = timestamp;
    const pending = Array.from(queue.entries());
    queue.clear();
    for (const entry of pending) entry[1](timestamp);
  }
  window.__hbhTestFrameClock = {
    advance(ms) {
      const delta = Number(ms);
      if (!Number.isFinite(delta) || delta < 0) return now;
      if (delta === 0) {
        flushAt(now);
        return now;
      }
      const target = now + delta;
      while (now < target) {
        flushAt(Math.min(target, now + 16));
      }
      return now;
    },
    now() { return now; },
    pending() { return queue.size; }
  };
})();
"""

COLLECT_SNAPSHOT_JS = r"""
() => {
  const q = (selector, root) => (root || document).querySelector(selector);
  const qa = (selector, root) => Array.from((root || document).querySelectorAll(selector));
  const rect = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
  };
  const num = (value) => {
    const n = Number(value);
    return Number.isFinite(n) ? n : null;
  };
  const parseTranslate = (value) => {
    const match = /translate\(([-\d.]+)[,\s]+([-\d.]+)\)/.exec(String(value || ""));
    return match ? [Number(match[1]), Number(match[2])] : null;
  };
  const clean = (text) => String(text || "").replace(/\s+/g, " ").trim();
  const mapEl = document.getElementById("map");
  const worldEl = document.getElementById("world");
  const imageEl = document.getElementById("map-base");
  const svgEl = document.getElementById("map-svg");
  const titleEl = document.getElementById("map-title");
  const veilEl = document.getElementById("map-veil");
  const sideEl = document.getElementById("map-side");
  const timelineEl = document.getElementById("map-timeline");
  const linesEl = document.getElementById("screenLines");
  const filterEl = document.getElementById("dryBrush");
  const imageStyle = imageEl ? getComputedStyle(imageEl) : null;
  const titleStyle = titleEl ? getComputedStyle(titleEl) : null;
  const veilStyle = veilEl ? getComputedStyle(veilEl) : null;
  const sideStyle = sideEl ? getComputedStyle(sideEl) : null;
  const timelineStyle = timelineEl ? getComputedStyle(timelineEl) : null;
  const linesStyle = linesEl ? getComputedStyle(linesEl) : null;
  const worldStyle = worldEl ? getComputedStyle(worldEl) : null;

  const cities = qa("#cities .city").map((group) => {
    const name = group.getAttribute("data-city");
    const dot = q(".city-dot", group);
    const ring = q(".city-ring", group);
    const label = q(".city-label", group);
    const dotRect = rect(dot);
    const point = parseTranslate(group.getAttribute("transform"));
    const fontSize = num(label && label.getAttribute("font-size"));
    const fontWeight = num(label && label.getAttribute("font-weight"));
    const strokeWidth = num(label && label.getAttribute("stroke-width"));
    return {
      name,
      cityId: group.getAttribute("data-city-id"),
      x: point ? point[0] : null,
      y: point ? point[1] : null,
      important: fontSize === 22 && fontWeight === 800 && strokeWidth === 5,
      labelText: label ? clean(label.textContent) : "",
      labelFontSize: fontSize,
      labelFontWeight: fontWeight,
      labelStrokeWidth: strokeWidth,
      dotRadius: num(dot && dot.getAttribute("r")),
      ringRadius: num(ring && ring.getAttribute("r")),
      ringClass: ring ? String(ring.getAttribute("class") || "") : "",
      opacity: num(group.getAttribute("opacity")),
      dotCenter: dotRect ? [dotRect.left + dotRect.width / 2, dotRect.top + dotRect.height / 2] : null
    };
  });

  const notes = qa("#map-notes .note").map((node) => ({
    year: num(node.dataset.year),
    tag: node.dataset.tag || "",
    city: node.dataset.city || "",
    text: clean(node.innerText),
    height: rect(node) ? rect(node).height : null
  }));
  const cityRows = qa("#map-notes .city-note").map((node) => ({
    year: num(node.dataset.year),
    tag: node.dataset.tag || "",
    city: node.dataset.city || "",
    text: clean(node.innerText)
  }));

  const leaders = qa("#screenLines .map-leader").map((path) => {
    const index = num(path.getAttribute("data-index"));
    const city = path.getAttribute("data-city");
    const cityGroup = city
      ? Array.from(document.querySelectorAll("#cities .city")).find((g) => g.getAttribute("data-city") === city)
      : null;
    const dotRect = rect(cityGroup ? q(".city-dot", cityGroup) : null);
    const noteNode = index != null ? qa("#map-notes .note")[index] : null;
    const tagRect = rect(noteNode ? q(".tag", noteNode) : null);
    const marker = index != null
      ? document.querySelector('#screenLines .map-leader-dot[data-index="' + index + '"]')
      : null;
    return {
      d: path.getAttribute("d") || "",
      city: city || "",
      tag: path.getAttribute("data-tag") || "",
      index,
      strokeWidth: num(path.getAttribute("stroke-width")),
      dotRadius: num(marker && marker.getAttribute("r")),
      markerCenter: marker
        ? [num(marker.getAttribute("cx")), num(marker.getAttribute("cy"))]
        : null,
      dotCenter: dotRect ? [dotRect.left + dotRect.width / 2, dotRect.top + dotRect.height / 2] : null,
      tagCenter: tagRect ? [tagRect.left + tagRect.width / 2, tagRect.top + tagRect.height / 2] : null
    };
  });

  const migration = qa("#routes .route-red").map((path) => ({
    id: num(path.getAttribute("data-route")),
    from: path.getAttribute("data-from") || "",
    to: path.getAttribute("data-to") || "",
    strokeWidth: num(path.getAttribute("stroke-width")),
    stroke: path.getAttribute("stroke") || "",
    filter: path.getAttribute("filter") || "",
    d: path.getAttribute("d") || ""
  }));

  return {
    viewport: { width: window.innerWidth, height: window.innerHeight },
    yearText: clean(q("#map-year") && q("#map-year").textContent),
    rootYear: mapEl ? mapEl.getAttribute("data-year") : null,
    mode: mapEl ? mapEl.getAttribute("data-mode") : null,
    residenceText: clean(q("#map-residence") && q("#map-residence").textContent),
    sideTitle: clean(q("#map-side-title") && q("#map-side-title").textContent),
    sideSummary: clean(q("#map-side-summary") && q("#map-side-summary").textContent),
    timelineYear: timelineEl ? timelineEl.getAttribute("data-year") : null,
    timelineFraction: timelineEl ? num(timelineEl.getAttribute("data-fraction")) : null,
    pauseText: clean(q("#map-pause") && q("#map-pause").textContent),
    map: {
      rect: rect(mapEl),
      world: worldEl ? {
        computedWidth: parseFloat(worldStyle.width),
        computedHeight: parseFloat(worldStyle.height),
        styleWidth: worldEl.style.width,
        styleHeight: worldEl.style.height,
        transform: worldEl.style.transform
      } : null,
      svg: svgEl ? {
        className: svgEl.getAttribute("class") || "",
        viewBox: svgEl.getAttribute("viewBox") || "",
        width: num(svgEl.getAttribute("width")),
        height: num(svgEl.getAttribute("height"))
      } : null,
      image: imageEl ? {
        attrSrc: imageEl.getAttribute("src") || "",
        src: imageEl.src || "",
        year: imageEl.getAttribute("data-year"),
        mapYear: imageEl.getAttribute("data-map-year"),
        opacity: num(imageStyle.opacity),
        filter: imageStyle.filter,
        mixBlendMode: imageStyle.mixBlendMode
      } : null,
      title: titleEl ? {
        rect: rect(titleEl),
        text: clean(titleEl.textContent),
        seal: clean(q(".map-seal", titleEl) && q(".map-seal", titleEl).textContent),
        left: parseFloat(titleStyle.left),
        top: parseFloat(titleStyle.top),
        width: parseFloat(titleStyle.width),
        backgroundColor: titleStyle.backgroundColor,
        borderTopWidth: parseFloat(titleStyle.borderTopWidth),
        borderLeftWidth: parseFloat(titleStyle.borderLeftWidth),
        boxShadow: titleStyle.boxShadow,
        pointerEvents: titleStyle.pointerEvents,
        zIndex: titleStyle.zIndex
      } : null,
      veilZIndex: veilStyle ? veilStyle.zIndex : null,
      side: sideEl ? {
        rect: rect(sideEl), width: parseFloat(sideStyle.width), zIndex: sideStyle.zIndex
      } : null,
      timeline: timelineEl ? {
        rect: rect(timelineEl), height: parseFloat(timelineStyle.height), zIndex: timelineStyle.zIndex
      } : null,
      screenLines: linesEl ? {
        zIndex: linesStyle.zIndex,
        viewBox: linesEl.getAttribute("viewBox") || "",
        childCount: linesEl.children.length
      } : null,
      dryBrush: filterEl ? {
        exists: true,
        turbulence: qa("feTurbulence", filterEl).length,
        displacement: qa("feDisplacementMap", filterEl).length
      } : { exists: false, turbulence: 0, displacement: 0 }
    },
    cities,
    migration,
    notes,
    cityRows,
    leaders
  };
}
"""

COLLECT_FRAME_JS = r"""
() => {
  const q = (selector) => document.querySelector(selector);
  const qa = (selector) => Array.from(document.querySelectorAll(selector));
  const attrNum = (el, name) => {
    if (!el) return null;
    const n = Number(el.getAttribute(name));
    return Number.isFinite(n) ? n : null;
  };
  const dot = q("#routes .route-dot");
  const active = q("#routes .route-active");
  const fill = q(".timeline-progress-fill");
  const fillWidth = fill ? parseFloat(fill.style.width) : null;
  const timeline = q("#map-timeline");
  return {
    now: window.__hbhTestFrameClock ? window.__hbhTestFrameClock.now() : null,
    pending: window.__hbhTestFrameClock ? window.__hbhTestFrameClock.pending() : null,
    yearText: q("#map-year") ? String(q("#map-year").textContent).trim() : "",
    rootYear: q("#map") ? q("#map").getAttribute("data-year") : null,
    mode: q("#map") ? q("#map").getAttribute("data-mode") : null,
    timelineYear: timeline ? timeline.getAttribute("data-year") : null,
    fillWidth: Number.isFinite(fillWidth) ? fillWidth : null,
    notes: qa("#map-notes .note").length,
    leaders: qa("#screenLines .map-leader").length,
    cyanTotal: qa("#routes .route-cyan").length,
    cyanCurrent: qa("#routes .route-cyan.is-current").length,
    dot: dot ? {
      r: attrNum(dot, "r"),
      strokeWidth: attrNum(dot, "stroke-width"),
      fill: dot.getAttribute("fill"),
      stroke: dot.getAttribute("stroke"),
      opacity: attrNum(dot, "opacity")
    } : null,
    active: active ? {
      strokeWidth: attrNum(active, "stroke-width"),
      stroke: active.getAttribute("stroke"),
      opacity: attrNum(active, "opacity")
    } : null
  };
}
"""


def wait_for_prologue(page):
    page.wait_for_function(
        "document.querySelectorAll('#prologue button').length > 0",
        timeout=15000,
    )


def install_manual_frame_clock(page):
    page.evaluate(MANUAL_FRAME_CLOCK_JS)


def advance_frames(page, ms):
    return page.evaluate(
        "(ms) => window.__hbhTestFrameClock.advance(ms)",
        ms,
    )


def open_isolated_page(browser, entry_url, viewport, install_clock=True):
    width, height = viewport
    context = browser.new_context(
        viewport={"width": width, "height": height},
        device_scale_factor=1,
    )
    page = context.new_page()
    page.set_default_timeout(15000)
    page.goto(entry_url, wait_until="load")
    wait_for_prologue(page)
    if install_clock:
        install_manual_frame_clock(page)
    return context, page


def enter_map(page):
    if page.locator("#map .city").count() == 0:
        button = page.locator("#prologue button", has_text="启卷").first
        button.wait_for(state="visible")
        button.click()
    page.wait_for_function(
        "document.querySelectorAll('#map .city').length === 29",
        timeout=15000,
    )


def collect_map_snapshot(page):
    return page.evaluate(COLLECT_SNAPSHOT_JS)


def collect_frame_probe(page):
    return page.evaluate(COLLECT_FRAME_JS)


def _near(actual, expected, tolerance):
    return abs(float(actual) - float(expected)) <= float(tolerance)


def _assert_filter_contract(filter_text):
    text = str(filter_text or "")
    expected = {
        "sepia": 0.52,
        "saturate": 0.58,
        "contrast": 0.72,
        "brightness": 0.92,
    }
    for name, value in expected.items():
        match = re.search(r"%s\(([-\d.]+)\)" % name, text)
        _require(
            match is not None and abs(float(match.group(1)) - value) < 1e-6,
            "base map filter %s must equal %s, got %r" % (name, value, text),
        )


def validate_city_nodes(nodes):
    _require(isinstance(nodes, list), "city node output must be a list")
    names = [str(node.get("name") or "") for node in nodes if isinstance(node, dict)]
    canonical_set = set(CANONICAL_CITIES)
    unique_names = set(names)
    duplicates = len(names) - len(unique_names)
    missing = sorted(canonical_set - unique_names)
    extra = sorted(unique_names - canonical_set)
    _require(
        len(nodes) == 29
        and duplicates == 0
        and not missing
        and not extra
        and len(unique_names) == 29,
        "city node invariant failed: total=%d canonical_unique=%d missing=%s duplicate=%d unknown=%s; expected 29 canonical cities"
        % (len(nodes), len(unique_names & canonical_set), missing, duplicates, extra),
    )
    labels = [str(node.get("labelText") or "") for node in nodes]
    _require(
        len(set(labels)) == 29 and set(labels) == canonical_set,
        "city labels must be the 29 canonical deduplicated names",
    )
    important_seen = []
    for node in nodes:
        name = node.get("name")
        _require(name in CITY_COORDS, "unknown city node: %r" % (name,))
        expected_point = CITY_COORDS[name]
        _require(
            _near(node.get("x"), expected_point[0], 0.01)
            and _near(node.get("y"), expected_point[1], 0.01),
            "city coordinate shifted for %s: (%r,%r)" % (name, node.get("x"), node.get("y")),
        )
        _require(
            node.get("cityId") == "place:" + name,
            "city id mismatch for %s: %r" % (name, node.get("cityId")),
        )
        expected_important = name in IMPORTANT_CITIES
        _require(
            bool(node.get("important")) is expected_important,
            "important flag mismatch for %s" % name,
        )
        if expected_important:
            important_seen.append(name)
            _require(
                node.get("labelFontSize") == 22
                and node.get("labelFontWeight") == 800
                and node.get("labelStrokeWidth") == 5,
                "important city label style mismatch for %s" % name,
            )
        else:
            _require(
                node.get("labelFontSize") == 15
                and node.get("labelFontWeight") == 600
                and node.get("labelStrokeWidth") == 4,
                "minor city label style mismatch for %s" % name,
            )
        _require(
            node.get("labelText") == name,
            "city label text mismatch for %s: %r" % (name, node.get("labelText")),
        )
        opacity = node.get("opacity")
        _require(
            opacity is not None and (_near(opacity, 1.0, 1e-6) or _near(opacity, 0.24, 1e-6)),
            "city opacity must be 1 or 0.24 for %s, got %r" % (name, opacity),
        )
        dot_radius = node.get("dotRadius")
        _require(
            dot_radius is not None and 4.0 - 1e-6 <= float(dot_radius) <= 13.5 + 1e-6,
            "city dot radius out of range for %s: %r" % (name, dot_radius),
        )
        _require(
            node.get("ringRadius") is not None
            and _near(node.get("ringRadius"), float(dot_radius) + 2.5, 1e-6),
            "city pulse ring radius must equal dot radius + 2.5 for %s" % name,
        )
    _require(
        len(important_seen) == 12 and set(important_seen) == set(IMPORTANT_CITIES),
        "important city set mismatch: %s" % sorted(important_seen),
    )


def validate_leader_endpoints(leaders):
    _require(isinstance(leaders, list), "leader output must be a list")
    for index, leader in enumerate(leaders):
        _require(isinstance(leader, dict), "leader %d must be an object" % index)
        match = LEADER_RE.match(str(leader.get("d") or "").strip())
        _require(match is not None, "leader %d path must be a cubic M/C path: %r" % (index, leader.get("d")))
        sx, sy, c1x, c1y, c2x, c2y, tx, ty = [float(value) for value in match.groups()]
        _require(
            leader.get("city") in CITY_COORDS,
            "leader %d city must be canonical, got %r" % (index, leader.get("city")),
        )
        _require(
            leader.get("tag") in ("地", "友", "作", "世"),
            "leader %d tag must be 地/友/作/世, got %r" % (index, leader.get("tag")),
        )
        _require(
            _near(leader.get("strokeWidth"), LEADER_STROKE, 1e-9),
            "leader %d stroke width must equal 0.8" % index,
        )
        _require(
            _near(leader.get("dotRadius"), LEADER_DOT_RADIUS, 1e-9),
            "leader %d dot radius must equal 1.7" % index,
        )
        dx = tx - sx
        expected_c1x = sx + dx * 0.42
        expected_c1y = sy
        expected_c2x = tx - max(26.0, abs(dx) * 0.30)
        expected_c2y = ty
        _require(
            _near(c1x, expected_c1x, 0.02) and _near(c1y, expected_c1y, 0.02),
            "leader %d C1 must be horizontal at (sx + dx*0.42, sy): %r vs %r"
            % (index, [c1x, c1y], [expected_c1x, expected_c1y]),
        )
        _require(
            _near(c2x, expected_c2x, 0.02) and _near(c2y, expected_c2y, 0.02),
            "leader %d C2 must enter horizontally at (tx - max(26, |dx|*0.30), ty): %r vs %r"
            % (index, [c2x, c2y], [expected_c2x, expected_c2y]),
        )
        dot_center = leader.get("dotCenter")
        tag_center = leader.get("tagCenter")
        marker_center = leader.get("markerCenter")
        _require(
            isinstance(dot_center, list)
            and len(dot_center) == 2
            and _near(sx, dot_center[0], 0.5)
            and _near(sy, dot_center[1], 0.5),
            "leader %d start endpoint must lock to city center: start=%r city=%r"
            % (index, [sx, sy], dot_center),
        )
        _require(
            isinstance(tag_center, list)
            and len(tag_center) == 2
            and _near(tx, tag_center[0], 0.5)
            and _near(ty, tag_center[1], 0.5),
            "leader %d target endpoint must lock to label centerline: target=%r tag=%r"
            % (index, [tx, ty], tag_center),
        )
        _require(
            isinstance(marker_center, list)
            and len(marker_center) == 2
            and _near(marker_center[0], sx, 0.5)
            and _near(marker_center[1], sy, 0.5),
            "leader %d city ink dot must sit on start endpoint: dot=%r start=%r"
            % (index, marker_center, [sx, sy]),
        )


def validate_map_snapshot(snapshot):
    _require(isinstance(snapshot, dict), "map snapshot must be an object")
    viewport = snapshot.get("viewport") or {}
    width = float(viewport.get("width") or 0)
    height = float(viewport.get("height") or 0)
    _require(width > 0 and height > 0, "viewport size missing: %r" % (viewport,))

    map_data = snapshot.get("map") or {}
    map_rect = map_data.get("rect") or {}
    _require(
        _near(map_rect.get("left", -1), 0, 0.75)
        and _near(map_rect.get("top", -1), 0, 0.75)
        and _near(map_rect.get("width", -1), width, 0.75)
        and _near(map_rect.get("height", -1), height, 0.75),
        "map screen must cover the full viewport without white bars: %r vs %rx%r"
        % (map_rect, width, height),
    )
    world = map_data.get("world") or {}
    _require(
        _near(world.get("computedWidth", -1), WORLD_WIDTH, 0.5)
        and _near(world.get("computedHeight", -1), WORLD_HEIGHT, 0.5),
        "world canvas must be 2400x1400: %r" % (world,),
    )
    svg_data = map_data.get("svg") or {}
    _require(
        "map" in str(svg_data.get("className") or "").split()
        and svg_data.get("viewBox") == "0 0 2400 1400"
        and svg_data.get("width") == WORLD_WIDTH
        and svg_data.get("height") == WORLD_HEIGHT,
        "map svg must share the 2400x1400 world coordinates: %r" % (svg_data,),
    )
    image = map_data.get("image") or {}
    _require(
        image.get("attrSrc") == MAP_IMAGE_ATTR
        or str(image.get("src") or "").endswith(MAP_IMAGE_SUFFIX),
        "map base image source mismatch: %r" % (image,),
    )
    _require(
        image.get("year") == "1892" and image.get("mapYear") == "1892",
        "map base image year must be 1892: %r" % (image,),
    )
    _require(
        image.get("opacity") is not None and _near(image.get("opacity"), 0.34, 1e-6),
        "map base opacity must be 0.34: %r" % (image.get("opacity"),),
    )
    _assert_filter_contract(image.get("filter"))
    _require(
        image.get("mixBlendMode") == "multiply",
        "map base mix-blend-mode must be multiply: %r" % (image.get("mixBlendMode"),),
    )
    title = map_data.get("title") or {}
    title_rect = title.get("rect") or {}
    expected_left = 44.0 if width <= 1100 else 58.0
    expected_top = 34.0 if width <= 1100 else 42.0
    _require(
        _near(title.get("left", -1), expected_left, 0.75)
        and _near(title.get("top", -1), expected_top, 0.75)
        and _near(title.get("width", -1), 265, 0.75),
        "map title geometry mismatch: left=%r top=%r width=%r"
        % (title.get("left"), title.get("top"), title.get("width")),
    )
    _require(
        title_rect.get("left", -1) >= 0
        and title_rect.get("top", -1) >= 0
        and title_rect.get("right", 1e9) <= width - SIDE_WIDTH + 0.75
        and title_rect.get("bottom", 1e9) <= height - TIMELINE_HEIGHT + 0.75,
        "map title must sit inside the map region: %r" % (title_rect,),
    )
    _require(
        title.get("backgroundColor") in ("rgba(0, 0, 0, 0)", "transparent")
        and _near(title.get("borderTopWidth", -1), 0, 1e-6)
        and _near(title.get("borderLeftWidth", -1), 0, 1e-6)
        and title.get("boxShadow") in ("none", "")
        and title.get("pointerEvents") == "none"
        and str(title.get("zIndex")) == "10",
        "map title must float without a white card or border: %r" % (title,),
    )
    _require(
        "黄宾虹" in str(title.get("text") or "")
        and "生命舆图" in str(title.get("text") or "")
        and "1865—1955" in str(title.get("text") or "")
        and title.get("seal") == "虹",
        "map title text or seal missing: %r" % (title,),
    )
    _require(
        str(map_data.get("veilZIndex")) == "7",
        "map reading veil z-index must be 7: %r" % (map_data.get("veilZIndex"),),
    )
    side = map_data.get("side") or {}
    _require(
        _near(side.get("width", -1), SIDE_WIDTH, 0.75)
        and str(side.get("zIndex")) == "25",
        "map side column must be 340px at z-index 25: %r" % (side,),
    )
    timeline = map_data.get("timeline") or {}
    _require(
        _near(timeline.get("height", -1), TIMELINE_HEIGHT, 0.75)
        and str(timeline.get("zIndex")) == "24",
        "map timeline must be 92px at z-index 24: %r" % (timeline,),
    )
    lines = map_data.get("screenLines") or {}
    _require(
        str(lines.get("zIndex")) == "29",
        "screenLines must be z-index 29: %r" % (lines,),
    )
    dry = map_data.get("dryBrush") or {}
    _require(
        dry.get("exists") is True
        and int(dry.get("turbulence") or 0) >= 1
        and int(dry.get("displacement") or 0) >= 1,
        "dry brush feTurbulence + feDisplacementMap filter missing: %r" % (dry,),
    )

    if "cities" in snapshot:
        validate_city_nodes(snapshot.get("cities"))
    if "migration" in snapshot:
        migration = snapshot.get("migration")
        _require(
            isinstance(migration, list) and len(migration) == 4,
            "migration routes must contain four segments: %r" % (migration,),
        )
        by_id = {route.get("id"): route for route in migration if isinstance(route, dict)}
        for expected in MIGRATION_ROUTES:
            route = by_id.get(expected["id"])
            _require(isinstance(route, dict), "missing migration route %d" % expected["id"])
            _require(
                route.get("from") == expected["from"]
                and route.get("to") == expected["to"]
                and _near(route.get("strokeWidth"), expected["width"], 1e-9),
                "migration route %d mismatch: %r vs %r" % (expected["id"], route, expected),
            )
            _require(
                route.get("filter") == "url(#dryBrush)",
                "migration route %d must use dry brush filter" % expected["id"],
            )
            _require(
                re.match(
                    r"^M-?\d+(?:\.\d+)? -?\d+(?:\.\d+)? Q-?\d+(?:\.\d+)? -?\d+(?:\.\d+)? -?\d+(?:\.\d+)? -?\d+(?:\.\d+)?$",
                    str(route.get("d") or "").strip(),
                )
                is not None,
                "migration route %d path must be a quadratic Bezier M/Q path" % expected["id"],
            )
    if "leaders" in snapshot:
        leaders = snapshot.get("leaders")
        notes = snapshot.get("notes")
        if isinstance(notes, list):
            _require(
                len(leaders) == len(notes),
                "leader count %d must equal visible note count %d" % (len(leaders), len(notes)),
            )
        validate_leader_endpoints(leaders)
    return True


def _parse_world_transform(transform):
    match = TRANSFORM_RE.search(str(transform or ""))
    _require(match is not None, "world transform must be translate(...) scale(...): %r" % (transform,))
    tx, ty, scale = [float(value) for value in match.groups()]
    _require(math.isfinite(tx) and math.isfinite(ty) and math.isfinite(scale), "world transform must be finite")
    _require(scale > 0, "world scale must be positive")
    return tx, ty, scale


def _expected_zoom(transform, width, height):
    _, _, scale = _parse_world_transform(transform)
    base_scale = max(width / float(WORLD_WIDTH), height / float(WORLD_HEIGHT))
    return scale / base_scale


def assert_map_b03(page, viewport=None):
    if page.locator("#map .city").count() > 0:
        entry_url = page.url.split("#", 1)[0]
        page.goto(entry_url, wait_until="load")
        wait_for_prologue(page)
    if not page.evaluate("Boolean(window.__hbhTestFrameClock)"):
        install_manual_frame_clock(page)
    enter_map(page)
    viewport_size = page.viewport_size
    if isinstance(viewport, dict):
        width = float(viewport["width"])
        height = float(viewport["height"])
    elif isinstance(viewport, (tuple, list)) and len(viewport) >= 2:
        width = float(viewport[0])
        height = float(viewport[1])
    else:
        width = float(viewport_size["width"])
        height = float(viewport_size["height"])

    snapshot = collect_map_snapshot(page)
    validate_map_snapshot(snapshot)
    _require(len(snapshot["cities"]) == 29, "B03 city DOM must render 29 unique nodes")
    _require(
        len([node for node in snapshot["cities"] if node["important"]]) == 12,
        "B03 city DOM must mark exactly 12 important cities",
    )
    _require(
        snapshot["map"]["image"]["attrSrc"] == MAP_IMAGE_ATTR,
        "B03 base map image path mismatch",
    )

    advance_frames(page, 0)
    initial = collect_frame_probe(page)
    _require(initial["now"] == 0, "manual frame clock must start at 0")
    _require(initial["pending"] >= 1, "map play loop must schedule animation frames")
    _require(
        initial["yearText"] == "1865"
        and initial["rootYear"] == "1865"
        and initial["timelineYear"] == "1865"
        and initial["mode"] == "intro",
        "B03 intro must begin frozen on 1865: %r" % initial,
    )
    _require(
        initial["fillWidth"] == 0
        and initial["notes"] == 0
        and initial["leaders"] == 0
        and initial["cyanCurrent"] == 0
        and initial["dot"] is None,
        "B03 intro must not reveal annual notes, leaders, travel lines or dot: %r" % initial,
    )

    advance_frames(page, 2999)
    at_2999 = collect_frame_probe(page)
    _require(at_2999["now"] == 2999, "frame clock did not land on 2999ms: %r" % at_2999)
    _require(
        at_2999["yearText"] == "1865"
        and at_2999["rootYear"] == "1865"
        and at_2999["timelineYear"] == "1865"
        and at_2999["mode"] == "intro",
        "B03 at 2999ms must still hold 1865 in intro: %r" % at_2999,
    )
    _require(
        at_2999["fillWidth"] == 0
        and at_2999["notes"] == 0
        and at_2999["leaders"] == 0
        and at_2999["cyanCurrent"] == 0
        and at_2999["dot"] is None,
        "B03 at 2999ms must remain completely frozen: %r" % at_2999,
    )

    advance_frames(page, 1)
    at_3000 = collect_frame_probe(page)
    _require(at_3000["now"] == 3000, "frame clock did not land on 3000ms: %r" % at_3000)
    _require(
        at_3000["yearText"] == "1865"
        and at_3000["rootYear"] == "1865"
        and at_3000["timelineYear"] == "1865"
        and at_3000["mode"] == "play",
        "B03 at 3000ms must release the hold but remain on 1865: %r" % at_3000,
    )
    _require(
        at_3000["fillWidth"] is not None and at_3000["fillWidth"] <= 0.0001
        and at_3000["notes"] == 0
        and at_3000["leaders"] == 0,
        "B03 at 3000ms must start from playhead zero: %r" % at_3000,
    )

    advance_frames(page, 1481)
    at_1866 = collect_frame_probe(page)
    _require(at_1866["now"] == 4481, "frame clock expected 4481ms: %r" % at_1866)
    _require(
        at_1866["yearText"] == "1866"
        and at_1866["rootYear"] == "1866"
        and at_1866["timelineYear"] == "1866"
        and at_1866["mode"] == "play"
        and at_1866["fillWidth"] is not None
        and at_1866["fillWidth"] > 0,
        "B03 must advance from 1865 to 1866 after the 3000ms hold: %r" % at_1866,
    )

    advance_frames(page, 16350 - 4481)
    at_travel = collect_frame_probe(page)
    _require(at_travel["now"] == 16350, "frame clock expected 16350ms: %r" % at_travel)
    _require(
        at_travel["yearText"] == "1873"
        and at_travel["rootYear"] == "1873"
        and at_travel["mode"] == "play"
        and at_travel["cyanCurrent"] >= 1,
        "B03 must reveal current-year cyan travel line during 1873 travel: %r" % at_travel,
    )
    _require(
        isinstance(at_travel["dot"], dict)
        and _near(at_travel["dot"]["r"], 5, 1e-9)
        and _near(at_travel["dot"]["strokeWidth"], 2, 1e-9)
        and isinstance(at_travel["active"], dict)
        and _near(at_travel["active"]["strokeWidth"], 2.55, 1e-9)
        and str(at_travel["active"]["stroke"]).upper() == "#2D6670",
        "B03 must show the 2.55px cyan active line and r=5 paper dot during travel: %r" % at_travel,
    )
    _require(
        at_travel["notes"] == 0 and at_travel["leaders"] == 0,
        "B03 notes must appear on arrival rather than before travel ends: %r" % at_travel,
    )

    advance_frames(page, 17740 - 16350)
    at_read = collect_frame_probe(page)
    _require(at_read["now"] == 17740, "frame clock expected 17740ms: %r" % at_read)
    _require(
        at_read["yearText"] == "1873"
        and at_read["mode"] == "play"
        and at_read["notes"] >= 1
        and at_read["leaders"] >= 1
        and at_read["leaders"] == at_read["notes"],
        "B03 read period must reveal synchronized notes and leaders: %r" % at_read,
    )
    _require(
        at_read["dot"] is None,
        "B03 travel dot must fade out when entering the reading hold: %r" % at_read,
    )
    read_snapshot = collect_map_snapshot(page)
    validate_map_snapshot(read_snapshot)

    return {
        "viewport": {"width": width, "height": height},
        "cities": len(snapshot["cities"]),
        "important": len([node for node in snapshot["cities"] if node["important"]]),
        "frames": {
            "initial": initial,
            "2999": at_2999,
            "3000": at_3000,
            "1866": at_1866,
            "travel_1873": at_travel,
            "read_1873": at_read,
        },
    }


def _timeline_box(page):
    box = page.locator("#map-timeline").bounding_box()
    _require(board_ok(box), "map timeline bounding box unavailable: %r" % (box,))
    return box


def board_ok(box):
    return (
        isinstance(box, dict)
        and float(box.get("width") or 0) > 0
        and float(box.get("height") or 0) > 0
    )


def _timeline_x_for_year(box, year):
    usable = float(box["width"]) - 56.0
    if int(year) >= YEAR_MAX:
        return float(box["x"]) + float(box["width"]) - 28.0
    return (
        float(box["x"])
        + 28.0
        + ((float(year) - YEAR_MIN) + 0.5) / float(YEAR_MAX - YEAR_MIN) * usable
    )


def _timeline_y(box):
    return float(box["y"]) + float(box["height"]) - 12.0


def click_timeline_year(page, year):
    box = _timeline_box(page)
    page.mouse.click(_timeline_x_for_year(box, year), _timeline_y(box))


def drag_timeline_to_year(page, year):
    box = _timeline_box(page)
    start_x = _timeline_x_for_year(box, 1870)
    target_x = _timeline_x_for_year(box, year)
    y = _timeline_y(box)
    page.mouse.move(start_x, y)
    page.mouse.down()
    page.mouse.move(target_x, y, steps=8)
    page.mouse.up()


def _assert_year_state(page, year, display_place):
    snapshot = collect_map_snapshot(page)
    validate_map_snapshot(snapshot)
    age = int(year) - YEAR_MIN + 1
    _require(
        snapshot["yearText"] == str(year),
        "year jump to %s failed, big year is %r" % (year, snapshot["yearText"]),
    )
    _require(
        snapshot["rootYear"] == str(year) and snapshot["timelineYear"] == str(year),
        "year attributes not synchronized for %s: root=%r timeline=%r"
        % (year, snapshot["rootYear"], snapshot["timelineYear"]),
    )
    _require(
        snapshot["residenceText"] == "定居 %s｜%d 岁" % (display_place, age),
        "residence line mismatch for %s: %r" % (year, snapshot["residenceText"]),
    )
    _require(
        snapshot["sideTitle"].startswith("%s｜" % year)
        and "全部事件" not in snapshot["sideTitle"],
        "annual side title mismatch for %s: %r" % (year, snapshot["sideTitle"]),
    )
    _require(
        len(snapshot["notes"]) > 0,
        "year %s must show annual notes" % year,
    )
    for note in snapshot["notes"]:
        _require(
            note.get("year") == int(year),
            "stale note year %r remains after jumping to %s: %r" % (note.get("year"), year, note),
        )
        _require(note.get("tag") in ("地", "友", "作", "世"), "invalid note tag: %r" % (note,))
        _require(
            note.get("height") is not None and _near(note.get("height"), NOTE_STEP_PX, 0.75),
            "annual note row must keep 76px step height: %r" % (note,),
        )
    _require(
        len(snapshot["leaders"]) == len(snapshot["notes"]),
        "annual leader count %d must match note count %d for %s"
        % (len(snapshot["leaders"]), len(snapshot["notes"]), year),
    )
    width = float(snapshot["viewport"]["width"])
    height = float(snapshot["viewport"]["height"])
    zoom = _expected_zoom(snapshot["map"]["world"]["transform"], width, height)
    _require(
        PAUSE_ZOOM_MIN - 1e-6 <= zoom <= PAUSE_ZOOM_MAX + 1e-6,
        "camera zoom out of [0.72, 2.45] for %s: %r" % (year, zoom),
    )
    return snapshot


def _display_place(name):
    return "北平" if name == "北京" else name


def _canonical_place(name, journey):
    text = str(name or "").strip()
    if not text:
        return ""
    cities = journey.get("cities") if isinstance(journey, dict) else None
    if isinstance(cities, dict) and text in cities:
        return text
    static_aliases = {
        "沪": "上海", "北平": "北京", "杭": "杭州", "西湖": "杭州",
        "徽州": "歙县", "潭渡": "歙县", "穗": "广州", "广东": "广州",
        "金陵": "南京", "栖霞山": "南京", "苏": "苏州", "福建": "福州",
    }
    if text in static_aliases:
        return static_aliases[text]
    if isinstance(cities, dict):
        for city_name, row in cities.items():
            aliases = row.get("aliases") if isinstance(row, dict) else None
            if isinstance(aliases, list) and text in aliases and city_name in CANONICAL_CITIES:
                return city_name
    return text


def _assert_city_source_rows(city, rows, journey):
    expected_texts = set()
    for travel in journey.get("travels", []):
        if not isinstance(travel, dict):
            continue
        if _canonical_place(travel.get("place"), journey) != city:
            continue
        year = travel.get("year")
        if year is None:
            continue
        expected_texts.add("%s 年游%s。" % (int(year), _display_place(city)))
    for residence in journey.get("residences", []):
        if not isinstance(residence, dict):
            continue
        if _canonical_place(residence.get("place"), journey) != city:
            continue
        year = residence.get("year")
        if year is None:
            continue
        expected_texts.add("%s 年居%s。" % (int(year), _display_place(city)))
    for move in journey.get("moves", []):
        if not isinstance(move, dict):
            continue
        if _canonical_place(move.get("to"), journey) != city:
            continue
        year = move.get("year")
        if year is None:
            continue
        origin = _canonical_place(move.get("from"), journey) or "金华"
        expected_texts.add(
            "%s 年自%s迁居%s。" % (int(year), _display_place(origin), _display_place(city))
        )
    row_texts = [str(row.get("text") or "") for row in rows]
    for expected in sorted(expected_texts):
        _require(
            any(expected in text for text in row_texts),
            "city %s history is missing source record %r" % (city, expected),
        )


def _assert_city_history(snapshot, city, journey):
    _require(
        snapshot["sideTitle"] == "%s｜全部事件" % city,
        "city side title mismatch: %r" % (snapshot["sideTitle"],),
    )
    rows = snapshot["cityRows"]
    _require(len(rows) > 0, "city %s must list all events" % city)
    _require(
        len(snapshot["notes"]) == 0,
        "city mode must clear annual note cards for %s" % city,
    )
    _require(
        len(snapshot["leaders"]) == 0
        and snapshot["map"]["screenLines"]["childCount"] == 0,
        "city mode must clear all annual leaders for %s" % city,
    )
    years = []
    keys = set()
    for row in rows:
        _require(row.get("city") == city, "city row belongs to %r not %s" % (row.get("city"), city))
        _require(row.get("tag") in ("地", "友", "作", "世"), "city row tag invalid: %r" % (row,))
        year = row.get("year")
        _require(
            isinstance(year, int) and YEAR_MIN <= year <= YEAR_MAX,
            "city row year invalid: %r" % (row,),
        )
        years.append(year)
        key = (year, row.get("tag"), row.get("text"))
        _require(key not in keys, "duplicate city history entry: %r" % (key,))
        keys.add(key)
    _require(years == sorted(years), "city history must be sorted ascending by year")
    summary_match = re.search(r"共\s*(\d+)\s*条", snapshot["sideSummary"])
    _require(summary_match is not None, "city summary count missing: %r" % snapshot["sideSummary"])
    _require(
        int(summary_match.group(1)) == len(rows),
        "city summary count %s does not match rendered rows %d"
        % (summary_match.group(1), len(rows)),
    )
    _assert_city_source_rows(city, rows, journey)
    pulse_cities = [
        node["name"] for node in snapshot["cities"] if "pulse" in str(node.get("ringClass") or "")
    ]
    _require(
        pulse_cities == [city],
        "city mode must pulse only selected city %s, got %r" % (city, pulse_cities),
    )


def assert_takeover(page, journey=None):
    if journey is None:
        journey = json.loads(
            (PROJECT_ROOT / "data" / "life_journey.json").read_text(encoding="utf-8")
        )
    if page.locator("#map .city").count() == 0:
        if not page.evaluate("Boolean(window.__hbhTestFrameClock)"):
            install_manual_frame_clock(page)
        enter_map(page)
    pause_button = page.locator("#map-pause")
    if pause_button.inner_text().strip() == "暂停":
        pause_button.click()
    _require(
        pause_button.inner_text().strip() == "继续",
        "map must enter paused takeover state",
    )

    click_evidence = {}
    for year, _canonical, display in TAKEOVER_YEARS:
        click_timeline_year(page, year)
        snapshot = _assert_year_state(page, year, display)
        click_evidence[str(year)] = {
            "year": snapshot["yearText"],
            "residence": snapshot["residenceText"],
            "notes": len(snapshot["notes"]),
            "leaders": len(snapshot["leaders"]),
        }

    drag_evidence = {}
    for year, _canonical, display in TAKEOVER_YEARS:
        drag_timeline_to_year(page, year)
        snapshot = _assert_year_state(page, year, display)
        drag_evidence[str(year)] = {
            "year": snapshot["yearText"],
            "residence": snapshot["residenceText"],
            "notes": len(snapshot["notes"]),
            "leaders": len(snapshot["leaders"]),
        }

    click_timeline_year(page, 1937)
    before_view = _assert_year_state(page, 1937, "北平")
    before_transform = before_view["map"]["world"]["transform"]
    width = float(before_view["viewport"]["width"])
    height = float(before_view["viewport"]["height"])
    before_starts = {
        leader["index"]: LEADER_RE.match(leader["d"]).groups()[:2]
        for leader in before_view["leaders"]
    }

    page.mouse.move(width * 0.35, height * 0.32)
    page.mouse.wheel(0, -400)
    page.wait_for_timeout(50)
    zoomed = collect_map_snapshot(page)
    validate_map_snapshot(zoomed)
    zoom_transform = zoomed["map"]["world"]["transform"]
    _require(
        zoom_transform != before_transform,
        "wheel zoom must change the world transform: %r" % (zoom_transform,),
    )
    zoom_value = _expected_zoom(zoom_transform, width, height)
    _require(
        PAUSE_ZOOM_MIN - 1e-6 <= zoom_value <= PAUSE_ZOOM_MAX + 1e-6,
        "wheel zoom must stay inside [0.72, 2.45], got %r" % (zoom_value,),
    )
    zoomed_starts = {
        leader["index"]: LEADER_RE.match(leader["d"]).groups()[:2]
        for leader in zoomed["leaders"]
    }
    _require(
        zoomed_starts != before_starts,
        "wheel zoom must recalculate leader start points",
    )

    page.mouse.move(width * 0.35, height * 0.32)
    page.mouse.down()
    page.mouse.move(width * 0.42, height * 0.39, steps=5)
    page.mouse.up()
    page.wait_for_timeout(50)
    panned = collect_map_snapshot(page)
    validate_map_snapshot(panned)
    pan_transform = panned["map"]["world"]["transform"]
    _require(
        pan_transform != zoom_transform,
        "left drag pan must change the world transform: %r" % (pan_transform,),
    )
    panned_starts = {
        leader["index"]: LEADER_RE.match(leader["d"]).groups()[:2]
        for leader in panned["leaders"]
    }
    _require(
        panned_starts != zoomed_starts,
        "left drag pan must recalculate leader start points",
    )

    page.locator('#cities .city[data-city="上海"] .city-dot').dispatch_event("click")
    shanghai = collect_map_snapshot(page)
    validate_map_snapshot(shanghai)
    _assert_city_history(shanghai, "上海", journey)

    notes_box = page.locator("#map-notes")
    box = notes_box.bounding_box()
    _require(board_ok(box), "city notes box unavailable")
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + min(box["height"] / 2, 120))
    transform_before_scroll = shanghai["map"]["world"]["transform"]
    page.mouse.wheel(0, 360)
    page.wait_for_timeout(50)
    after_scroll = collect_map_snapshot(page)
    _require(
        after_scroll["map"]["world"]["transform"] == transform_before_scroll,
        "wheel inside city list must not change map zoom or pan",
    )
    _require(
        page.locator("#map-notes").evaluate("(el) => el.scrollTop") > 0,
        "wheel inside city list must scroll the list itself",
    )
    page.locator("#map-notes").focus()
    page.locator("#map-notes").evaluate("(el) => { el.scrollTop = 0; }")
    page.keyboard.press("ArrowDown")
    after_arrow = page.locator("#map-notes").evaluate("(el) => el.scrollTop")
    _require(after_arrow > 0, "ArrowDown must scroll city list")
    page.keyboard.press("PageDown")
    after_page = page.locator("#map-notes").evaluate("(el) => el.scrollTop")
    _require(after_page > after_arrow, "PageDown must scroll city list further")
    page.keyboard.press("ArrowUp")
    after_up = page.locator("#map-notes").evaluate("(el) => el.scrollTop")
    _require(after_up < after_page, "ArrowUp must scroll city list back")

    page.locator('#cities .city[data-city="黄山"] .city-label').dispatch_event("click")
    huangshan = collect_map_snapshot(page)
    validate_map_snapshot(huangshan)
    _assert_city_history(huangshan, "黄山", journey)
    _require(
        huangshan["map"]["world"]["transform"] == transform_before_scroll,
        "city list wheel scroll must preserve the map view transform",
    )

    page.locator("#map-pause").click()
    resumed = collect_map_snapshot(page)
    validate_map_snapshot(resumed)
    _require(
        "全部事件" not in resumed["sideTitle"]
        and len(resumed["cityRows"]) == 0
        and len(resumed["notes"]) > 0,
        "resume must leave city mode and restore annual records: %r" % (resumed["sideTitle"],),
    )
    _require(
        resumed["yearText"] == "1937"
        and resumed["pauseText"] == "暂停"
        and resumed["mode"] == "play",
        "resume must continue from the preserved playhead: %r" % (resumed,),
    )

    return {
        "click": click_evidence,
        "drag": drag_evidence,
        "zoom": {"zoom": zoom_value, "transform": zoom_transform},
        "pan": {"transform": pan_transform},
        "cities": {
            "上海": len(shanghai["cityRows"]),
            "黄山": len(huangshan["cityRows"]),
        },
        "leaders_locked": len(panned["leaders"]),
    }


class _BrowserMapChecks:
    map = staticmethod(assert_map_b03)
    takeover = staticmethod(assert_takeover)
    assert_takeover = staticmethod(assert_takeover)
    validate_snapshot = staticmethod(validate_map_snapshot)


W = _BrowserMapChecks()

__all__ = [
    "CANONICAL_CITIES",
    "CITY_COORDS",
    "IMPORTANT_CITIES",
    "MAP_IMAGE_ATTR",
    "MIGRATION_ROUTES",
    "MapValidationError",
    "StaticSiteServer",
    "TAKEOVER_YEARS",
    "W",
    "advance_frames",
    "assert_map_b03",
    "assert_takeover",
    "click_timeline_year",
    "collect_frame_probe",
    "collect_map_snapshot",
    "drag_timeline_to_year",
    "enter_map",
    "install_manual_frame_clock",
    "launch_browser",
    "open_isolated_page",
    "sync_playwright",
    "validate_city_nodes",
    "validate_leader_endpoints",
    "validate_map_snapshot",
]
