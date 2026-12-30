"""Task 1.6.2：核验可直接打开的五屏交互原型结构、数据单源与关键交互契约。"""

from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]

SCREENS = ("prologue", "map", "atlas", "river", "brush")
SCRIPTS = (
    "life_journey.js",
    "hbh_overview_data.js",
    "hbh_custom_labels.js",
    "hbh_atlas_data.js",
    "hbh_river_data.js",
    "hbh_brush_data.js",
)
PALETTE = (
    "#E9DFC9", "#EFE7D8", "#E6CFAA", "#F4F1EA", "#D8CBAF", "#D5C8AC",
    "#23211C", "#15120E", "#1C150D", "#221B12", "#3A2E22", "#5A4F40",
    "#8A7757", "#8C7E68", "#9A3B25", "#A92B22", "#9A4A2C", "#2D6670",
    "#3F5E6E", "#B06A3A", "#9C4B43", "#5E7E61", "#45748A", "#A0823F",
)
CIRCLES = ("#B06A3A", "#3F5E6E", "#9C4B43", "#5E7E61", "#45748A", "#A0823F")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def validate_prototype(html):
    require(isinstance(html, str) and html, "原型 HTML 为空")
    require("\ufffd" not in html and "??" not in html, "原型含乱码或替换符")
    require(html.lstrip().startswith("<!DOCTYPE html>"), "原型缺少 HTML5 文档头")
    require(html.startswith("<!DOCTYPE html>") or "<!DOCTYPE html>" in html[:80], "HTML 头位置异常")

    for screen in SCREENS:
        require(f'id="{screen}"' in html, f"缺少屏幕层: {screen}")
        require(re.search(rf'<section id="{screen}" class="screen', html), f"屏幕层类型错误: {screen}")
    require("position:fixed;inset:0" in html, "屏幕层未使用全屏固定定位")
    require(html.count('class="screen') == 5, "全屏固定层数量必须为5")

    for script in SCRIPTS:
        require(f'src="../web/data/{script}"' in html, f"缺少外置展示脚本: {script}")
    require("globalThis.LIFE_JOURNEY =" not in html, "禁止内联硬编码漂移数据")
    require("globalThis.HBH_ATLAS =" not in html, "禁止内联作品数据")
    require("globalThis.HBH_RIVER =" not in html, "禁止内联交游数据")
    require("globalThis.HBH_BRUSH =" not in html, "禁止内联笔墨数据")
    low = html.lower()
    for forbidden in ("echarts", "chart.js", "d3.min", "cdn.", "unpkg", "jsdelivr"):
        require(forbidden not in low, f"出现禁用外链或重型皮肤: {forbidden}")
    require(not re.search(r'(?:src|href)\s*=\s*["\']https?://', html), "禁止外部资源链接")

    for color in PALETTE:
        require(color.lower() in low, f"调色板缺失: {color}")
    require(re.search(r'--circles\s*:\s*\[?', html) or all(c in html for c in CIRCLES), "六圈色板缺失")
    require('"Noto Serif SC","Source Han Serif SC","Songti SC","SimSun",serif' in html
            or '"Noto Serif SC", "Source Han Serif SC", "Songti SC", "SimSun", serif' in html,
            "中文字体栈不符")
    require('"KaiTi","STKaiti",serif' in html or '"KaiTi", "STKaiti", serif' in html,
            "印章字体栈不符")
    require('Georgia,"Times New Roman",serif' in html
            or 'Georgia, "Times New Roman", serif' in html, "数字字体栈不符")

    require('feTurbulence type="fractalNoise" baseFrequency="0.82" numOctaves="2"' in html,
            "宣纸噪声滤镜参数不符")
    require("repeating-linear-gradient(7deg" in html, "缺少 7° 帘纹")
    require("repeating-linear-gradient(95deg" in html, "缺少 95° 帘纹")
    require("mix-blend-mode:multiply" in html or "mix-blend-mode: multiply" in html,
            "宣纸噪声未使用 multiply")

    require('id="hbh-nav"' in html, "缺少导航胶囊 #hbh-nav")
    require("rgba(30,22,14,.82)" in html, "导航胶囊底色不符")
    require("backdrop-filter:blur(6px)" in html or "backdrop-filter: blur(6px)" in html,
            "导航胶囊缺少模糊")
    require("#B86D4F" in html, "导航激活色不符")
    require("2200" in html or "2.2s" in html, "导航自动收起时长不符")
    require("e.clientY<=64" in html or "clientY <= 64" in html, "顶部 64px 热区缺失")
    require('e.key==="]"' in html or "e.key === ']'" in html, "缺少 ] 替代切卷")
    require("isComposing" in html and "isContentEditable" in html, "输入法/可编辑区保护缺失")

    for frag in ("1865", "1955", "3000", "1300", "4.7", "620", "430",
                 "0.54", ".72", "2.45", ".82", "1.42", "5.5%", "16.5", "700",
                 "1.6"):
        require(frag in html, f"关键契约数值缺失: {frag}")

    require('id="world"' in html and "2400px" in html and "1400px" in html, "舆图世界画布尺寸不符")
    require("intro_hold_ms" in low or "3000" in html, "首次定帧常量缺失")
    require(("Math.max(1300,dist*4.7)" in html) or ("LEG_MIN_MS" in html and "LEG_MS_PER_PX" in html), "单程 legMs 公式不符")
    require(("620+noteN*430" in html) or ("READ_BASE_MS" in html and "READ_MS_PER_NOTE" in html), "readMs 公式不符")
    require("Math.max(.72,Math.min(2.45" in html or "0.72" in html, "缩放边界缺失")
    require("Math.max(-90,Math.min(90" in html, "平移钳位边界缺失")
    require("grid-template-columns:32px 196px minmax(0,1fr) 182px minmax(0,1fr) 206px" in html,
            "大报六栏网格不符")
    require("grid-template-rows:minmax(0,1fr) 134px 18px" in html, "大报三行网格不符")
    require("92px" in html and "180" in html, "积墨局部画布尺寸缺失")
    require("brightness(" in html and "contrast(" in html and "grayscale(" in html
            and "saturate(" in html, "积墨滤镜映射缺失")
    require("width:344px;height:476px" in html, "书童对话窗尺寸不符")
    require("height:152px" in html and "z-index:100000" in html, "像素书童尺寸/层级不符")
    require("image-rendering:pixelated" in html or "image-rendering: pixelated" in html,
            "像素书童未声明 pixelated")
    require("data-type" in html and "onMention" in html and "HBH.onMention" in html,
            "提问提及跨屏跳转协议缺失")
    require("[[人物:" in html and "[[地名:" in html, "提及格式解析缺失")
    require("api" not in low or "service.entry" in html, "离线问答缺少降级启动指令")
    require('id="atlas-modal"' in html and 'id="atlas-detail"' in html, "山水弹窗缺失")
    require("CatmullRom" in html or "catmullRom" in html or "catmull-rom" in low,
            "山水游踪曲线缺失")
    require('id="river-svg"' in html and 'id="view-life"' in html, "长河双视图缺失")
    require("sankey" in low or "桑基" in html, "桑基图缺失")
    require("grid-auto-flow:dense" in html, "作品网格密集流缺失")
    require("border-radius:50%" in html, "团扇圆形裁剪缺失")

    script = re.search(r"<script>\n(.*)</script>", html, re.S)
    require(script is not None and len(script.group(1)) > 500, "缺少交互脚本")
    require("requestAnimationFrame" in script.group(1), "缺少 rAF 动画控制")
    require("cancelAnimationFrame" in script.group(1), "缺少离屏挂起 rAF")
    require("hashchange" in script.group(1), "缺少 hash 双向同步")
    require("debounce" in script.group(1).lower() or "resizeT" in script.group(1),
            "缺少 resize 防抖")
    require("PointerCapture" in script.group(1) or "setPointerCapture" in script.group(1),
            "缺少指针捕获拖拽")


def read_prototype():
    path = ROOT / "prototype" / "index.html"
    require(path.is_file(), "原型文件尚未生成: prototype/index.html")
    raw = path.read_bytes()
    require(not raw.startswith(b"\xef\xbb\xbf"), "原型文件禁止 BOM")
    return raw.decode("utf-8")


