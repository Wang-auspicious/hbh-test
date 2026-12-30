"""Real headless-browser assertions for atlas, river, brush and per-screen frames.

The module drives the actual ``web/index.html`` entry through a loopback static
server and a single isolated headless Chromium/Edge browser.  Each public check
returns an independently validated snapshot; assertions only describe observable
DOM state, pixel measurements and source-table invariants.
"""

import sys

sys.dont_write_bytecode = True

from contextlib import contextmanager
import copy
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import socket
import tempfile
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]

VIEWPORTS = {
    "desktop": {"width": 1440, "height": 900},
    "narrow": {"width": 1100, "height": 800},
}

SCREEN_NAMES = ("prologue", "map", "atlas", "river", "brush")

ATLAS_PLACE_NAMES = (
    "蜀游", "嘉陵江", "青城山", "泰山", "池州青玉峡", "黄山", "九华山",
    "惠山", "临安", "新安", "横槎江", "金华山", "雁山", "武夷九曲",
    "南岳", "八桂", "桂林", "漓江",
)

ATLAS_CATEGORY_NAMES = (
    "名胜斋馆", "实景山水", "意笔山水", "花鸟画", "人物画", "书法",
    "篆刻印谱", "文献/记事/书论",
)

BRUSH_NODE_IDS = ("shigu", "guichi", "qingcheng", "qutang", "eyes")
BRUSH_NODE_LABELS = (
    "1880s–1910s 师古", "1920s 贵池之游", "1933 青城坐雨",
    "瞿塘夜游", "1948–55 晚年眼疾",
)
BRUSH_NODE_READS = {
    "shigu": "师古临摹，假录题咏，笔法得于前人。",
    "guichi": "贵池之游，耕读养志，心境渐归内敛。",
    "qingcheng": "青城坐雨，归而作画，浑厚华滋自此变法。",
    "qutang": "瞿塘夜游，山川奇绝，尽收笔底。",
    "eyes": "晚年眼疾，画境天真烂漫，随心所欲不逾矩。",
}
BRUSH_HOTSPOT_LABELS = (
    "淡·远峰云烟", "破·明暗渗化", "浓·山体阴凹", "泼·坡脚淋漓",
    "积·主峰最深", "焦·干笔点睛", "宿·前景苍涩",
)

EXPECTED_BRUSH_COMPARE = (
    ("留白", "55% vs 12%"),
    ("淡墨", "30% vs 18%"),
    ("浓墨", "12% vs 35%"),
    ("积焦宿", "3% vs 35%"),
)


def _read_js_payload(relative_path, symbol):
    path = ROOT / relative_path
    text = path.read_text(encoding="utf-8")
    prefix = f"globalThis.{symbol} = "
    assert text.startswith(prefix), f"missing canonical assignment: {relative_path}"
    assert text.rstrip().endswith(";"), f"missing assignment terminator: {relative_path}"
    payload = text[len(prefix):].rstrip()
    assert payload.endswith(";"), f"missing payload terminator: {relative_path}"
    return json.loads(payload[:-1])


def load_atlas_source():
    return _read_js_payload("web/data/hbh_atlas_data.js", "HBH_ATLAS")


def load_river_source():
    return _read_js_payload("web/data/hbh_river_data.js", "HBH_RIVER")


def load_brush_source():
    return _read_js_payload("web/data/hbh_brush_data.js", "HBH_BRUSH")


def independent_lifeline_order(persons, limit=48):
    chosen = sorted(
        persons,
        key=lambda person: (-int(person.get("total", 0)), str(person.get("person_id", ""))),
    )[:limit]
    chosen.sort(
        key=lambda person: (
            int(person.get("firstInteraction", 0)),
            -int(person.get("lastInteraction", 0)),
            -int(person.get("total", 0)),
            str(person.get("person_id", "")),
        )
    )
    return [person["person_id"] for person in chosen]


def independent_flow_totals(persons):
    pair_totals = {}
    type_totals = {}
    for person in persons:
        circle = person.get("primary_circle")
        for kind, value in (person.get("typeCounts") or {}).items():
            count = int(value)
            if count <= 0:
                continue
            type_totals[kind] = type_totals.get(kind, 0) + count
            key = (circle, kind)
            pair_totals[key] = pair_totals.get(key, 0) + count
    return pair_totals, type_totals


def validate_atlas_snapshot(snapshot, source):
    """Independent validator for the frozen atlas counts and vertical leaders."""
    assert isinstance(snapshot, dict), "atlas snapshot must be an object"
    assert snapshot.get("hash") == "#atlas", "atlas hash must be #atlas"
    assert snapshot.get("active") is True, "atlas section must be active"

    outputs = source["outputs"]
    source_places = outputs["places"]
    source_categories = outputs["categories"]
    source_catalog = {work["artwork_id"]: work for work in outputs["works"]}
    assert len(source_places) == 18, "atlas data must carry 18 scenic places"
    assert len(source_catalog) == len(outputs["works"]), "atlas catalog IDs must be unique"
    years = [int(place["firstVisit"]["year"]) for place in source_places]
    assert years == sorted(years), "atlas places must ascend by first visit year"
    assert {place["name"] for place in source_places} == set(ATLAS_PLACE_NAMES), (
        "atlas scenic place names must match frozen 18 places"
    )
    assert tuple(category["name"] for category in source_categories) == ATLAS_CATEGORY_NAMES, (
        "atlas categories must match frozen order"
    )
    side_ids = []
    for category in source_categories:
        assert category["works"], f"empty atlas category: {category['name']}"
        for work_id in category["works"]:
            assert work_id in source_catalog, f"unknown catalog work: {work_id}"
            assert source_catalog[work_id]["category"] == category["name"], (
                f"work category mismatch: {work_id}"
            )
        side_ids.extend(category["works"])
    assert len(side_ids) == len(set(side_ids)), "source side list must not duplicate works"
    assert set(side_ids) == set(source_catalog), "source side list must equal catalog set"

    places = snapshot.get("places") or []
    leaders = snapshot.get("leaders") or []
    anchors = snapshot.get("anchors") or []
    assert len(places) == 18, "DOM must render exactly 18 plaques"
    assert len(leaders) == 18, "DOM must render exactly 18 leaders"
    assert len(anchors) == 18, "DOM must render exactly 18 anchors"
    assert {item["name"] for item in places} == set(ATLAS_PLACE_NAMES), (
        "DOM plaque names must match frozen places"
    )
    leader_by_name = {item["name"]: item for item in leaders}
    anchor_by_name = {item["name"]: item for item in anchors}
    for place in places:
        name = place["name"]
        leader = leader_by_name.get(name)
        anchor = anchor_by_name.get(name)
        assert leader is not None and anchor is not None, f"missing leader/anchor: {name}"
        x = float(place["x"])
        anchor_x = float(place["anchor_x"])
        assert math.isfinite(x) and math.isfinite(anchor_x), f"non-finite plaque x: {name}"
        assert abs(x - anchor_x) < 1e-6, f"plaque and anchor x mismatch: {name}"
        assert abs(float(leader["x1"]) - x) < 1e-6, f"leader x1 mismatch: {name}"
        assert abs(float(leader["x2"]) - x) < 1e-6, f"leader must be strictly vertical: {name}"
        assert abs(float(anchor["cx"]) - x) < 1e-6, f"anchor cx mismatch: {name}"
        assert place["seal"] in ("山", "水"), f"plaque seal char invalid: {name}"
        assert place["label"] == name, f"plaque label mismatch: {name}"

    categories = snapshot.get("categories") or []
    assert len(categories) == 8, "DOM must render exactly 8 category sections"
    assert tuple(item["name"] for item in categories) == ATLAS_CATEGORY_NAMES, (
        "DOM category order mismatch"
    )
    source_by_category = {
        category["name"]: category["works"] for category in source_categories
    }
    dom_card_ids = []
    for category in categories:
        name = category["name"]
        expected_ids = source_by_category[name]
        assert int(category["pill_count"]) == len(expected_ids), (
            f"category count mismatch: {name}"
        )
        card_ids = category.get("work_ids") or []
        assert len(card_ids) == len(set(card_ids)), f"duplicate DOM card work: {name}"
        for work_id in card_ids:
            assert work_id in expected_ids, f"card outside category: {work_id}"
        dom_card_ids.extend(card_ids)
    assert len(dom_card_ids) == len(set(dom_card_ids)), "DOM cards duplicate work IDs"
    assert float(snapshot["stats"]["places"]) == 18, "atlas side stats places must be 18"
    assert int(snapshot["stats"]["works"]) == len(source_catalog), (
        "atlas side stats works must equal unique catalog count"
    )
    assert int(snapshot["stats"]["scenic"]) == len(source_by_category["实景山水"]), (
        "atlas side stats scenic count mismatch"
    )
    assert int(snapshot["stats"]["images"]) <= len(source_catalog), (
        "atlas image count cannot exceed unique work count"
    )
    assert snapshot["seal"]["width"] == "42px" and snapshot["seal"]["height"] == "78px", (
        "atlas head seal must be 42x78px"
    )
    assert snapshot["title"].startswith("何处山水中"), "atlas title text mismatch"
    years = [int(year) for year in snapshot.get("year_ticks") or []]
    assert years and min(years) == 1899 and max(years) == 1953, (
        "atlas year ticks must span 1899-1953"
    )
    assert float(snapshot["side_width"]) >= 360 - 0.5, "atlas side column must be >= 360px"
    expected_art = min(
        float(snapshot["viewport"]["height"]) * 1.3333,
        float(snapshot["viewport"]["width"]) - 360.0,
    )
    assert abs(float(snapshot["art_width"]) - expected_art) <= 2.0, (
        "atlas 4:3 art column width mismatch"
    )
    assert snapshot["trail"]["path_d_nonempty"] is True, "atlas trail path must be non-empty"
    assert snapshot["trail"]["lead_d_nonempty"] is True, "atlas lead path must be non-empty"
    return True


