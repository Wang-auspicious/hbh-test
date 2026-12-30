"""Task 1.8.2 / AC-14：独立回读正式入口，核五固定层、本地引用与加载顺序。"""

import json
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
ENTRY_PATH = "web/index.html"
STYLESHEET = "paper.css"
DATA_SCRIPTS = (
    "data/life_journey.js",
    "data/hbh_overview_data.js",
    "data/hbh_custom_labels.js",
    "data/hbh_atlas_data.js",
    "data/hbh_river_data.js",
    "data/hbh_brush_data.js",
)
HELPER_SCRIPTS = (
    "screens/map_clock.js",
    "screens/map_routes.js",
    "screens/map_notes.js",
    "screens/ink.js",
    "screens/atlas_trail.js",
    "screens/river_layout.js",
    "screens/lifelines.js",
)
STORE_SCRIPT = "store.js"
SCREEN_SCRIPTS = (
    "screens/prologue.js",
    "screens/map.js",
    "screens/atlas.js",
    "screens/river.js",
    "screens/brush.js",
)
ASSISTANT_SCRIPT = "assistant.js"
APP_SCRIPT = "app.js"
EXPECTED_SCRIPTS = (DATA_SCRIPTS + HELPER_SCRIPTS + (STORE_SCRIPT,) +
                    SCREEN_SCRIPTS + (ASSISTANT_SCRIPT, APP_SCRIPT))
SCREENS = ("prologue", "map", "atlas", "river", "brush")
FORBIDDEN_DATA_ASSIGNMENTS = (
    "globalThis.LIFE_JOURNEY",
    "globalThis.HBH_OVERVIEW",
    "globalThis.HBH_CUSTOM_LABELS",
    "globalThis.HBH_ATLAS",
    "globalThis.HBH_RIVER",
    "globalThis.HBH_BRUSH",
)
FORBIDDEN_LIBRARIES = ("echarts", "chart.js", "chartjs", "d3.min", "cdn.", "unpkg", "jsdelivr")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def normalize_relative(value):
    cleaned = str(value or "").strip()
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def parse_attrs(tag):
    attrs = {}
    for match in re.finditer(
        r'([A-Za-z_:][-A-Za-z0-9_:.]*)\s*(?:=\s*("[^"]*"|\'[^\']*\'|[^\s"\'>]+))?',
        tag,
    ):
        name = match.group(1).lower()
        raw = match.group(2)
        if raw is None:
            attrs[name] = ""
        elif len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ("'", '"'):
            attrs[name] = raw[1:-1]
        else:
            attrs[name] = raw
    return attrs


def read_entry(root=ROOT):
    path = Path(root) / ENTRY_PATH
    require(path.is_file(), f"缺少入口文件: {ENTRY_PATH}")
    raw = path.read_bytes()
    require(not raw.startswith(b"\xef\xbb\xbf"), "入口文件禁止 BOM")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AssertionError(f"入口文件不是有效 UTF-8: {exc}") from exc
    require("\ufffd" not in text, "入口文件含替换符")
    require("??" not in text, "入口文件含连续问号")
    return text


def collect_references(html):
    references = []
    for match in re.finditer(r'\b(?:src|href)\s*=\s*["\']([^"\']+)["\']', html, re.I):
        references.append(match.group(1).strip())
    return references


def validate_references(html, root=ROOT):
    root = Path(root).resolve()
    web_root = root / "web"
    local = []
    for value in collect_references(html):
        lower = value.lower()
        if lower.startswith("data:") or lower.startswith("#"):
            continue
        require(
            not (lower.startswith("http://") or lower.startswith("https://") or
                  lower.startswith("//") or lower.startswith("file:") or
                  lower.startswith("javascript:")),
            f"禁止外部引用: {value}",
        )
        relative = normalize_relative(value.split("#", 1)[0].split("?", 1)[0])
        require(relative and not relative.startswith("/"), f"非法本地引用: {value}")
        resolved = (web_root / relative).resolve()
        require(
            resolved.is_relative_to(root),
            f"本地引用越出项目根目录: {value}",
        )
        require(resolved.is_file(), f"缺少本地资源: {relative}")
        local.append(relative)
    return local


