"""Task 1.7.8：按定稿生成宣纸水墨基础样式 web/paper.css。

生成内容只包含 §13 冻结色板、字体栈、纯 CSS 宣纸暖光与暗角、
7°/95° 双向帘纹，以及内联 SVG feTurbulence 纸纹，不引用外部纹理图。
"""

import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]

PAPER_CSS_PATH = "web/paper.css"

PAPER_TOKENS = (
    ("--paper", "#E9DFC9"),
    ("--paper2", "#EFE7D8"),
    ("--paper3", "#E6CFAA"),
    ("--bright", "#F4F1EA"),
    ("--shadow1", "#D8CBAF"),
    ("--shadow2", "#D5C8AC"),
    ("--dark", "#23211C"),
    ("--ink", "#15120E"),
    ("--ink2", "#1C150D"),
    ("--ink3", "#221B12"),
    ("--ink4", "#3A2E22"),
    ("--ink5", "#5A4F40"),
    ("--gray1", "#8A7757"),
    ("--gray2", "#8C7E68"),
    ("--red", "#9A3B25"),
    ("--red2", "#A92B22"),
    ("--red3", "#9A4A2C"),
    ("--blue", "#2D6670"),
    ("--blue2", "#3F5E6E"),
    ("--c1", "#B06A3A"),
    ("--c2", "#3F5E6E"),
    ("--c3", "#9C4B43"),
    ("--c4", "#5E7E61"),
    ("--c5", "#45748A"),
    ("--c6", "#A0823F"),
)

FONT_TOKENS = (
    ("--serif", '"Noto Serif SC","Source Han Serif SC","Songti SC","SimSun",serif'),
    ("--seal", '"KaiTi","STKaiti",serif'),
    ("--num", 'Georgia,"Times New Roman",serif'),
)

CIRCLE_ORDER = ("#B06A3A", "#3F5E6E", "#9C4B43", "#5E7E61", "#45748A", "#A0823F")

PAPER_NOISE_SVG = (
    "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"240\" height=\"240\">"
    "<filter id=\"paperNoise\" x=\"0\" y=\"0\" width=\"100%\" height=\"100%\">"
    "<feTurbulence type=\"fractalNoise\" baseFrequency=\"0.82\" "
    "numOctaves=\"2\" seed=\"7\" stitchTiles=\"stitch\"/>"
    "<feColorMatrix type=\"saturate\" values=\"0\"/>"
    "<feComponentTransfer><feFuncA type=\"linear\" slope=\".22\"/></feComponentTransfer>"
    "</filter>"
    "<rect width=\"100%\" height=\"100%\" filter=\"url(%23paperNoise)\"/>"
    "</svg>"
)


def render_paper_css():
    """Return the canonical UTF-8 CSS text for paper tokens and texture."""
    lines = [
        "/* 数字黄宾虹 §13 宣纸水墨色板、字体栈与统一宣纸肌理 */",
        ":root{",
    ]
    for name, value in PAPER_TOKENS:
        lines.append(f"{name}:{value};")
    for name, value in FONT_TOKENS:
        lines.append(f"{name}:{value};")
    lines.append(f"--circles:{','.join(CIRCLE_ORDER)};")
    lines.append(f"--paper-noise:url('data:image/svg+xml,{PAPER_NOISE_SVG}');")
    lines.append("}")
    lines.append(
        "*{box-sizing:border-box}"
        "html,body{margin:0;width:100%;height:100%;overflow:hidden;"
        "background:var(--paper);color:var(--ink);font-family:var(--serif)}"
    )
    lines.append(
        "body::before{content:\"\";position:fixed;inset:0;z-index:0;"
        "pointer-events:none;background:"
        "radial-gradient(ellipse at 28% 18%,rgba(255,251,238,.82),transparent 46%),"
        "radial-gradient(ellipse at 78% 72%,rgba(214,196,160,.42),transparent 52%),"
        "radial-gradient(ellipse at 50% 50%,transparent 55%,rgba(72,54,30,.2) 100%),"
        "repeating-linear-gradient(7deg,rgba(120,94,54,.035) 0 1px,transparent 1px 5px),"
        "repeating-linear-gradient(95deg,rgba(120,94,54,.028) 0 1px,transparent 1px 6px);"
        "background-color:var(--paper)}"
    )
    lines.append(
        ".paper-grain{position:fixed;inset:0;z-index:1;pointer-events:none;"
        "opacity:.36;mix-blend-mode:multiply;background-image:var(--paper-noise);"
        "background-repeat:repeat;background-size:240px 240px}"
        ".paper-grain>svg{display:block;width:100%;height:100%;"
        "mix-blend-mode: multiply}"
        ".paper-grain>svg rect{filter:url(#paperNoise)}"
    )
    lines.append(
        ".screen{position:fixed;inset:0;display:none;z-index:2;overflow:hidden;"
        "background:transparent}"
        ".screen.active{display:block}"
        "#prologue{background:transparent}"
        "#map{background:var(--shadow1)}"
        "#atlas{background:var(--paper2)}"
        "#river{background:"
        "radial-gradient(ellipse at 30% 36%,rgba(244,241,234,.74),"
        "rgba(239,231,216,.42) 46%,rgba(230,207,170,.36) 76%,"
        "rgba(216,203,175,.56)),"
        "repeating-linear-gradient(7deg,rgba(120,96,60,.026) 0 1px,"
        "rgba(0,0,0,0) 1px 6px),"
        "repeating-linear-gradient(95deg,rgba(120,96,60,.02) 0 1px,"
        "rgba(0,0,0,0) 1px 8px),"
        "linear-gradient(180deg,#EFE7D8,#E9DFC9 58%,#E6CFAA)}"
        "#brush{background:"
        "radial-gradient(ellipse at 24% 28%,rgba(244,241,234,.55),"
        "rgba(239,231,216,.18) 48%,rgba(229,217,195,0) 72%),#E5D9C3}"
    )
    lines.append(
        "button{font-family:var(--serif);cursor:pointer}"
        ".seal{font-family:var(--seal);display:flex;align-items:center;"
        "justify-content:center;text-align:center;line-height:1.05;color:#fff;"
        "background:var(--red);"
        "box-shadow:inset 0 0 0 2px rgba(255,240,220,.35)}"
        ".num,.year,.stat{font-family:var(--num);"
        "font-variant-numeric:tabular-nums}"
        "h1,h2,h3,h4,p{margin-top:0}"
        "img{max-width:100%}"
    )
    return "\n".join(lines) + "\n"


def build_paper(root=ROOT):
    """Write web/paper.css below root and return a small build summary."""
    root = Path(root)
    content = render_paper_css()
    target = root / PAPER_CSS_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content.encode("utf-8"))
    return {
        "path": PAPER_CSS_PATH,
        "bytes": len(content.encode("utf-8")),
        "tokens": len(PAPER_TOKENS),
        "fonts": len(FONT_TOKENS),
        "circles": len(CIRCLE_ORDER),
        "external_textures": 0,
    }


def main():
    summary = build_paper(ROOT)
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
