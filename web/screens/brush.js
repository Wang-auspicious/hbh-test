/* Fourth-screen brush and ink broadsheet: six columns, two paintings, five strokes, seven inks and reform timeline. */
(function (global) {
  "use strict";

  function loadInk() {
    if (typeof module !== "undefined" && module.exports && typeof require === "function") {
      try {
        return require("./ink.js");
      } catch (error) {
        /* fall through to browser global */
      }
    }
    return global && (global.HBHInk || (global.HBH && global.HBH.ink)) || null;
  }

  var Ink = loadInk();
  if (!Ink) {
    throw new Error("brush.js requires ink.js");
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var BRUSH_STYLE_ID = "hbh-brush-style";
  var PASS_MIN = 1;
  var PASS_MAX = 12;
  var DEFAULT_PASS = 3;
  var DEFAULT_NODE = "qingcheng";

  var GRID_COLUMNS = "32px 196px minmax(0,1fr) 182px minmax(0,1fr) 206px";
  var GRID_ROWS = "minmax(0,1fr) 134px 18px";

  var INK_ORDER = Object.freeze(["浓", "淡", "破", "泼", "积", "焦", "宿"]);
  var INK_DEFS = Object.freeze({
    "浓": "黑而厚，主山体阴凹",
    "淡": "清而远，写远峰云烟",
    "破": "浓淡相破，明暗渗化",
    "泼": "淋漓恣肆，坡脚湿润",
    "积": "层层叠加，黑里透亮",
    "焦": "干笔点睛，苍劲有力",
    "宿": "宿墨苍涩，前景古拙"
  });
  var INK_LABELS = Object.freeze({
    "淡": "淡·远峰云烟",
    "破": "破·明暗渗化",
    "浓": "浓·山体阴凹",
    "泼": "泼·坡脚淋漓",
    "积": "积·主峰最深",
    "焦": "焦·干笔点睛",
    "宿": "宿·前景苍涩"
  });

  var HOTSPOT_LABELS = Object.freeze([
    "淡·远峰云烟", "破·明暗渗化", "浓·山体阴凹", "泼·坡脚淋漓",
    "积·主峰最深", "焦·干笔点睛", "宿·前景苍涩"
  ]);
  var NODE_LABELS = Object.freeze([
    "1880s–1910s 师古", "1920s 贵池之游", "1933 青城坐雨",
    "瞿塘夜游", "1948–55 晚年眼疾"
  ]);
  var NODE_READS = Object.freeze({
    shigu: "师古临摹，假录题咏，笔法得于前人。",
    guichi: "贵池之游，耕读养志，心境渐归内敛。",
    qingcheng: "青城坐雨，归而作画，浑厚华滋自此变法。",
    qutang: "瞿塘夜游，山川奇绝，尽收笔底。",
    eyes: "晚年眼疾，画境天真烂漫，随心所欲不逾矩。"
  });

  var PASS_STROKES = Object.freeze([
    Object.freeze({
      key: "平",
      name: "平",
      desc: "平如锥画沙 · 横平收锋",
      path: "M5 11 L67 11",
      color: "#2D6670",
      width: 2
    }),
    Object.freeze({
      key: "圆",
      name: "圆",
      desc: "圆如折钗股 · 转折圆劲",
      path: "M12 15 C12 4 54 4 58 11 C60 16 30 18 22 12",
      color: "#2D6670",
      width: 2
    }),
    Object.freeze({
      key: "留",
      name: "留",
      desc: "留如屋漏痕 · 点顿曲折",
      path: "M8 16 C14 5 20 18 27 8 C34 18 41 6 50 13 C56 10 62 14 68 12",
      color: "#2D6670",
      width: 2
    }),
    Object.freeze({
      key: "重",
      name: "重",
      desc: "重如高山坠石 · 积点成重",
      path: "M8 17 C18 2 34 17 46 8 C56 2 62 8 68 14",
      color: "#2D6670",
      width: 3
    }),
    Object.freeze({
      key: "变",
      name: "变",
      desc: "综合五笔 · 由法而化",
      path: "M6 14 C18 4 26 18 36 10 S52 4 68 14",
      color: "#9A4A2C",
      width: 2
    })
  ]);

  var HOTSPOT_POSITIONS = Object.freeze({
    "淡": Object.freeze([15, 15]),
    "破": Object.freeze([61, 23]),
    "浓": Object.freeze([31, 41]),
    "泼": Object.freeze([67, 58]),
    "积": Object.freeze([46, 28]),
    "焦": Object.freeze([19, 69]),
    "宿": Object.freeze([55, 81])
  });

  var ANNOTATION_POSITIONS = Object.freeze([
    Object.freeze({ left: "5%", top: "9%" }),
    Object.freeze({ right: "4%", top: "34%" }),
    Object.freeze({ left: "8%", bottom: "11%" })
  ]);

  var TONE_COMPARE = Object.freeze([
    Object.freeze({ tone: "留白", ink: null, label: "留白", white: 55, black: 12 }),
    Object.freeze({ tone: "淡墨", ink: "淡", label: "淡墨", white: 30, black: 18 }),
    Object.freeze({ tone: "浓墨", ink: "浓", label: "浓墨", white: 12, black: 35 }),
    Object.freeze({ tone: "积焦宿", ink: "积", label: "积焦宿", white: 3, black: 35 })
  ]);

  var RATIO_BARS = Object.freeze([
    Object.freeze({ label: "山水·主体", percent: 74 }),
    Object.freeze({ label: "花鸟蔬果·兼涉", percent: 18 }),
    Object.freeze({ label: "书法篆刻·根柢", percent: 8 })
  ]);

  var ASSETS = Object.freeze({
    portrait: "../assets/portraits/hbh_portrait.png",
    white: "../assets/artworks/brush_bai_ni_yunlin.jpg",
    black: "../assets/artworks/brush_hei_huangshan_tangkou.jpg",
    lateA: "../assets/artworks/brush_cengluan_feipu.jpg",
    lateB: "../assets/artworks/brush_heibinhong_shanshui.jpg",
    inkSource: "../assets/artworks/brush_heibinhong_shanshui.jpg"
  });

  var BRUSH_CSS = [
    "/* brush round4 五笔七墨特展 */",
    "#brush{background:radial-gradient(ellipse at 24% 28%,rgba(244,241,234,.55),rgba(239,231,216,.18) 48%,rgba(229,217,195,0) 72%),#E5D9C3}",
    ".brush-grid{position:absolute;inset:0;padding:16px 20px 0;display:grid;grid-template-columns:32px 196px minmax(0,1fr) 182px minmax(0,1fr) 206px;grid-template-rows:minmax(0,1fr) 134px 18px;gap:0 14px;background:radial-gradient(ellipse at 24% 28%,rgba(244,241,234,.55),rgba(239,231,216,.18) 48%,rgba(229,217,195,0) 72%),#E5D9C3;color:#221B12;overflow:hidden}",
    ".b-col{min-height:0;min-width:0;position:relative;border-left:1px solid rgba(58,46,34,.12);padding:4px 0 0 12px}",
    ".b1{border-left:0;padding:2px 0;writing-mode:vertical-rl;text-orientation:upright;display:flex;align-items:center;justify-content:space-between;gap:6px;color:#221B12}",
    ".b1 .seal{width:30px;height:30px;writing-mode:horizontal-tb;display:flex;align-items:center;justify-content:center;background:#A92B22;color:#F4F1EA;font-family:\"KaiTi\",\"STKaiti\",serif;font-size:13px;font-weight:700;transform:rotate(-4deg);box-shadow:none;border:0;border-radius:1px}",
    ".b1-mid{display:flex;align-items:center;gap:4px}",
    ".b1-small{font-size:10px;letter-spacing:.22em;color:#5A4F40}",
    ".b1-title{margin:0;font-size:35px;line-height:1;font-weight:800;letter-spacing:.12em;font-family:\"Noto Serif SC\",\"Source Han Serif SC\",\"Songti SC\",\"SimSun\",serif}",
    ".b1-foot{font-size:10px;letter-spacing:.18em;color:#8A7757}",
    ".b2{display:flex;flex-direction:column;justify-content:space-between;padding-right:6px}",
    ".b2-head{display:flex;gap:8px;align-items:flex-start;border-bottom:1px solid rgba(58,46,34,.14);padding-bottom:7px}",
    ".b2-portrait{width:46px;height:60px;object-fit:cover;object-position:center 15%;filter:grayscale(1) sepia(.18) contrast(1.04);border:1px solid rgba(58,46,34,.18);flex:0 0 46px}",
    ".b2-meta{min-width:0;font-size:9.5px;line-height:1.55;color:#3A2E22}",
    ".b2-meta h3{margin:0 0 1px;font-size:17px;line-height:1.1;letter-spacing:.06em;color:#15120E}",
    ".b2-dates{font-family:Georgia,\"Times New Roman\",serif;font-size:11px;color:#9A3B25;letter-spacing:.02em}",
    ".in90{display:inline-block;margin-top:3px;background:#A92B22;color:#F4F1EA;font-size:9px;padding:1px 5px;border-radius:999px;letter-spacing:.04em}",
    ".b2-bio{margin:7px 0 6px;font-size:10px;line-height:1.68;color:#3A2E22;text-align:justify}",
    ".b2-h{margin:6px 0 4px;font-size:10.5px;letter-spacing:.12em;color:#9A3B25;font-weight:700}",
    ".stroke-row{display:grid;grid-template-columns:34px 20px minmax(0,1fr);align-items:center;gap:5px;border-top:1px solid rgba(58,46,34,.10);padding:3px 0}",
    ".stroke-row svg{width:34px;height:20px;display:block}",
    ".stroke-row b{font-size:16px;line-height:1;color:#15120E;font-family:\"Noto Serif SC\",\"Source Han Serif SC\",\"Songti SC\",\"SimSun\",serif}",
    ".stroke-row span{font-size:8.5px;line-height:1.35;color:#5A4F40}",
    ".scroll-silhouette{display:flex;gap:6px;align-items:center;margin-top:6px;border-top:1px solid rgba(58,46,34,.12);padding-top:5px}",
    ".ss-shape{width:14px;height:36px;background:linear-gradient(180deg,#5A4F40,#221B12 22%,#E9DFC9 23%,#E9DFC9 78%,#221B12 79%,#5A4F40);border:1px solid rgba(58,46,34,.25);position:relative;flex:0 0 14px}",
    ".ss-shape i{position:absolute;left:3px;right:3px;top:10px;bottom:10px;background:linear-gradient(160deg,#D8CBAF,#8A7757)}",
    ".scroll-silhouette span{font-size:8px;line-height:1.4;color:#5A4F40}",
    ".b3{display:flex;flex-direction:column;gap:6px;padding-right:4px}",
    ".b3 h3,.b5 h3{margin:0;font-size:16px;line-height:1.2;letter-spacing:.03em;color:#15120E}",
    ".b3-sub,.b5-sub{font-size:8.5px;line-height:1.45;color:#5A4F40}",
    ".white-art{flex:1 1 auto;min-height:0;position:relative;background:radial-gradient(ellipse at 50% 54%,#F4F1EA,#EFE7D8 62%,#E6CFAA);border:1px solid rgba(90,79,64,.14);overflow:hidden}",
    ".white-art>img{width:100%;height:100%;object-fit:cover;object-position:center 42%;display:block}",
    ".anno{position:absolute;background:rgba(244,241,234,.88);border:1px solid rgba(154,59,37,.20);padding:4px 6px 4px 12px;font-size:8.4px;line-height:1.38;color:#221B12;max-width:142px;box-shadow:0 1px 4px rgba(58,46,34,.08);z-index:2}",
    ".anno::before{content:\"\";position:absolute;left:3px;top:50%;width:6px;height:6px;border-radius:50%;background:#A92B22;margin-top:-3px}",
    ".anno b{display:inline-block;font-size:8.8px;color:#15120E;margin-right:4px}",
    ".anno span{font-family:Georgia,\"Times New Roman\",serif;font-size:7.6px;color:#9A3B25}",
    ".anno p{margin:1px 0 0;font-size:8px;line-height:1.35;color:#3A2E22}",
    ".ratio-bars{display:flex;flex-direction:column;gap:4px;padding-top:2px}",
    ".rbar{display:flex;align-items:center;gap:6px;font-size:8.5px;color:#3A2E22}",
    ".rbar span{flex:0 0 68px;white-space:nowrap}",
    ".rbar i{display:block;height:7px;background:linear-gradient(90deg,#5A4F40,#3A2E22);min-width:2px}",
    ".b4{display:flex;flex-direction:column;gap:5px;overflow:hidden;padding-right:2px}",
    ".b4 h3,.b4 h4{margin:0;color:#15120E}",
    ".b4 h3{font-size:13.5px;letter-spacing:.02em}",
    ".b4 h4,.b4-h2{font-size:10px;letter-spacing:.08em;color:#9A3B25;font-weight:700;margin-top:2px}",
    ".ink-list{display:flex;flex-direction:column;gap:1px}",
    ".ink-row{display:grid;grid-template-columns:17px minmax(0,1fr);align-items:baseline;gap:4px;border:0;border-top:1px solid rgba(58,46,34,.10);background:transparent;padding:2px 1px;text-align:left;cursor:pointer;font-family:\"Noto Serif SC\",\"Source Han Serif SC\",\"Songti SC\",\"SimSun\",serif}",
    ".ink-row b{font-size:14px;line-height:1.1;color:#A92B22;font-weight:800}",
    ".ink-row span{font-size:8.5px;line-height:1.35;color:#3A2E22}",
    ".ink-row.on,.ink-row:hover{background:rgba(169,43,34,.08)}",
    ".ink-detail{font-size:8.4px;line-height:1.4;color:#8A7757;min-height:12px;border-bottom:1px solid rgba(58,46,34,.10);padding-bottom:3px}",
    ".acc{display:flex;align-items:flex-start;gap:8px;margin-top:1px}",
    ".acc-preview{flex:0 0 92px;width:92px;height:92px;background:#EFE7D8;border:1px solid rgba(90,79,64,.18);overflow:hidden}",
    ".acc canvas{width:92px;height:92px;display:block}",
    ".acc-ctrl{flex:1 1 auto;min-width:0;display:flex;gap:6px;align-items:flex-start}",
    ".acc .pass-n{font-family:Georgia,\"Times New Roman\",serif;font-size:34px;color:#A92B22;line-height:.95;font-weight:700;white-space:nowrap}",
    ".acc .pass-n small{display:block;font-family:\"Noto Serif SC\",\"Source Han Serif SC\",\"Songti SC\",\"SimSun\",serif;font-size:9px;color:#3A2E22;font-weight:600;margin-top:2px}",
    "#pass-slider{writing-mode:vertical-lr;direction:rtl;width:18px;height:92px;accent-color:#A92B22;flex:0 0 18px;margin:0}",
    ".acc .copy{font-size:8.5px;color:#3A2E22;line-height:1.45;max-width:78px}",
    ".cmp{display:grid;grid-template-columns:repeat(4,1fr);gap:4px;font-size:8px;color:#3A2E22}",
    ".cmp div{display:flex;flex-direction:column;align-items:flex-start;gap:1px;padding:2px;border-top:1px solid rgba(58,46,34,.12);cursor:pointer}",
    ".cmp div.on{background:rgba(169,43,34,.10);outline:1px solid rgba(169,43,34,.28)}",
    ".cmp .sw{display:block;width:100%;height:18px;border:1px solid rgba(58,46,34,.14)}",
    ".cmp .sw0{background:#F4F1EA}.cmp .sw1{background:#D8CBAF}.cmp .sw2{background:#5A4F40}.cmp .sw3{background:#15120E}",
    ".cmp b{font-size:8.5px;color:#15120E}.cmp span{font-family:Georgia,\"Times New Roman\",serif;font-size:7.6px;white-space:nowrap}",
    ".b5{display:flex;flex-direction:column;gap:6px;padding-left:12px;padding-right:4px;background:transparent;color:#221B12}",
    ".black-art{flex:1 1 auto;min-height:0;position:relative;overflow:hidden;background:#23211C;border:1px solid rgba(35,33,28,.25)}",
    ".black-art>img{width:100%;height:100%;object-fit:cover;object-position:center 46%;display:block;filter:contrast(1.04) saturate(.92)}",
    ".hot{position:absolute;display:inline-flex;align-items:center;gap:3px;border:0;background:rgba(21,18,14,.74);color:#EFE7D8;font-size:8px;line-height:1;padding:2px 6px 2px 2px;border-radius:999px;white-space:nowrap;cursor:pointer;z-index:2;box-shadow:0 0 0 1px rgba(244,241,234,.16);font-family:\"Noto Serif SC\",\"Source Han Serif SC\",\"Songti SC\",\"SimSun\",serif}",
    ".hot b{display:inline-flex;align-items:center;justify-content:center;width:14px;height:14px;border-radius:50%;background:#A92B22;color:#F4F1EA;font-family:\"KaiTi\",\"STKaiti\",serif;font-size:9px;font-weight:700}",
    ".hot.on,.hot:hover{background:rgba(169,43,34,.88);box-shadow:0 0 0 2px rgba(244,241,234,.68)}",
    ".b5-note{font-size:9.5px;line-height:1.5;color:#3A2E22;text-align:center;border-top:1px solid rgba(58,46,34,.12);border-bottom:1px solid rgba(58,46,34,.12);padding:3px 0}",
    ".late-pair{display:flex;gap:6px;font-size:8px;color:#3A2E22}",
    ".late-pair div{flex:1;height:46px;position:relative;overflow:hidden;border:1px solid rgba(58,46,34,.16);background:#23211C}",
    ".late-pair img{width:100%;height:100%;object-fit:cover;display:block}",
    ".late-pair span{position:absolute;left:3px;bottom:2px;background:rgba(21,18,14,.72);color:#EFE7D8;padding:1px 3px;font-size:7.5px;line-height:1.2}",
    ".b6{display:flex;flex-direction:column;justify-content:space-between;gap:4px;padding:4px 0 260px 12px}",
    ".quote-block{border-left:1px solid #9A3B25;padding-left:8px}",
    ".quote-block p{margin:0 0 3px;font-size:10.5px;line-height:1.6;color:#221B12}",
    ".quote-block small{font-size:8.5px;color:#8A7757}",
    ".seals-pair{display:flex;gap:7px;align-items:center;margin:5px 0 2px}",
    ".seals-pair .seal{width:36px;height:44px;display:flex;align-items:center;justify-content:center;text-align:center;font-family:\"KaiTi\",\"STKaiti\",serif;font-size:9.5px;line-height:1.1;writing-mode:vertical-rl;letter-spacing:.04em}",
    ".seals-pair .solid{background:#A92B22;color:#F4F1EA;border:1px solid #A92B22}",
    ".seals-pair .hollow{background:#F4F1EA;color:#A92B22;border:1px solid #A92B22}",
    ".seal-note{font-size:8px;color:#5A4F40;line-height:1.4}",
    ".diagram-block h4{margin:3px 0 1px;font-size:9px;letter-spacing:.06em;color:#3A2E22;font-weight:700}",
    ".diagram-block svg{width:100%;height:40px;display:block;border-top:1px solid rgba(58,46,34,.10)}",
    ".num3{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;font-size:8.5px;color:#5A4F40;text-align:center;border-top:1px solid rgba(58,46,34,.12);padding-top:4px}",
    ".num3 b{display:block;font-family:Georgia,\"Times New Roman\",serif;font-size:18px;line-height:1.05;color:#A92B22}",
    ".brush-time{grid-column:1/-1;grid-row:2;position:relative;padding:20px 150px 8px 8px;background:linear-gradient(90deg,rgba(244,241,234,.52),rgba(239,231,216,.24) 44%,rgba(138,119,87,.18) 72%,rgba(21,18,14,.24));border-top:1px solid rgba(58,46,34,.14)}",
    ".brush-time .ttl{position:absolute;left:10px;top:4px;font-size:9.5px;letter-spacing:.16em;color:#3A2E22;font-weight:700}",
    ".bt-read{position:absolute;left:50%;top:32px;transform:translateX(-50%);font-size:15px;font-weight:700;text-align:center;white-space:nowrap;color:#15120E;font-family:\"Noto Serif SC\",\"Source Han Serif SC\",\"Songti SC\",\"SimSun\",serif}",
    ".bt-track{display:flex;align-items:center;justify-content:space-between;height:100%;position:relative;margin-top:26px;background:linear-gradient(90deg,rgba(244,241,234,.2),rgba(229,217,195,.2) 30%,rgba(138,119,103,.24) 66%,rgba(21,18,14,.86)) top/100% 1px no-repeat}",
    ".bt-node{border:0;background:transparent;text-align:center;font-size:11px;color:#221B12;position:relative;z-index:2;padding:10px 6px 4px;cursor:pointer;font-family:\"Noto Serif SC\",\"Source Han Serif SC\",\"Songti SC\",\"SimSun\",serif}",
    ".bt-node i{display:block;width:11px;height:11px;border-radius:50%;background:#F4F1EA;border:2px solid #5A4F40;margin:0 auto 4px}",
    ".bt-node.active{color:#A92B22;font-weight:800}",
    ".bt-node.active i{background:#A92B22;border-color:#F4F1EA;box-shadow:0 0 0 5px rgba(169,43,34,.22)}",
    ".bt-node:focus,.bt-node:focus-visible{outline:2px solid #9A3B25;outline-offset:2px}",
    ".bt-track .bt-node.active:nth-child(5){color:#F4F1EA}",
    ".brush-foot{grid-column:1/-1;grid-row:3;font-size:9.5px;color:#8A7757;display:flex;justify-content:space-between;align-items:center}",
    ".bx-warn{display:none;position:absolute;left:8px;top:4px;z-index:5;background:#F4F1EA;border:1px solid #9A3B25;color:#9A3B25;font-size:9px;padding:2px 6px}",
    ".bx-warn.on{display:block}",
    "#brush.active ~ #assistant,html body #brush.active ~ #assistant{right:96px;bottom:260px}",
    "@media(max-width:1100px){.brush-grid{grid-template-columns:32px 164px minmax(0,1fr) 178px minmax(0,1fr) 188px;padding:10px 12px 0;gap:0 8px}.b4{overflow:auto}.brush-time{padding-right:138px}.b6{padding-bottom:260px}}",
    "@media(max-width:900px){#brush{overflow:auto}.brush-grid{position:relative;min-height:940px;min-width:1040px}}"
  ].join("\n");

  function assertionError(message, actual, expected) {
    if (typeof module !== "undefined" && module.exports && typeof require === "function") {
      try {
        var nodeAssert = require("node:assert");
        return new nodeAssert.AssertionError({
          message: message,
          actual: actual,
          expected: expected
        });
      } catch (error) {
        if (error && (error.name === "AssertionError" || error.code === "ERR_ASSERTION")) {
          return error;
        }
      }
    }
    var failure = new Error(message);
    failure.name = "AssertionError";
    failure.code = "ERR_ASSERTION";
    failure.actual = actual;
    failure.expected = expected;
    return failure;
  }

  function invariant(condition, message, actual, expected) {
    if (!condition) throw assertionError(message, actual, expected);
  }

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function finite(value, fallback) {
    var number = Number(value);
    return Number.isFinite(number) ? number : fallback;
  }

  function clampPass(value) {
    var number = Number(value);
    if (!Number.isFinite(number)) number = DEFAULT_PASS;
    number = Math.round(number);
    if (number < PASS_MIN) number = PASS_MIN;
    if (number > PASS_MAX) number = PASS_MAX;
    return number;
  }

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function hasOwn(obj, key) {
    return Object.prototype.hasOwnProperty.call(obj, key);
  }

  function normalizeBrushData(input, options) {
    var opts = isObject(options) ? options : {};
    var source = input;
    if (source && isObject(source) && isObject(source.HBH_BRUSH)) source = source.HBH_BRUSH;
    if (source && isObject(source) && isObject(source.brush)) source = source.brush;
    if (source == null) source = opts.brush || opts.data || opts.HBH_BRUSH || null;
    if (source == null && global) source = global.HBH_BRUSH || null;
    return isObject(source) ? source : null;
  }

  function resolveAssets(options) {
    var opts = isObject(options) ? options : {};
    var source = isObject(opts.assets) ? opts.assets : {};
    return {
      portrait: source.portrait || opts.portrait || ASSETS.portrait,
      white: source.white || source.whiteArt || opts.whiteArt || ASSETS.white,
      black: source.black || source.blackArt || opts.blackArt || ASSETS.black,
      lateA: source.lateA || opts.lateA || ASSETS.lateA,
      lateB: source.lateB || opts.lateB || ASSETS.lateB,
      inkSource: source.inkSource || source.ink || opts.inkSource || ASSETS.inkSource
    };
  }

  function expectedNodeLabels() {
    return NODE_LABELS;
  }

  function validateBrush(input) {
    var data = normalizeBrushData(input);
    invariant(data && isObject(data), "brush data must be an object");
    invariant(Array.isArray(data.passes) && data.passes.length === 5,
      "brush passes must contain exactly 5 strokes", data.passes && data.passes.length, 5);
    invariant(data.passes.join(",") === "平,圆,留,重,变",
      "brush passes order mismatch", data.passes.join(","), "平,圆,留,重,变");
    invariant(Array.isArray(data.inks) && data.inks.length === 7,
      "brush inks must contain exactly 7 tones", data.inks && data.inks.length, 7);
    invariant(data.inks.join(",") === INK_ORDER.join(","),
      "brush inks order mismatch", data.inks.join(","), INK_ORDER.join(","));
    invariant(Array.isArray(data.panels) && data.panels.length === 2,
      "brush must contain exactly 2 panels", data.panels && data.panels.length, 2);
    var white = null;
    var black = null;
    data.panels.forEach(function (panel) {
      if (!isObject(panel)) return;
      if (panel.panel_id === "white") white = panel;
      if (panel.panel_id === "black") black = panel;
    });
    invariant(white && white.tone === "白宾虹", "white panel missing or wrong tone");
    invariant(black && black.tone === "黑宾虹", "black panel missing or wrong tone");
    invariant(Array.isArray(white.annotations) && white.annotations.length === 3,
      "white panel must contain 3 annotations",
      white.annotations && white.annotations.length, 3);
    invariant(Array.isArray(white.hotspots) && white.hotspots.length === 0,
      "white panel must not contain hotspots");
    white.annotations.forEach(function (annotation, index) {
      invariant(annotation.annotation_id === "white:" + (index + 1),
        "white annotation id mismatch at index " + index,
        annotation.annotation_id, "white:" + (index + 1));
      invariant(typeof annotation.label === "string" && annotation.label.length > 0,
        "white annotation label missing at index " + index);
      invariant(annotation.text === annotation.excerpt,
        "white annotation text must equal excerpt at index " + index);
    });
    invariant(Array.isArray(black.hotspots) && black.hotspots.length === 7,
      "black panel must contain exactly 7 hotspots",
      black.hotspots && black.hotspots.length, 7);
    if (Array.isArray(data.hotspots)) {
      invariant(data.hotspots.length === black.hotspots.length,
        "top-level hotspot count mismatch", data.hotspots.length, black.hotspots.length);
    }
    black.hotspots.forEach(function (hotspot, index) {
      invariant(hotspot.order === index + 1,
        "hotspot order mismatch at index " + index, hotspot.order, index + 1);
      invariant(hotspot.label === HOTSPOT_LABELS[index],
        "hotspot label mismatch: " + HOTSPOT_LABELS[index], hotspot.label, HOTSPOT_LABELS[index]);
      invariant(hotspot.ink === HOTSPOT_LABELS[index].charAt(0),
        "hotspot ink mismatch: " + hotspot.label, hotspot.ink, HOTSPOT_LABELS[index].charAt(0));
      invariant(hotspot.hotspot_id === "black:" + hotspot.ink,
        "hotspot id mismatch: " + hotspot.label, hotspot.hotspot_id, "black:" + hotspot.ink);
    });
    invariant(Array.isArray(data.nodes) && data.nodes.length === 5,
      "brush reform nodes must contain exactly 5 nodes",
      data.nodes && data.nodes.length, 5);
    var labels = data.nodes.map(function (node) { return node && node.label; });
    invariant(labels.join("|") === expectedNodeLabels().join("|"),
      "brush reform node labels mismatch", labels.join("|"), expectedNodeLabels().join("|"));
    invariant(data.default_node === DEFAULT_NODE,
      "brush default node must be qingcheng", data.default_node, DEFAULT_NODE);
    var defaults = data.nodes.filter(function (node) { return node && node.default === true; });
    invariant(defaults.length === 1 && defaults[0].node_id === DEFAULT_NODE,
      "brush default node must be unique qingcheng",
      defaults.map(function (node) { return node.node_id; }).join(","), DEFAULT_NODE);
    if (isObject(data.meta) && isObject(data.meta.metrics)) {
      var metrics = data.meta.metrics;
      if (metrics.quotes != null && Array.isArray(data.quotes)) {
        invariant(metrics.quotes === data.quotes.length,
          "brush quote count mismatch", metrics.quotes, data.quotes.length);
      }
      if (metrics.passes != null) {
        invariant(metrics.passes === data.passes.length,
          "brush metric passes mismatch", metrics.passes, data.passes.length);
      }
      if (metrics.inks != null) {
        invariant(metrics.inks === data.inks.length,
          "brush metric inks mismatch", metrics.inks, data.inks.length);
      }
      if (metrics.panels != null) {
        invariant(metrics.panels === data.panels.length,
          "brush metric panels mismatch", metrics.panels, data.panels.length);
      }
      if (metrics.annotations != null) {
        invariant(metrics.annotations === white.annotations.length,
          "brush metric annotations mismatch", metrics.annotations, white.annotations.length);
      }
      if (metrics.hotspots != null) {
        invariant(metrics.hotspots === black.hotspots.length,
          "brush metric hotspots mismatch", metrics.hotspots, black.hotspots.length);
      }
      if (metrics.nodes != null) {
        invariant(metrics.nodes === data.nodes.length,
          "brush metric nodes mismatch", metrics.nodes, data.nodes.length);
      }
    }
    return true;
  }

  function validateBrushModel(model) {
    invariant(model && isObject(model), "brush model must be an object");
    invariant(Array.isArray(model.passes) && model.passes.length === 5,
      "model passes must contain exactly 5 strokes",
      model.passes && model.passes.length, 5);
    invariant(Array.isArray(model.inks) && model.inks.length === 7,
      "model inks must contain exactly 7 tones",
      model.inks && model.inks.length, 7);
    invariant(Array.isArray(model.annotations) && model.annotations.length === 3,
      "model annotations must contain exactly 3 cards",
      model.annotations && model.annotations.length, 3);
    invariant(Array.isArray(model.hotspots) && model.hotspots.length === 7,
      "model hotspots must contain exactly 7 capsules",
      model.hotspots && model.hotspots.length, 7);
    model.hotspots.forEach(function (hotspot, index) {
      invariant(hotspot.label === HOTSPOT_LABELS[index],
        "model hotspot label mismatch: " + HOTSPOT_LABELS[index],
        hotspot.label, HOTSPOT_LABELS[index]);
      invariant(hotspot.ink === HOTSPOT_LABELS[index].charAt(0),
        "model hotspot ink mismatch: " + hotspot.label,
        hotspot.ink, HOTSPOT_LABELS[index].charAt(0));
    });
    invariant(Array.isArray(model.nodes) && model.nodes.length === 5,
      "model nodes must contain exactly 5 nodes",
      model.nodes && model.nodes.length, 5);
    invariant(model.defaultNode === DEFAULT_NODE,
      "model default node must be qingcheng", model.defaultNode, DEFAULT_NODE);
    invariant(model.selectedNode && model.selectedNode.node_id === model.selectedNodeId,
      "model selected node is inconsistent",
      model.selectedNode && model.selectedNode.node_id, model.selectedNodeId);
    invariant(model.nodes.some(function (node) {
      return node.node_id === model.selectedNodeId;
    }), "model selected node must exist in nodes", model.selectedNodeId);
    invariant(Number.isInteger(model.pass) && model.pass >= PASS_MIN && model.pass <= PASS_MAX,
      "model pass must be an integer within 1..12", model.pass);
    var mapping = model.passMapping || {};
    invariant(mapping.pass === model.pass, "model pass mapping mismatch", mapping.pass, model.pass);
    var expectedT = (model.pass - 1) / 11;
    invariant(Math.abs(mapping.t - expectedT) < 1e-12,
      "model t must equal (n - 1) / 11", mapping.t, expectedT);
    invariant(Math.abs(mapping.brightness - (1.50 + (0.76 - 1.50) * expectedT)) < 1e-4,
      "model brightness mapping mismatch", mapping.brightness);
    invariant(Math.abs(mapping.contrast - (0.78 + (1.42 - 0.78) * expectedT)) < 1e-4,
      "model contrast mapping mismatch", mapping.contrast);
    invariant(Math.abs(mapping.grayscale - (0.08 + (0.40 - 0.08) * expectedT)) < 1e-4,
      "model grayscale mapping mismatch", mapping.grayscale);
    invariant(Math.abs(mapping.saturate - (1.00 + (0.50 - 1.00) * expectedT)) < 1e-4,
      "model saturate mapping mismatch", mapping.saturate);
    var filter = String(mapping.filter || "");
    ["brightness(", "contrast(", "grayscale(", "saturate("].forEach(function (token) {
      var count = filter.split(token).length - 1;
      invariant(count === 1, "model filter must apply " + token + " exactly once", count, 1);
    });
    var expectedSpecks = model.pass >= 8 ? (model.pass - 7) * 5 : 0;
    invariant(mapping.speckCount === expectedSpecks,
      "model speck count mismatch", mapping.speckCount, expectedSpecks);
    invariant(Array.isArray(model.compare) && model.compare.length === 4,
      "model compare grid must contain 4 cells",
      model.compare && model.compare.length, 4);
    var expectedCompare = [[55, 12], [30, 18], [12, 35], [3, 35]];
    model.compare.forEach(function (row, index) {
      invariant(row.white === expectedCompare[index][0] && row.black === expectedCompare[index][1],
        "model compare percentages mismatch at index " + index,
        row.white + "/" + row.black,
        expectedCompare[index][0] + "/" + expectedCompare[index][1]);
    });
    return true;
  }

  function findNode(nodes, nodeId) {
    if (!Array.isArray(nodes) || nodeId == null) return null;
    var id = String(nodeId);
    for (var i = 0; i < nodes.length; i += 1) {
      var node = nodes[i];
      if (!node) continue;
      if (node.node_id === id || node.label === id) return node;
    }
    return null;
  }

  function nodeRead(node) {
    if (!node) return "";
    return NODE_READS[node.node_id] || node.excerpt || node.label || "";
  }

  function buildBrushModel(input, options) {
    var opts = isObject(options) ? options : {};
    if (input && input.model && isObject(input.model)) {
      input = input.model;
    }
    var data = normalizeBrushData(input, opts);
    if (opts.validate !== false) validateBrush(data);
    var assets = resolveAssets(opts);

    var passes = PASS_STROKES.map(function (stroke, index) {
      var raw = Array.isArray(data.passes) ? data.passes[index] : stroke.key;
      return {
        index: index,
        key: raw == null ? stroke.key : String(raw),
        name: stroke.name,
        desc: stroke.desc,
        path: stroke.path,
        color: stroke.color,
        width: stroke.width
      };
    });
    var inks = (Array.isArray(data.inks) ? data.inks : INK_ORDER).map(function (ink) {
      return {
        ink: ink,
        key: ink,
        def: INK_DEFS[ink] || "",
        label: INK_LABELS[ink] || ink
      };
    });

    var whiteRaw = null;
    var blackRaw = null;
    (data.panels || []).forEach(function (panel) {
      if (panel && panel.panel_id === "white") whiteRaw = panel;
      if (panel && panel.panel_id === "black") blackRaw = panel;
    });

    var annotations = (whiteRaw && Array.isArray(whiteRaw.annotations) ? whiteRaw.annotations : []).map(function (annotation, index) {
      var position = ANNOTATION_POSITIONS[index] || { left: "8%", top: (10 + index * 22) + "%" };
      var style = "";
      if (position.left) style += "left:" + position.left + ";";
      if (position.right) style += "right:" + position.right + ";";
      if (position.top) style += "top:" + position.top + ";";
      if (position.bottom) style += "bottom:" + position.bottom + ";";
      return {
        annotation_id: annotation.annotation_id,
        label: annotation.label,
        text: annotation.text || annotation.excerpt || "",
        excerpt: annotation.excerpt || annotation.text || "",
        year: annotation.year,
        page: annotation.page,
        line: annotation.line,
        style: style
      };
    });

    var hotspotSource = blackRaw && Array.isArray(blackRaw.hotspots) && blackRaw.hotspots.length
      ? blackRaw.hotspots
      : (Array.isArray(data.hotspots) ? data.hotspots : []);
    var hotspots = hotspotSource.map(function (hotspot, index) {
      var pos = HOTSPOT_POSITIONS[hotspot.ink] || [25 + index * 8, 20 + index * 9];
      return {
        order: hotspot.order,
        hotspot_id: hotspot.hotspot_id,
        ink: hotspot.ink,
        label: hotspot.label || HOTSPOT_LABELS[index],
        excerpt: hotspot.excerpt || "",
        year: hotspot.year,
        x: pos[0],
        y: pos[1]
      };
    });

    var defaultNode = data.default_node || DEFAULT_NODE;
    var requestedNode = opts.node;
    if (requestedNode == null && opts.state && opts.state.brush) {
      requestedNode = opts.state.brush.node;
    }
    var selected = findNode(data.nodes, requestedNode) || findNode(data.nodes, defaultNode) || (data.nodes || [])[0];
    var selectedNodeId = selected ? selected.node_id : defaultNode;
    var nodes = (data.nodes || []).map(function (node) {
      return {
        order: node.order,
        node_id: node.node_id,
        label: node.label,
        year: node.year,
        page: node.page,
        line: node.line,
        excerpt: node.excerpt || "",
        default: node.default === true,
        read: nodeRead(node),
        active: node.node_id === selectedNodeId
      };
    });
    var selectedNode = nodes.filter(function (node) { return node.node_id === selectedNodeId; })[0] || null;

    var passSource = opts.pass;
    if (passSource == null && opts.state && opts.state.brush) {
      if (opts.state.brush.passes != null) passSource = opts.state.brush.passes;
      else if (opts.state.brush.pass != null) passSource = opts.state.brush.pass;
    }
    if (passSource == null) passSource = DEFAULT_PASS;
    var pass = clampPass(passSource);
    var passMapping = Ink.inkMapping(pass);

    return {
      data: data,
      assets: assets,
      passes: passes,
      inks: inks,
      panels: data.panels,
      white: whiteRaw || { panel_id: "white", tone: "白宾虹", title: "白宾虹 · 早年山水", annotations: [] },
      black: blackRaw || { panel_id: "black", tone: "黑宾虹", title: "黑宾虹 · 1955 年绝笔《黄山汤口》", hotspots: [] },
      annotations: annotations,
      hotspots: hotspots,
      nodes: nodes,
      defaultNode: defaultNode,
      selectedNodeId: selectedNodeId,
      selectedNode: selectedNode,
      read: selectedNode ? selectedNode.read : "",
      pass: pass,
      passMapping: passMapping,
      copy: passMapping.copy,
      compare: TONE_COMPARE,
      ratios: RATIO_BARS,
      metrics: data.meta && data.meta.metrics ? data.meta.metrics : null,
      gridColumns: GRID_COLUMNS,
      gridRows: GRID_ROWS
    };
  }

  function strokeSvg(stroke) {
    var width = stroke.width || 2;
    return '<svg viewBox="0 0 72 22" role="img" aria-label="' + esc(stroke.desc) + '">' +
      '<path d="' + esc(stroke.path) + '" fill="none" stroke="' + esc(stroke.color) +
      '" stroke-width="' + esc(width) + '" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  }

  function renderBrushHtml(input, options) {
    var opts = isObject(options) ? options : {};
    var model = input && input.passMapping && input.selectedNode ? input : buildBrushModel(input, opts);
    if (opts.validate !== false) validateBrushModel(model);
    var assets = model.assets || resolveAssets(opts);
    var white = model.white || {};
    var black = model.black || {};

    var col1 = '<div class="b-col b1">' +
      '<div class="seal">宾虹</div>' +
      '<div class="b1-mid"><span class="b1-small">笔墨分析</span><h2 class="b1-title">五笔七墨</h2></div>' +
      '<div class="b1-foot">黄山汤口</div></div>';

    var strokesHtml = model.passes.map(function (stroke) {
      return '<div class="stroke-row" data-stroke="' + esc(stroke.key) + '">' +
        strokeSvg(stroke) + '<b>' + esc(stroke.name) + '</b><span>' + esc(stroke.desc) + '</span></div>';
    }).join("");
    var col2 = '<div class="b-col b2" id="brush-col2">' +
      '<div class="b2-head">' +
      '<img src="' + esc(assets.portrait) + '" alt="黄宾虹小像" class="b2-portrait">' +
      '<div class="b2-meta"><h3>黄宾虹</h3><div class="b2-dates">1865–1955</div>' +
      '<div>浙江金华 祖籍歙县</div><div>画家·学者·金石家</div>' +
      '<span class="in90">享年 90</span></div></div>' +
      '<p class="b2-bio">早岁临古习画，干笔淡墨，清疏有骨；中年贵池、青城坐雨，悟山川烟雨之变；晚岁由白入黑，积墨层层，浑厚华滋；九十二岁绝笔《黄山汤口》，纸本设色立轴，成黑宾虹之极。</p>' +
      '<h4 class="b2-h">五笔 · 平圆留重变</h4>' + strokesHtml +
      '<div class="scroll-silhouette"><div class="ss-shape"><i></i></div>' +
      '<span>尺幅 171.5 × 96 cm ·《黄山汤口》立轴 纸本设色</span></div></div>';

    var annotationsHtml = model.annotations.map(function (annotation) {
      return '<div class="anno" data-annotation-id="' + esc(annotation.annotation_id) +
        '" style="' + esc(annotation.style) + '"><b>' + esc(annotation.label) + '</b>' +
        '<span>' + esc(annotation.year) + '</span><p>' + esc(annotation.text) + '</p></div>';
    }).join("");
    var ratiosHtml = model.ratios.map(function (row) {
      return '<div class="rbar"><span>' + esc(row.label) + '</span><i style="width:' +
        esc(row.percent) + '%"></i></div>';
    }).join("");
    var col3 = '<div class="b-col b3" id="brush-col3">' +
      '<h3>' + esc(white.title || "白宾虹 · 早年山水") + '</h3>' +
      '<div class="b3-sub">约 1920s–30s 初｜干笔淡墨、疏淡清逸｜笔线清晰可辨，结构外露</div>' +
      '<div class="white-art"><img src="' + esc(assets.white) + '" alt="' + esc(white.work || "仿倪云林图册") + '">' +
      annotationsHtml + '</div>' +
      '<div class="ratio-bars">' + ratiosHtml + '</div></div>';

    var inkRows = model.inks.map(function (ink) {
      return '<button class="ink-row" type="button" data-ink="' + esc(ink.ink) +
        '" aria-pressed="false"><b>' + esc(ink.ink) + '</b><span>' + esc(ink.def) + '</span></button>';
    }).join("");
    var compareHtml = model.compare.map(function (row, index) {
      return '<div data-k="' + index + '" data-tone="' + esc(row.tone) + '">' +
        '<i class="sw sw' + index + '"></i><b>' + esc(row.label) + '</b>' +
        '<span>' + row.white + '% vs ' + row.black + '%</span></div>';
    }).join("");
    var col4 = '<div class="b-col b4" id="brush-col4">' +
      '<h3>七墨 · 浓淡破泼积焦宿</h3>' +
      '<div class="ink-list">' + inkRows + '</div>' +
      '<div class="ink-detail" id="ink-detail">点选墨法，联动右画标位</div>' +
      '<h4 class="b4-h2">积墨 · 拖动看「黑」如何积成</h4>' +
      '<div class="acc"><div class="acc-preview">' +
      '<canvas id="ink-canvas" width="180" height="180" aria-label="积墨局部画布"></canvas></div>' +
      '<div class="acc-ctrl"><div class="pass-n"><span id="bxJiNum"><span id="pass-num">' +
      model.pass + '</span></span><small>第<span id="pass-label">' + model.pass + '</span>遍</small></div>' +
      '<input id="pass-slider" type="range" min="1" max="12" value="' + model.pass +
      '" step="1" aria-label="积墨遍数" aria-valuenow="' + model.pass + '">' +
      '<div class="copy" id="pass-copy">' + esc(model.copy) + '</div></div></div>' +
      '<h4 class="b4-h2">墨色构成 · 占比对照</h4>' +
      '<div class="cmp" id="cmp">' + compareHtml + '</div></div>';

    var hotspotsHtml = model.hotspots.map(function (hotspot) {
      return '<button class="hot" type="button" data-ink="' + esc(hotspot.ink) +
        '" data-hotspot-id="' + esc(hotspot.hotspot_id) + '" aria-pressed="false" style="left:' +
        hotspot.x + '%;top:' + hotspot.y + '%"><b>' + esc(hotspot.ink) + '</b><span>' +
        esc(hotspot.label) + '</span></button>';
    }).join("");
    var col5 = '<div class="b-col b5" id="brush-col5">' +
      '<h3>' + esc(black.title || "黑宾虹 ·《黄山汤口》") + '</h3>' +
      '<div class="b5-sub">1955 绝笔｜92 岁凭记忆勾山｜171.5×96cm｜故宫博物院藏</div>' +
      '<div class="black-art"><img src="' + esc(assets.black) + '" alt="1955 绝笔黄山汤口">' +
      hotspotsHtml + '</div>' +
      '<div id="bxWarn" class="bx-warn" role="status" aria-live="polite"></div>' +
      '<div class="b5-note">如行夜山，昏黑中层层深厚。</div>' +
      '<div class="late-pair"><div><img src="' + esc(assets.lateA) + '" alt="晚年积墨 层峦飞瀑">' +
      '<span>晚年积墨 · 层峦飞瀑</span></div><div><img src="' + esc(assets.lateB) +
      '" alt="晚年积墨 夜山"><span>晚年积墨 · 夜山</span></div></div></div>';

    var col6 = '<div class="b-col b6" id="brush-col6">' +
      '<div class="quote-block"><p>我用积墨，意在墨中求层次，表现山川浑然之气。</p><small>—— 黄宾虹</small></div>' +
      '<div class="seals-pair"><span class="seal solid">浑厚华滋</span>' +
      '<span class="seal hollow">黑墨团中天地宽</span></div>' +
      '<div class="seal-note">浑厚华滋 · 黑墨团中天地宽：积墨求层次，黑里透亮。</div>' +
      '<div class="diagram-block"><h4>章法 · 深远高远平远</h4>' +
      '<svg viewBox="0 0 190 46" role="img" aria-label="章法三远曲线">' +
      '<path d="M8 38 Q52 10 96 30 T182 14" fill="none" stroke="#3A2E22" stroke-width="1.3"/>' +
      '<path d="M8 42 Q74 26 182 30" fill="none" stroke="#5A4F40" stroke-width="1.1" stroke-dasharray="3 2"/>' +
      '<path d="M16 40 L54 16 L92 40 M104 40 L136 20 L170 40" fill="none" stroke="#9A3B25" stroke-width=".9"/>' +
      '</svg></div>' +
      '<div class="diagram-block"><h4>墨色趋向 · 一生</h4>' +
      '<svg viewBox="0 0 190 46" role="img" aria-label="墨色一生上升曲线">' +
      '<path d="M8 40 C50 39 78 34 104 23 S150 11 182 5" fill="none" stroke="#15120E" stroke-width="1.7"/>' +
      '<circle cx="104" cy="23" r="3" fill="#A92B22"/>' +
      '<text x="109" y="20" font-size="8" fill="#A92B22">60岁变法</text></svg></div>' +
      '<div class="num3"><div><b>90</b>享年</div><div><b>≈60</b>变法起</div>' +
      '<div><b>1955</b>绝笔</div></div></div>';

    var nodesHtml = model.nodes.map(function (node) {
      var active = node.node_id === model.selectedNodeId;
      return '<button class="bt-node' + (active ? ' active' : '') + '" type="button" role="tab" ' +
        'aria-selected="' + (active ? 'true' : 'false') + '" data-node="' + esc(node.node_id) +
        '" tabindex="0"><i></i><span>' + esc(node.label) + '</span></button>';
    }).join("");
    var timeHtml = '<div class="brush-time" id="brush-time">' +
      '<div class="ttl">变法 · 白 → 黑｜一场跨越半世纪的笔墨之变</div>' +
      '<div class="bt-read" id="bxTlRead"><span id="bt-read">' + esc(model.read) + '</span></div>' +
      '<div class="bt-track" role="tablist" aria-label="变法时间轴">' + nodesHtml + '</div></div>';

    var footHtml = '<div class="brush-foot"><span>资料来源：年谱原文与同批核验数据 · 图元均为原生 SVG / Canvas</span>' +
      '<span>五笔：平 圆 留 重 变 · 七墨：浓 淡 破 泼 积 焦 宿</span></div>';

    return '<div class="brush-grid" data-default-node="' + esc(model.defaultNode) +
      '" data-pass="' + model.pass + '" data-node="' + esc(model.selectedNodeId) + '">' +
      col1 + col2 + col3 + col4 + col5 + col6 + timeHtml + footHtml + '</div>';
  }

  function renderBrushTimeHtml(input, options) {
    var model = input && input.passMapping && input.selectedNode ? input : buildBrushModel(input, options);
    var nodesHtml = model.nodes.map(function (node) {
      var active = node.node_id === model.selectedNodeId;
      return '<button class="bt-node' + (active ? ' active' : '') + '" type="button" role="tab" ' +
        'aria-selected="' + (active ? 'true' : 'false') + '" data-node="' + esc(node.node_id) +
        '" tabindex="0"><i></i><span>' + esc(node.label) + '</span></button>';
    }).join("");
    return '<div class="ttl">变法 · 白 → 黑｜一场跨越半世纪的笔墨之变</div>' +
      '<div class="bt-read" id="bxTlRead"><span id="bt-read">' + esc(model.read) + '</span></div>' +
      '<div class="bt-track" role="tablist" aria-label="变法时间轴">' + nodesHtml + '</div>';
  }

  function ensureStyles(doc) {
    if (!doc) return;
    var existing = typeof doc.getElementById === "function" ? doc.getElementById(BRUSH_STYLE_ID) : null;
    if (existing) return;
    if (!doc.head || typeof doc.createElement !== "function") return;
    var style = doc.createElement("style");
    style.id = BRUSH_STYLE_ID;
    style.textContent = BRUSH_CSS;
    doc.head.appendChild(style);
  }

  function setClass(element, name, on) {
    if (!element || !element.classList) return;
    if (typeof element.classList.toggle === "function") {
      element.classList.toggle(name, !!on);
    } else if (on && typeof element.classList.add === "function") {
      element.classList.add(name);
    } else if (!on && typeof element.classList.remove === "function") {
      element.classList.remove(name);
    }
  }

  function dataValue(element, name) {
    if (!element) return "";
    if (element.dataset && element.dataset[name] != null) return String(element.dataset[name]);
    if (typeof element.getAttribute === "function") {
      var value = element.getAttribute("data-" + name);
      return value == null ? "" : String(value);
    }
    return "";
  }

  function queryAll(root, selector) {
    if (!root || typeof root.querySelectorAll !== "function") return [];
    try {
      var list = root.querySelectorAll(selector);
      return list ? Array.prototype.slice.call(list) : [];
    } catch (error) {
      return [];
    }
  }

  function queryOne(root, selector) {
    if (!root || typeof root.querySelector !== "function") return null;
    try {
      return root.querySelector(selector) || null;
    } catch (error) {
      return null;
    }
  }

  function pickElement(opts, root, doc, selector, id) {
    if (opts && opts[id]) return opts[id];
    var found = queryOne(root, selector);
    if (found) return found;
    if (doc && typeof doc.getElementById === "function") return doc.getElementById(id);
    return null;
  }

  function paintBrushInk(target, image, pass, options) {
    var opts = isObject(options) ? options : {};
    var ctx = null;
    var canvas = null;
    if (target && typeof target.getContext === "function") {
      canvas = target;
      ctx = target.getContext("2d");
    } else if (target && typeof target.drawImage === "function") {
      ctx = target;
      canvas = target.canvas || null;
    } else if (target && isObject(target)) {
      var merged = Object.assign({}, target, opts);
      opts = merged;
      canvas = merged.canvas || null;
      if (canvas && typeof canvas.getContext === "function") ctx = canvas.getContext("2d");
      if (!ctx && merged.ctx) ctx = merged.ctx;
      image = merged.image || merged.inkImage || image;
      pass = merged.pass != null ? merged.pass : pass;
    }
    var n = clampPass(pass);
    if (!ctx) {
      var noCtx = Ink.paintInk({
        pass: n,
        document: opts.document || null,
        passNum: opts.passNum || null,
        passLabel: opts.passLabel || null,
        passCopy: opts.passCopy || null,
        slider: opts.slider || null,
        updateDom: opts.updateDom !== false
      });
      return noCtx;
    }
    return Ink.paintInk(ctx, image, n, {
      width: finite(opts.width, 180),
      height: finite(opts.height, 180),
      document: opts.document || null,
      passNum: opts.passNum || null,
      passLabel: opts.passLabel || null,
      passCopy: opts.passCopy || null,
      slider: opts.slider || null,
      updateDom: opts.updateDom !== false,
      rng: opts.rng
    });
  }

  function ensureInkImage(opts, root, doc) {
    if (opts && opts.inkImage) return opts.inkImage;
    if (opts && opts.image) return opts.image;
    if (root && root.__hbhInkImage) return root.__hbhInkImage;
    var ImageCtor = (opts && opts.window && opts.window.Image) ||
      (global && global.Image) || null;
    if (!ImageCtor) return null;
    var image = new ImageCtor();
    var assets = resolveAssets(opts);
    image.__hbhOnReady = null;
    image.onload = function () {
      if (typeof image.__hbhOnReady === "function") image.__hbhOnReady();
    };
    image.src = assets.inkSource;
    if (root) root.__hbhInkImage = image;
    if (doc) doc.__hbhInkImage = image;
    return image;
  }

  function updateInkCanvas(arg1, arg2) {
    var opts = {};
    if (arg1 && typeof arg1.querySelector === "function") {
      opts = isObject(arg2) ? Object.assign({}, arg2) : {};
      opts.root = arg1;
    } else if (arg1 && typeof arg1.getContext === "function") {
      opts = isObject(arg2) ? Object.assign({}, arg2) : {};
      opts.canvas = arg1;
    } else if (isObject(arg1)) {
      opts = arg1;
    }
    var root = opts.root || null;
    var doc = opts.document || (root && root.ownerDocument) ||
      (global && global.document) || null;
    var state = opts.state || null;
    var passSource = opts.pass;
    if (passSource == null && state && state.brush) {
      passSource = state.brush.passes != null ? state.brush.passes : state.brush.pass;
    }
    var pass = clampPass(passSource == null ? DEFAULT_PASS : passSource);
    if (state && state.brush) {
      state.brush.passes = pass;
      state.brush.pass = pass;
    }
    var canvas = opts.canvas || pickElement(opts, root, doc, "#ink-canvas", "ink-canvas");
    var slider = pickElement(opts, root, doc, "#pass-slider", "pass-slider");
    var passNum = pickElement(opts, root, doc, "#pass-num", "pass-num");
    var passLabel = pickElement(opts, root, doc, "#pass-label", "pass-label");
    var passCopy = pickElement(opts, root, doc, "#pass-copy", "pass-copy");
    var image = opts.inkImage || opts.image || ensureInkImage(opts, root, doc);
    if (image && typeof image.__hbhOnReady !== "undefined" && !image.__hbhOnReady) {
      image.__hbhOnReady = function () {
        updateInkCanvas(Object.assign({}, opts, {
          root: root,
          document: doc,
          state: state,
          pass: pass,
          canvas: canvas,
          inkImage: image
        }));
      };
    }
    if (slider) {
      if (slider.value !== undefined) slider.value = String(pass);
      if (typeof slider.setAttribute === "function") slider.setAttribute("aria-valuenow", String(pass));
    }
    var result = paintBrushInk(canvas, image, pass, {
      width: 180,
      height: 180,
      document: doc,
      passNum: passNum,
      passLabel: passLabel,
      passCopy: passCopy,
      slider: slider,
      updateDom: opts.updateDom !== false,
      rng: opts.rng
    });
    if (opts.updateDom !== false) {
      if (passNum) passNum.textContent = String(pass);
      if (passLabel) passLabel.textContent = String(pass);
      if (passCopy) passCopy.textContent = result.copy;
      if (slider) {
        if (slider.value !== undefined) slider.value = String(pass);
        if (typeof slider.setAttribute === "function") {
          slider.setAttribute("aria-valuenow", String(pass));
        }
      }
    }
    var num = queryOne(root, "#bxJiNum");
    if (num && num !== passNum) {
      var child = queryOne(num, "#pass-num");
      if (!child) num.textContent = String(pass);
    }
    if (root && typeof root.setAttribute === "function") root.setAttribute("data-pass", String(pass));
    if (typeof opts.onUpdate === "function") opts.onUpdate(result);
    return result;
  }

  function bindBrushInk(root, model, options) {
    var opts = isObject(options) ? options : {};
    var doc = opts.document || (root && root.ownerDocument) ||
      (global && global.document) || null;
    var state = opts.state || null;
    var activeInk = opts.activeInk || null;
    var controller = {
      activeInk: activeInk,
      lastResult: null
    };

    function applyTone(tone) {
      var result = Ink.highlightTone(tone, root);
      controller.lastResult = result;
      return result;
    }

    function selectInk(tone, persist) {
      var next = tone == null || tone === "" ? null : String(tone);
      if (persist) activeInk = activeInk === next ? null : next;
      controller.activeInk = activeInk;
      var shown = persist ? activeInk : next;
      applyTone(shown);
      if (state && state.brush) state.brush.ink = activeInk;
      if (typeof opts.onInk === "function") opts.onInk(activeInk, shown);
      return activeInk;
    }

    function getPass() {
      if (state && state.brush) {
        return clampPass(state.brush.passes != null ? state.brush.passes : state.brush.pass);
      }
      return clampPass(opts.pass != null ? opts.pass : (model ? model.pass : DEFAULT_PASS));
    }

    function updatePass(value) {
      var pass = clampPass(value);
      if (state && state.brush) {
        state.brush.passes = pass;
        state.brush.pass = pass;
      }
      controller.lastResult = updateInkCanvas({
        root: root,
        document: doc,
        state: state,
        pass: pass,
        inkImage: opts.inkImage || opts.image || null,
        onUpdate: opts.onUpdate
      });
      if (typeof opts.onPass === "function") opts.onPass(pass, controller.lastResult);
      if (typeof opts.onChange === "function") opts.onChange(pass, controller.lastResult);
      return controller.lastResult;
    }
    controller.selectInk = selectInk;
    controller.updatePass = updatePass;
    controller.getPass = getPass;

    function bindButton(button) {
      if (!button || typeof button.addEventListener !== "function") return;
      var tone = dataValue(button, "ink");
      if (!tone) return;
      button.addEventListener("click", function (event) {
        if (event && typeof event.preventDefault === "function") event.preventDefault();
        selectInk(tone, true);
      });
      button.addEventListener("mouseenter", function () { selectInk(tone, false); });
      button.addEventListener("mouseleave", function () { applyTone(activeInk); });
      button.addEventListener("keydown", function (event) {
        if (!event) return;
        if (event.key === "Enter" || event.key === " " || event.key === "Spacebar") {
          if (typeof event.preventDefault === "function") event.preventDefault();
          selectInk(tone, true);
        }
      });
    }

    queryAll(root, ".ink-row, .hot").forEach(bindButton);

    var cmp = queryOne(root, "#cmp");
    queryAll(cmp || root, ".cmp [data-k], #cmp [data-k]").forEach(function (cell) {
      if (!cell || typeof cell.addEventListener !== "function") return;
      var tone = dataValue(cell, "tone");
      if (!tone) return;
      cell.addEventListener("mouseenter", function () {
        applyTone(tone);
        queryAll(cmp || root, "[data-tone]").forEach(function (other) {
          setClass(other, "on", dataValue(other, "tone") === tone);
        });
      });
      cell.addEventListener("mouseleave", function () { applyTone(activeInk); });
    });

    var slider = queryOne(root, "#pass-slider");
    if (slider && typeof slider.addEventListener === "function") {
      var onSlider = function (event) {
        var target = event && event.target ? event.target : slider;
        updatePass(target && target.value != null ? target.value : slider.value);
      };
      slider.addEventListener("input", onSlider);
      slider.addEventListener("change", onSlider);
    }

    controller.updatePass(getPass());
    return controller;
  }

  function parseSelectReformArgs(first, second, third) {
    var state = null;
    var nodeId = null;
    var opts = {};
    if (first && isObject(first) && isObject(first.brush)) {
      state = first;
      if (second && isObject(second) && !Array.isArray(second) && (second.key || second.node_id || second.root || second.document)) {
        if (second.key || second.node_id) nodeId = second.node_id || second.key;
        opts = isObject(third) ? third : second;
      } else {
        nodeId = second;
        opts = isObject(third) ? third : {};
      }
    } else if (typeof first === "string") {
      nodeId = first;
      if (second && isObject(second) && isObject(second.brush)) {
        state = second;
        opts = isObject(third) ? third : {};
      } else {
        opts = isObject(second) ? second : {};
        state = opts.state && isObject(opts.state.brush) ? opts.state : null;
      }
    } else if (first && isObject(first)) {
      opts = first;
      state = opts.state && isObject(opts.state.brush) ? opts.state : null;
      nodeId = opts.node != null ? opts.node : opts.nodeId;
    }
    if (!state) state = { brush: { passes: DEFAULT_PASS, node: null } };
    if (!isObject(state.brush)) state.brush = { passes: DEFAULT_PASS, node: null };
    return { state: state, nodeId: nodeId, opts: opts };
  }

  function syncReformDom(state, node, opts) {
    var doc = opts.document || null;
    var root = opts.root || null;
    if (typeof root === "string" && doc && doc.querySelector) root = doc.querySelector(root);
    if (!root && doc && typeof doc.querySelector === "function") root = doc.querySelector("#brush");
    if (!root && doc && typeof doc.getElementById === "function") root = doc.getElementById("brush");
    if (!root) return { root: null, active: [] };
    var nodeId = node ? node.node_id : "";
    var active = [];
    queryAll(root, ".bt-node").forEach(function (button) {
      var id = dataValue(button, "node");
      var on = id === nodeId;
      setClass(button, "active", on);
      if (typeof button.setAttribute === "function") {
        button.setAttribute("aria-selected", on ? "true" : "false");
      }
      if (on) active.push(button);
    });
    var read = node ? nodeRead(node) : "";
    var readChild = queryOne(root, "#bt-read");
    var readBox = queryOne(root, "#bxTlRead");
    if (readChild) readChild.textContent = read;
    if (readBox && readBox !== readChild) {
      if (!readChild) readBox.textContent = read;
    }
    if (typeof root.setAttribute === "function") root.setAttribute("data-node", nodeId);
    return { root: root, active: active, read: read };
  }

  function selectReform(first, second, third) {
    var parsed = parseSelectReformArgs(first, second, third);
    var state = parsed.state;
    var opts = parsed.opts || {};
    var data = normalizeBrushData(opts.brush || opts.data || null, opts);
    var nodes = data && Array.isArray(data.nodes) ? data.nodes : [];
    var defaultNode = data && data.default_node ? data.default_node : DEFAULT_NODE;
    var requested = parsed.nodeId;
    if (requested && isObject(requested)) {
      requested = requested.node_id || requested.key || dataValue(requested, "node") || null;
    }
    var node = findNode(nodes, requested) || findNode(nodes, defaultNode);
    var nodeId = node ? node.node_id : (requested != null && requested !== "" ? String(requested) : defaultNode);
    if (!node && nodes.length) {
      node = nodes.filter(function (item) { return item.node_id === nodeId; })[0] || null;
    }
    state.brush.node = nodeId;
    var dom = syncReformDom(state, node, opts);
    var result = {
      state: state,
      node: node,
      nodeId: nodeId,
      read: node ? nodeRead(node) : "",
      active: dom.active,
      root: dom.root
    };
    if (typeof opts.onSelect === "function") opts.onSelect(result);
    if (typeof opts.onChange === "function") opts.onChange(result);
    return state;
  }

  function handleReformKey(event, nodeId, state, options) {
    if (!event) return false;
    var key = event.key;
    if (key !== "Enter" && key !== " " && key !== "Spacebar" && event.code !== "Space") return false;
    if (typeof event.preventDefault === "function") event.preventDefault();
    var opts = isObject(options) ? options : {};
    var target = nodeId;
    if (target && isObject(target)) {
      target = target.node_id || dataValue(target, "node") || null;
    }
    if (!state || !isObject(state.brush)) state = { brush: { passes: DEFAULT_PASS, node: null } };
    selectReform(state, target, opts);
    return true;
  }

  function bindReform(root, model, options) {
    var opts = isObject(options) ? options : {};
    var doc = opts.document || (root && root.ownerDocument) ||
      (global && global.document) || null;
    var state = opts.state || { brush: { passes: model ? model.pass : DEFAULT_PASS, node: model ? model.selectedNodeId : DEFAULT_NODE } };
    if (!isObject(state.brush)) state.brush = { passes: DEFAULT_PASS, node: null };
    if (!state.brush.node && model) state.brush.node = model.selectedNodeId;
    var data = opts.brush || opts.data || (model && model.data) || null;
    var context = {
      root: root,
      document: doc,
      brush: data,
      state: state,
      onSelect: opts.onSelect,
      onChange: opts.onChange
    };
    queryAll(root, ".bt-node").forEach(function (button) {
      if (!button || typeof button.addEventListener !== "function") return;
      var id = dataValue(button, "node");
      button.addEventListener("click", function (event) {
        if (event && typeof event.preventDefault === "function") event.preventDefault();
        selectReform(state, id, context);
      });
      button.addEventListener("keydown", function (event) {
        handleReformKey(event, id, state, context);
      });
    });
    return { state: state, select: function (nodeId) { return selectReform(state, nodeId, context); } };
  }

  function bindBrushEvents(root, model, options) {
    var opts = isObject(options) ? options : {};
    var inkController = bindBrushInk(root, model, opts);
    var reformController = bindReform(root, model, opts);
    var images = queryAll(root, "img");
    var warn = queryOne(root, "#bxWarn");
    images.forEach(function (image) {
      if (!image || typeof image.addEventListener !== "function") return;
      image.addEventListener("error", function () {
        if (warn) {
          setClass(warn, "on", true);
          warn.textContent = "图像资源未就绪";
        }
      });
      image.addEventListener("load", function () {
        if (warn) setClass(warn, "on", false);
      });
    });
    return { ink: inkController, reform: reformController };
  }

  function parseRenderArgs(first, second) {
    var root = null;
    var opts = {};
    var data = null;
    if (first && typeof first === "object" &&
      (first.nodeType === 1 || typeof first.querySelector === "function" && typeof first.createElement !== "function")) {
      root = first;
      opts = isObject(second) ? second : {};
    } else if (first && typeof first === "object" &&
      (first.panels || first.nodes || first.passMapping || first.selectedNode) &&
      !first.document && !first.root && !first.brush && !first.data && !first.state) {
      data = first;
      opts = isObject(second) ? second : {};
    } else if (isObject(first)) {
      opts = first;
    } else if (isObject(second)) {
      opts = second;
    }
    if (!data) data = opts.brush || opts.data || opts.HBH_BRUSH || null;
    if (opts.root) root = opts.root;
    var doc = opts.document || null;
    if (!doc && root) doc = root.ownerDocument || (typeof root.createElement === "function" ? root : null);
    if (!doc && global && global.document) doc = global.document;
    if (root && typeof root === "string" && doc && doc.querySelector) root = doc.querySelector(root);
    if (!root && doc) {
      root = (typeof doc.querySelector === "function" && doc.querySelector("#brush")) ||
        (typeof doc.getElementById === "function" && doc.getElementById("brush")) || null;
    }
    return { root: root, doc: doc, opts: opts, data: data };
  }

  function renderBrush(first, second) {
    var parsed = parseRenderArgs(first, second);
    var opts = parsed.opts;
    var model = first && first.passMapping && first.selectedNode
      ? first
      : buildBrushModel(parsed.data, opts);
    var html = renderBrushHtml(model, opts);
    if (!parsed.doc || !parsed.root) {
      return html;
    }
    ensureStyles(parsed.doc);
    var root = parsed.root;
    root.innerHTML = html;
    if (typeof root.setAttribute === "function") {
      root.setAttribute("aria-label", "第四卷 五笔七墨");
    }
    var state = opts.state || { brush: { passes: model.pass, node: model.selectedNodeId } };
    if (!isObject(state.brush)) state.brush = { passes: model.pass, node: model.selectedNodeId };
    state.brush.passes = model.pass;
    state.brush.pass = model.pass;
    state.brush.node = model.selectedNodeId;
    var events = bindBrushEvents(root, model, Object.assign({}, opts, {
      document: parsed.doc,
      root: root,
      state: state,
      brush: model.data
    }));
    return {
      root: root,
      element: root,
      html: html,
      model: model,
      state: state,
      events: events,
      selectReform: function (nodeId) {
        return selectReform(state, nodeId, {
          root: root,
          document: parsed.doc,
          brush: model.data,
          onSelect: opts.onSelect,
          onChange: opts.onChange
        });
      },
      updatePass: events.ink.updatePass,
      selectInk: events.ink.selectInk
    };
  }

  function mountBrush(container, options) {
    var opts = isObject(options) ? options : {};
    var doc = opts.document || (container && container.ownerDocument) ||
      (global && global.document) || null;
    var root = container || opts.root || null;
    if (typeof root === "string" && doc && doc.querySelector) root = doc.querySelector(root);
    if (!root && doc && typeof doc.querySelector === "function") root = doc.querySelector("#brush");
    if (!root && doc && typeof doc.createElement === "function") {
      root = doc.createElement("section");
      root.id = "brush";
      root.className = "screen";
      if (doc.body && typeof doc.body.appendChild === "function") doc.body.appendChild(root);
    }
    if (!root) return renderBrush(opts);
    return renderBrush(root, Object.assign({}, opts, {
      document: doc,
      root: root,
      data: opts.brush || opts.data || (global && global.HBH_BRUSH) || null
    }));
  }

  var api = {
    SVG_NS: SVG_NS,
    PASS_MIN: PASS_MIN,
    PASS_MAX: PASS_MAX,
    DEFAULT_PASS: DEFAULT_PASS,
    DEFAULT_NODE: DEFAULT_NODE,
    GRID_COLUMNS: GRID_COLUMNS,
    GRID_ROWS: GRID_ROWS,
    INK_ORDER: INK_ORDER,
    INK_DEFS: INK_DEFS,
    INK_LABELS: INK_LABELS,
    HOTSPOT_LABELS: HOTSPOT_LABELS,
    NODE_LABELS: NODE_LABELS,
    NODE_READS: NODE_READS,
    PASS_STROKES: PASS_STROKES,
    HOTSPOT_POSITIONS: HOTSPOT_POSITIONS,
    TONE_COMPARE: TONE_COMPARE,
    RATIO_BARS: RATIO_BARS,
    ASSETS: ASSETS,
    BRUSH_CSS: BRUSH_CSS,
    BRUSH_STYLE: BRUSH_CSS,
    normalizeBrushData: normalizeBrushData,
    resolveAssets: resolveAssets,
    validateBrush: validateBrush,
    validateBrushData: validateBrush,
    validateBrushModel: validateBrushModel,
    buildBrushModel: buildBrushModel,
    renderBrushHtml: renderBrushHtml,
    renderBrushTimeHtml: renderBrushTimeHtml,
    renderBrush: renderBrush,
    ensureStyles: ensureStyles,
    paintBrushInk: paintBrushInk,
    paintInkCanvas: paintBrushInk,
    updateInkCanvas: updateInkCanvas,
    bindBrushInk: bindBrushInk,
    selectReform: selectReform,
    handleReformKey: handleReformKey,
    bindReform: bindReform,
    mountBrush: mountBrush,
    initBrush: mountBrush,
    bindBrush: mountBrush,
    esc: esc
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (global) {
    global.HBHBrush = api;
    global.HBH = global.HBH || {};
    global.HBH.brush = api;
    if (typeof global.renderBrush === "undefined") global.renderBrush = renderBrush;
    if (typeof global.selectReform === "undefined") global.selectReform = selectReform;
    if (typeof global.initBrush === "undefined") global.initBrush = mountBrush;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