def validate_favicon(html):
    links = []
    for match in re.finditer(r"<link\b[^>]*>", html, re.I):
        attrs = parse_attrs(match.group(0))
        if "icon" in attrs.get("rel", "").lower().split():
            links.append(attrs)
    require(links, "缺少内联 SVG favicon")
    require(len(links) == 1, "favicon 链接必须唯一")
    href = links[0].get("href", "")
    require(href.lower().startswith("data:image/svg+xml"), "favicon 必须为内联 SVG data URI")
    body = href.lower()
    require("<svg" in body or "%3csvg" in body, "favicon 缺少内联 SVG 根元素")
    require("http://" not in body.replace("http://www.w3.org/2000/svg", "") and
            "https://" not in body, "favicon 禁止外部资源")


def validate_stylesheet(html, local_refs):
    links = []
    for match in re.finditer(r"<link\b[^>]*>", html, re.I):
        attrs = parse_attrs(match.group(0))
        rel_tokens = attrs.get("rel", "").lower().split()
        if "stylesheet" in rel_tokens:
            links.append((match.start(), attrs.get("href", "")))
    require(len(links) == 1, "样式表链接必须唯一")
    position, href = links[0]
    require(normalize_relative(href) == STYLESHEET,
            f"样式表必须加载 {STYLESHEET}: {href}")
    require(STYLESHEET in local_refs, "样式表未通过本地引用核验")
    first_script = re.search(r"<script\b[^>]*\bsrc\s*=", html, re.I)
    require(first_script is not None, "缺少本地脚本")
    require(position < first_script.start(), "样式表必须先于脚本加载")


def validate_screens(html):
    sections = []
    for match in re.finditer(r"<section\b[^>]*>", html, re.I):
        attrs = parse_attrs(match.group(0))
        classes = attrs.get("class", "").split()
        if "screen" in classes:
            sections.append((attrs.get("id", ""), classes))
    require(len(sections) == len(SCREENS), "五屏固定层数量必须为 5")
    require([item[0] for item in sections] == list(SCREENS),
            "五屏固定层 id 或顺序不符")
    for index, (screen_id, classes) in enumerate(sections):
        if index == 0:
            require("active" in classes, "卷首屏幕必须默认激活")
        else:
            require("active" not in classes, f"非卷首屏幕不得默认激活: {screen_id}")
    require(len(re.findall(r'<section\b[^>]*\bclass\s*=\s*["\'][^"\']*\bscreen\b', html, re.I)) == 5,
            "五屏固定层之外不得存在其他 screen 区块")


def validate_navigation(html):
    nav_match = re.search(r"<nav\b[^>]*>", html, re.I)
    require(nav_match is not None, "缺少顶部导航胶囊")
    nav_attrs = parse_attrs(nav_match.group(0))
    require(nav_attrs.get("id") == "hbh-nav", "顶部导航胶囊 id 必须为 hbh-nav")
    buttons = [normalize_relative(value) for value in
               re.findall(r'\bdata-go\s*=\s*["\']([^"\']+)["\']', html, re.I)]
    require(buttons == list(SCREENS), "导航按钮必须按五屏顺序各出现一次")


def validate_scripts(html, local_refs):
    tags = []
    for match in re.finditer(r"<script\b[^>]*>", html, re.I):
        attrs = parse_attrs(match.group(0))
        require("src" in attrs and attrs["src"].strip(), "禁止无 src 的内联脚本或数据副本")
        tags.append(normalize_relative(attrs["src"]))
    require(tuple(tags) == EXPECTED_SCRIPTS,
            "本地脚本加载顺序不符: " + " -> ".join(tags))
    require(len(set(tags)) == len(tags), "本地脚本不得重复加载")
    for relative in tags:
        require(relative in local_refs, f"脚本未通过本地引用核验: {relative}")


