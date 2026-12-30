"""Task 1.7.8 / AC-13：独立核验宣纸水墨色板、字体栈、帘纹与 SVG 纸纹。"""

from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
PAPER_CSS = ROOT / "web" / "paper.css"

PALETTE = {
    "--paper": "#E9DFC9",
    "--paper2": "#EFE7D8",
    "--paper3": "#E6CFAA",
    "--bright": "#F4F1EA",
    "--shadow1": "#D8CBAF",
    "--shadow2": "#D5C8AC",
    "--dark": "#23211C",
    "--ink": "#15120E",
    "--ink2": "#1C150D",
    "--ink3": "#221B12",
    "--ink4": "#3A2E22",
    "--ink5": "#5A4F40",
    "--gray1": "#8A7757",
    "--gray2": "#8C7E68",
    "--red": "#9A3B25",
    "--red2": "#A92B22",
    "--red3": "#9A4A2C",
    "--blue": "#2D6670",
    "--blue2": "#3F5E6E",
    "--c1": "#B06A3A",
    "--c2": "#3F5E6E",
    "--c3": "#9C4B43",
    "--c4": "#5E7E61",
    "--c5": "#45748A",
    "--c6": "#A0823F",
}

CIRCLE_ORDER = ("#B06A3A", "#3F5E6E", "#9C4B43", "#5E7E61", "#45748A", "#A0823F")

FONTS = {
    "--serif": '"Noto Serif SC","Source Han Serif SC","Songti SC","SimSun",serif',
    "--seal": '"KaiTi","STKaiti",serif',
    "--num": 'Georgia,"Times New Roman",serif',
}

WARM_LAYERS = (
    "radial-gradient(ellipse at 28% 18%,rgba(255,251,238,.82),transparent 46%)",
    "radial-gradient(ellipse at 78% 72%,rgba(214,196,160,.42),transparent 52%)",
    "radial-gradient(ellipse at 50% 50%,transparent 55%,rgba(72,54,30,.2) 100%)",
)

VEIL_LAYERS = (
    "repeating-linear-gradient(7deg,rgba(120,94,54,.035) 0 1px,transparent 1px 5px)",
    "repeating-linear-gradient(95deg,rgba(120,94,54,.028) 0 1px,transparent 1px 6px)",
)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def compact(text):
    return re.sub(r"\s+", "", text)


def normalize_font(value):
    return re.sub(r"\s*,\s*", ",", value.strip())


def read_css(path=PAPER_CSS):
    path = Path(path)
    require(path.is_file(), f"缺少 paper.css: {path}")
    raw = path.read_bytes()
    require(not raw.startswith(b"\xef\xbb\xbf"), "paper.css 禁止 BOM")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AssertionError(f"paper.css 不是有效 UTF-8: {exc}") from exc
    require("\ufffd" not in text, "paper.css 含替换符")
    require("??" not in text, "paper.css 含连续问号")
    return text


def root_tokens(css):
    match = re.search(r":root\s*\{([^}]*)\}", css)
    require(match is not None, "缺少 :root 色板与字体令牌")
    tokens = {}
    for name, value in re.findall(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;]*);", match.group(1)):
        require(name not in tokens, f"重复的 CSS 令牌: {name}")
        tokens[name] = value.strip()
    return tokens


def validate_tokens(css):
    tokens = root_tokens(css)
    for name, expected in PALETTE.items():
        require(name in tokens, f"色板令牌缺失: {name}")
        require(tokens[name].upper() == expected.upper(),
                f"色板令牌不符: {name}={tokens[name]}")
    for index, expected in enumerate(CIRCLE_ORDER, 1):
        name = f"--c{index}"
        require(tokens.get(name, "").upper() == expected.upper(),
                f"六圈色序不符: {name}={tokens.get(name)}")
    circle_list = [item.strip().upper() for item in tokens.get("--circles", "").split(",")]
    require(circle_list == list(CIRCLE_ORDER),
            f"六圈色板列表不符: {tokens.get('--circles')}")
    for name, expected in FONTS.items():
        require(name in tokens, f"字体令牌缺失: {name}")
        require(normalize_font(tokens[name]) == normalize_font(expected),
                f"字体栈不符: {name}={tokens[name]}")
    return tokens