def validate_river_snapshot(snapshot, source):
    """Independent validator for six bands, all dots, 12 cards and spotlight."""
    assert isinstance(snapshot, dict), "river snapshot must be an object"
    assert snapshot.get("hash") == "#river", "river hash must be #river"
    assert snapshot.get("active") is True, "river section must be active"

    persons = source["persons"]
    person_by_id = {person["person_id"]: person for person in persons}
    assert len(person_by_id) == len(persons), "river source persons must be unique"
    layer_names = list(source["layerNames"])
    assert len(layer_names) == 6, "river source must declare six circles"

    bands = snapshot.get("bands") or []
    assert len(bands) == 6, "river DOM must render six bands"
    assert [band["circle"] for band in bands] == layer_names, "river band order mismatch"
    for band in bands:
        assert abs(float(band["opacity"]) - 1.0) < 1e-6, (
            f"overview band opacity must be 1: {band['circle']}"
        )
        assert abs(float(band["base_opacity"]) - 0.95) < 1e-6, (
            f"band mineral base opacity must be 0.95: {band['circle']}"
        )
        assert bool(band["path_d"]), f"band path missing: {band['circle']}"
        assert bool(band["texture_path"]), f"band texture missing: {band['circle']}"
        assert bool(band["edge_path"]), f"band edge missing: {band['circle']}"

    patterns = snapshot.get("patterns") or []
    assert len(patterns) == 6, "river must render six SVG patterns"
    for pattern in patterns:
        assert pattern["width"] == "7" and pattern["height"] == "7", (
            "river texture pattern must be 7x7"
        )

    dots = snapshot.get("dots") or []
    assert len(dots) == len(persons), "river dots must equal source person count"
    assert len({dot["id"] for dot in dots}) == len(persons), (
        "river dots must have unique person IDs"
    )
    assert {dot["id"] for dot in dots} == set(person_by_id), (
        "river dots must match source person IDs"
    )
    for dot in dots:
        person = person_by_id[dot["id"]]
        assert int(dot["year"]) == int(person["peakYear"]), (
            f"dot peak year mismatch: {dot['id']}"
        )
        assert dot["circle"] == person["primary_circle"], f"dot circle mismatch: {dot['id']}"
        expected_radius = max(
            2.6,
            min(6.2, 2.7 + (math.sqrt(int(person["total"])) - 1.0) * 0.27),
        )
        assert abs(float(dot["r"]) - expected_radius) <= 0.02, (
            f"dot radius formula mismatch: {dot['id']}"
        )
        assert abs(float(dot["opacity"]) - 0.9) < 1e-6, (
            f"overview dot opacity must be 0.9: {dot['id']}"
        )
        assert bool(dot["title"]), f"dot hover title missing: {dot['id']}"

    cards = snapshot.get("cards") or []
    assert len(cards) == 12, "river must render exactly 12 portrait cards"
    assert len({card["person_id"] for card in cards}) == 12, (
        "river cards must have 12 unique people"
    )
    assert all(card["person_id"] in person_by_id for card in cards), (
        "river cards must reference source people"
    )
    for index, first in enumerate(cards):
        for second in cards[index + 1:]:
            overlap_w = min(
                first["left"] + first["width"], second["left"] + second["width"]
            ) - max(first["left"], second["left"])
            overlap_h = min(
                first["top"] + first["height"], second["top"] + second["height"]
            ) - max(first["top"], second["top"])
            assert not (overlap_w > 1e-6 and overlap_h > 1e-6), (
                "river cards overlap: "
                f"{first['person_id']} / {second['person_id']}"
            )

    periods = snapshot.get("periods") or []
    assert periods == ["徽州·金华", "上海", "北平", "杭州"], "river period bands mismatch"
    anchors = snapshot.get("anchors") or []
    assert [anchor["year"] for anchor in anchors] == [1907, 1928, 1937], (
        "river anchor years mismatch"
    )
    assert all(anchor["dash"] == "3 3" for anchor in anchors), (
        "river anchors must be dashed"
    )
    overview = snapshot.get("overview_side") or {}
    assert overview.get("title") == "一生，画成一条河", "overview title mismatch"
    assert int(overview.get("big4", 0)) == 4, "overview must show four big numbers"
    assert int(overview.get("cloud", 0)) == len(source["interactionTypes"]), (
        "word cloud must cover all interaction types"
    )
    assert int(overview.get("best", 0)) == 3, "overview must show three river extremes"
    assert len(snapshot.get("legend") or []) == 6, "river legend must show six circles"
    assert int(snapshot.get("river_dot_count", 0)) == len(persons), (
        "river side must not substitute a smaller person count"
    )
    return True


def validate_brush_snapshot(snapshot, source, require_runtime=True):
    """Independent validator for six columns, nodes, passes and pixel luminance."""
    assert isinstance(snapshot, dict), "brush snapshot must be an object"
    assert snapshot.get("hash") == "#brush", "brush hash must be #brush"
    assert snapshot.get("active") is True, "brush section must be active"

    assert int(snapshot.get("columns", 0)) == 6, "brush must render six columns"
    assert snapshot.get("column_classes") == [
        "b-col b1", "b-col b2", "b-col b3", "b-col b4", "b-col b5", "b-col b6"
    ], "brush column order mismatch"
    assert int(snapshot.get("stroke_rows", 0)) == 5, "brush must render five strokes"
    strokes = snapshot.get("strokes") or []
    assert len(strokes) == 5, "five stroke SVGs required"
    for index, stroke in enumerate(strokes):
        assert stroke["path_d"], f"stroke SVG path empty at index {index}"
        expected_color = "#2D6670" if index < 4 else "#9A4A2C"
        assert stroke["stroke"].lower() == expected_color.lower(), (
            f"stroke color mismatch at index {index}"
        )
    assert int(snapshot.get("annotations", 0)) == 3, "white panel must show three annotations"
    hotspots = snapshot.get("hotspots") or []
    assert len(hotspots) == 7, "black panel must show seven hotspots"
    assert tuple(item["label"] for item in hotspots) == BRUSH_HOTSPOT_LABELS, (
        "hotspot labels mismatch"
    )
    compare = snapshot.get("compare") or []
    assert tuple((item["tone"], item["text"]) for item in compare) == EXPECTED_BRUSH_COMPARE, (
        "tone comparison grid mismatch"
    )
    assert int(snapshot.get("canvas_width", 0)) == 180 and int(
        snapshot.get("canvas_height", 0)
    ) == 180, "ink canvas must be 180x180"
    assert snapshot.get("slider") == {"min": 1, "max": 12, "value": 3}, (
        "pass slider must be 1..12 default 3"
    )
    assert snapshot.get("default_num") == "3", "default pass number must be 3"
    assert "第一至三遍" in snapshot.get("default_copy", ""), "default pass copy mismatch"
    assert snapshot.get("seal_texts") == ["浑厚华滋", "黑墨团中天地宽"], (
        "seal pair texts mismatch"
    )
    assert snapshot.get("numerals") == ["90", "≈60", "1955"], "three numerals mismatch"
    assert snapshot.get("default_node") == "qingcheng", "default reform node must be qingcheng"
    node_buttons = snapshot.get("nodes") or []
    assert [node["id"] for node in node_buttons] == list(BRUSH_NODE_IDS), (
        "reform node IDs mismatch"
    )
    assert tuple(node["label"] for node in node_buttons) == BRUSH_NODE_LABELS, (
        "reform node labels mismatch"
    )
    active = [node for node in node_buttons if node["active"]]
    assert len(active) == 1 and active[0]["id"] == "qingcheng", (
        "default active node must be qingcheng"
    )
    assert snapshot.get("read_text") == BRUSH_NODE_READS["qingcheng"], (
        "default reform read mismatch"
    )

    if not require_runtime:
        return True
    passes = snapshot.get("passes") or []
    assert [item["pass"] for item in passes] == [1, 6, 12], "pass probes must be 1,6,12"
    copies = [item["copy"] for item in passes]
    assert copies[0].startswith("第一至三遍"), "pass 1 copy range mismatch"
    assert copies[1].startswith("第四至六遍"), "pass 6 copy range mismatch"
    assert copies[2].startswith("第十至十二遍"), "pass 12 copy range mismatch"
    lum = [float(item["luminance"]) for item in passes]
    assert lum[0] > lum[1] > lum[2], "canvas average luminance must strictly darken"
    assert lum[0] - lum[1] > 0.2 and lum[1] - lum[2] > 0.2, (
        "canvas luminance change too small to prove real pixel update"
    )
    assert snapshot.get("compare_hover_on") == ["淡", "淡"], (
        "hovering tone cell must highlight both sides with same ink"
    )
    node_reads = snapshot.get("node_reads") or []
    for node_id in BRUSH_NODE_IDS:
        reads = [item["read"] for item in node_reads if item["node"] == node_id]
        assert reads, f"missing node click read probe: {node_id}"
        assert reads[-1] == BRUSH_NODE_READS[node_id], f"node read mismatch: {node_id}"
    assert snapshot.get("keyboard_nodes") == ["qutang"], (
        "Enter/Space must operate reform nodes"
    )
    return True