def validate_no_drift(html):
    for token in FORBIDDEN_DATA_ASSIGNMENTS:
        require(token not in html, f"禁止内联硬编码数据: {token}")
    low = html.lower()
    for forbidden in FORBIDDEN_LIBRARIES:
        require(forbidden not in low, f"禁用外部库或重型皮肤: {forbidden}")
    require("@import" not in low, "禁止 CSS 外部导入")
    require("do" + "cs/" not in low, "禁止出现受控文档路径")


def validate_paper_grain(html):
    require("paper-grain" in html, "缺少宣纸纸纹层")
    filter_match = re.search(
        r"<filter\b[^>]*\bid\s*=\s*[\"']paperNoise[\"'][^>]*>", html, re.I)
    require(filter_match is not None, "缺少宣纸 paperNoise 滤镜")
    noise_match = re.search(r"<feTurbulence\b[^>]*>", html[filter_match.end():], re.I)
    require(noise_match is not None, "缺少宣纸 feTurbulence 噪声")
    attrs = parse_attrs(noise_match.group(0))
    require(attrs.get("type", "").lower() == "fractalnoise", "宣纸噪声 type 不符")
    require(attrs.get("basefrequency") == "0.82", "宣纸噪声 baseFrequency 不符")
    require(attrs.get("numoctaves") == "2", "宣纸噪声 numOctaves 不符")
    require(re.search(r"mix-blend-mode\s*:\s*multiply", html, re.I) is not None,
            "宣纸噪声缺少 multiply 混合模式")


def validate_nav_tokens(html):
    require(re.search(r"rgba\(\s*30\s*,\s*22\s*,\s*14\s*,\s*\.?0?\.82\s*\)", html)
            is not None, "导航胶囊半透明底色不符")
    require(re.search(r"backdrop-filter\s*:\s*blur\(\s*6px\s*\)", html, re.I) is not None,
            "导航胶囊缺少 6px 背景模糊")
    require("#B86D4F" in html, "导航激活态赭红色缺失")


def validate_entry(html, root=ROOT):
    require(isinstance(html, str) and html, "入口 HTML 为空")
    require(html.lstrip().startswith("<!DOCTYPE html>"), "入口必须声明 HTML5 doctype")
    require("\ufffd" not in html and "??" not in html, "入口含乱码")
    validate_no_drift(html)
    local_refs = validate_references(html, root)
    validate_favicon(html)
    validate_stylesheet(html, local_refs)
    validate_screens(html)
    validate_navigation(html)
    validate_scripts(html, local_refs)
    validate_paper_grain(html)
    validate_nav_tokens(html)
    require("<meta" in html.lower() and "charset" in html.lower(), "入口缺少字符集声明")
    return {
        "path": ENTRY_PATH,
        "bytes": len(html.encode("utf-8")),
        "screens": len(SCREENS),
        "data": len(DATA_SCRIPTS),
        "helpers": len(HELPER_SCRIPTS),
        "modules": len(SCREEN_SCRIPTS),
        "scripts": len(EXPECTED_SCRIPTS),
        "localRefs": len(local_refs),
    }


def check_entry(root=ROOT):
    html = read_entry(root)
    return validate_entry(html, root)


class EntryChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read_entry(ROOT)
        cls.summary = validate_entry(cls.html, ROOT)

    def test_real_entry_has_five_screens_six_data_scripts_and_local_order(self):
        self.assertEqual(self.summary["screens"], 5)
        self.assertEqual(self.summary["data"], 6)
        self.assertEqual(self.summary["modules"], 5)
        self.assertEqual(self.summary["scripts"], len(EXPECTED_SCRIPTS))
        self.assertTrue(self.summary["localRefs"] >= len(EXPECTED_SCRIPTS) + 1)
        print("AC-14 entry:", self.summary)

    def test_mutated_screen_and_navigation_are_rejected(self):
        missing_screen = self.html.replace('id="river"', 'id="river-removed"', 1)
        self.assertNotEqual(missing_screen, self.html)
        with self.assertRaisesRegex(AssertionError, "五屏固定层"):
            validate_entry(missing_screen, ROOT)

        inactive_prologue = self.html.replace(
            'id="prologue" class="screen active"',
            'id="prologue" class="screen"', 1)
        self.assertNotEqual(inactive_prologue, self.html)
        with self.assertRaisesRegex(AssertionError, "默认激活"):
            validate_entry(inactive_prologue, ROOT)

        bad_nav = self.html.replace('data-go="brush"', 'data-go="ink"', 1)
        self.assertNotEqual(bad_nav, self.html)
        with self.assertRaisesRegex(AssertionError, "导航按钮"):
            validate_entry(bad_nav, ROOT)

    def test_mutated_script_order_missing_and_external_are_rejected(self):
        missing_data = self.html.replace(
            '<script src="data/hbh_atlas_data.js"></script>\n', "", 1)
        self.assertNotEqual(missing_data, self.html)
        with self.assertRaisesRegex(AssertionError, "脚本加载顺序"):
            validate_entry(missing_data, ROOT)

        swapped = self.html.replace(
            '<script src="assistant.js"></script>\n<script src="app.js"></script>',
            '<script src="app.js"></script>\n<script src="assistant.js"></script>', 1)
        self.assertNotEqual(swapped, self.html)
        with self.assertRaisesRegex(AssertionError, "脚本加载顺序"):
            validate_entry(swapped, ROOT)

        external = self.html.replace(
            "</body>", '<link rel="alternate" href="https://example.invalid/x"></body>', 1)
        self.assertNotEqual(external, self.html)
        with self.assertRaisesRegex(AssertionError, "外部引用"):
            validate_entry(external, ROOT)

    def test_mutated_favicon_stylesheet_grain_and_inline_data_are_rejected(self):
        no_favicon = re.sub(r'<link rel="icon"[^>]*>\s*', "", self.html, count=1)
        self.assertNotEqual(no_favicon, self.html)
        with self.assertRaisesRegex(AssertionError, "favicon"):
            validate_entry(no_favicon, ROOT)

        bad_css = self.html.replace('href="paper.css"', 'href="missing.css"', 1)
        self.assertNotEqual(bad_css, self.html)
        with self.assertRaisesRegex(AssertionError, "paper.css|缺少本地资源"):
            validate_entry(bad_css, ROOT)

        bad_noise = self.html.replace('baseFrequency="0.82"', 'baseFrequency="0.42"', 1)
        self.assertNotEqual(bad_noise, self.html)
        with self.assertRaisesRegex(AssertionError, "宣纸噪声"):
            validate_entry(bad_noise, ROOT)

        inline_data = self.html.replace(
            "</body>",
            "<script>globalThis.HBH_ATLAS = {};</script></body>", 1)
        self.assertNotEqual(inline_data, self.html)
        with self.assertRaisesRegex(AssertionError, "内联硬编码数据|内联脚本"):
            validate_entry(inline_data, ROOT)

    def test_missing_entry_and_source_files_are_clean(self):
        missing_root = ROOT / "tests" / "__missing_entry_probe__"
        with self.assertRaisesRegex(AssertionError, "缺少入口文件"):
            read_entry(missing_root)

        for relative in ("scripts/build_entry.py", "tests/check_entry.py"):
            path = ROOT / relative
            raw = path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM: {relative}")
            text = raw.decode("utf-8")
            self.assertNotIn("# " + "noqa", text, f"forbidden marker: {relative}")
            self.assertNotIn("type: " + "ignore", text, f"forbidden marker: {relative}")
            self.assertNotIn("do" + "cs/", text, f"forbidden path: {relative}")
        builder = (ROOT / "scripts/build_entry.py").read_text(encoding="utf-8")
        self.assertIn(ENTRY_PATH, builder)
        self.assertIn("paper.css", builder)
        self.assertIn("life_journey.js", builder)
        self.assertIn("hbh_brush_data.js", builder)
        self.assertNotIn("# " + "noqa", self.html)
        self.assertNotIn("type: " + "ignore", self.html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