def validate_paper_ground(css):
    match = re.search(r"body::before\s*\{([^}]*)\}", css)
    require(match is not None, "缺少宣纸底纹规则 body::before")
    block = compact(match.group(1))
    for fragment in ("position:fixed", "inset:0", "pointer-events:none",
                     "background-color:var(--paper)"):
        require(fragment in block, f"宣纸底纹声明缺失: {fragment}")
    for layer in WARM_LAYERS:
        require(compact(layer) in block, f"宣纸多层径向暖光/暗角不符: {layer}")
    for layer in VEIL_LAYERS:
        require(compact(layer) in block, f"7°/95° 双向帘纹不符: {layer}")
    require(block.count("radial-gradient(") >= 3, "宣纸径向暖光与暗角层数不足")
    require(block.count("repeating-linear-gradient(") == 2,
            "宣纸帘纹必须恰好为 7° 与 95° 双层")
    angles = [float(value) for value in
              re.findall(r"repeating-linear-gradient\(\s*([0-9.]+)deg", css)]
    require(angles and set(angles) <= {7.0, 95.0},
            f"宣纸帘纹角度越界: {angles}")
    require(7.0 in angles and 95.0 in angles, "缺少 7°/95° 帘纹角度")


def inline_noise_url(tokens):
    value = tokens.get("--paper-noise", "").strip()
    match = re.fullmatch(r"url\(\s*(['\"])(.*?)\1\s*\)", value, re.S)
    require(match is not None, "缺少内联 SVG 纸纹 data URL")
    data_url = match.group(2)
    require(data_url.startswith("data:image/svg+xml,"),
            "纸纹必须为内联 SVG data URL，禁止外部纹理图")
    return data_url


def validate_grain(css, tokens):
    match = re.search(r"(?:^|\})\s*\.paper-grain\s*\{([^}]*)\}", css)
    require(match is not None, "缺少 .paper-grain 纸纹层")
    block = compact(match.group(1))
    for fragment in ("position:fixed", "inset:0", "pointer-events:none",
                     "opacity:.36", "mix-blend-mode:multiply",
                     "background-image:var(--paper-noise)"):
        require(fragment in block, f"纸纹层声明缺失: {fragment}")
    data_url = inline_noise_url(tokens)
    svg = data_url[len("data:image/svg+xml,"):]
    require("<svg" in svg and 'xmlns="http://www.w3.org/2000/svg"' in svg,
            "内联 SVG 纸纹缺少命名空间")
    require('<filter id="paperNoise"' in svg, "内联 SVG 纸纹缺少 paperNoise 滤镜")
    require(re.search(r"<feTurbulence\b", svg) is not None,
            "内联 SVG 纸纹缺少 feTurbulence")
    attrs = (
        ("type", r'["\']fractalNoise["\']'),
        ("baseFrequency", r'["\']0\.82["\']'),
        ("numOctaves", r'["\']2["\']'),
    )
    for name, pattern in attrs:
        require(re.search(rf"\b{name}\s*=\s*{pattern}", svg) is not None,
                f"SVG 纸纹滤镜参数不符: {name}")
    require(re.search(r'<rect\b[^>]*filter\s*=\s*["\']url\(%23paperNoise\)["\']', svg)
            is not None, "SVG 纸纹矩形未应用 paperNoise 滤镜")


def validate_resources(css):
    low = css.lower()
    require("@import" not in low, "禁止 CSS 外部导入 @import")
    for forbidden in ("echarts", "chart.js", "chartjs", "d3.min", "d3.js"):
        require(forbidden not in low, f"出现禁用重型图表皮肤或库: {forbidden}")
    require(re.search(r"\.(?:png|jpe?g|webp|gif|bmp|tiff?)\b", low) is None,
            "禁止引用外部纹理图片")
    for match in re.finditer(r"https?://[^\s\"'<>)]*", css):
        require(match.group(0) == "http://www.w3.org/2000/svg",
                f"禁止外部资源链接: {match.group(0)}")
    external = re.search(
        r"url\(\s*['\"]?\s*(?:https?:|//|file:|data:image/(?!svg\+xml)|"
        r"\.\.?/|assets/)", low)
    require(external is None,
            f"禁止外部纹理或资源引用: {external.group(0) if external else ''}")


def validate_paper(css):
    require(isinstance(css, str) and css, "paper.css 为空")
    tokens = validate_tokens(css)
    validate_paper_ground(css)
    validate_grain(css, tokens)
    validate_resources(css)
    return {
        "tokens": len(PALETTE),
        "fonts": len(FONTS),
        "circles": len(CIRCLE_ORDER),
        "textures": 0,
        "grain": 1,
    }


class PaperChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = read_css()

    def test_real_paper_palette_fonts_grain_and_no_external_textures(self):
        summary = validate_paper(self.css)
        self.assertEqual(summary["tokens"], 25)
        self.assertEqual(summary["fonts"], 3)
        self.assertEqual(summary["circles"], 6)
        self.assertEqual(summary["textures"], 0)
        print("AC-13 paper:", summary)

    def test_mutated_palette_and_font_are_rejected(self):
        bad_color = self.css.replace("--paper:#E9DFC9;", "--paper:#FFFFFF;", 1)
        self.assertNotEqual(bad_color, self.css)
        with self.assertRaises(AssertionError) as ctx:
            validate_paper(bad_color)
        self.assertIn("色板", str(ctx.exception))

        bad_font = self.css.replace('"Noto Serif SC"', '"Arial"', 1)
        self.assertNotEqual(bad_font, self.css)
        with self.assertRaises(AssertionError) as ctx:
            validate_paper(bad_font)
        self.assertIn("字体", str(ctx.exception))

    def test_mutated_loom_angles_are_rejected(self):
        bad_seven = self.css.replace("repeating-linear-gradient(7deg",
                                     "repeating-linear-gradient(17deg", 1)
        self.assertNotEqual(bad_seven, self.css)
        with self.assertRaises(AssertionError) as ctx:
            validate_paper(bad_seven)
        self.assertIn("帘纹", str(ctx.exception))

        bad_ninety = self.css.replace("repeating-linear-gradient(95deg",
                                      "repeating-linear-gradient(85deg", 1)
        self.assertNotEqual(bad_ninety, self.css)
        with self.assertRaises(AssertionError) as ctx:
            validate_paper(bad_ninety)
        self.assertIn("帘纹", str(ctx.exception))

    def test_mutated_svg_noise_filter_is_rejected(self):
        bad_freq = self.css.replace('baseFrequency="0.82"',
                                    'baseFrequency="0.42"', 1)
        self.assertNotEqual(bad_freq, self.css)
        with self.assertRaises(AssertionError) as ctx:
            validate_paper(bad_freq)
        self.assertIn("纸纹", str(ctx.exception))

        bad_octave = self.css.replace('numOctaves="2"', 'numOctaves="4"', 1)
        self.assertNotEqual(bad_octave, self.css)
        with self.assertRaises(AssertionError) as ctx:
            validate_paper(bad_octave)
        self.assertIn("纸纹", str(ctx.exception))

        bad_blend = self.css.replace("mix-blend-mode:multiply",
                                     "mix-blend-mode:normal", 1)
        self.assertNotEqual(bad_blend, self.css)
        with self.assertRaises(AssertionError) as ctx:
            validate_paper(bad_blend)
        self.assertIn("纸纹", str(ctx.exception))

    def test_mutated_external_texture_and_forbidden_library_are_rejected(self):
        external = self.css + "\nbody{background-image:url('../assets/paper.png');}\n"
        with self.assertRaises(AssertionError) as ctx:
            validate_paper(external)
        self.assertIn("禁止", str(ctx.exception))

        imported = '@import url("https://example.invalid/font.css");\n' + self.css
        with self.assertRaises(AssertionError) as ctx:
            validate_paper(imported)
        self.assertIn("禁止", str(ctx.exception))

        chart = self.css + "\n/* echarts */\n"
        with self.assertRaises(AssertionError) as ctx:
            validate_paper(chart)
        self.assertIn("禁用", str(ctx.exception))

    def test_missing_output_is_rejected(self):
        missing = ROOT / "tests" / "__missing_paper_probe__" / "paper.css"
        with self.assertRaises(AssertionError) as ctx:
            read_css(missing)
        self.assertIn("缺少 paper.css", str(ctx.exception))

    def test_source_files_are_clean(self):
        for relative in ("scripts/build_paper.py", "tests/check_paper.py"):
            path = ROOT / relative
            raw = path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM: {relative}")
            text = raw.decode("utf-8")
            self.assertNotIn("# " + "noqa", text, f"forbidden noqa: {relative}")
            self.assertNotIn("type: " + "ignore", text,
                             f"forbidden type ignore: {relative}")
        builder = (ROOT / "scripts/build_paper.py").read_text(encoding="utf-8")
        self.assertIn("web/paper.css", builder)
        self.assertNotIn("docs/", builder)


if __name__ == "__main__":
    unittest.main(verbosity=2)