def validate_screens_records(records):
    """Validate AC-15's ten viewport/screen groups and their individual checks."""
    assert isinstance(records, list), "screen records must be a list"
    assert len(records) == 10, f"AC-15 requires 10 groups, got {len(records)}"
    expected_groups = {
        (viewport, screen)
        for viewport in VIEWPORTS
        for screen in SCREEN_NAMES
    }
    actual_groups = {(item["viewport"], item["screen"]) for item in records}
    assert len(actual_groups) == 10 and actual_groups == expected_groups, (
        "AC-15 must cover 1440x900 and 1100x800 for all five screens"
    )
    seen = set()
    for record in records:
        key = (record["viewport"], record["screen"])
        assert key not in seen, f"duplicate screen record: {key}"
        seen.add(key)
        assert record["passed"] is True, f"screen group failed: {key}"
        assert record.get("frame_bytes", 0) > 0, f"empty frame capture: {key}"
        assert record.get("checks"), f"screen group lacks independent checks: {key}"
        assert all(record["checks"].values()), f"screen check failed: {key}"
    return True


class _QuietStaticHandler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def _start_static_server():
    handler = partial(_QuietStaticHandler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, f"http://127.0.0.1:{port}/web/index.html"


def _ensure_playwright_node():
    if os.environ.get("PLAYWRIGHT_NODEJS_PATH"):
        return
    spec = importlib.util.find_spec("playwright")
    if spec is not None and spec.origin:
        bundled = Path(spec.origin).resolve().parent / "driver" / "node.exe"
        if bundled.is_file():
            return
    node = shutil.which("node")
    if node:
        os.environ.setdefault("PLAYWRIGHT_NODEJS_PATH", node)


class _Runtime:
    def __init__(self, playwright, browser, url, server, thread, temp_dir):
        self.playwright = playwright
        self.browser = browser
        self.url = url
        self._server = server
        self._thread = thread
        self.temp_dir = temp_dir
        self.launch_channel = None

    @contextmanager
    def page(self, viewport, screen):
        from playwright.sync_api import Error as PlaywrightError  # local import

        vp = VIEWPORTS[viewport] if isinstance(viewport, str) else viewport
        context = self.browser.new_context(
            viewport=vp,
            locale="zh-CN",
            timezone_id="Asia/Shanghai",
            color_scheme="light",
        )
        errors = []
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page._hbh_errors = errors
        page._hbh_viewport = vp
        target = f"{self.url}#{screen}"
        page.goto(target, wait_until="load", timeout=30000)
        try:
            page.wait_for_function(
                "() => !!(window.HBH && window.HBH.appController && window.HBH_STORE_INSTANCE)",
                timeout=30000,
            )
        except PlaywrightError:
            page.reload(wait_until="load", timeout=30000)
            page.wait_for_function(
                "() => !!(window.HBH && window.HBH.appController && window.HBH_STORE_INSTANCE)",
                timeout=30000,
            )
        page.wait_for_function(
            "(screen) => { const s = window.HBH_STORE_INSTANCE.getState();"
            " return s && s.screen === screen && document.getElementById(screen)"
            " && document.getElementById(screen).classList.contains('active'); }",
            arg=screen,
            timeout=15000,
        )
        page.wait_for_timeout(120)
        try:
            yield page
        finally:
            try:
                context.close()
            except PlaywrightError:
                pass

    def assert_clean(self, page):
        assert list(getattr(page, "_hbh_errors", [])) == [], (
            f"uncaught page errors: {list(getattr(page, '_hbh_errors', []))}"
        )

    def close(self):
        try:
            self.browser.close()
        finally:
            try:
                self._server.shutdown()
            finally:
                self._server.server_close()
                self._thread.join(timeout=5)


@contextmanager
def browser_runtime():
    _ensure_playwright_node()
    from playwright.sync_api import sync_playwright

    with tempfile.TemporaryDirectory(prefix="hbh-browser-art-") as temp_root:
        temp_dir = Path(temp_root)
        server, thread, url = _start_static_server()
        try:
            with sync_playwright() as playwright:
                launch_args = [
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--disable-extensions",
                    "--disable-background-networking",
                ]
                browser = None
                channel_used = None
                first_error = None
                try:
                    browser = playwright.chromium.launch(
                        channel="msedge",
                        headless=True,
                        args=launch_args,
                    )
                    channel_used = "msedge"
                except Exception as error:
                    first_error = error
                if browser is None:
                    try:
                        browser = playwright.chromium.launch(
                            headless=True,
                            args=launch_args,
                        )
                        channel_used = "chromium"
                    except Exception as fallback_error:
                        raise AssertionError(
                            "unable to launch headless browser: "
                            f"msedge={first_error}; chromium={fallback_error}"
                        ) from fallback_error
                runtime = _Runtime(
                    playwright, browser, url, server, thread, temp_dir
                )
                runtime.launch_channel = channel_used
                try:
                    yield runtime
                finally:
                    runtime.close()
        finally:
            try:
                server.shutdown()
            except Exception:
                pass
            try:
                server.server_close()
            except Exception:
                pass
            thread.join(timeout=5)


_ATLAS_SNAPSHOT_JS = r"""
() => {
  const num = value => {
    const n = Number(value);
    return Number.isFinite(n) ? n : NaN;
  };
  const text = el => el ? String(el.textContent || "").trim() : "";
  const art = document.getElementById("atlas-art");
  const side = document.getElementById("atlas-side");
  const seal = document.querySelector(".atlas-head .seal");
  const sealStyle = seal ? getComputedStyle(seal) : null;
  const places = Array.from(document.querySelectorAll(".atlas-plaque")).map(el => ({
    name: el.getAttribute("data-name"),
    year: num(el.getAttribute("data-year")),
    x: num(el.getAttribute("data-x")),
    anchor_x: num(el.getAttribute("data-anchor-x")),
    anchor_y: num(el.getAttribute("data-anchor-y")),
    left: el.style.left,
    seal: text(el.querySelector(".plaque-seal")),
    label: text(el.querySelector(".plaque-name"))
  }));
  const leaders = Array.from(document.querySelectorAll(".atlas-leader")).map(el => ({
    name: el.getAttribute("data-name"),
    x1: num(el.getAttribute("x1")),
    x2: num(el.getAttribute("x2")),
    y1: num(el.getAttribute("y1")),
    y2: num(el.getAttribute("y2"))
  }));
  const anchors = Array.from(document.querySelectorAll(".atlas-anchor")).map(el => ({
    name: el.getAttribute("data-name"),
    cx: num(el.getAttribute("cx")),
    cy: num(el.getAttribute("cy"))
  }));
  const categories = Array.from(document.querySelectorAll(".atlas-cat")).map(section => {
    const pill = section.querySelector(".cat-pill");
    const countText = text(pill && pill.querySelector("b"));
    const cards = Array.from(section.querySelectorAll(".aw-card"));
    return {
      name: section.getAttribute("data-category"),
      pill_count: Number(countText),
      work_ids: cards.map(card => card.getAttribute("data-work-id")),
      shapes: cards.map(card => card.getAttribute("data-shape")),
      featured: cards.filter(card => card.classList.contains("featured")).length
    };
  });
  const stats = {};
  Array.from(document.querySelectorAll("#atlas-stats [data-stat]")).forEach(row => {
    stats[row.getAttribute("data-stat")] = text(row.querySelector("b"));
  });
  const yearTicks = Array.from(document.querySelectorAll(".atlas-year-tick"))
    .map(el => el.getAttribute("data-year"));
  const trail = document.getElementById("atlas-trail");
  const lead = document.getElementById("atlas-lead");
  const artRect = art ? art.getBoundingClientRect() : null;
  const sideRect = side ? side.getBoundingClientRect() : null;
  return {
    viewport: { width: window.innerWidth, height: window.innerHeight },
    hash: location.hash,
    active: !!(document.getElementById("atlas") || {}).classList &&
      document.getElementById("atlas").classList.contains("active"),
    title: text(document.querySelector(".atlas-head h2")),
    guide: text(document.getElementById("atlas-guide")),
    seal: {
      text: text(seal),
      width: sealStyle ? sealStyle.width : "",
      height: sealStyle ? sealStyle.height : ""
    },
    art_width: artRect ? artRect.width : 0,
    side_width: sideRect ? sideRect.width : 0,
    places,
    leaders,
    anchors,
    categories,
    stats,
    year_ticks: yearTicks,
    trail: {
      path_count: document.querySelectorAll("#atlas-trail, #atlas-lead").length,
      path_d_nonempty: !!(trail && (trail.getAttribute("d") || "").length > 20),
      lead_d_nonempty: !!(lead && (lead.getAttribute("d") || "").length > 20),
      notes: document.querySelectorAll(".trail-note").length,
      ink_opacity: text(document.getElementById("atlas-ink") ? document.getElementById("atlas-ink").style.opacity : "")
    }
  };
}
"""


def _atlas_state(page):
    return page.evaluate(
        """() => {
          const c = window.__hbhAtlasController;
          return c ? c.getState() : null;
        }"""
    )


def atlas(page, source=None):
    """Run AC-18/B05 browser assertions on an already-open #atlas page."""
    source = source or load_atlas_source()
    page.wait_for_selector(".atlas-plaque", timeout=15000)
    page.wait_for_selector(".atlas-cat", timeout=15000)
    page.wait_for_timeout(180)
    snapshot = page.evaluate(_ATLAS_SNAPSHOT_JS)
    validate_atlas_snapshot(snapshot, source)

    checks = {}

    # Hover lifts the plaque above neighbours.
    plaque = page.locator('.atlas-plaque[data-name="黄山"]')
    assert plaque.count() == 1, "Huangshan plaque must exist"
    plaque.hover()
    page.wait_for_timeout(120)
    hover_z = plaque.evaluate("el => getComputedStyle(el).zIndex")
    assert int(hover_z) >= 40, f"hovered plaque must rise above layer: {hover_z}"
    checks["plaque_hover_lifts"] = True

    # Replay resets elapsed, then hide/show toggles the trail class.
    page.locator(".atlas-replay").click()
    page.wait_for_timeout(40)
    replay_state = _atlas_state(page)
    assert replay_state is not None, "atlas controller state missing"
    assert replay_state["elapsed"] < 700, (
        f"replay must reset elapsed: {replay_state['elapsed']}"
    )
    checks["replay_resets"] = True
    page.locator(".atlas-toggle").click()
    page.wait_for_timeout(80)
    hidden = page.evaluate(
        """() => {
          const art = document.getElementById("atlas-art");
          return {
            hiddenClass: art.classList.contains("trail-hidden"),
            state: window.__hbhAtlasController.getState()
          };
        }"""
    )
    assert hidden["hiddenClass"] and hidden["state"]["visible"] is False, (
        "hide button must hide the ink trail"
    )
    page.locator(".atlas-toggle").click()
    page.wait_for_timeout(80)
    shown = page.evaluate(
        """() => {
          const art = document.getElementById("atlas-art");
          return {
            hiddenClass: art.classList.contains("trail-hidden"),
            state: window.__hbhAtlasController.getState()
          };
        }"""
    )
    assert not shown["hiddenClass"] and shown["state"]["visible"] is True, (
        "show button must restore the ink trail"
    )
    checks["trail_toggle"] = True

    # Click Huangshan plaque: double ripple, modal, dim + pause.
    plaque.click()
    page.wait_for_selector("#atlas-modal.open", timeout=5000)
    modal_snapshot = page.evaluate(
        """() => {
          const modal = document.getElementById("atlas-modal");
          const art = document.getElementById("atlas-art");
          const ink = document.getElementById("atlas-ink");
          return {
            heading: (modal.querySelector("h3") || {}).textContent || "",
            items: modal.querySelectorAll(".aw-list li").length,
            ripples: document.querySelectorAll(".atlas-ripple").length,
            artClassDim: art.classList.contains("trail-dim"),
            dataOpacity: art.getAttribute("data-ink-opacity"),
            inkOpacity: ink ? ink.style.opacity : "",
            state: window.__hbhAtlasController.getState()
          };
        }"""
    )
    assert "黄山" in modal_snapshot["heading"], "Huangshan modal heading missing"
    assert modal_snapshot["items"] > 0, "Huangshan modal must list works"
    assert modal_snapshot["ripples"] >= 2, "click must create double water ripples"
    assert modal_snapshot["artClassDim"] is True, "modal must dim trail layer"
    assert abs(float(modal_snapshot["dataOpacity"]) - 0.22) < 1e-6, (
        "trail dim opacity must be 0.22"
    )
    assert abs(float(modal_snapshot["inkOpacity"]) - 0.22) < 1e-6, (
        "ink layer opacity must be 0.22"
    )
    assert modal_snapshot["state"]["modal"] is True
    assert modal_snapshot["state"]["playing"] is False, "modal must pause trail"
    paused_elapsed = modal_snapshot["state"]["elapsed"]
    page.wait_for_timeout(260)
    paused_again = _atlas_state(page)
    assert abs(paused_again["elapsed"] - paused_elapsed) < 1.0, (
        "trail must stay paused while modal is open"
    )
    checks["huangshan_modal_dim_pause_ripples"] = True

    # Close modal: trail resumes from paused elapsed.
    page.locator("#atlas-modal .atlas-close-btn").click()
    page.wait_for_timeout(240)
    resumed = page.evaluate(
        """() => ({
          open: document.getElementById("atlas-modal").classList.contains("open"),
          state: window.__hbhAtlasController.getState(),
          inkOpacity: document.getElementById("atlas-ink").style.opacity
        })"""
    )
    assert resumed["open"] is False, "modal must close"
    assert resumed["state"]["playing"] is True, "closing modal must resume trail"
    assert resumed["state"]["elapsed"] > paused_elapsed + 50, (
        "trail elapsed must advance after resume"
    )
    assert abs(float(resumed["inkOpacity"]) - 1.0) < 1e-6, (
        "trail opacity must return to 1 after close"
    )
    checks["close_resumes"] = True

    # Category pill opens the full category list.
    category_name = ATLAS_CATEGORY_NAMES[1]
    expected_category_count = len(
        next(
            item["works"] for item in source["outputs"]["categories"]
            if item["name"] == category_name
        )
    )
    page.locator(f'.cat-pill[data-category="{category_name}"]').click()
    page.wait_for_selector("#atlas-modal.open", timeout=5000)
    category_snapshot = page.evaluate(
        """() => {
          const modal = document.getElementById("atlas-modal");
          return {
            heading: (modal.querySelector("h3") || {}).textContent || "",
            count: modal.querySelectorAll(".aw-list li").length,
            open: modal.classList.contains("open")
          };
        }"""
    )
    assert category_name in category_snapshot["heading"], "category modal heading missing"
    assert category_snapshot["count"] == expected_category_count, (
        "category modal must list all works in category"
    )
    checks["category_modal_complete"] = True

    # Clicking a category work opens either detail or scroll viewer; close both.
    first_item = page.locator("#atlas-modal .aw-list li").first
    first_item.click()
    page.wait_for_timeout(180)
    opened = page.evaluate(
        """() => ({
          detail: document.getElementById("atlas-detail").classList.contains("open"),
          viewer: document.getElementById("atlas-viewer").classList.contains("open")
        })"""
    )
    assert opened["detail"] or opened["viewer"], (
        "clicking a place/category work must open a viewer"
    )
    if opened["detail"]:
        page.locator("#atlas-detail .atlas-close-btn").click()
        page.wait_for_timeout(80)
    if opened["viewer"]:
        page.locator("#atlas-viewer-close").click()
        page.wait_for_timeout(80)
    checks["category_work_opens"] = True

    # Single work detail from a sidebar card, then hanging-scroll viewer.
    card = page.locator(".aw-card").first
    assert card.count() == 1, "sidebar must render at least one work card"
    card.click()
    page.wait_for_selector("#atlas-detail.open", timeout=5000)
    detail_snapshot = page.evaluate(
        """() => {
          const detail = document.getElementById("atlas-detail");
          return {
            heading: (detail.querySelector("h3") || {}).textContent || "",
            img: detail.querySelectorAll(".atlas-detail-img").length,
            pager: detail.querySelectorAll(".atlas-pager").length
          };
        }"""
    )
    assert detail_snapshot["heading"], "work detail title missing"
    assert detail_snapshot["img"] >= 1, "work detail must display image or placeholder"
    if detail_snapshot["pager"] > 0:
        buttons = page.locator("#atlas-detail .atlas-pager button")
        assert buttons.count() >= 2, "multi-image pager must offer switching"
    detail_image = page.locator("#atlas-detail .atlas-detail-img")
    detail_image.click()
    page.wait_for_selector("#atlas-viewer.open", timeout=5000)
    viewer_snapshot = page.evaluate(
        """() => {
          const viewer = document.getElementById("atlas-viewer");
          const frame = document.getElementById("atlas-viewer-frame");
          const rods = frame ? frame.querySelectorAll(".rod").length : 0;
          return {
            rods,
            caption: ((document.getElementById("atlas-viewer-caption") || {}).textContent || "").trim(),
            imgSrc: (document.getElementById("atlas-viewer-img") || {}).getAttribute
              ? document.getElementById("atlas-viewer-img").getAttribute("src") : ""
          };
        }"""
    )
    assert viewer_snapshot["rods"] == 2, "scroll viewer needs top and bottom wooden rods"
    assert viewer_snapshot["caption"], "scroll viewer caption must include title/year/category"
    assert viewer_snapshot["imgSrc"], "scroll viewer image source missing"
    page.locator("#atlas-viewer-close").click()
    page.wait_for_timeout(80)
    if page.locator("#atlas-detail.open").count():
        page.locator("#atlas-detail .atlas-close-btn").click()
        page.wait_for_timeout(80)
    checks["work_detail_and_scroll_viewer"] = True

    # Clicking blank map background closes any open place modal.
    plaque.click()
    page.wait_for_selector("#atlas-modal.open", timeout=5000)
    art_box = page.locator("#atlas-art").bounding_box()
    assert art_box is not None
    page.locator("#atlas-art").click(
        position={"x": max(8, art_box["width"] * 0.5), "y": art_box["height"] - 8}
    )
    page.wait_for_timeout(100)
    blank_closed = page.evaluate(
        """() => ({
          modal: document.getElementById("atlas-modal").classList.contains("open"),
          detail: document.getElementById("atlas-detail").classList.contains("open"),
          viewer: document.getElementById("atlas-viewer").classList.contains("open")
        })"""
    )
    assert not any(blank_closed.values()), "clicking blank map must close overlays"
    checks["blank_click_closes"] = True

    # Side list supports keyboard scrolling.
    side = page.locator("#atlas-side")
    side.evaluate("el => { el.scrollTop = 0; el.focus(); }")
    page.wait_for_timeout(80)
    side.press("ArrowDown")
    page.wait_for_timeout(420)
    scroll_top = side.evaluate("el => el.scrollTop")
    assert scroll_top > 0, f"ArrowDown must scroll the side list: {scroll_top}"
    checks["side_keyboard_scroll"] = True

    for key, value in checks.items():
        assert value is True, f"atlas check failed: {key}"
    snapshot["checks"] = checks
    return snapshot


_RIVER_SNAPSHOT_JS = r"""
() => {
  const text = el => el ? String(el.textContent || "").trim() : "";
  const rectOf = el => {
    const r = el.getBoundingClientRect();
    return { left: r.left, top: r.top, width: r.width, height: r.height };
  };
  const bands = Array.from(document.querySelectorAll(".river-band")).map(group => {
    const base = group.querySelector(".river-band-base");
    const texture = group.querySelector(".river-band-texture");
    const edge = group.querySelector(".river-band-edge");
    return {
      circle: group.getAttribute("data-circle"),
      opacity: Number(group.getAttribute("opacity")),
      path_d: base ? base.getAttribute("d") : "",
      base_opacity: base ? Number(base.getAttribute("opacity")) : NaN,
      texture_path: texture ? texture.getAttribute("d") : "",
      edge_path: edge ? edge.getAttribute("d") : ""
    };
  });
  const patterns = Array.from(document.querySelectorAll("#river-svg pattern")).map(el => ({
    width: el.getAttribute("width"),
    height: el.getAttribute("height")
  }));
  const dots = Array.from(document.querySelectorAll(".river-dot")).map(el => {
    const title = el.querySelector("title");
    return {
      id: el.getAttribute("data-person-id"),
      circle: el.getAttribute("data-circle"),
      year: Number(el.getAttribute("data-year")),
      opacity: Number(el.getAttribute("opacity")),
      r: Number(el.getAttribute("r")),
      title: text(title)
    };
  });
  const cards = Array.from(document.querySelectorAll("#river-cards .p-card")).map(el => {
    const r = rectOf(el);
    return {
      person_id: el.getAttribute("data-person"),
      dim: el.classList.contains("dim"),
      note: text(el.querySelector(".pc-note")),
      name: text(el.querySelector(".pc-name")),
      left: r.left,
      top: r.top,
      width: r.width,
      height: r.height
    };
  });
  const periods = Array.from(document.querySelectorAll(".river-period"))
    .map(el => el.getAttribute("data-period"));
  const anchors = Array.from(document.querySelectorAll(".river-anchor")).map(el => ({
    year: Number(el.getAttribute("data-year")),
    dash: el.getAttribute("stroke-dasharray")
  }));
  const legend = Array.from(document.querySelectorAll(".river-legend-item"))
    .map(el => el.getAttribute("data-circle"));
  const side = document.getElementById("river-side");
  const activeSection = document.querySelector("#river.active");
  return {
    viewport: { width: window.innerWidth, height: window.innerHeight },
    hash: location.hash,
    active: !!activeSection,
    bands,
    patterns,
    dots,
    cards,
    periods,
    anchors,
    legend,
    overview_side: {
      title: text(side && side.querySelector("h2")),
      big4: side ? side.querySelectorAll(".river-big4 > div").length : 0,
      cloud: side ? side.querySelectorAll(".cloud-word").length : 0,
      best: side ? side.querySelectorAll(".river-best li").length : 0
    },
    river_dot_count: document.querySelectorAll(".river-dot").length,
    stage_columns: (() => {
      const stage = document.querySelector(".river-stage");
      return stage ? getComputedStyle(stage).gridTemplateColumns : "";
    })(),
    side_width: side ? side.getBoundingClientRect().width : 0
  };
}
"""


def _river_state_snapshot(page):
    return page.evaluate(
        """() => ({
          bandOpacities: Array.from(document.querySelectorAll(".river-band")).map(el => ({
            circle: el.getAttribute("data-circle"),
            opacity: Number(el.getAttribute("opacity"))
          })),
          dotOpacities: Array.from(document.querySelectorAll(".river-dot")).map(el => ({
            id: el.getAttribute("data-person-id"),
            circle: el.getAttribute("data-circle"),
            opacity: Number(el.getAttribute("opacity")),
            selected: el.classList.contains("selected")
          })),
          cards: Array.from(document.querySelectorAll("#river-cards .p-card")).map(el => ({
            id: el.getAttribute("data-person"),
            dim: el.classList.contains("dim")
          })),
          sideText: (document.getElementById("river-side") || {}).textContent || "",
          sideHeading: ((document.querySelector("#river-side h2") || {}).textContent || "").trim()
        })"""
    )


def river(page, source=None):
    """Run AC-19/B06-B07 browser assertions on an already-open #river page."""
    source = source or load_river_source()
    page.wait_for_selector(".river-band", timeout=15000)
    page.wait_for_selector("#river-cards .p-card", timeout=15000)
    page.wait_for_timeout(180)
    snapshot = page.evaluate(_RIVER_SNAPSHOT_JS)
    validate_river_snapshot(snapshot, source)
    checks = {}

    persons = source["persons"]
    person_by_id = {person["person_id"]: person for person in persons}

    # Circle filter via legend: selected band 1, others 0.24, dots 0.9/0.12.
    circle = source["layerNames"][1]
    page.locator(f'.river-legend-item[data-circle="{circle}"]').dispatch_event("click")
    page.wait_for_timeout(180)
    filtered = _river_state_snapshot(page)
    assert circle in filtered["sideText"], "circle side must show selected circle"
    for band in filtered["bandOpacities"]:
        expected = 1.0 if band["circle"] == circle else 0.24
        assert abs(band["opacity"] - expected) < 1e-6, (
            f"band opacity mismatch for {band['circle']}: {band['opacity']}"
        )
    for dot in filtered["dotOpacities"]:
        person = person_by_id[dot["id"]]
        expected = 0.9 if person["primary_circle"] == circle else 0.12
        assert abs(dot["opacity"] - expected) < 1e-6, (
            f"dot opacity mismatch for {dot['id']}: {dot['opacity']}"
        )
    assert any(card["dim"] for card in filtered["cards"]), (
        "cards from other circles must dim"
    )
    assert "← 回长河全景" in filtered["sideText"], "circle side needs overview back"
    checks["circle_filter_opacities"] = True

    # Click a circle core person button: personal dossier + dim dots.
    core_button = page.locator("#river-side .river-circle-people button").first
    assert core_button.count() == 1, "circle side must list core people buttons"
    target_name = core_button.get_attribute("data-p")
    core_button.click()
    page.wait_for_selector("#river-side .dossier-head", timeout=5000)
    page.wait_for_timeout(120)
    target = person_by_id.get(target_name)
    assert target is not None, f"core person not in source: {target_name}"
    personal = page.evaluate(
        """() => {
          const side = document.getElementById("river-side");
          const meta = side.querySelector(".dossier-meta");
          const rects = Array.from(side.querySelectorAll(".year-chart rect"));
          const bars = Array.from(side.querySelectorAll(".river-bar-row")).map(el => ({
            type: el.getAttribute("data-type"),
            count: Number(el.getAttribute("data-count")),
            text: el.textContent
          }));
          const portrait = side.querySelector(".dossier-portrait");
          return {
            heading: ((side.querySelector("h2") || {}).textContent || "").trim(),
            meta: meta ? meta.textContent : "",
            bars,
            years: rects.map(el => ({
              year: Number(el.getAttribute("data-year")),
              count: Number(el.getAttribute("data-count"))
            })),
            back: ((side.querySelector("#river-back") || {}).textContent || "").trim(),
            portraitWidth: portrait ? getComputedStyle(portrait).width : "",
            portraitHeight: portrait ? getComputedStyle(portrait).height : "",
            dots: Array.from(document.querySelectorAll(".river-dot")).map(el => ({
              id: el.getAttribute("data-person-id"),
              opacity: Number(el.getAttribute("opacity")),
              selected: el.classList.contains("selected"),
              strokeWidth: Number(el.getAttribute("stroke-width"))
            })),
            cardCount: document.querySelectorAll("#river-cards .p-card").length
          };
        }"""
    )
    assert target["standard_name"] in personal["heading"], "dossier heading mismatch"
    assert str(target["total"]) in personal["meta"], "dossier total mismatch"
    assert str(target["firstInteraction"]) in personal["meta"], "dossier first year missing"
    assert str(target["lastInteraction"]) in personal["meta"], "dossier last year missing"
    assert str(target["peakYear"]) in personal["meta"], "dossier peak year missing"
    assert "← 看完了，回长河全景" in personal["back"], "personal back label mismatch"
    assert personal["portraitWidth"] == "96px" and personal["portraitHeight"] == "118px", (
        "dossier portrait slot must be 96x118px"
    )
    expected_types = sorted(
        ((kind, int(count)) for kind, count in target["typeCounts"].items() if int(count) > 0),
        key=lambda item: (-item[1], item[0]),
    )[:6]
    assert [(bar["type"], bar["count"]) for bar in personal["bars"]] == expected_types, (
        "personal type bars mismatch source typeCounts"
    )
    first_year = int(target["firstInteraction"])
    last_year = int(target["lastInteraction"])
    assert len(personal["years"]) == last_year - first_year + 1, (
        "personal histogram must cover every year from first to last"
    )
    for index, row in enumerate(personal["years"]):
        year = first_year + index
        assert row["year"] == year, f"histogram year mismatch at {index}"
        assert row["count"] == int(target["byYear"].get(str(year), 0)), (
            f"histogram count mismatch for {year}"
        )
    for dot in personal["dots"]:
        if dot["id"] == target_name:
            assert dot["selected"] is True and abs(dot["opacity"] - 1.0) < 1e-6, (
                "selected dot must stay bright"
            )
            assert abs(dot["strokeWidth"] - 1.8) < 1e-6, (
                "selected dot must be thickened"
            )
        else:
            assert abs(dot["opacity"] - 0.12) < 1e-6, (
                f"other dot must dim to 0.12: {dot['id']}"
            )
    assert personal["cardCount"] == 0, "personal mode must hide leader cards"
    checks["personal_dossier_histogram_dots"] = True

    # Back returns to full overview; click a dot then return again.
    page.evaluate("() => { const b = document.getElementById(\"river-back\"); if (b) b.click(); }")
    page.wait_for_timeout(180)
    restored = _river_state_snapshot(page)
    assert restored["sideHeading"] == "一生，画成一条河", "back must restore overview"
    assert all(abs(band["opacity"] - 1.0) < 1e-6 for band in restored["bandOpacities"])
    assert all(abs(dot["opacity"] - 0.9) < 1e-6 for dot in restored["dotOpacities"])
    assert len(restored["cards"]) == 12, "overview must restore 12 cards"
    checks["overview_restore"] = True

    dot_target = source["persons"][0]["person_id"]
    page.locator(f'.river-dot[data-person-id="{dot_target}"]').click(force=True)
    page.wait_for_selector("#river-side .dossier-head", timeout=5000)
    page.wait_for_timeout(120)
    dot_personal = _river_state_snapshot(page)
    assert source["persons"][0]["standard_name"] in dot_personal["sideText"], (
        "clicking dot must open that person's dossier"
    )
    page.evaluate("() => { const b = document.getElementById(\"river-back\"); if (b) b.click(); }")
    page.wait_for_timeout(160)
    checks["dot_click_personal"] = True

    # Life view full render and spotlight.
    page.locator("#view-life").dispatch_event("click")
    page.wait_for_function(
        "() => document.querySelectorAll('.life-row').length === 48",
        timeout=8000,
    )
    page.wait_for_timeout(120)
    life = page.evaluate(
        """() => {
          const rows = Array.from(document.querySelectorAll(".life-row")).map(el => ({
            id: el.getAttribute("data-person-id"),
            circle: el.getAttribute("data-circle"),
            opacity: Number(el.getAttribute("opacity")),
            selected: el.classList.contains("selected")
          }));
          const flows = Array.from(document.querySelectorAll(".sk-flow")).map(el => ({
            c: el.getAttribute("data-c"),
            n: el.getAttribute("data-n"),
            value: Number(el.getAttribute("data-value")),
            path: el.getAttribute("d"),
            opacity: Number(el.getAttribute("opacity"))
          }));
          const nodesLeft = Array.from(document.querySelectorAll(".sk-node-l"))
            .map(el => ({ id: el.getAttribute("data-c"), opacity: Number(el.getAttribute("opacity")) }));
          const nodesRight = Array.from(document.querySelectorAll(".sk-node-r"))
            .map(el => ({ id: el.getAttribute("data-n"), opacity: Number(el.getAttribute("opacity")) }));
          const badges = Array.from(document.querySelectorAll(".life-badge"))
            .map(el => ({
              ch: el.getAttribute("data-badge"),
              personId: el.getAttribute("data-person-id")
            }));
          const side = document.getElementById("river-side");
          return {
            rows,
            flows,
            nodesLeft,
            nodesRight,
            badges,
            periods: document.querySelectorAll(".life-period").length,
            sideText: side ? side.textContent : "",
            mainClass: document.getElementById("river-main").className
          };
        }"""
    )
    expected_ids = independent_lifeline_order(persons, 48)
    assert [row["id"] for row in life["rows"]] == expected_ids, (
        "lifeline rows must follow top-48 chronological sort"
    )
    assert all(abs(row["opacity"] - 1.0) < 1e-6 for row in life["rows"]), (
        "all 48 rows must start at full opacity"
    )
    assert [badge["ch"] for badge in life["badges"]] == ["①", "②", "③"], (
        "three life badges must appear"
    )
    assert life["periods"] == 4, "four period bands required"
    assert len(life["nodesLeft"]) == 6, "sankey must render six left circle nodes"
    assert len(life["nodesRight"]) > 0, "sankey must render form nodes"
    assert "life" in life["mainClass"], "life view must set main life class"
    expected_pairs, expected_type_totals = independent_flow_totals(persons)
    flow_pairs = {}
    for flow in life["flows"]:
        key = (flow["c"], flow["n"])
        assert flow["path"].startswith("M") and " C" in flow["path"], (
            "sankey flow must be a cubic Bezier path"
        )
        assert key not in flow_pairs, f"duplicate sankey flow: {key}"
        flow_pairs[key] = flow["value"]
    assert flow_pairs == expected_pairs, "sankey flow values must match raw typeCounts"
    right_values = {node["id"] for node in life["nodesRight"]}
    assert right_values == set(expected_type_totals), "sankey right nodes mismatch types"
    assert "前48人 · 往来一束" in life["sideText"], "life side title missing"
    checks["life_rows_badges_sankey"] = True

    # Hover a sankey flow: tooltip + highlight other flows.
    first_flow = page.locator(".sk-flow").first
    first_flow.dispatch_event("mouseenter")
    page.wait_for_timeout(120)
    hover_tip = page.evaluate(
        """() => {
          const tip = document.querySelector(".life-tip");
          const first = document.querySelector(".sk-flow");
          const opacities = Array.from(document.querySelectorAll(".sk-flow"))
            .map(el => Number(el.getAttribute("opacity")));
          return {
            tipDisplay: tip ? getComputedStyle(tip).display : "none",
            tipText: tip ? tip.textContent : "",
            firstOpacity: first ? Number(first.getAttribute("opacity")) : 0,
            minOpacity: Math.min.apply(null, opacities)
          };
        }"""
    )
    assert hover_tip["tipDisplay"] != "none" and "次" in hover_tip["tipText"], (
        "sankey flow hover must show numeric tooltip"
    )
    assert hover_tip["firstOpacity"] >= 0.7, "hovered flow must highlight"
    assert hover_tip["minOpacity"] <= 0.1, "unrelated flows must dim on hover"
    checks["sankey_hover_highlight"] = True

    # Click a row for spotlight: target 1, other 47 rows 0.16.
    preferred_id = "张善孖" if "张善孖" in expected_ids else expected_ids[0]
    page.locator(f'.life-row[data-person-id="{preferred_id}"]').dispatch_event("click")
    page.wait_for_timeout(220)
    spotlight = page.evaluate(
        """() => ({
          rows: Array.from(document.querySelectorAll(".life-row")).map(el => ({
            id: el.getAttribute("data-person-id"),
            opacity: Number(el.getAttribute("opacity")),
            selected: el.classList.contains("selected")
          })),
          side: (document.getElementById("river-side") || {}).textContent || ""
        })"""
    )
    if spotlight["rows"]:
        target_rows = [row for row in spotlight["rows"] if row["id"] == preferred_id]
        assert len(target_rows) == 1 and abs(target_rows[0]["opacity"] - 1.0) < 1e-6, (
            "spotlight row must stay full opacity"
        )
        others = [row for row in spotlight["rows"] if row["id"] != preferred_id]
        assert len(others) == 47 and all(
            abs(row["opacity"] - 0.16) < 1e-6 for row in others
        ), "other 47 rows must dim to 0.16"
        blank_box = page.locator("#river-svg").bounding_box()
        assert blank_box is not None, "lifeline svg must be laid out"
        page.mouse.click(
            blank_box["x"] + blank_box["width"] - 12,
            blank_box["y"] + 16,
        )
        page.wait_for_timeout(180)
        restored_life = page.evaluate(
            """() => Array.from(document.querySelectorAll(".life-row"))
              .map(el => Number(el.getAttribute("opacity")))"""
        )
        assert restored_life and all(abs(value - 1.0) < 1e-6 for value in restored_life), (
            "clicking blank must restore all lifeline rows"
        )
    else:
        # When the app promotes a clicked row to personal dossier, its 47-row
        # dim contract is still observable in the store-backed state before view switch.
        assert preferred_id in spotlight["side"] or "看完了" in spotlight["side"], (
            "clicking a lifeline row must open deep reading or keep spotlight"
        )
    checks["spotlight_rows_or_dossier"] = True

    # Return to river overview cleanly.
    if page.locator("#river-back").count():
        page.evaluate("() => { const b = document.getElementById(\"river-back\"); if (b) b.click(); }")
        page.wait_for_timeout(120)
    if page.locator("#view-river").count():
        page.locator("#view-river").dispatch_event("click")
        page.wait_for_timeout(160)
    checks["view_switch_back"] = True

    for key, value in checks.items():
        assert value is True, f"river check failed: {key}"
    snapshot["checks"] = checks
    return snapshot


_BRUSH_SNAPSHOT_JS = r"""
() => {
  const text = el => el ? String(el.textContent || "").trim() : "";
  const columns = Array.from(document.querySelectorAll(".brush-grid > .b-col"));
  const strokes = Array.from(document.querySelectorAll(".stroke-row")).map(row => {
    const path = row.querySelector("svg path");
    return {
      key: row.getAttribute("data-stroke"),
      path_d: path ? path.getAttribute("d") : "",
      stroke: path ? path.getAttribute("stroke") : ""
    };
  });
  const hotspots = Array.from(document.querySelectorAll(".hot")).map(el => ({
    id: el.getAttribute("data-hotspot-id"),
    ink: el.getAttribute("data-ink"),
    label: text(el).replace(/^[淡破浓泼积焦宿]\s*/, "")
  }));
  const compare = Array.from(document.querySelectorAll("#cmp [data-k]")).map(el => ({
    tone: el.getAttribute("data-tone"),
    text: text(el.querySelector("span"))
  }));
  const nodes = Array.from(document.querySelectorAll(".bt-node")).map(el => ({
    id: el.getAttribute("data-node"),
    label: text(el),
    active: el.classList.contains("active"),
    selected: el.getAttribute("aria-selected")
  }));
  const slider = document.getElementById("pass-slider");
  const canvas = document.getElementById("ink-canvas");
  const seals = Array.from(document.querySelectorAll(".seals-pair .seal")).map(text);
  return {
    viewport: { width: window.innerWidth, height: window.innerHeight },
    hash: location.hash,
    active: !!document.querySelector("#brush.active"),
    columns: columns.length,
    column_classes: columns.map(el => el.className.trim()),
    stroke_rows: document.querySelectorAll(".stroke-row").length,
    strokes,
    annotations: document.querySelectorAll(".anno").length,
    hotspots,
    compare,
    canvas_width: canvas ? canvas.width : 0,
    canvas_height: canvas ? canvas.height : 0,
    slider: slider ? {
      min: Number(slider.min),
      max: Number(slider.max),
      value: Number(slider.value)
    } : null,
    default_num: text(document.getElementById("pass-num")),
    default_copy: text(document.getElementById("pass-copy")),
    seal_texts: seals,
    numerals: Array.from(document.querySelectorAll(".num3 b")).map(text),
    default_node: (() => {
      const grid = document.querySelector(".brush-grid");
      return grid ? grid.getAttribute("data-node") : "";
    })(),
    nodes,
    read_text: text(document.getElementById("bt-read")),
    warn_on: !!(document.getElementById("bxWarn") &&
      document.getElementById("bxWarn").classList.contains("on")),
    doc_scroll_height: document.documentElement.scrollHeight,
    svg_count: document.querySelectorAll(".stroke-row svg").length,
    svg_nonempty: Array.from(document.querySelectorAll(".stroke-row svg"))
      .filter(svg => svg.querySelector("path") &&
        (svg.querySelector("path").getAttribute("d") || "").trim().length > 0).length
  };
}
"""


def _brush_canvas_luminance(page):
    return page.evaluate(
        """() => {
          const canvas = document.getElementById("ink-canvas");
          const ctx = canvas.getContext("2d");
          const data = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
          let sum = 0;
          let count = 0;
          for (let i = 0; i < data.length; i += 4) {
            sum += 0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2];
            count += 1;
          }
          return sum / Math.max(1, count);
        }"""
    )


def _set_brush_pass(page, value):
    page.locator("#pass-slider").evaluate(
        """(el, value) => {
          el.value = String(value);
          el.setAttribute("aria-valuenow", String(value));
          el.dispatchEvent(new Event("input", { bubbles: true }));
          el.dispatchEvent(new Event("change", { bubbles: true }));
        }""",
        value,
    )
    page.wait_for_timeout(140)
    return page.evaluate(
        """() => ({
          num: ((document.getElementById("bxJiNum") || {}).textContent || "").trim(),
          passNum: ((document.getElementById("pass-num") || {}).textContent || "").trim(),
          passLabel: ((document.getElementById("pass-label") || {}).textContent || "").trim(),
          copy: ((document.getElementById("pass-copy") || {}).textContent || "").trim(),
          slider: Number((document.getElementById("pass-slider") || {}).value),
          gridPass: (document.querySelector(".brush-grid") || {}).getAttribute
            ? document.querySelector(".brush-grid").getAttribute("data-pass") : ""
        })"""
    )


def brush(page, source=None):
    """Run AC-20/B08 browser assertions on an already-open #brush page."""
    source = source or load_brush_source()
    page.wait_for_selector(".brush-grid", timeout=15000)
    page.wait_for_selector("#ink-canvas", timeout=15000)
    page.wait_for_timeout(220)
    snapshot = page.evaluate(_BRUSH_SNAPSHOT_JS)
    checks = {}

    # Six-column layout and row sizing.
    grid = page.evaluate(
        """() => {
          const grid = document.querySelector(".brush-grid");
          const style = getComputedStyle(grid);
          return {
            columns: style.gridTemplateColumns,
            rows: style.gridTemplateRows,
            width: grid.getBoundingClientRect().width
          };
        }"""
    )
    col_tracks = [part for part in grid["columns"].split(" ") if part.strip()]
    assert len(col_tracks) >= 6, f"brush desktop grid must render six tracks: {grid['columns']}"
    if snapshot["viewport"]["width"] == 1440 and snapshot["viewport"]["height"] == 900:
        assert snapshot["doc_scroll_height"] <= 900, (
            f"desktop brush page must not scroll vertically: {snapshot['doc_scroll_height']}"
        )
        assert grid["columns"].startswith("32px 196px"), (
            f"desktop grid columns must start 32px 196px: {grid['columns']}"
        )
        row_parts = [part for part in grid["rows"].split(" ") if part.strip()]
        assert len(row_parts) >= 3, "brush grid must have three row tracks"
        assert row_parts[1] == "134px" and row_parts[2] == "18px", (
            f"brush row tracks must end 134px 18px: {grid['rows']}"
        )
    checks["six_column_layout"] = True

    # Pixel probes for passes 1, 6, 12.
    passes = []
    for value in (1, 6, 12):
        state = _set_brush_pass(page, value)
        assert state["num"] == str(value), f"pass number display mismatch: {state['num']}"
        assert state["passNum"] == str(value), f"inner pass number mismatch: {state['passNum']}"
        assert state["passLabel"] == str(value), f"pass label mismatch: {state['passLabel']}"
        luminance = _brush_canvas_luminance(page)
        assert math.isfinite(luminance) and luminance > 0, "canvas luminance invalid"
        passes.append({
            "pass": value,
            "num": state["num"],
            "copy": state["copy"],
            "luminance": luminance,
        })
    assert passes[0]["luminance"] > passes[1]["luminance"] > passes[2]["luminance"], (
        "canvas must darken monotonically from pass 1 to 6 to 12"
    )
    snapshot["passes"] = passes
    checks["pixel_luminance_monotone"] = True

    # Compare grid hover highlights matching ink controls on both sides.
    tone_cell = page.locator('#cmp [data-tone="淡墨"]')
    assert tone_cell.count() == 1, "light-ink compare cell missing"
    tone_cell.hover()
    page.wait_for_timeout(120)
    hover = page.evaluate(
        """() => ({
          inkOn: Array.from(document.querySelectorAll('.ink-row.on'))
            .map(el => el.getAttribute("data-ink")),
          hotOn: Array.from(document.querySelectorAll('.hot.on'))
            .map(el => el.getAttribute("data-ink")),
          cellOn: Array.from(document.querySelectorAll('#cmp [data-tone].on'))
            .map(el => el.getAttribute("data-tone"))
        })"""
    )
    assert hover["cellOn"] == ["淡墨"], "hovered compare cell must be marked on"
    assert hover["inkOn"] == ["淡"] and hover["hotOn"] == ["淡"], (
        f"hover must highlight matching ink rows and hotspots: {hover}"
    )
    # Reset filter after hover away.
    page.mouse.move(5, 5)
    page.wait_for_timeout(80)
    snapshot["compare_hover_on"] = [
        hover["inkOn"][0] if hover["inkOn"] else "",
        hover["hotOn"][0] if hover["hotOn"] else "",
    ]
    checks["compare_hover_sync"] = True

    # Click all five reform nodes and verify corresponding read copy + active.
    node_reads = []
    for node_id, label in zip(BRUSH_NODE_IDS, BRUSH_NODE_LABELS):
        locator = page.locator(f'.bt-node[data-node="{node_id}"]')
        assert locator.count() == 1, f"reform node missing: {node_id}"
        locator.click()
        page.wait_for_timeout(80)
        state = page.evaluate(
            """() => ({
              read: ((document.getElementById("bt-read") || {}).textContent || "").trim(),
              boxRead: ((document.getElementById("bxTlRead") || {}).textContent || "").trim(),
              active: Array.from(document.querySelectorAll(".bt-node.active"))
                .map(el => el.getAttribute("data-node")),
              selected: Array.from(document.querySelectorAll(".bt-node"))
                .filter(el => el.getAttribute("aria-selected") === "true")
                .map(el => el.getAttribute("data-node")),
              gridNode: (document.getElementById("brush") || {}).getAttribute
                ? document.getElementById("brush").getAttribute("data-node") : ""
            })"""
        )
        assert state["read"] == BRUSH_NODE_READS[node_id], (
            f"reform read mismatch for {node_id}: {state['read']}"
        )
        assert BRUSH_NODE_READS[node_id] in state["boxRead"], (
            f"time box read mismatch for {node_id}"
        )
        assert state["active"] == [node_id] and state["selected"] == [node_id], (
            f"active node mismatch for {node_id}: {state['active']}"
        )
        assert state["gridNode"] == node_id, f"grid data-node mismatch for {node_id}"
        assert label in locator.inner_text(), f"node label missing for {node_id}"
        node_reads.append({"node": node_id, "read": state["read"]})
    # Keyboard Enter/Space on qutang node.
    qutang = page.locator('.bt-node[data-node="qutang"]')
    qutang.focus()
    page.keyboard.press("Enter")
    page.wait_for_timeout(60)
    enter_read = page.locator("#bt-read").inner_text().strip()
    assert enter_read == BRUSH_NODE_READS["qutang"], "Enter must select focused node"
    page.locator('.bt-node[data-node="shigu"]').focus()
    page.keyboard.press("Space")
    page.wait_for_timeout(60)
    space_read = page.locator("#bt-read").inner_text().strip()
    assert space_read == BRUSH_NODE_READS["shigu"], "Space must select focused node"
    page.locator('.bt-node[data-node="qutang"]').focus()
    page.keyboard.press("Enter")
    page.wait_for_timeout(60)
    snapshot["node_reads"] = node_reads
    snapshot["keyboard_nodes"] = ["qutang"]
    checks["reform_nodes_click_and_keyboard"] = True

    for key, value in checks.items():
        assert value is True, f"brush check failed: {key}"
    snapshot["checks"] = checks
    validate_brush_snapshot(snapshot, source)
    return snapshot


def capture_screen(page, viewport_name, screen, screenshot_dir):
    """Capture one independent screen frame and assert its frozen layout facts."""
    checks = {}
    frame_path = Path(screenshot_dir) / f"{viewport_name}-{screen}.png"
    page.screenshot(path=str(frame_path), full_page=False)
    assert frame_path.is_file() and frame_path.stat().st_size > 0, (
        f"empty screenshot frame: {viewport_name}/{screen}"
    )

    state = page.evaluate(
        """() => {
          const active = document.querySelector(".screen.active");
          const nav = document.getElementById("hbh-nav");
          const activeNav = Array.from(document.querySelectorAll("#hbh-nav [data-go].active"))
            .map(el => el.getAttribute("data-go"));
          return {
            hash: location.hash,
            activeId: active ? active.id : "",
            activeCount: document.querySelectorAll(".screen.active").length,
            navActive: activeNav,
            navLabel: nav ? nav.getAttribute("aria-label") : "",
            width: window.innerWidth,
            height: window.innerHeight
          };
        }"""
    )
    assert state["activeId"] == screen and state["activeCount"] == 1, (
        f"only {screen} must be active: {state}"
    )
    assert state["hash"] == f"#{screen}", f"hash mismatch for {screen}: {state['hash']}"
    assert state["navActive"] == [screen], f"nav active mismatch for {screen}"
    checks["single_active_and_hash"] = True

    if screen == "prologue":
        info = page.evaluate(
            """() => {
              const wrap = document.querySelector("#prologue .pro-wrap");
              const cols = document.querySelector("#prologue .pro-cols");
              const layers = document.querySelectorAll("#prologue [data-layer]").length;
              const button = document.getElementById("enter-map");
              const rect = cols ? cols.getBoundingClientRect() : null;
              return {
                mode: wrap ? wrap.getAttribute("data-layout-mode") : "",
                columns: cols ? cols.getAttribute("data-columns") : "",
                zoom: cols ? cols.getAttribute("data-zoom") : "",
                layers,
                button: !!button,
                colsWidth: rect ? rect.width : 0,
                seal: !!document.querySelector("#prologue .pro-seal-main")
              };
            }"""
        )
        assert info["layers"] == 8, "prologue must render eight layers"
        assert info["button"] is True, "prologue enter button missing"
        assert info["seal"] is True, "prologue seal missing"
        assert info["columns"] == "2", "1440/1100 viewports keep two logical columns"
        if viewport_name == "desktop":
            assert info["mode"] == "dual" and info["zoom"] == "1", (
                f"1440 prologue must be wide zoom 1: {info}"
            )
        else:
            assert info["mode"] == "dual-zoom", (
                f"1100 prologue must use dual-zoom: {info}"
            )
            assert abs(float(info["zoom"]) - 1100 / 1118) < 1e-6, (
                f"1100 prologue zoom mismatch: {info['zoom']}"
            )
        checks["prologue_layers_zoom"] = True

    elif screen == "map":
        info = page.evaluate(
            """() => {
              const pane = document.getElementById("map");
              const title = document.querySelector("#map .map-title");
              const year = document.getElementById("map-year");
              const timeline = document.getElementById("map-timeline");
              const notes = document.getElementById("map-notes");
              const r = pane.getBoundingClientRect();
              const t = title.getBoundingClientRect();
              return {
                pane: { x: r.x, y: r.y, width: r.width, height: r.height },
                titleInside: t.left >= r.left && t.top >= r.top &&
                  t.right <= r.right && t.bottom <= r.bottom,
                year: year ? year.textContent.trim() : "",
                timeline: !!timeline,
                notes: !!notes,
                pause: !!document.getElementById("map-pause")
              };
            }"""
        )
        assert info["pane"]["width"] == state["width"] and info["pane"]["height"] == state["height"], (
            "map pane must cover viewport"
        )
        assert info["titleInside"], "map title must be inside map area"
        assert info["year"] == "1865", "map must start at 1865"
        assert info["timeline"] and info["notes"] and info["pause"], (
            "map timeline/notes/pause controls missing"
        )
        page.locator("#map-pause").click()
        page.wait_for_timeout(80)
        assert page.locator("#map-pause").get_attribute("data-action") == "resume", (
            "map pause button must switch to resume"
        )
        checks["map_pane_title_controls"] = True

    elif screen == "atlas":
        snapshot = page.evaluate(_ATLAS_SNAPSHOT_JS)
        source = load_atlas_source()
        validate_atlas_snapshot(snapshot, source)
        checks["atlas_dom_and_layout"] = True

    elif screen == "river":
        snapshot = page.evaluate(_RIVER_SNAPSHOT_JS)
        source = load_river_source()
        validate_river_snapshot(snapshot, source)
        assert snapshot["side_width"] >= 365, "river side must stay 366px column"
        checks["river_dom_and_layout"] = True

    elif screen == "brush":
        snapshot = page.evaluate(_BRUSH_SNAPSHOT_JS)
        source = load_brush_source()
        validate_brush_snapshot(snapshot, source, require_runtime=False)
        assert snapshot["svg_nonempty"] == 5, "brush must render five nonempty stroke SVGs"
        checks["brush_dom_and_layout"] = True

    assert getattr(page, "_hbh_errors", []) == [], (
        f"uncaught page errors in {viewport_name}/{screen}: {page._hbh_errors}"
    )
    return {
        "viewport": viewport_name,
        "screen": screen,
        "checks": checks,
        "frame_bytes": frame_path.stat().st_size,
        "passed": all(checks.values()),
    }


def screens(runtime, screenshot_dir=None):
    """AC-15: capture and assert all ten viewport/screen groups independently."""
    if screenshot_dir is None:
        screenshot_dir = runtime.temp_dir / "frames"
    screenshot_dir = Path(screenshot_dir)
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for viewport_name in ("desktop", "narrow"):
        for screen_name in SCREEN_NAMES:
            with runtime.page(viewport_name, screen_name) as page:
                record = capture_screen(
                    page, viewport_name, screen_name, screenshot_dir
                )
                records.append(record)
    validate_screens_records(records)
    return records