class PrototypeChecks(unittest.TestCase):
    def test_real_prototype_contract(self):
        html = read_prototype()
        validate_prototype(html)
        self.assertEqual(html.count('class="screen'), 5)
        for name in SCREENS:
            self.assertIn(f'id="{name}"', html)
        for script in SCRIPTS:
            self.assertIn(f'src="../web/data/{script}"', html)
        print("AC-04 prototype", len(html.encode("utf-8")), "bytes, 5 screens")

    def test_source_files_clean(self):
        for rel in ("scripts/build_prototype.py", "tests/check_prototype.py"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            raw = (ROOT / rel).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM: {rel}")
            self.assertNotIn("# " + "noqa", text, f"forbidden noqa: {rel}")
            self.assertNotIn("type: " + "ignore", text, f"forbidden type ignore: {rel}")
        build_text = (ROOT / "scripts/build_prototype.py").read_text(encoding="utf-8")
        for script in SCRIPTS:
            self.assertIn(script, build_text)
        for name in SCREENS:
            self.assertIn(f'id="{name}"', read_prototype())

    def test_sources_exist_and_are_batch_consistent(self):
        import json
        pairs = {
            "data/life_journey.json": "web/data/life_journey.js",
            "data/overview.json": "web/data/hbh_overview_data.js",
            "data/custom_labels.json": "web/data/hbh_custom_labels.js",
            "data/atlas.json": "web/data/hbh_atlas_data.js",
            "data/river.json": "web/data/hbh_river_data.js",
            "data/brush.json": "web/data/hbh_brush_data.js",
        }
        for json_rel, js_rel in pairs.items():
            data = json.loads((ROOT / json_rel).read_text(encoding="utf-8"))
            self.assertIsInstance(data, dict)
            self.assertTrue(data)
            self.assertTrue((ROOT / js_rel).is_file(), js_rel)
            self.assertIn("globalThis.", (ROOT / js_rel).read_text(encoding="utf-8")[:60])
        atlas = json.loads((ROOT / "data/atlas.json").read_text(encoding="utf-8"))
        river = json.loads((ROOT / "data/river.json").read_text(encoding="utf-8"))
        self.assertEqual(len(atlas["outputs"]["places"]), 18)
        self.assertEqual(len(atlas["outputs"]["categories"]), 8)
        self.assertEqual(len({row["artwork_id"] for row in atlas["outputs"]["works"]}),
                         atlas["counts"]["works"])
        self.assertEqual(len({row["person_id"] for row in river["persons"]}),
                         len(river["persons"]))

    def test_mutated_missing_screen_is_rejected(self):
        bad = read_prototype().replace('id="river"', 'id="river-removed"', 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_prototype(bad)
        self.assertIn("屏幕层", str(ctx.exception))

    def test_mutated_palette_is_rejected(self):
        bad = read_prototype().replace("#E9DFC9", "#FFFFFF")
        with self.assertRaises(AssertionError) as ctx:
            validate_prototype(bad)
        self.assertIn("调色板", str(ctx.exception))

    def test_mutated_external_source_is_rejected(self):
        bad = read_prototype().replace(
            '<script src="../web/data/life_journey.js"></script>', "", 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_prototype(bad)
        self.assertIn("外置展示脚本", str(ctx.exception))

    def test_mutated_forbidden_library_is_rejected(self):
        bad = read_prototype().replace("</body>", "<!-- echarts --></body>", 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_prototype(bad)
        self.assertIn("禁用", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)


def validate_reopen_fixes(html):
    require("lines:[]" in html, "MAP.lines 未初始化")
    require("(MAP.lines||[]).forEach" in html, "drawLines 缺少 lines 守卫")
    require("Math.max(vw/2400,vh/1400)" in html, "地图基础缩放未覆盖整个视口")
    require("clampMapOrigin" in html and 'MAP.focus=MAP.projected["杭州"]' in html,
            "地图聚焦或边界钳制缺失")
    require(".river-main{position:relative;flex:1 1 0;min-width:0;height:100vh;overflow:hidden}" in html,
            "长河主区弹性布局未修复")
    require("Math.max(main.clientWidth||(window.innerWidth-366),600)" in html,
            "长河画布宽度防护缺失")
    require("Math.max(main.clientHeight||window.innerHeight,500)" in html,
            "长河画布高度防护缺失")
    require('const nav=$("#hbh-nav");if(nav)nav.classList.remove("open");' in html,
            "切屏未立即收起顶部导航")
    require("e.clientY<=44" in html, "顶部 44px 热区缺失")
    require("#assistant .pixel{height:84px" in html, "像素书童未缩放至 84px")
    require("#brush.active ~ #assistant{bottom:154px}" in html, "笔墨屏书童未上移避让")
    require('const shapes=["","square","tall"];' in html, "作品卡仍使用圆形强塞长标题")
    require("text-overflow:ellipsis" in html and "white-space:nowrap" in html,
            "作品卡缺少省略防截断")


class PrototypeReopenRegressionChecks(unittest.TestCase):
    def test_reopen_map_lines_and_full_viewport_contract(self):
        html = read_prototype()
        validate_reopen_fixes(html)
        self.assertIn("lines:[]", html)
        self.assertIn("(MAP.lines||[]).forEach", html)
        self.assertIn("Math.max(vw/2400,vh/1400)", html)
        self.assertIn('MAP.focus=MAP.projected["杭州"]', html)
        bad = html.replace("(MAP.lines||[]).forEach", "MAP.lines.forEach", 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_reopen_fixes(bad)
        self.assertIn("lines 守卫", str(ctx.exception))
        bad_scale = html.replace("Math.max(vw/2400,vh/1400)", "Math.min(vw/2400,vh/1400)", 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_reopen_fixes(bad_scale)
        self.assertIn("基础缩放", str(ctx.exception))

    def test_reopen_river_layout_and_canvas_guards(self):
        html = read_prototype()
        self.assertIn("flex:1 1 0;min-width:0", html)
        self.assertIn("Math.max(main.clientWidth||(window.innerWidth-366),600)", html)
        self.assertIn("Math.max(main.clientHeight||window.innerHeight,500)", html)
        bad = html.replace(".river-main{position:relative;flex:1 1 0;min-width:0;height:100vh;overflow:hidden}",
                           ".river-main{position:relative;flex:1 1 minmax(0,1fr);min-width:0;height:100vh;overflow:hidden}", 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_reopen_fixes(bad)
        self.assertIn("长河主区", str(ctx.exception))
        bad_guard = html.replace("Math.max(main.clientHeight||window.innerHeight,500)",
                                 "main.clientHeight")
        with self.assertRaises(AssertionError) as ctx:
            validate_reopen_fixes(bad_guard)
        self.assertIn("高度防护", str(ctx.exception))

    def test_reopen_nav_collapses_and_requires_top_44px(self):
        html = read_prototype()
        self.assertIn('const nav=$("#hbh-nav");if(nav)nav.classList.remove("open");', html)
        self.assertIn("e.clientY<=44", html)
        bad = html.replace("e.clientY<=64&&e.clientY<=44", "e.clientY<=64", 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_reopen_fixes(bad)
        self.assertIn("44px", str(ctx.exception))
        bad_nav = html.replace('const nav=$("#hbh-nav");if(nav)nav.classList.remove("open");', '', 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_reopen_fixes(bad_nav)
        self.assertIn("收起顶部导航", str(ctx.exception))

    def test_reopen_assistant_scale_and_brush_docking(self):
        html = read_prototype()
        self.assertIn("#assistant .pixel{height:84px", html)
        self.assertIn("#brush.active ~ #assistant{bottom:154px}", html)
        bad = html.replace("#assistant .pixel{height:84px", "#assistant .pixel{height:152px", 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_reopen_fixes(bad)
        self.assertIn("84px", str(ctx.exception))
        bad_dock = html.replace("#brush.active ~ #assistant{bottom:154px}", "", 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_reopen_fixes(bad_dock)
        self.assertIn("上移避让", str(ctx.exception))

    def test_reopen_atlas_cards_remove_round_clipping(self):
        html = read_prototype()
        self.assertIn('const shapes=["","square","tall"];', html)
        self.assertIn("text-overflow:ellipsis", html)
        self.assertNotIn('const shapes=["","square","tall","round"];', html)
        bad = html.replace('const shapes=["","square","tall"];',
                           'const shapes=["","square","tall","round"];', 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_reopen_fixes(bad)
        self.assertIn("圆形", str(ctx.exception))
        bad_ellipsis = html.replace("text-overflow:ellipsis", "text-overflow:clip")
        with self.assertRaises(AssertionError) as ctx:
            validate_reopen_fixes(bad_ellipsis)
        self.assertIn("省略", str(ctx.exception))


def validate_real_asset_wiring(html):
    import json
    manifest = json.loads((ROOT / "assets" / "manifest.json").read_text(encoding="utf-8"))
    manifest_paths = set()
    zone_paths = {}
    for zone in ("artworks", "avatar", "landscapes", "maps", "portraits", "thumbnails"):
        rows = manifest.get(zone)
        require(isinstance(rows, list) and rows, f"清单缺少区域: {zone}")
        zone_paths[zone] = {row["path"] for row in rows}
        for row in rows:
            require(row.get("status") == "ok", f"素材未就绪: {row.get('path')}")
            require(row["path"].startswith("assets/"), f"素材路径非 assets 相对路径: {row['path']}")
            manifest_paths.add(row["path"])

    match = re.search(r"<script>globalThis\.HBH_ASSETS=(.*?);</script>", html, re.S)
    require(match is not None, "未内嵌同批 assets/manifest.json 资产索引")
    assets = json.loads(match.group(1))
    require(assets["avatar"] == "../" + manifest["avatar"][0]["path"], "书童头像未取自清单")
    require(assets["map"] == "../" + manifest["maps"][0]["path"], "舆图底图未取自清单")
    require(assets["baseMap"] == "../" + manifest["landscapes"][0]["path"], "山水底图未取自清单")
    for zone in ("thumbnails", "artworks", "portraits"):
        expected = {}
        for row in manifest[zone]:
            expected.setdefault(row["object_id"], set()).add("../" + row["path"])
        require(set(assets[zone]) == set(expected), f"内嵌 {zone} 键集与清单不一致")
        for key, value in assets[zone].items():
            require(value in expected[key], f"内嵌 {zone} 路径不在清单: {key}")
            require(value.startswith("../assets/"), f"内嵌 {zone} 未使用相对路径: {value}")

    referenced = set(re.findall(r"\.\./assets/[A-Za-z0-9_./-]+", html))
    require(len(referenced) > 10, "原型缺少真实素材相对路径引用")
    for rel in referenced:
        require(rel.startswith("../assets/"), f"素材路径前缀错误: {rel}")
        require(rel[3:] in manifest_paths, f"原型引用了清单未登记的素材: {rel}")
    require(not re.search(r'(?:src|href)\s*=\s*["\'](?:https?:)?//', html), "原型含外链资源")

    require('<div class="pro-portrait">\n        <svg' not in html, "卷首仍保留 SVG 占位人像")
    require('<div class="pro-portrait"><img src="../assets/portraits/hbh_portrait.png" alt="黄宾虹晚年留影"'
            in html, "卷首未用真实黄宾虹晚年留影")
    require("object-fit:cover;object-position:center 15%;filter:sepia(.16) contrast(1.04)" in html,
            "卷首肖像裁切或滤镜参数不符")

    require('<img class="map-image" src="../assets/maps/china_1892_liumingjie_2560.jpg" alt="1892 古今地舆全图">'
            in html, "舆图底层未用 1892 古今地舆全图")
    require("opacity:.38;filter:sepia(.50) saturate(.58) contrast(.76) brightness(.92);mix-blend-mode:multiply"
            in html, "舆图底图叠印参数不符")
    require('name==="黄山"?{x:-12,y:-14,a:"end"}:name==="歙县"?{x:10,y:8,a:"start"}'
            in html, "黄山/歙县邻近标签偏移缺失")
    lines_fn = re.search(r"function drawLines\(\)\{([^\n]*)\}", html)
    require(lines_fn is not None, "缺少 drawLines 函数")
    require("setAttribute(\"d\"" not in lines_fn.group(1), "drawLines 仍用屏幕坐标重写路线 d")
    require("MAP.projected" in lines_fn.group(1),
            "drawLines 未使用 2400x1400 投影坐标")

    require('<img class="baseMap" src="../assets/landscapes/shanshui_base.png" alt="实景山水底图">'
            in html, "第二屏缺少真实山水底图")
    require('<rect width="1200" height="900" fill="url(#qg)"/>' not in html,
            "第二屏 SVG 实色底仍遮挡真实山水底图")
    require('loading="lazy"' in html and "atlasThumb(w)" in html,
            "右栏作品未按 manifest 缩略图懒加载")
    require("ASSETS.artworks[w.artwork_id]" in html and 'class="atlas-detail-img"' in html,
            "作品详阅未展示 ../assets/artworks 高清大图")
    require("const shapes=[\"\",\"square\",\"tall\"];" in html,
            "无图作品仍应保持简洁文字卡布局")

    require("function portraitOf(p)" in html and "ASSETS.portraits[p.standard_name]" in html,
            "第三屏未按 standard_name/person_id 查真实肖像")
    for name, rel in (
        ("傅雷", "fu-lei.jpg"), ("许承尧", "xu-chengyao.jpg"), ("蔡守", "cai-shou.jpg"),
        ("黄节", "huang-jie.jpg"), ("齐白石", "qi-baishi.jpg"), ("张大千", "zhang-daqian.jpg"),
        ("徐悲鸿", "xu-beihong.jpg"), ("柳亚子", "liu-yazi.jpg"), ("王一亭", "wang-yiting.jpg"),
        ("叶恭绰", "ye-gongchuo.jpg"), ("俞剑华", "yu-jianhua.jpg"), ("张善孖", "zhang-shanzi.jpg"),
        ("陈去病", "chen-qubing.jpg"),
    ):
        require(assets["portraits"].get(name) == "../assets/portraits/" + rel,
                f"人物肖像映射不符: {name}")
        require("../assets/portraits/" + rel in html, f"原型缺少人物肖像引用: {name}")
    require('pic?`<img src="${esc(pic)}"' in html and "object-position:center 15%" in html,
            "浮卡或档案未渲染真实肖像")
    require("const rowH=Math.max(20," in html and 'main.style.overflow="auto"' in html,
            "生命线 48 人名仍纵向挤压")

    require('<img src="../assets/portraits/hbh_portrait.png" alt="黄宾虹小像"' in html,
            "第四屏左上小像未用真实肖像")
    require('brush_bai_ni_yunlin.jpg' in html and 'style="width:100%;height:100%;object-fit:cover;display:block"'
            in html, "白宾虹主图未用真实画作或裁切覆盖")
    require('brush_hei_huangshan_tangkou.jpg' in html and 'brush_cengluan_feipu.jpg' in html
            and 'brush_heibinhong_shanshui.jpg' in html, "黑宾虹绝笔或晚年积墨双卡未用真实画作")
    require('inkImage.src="../assets/artworks/brush_heibinhong_shanshui.jpg"' in html
            and "ctx.drawImage(inkImage,0,0,180,180)" in html, "积墨 Canvas 未基于实图叠加渲染")
    require(".bt-track .bt-node:nth-child(5){color:#EFE7D8}" in html,
            "第五个变法节点文字未改亮米色 #EFE7D8")

    require('<img class="sprite" src="../assets/avatar/hbh_sprite.png" alt="黄宾虹小像" draggable="false">'
            in html, "书童未用真实小像")
    require('<svg class="pixel"' not in html, "书童仍保留像素方块 SVG")
    require("#assistant .sprite{height:92px" in html, "书童小像高度未约 92px")
    require("#assistant{right:96px}" in html, "书童未右移至 right:96px")
    require("#brush.active ~ #assistant{right:96px;bottom:260px}" in html,
            "第四屏书童未避让 1955 绝笔数字")
    require('<img class="chat-head-sprite" src="../assets/avatar/hbh_sprite.png" alt="黄宾虹小像">'
            in html, "聊天窗头部缺少同款小头像")


class PrototypeRealAssetRegressionChecks(unittest.TestCase):
    def test_manifest_index_and_real_image_references(self):
        html = read_prototype()
        validate_real_asset_wiring(html)
        self.assertIn("../assets/portraits/hbh_portrait.png", html)
        self.assertIn("../assets/maps/china_1892_liumingjie_2560.jpg", html)
        self.assertIn("../assets/landscapes/shanshui_base.png", html)
        self.assertIn("../assets/avatar/hbh_sprite.png", html)

    def test_real_assets_manifest_rejects_missing_or_shifted_image(self):
        html = read_prototype()
        bad_map = html.replace(
            '<img class="map-image" src="../assets/maps/china_1892_liumingjie_2560.jpg" alt="1892 古今地舆全图">',
            '<div class="map-base"></div>', 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_real_asset_wiring(bad_map)
        self.assertIn("1892 古今地舆全图", str(ctx.exception))

        bad_svg = html.replace(
            '<div class="pro-portrait"><img src="../assets/portraits/hbh_portrait.png"',
            '<div class="pro-portrait">\n        <svg viewBox="0 0 364 496"><rect width="364" height="496"/></svg></div><img src="../assets/portraits/hbh_portrait.png"', 1)
        self.assertNotEqual(bad_svg, html)
        with self.assertRaises(AssertionError) as ctx:
            validate_real_asset_wiring(bad_svg)
        self.assertIn("SVG", str(ctx.exception))

        bad_draw = html.replace(
            'function drawLines(){(MAP.lines||[]).forEach(l=>{if(!l||!l.el)return;const a=MAP.projected[l.from],b=MAP.projected[l.to];if(!a||!b)return;});}',
            'function drawLines(){(MAP.lines||[]).forEach(l=>{const target=l.el;if(!target)return;const a=MAP.projected[l.from],b=MAP.projected[l.to];if(!a||!b)return;target.setAttribute("d","M0 0");});}', 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_real_asset_wiring(bad_draw)
        self.assertIn("屏幕坐标", str(ctx.exception))

        bad_asset = html.replace("../assets/portraits/fu-lei.jpg", "../assets/portraits/not-in-manifest.jpg", 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_real_asset_wiring(bad_asset)
        self.assertIn("清单", str(ctx.exception))

        bad_sprite = html.replace(
            '<img class="sprite" src="../assets/avatar/hbh_sprite.png" alt="黄宾虹小像" draggable="false">',
            '<svg class="pixel"></svg>', 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_real_asset_wiring(bad_sprite)
        self.assertIn("书童", str(ctx.exception))

    def test_real_assets_brush_and_river_negative_guards(self):
        html = read_prototype()
        bad_brush = html.replace(".bt-track .bt-node:nth-child(5){color:#EFE7D8}", "", 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_real_asset_wiring(bad_brush)
        self.assertIn("变法节点", str(ctx.exception))

        bad_canvas = html.replace(
            'inkImage.src="../assets/artworks/brush_heibinhong_shanshui.jpg"',
            'inkImage.src="data:image/png;base64,"', 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_real_asset_wiring(bad_canvas)
        self.assertIn("积墨 Canvas", str(ctx.exception))

        bad_life = html.replace("const rowH=Math.max(20,", "const rowH=Math.max(4,", 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_real_asset_wiring(bad_life)
        self.assertIn("生命线", str(ctx.exception))

        bad_pos = html.replace("#assistant{right:96px}", "#assistant{right:24px}", 1)
        with self.assertRaises(AssertionError) as ctx:
            validate_real_asset_wiring(bad_pos)
        self.assertIn("书童", str(ctx.exception))


def validate_map_polish(html):
    require("/* map polish 1.6.2 */" in html, "第一屏定向打磨样式缺失")
    title_block = re.search(r'<div class="map-title">.*?</div>\s*<svg id="screenLines"', html, re.S)
    require(title_block is not None, "左上标题结构缺失")
    title = title_block.group(0)
    require("/ 生命舆图" not in title, "左上标题仍保留斜杠排版")
    require('<div class="eyebrow">年谱数字人文</div>' in title, "左上小眉文字不符")
    require('<span class="title-line"><span class="red">黄</span>宾虹</span><span class="title-line">生命舆图</span>' in title,
            "标题两行双色排版不符")
    require('<div class="map-dates">1865—1955</div>' in title, "标题下朱砂底线年份缺失")
    require("一条朱砂线标出四次居所转换；" in title and "青线标出当年的往返游历。" in title,
            "标题两行极简说明不符")
    require('class="lg"' in title and 'class="lg cyan"' in title, "红青两行图例缺失")
    require('<div class="seal map-seal">虹</div>' in title, "虹印章独立元素缺失")
    require(title.index('map-seal') > title.index('当年往返'), "虹印章未置于图例下方")
    require("border-bottom:2px solid var(--red)" in html and "border:2px solid var(--red)" in html,
            "朱砂底线或红框空心印样式缺失")

    require('<h3 id="map-side-title"></h3>' in html, "右栏顶部仍保留多余标题")
    require('#map-side h3#map-side-title{display:none' in html, "右栏默认标题未隐藏")
    require("#map-year{width:100%;text-align:right;font-size:60px" in html, "朱砂年份未右对齐")
    require("#map-res{width:100%;text-align:right" in html, "定居与岁数未右对齐")
    require('id="map-notes-title">本年记录' in html, "本年记录小标题缺失")
    require("#map-core{font-size:23px;font-weight:700" in html, "当年核心概括字号字重不符")
    require('id="map-action"' in html and "沿青线查看本年行程" in html, "当年行动提示缺失")
    require(".note .tag{flex:0 0 24px;width:24px;height:22px;background:transparent;color:var(--red2)" in html,
            "记录单字标签仍为实心红块")
    require("border-bottom:1px solid var(--red)" in html and "-webkit-line-clamp:2" in html,
            "记录标签下划线或正文两行截断缺失")
    require("function buildNotes(year)" in html and "RV.persons" in html and "BR.quotes" in html,
            "本年记录未取同批真实交游与创作数据")
    require("function openDetail(n)" in html and "#map-detail" in html, "记录原文详阅卡缺失")

    require("function baseZoomFor(year,place)" in html, "动态镜头基准缩放函数缺失")
    for z in ("1.5", "1.48", "1.25", "1.44"):
        require(z in html, f"镜头基准缩放缺失: {z}")
    require("function travelZoomFor(year,res,dest,dist)" in html and "Math.max(.8,Math.min(1.2,1.48-dist/1400))" in html,
            "长途动态拉远范围 0.8–1.2 缺失")
    require('const far=["广州","桂林","香港","成都","重庆","漓江"]' in html,
            "长途目的地集合不完整")
    require("function setCameraTarget(x,y,z,instant)" in html and "m.camDur=620" in html
            and "cubic-bezier(.25,1,.5,1)" in html, "静止缓动推拉 620ms 缺失")
    require("setCameraTarget(pt.x,pt.y,z,true)" in html, "游历点未实时紧跟随镜头")
    require("Math.max(.72,Math.min(2.45,oldZ" in html and "Math.max(-90,Math.min(90,tx))" in html,
            "暂停滚轮缩放或拖拽钳位不符")
    require("clampMapOrigin" in html and "Math.max(vw/2400,vh/1400)" in html,
            "地图边界钳制或基础缩放缺失")

    require("function cityRadius(name)" in html and "Math.max(5,Math.min(13" in html,
            "城市圆点 5–13px 半径规则缺失")
    require('core:["金华","歙县","黄山","杭州","苏州","上海","南京","北京"]' in html,
            "重点城市集合不符")
    for name in ("扬州", "镇江", "无锡", "嘉兴", "绍兴", "宁波", "芜湖", "安庆", "武汉", "长沙", "福州", "广州", "桂林", "成都", "重庆"):
        require(name in html, f"次级城市缺失: {name}")
    require("extraCities" in html and "lat:32.20,lng:119.45" in html and "lat:25.28,lng:110.29" in html,
            "次级城市经纬落点缺失")
    require("\"font-size\":imp?23:15" in html and "\"stroke-width\":imp?5:4" in html,
            "重点城与次级城字号描边层级不符")
    require("opacity=hit?1:.24" in html, "未到城市压暗 0.24 缺失")
    require("selected?2.5:current?1.4:0" in html and 'stroke",selected?COLORS.red:current?COLORS.red:COLORS.blue' in html,
            "当前定居城朱砂细环缺失")

    require("[4,6,5,5][i%4]" in html and "url(#dryBrush)" in html, "四段迁居红线粗细或枯笔纹理缺失")
    require('stroke:"#BFA77F"' in html, "红线底部淡褐轨迹缺失")
    require('"stroke-dasharray":len,"stroke-dashoffset":len*(1-mp)' in html, "红线未随年份逐段铺展")
    require("isFuture?.025:isPast?.18:.44" in html, "青线未来/往年/当年透明度不符")
    require('"stroke-width":2.55' in html and 'r:5,fill:COLORS.paper,stroke:COLORS.blue' in html,
            "在途亮青与白边动点缺失")
    require("p/.16,(1-p)/.16" in html, "在途淡入淡出 16% 缺失")
    require("Math.max(LEG_MIN_MS,dist*LEG_MS_PER_PX)" in html, "青线匀速时长公式缺失")
    require("function pointOnLeg(a,b,bz,p)" in html and "item.legs" in html,
            "同年多段游历顺序播放缺失")
    require("if(m.play<INTRO_HOLD_MS)" in html, "首屏静止 3 秒定帧缺失")
    require("c1x=sx+dx*0.42,c1y=sy" in html and 'r:1.7,fill:"#3A2E22"' in html,
            "记录跨界贝塞尔引线或城市端墨点缺失")
    require("function cityHistory(name)" in html and "按年份排列" in html,
            "暂停点城市后的全史列表缺失")
    require('if(state.map.city)return;' in html, "城市态未清空年度引线")

    require("#map-timeline{left:0;right:340px" in html, "时间线未收在右栏左边缘外")
    require("#map-track::before{content:\"\";position:absolute;left:0;right:0;top:18px;height:1px" in html,
            "时间轴细横线缺失")
    require('names={"歙县/金华":"徽州／金华","上海":"上海","北平":"北平","杭州":"杭州"}' in html,
            "四阶段显示名称不符")
    require(".period-band.cur{color:var(--red2);font-weight:700;border-top-color:var(--red2)" in html,
            "当前阶段名与顶线未变红")
    require("const ticks=[1865,1873,1886,1907,1912,1928,1937,1948,1955]" in html,
            "时间轴关键年份刻度不符")
    require("#map-toggle{position:absolute;right:calc(340px + 18px);bottom:104px" in html
            and "text-decoration:underline" in html, "暂停继续文字按钮位置或下划线不符")


class PrototypeMapPolishChecks(unittest.TestCase):
    def test_map_polish_contract(self):
        html = read_prototype()
        validate_map_polish(html)
        self.assertNotIn("/ 生命舆图", html)
        self.assertIn("虹", html)
        self.assertIn("徽州／金华", html)

    def test_map_polish_negative_assertions(self):
        html = read_prototype()
        cases = (
            ('<div class="seal map-seal">虹</div>', '<div class="seal">虹</div>', "印章"),
            ("Math.max(.72,Math.min(2.45", "Math.max(.1,Math.min(9", "缩放"),
            ("[4,6,5,5][i%4]", "[1,1,1,1][i%4]", "迁居红线"),
            ("isFuture?.025:isPast?.18:.44", "isFuture?.9:isPast?.9:.9", "青线"),
            ("徽州／金华", "徽州", "四阶段"),
            ("right:calc(340px + 18px)", "right:10px", "暂停继续"),
        )
        for old, new, expected in cases:
            bad = html.replace(old, new, 1)
            self.assertNotEqual(bad, html, f"变异未生效: {old}")
            with self.assertRaises(AssertionError) as ctx:
                validate_map_polish(bad)
            self.assertIn(expected, str(ctx.exception))


import json


MAP_ROUND2_COORDS = {
    "金华": [1582, 908], "歙县": [1490, 846], "黄山": [1452, 805],
    "杭州": [1700, 812], "绍兴": [1748, 846], "宁波": [1840, 884],
    "嘉兴": [1766, 760], "苏州": [1736, 724], "上海": [1824, 720],
    "无锡": [1694, 692], "南京": [1588, 684], "扬州": [1598, 628],
    "镇江": [1616, 596], "芜湖": [1512, 726], "安庆": [1378, 778],
    "武汉": [1288, 836], "长沙": [1262, 1008], "福州": [1685, 1050],
    "武夷山": [1575, 998], "桂林": [1160, 1112], "广州": [1352, 1192],
    "香港": [1418, 1254], "北京": [1485, 250], "天津": [1552, 318],
    "济南": [1515, 470], "泰山": [1520, 492], "成都": [852, 878],
    "重庆": [960, 960], "峨眉山": [782, 936],
}


def validate_map_round2(html):
    require(
        "#world,.map-image,#map-svg{position:absolute;left:0;top:0;width:2400px;height:1400px;transform-origin:0 0}"
        in html,
        "第一屏世界/底图/AR地图未固定为绝对定位 2400x1400",
    )
    require(".map-title{position:absolute;left:58px;top:42px;width:265px" in html,
            "第一屏标题未绝对叠放")
    require("#map-side{position:absolute;right:0;top:0;bottom:92px;width:340px" in html,
            "右侧 340px 宣纸信息栏未绝对定位")
    require("#map-timeline{left:0;right:340px;bottom:0;height:92px" in html,
            "底部时间轴未收在右栏之外绝对定位")
    require("#screenLines{position:absolute;inset:0;width:100%;height:100%;z-index:29" in html,
            "跨界引线层未绝对叠放")
    require('<link rel="icon" href="data:,">' in html, "缺少空 data URI favicon")

    coords_match = re.search(r"const MAP_COORDS=(\{.*?\});", html, re.S)
    require(coords_match is not None, "缺少古地图版面坐标表 MAP_COORDS")
    coords = json.loads(coords_match.group(1))
    require(coords == MAP_ROUND2_COORDS, "古地图版面坐标与 29 城规范映射不符")
    require("MAP.projected[name]={x:MAP_COORDS[name][0],y:MAP_COORDS[name][1]}" in html,
            "城市节点未直接采用古地图版面坐标")
    require("const MAP_MINOR=" in html and 'if(minor)label.style.display="none"' in html,
            "小景点标签未默认收起")
    require("c.grp.style.opacity=1" in html, "未到访城市未保持清晰墨色")
    require("c.grp.style.opacity=hit" not in html, "城市仍按到访与否压暗")
    require("c.ring.setAttribute(\"class\",current||selected?\"pulse\":\"\")" in html
            and "@keyframes mapPulse" in html, "当前定居城朱砂脉动环缺失")

    map_svg = re.search(r'<svg class="map" id="map-svg".*?</svg>', html, re.S)
    require(map_svg is not None, "缺少 #map-svg")
    require('<filter id="dryBrush">' in map_svg.group(0), "#map-svg 自身 defs 缺少 dryBrush")
    require(html.count('id="dryBrush"') == 1, "dryBrush 滤镜定义重复或缺失")

    notes_match = re.search(r"const MAP_NOTES=(\{.*?\}),MAP_CITY=(\{.*?\});", html, re.S)
    require(notes_match is not None, "缺少按年真实年谱短句 MAP_NOTES/MAP_CITY")
    notes = json.loads(notes_match.group(1))
    city = json.loads(notes_match.group(2))
    require(len(notes) == 91 and "1865" in notes and "1955" in notes,
            "年谱短句未覆盖 1865–1955 逐年")
    for year in range(1865, 1956):
        rows = notes.get(str(year), [])
        require(1 <= len(rows) <= 5, f"年度记录条数越界: {year}")
        for row in rows:
            require(row.get("city") in MAP_ROUND2_COORDS, f"记录绑定非法城市: {row.get('city')}")
            require(row.get("body") and row.get("title") and row.get("tag"), f"记录字段不全: {year}")
            require(not re.search(r"para_\d+:\d+:\d+", row.get("body", "")), "记录含内部编号")
            require("同批年谱本年共载" not in row.get("body", "")
                    and "条事件" not in row.get("body", ""), "记录含凑数计数文案")
    cities_1865 = {row["city"] for row in notes["1865"]}
    require({"金华", "歙县", "黄山", "南京", "杭州"} <= cities_1865,
            "1865 年记录未连出金华/歙县/黄山/南京/杭州")
    require(city.get("上海") and city.get("杭州"), "城市全史清单空或缺失")
    for rows in city.values():
        require(rows == sorted(rows, key=lambda r: (r["year"], r["title"])),
                "城市全史未按年份升序")
        for row in rows:
            require(not re.search(r"para_\d+:\d+:\d+", row.get("body", "")),
                    "城市全史含内部编号")

    require("s.setAttribute(\"data-year\",String(y))" in html,
            "时间轴关键刻度缺少 data-year 属性")
    require("s.addEventListener(\"click\",ev=>{ev.stopPropagation();jumpYear(y);})" in html,
            "时间轴关键刻度缺少点击跳年")
    jump = re.search(r"function jumpYear\(year\)\{(.*?)function ", html, re.S)
    require(jump is not None and "renderYear(year,0,false,it,true)" in jump.group(1)
            and "applyMapView()" in jump.group(1),
            "跳年未刷新记录/线路/相机")


class PrototypeMapRound2Checks(unittest.TestCase):
    def test_map_round2_contract(self):
        html = read_prototype()
        validate_map_round2(html)
        self.assertIn("data-year", html)
        self.assertIn("MAP_COORDS", html)

    def test_map_round2_negative_assertions(self):
        html = read_prototype()
        cases = (
            ("#world,.map-image,#map-svg{position:absolute;left:0;top:0;width:2400px;height:1400px;transform-origin:0 0}",
             "#world,.map-image,#map-svg{position:relative}", "绝对定位"),
            ('<link rel="icon" href="data:,">', "", "favicon"),
            ("c.grp.style.opacity=1", "c.grp.style.opacity=hit?1:.24", "清晰墨色"),
            ('<filter id="dryBrush">', '<filter id="dryBrushX">', "dryBrush"),
            ('s.setAttribute("data-year",String(y))', 's.setAttribute("data-tick",String(y))', "data-year"),
        )
        for old, new, expected in cases:
            bad = html.replace(old, new, 1)
            self.assertNotEqual(bad, html, f"变异未生效: {old[:30]}")
            with self.assertRaises(AssertionError) as ctx:
                validate_map_round2(bad)
            self.assertIn(expected, str(ctx.exception))
        notes_match = re.search(r"const MAP_NOTES=(\{.*?\}),MAP_CITY=(\{.*?\});", html, re.S)
        rows = json.loads(notes_match.group(1))
        rows["1865"][0]["body"] = "para_104649:0:41"
        bad_notes = html[:notes_match.start(1)] + json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + html[notes_match.end(1):]
        with self.assertRaises(AssertionError) as ctx:
            validate_map_round2(bad_notes)
        self.assertIn("内部编号", str(ctx.exception))


MAP_ROUND3_EXPECTED_LABEL_ANCHORS = (
    'name==="安庆"?{x:-11,y:5,a:"end"}',
    'name==="黄山"?{x:11,y:-12,a:"start"}',
)


def validate_map_round3(html):
    require("#map-side{bottom:0;padding-bottom:28px}" in html,
            "右栏未拉到底，右下角仍有 92px 缺口")
    require("#map-notes .note span{display:block;-webkit-line-clamp:unset;overflow:visible}" in html,
            "记录正文仍被两行截断")
    for frag in MAP_ROUND3_EXPECTED_LABEL_ANCHORS:
        require(frag in html, f"城市标签偏移不符: {frag}")
    require('const MAP_MINOR=["峨眉山"]' in html, "泰山/武夷山仍归入默认隐藏小景点")
    require('if(name==="泰山"||name==="武夷山"){label.setAttribute("font-size",16);label.setAttribute("font-weight",700);}' in html,
            "泰山/武夷山地名未清晰标注")
    m = re.search(r"const MAP_NOTES=(\{.*?\}),MAP_CITY=(\{.*?\});", html, re.S)
    require(m is not None, "缺少 MAP_NOTES/MAP_CITY")
    notes = json.loads(m.group(1))
    for y in ("1865", "1928"):
        for row in notes[y]:
            title, body = row["title"], row["body"]
            require(title and title != body[:16], "记录标题仍截取正文前16字")
            require(not body.startswith(title), "记录标题与正文开头重复")
            require(len(title) <= 12, f"记录标题过长: {title}")
    require([row["title"] for row in notes["1865"]] == ["金华", "歙县", "黄山", "南京", "杭州"],
            "1865 年记录标题未改为城市名")
    require(any(row["city"] == "广州" and row["title"] == "广州｜觅画" for row in notes["1928"]),
            "1928 广州记录未改为简短主题标题")
    require("const isCur=t.year===year;" in html, "当年往返游历线未单独识别")
    require('"stroke-width":isCur?2:1.05' in html, "当年往返线线宽未设为约2px")
    require('if(isCur){base.setAttribute("stroke-width",2);base.setAttribute("opacity",.82);base.setAttribute("stroke",COLORS.blue);}' in html,
            "当年往返线未以 2px/0.82 青色清晰显示")
    require('if(state.map.paused){active.setAttribute("stroke-width",2);active.setAttribute("opacity",.82*fade);}' in html,
            "暂停时在途青线未收至 2px/0.82")


class PrototypeMapRound3Checks(unittest.TestCase):
    def test_map_round3_contract(self):
        html = read_prototype()
        validate_map_round3(html)
        self.assertIn("#map-side{bottom:0", html)
        self.assertIn("广州｜觅画", html)

    def test_map_round3_negative_assertions(self):
        html = read_prototype()
        cases = (
            ("#map-side{bottom:0;padding-bottom:28px}", "#map-side{bottom:92px;padding-bottom:28px}", "92px"),
            ('name==="安庆"?{x:-11,y:5,a:"end"}', 'name==="安庆"?{x:10,y:5,a:"start"}', "安庆"),
            ('name==="黄山"?{x:11,y:-12,a:"start"}', 'name==="黄山"?{x:-12,y:-14,a:"end"}', "黄山"),
            ('const MAP_MINOR=["峨眉山"]', 'const MAP_MINOR=["泰山","峨眉山","武夷山"]', "泰山/武夷山"),
            ('if(isCur){base.setAttribute("stroke-width",2);base.setAttribute("opacity",.82);base.setAttribute("stroke",COLORS.blue);}',
             'if(isCur){base.setAttribute("stroke-width",1.05);base.setAttribute("opacity",.44);}', "2px/0.82"),
            ('#map-notes .note span{display:block;-webkit-line-clamp:unset;overflow:visible}',
             '#map-notes .note span{display:-webkit-box;-webkit-line-clamp:2}', "截断"),
        )
        for old, new, expected in cases:
            bad = html.replace(old, new, 1)
            self.assertNotEqual(bad, html, f"变异未生效: {old[:40]}")
            with self.assertRaises(AssertionError) as ctx:
                validate_map_round3(bad)
            self.assertIn(expected, str(ctx.exception))


ATLAS_ROUND3_COORDS = {
    "蜀游": [11, 28, 37], "嘉陵江": [22, 40, 48], "青城山": [12, 52, 61],
    "泰山": [64, 12, 21], "池州青玉峡": [54, 30, 39], "黄山": [70, 32, 41],
    "九华山": [60, 42, 51], "惠山": [86, 30, 39], "临安": [90, 50, 59],
    "新安": [74, 48, 57], "横槎江": [62, 53, 62], "金华山": [84, 62, 71],
    "雁山": [89, 73, 82], "武夷九曲": [74, 66, 75], "南岳": [48, 60, 69],
    "八桂": [26, 82, 90], "桂林": [38, 84, 92], "漓江": [50, 82, 90],
}
ATLAS_ROUND3_STOPS = (
    "初登黄山", "溯江入蜀", "青城坐雨，变法由此",
    "渡漓写生", "九曲泛舟", "晚岁登衡岳",
)


def validate_atlas_round3(html):
    coords_match = re.search(r"const ATLAS_COORDS=(\{.*?\});", html, re.S)
    require(coords_match is not None, "缺少 18 处实景木牌坐标表 ATLAS_COORDS")
    coords = json.loads(coords_match.group(1))
    require(coords == ATLAS_ROUND3_COORDS, "实景木牌与锚点百分比坐标不符")
    require("function atlasCoordFor(pl)" in html and "ATLAS_SYNONYMS" in html,
            "缺少实景地名同义匹配")
    atlas_data = json.loads((ROOT / "data" / "atlas.json").read_text(encoding="utf-8"))
    place_names = {row["name"] for row in atlas_data["outputs"]["places"]}
    require(len(place_names) == 18 and place_names <= set(coords),
            "18 处实景地点未全部落位")

    require("background:linear-gradient(180deg,#8b5a31 0%,#6d411f 52%,#4b2a13 100%)" in html,
            "木牌木纹渐变不符")
    for color in ("#8b5a31", "#6d411f", "#4b2a13", "#fff0c7"):
        require(color in html, f"木牌缺少色值: {color}")
    require(".atlas-plaque::before,.atlas-plaque::after" in html
            and "border-radius:50%" in html, "木牌上下铆钉圆点缺失")
    require('class="plaque-seal"' in html and "/[江水溪河峡曲]/" in html
            and '?"水":"山"' in html, "木牌旁山/水方印缺失")
    require("svgEl(\"line\",{x1:x,y1:bottom,x2:x,y2:ay" in html,
            "木牌到锚点未用同 x 竖直细引线")
    require("atlas-plaque:hover{transform:translateX(-50%) translateY(-3px) scale(1.06)" in html,
            "木牌悬停未轻抬放大")

    for color in ("#8a7f6c", "#564a3a", "#2a2016", "#100b07"):
        require(color in html, f"游踪水墨渐变缺少色阶: {color}")
    require('<feTurbulence type="fractalNoise"' in html
            and '<feDisplacementMap in="SourceGraphic" in2="inkNoise"' in html,
            "游踪缺少渗墨滤镜 feTurbulence/feDisplacementMap")
    require('<filter id="inkBleed"' in html and 'filter="url(#inkBleed)"' in html,
            "渗墨滤镜未挂接游踪线")
    require("function catmullRom(pts,tension)" in html
            and "catmullRom(atlasTrailPts.map(p=>[p.x,p.y]),0.82)" in html,
            "游踪未用 Catmull-Rom 0.82 平滑曲线")
    for frag in ("ATLAS_TRAVEL_MS=16500", "ATLAS_HOLD_MS=1600", "ATLAS_LEAD=0.055",
                 "ATLAS_SAMPLES=700", "16.5s", "1.6s", "5.5%", "700 sampled points"):
        require(frag in html, f"游踪时序常量缺失: {frag}")
    for label in ATLAS_ROUND3_STOPS:
        require(label in html, f"关键停顿浮注缺失: {label}")
    require("showAtlasStop" in html and "plaqueEl.classList.add(\"bounce\")" in html,
            "关键停顿未触发木牌轻弹与浮注")
    require("trail-note::before" in html and "text-shadow:0 0 6px #F4F1EA" in html,
            "浮注缺少竖线或浅宣纸光晕")
    require("flip=st.x>W*0.72" in html and 'flip?" flip":""' in html,
            "浮注右缘未自动向左翻转")
    require("id=\"atlas-head-halo\"" in html and "id=\"atlas-head-dot\"" in html
            and "@keyframes atlasHalo" in html, "前沿浓墨圆点或缺脉动水纹光环")

    require("隐去游踪" in html and "显示游踪" in html, "游踪显隐按钮文案缺失")
    require(".trail-hidden .atlas-replay" in html and "#atlas-art.trail-hidden #atlas-ink" in html,
            "隐藏游踪未同时收起轨迹/墨点/浮注/重游键")
    require('<span class="seal-char">游</span><span class="seal-text">重游</span>' in html,
            "右下角黑底方印重游按钮缺失")
    require("#atlas-art.trail-dim #atlas-ink{opacity:.22}" in html
            and "function atlasPauseForModal()" in html and "pauseAtlas();" in html
            and "resumeAtlas();" in html, "开窗未暂停并淡化游踪或关闭未续播")
    require('if(e.target===$("#atlas-modal"))closeAtlasModal();' in html
            and 'if(e.target===$("#atlas-detail"))closeAtlasDetail();' in html
            and 'if(e.target===$("#atlas-viewer"))closeAtlasViewer();' in html,
            "弹层未支持点击左图空白关闭")

    require(".atlas-head .seal{" in html and "width:42px;height:78px" in html
            and "border:2px solid #9A3B25" in html and "background:transparent" in html,
            "左上浑厚华滋 42×78 朱砂空心方印缺失")
    require("何处山水中，<br>见出一个黄宾虹" in html, "第二屏标题文案不符")
    require("id=\"atlas-guide\"" in html and "年入川" in html
            and "为友人而作" in html and "★ 为重要作品" in html,
            "第二屏导读缺少入川分水岭/斋馆题画/重要作品说明")
    require("function renderAtlasGuide()" in html and "w.category===\"实景山水\"" in html
            and "w.category===\"名胜斋馆\"" in html and "Math.min.apply(null,ys)" in html
            and "Math.max.apply(null,ys)" in html and "unique.set(w.artwork_id,w)" in html
            and "watershed" in html, "导读数字未按真实作品数据动态计算")
    require("const start=1899,end=1953;" in html and "y+=3" in html
            and "%9===0" in html, "底缘 1899–1953 每3年刻度/每9年标年缺失")

    require("<h3>图像旁列</h3>" in html, "右栏顶部标题“图像旁列”缺失")
    for label in ("实景地点", "实景山水", "全部件数"):
        require(f">{label}<b>" in html, f"右栏统计缺少: {label}")
    require("atlasCats=((AT.outputs&&AT.outputs.categories)||[])" in html
            and "c.name" in html, "右栏分类未取自真实分类数据")
    require(".cat-sep::before,.cat-sep::after" in html and "border-radius:999px" in html
            and 'className="cat-pill"' in html, "分类分隔条或胶囊标签缺失")
    require("function openAtlasCategory(c,list)" in html, "点击分类标题未弹出全部作品时间轴")
    require("grid-template-columns:repeat(12,1fr);grid-auto-flow:dense" in html,
            "右侧密集 12 列网格缺失")
    require('const shapes=["","square","tall"];' in html
            and 'const seq=["wide","square","tall","fan","square","wide","tall","fan"];' in html,
            "作品卡横幅/方幅/竖幅/团扇轮播形状缺失")
    require(".aw-card.featured{grid-column:span 6;grid-row:span 3;border:1px solid rgba(169,43,34,.58)" in html
            and ".aw-card .aw-star" in html and "aw-star\">★" in html,
            "重要作品大横幅/朱红晕边/右上星标缺失")
    require('<img loading="lazy" src="${esc(thumb)}"' in html
            and '<img class="li-thumb" loading="lazy"' in html
            and "atlasThumb(w)" in html
            and "ASSETS.thumbnails[w.artwork_id]" in html,
            "缩略图未取真实 manifest 缩略图或未懒加载")
    require("overflow:auto;overscroll-behavior:contain;scroll-behavior:smooth" in html,
            "右栏未支持顺畅纵向滚动")

    require('id="atlas-modal"' in html and 'id="atlas-detail"' in html
            and 'id="atlas-viewer"' in html, "第二屏弹层容器缺失")
    require(".atlas-paper-panel,.atlas-paper-card{" in html
            and ".atlas-paper-panel::before,.atlas-paper-card::before{content:\"\";position:absolute;inset:6px;border:1px solid rgba(154,59,37,.38)" in html,
            "宣纸弹层双细内框缺失")
    require("function pulseWater(x,y)" in html
            and "setTimeout(()=>openAtlasPlace(pl),120)" in html,
            "点木牌未先起水波纹再弹地点面板")
    require("function openAtlasPlace(pl)" in html and "作品年代" in html
            and "atlasWorkListHtml(works,pl.name)" in html,
            "地点面板缺少年代区间/件数/作品列表")
    require("function atlasWorkNote(w,placeName)" in html and "MAP_NOTES" in html
            and "MAP_CITY" in html, "作品列表或详情缺少真实年谱记事")
    require("function openAtlasWork(w,list,index,placeName)" in html
            and 'class="atlas-detail-img"' in html and "ASSETS.artworks[w.artwork_id]" in html,
            "单幅赏析宣纸卡未展示真实大图")
    require("ASSETS.galleries" in html and "id=\"atlas-img-prev\"" in html
            and "id=\"atlas-work-prev\"" in html, "多页图册底部切页缺失")
    require("function openAtlasViewer(src,w)" in html
            and '<div class="rod"></div><img id="atlas-viewer-img"'
            in html and '<div class="rod"></div>' in html
            and "id=\"atlas-viewer-close\"" in html,
            "立轴/手卷观览器缺少上下木质卷轴杆或关闭按钮")


class PrototypeAtlasRound3Checks(unittest.TestCase):
    def test_atlas_round3_contract_and_real_counts(self):
        html = read_prototype()
        validate_atlas_round3(html)
        atlas_data = json.loads((ROOT / "data" / "atlas.json").read_text(encoding="utf-8"))
        places = atlas_data["outputs"]["places"]
        categories = [row["name"] for row in atlas_data["outputs"]["categories"]]
        self.assertEqual(len(places), 18)
        self.assertEqual(categories, [
            "名胜斋馆", "实景山水", "意笔山水", "花鸟画",
            "人物画", "书法", "篆刻印谱", "文献/记事/书论",
        ])
        works = atlas_data["outputs"]["works"]
        self.assertEqual(len({w["artwork_id"] for w in works}),
                         atlas_data["counts"]["works"])
        self.assertEqual(sum(1 for w in works if w["category"] == "实景山水"), 38)
        self.assertIn('const ATLAS_COORDS=', html)
        self.assertIn('id="atlas-viewer"', html)

    def test_atlas_round3_negative_assertions(self):
        html = read_prototype()
        cases = (
            ('"漓江":[50,82,90]', '"漓江":[50,82,99]', "坐标"),
            ("#8b5a31", "#000000", "木牌"),
            ('<feDisplacementMap in="SourceGraphic" in2="inkNoise"', '<feMerge in="SourceGraphic"', "渗墨"),
            ('"晚岁登衡岳"', '"晚岁"', "浮注"),
            ('id="atlas-modal"', 'id="atlas-modal-removed"', "弹层"),
            ('loading="lazy"', 'loading="eager"', "缩略图"),
            ('class="atlas-detail-img"', 'class="atlas-detail-x"', "单幅赏析"),
        )
        for old, new, expected in cases:
            bad = html.replace(old, new, 1)
            self.assertNotEqual(bad, html, f"变异未生效: {old[:40]}")
            with self.assertRaises(AssertionError) as ctx:
                validate_atlas_round3(bad)
            self.assertIn(expected, str(ctx.exception))


def validate_round3_atlas_closeout(html):
    require(".atlas-head{border:0;box-shadow:none;" in html
            and "background:radial-gradient(ellipse at 16% 48%" in html,
            "第二屏标题底框未改为自然淡出宣纸浅渐变")
    require(".atlas-head .seal{height:106px;" in html
            and "white-space:nowrap" in html,
            "浑厚华滋方印未拉高并禁止四字折行")
    require(".atlas-replay{right:22px;bottom:18px;width:auto;height:34px" in html
            and "flex-direction:row" in html
            and ".atlas-replay .seal-char{width:22px;height:22px" in html
            and "background:#23211C" in html,
            "右下重游未改为浅宣纸横按钮配黑底小方印")
    require("const withImg=Array.from(unique.values()).filter(w=>atlasThumb(w)).length;" in html
            and "存世图像<b>${withImg}</b>" in html
            and ">全部件数<b>${unique.size}</b>" in html,
            "右栏统计未同时保留真实总数与存世图像件数")
    require("const thumb=atlasThumb(w);\n    if(!thumb)return;" in html
            and 'el.title=`${w.title||""}${w.year?" · "+w.year:""}${w.category?" · "+w.category:""}`;' in html
            and 'el.innerHTML=`<span class="aw-star">★</span><img loading="lazy"' in html,
            "右侧拼贴图墙仍渲染无图文字格或缺少 title/小星")
    require(".aw-card .aw-star{right:5px;top:3px;width:auto;height:8px" not in html
            and ".aw-card .aw-star{right:5px;top:3px;width:auto;height:auto;background:transparent;box-shadow:none" in html,
            "缩略图右上星标未去掉白圈底")
    require(".aw-card.featured{border-color:rgba(169,43,34,.26)" in html,
            "重点作品未改为极淡红边")
    require("年谱第 ${esc(first.page||\"\")} 页 · ${esc(first.source_type||\"年谱\")}" in html
            and "原段 ${esc(first.para_id||\"\")}" not in html,
            "木牌宣纸卡仍露出内部原段编号或未改为年谱页码")


def validate_round3_river(html):
    require(".river-stage{position:absolute;inset:0;display:grid;grid-template-columns:minmax(0,1fr) 366px}" in html,
            "第三屏未采用 minmax(0,1fr) + 366px 双栏结构")
    require("repeating-linear-gradient(7deg" in html and "repeating-linear-gradient(95deg" in html,
            "第三屏暖宣纸底缺少极细纤维纹理")
    for text in ("数字黄宾虹 · 第三章", "交游长河",
                 "早岁徽州金石，中年海上鬻画，晚境西湖传薪。", "<div class=\"river-seal\">交游</div>"):
        require(text in html, f"第三屏标题区缺失: {text}")
    for color in ("#B06A3A", "#3F5E6E", "#9C4B43", "#5E7E61", "#45748A", "#A0823F"):
        require(color in html, f"第三屏六圈矿物色缺失: {color}")
    require("const RIVER_COLORS={\"书画同道\":\"#B06A3A\",\"金石考古\":\"#3F5E6E\",\"诗文师友\":\"#9C4B43\",\"出版传媒\":\"#5E7E61\",\"教育弟子\":\"#45748A\",\"政商护持\":\"#A0823F\"};" in html
            and "const RIVER_TONES=" in html,
            "第三屏圈层颜色或评语映射缺失")
    require("function riverSmooth(values)" in html and "const k=[1,3,5,3,1];" in html
            and "for(let pass=0;pass<2;pass++)" in html
            and "years.map(y=>Math.sqrt(Math.max(0,(y.layers&&y.layers[c])||0)))" in html,
            "河宽未按当年往来次数平方根并两轮平滑过渡")
    require("width=\"7\" height=\"7\" patternUnits=\"userSpaceOnUse\"" in html
            and "function riverPatternInner(i)" in html
            and "grp.appendChild(base);grp.appendChild(tex);grp.appendChild(edge);" in html,
            "流带未叠加 7x7 斜线/交叉线/点阵纹理与顶缘亮边")
    require("const text=`● ${c}`;" in html and "rx:10,fill:\"rgba(244,241,234,.94)\"" in html,
            "每条河带最宽处缺少白底胶囊圈层名")
    require("const r=Math.max(2.6,Math.min(6.2,2.7+(Math.sqrt(p.total)-1)*0.27));" in html
            and "for(let round=0;round<5;round++)" in html
            and "dy=(b.y-a.y)*1.6" in html,
            "人物墨点半径或五轮防重叠参数缺失")
    require("const RIVER_FEATURED=[\"徐悲鸿\",\"傅雷\",\"齐白石\",\"黄节\",\"许承尧\",\"柳亚子\",\"潘天寿\",\"王一亭\",\"蔡守\",\"张大千\",\"张善孖\",\"李可染\"];" in html,
            "核心师友名单缺失")
    require("function renderRiverCards(dots,W,H,left,right,top,bottom)" in html
            and "const faceImg=pic?`<img src=\"${esc(pic)}\"" in html
            and "const line=svgEl(\"line\",{x1:nx.toFixed(1)" in html
            and "const ring=svgEl(\"circle\",{cx:d.x.toFixed(1)" in html,
            "人物引线卡未配真实肖像/单字印块或缺少引线与红环")
    require("state.river.mode===\"circle\"&&state.river.circle" in html
            and "state.river.mode===\"person\"&&state.river.person" in html
            and "openPerson(d.p)" in html,
            "圈层聚焦或个人深读切换缺失")
    require("const periods=[{s:1865,e:1907,n:\"徽州·金华\"" in html
            and "[1907,1928,1937].forEach" in html
            and "for(let yv=1870;yv<=1950;yv+=10)" in html
            and "核验交游人物 ${persons.length} 人 · 往来共 ${total} 次" in html,
            "底部时期条/十年刻度/真实统计脚注缺失")
    require("<div class=\"river-kicker\">交游小传</div><h2>一生，画成一条河</h2>" in html
            and "<b>${persons.length}</b><span>交游人数</span>" in html
            and "<b>${total}</b><span>往来总次</span>" in html
            and "<b>91</b><span>春秋之间</span>" in html
            and "<b>6</b><span>交游之圈</span>" in html,
            "默认右栏交游小传或真实 2x2 数字缺失")
    require("const tiers=[[\"cloud-lg\",[\"作画赠予\",\"合作\",\"通信\"]]" in html
            and "[\"cloud-md\",[\"题跋鉴赏\",\"见面会谈\",\"师生\"]]" in html
            and "[\"cloud-sm\",[\"同游\",\"引荐\",\"来访\",\"收藏交易\"]]" in html,
            "交游的形态词阶分档不符")
    for text in ("长河之最", "往来最密", "相伴最久", "晚岁新声",
                 "往来的形态", "往来年表", "交游一束", "← 看完了，回长河全景"):
        require(text in html, f"个人深读档案缺失: {text}")
    require(".dossier-portrait{flex:0 0 96px;width:96px;height:118px" in html
            and ".dossier-large{height:220px" in html
            and "const portraitBig=pic?" in html,
            "个人档案右上/底部肖像规格缺失")
    require("function renderLifeline()" in html and "const rowH=Math.max(20," in html
            and "main.style.overflow=\"auto\"" in html
            and "slice(0,48)" in html and "a.firstInteraction-b.firstInteraction||b.lastInteraction-a.lastInteraction||b.total-a.total" in html,
            "生命线上半幅 48 人瀑布甘特排序或滚动容器缺失")
    require("const badges=[{p:badgeA,ch:\"①\",label:\"往来最密\"},{p:badgeB,ch:\"②\",label:\"相伴最久\"},{p:badgeC,ch:\"③\",label:\"晚岁新声\"}];" in html
            and "opacity:spot?.16:1" in html,
            "生命线三枚红圈徽标或聚光压暗缺失")
    require("skTitle.textContent=\"六圈交游 → 往来形态\"" in html
            and "const h=f.v*scale;" in html
            and "C${mid} ${y1} ${mid} ${y2} ${rx} ${y2}" in html
            and "function highlightSankey(svg,c,n)" in html
            and "restoreSankey(svg)" in html,
            "下半幅六圈→形态桑基流带、比例宽度或悬停/点击联动缺失")
    require("leftCounts[c]}人 / ${leftTotals[c]}次" in html
            and "typeTotals[n]}次" in html,
            "桑基左右节点未标注人数/总次或形态总次")
    require(".river-toggle{position:absolute;left:20px;bottom:142px" in html
            and "id=\"view-river\"" in html and "id=\"view-life\"" in html,
            "长河/生命线切换未置于不挡书童与图表处")
    require("295" not in html, "不得写死旧版 295 人数，应取同批核验数据")


class PrototypeRound3AtlasRiverCloseoutChecks(unittest.TestCase):
    def test_round3_atlas_closeout_contract_and_real_image_count(self):
        html = read_prototype()
        validate_round3_atlas_closeout(html)
        manifest = json.loads((ROOT / "assets" / "manifest.json").read_text(encoding="utf-8"))
        atlas = json.loads((ROOT / "data" / "atlas.json").read_text(encoding="utf-8"))
        image_ids = {row["object_id"] for row in manifest["thumbnails"]}
        image_ids |= {row["object_id"] for row in manifest["artworks"]}
        works = atlas["outputs"]["works"]
        with_img = sum(1 for w in works if w["artwork_id"] in image_ids)
        self.assertEqual(with_img, 107)
        self.assertLess(with_img, len({w["artwork_id"] for w in works}))

    def test_round3_atlas_closeout_negative_assertions(self):
        html = read_prototype()
        cases = (
            (".atlas-head{border:0;box-shadow:none;", ".atlas-head{border:1px solid #fff;box-shadow:0 0 2px;", "浅渐变"),
            (".atlas-head .seal{height:106px;", ".atlas-head .seal{height:48px;", "方印"),
            ("width:auto;height:34px", "width:52px;height:58px", "重游"),
            ("存世图像<b>${withImg}</b>", "存世图像<b>0</b>", "存世图像"),
            ("const thumb=atlasThumb(w);\n    if(!thumb)return;", "const thumb=atlasThumb(w);", "图墙"),
            ("年谱第 ${esc(first.page||\"\")} 页 · ${esc(first.source_type||\"年谱\")}",
             "原段 ${esc(first.para_id||\"\")} · 第 ${esc(first.page||\"\")} 页", "年谱页码"),
        )
        for old, new, expected in cases:
            bad = html.replace(old, new, 1)
            self.assertNotEqual(bad, html, f"变异未生效: {old[:40]}")
            with self.assertRaises(AssertionError) as ctx:
                validate_round3_atlas_closeout(bad)
            self.assertIn(expected, str(ctx.exception))

    def test_round3_river_contract_and_real_stats_source(self):
        html = read_prototype()
        validate_round3_river(html)
        river = json.loads((ROOT / "data" / "river.json").read_text(encoding="utf-8"))
        persons = river["persons"]
        total = sum(p["total"] for p in persons)
        self.assertEqual(len(persons), 133)
        self.assertEqual(total, 538)
        self.assertEqual(sum(t["total"] for t in river["interactionTypes"]), total)
        self.assertIn("persons.length}", html)
        self.assertIn("persons.reduce((a,b)=>a+b.total,0)", html)
        self.assertIn("const names=(RV.layerNames||CIRC)", html)

    def test_round3_river_negative_assertions(self):
        html = read_prototype()
        cases = (
            ("grid-template-columns:minmax(0,1fr) 366px", "grid-template-columns:1fr 300px", "双栏"),
            ("const RIVER_COLORS={\"书画同道\":\"#B06A3A\"", "const RIVER_COLORS={\"书画同道\":\"#000000\"", "圈层颜色"),
            ("const k=[1,3,5,3,1];", "const k=[1];", "平方根"),
            ("width=\"7\" height=\"7\"", "width=\"24\" height=\"24\"", "纹理"),
            ("const text=`● ${c}`;", "const text=c;", "胶囊"),
            ("<b>${persons.length}</b><span>交游人数</span>", "<b>295</b><span>交游人数</span>", "2x2"),
            ("slice(0,48)", "slice(0,24)", "48 人"),
            ("const rowH=Math.max(20,", "const rowH=Math.max(4,", "滚动容器"),
            ("opacity:spot?.16:1", "opacity:1", "聚光"),
            ("skTitle.textContent=\"六圈交游 → 往来形态\"", "skTitle.textContent=\"桑基\"", "桑基"),
            ("const faceImg=pic?`<img src=\"${esc(pic)}\"", "const faceImg=pic?`<span>", "引线卡"),
            ("← 看完了，回长河全景", "返回", "个人深读"),
        )
        for old, new, expected in cases:
            bad = html.replace(old, new, 1)
            self.assertNotEqual(bad, html, f"变异未生效: {old[:40]}")
            with self.assertRaises(AssertionError) as ctx:
                validate_round3_river(bad)
            self.assertIn(expected, str(ctx.exception))


def validate_round4_river(html):
    require(".river-main.life .river-head{display:none!important}" in html,
            "生命线视角未隐藏左上长河标题组")
    require(".river-toggle{position:absolute;top:22px;right:24px" in html
            and "left:auto;bottom:auto" in html,
            "长河/生命线切换未移至左画布右上角")
    require("const topH=H*0.54,sankeyTop=H*0.56,sankeyH=H*0.42" in html,
            "生命线未按 54%/42% 单屏分栏")
    require('main.style.overflow="hidden"' in html and "main.classList.add(\"life\")" in html,
            "生命线未锁定单屏且未切换 life 状态")
    require("交游生命线" in html and "前48位师友" in html,
            "生命线干净标题或副题缺失")
    for period in ("徽州·金华", "上海", "北平", "杭州"):
        require(period in html, f"生命线时期时间带缺少: {period}")
    require("skTitle.textContent=\"六圈交游 → 往来形态\"" in html
            and "下图 · 六圈交游 → 往来之形态" in html,
            "下半幅同屏桑基图缺失")
    require("const rowH=Math.max(7.2,(rowBottom-rowTop)/Math.max(1,people.length))" in html,
            "48 人紧凑行距未按单屏计算")
    require("const RIVER_NOTES={" in html, "缺少 12 人独立交游短评表")
    featured = ["徐悲鸿", "傅雷", "齐白石", "黄节", "许承尧", "柳亚子",
                "潘天寿", "王一亭", "蔡守", "张大千", "张善孖", "李可染"]
    for name in featured:
        require(f'"{name}":' in html, f"核心人物短评缺失: {name}")
    for phrase in ("海上雅集赠画", "八秩画展", "《观画答客问》", "晚岁书札论画",
                   "大风堂题赠往还", "大风堂长兄", "徽州金石诗文"):
        require(phrase in html, f"核心人物真实交游短评缺失: {phrase}")
    require("笔墨相契，丹青共赏" not in html, "仍保留重复套话短评")


def validate_round4_brush(html):
    require("#brush{background:#E5D9C3}" in html, "第四屏未使用暖宣纸底 #E5D9C3")
    require(".b5{display:flex;flex-direction:column;gap:6px;padding-left:12px;padding-right:4px;background:transparent" in html,
            "黑宾虹列仍有重底色卡片")
    for text in ("宾虹", "笔墨分析", "五笔七墨", "黄山汤口",
                 "黄宾虹", "1865–1955", "浙江金华 祖籍歙县", "画家·学者·金石家", "享年 90"):
        require(text in html, f"人物与卷标栏文案缺失: {text}")
    require('<img src="../assets/portraits/hbh_portrait.png" alt="黄宾虹小像" class="b2-portrait">' in html,
            "人物栏未贴真实黄宾虹肖像")
    for text in ("平如锥画沙", "圆如折钗股", "留如屋漏痕", "重如高山坠石", "综合五笔",
                 "尺幅 171.5 × 96 cm ·《黄山汤口》立轴 纸本设色"):
        require(text in html, f"五笔笔锋/立轴剪影缺失: {text}")
    require("白宾虹 · 早年山水" in html
            and "约 1920s–30s 初｜干笔淡墨、疏淡清逸｜笔线清晰可辨，结构外露" in html,
            "白宾虹标题或副标缺失")
    for text in ("以淡墨、破墨为主，留白疏朗",
                 "干笔淡墨，疏淡清逸，得新安画派之骨",
                 "笔线清晰可辨，观察五笔最清楚的标本",
                 "山水·主体", "花鸟蔬果·兼涉", "书法篆刻·根柢"):
        require(text in html, f"白宾虹批注或题材比例条缺失: {text}")
    require("七墨 · 浓淡破泼积焦宿" in html and "BRUSH_INK_DEFS=" in html,
            "七墨定义条缺失")
    require('id="ink-canvas" width="180" height="180"' in html
            and 'id="pass-slider" type="range" min="1" max="12" value="3"' in html
            and 'width:92px;height:92px' in html,
            "积墨 92px 局部画布或 1–12 遍滑块缺失")
    require('inkImage.src="../assets/artworks/brush_heibinhong_shanshui.jpg"' in html
            and "ctx.drawImage(inkImage,0,0,180,180)" in html
            and "Math.min(5,Math.ceil(n/2.4))" in html,
            "积墨画布未基于真实画作多层叠加")
    for frag in ("brightness(${bright})", "contrast(${contrast})",
                 "grayscale(${gray})", "saturate(${sat})", "n>=8"):
        require(frag in html, f"积墨滤镜或焦墨微点缺失: {frag}")
    require("积墨 · 拖动看「黑」如何积成" in html
            and "第<span id=\"pass-label\">3</span>遍" in html,
            "积墨大号遍数或标题缺失")
    for text in ("墨色构成 · 占比对照", "留白", "淡墨", "浓墨", "积焦宿",
                 "55% vs 12%", "30% vs 18%", "12% vs 35%", "3% vs 35%"):
        require(text in html, f"墨色占比对照缺失: {text}")
    require("黑宾虹 ·《黄山汤口》" in html
            and "1955 绝笔｜92 岁凭记忆勾山｜171.5×96cm｜故宫博物院藏" in html,
            "黑宾虹标题或副标缺失")
    for text in ("淡墨·远峰云烟", "破墨·明暗渗化", "浓墨·山体阴凹", "泼墨·坡脚淋漓",
                 "积墨·主峰最深", "焦墨·干笔点睛", "宿墨·前景苍涩",
                 "brush_hei_huangshan_tangkou.jpg", "brush_cengluan_feipu.jpg",
                 "brush_heibinhong_shanshui.jpg", "如行夜山，昏黑中层层深厚"):
        require(text in html, f"黑宾虹七墨热点或晚年积墨缺失: {text}")
    require("function bindBrushInk()" in html and "data-ink" in html,
            "七墨与右画热点未联动")
    for text in ("我用积墨，意在墨中求层次，表现山川浑然之气。",
                 "浑厚华滋", "黑中求亮", "章法 · 深远高远平远", "墨色趋向 · 一生",
                 "享年", "≈60", "1955"):
        require(text in html, f"第五列画论收束缺失: {text}")
    require("变法 · 白 → 黑｜一场跨越半世纪的笔墨之变" in html,
            "底部变法演进带标题缺失")
    for label in ("1880s–1910s 师古", "1920s 贵池之游", "1933 青城坐雨",
                  "1935 瞿塘夜游", "1948–55 晚年眼疾"):
        require(label in html, f"变法节点标签缺失: {label}")
    require('const BRUSH_NODE_LABELS={shigu:"1880s–1910s 师古"' in html
            and 'BRUSH_NODE_READS=' in html,
            "变法节点未绑定真实阶段解读")
    require("padding:20px 150px 8px 8px" in html and ".bt-read{position:absolute;left:50%;top:32px;transform:translateX(-50%);font-size:15px" in html,
            "变法时间带右侧安全边距或居中解读缺失")
    require("renderBrushTime()" in html and 'e.key==="Enter"' in html,
            "变法节点点击/键盘切换缺失")


class PrototypeRound4RiverBrushCloseoutChecks(unittest.TestCase):
    def test_round4_river_lifeline_single_screen_and_notes(self):
        html = read_prototype()
        validate_round4_river(html)
        river = json.loads((ROOT / "data" / "river.json").read_text(encoding="utf-8"))
        self.assertEqual(len(river["persons"]), 133)
        self.assertIn("top:22px;right:24px", html)
        self.assertIn("sankeyH=H*0.42", html)

    def test_round4_river_negative_assertions(self):
        html = read_prototype()
        cases = (
            (".river-main.life .river-head{display:none!important}",
             ".river-main.life .river-head{display:flex}", "标题组"),
            (".river-toggle{position:absolute;top:22px;right:24px",
             ".river-toggle{position:absolute;left:20px;bottom:142px", "右上角"),
            ("const topH=H*0.54,sankeyTop=H*0.56,sankeyH=H*0.42",
             "const topH=H*0.9,sankeyTop=H*0.91,sankeyH=H*0.05", "54%/42%"),
            ('main.style.overflow="hidden"', 'main.style.overflow="auto"', "单屏"),
            ("王一亭\":\"海上雅集赠画，沪上艺坛相扶\"",
             "王一亭\":\"笔墨相契，丹青共赏\"", "短评"),
        )
        for old, new, expected in cases:
            bad = html.replace(old, new, 1)
            self.assertNotEqual(bad, html, f"变异未生效: {old[:40]}")
            with self.assertRaises(AssertionError) as ctx:
                validate_round4_river(bad)
            self.assertIn(expected, str(ctx.exception))

    def test_round4_brush_spread_contract_and_real_data(self):
        html = read_prototype()
        validate_round4_brush(html)
        brush = json.loads((ROOT / "data" / "brush.json").read_text(encoding="utf-8"))
        self.assertEqual(len(brush["hotspots"]), 7)
        self.assertEqual(len(brush["nodes"]), 5)
        self.assertEqual(brush["default_node"], "qingcheng")
        self.assertEqual(len({p["label"] for p in brush["hotspots"]}), 7)
        self.assertIn("#E5D9C3", html)

    def test_round4_brush_negative_assertions(self):
        html = read_prototype()
        cases = (
            ("#brush{background:#E5D9C3}", "#brush{background:#ffffff}", "#E5D9C3"),
            ("平如锥画沙", "平如直线", "五笔"),
            ("55% vs 12%", "55% vs 55%", "占比"),
            ("我用积墨，意在墨中求层次，表现山川浑然之气。",
             "我用积墨", "画论"),
            ("变法 · 白 → 黑｜一场跨越半世纪的笔墨之变",
             "变法", "变法"),
            ("padding:20px 150px 8px 8px", "padding:20px 0 8px 8px", "安全边距"),
            ('inkImage.src="../assets/artworks/brush_heibinhong_shanshui.jpg"',
             'inkImage.src="data:image/png;base64,"', "积墨画布"),
        )
        for old, new, expected in cases:
            bad = html.replace(old, new, 1)
            self.assertNotEqual(bad, html, f"变异未生效: {old[:40]}")
            with self.assertRaises(AssertionError) as ctx:
                validate_round4_brush(bad)
            self.assertIn(expected, str(ctx.exception))

