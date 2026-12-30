"""Task 1.8.2：生成唯一正式五屏展厅入口 web/index.html。"""

import json
from pathlib import Path
import sys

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
ENTRY_SCRIPTS = (DATA_SCRIPTS + HELPER_SCRIPTS + (STORE_SCRIPT,) +
                 SCREEN_SCRIPTS + (ASSISTANT_SCRIPT, APP_SCRIPT))
SCREENS = ("prologue", "map", "atlas", "river", "brush")

_ENTRY_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="数字黄宾虹：以真实年谱数据驱动的五屏宣纸水墨交互展厅。">
<title>数字黄宾虹 · 五屏宣纸水墨展厅</title>
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20viewBox='0%200%2064%2064'%3E%3Crect%20width='64'%20height='64'%20rx='10'%20fill='%239A3B25'/%3E%3Crect%20x='3'%20y='3'%20width='58'%20height='58'%20rx='8'%20fill='none'%20stroke='%23F4F1EA'%20stroke-width='2'/%3E%3Ctext%20x='32'%20y='45'%20text-anchor='middle'%20font-size='38'%20font-family='KaiTi,STKaiti,serif'%20fill='%23F4F1EA'%3E%E8%99%B9%3C/text%3E%3C/svg%3E">
<link rel="stylesheet" href="paper.css">
<style>
.screen{position:fixed;inset:0}
#hbh-nav{position:fixed;top:12px;left:50%;transform:translate(-50%,-140%);z-index:200;display:flex;align-items:center;gap:16px;padding:8px 12px 8px 18px;border-radius:999px;background:rgba(30,22,14,.82);backdrop-filter:blur(6px);color:#F4F1EA;box-shadow:0 8px 24px rgba(21,18,14,.28);transition:transform .55s cubic-bezier(.22,.9,.3,1)}
#hbh-nav.open{transform:translate(-50%,0)}
#hbh-nav .brand{font-family:var(--seal);letter-spacing:.14em;color:#E6CFAA;font-size:15px;white-space:nowrap}
#hbh-nav .navs{display:flex;gap:6px}
#hbh-nav button{border:0;border-radius:999px;padding:6px 12px;background:transparent;color:#EFE7D8;font-size:12px}
#hbh-nav button.active{background:#B86D4F;color:#fff}
#hbh-nav .hint{font-size:11px;color:#D8CBAF;opacity:.8;white-space:nowrap}
@media(max-width:900px){#hbh-nav{gap:8px;padding:6px 8px 6px 12px}#hbh-nav .hint{display:none}#hbh-nav button{padding:5px 8px;font-size:11px}}
</style>
</head>
<body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>
<filter id="paperNoise" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.82" numOctaves="2" seed="7" stitchTiles="stitch"/><feColorMatrix type="saturate" values="0"/><feComponentTransfer><feFuncA type="linear" slope=".22"/></feComponentTransfer></filter>
<filter id="dryBrush" x="-10%" y="-10%" width="120%" height="120%"><feTurbulence type="fractalNoise" baseFrequency="0.045" numOctaves="2" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="5" xChannelSelector="R" yChannelSelector="G"/></filter>
<filter id="inkBleed" x="-10%" y="-10%" width="120%" height="120%"><feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="7" result="inkNoise"/><feDisplacementMap in="SourceGraphic" in2="inkNoise" scale="4" xChannelSelector="R" yChannelSelector="G"/></filter>
</defs></svg>
<div class="paper-grain" aria-hidden="true"><svg width="100%" height="100%"><rect width="100%" height="100%" filter="url(#paperNoise)" style="mix-blend-mode: multiply"></rect></svg></div>
<nav id="hbh-nav" aria-label="五卷导航">
  <span class="brand">数字黄宾虹</span>
  <div class="navs">
    <button type="button" data-go="prologue">卷首</button>
    <button type="button" data-go="map">生命舆图</button>
    <button type="button" data-go="atlas">实景山水</button>
    <button type="button" data-go="river">交游长河</button>
    <button type="button" data-go="brush">五笔七墨</button>
  </div>
  <span class="hint">顶端移入择卷 · ] / Alt+Tab 循环</span>
</nav>
<section id="prologue" class="screen active" aria-label="卷首序幕"></section>
<section id="map" class="screen" aria-label="第一卷 生命舆图" aria-hidden="true"></section>
<section id="atlas" class="screen" aria-label="第二卷 实景山水" aria-hidden="true"></section>
<section id="river" class="screen" aria-label="第三卷 交游长河" aria-hidden="true"></section>
<section id="brush" class="screen" aria-label="第四卷 五笔七墨" aria-hidden="true"></section>
__SCRIPT_TAGS__
</body>
</html>
"""


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _validate_sources(root):
    web = root / "web"
    for relative in (STYLESHEET,) + ENTRY_SCRIPTS:
        target = web / relative
        _require(target.is_file(), f"missing entry dependency: web/{relative}")


def render_entry(root=ROOT):
    root = Path(root)
    _validate_sources(root)
    script_tags = "\n".join(
        f'<script src="{relative}"></script>' for relative in ENTRY_SCRIPTS
    )
    return _ENTRY_TEMPLATE.replace("__SCRIPT_TAGS__", script_tags)


def build_entry(root=ROOT):
    root = Path(root)
    html = render_entry(root)
    payload = html.encode("utf-8")
    _require(not payload.startswith(b"\xef\xbb\xbf"), "entry must not contain a BOM")
    target = root / ENTRY_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return {
        "outputs": [ENTRY_PATH],
        "path": ENTRY_PATH,
        "bytes": len(payload),
        "counts": {
            "screens": len(SCREENS),
            "data": len(DATA_SCRIPTS),
            "helpers": len(HELPER_SCRIPTS),
            "modules": len(SCREEN_SCRIPTS),
            "scripts": len(ENTRY_SCRIPTS),
        },
    }


def main():
    print(json.dumps(build_entry(ROOT), ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
