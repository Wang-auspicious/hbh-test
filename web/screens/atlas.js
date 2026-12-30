/* Second-screen scenic atlas: eighteen wooden plaques, eight work columns and layered viewers. */
(function (global) {
  "use strict";

  function loadTrail() {
    if (typeof module !== "undefined" && module.exports && typeof require === "function") {
      try {
        return require("./atlas_trail.js");
      } catch (error) {
        /* fall through to browser globals */
      }
    }
    return global && (global.HBHAtlasTrail ||
      (global.HBH && global.HBH.atlasTrail) || global.AtlasTrail) || null;
  }

  var AtlasTrail = loadTrail();
  if (!AtlasTrail) {
    throw new Error("atlas.js requires atlas_trail.js");
  }

  var SVG_NS = "http://www.w3.org/2000/svg";
  var ATLAS_IMAGE = "../assets/landscapes/shanshui_base.png";
  var ATLAS_DIM_OPACITY = AtlasTrail.ATLAS_DIM_OPACITY;
  var ATLAS_STYLE_ID = "hbh-atlas-style";
  var YEAR_START = 1899;
  var YEAR_END = 1953;
  var YEAR_STEP = 3;
  var RESIZE_DEBOUNCE_MS = 120;
  var RIPPLE_LIFE_MS = 1200;
  var SIDE_KEY_SCROLL_PX = 76;

  var PLACE_NAMES = Object.freeze([
    "蜀游", "嘉陵江", "青城山", "泰山", "池州青玉峡", "黄山", "九华山",
    "惠山", "临安", "新安", "横槎江", "金华山", "雁山", "武夷九曲",
    "南岳", "八桂", "桂林", "漓江"
  ]);

  var CATEGORY_NAMES = Object.freeze([
    "名胜斋馆", "实景山水", "意笔山水", "花鸟画", "人物画", "书法",
    "篆刻印谱", "文献/记事/书论"
  ]);

  var CARD_SHAPES = Object.freeze([
    "wide", "square", "tall", "fan", "square", "wide", "tall", "fan"
  ]);

  var FEATURED_TITLES = Object.freeze(
    (AtlasTrail.ATLAS_STAR_TITLES || []).slice()
  );

  var ATLAS_CSS = [
    "#atlas{background:var(--paper2,#EFE7D8)}",
    ".atlas-stage{position:absolute;inset:0;display:flex}",
    ".atlas-art{position:relative;flex:0 0 min(100vh * 1.3333,100vw - 360px);width:min(100vh * 1.3333,100vw - 360px);height:100vh;overflow:hidden;background:linear-gradient(160deg,#DDE3D0,#B9C9AF 48%,#E9DFC9)}",
    ".atlas-art .baseMap{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;pointer-events:none;opacity:.94;filter:sepia(.10) saturate(.92) contrast(.96)}",
    ".atlas-art::after{content:\"\";position:absolute;right:0;top:0;bottom:0;width:110px;background:linear-gradient(90deg,transparent,rgba(239,231,216,.92));pointer-events:none;z-index:6}",
    "#atlas-svg{position:absolute;inset:0;width:100%;height:100%;z-index:8}",
    "#atlas-ink{transition:opacity .35s ease}",
    ".atlas-art.trail-hidden #atlas-ink,.atlas-art.trail-hidden .trail-note,.atlas-art.trail-hidden .atlas-replay{display:none!important}",
    ".atlas-art.trail-dim #atlas-ink{opacity:.22}",
    ".atlas-art.trail-dim .trail-note.show{opacity:.22}",
    ".atlas-head{position:absolute;left:40px;top:34px;z-index:12;max-width:600px;display:flex;gap:15px;align-items:flex-start;padding:14px 34px 20px 14px;border:0;background:radial-gradient(ellipse at 16% 48%,rgba(244,241,234,.92) 0%,rgba(244,241,234,.62) 44%,rgba(239,231,216,.22) 70%,rgba(239,231,216,0) 100%)}",
    ".atlas-head .seal{flex:0 0 42px;width:42px;height:78px;writing-mode:vertical-rl;text-orientation:upright;display:flex;align-items:center;justify-content:center;border:2px solid #9A3B25;color:#9A3B25;background:transparent;font-family:\"KaiTi\",\"STKaiti\",serif;font-size:18px;letter-spacing:.08em;line-height:1.05;border-radius:2px}",
    ".atlas-head-copy{min-width:0}",
    ".atlas-head h2{margin:0;font-size:29px;line-height:1.3;letter-spacing:.06em;color:#221B12;font-weight:800}",
    ".atlas-guide{margin:8px 0 0;font-size:11.5px;line-height:1.72;color:#3A2E22;text-align:justify}",
    ".atlas-year-tick{position:absolute;bottom:0;transform:translateX(-50%);display:flex;flex-direction:column;align-items:center;gap:1px;color:rgba(58,46,34,.42);font-family:Georgia,\"Times New Roman\",serif;font-size:9px;line-height:1;pointer-events:none}",
    ".atlas-year-tick i{display:block;width:1px;height:5px;background:rgba(58,46,34,.24)}",
    ".atlas-year-tick.major i{height:9px;background:rgba(58,46,34,.34)}",
    ".atlas-years{position:absolute;left:96px;right:126px;bottom:12px;height:26px;z-index:9;pointer-events:none}",
    ".atlas-plaque{position:absolute;z-index:16;width:28px;min-height:46px;padding:9px 0 8px;background:linear-gradient(180deg,#8b5a31 0%,#6d411f 52%,#4b2a13 100%);color:#fff0c7;border:1px solid #34200f;border-radius:2px;box-shadow:0 4px 9px rgba(30,18,10,.36),inset 0 1px 0 rgba(255,240,199,.18);writing-mode:vertical-rl;text-orientation:upright;font-family:\"KaiTi\",\"STKaiti\",serif;font-size:11px;line-height:1.05;letter-spacing:.03em;text-align:center;cursor:pointer;transform:translateX(-50%);transition:transform .2s,box-shadow .2s,filter .2s;user-select:none;display:flex;align-items:center;justify-content:center}",
    ".atlas-plaque::before,.atlas-plaque::after{content:\"\";position:absolute;left:50%;width:4px;height:4px;margin-left:-2px;border-radius:50%;background:#2a170b;box-shadow:0 0 0 1px rgba(255,240,199,.28)}",
    ".atlas-plaque::before{top:3px}.atlas-plaque::after{bottom:3px}",
    ".atlas-plaque:hover{transform:translateX(-50%) translateY(-3px) scale(1.06);z-index:40;box-shadow:0 8px 16px rgba(30,18,10,.48)}",
    ".atlas-plaque .plaque-seal{position:absolute;left:-18px;top:7px;width:13px;height:13px;background:linear-gradient(180deg,#6d411f,#4b2a13);color:#fff0c7;border:1px solid #8b5a31;border-radius:1px;font-family:\"KaiTi\",\"STKaiti\",serif;font-size:9px;line-height:12px;writing-mode:horizontal-tb;text-align:center;padding:0;box-shadow:0 2px 5px rgba(30,18,10,.28)}",
    ".atlas-plaque.bounce{animation:plaqueBounce .5s ease}",
    "@keyframes plaqueBounce{0%{transform:translateX(-50%) translateY(0)}35%{transform:translateX(-50%) translateY(-8px) scale(1.06)}100%{transform:translateX(-50%) translateY(0)}}",
    "#atlas-head-dot{filter:drop-shadow(0 0 3px rgba(21,18,14,.45))}",
    "#atlas-head-halo{transform-box:fill-box;transform-origin:center;animation:atlasHalo 1.6s ease-out infinite}",
    "@keyframes atlasHalo{0%{transform:scale(.8);opacity:.78}100%{transform:scale(2.8);opacity:0}}",
    ".atlas-ripple{position:absolute;width:10px;height:10px;margin:-5px 0 0 -5px;border:1px solid rgba(45,102,112,.55);border-radius:50%;pointer-events:none;z-index:28;animation:atlasRipple 1s ease-out forwards}",
    "@keyframes atlasRipple{from{transform:scale(1);opacity:.75}to{transform:scale(12);opacity:0}}",
    ".atlas-tools{position:absolute;left:18px;bottom:16px;z-index:32;display:flex;gap:8px;align-items:center}",
    ".atlas-toggle{display:flex;align-items:center;gap:7px;border:1px solid rgba(58,46,34,.45);background:rgba(244,241,234,.9);border-radius:999px;padding:5px 12px 5px 5px;font-size:12px;color:#221B12;cursor:pointer;box-shadow:0 4px 12px rgba(30,22,14,.18);font-family:\"Noto Serif SC\",\"Source Han Serif SC\",\"Songti SC\",\"SimSun\",serif}",
    ".atlas-toggle .badge{width:26px;height:26px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:radial-gradient(circle at 35% 30%,#3F5E6E,#23211C);color:#F4F1EA;font-family:\"KaiTi\",\"STKaiti\",serif;font-size:13px;border:1px solid #2D6670}",
    ".atlas-replay{position:absolute;right:22px;bottom:18px;z-index:32;width:auto;height:34px;padding:4px 12px 4px 5px;display:flex;flex-direction:row;align-items:center;justify-content:center;gap:7px;border:1px solid rgba(58,46,34,.38);border-radius:4px;background:linear-gradient(180deg,rgba(244,241,234,.95),rgba(230,207,170,.72));color:#221B12;cursor:pointer;box-shadow:0 4px 12px rgba(30,22,14,.16);font-family:\"KaiTi\",\"STKaiti\",serif}",
    ".atlas-replay .seal-char{width:22px;height:22px;display:flex;align-items:center;justify-content:center;background:#23211C;color:#fff0c7;font-size:13px;line-height:1;border-radius:2px}",
    ".atlas-replay .seal-text{font-size:12px;letter-spacing:.08em;color:#3A2E22}",
    ".atlas-side{flex:1 1 360px;min-width:360px;height:100vh;overflow:auto;overscroll-behavior:contain;scroll-behavior:smooth;padding:20px 18px 46px;background:linear-gradient(180deg,#EFE7D8,#E6CFAA);position:relative;z-index:8}",
    ".atlas-side-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;margin-bottom:10px;padding-bottom:10px;border-bottom:1px solid rgba(58,46,34,.18)}",
    ".atlas-side-head h3{margin:0;font-size:20px;letter-spacing:.12em;color:#221B12}",
    ".atlas-stats{display:flex;flex-direction:column;gap:2px;font-size:11px;color:#5A4F40;text-align:right;min-width:172px}",
    ".atlas-stats div{display:flex;justify-content:flex-end;align-items:baseline;gap:5px;border:0;padding:0}",
    ".atlas-stats b{font-family:Georgia,\"Times New Roman\",serif;font-size:15px;color:#9A3B25;margin-left:3px}",
    ".atlas-cat{margin:0 0 6px}",
    ".cat-sep{display:flex;align-items:center;gap:10px;margin:14px 0 7px}",
    ".cat-sep::before,.cat-sep::after{content:\"\";flex:1;height:1px;background:linear-gradient(90deg,transparent,rgba(58,46,34,.35))}",
    ".cat-sep::after{background:linear-gradient(90deg,rgba(58,46,34,.35),transparent)}",
    ".cat-pill{display:inline-flex;align-items:center;gap:6px;border:1px solid rgba(58,46,34,.42);border-radius:999px;padding:3px 12px;background:linear-gradient(180deg,rgba(244,241,234,.86),rgba(230,207,170,.62));font-family:\"Noto Serif SC\",\"Source Han Serif SC\",\"Songti SC\",\"SimSun\",serif;font-size:12px;color:#221B12;cursor:pointer;letter-spacing:.06em;transition:background .2s,box-shadow .2s}",
    ".cat-pill:hover{box-shadow:0 0 0 2px rgba(154,59,37,.16);background:rgba(244,241,234,.96)}",
    ".cat-pill b{font-family:Georgia,\"Times New Roman\",serif;color:#9A3B25;font-size:12px}",
    ".atlas-grid{display:grid;grid-template-columns:repeat(12,1fr);grid-auto-flow:dense;grid-auto-rows:34px;gap:5px;align-items:stretch}",
    ".aw-card{position:relative;overflow:hidden;border:1px solid rgba(90,79,64,.18);background:rgba(244,241,234,.6);cursor:pointer;min-width:0;display:flex;flex-direction:column;justify-content:flex-end;grid-column:span 3;grid-row:span 2;transition:transform .18s,box-shadow .18s}",
    ".aw-card:hover{transform:translateY(-1px);box-shadow:0 5px 14px rgba(30,22,14,.22);z-index:2}",
    ".aw-card img{width:100%;height:100%;object-fit:cover;display:block;position:absolute;inset:0}",
    ".aw-card .aw-star{position:absolute;right:4px;top:3px;z-index:3;color:#A92B22;background:rgba(244,241,234,.88);border-radius:50%;width:15px;height:15px;display:none;align-items:center;justify-content:center;font-size:11px;line-height:1;box-shadow:0 0 0 1px rgba(169,43,34,.3)}",
    ".aw-card.featured .aw-star{display:flex}",
    ".aw-card.featured{grid-column:span 6;grid-row:span 3;border:1px solid rgba(169,43,34,.58);box-shadow:0 0 0 2px rgba(169,43,34,.12),0 0 14px rgba(169,43,34,.22)}",
    ".aw-card.wide{grid-column:span 6;grid-row:span 3}",
    ".aw-card.square{grid-column:span 3;grid-row:span 3}",
    ".aw-card.tall{grid-column:span 3;grid-row:span 4}",
    ".aw-card.fan{grid-column:span 3;grid-row:span 3}",
    ".aw-card.fan img{border-radius:50%;clip-path:circle(50%);inset:4px;width:calc(100% - 8px);height:calc(100% - 8px)}",
    ".atlas-overlay{position:absolute;inset:0;z-index:70;background:rgba(30,22,14,.42);display:none;align-items:center;justify-content:center;padding:26px}",
    ".atlas-overlay.open{display:flex}",
    "#atlas-viewer{z-index:80}",
    ".atlas-paper-panel,.atlas-paper-card{position:relative;width:min(640px,90%);max-height:86%;overflow:auto;background:linear-gradient(150deg,#F4F1EA,#EFE7D8 58%,#E9DFC9);border:1px solid rgba(58,46,34,.38);box-shadow:0 22px 54px rgba(0,0,0,.34);padding:14px;box-sizing:border-box}",
    ".atlas-paper-panel::before,.atlas-paper-card::before{content:\"\";position:absolute;inset:6px;border:1px solid rgba(154,59,37,.38);pointer-events:none}",
    ".atlas-panel-inner{position:relative;padding:12px 14px;z-index:1}",
    ".atlas-panel-inner h3{margin:2px 0 4px;font-size:22px;letter-spacing:.06em;color:#221B12}",
    ".panel-kicker{font-size:11px;letter-spacing:.2em;color:#A92B22;font-weight:700}",
    ".panel-meta{margin:0 0 8px;font-size:11.5px;color:#5A4F40}",
    ".panel-desc{margin:0 0 8px;font-size:12px;line-height:1.72;color:#3A2E22;text-align:justify}",
    ".panel-src{margin:0 0 8px;font-size:10.5px;color:#8A7757}",
    ".panel-actions{display:flex;justify-content:center;gap:8px;margin-top:12px}",
    ".atlas-close-btn,.atlas-pager button{border:1px solid rgba(58,46,34,.4);background:rgba(244,241,234,.88);color:#221B12;border-radius:2px;padding:5px 12px;font-size:12px;cursor:pointer;font-family:\"Noto Serif SC\",\"Source Han Serif SC\",\"Songti SC\",\"SimSun\",serif}",
    ".aw-list{list-style:none;margin:10px 0 0;padding:0}",
    ".aw-list li{display:flex;gap:10px;align-items:center;padding:8px 6px;border-bottom:1px solid rgba(90,79,64,.18);cursor:pointer;font-size:12px;line-height:1.5}",
    ".aw-list li.star{border-left:3px solid #A92B22;padding-left:9px}",
    ".aw-list li:hover{background:rgba(244,241,234,.5)}",
    ".aw-list .li-thumb{flex:0 0 46px;width:46px;height:46px;object-fit:cover;border:1px solid rgba(58,46,34,.22);background:#E9DFC9;display:flex;align-items:center;justify-content:center;font-size:10px;color:#8A7757}",
    ".aw-list .li-meta{flex:1;min-width:0}",
    ".aw-list .li-meta b{display:block;font-size:12px;color:#221B12;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}",
    ".aw-list .li-meta span{display:block;font-size:10.5px;color:#5A4F40}",
    ".aw-list .li-meta em{display:block;font-style:normal;font-size:10.5px;color:#5A4F40;line-height:1.5;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}",
    ".aw-empty{font-size:12px;color:#5A4F40;padding:12px 0}",
    ".atlas-detail-img{display:block;width:100%;max-height:58vh;object-fit:contain;margin:8px auto 0;background:#EFE7D8;border:1px solid rgba(58,46,34,.18);cursor:zoom-in;box-sizing:border-box}",
    ".atlas-detail-img.noimg-detail{height:180px;display:flex;align-items:center;justify-content:center;cursor:default;font-family:\"KaiTi\",\"STKaiti\",serif;font-size:20px;color:#3A2E22}",
    ".atlas-pager{display:flex;align-items:center;justify-content:center;gap:10px;padding-top:8px;font-size:11px;color:#5A4F40}",
    ".detail-note{font-size:12px}",
    ".viewer-frame{position:relative;display:flex;flex-direction:column;align-items:center;max-width:90%;max-height:92%}",
    ".viewer-frame .rod{width:min(640px,82vw);height:18px;background:linear-gradient(180deg,#8b5a31,#6d411f 50%,#4b2a13);border-radius:8px;box-shadow:0 3px 8px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,240,199,.25);position:relative}",
    ".viewer-frame .rod::before,.viewer-frame .rod::after{content:\"\";position:absolute;top:-3px;width:8px;height:24px;border-radius:4px;background:linear-gradient(180deg,#4b2a13,#2a170b)}",
    ".viewer-frame .rod::before{left:-5px}.viewer-frame .rod::after{right:-5px}",
    "#atlas-viewer-img{display:block;max-width:min(640px,82vw);max-height:calc(84vh - 44px);object-fit:contain;background:#F4F1EA;padding:12px;box-shadow:0 10px 28px rgba(0,0,0,.3);box-sizing:border-box}",
    ".viewer-close{position:absolute;right:-14px;top:-14px;z-index:3;width:30px;height:30px;border-radius:50%;border:1px solid rgba(244,241,234,.62);background:#23211C;color:#fff0c7;font-size:16px;cursor:pointer;line-height:1}",
    ".viewer-caption{margin-top:8px;padding:5px 14px;font-size:12px;letter-spacing:.06em;color:#221B12;background:rgba(244,241,234,.92);border:1px solid rgba(58,46,34,.28);border-radius:2px}",
    ".trail-note{position:absolute;z-index:34;padding:3px 8px;background:rgba(244,241,234,.92);border:1px solid rgba(58,46,34,.36);color:#15120E;font-size:11px;line-height:1.4;font-weight:800;box-shadow:0 3px 9px rgba(30,22,14,.2);opacity:0;transition:opacity .35s ease;white-space:nowrap;pointer-events:none}",
    ".trail-note.flip{transform:translateX(-100%)}",
    ".trail-note.show{opacity:1}",
    "@media(max-width:1100px){.atlas-head{left:24px;top:24px}.atlas-head h2{font-size:24px}}",
    "@media(max-width:900px){.atlas-grid{grid-template-columns:repeat(8,1fr)}.atlas-stage{flex-direction:column;overflow:auto}.atlas-art{flex:0 0 auto;width:100vw;height:75vw}.atlas-side{height:auto;min-height:50vh;flex:0 0 auto;min-width:0;width:100%}.atlas-head{left:16px;top:16px;max-width:calc(100% - 32px)}.atlas-head h2{font-size:22px}}"
  ].join("\n");

  function assertionError(message, actual, expected) {
    if (typeof require === "function") {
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
    return failure;
  }

  function invariant(condition, message, actual, expected) {
    if (!condition) throw assertionError(message, actual, expected);
  }

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function finiteNumber(value, fallback) {
    var number = Number(value);
    return Number.isFinite(number) ? number : fallback;
  }

  function compareText(left, right) {
    var a = String(left == null ? "" : left);
    var b = String(right == null ? "" : right);
    return a < b ? -1 : a > b ? 1 : 0;
  }

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function normalizeAtlasSource(source) {
    if (!source) return null;
    if (source.outputs && typeof source.outputs === "object") return source;
    if (source.atlas) return normalizeAtlasSource(source.atlas);
    if (source.HBH_ATLAS) return normalizeAtlasSource(source.HBH_ATLAS);
    if (source.data) return normalizeAtlasSource(source.data);
    return source;
  }

  function outputParts(atlas) {
    var source = normalizeAtlasSource(atlas);
    invariant(isObject(source) && isObject(source.outputs),
      "atlas data must contain outputs");
    var outputs = source.outputs;
    invariant(Array.isArray(outputs.places), "atlas places missing");
    invariant(Array.isArray(outputs.categories), "atlas categories missing");
    invariant(Array.isArray(outputs.works), "atlas works missing");
    return { source: source, outputs: outputs };
  }

  function atlasCoordForPlace(place) {
    return AtlasTrail.atlasCoordFor(place);
  }

  function isFeaturedWork(work) {
    if (!isObject(work)) return false;
    if (work.featured) return true;
    return FEATURED_TITLES.indexOf(String(work.title || "")) !== -1;
  }

  function normalizeAssetPath(path) {
    var text = String(path == null ? "" : path).trim();
    if (!text) return "";
    if (/^(https?:|data:|blob:|\/|\.\.\/)/.test(text)) return text;
    if (text.indexOf("./") === 0) return "../" + text.slice(2);
    return "../" + text;
  }

  function buildAssetIndex(manifest) {
    var index = {
      manifest: isObject(manifest) ? manifest : {},
      byId: Object.create(null),
      byObject: Object.create(null),
      galleries: Object.create(null)
    };
    ["maps", "landscapes", "portraits", "thumbnails", "artworks", "avatar"].forEach(function (zone) {
      index.byObject[zone] = Object.create(null);
      index.galleries[zone] = Object.create(null);
    });
    if (!isObject(manifest)) return index;
    ["thumbnails", "artworks"].forEach(function (zone) {
      var rows = Array.isArray(manifest[zone]) ? manifest[zone] : [];
      rows.forEach(function (row) {
        if (!isObject(row)) return;
        if (row.status && row.status !== "ok") return;
        var path = normalizeAssetPath(row.path);
        if (!path) return;
        var entry = {
          assetId: row.asset_id || "",
          kind: row.kind || zone,
          objectId: row.object_id || "",
          path: path,
          width: finiteNumber(row.width, 0),
          height: finiteNumber(row.height, 0)
        };
        if (entry.assetId) index.byId[entry.assetId] = entry;
        if (entry.objectId) {
          var bucket = index.byObject[zone][entry.objectId];
          if (!bucket) bucket = index.byObject[zone][entry.objectId] = [];
          if (!bucket.some(function (item) { return item.path === entry.path; })) bucket.push(entry);
          var gallery = index.galleries[zone][entry.objectId];
          if (!gallery) gallery = index.galleries[zone][entry.objectId] = [];
          if (gallery.indexOf(entry.path) === -1) gallery.push(entry.path);
        }
      });
    });
    return index;
  }

  function uniquePush(list, value) {
    if (value && list.indexOf(value) === -1) list.push(value);
  }

  function resolveWorkImages(work, assetIndex) {
    var out = [];
    if (!isObject(work) || !assetIndex) return out;
    if (Array.isArray(work.asset_ids)) {
      work.asset_ids.forEach(function (assetId) {
        var entry = assetIndex.byId[assetId];
        if (entry) uniquePush(out, entry.path);
      });
    }
    var id = String(work.artwork_id || "");
    var large = id && assetIndex.galleries.artworks ? assetIndex.galleries.artworks[id] : null;
    if (Array.isArray(large)) large.forEach(function (path) { uniquePush(out, path); });
    if (!out.length) {
      var thumbs = id && assetIndex.galleries.thumbnails ? assetIndex.galleries.thumbnails[id] : null;
      if (Array.isArray(thumbs)) thumbs.forEach(function (path) { uniquePush(out, path); });
    }
    return out;
  }

  function resolveWorkThumb(work, assetIndex) {
    if (!isObject(work) || !assetIndex) return "";
    var id = String(work.artwork_id || "");
    var thumbs = id && assetIndex.galleries.thumbnails ? assetIndex.galleries.thumbnails[id] : null;
    if (Array.isArray(thumbs) && thumbs.length) return thumbs[0];
    var large = id && assetIndex.galleries.artworks ? assetIndex.galleries.artworks[id] : null;
    if (Array.isArray(large) && large.length) return large[0];
    if (Array.isArray(work.asset_ids)) {
      for (var i = 0; i < work.asset_ids.length; i += 1) {
        var entry = assetIndex.byId[work.asset_ids[i]];
        if (entry) return entry.path;
      }
    }
    return "";
  }

  function decorateWork(work, assetIndex) {
    var copy = Object.assign({}, work);
    copy.place_ids = Array.isArray(work.place_ids) ? Array.from(work.place_ids) : [];
    copy.event_ids = Array.isArray(work.event_ids) ? Array.from(work.event_ids) : [];
    copy.asset_ids = Array.isArray(work.asset_ids) ? Array.from(work.asset_ids) : [];
    copy.featured = isFeaturedWork(work);
    copy.thumb = resolveWorkThumb(work, assetIndex);
    copy.images = resolveWorkImages(work, assetIndex);
    return copy;
  }

  function validateAtlas(atlas, options) {
    var opts = isObject(options) ? options : {};
    var parts = outputParts(atlas);
    var source = parts.source;
    var outputs = parts.outputs;
    var places = Array.from(outputs.places);
    var categories = Array.from(outputs.categories);
    var works = Array.from(outputs.works);

    invariant(places.length === 18, "atlas must contain exactly 18 scenic places", places.length, 18);
    var placeNames = Object.create(null);
    var placeIds = Object.create(null);
    var previousYear = -Infinity;
    places.forEach(function (place, index) {
      invariant(isObject(place), "place must be an object at index " + index);
      invariant(typeof place.name === "string" && place.name.length > 0,
        "place name missing at index " + index);
      invariant(!placeNames[place.name], "duplicate place name: " + place.name, place.name);
      placeNames[place.name] = true;
      invariant(PLACE_NAMES.indexOf(place.name) !== -1, "unknown scenic place: " + place.name, place.name);
      var placeId = String(place.place_id || "");
      invariant(placeId.length > 0, "place id missing: " + place.name);
      invariant(!placeIds[placeId], "duplicate place id: " + placeId, placeId);
      placeIds[placeId] = true;
      invariant(place.sequence === index + 1, "place sequence must be contiguous: " + place.name,
        place.sequence, index + 1);
      var coord = atlasCoordForPlace(place);
      invariant(coord && coord.length >= 3 && coord.every(Number.isFinite),
        "place coordinate missing: " + place.name);
      invariant(isObject(place.firstVisit), "place first visit missing: " + place.name);
      var year = finiteNumber(place.firstVisit.year, NaN);
      invariant(Number.isFinite(year), "place first visit year missing: " + place.name);
      invariant(year >= previousYear, "places must be sorted by first visit year: " + place.name,
        year, previousYear);
      previousYear = year;
    });
    PLACE_NAMES.forEach(function (name) {
      invariant(placeNames[name], "missing scenic place: " + name, name);
    });

    invariant(categories.length === CATEGORY_NAMES.length,
      "atlas must contain exactly 8 categories", categories.length, CATEGORY_NAMES.length);
    categories.forEach(function (category, index) {
      invariant(isObject(category), "category must be an object at index " + index);
      invariant(category.name === CATEGORY_NAMES[index],
        "category order or name mismatch at index " + index, category.name, CATEGORY_NAMES[index]);
    });

    var workById = Object.create(null);
    works.forEach(function (work, index) {
      invariant(isObject(work), "work must be an object at index " + index);
      var id = String(work.artwork_id || "");
      invariant(id.length > 0, "work artwork_id missing at index " + index);
      invariant(!workById[id], "duplicate artwork_id in catalog: " + id, id);
      workById[id] = work;
    });

    var seenCategoryWork = Object.create(null);
    var computedByCategory = Object.create(null);
    categories.forEach(function (category) {
      var ids = category.works;
      invariant(Array.isArray(ids) && ids.length > 0, "category must not be empty: " + category.name);
      computedByCategory[category.name] = ids.length;
      var inside = Object.create(null);
      ids.forEach(function (workId) {
        invariant(workById[workId] !== undefined, "category references unknown work: " + workId, workId);
        invariant(!inside[workId], "duplicate work inside category: " + category.name + " / " + workId,
          workId);
        inside[workId] = true;
        invariant(!seenCategoryWork[workId], "cross-category duplicate work: " + workId, workId);
        seenCategoryWork[workId] = category.name;
        invariant(workById[workId].category === category.name,
          "work category mismatch: " + workId, workById[workId].category, category.name);
      });
    });

    var catalogIds = Object.keys(workById);
    invariant(catalogIds.length === Object.keys(seenCategoryWork).length,
      "side list work count must equal catalog apply", Object.keys(seenCategoryWork).length, catalogIds.length);
    catalogIds.forEach(function (workId) {
      invariant(seenCategoryWork[workId], "catalog work missing from side categories: " + workId, workId);
    });
    if (opts.expectedWorks != null) {
      invariant(catalogIds.length === Number(opts.expectedWorks),
        "atlas unique artwork count mismatch", catalogIds.length, Number(opts.expectedWorks));
    }
    if (opts.expectedPlaces != null) {
      invariant(places.length === Number(opts.expectedPlaces),
        "atlas place count mismatch", places.length, Number(opts.expectedPlaces));
    }

    if (isObject(source.counts)) {
      var counts = source.counts;
      if (counts.places != null) {
        invariant(counts.places === places.length, "atlas counts places mismatch",
          counts.places, places.length);
      }
      if (counts.categories != null) {
        invariant(counts.categories === categories.length, "atlas counts categories mismatch",
          counts.categories, categories.length);
      }
      if (counts.works != null) {
        invariant(counts.works === catalogIds.length, "atlas counts works mismatch",
          counts.works, catalogIds.length);
      }
      if (isObject(counts.byCategory)) {
        var countKeys = Object.keys(counts.byCategory);
        invariant(countKeys.length === CATEGORY_NAMES.length,
          "atlas byCategory key count mismatch", countKeys.length, CATEGORY_NAMES.length);
        CATEGORY_NAMES.forEach(function (name) {
          invariant(counts.byCategory[name] === computedByCategory[name],
            "atlas byCategory count mismatch: " + name,
            counts.byCategory[name], computedByCategory[name]);
        });
      }
    }
    return true;
  }

  function buildYearTicks() {
    var ticks = [];
    for (var year = YEAR_START; year <= YEAR_END; year += YEAR_STEP) {
      var major = ((year - YEAR_START) % 9 === 0) || year === YEAR_END;
      ticks.push({
        year: year,
        major: major,
        left: (year - YEAR_START) / (YEAR_END - YEAR_START) * 100
      });
    }
    return ticks;
  }

  function buildAtlasModel(atlas, options) {
    var opts = isObject(options) ? options : {};
    if (opts.validate === false) {
      outputParts(atlas);
    } else {
      validateAtlas(atlas, opts);
    }
    var parts = outputParts(atlas);
    var source = parts.source;
    var outputs = parts.outputs;
    var assetIndex = buildAssetIndex(opts.assets || opts.manifest || null);

    var places = Array.from(outputs.places).map(function (place) {
      return {
        raw: place,
        placeId: place.place_id,
        name: place.name,
        aliases: Array.isArray(place.aliases) ? Array.from(place.aliases) : [],
        sequence: place.sequence,
        firstVisit: place.firstVisit,
        year: finiteNumber(place.firstVisit && place.firstVisit.year, 0),
        coord: atlasCoordForPlace(place)
      };
    }).sort(function (a, b) {
      if (a.year !== b.year) return a.year - b.year;
      if (a.sequence !== b.sequence) return a.sequence - b.sequence;
      return compareText(a.name, b.name);
    });

    var decoratedById = Object.create(null);
    var works = Array.from(outputs.works).map(function (work) {
      var decorated = decorateWork(work, assetIndex);
      decoratedById[decorated.artwork_id] = decorated;
      return decorated;
    });

    var categories = Array.from(outputs.categories).map(function (category) {
      var list = Array.from(category.works).map(function (workId) {
        return decoratedById[workId];
      }).filter(Boolean).map(function (work) {
        return Object.assign({}, work);
      }).sort(function (a, b) {
        var ya = finiteNumber(a.year, 0);
        var yb = finiteNumber(b.year, 0);
        if (ya !== yb) return ya - yb;
        return compareText(a.title, b.title);
      });
      return {
        name: category.name,
        works: list,
        count: list.length
      };
    });

    var uniqueIds = Object.create(null);
    var withImage = 0;
    var scenicCount = 0;
    works.forEach(function (work) {
      uniqueIds[work.artwork_id] = true;
      if (work.thumb || (work.images && work.images.length)) withImage += 1;
      if (work.category === "实景山水") scenicCount += 1;
    });
    var uniqueWorkCount = Object.keys(uniqueIds).length;
    var years = works.map(function (work) { return finiteNumber(work.year, NaN); })
      .filter(function (year) { return Number.isFinite(year); });
    var minYear = years.length ? Math.min.apply(null, years) : 1884;
    var maxYear = years.length ? Math.max.apply(null, years) : 1954;
    var qingcheng = places.filter(function (place) {
      return place.name === "青城山" || place.name.indexOf("青城") !== -1;
    })[0];
    var watershed = qingcheng && qingcheng.firstVisit ? qingcheng.firstVisit.year : 1933;
    var studyCount = works.filter(function (work) {
      return work.category === "名胜斋馆";
    }).length;
    var guide = "收录 " + minYear + "–" + maxYear + " 年作品，共 " + uniqueWorkCount +
      " 件，其中实景山水 " + scenicCount + " 件；" + watershed +
      " 年入川，青城坐雨，为由白转黑分水岭；名胜斋馆题画 " + studyCount +
      " 件，多为友人而作。红星 ★ 为重要作品。";

    return {
      source: source,
      outputs: outputs,
      places: places,
      categories: categories,
      works: works,
      workById: decoratedById,
      assetIndex: assetIndex,
      stats: {
        places: places.length,
        scenic: scenicCount,
        works: uniqueWorkCount,
        images: withImage
      },
      guide: guide,
      yearTicks: buildYearTicks(),
      featuredCount: works.filter(function (work) { return work.featured; }).length
    };
  }

  function ensureStyles(doc) {
    if (!doc) return;
    var existing = typeof doc.getElementById === "function" ? doc.getElementById(ATLAS_STYLE_ID) : null;
    if (existing) return;
    if (!doc.head || typeof doc.createElement !== "function") return;
    var style = doc.createElement("style");
    style.id = ATLAS_STYLE_ID;
    style.textContent = ATLAS_CSS;
    doc.head.appendChild(style);
  }

  function clearElement(element) {
    if (!element) return;
    if (typeof element.replaceChildren === "function") {
      element.replaceChildren();
      return;
    }
    if (Array.isArray(element.children)) {
      Array.prototype.slice.call(element.children).forEach(function (child) {
        if (typeof element.removeChild === "function") element.removeChild(child);
      });
      element.children.length = 0;
      return;
    }
    if (typeof element.removeChild === "function") {
      while (element.firstChild) element.removeChild(element.firstChild);
    } else if ("innerHTML" in element) {
      element.innerHTML = "";
    }
  }

  function createElement(doc, tag, id, className) {
    var element = doc.createElement(tag);
    if (id) {
      element.id = id;
      if (typeof element.setAttribute === "function") element.setAttribute("id", id);
    }
    if (className) setClassName(element, className);
    return element;
  }

  function createSvg(doc, tag, attrs) {
    var element = typeof doc.createElementNS === "function"
      ? doc.createElementNS(SVG_NS, tag) : doc.createElement(tag);
    if (attrs && typeof element.setAttribute === "function") {
      Object.keys(attrs).forEach(function (key) {
        if (attrs[key] != null) element.setAttribute(key, String(attrs[key]));
      });
    }
    return element;
  }

  function setClassName(element, className) {
    if (!element) return;
    var text = String(className == null ? "" : className);
    if (typeof element.setAttribute === "function") element.setAttribute("class", text);
    if (typeof element.className === "string") element.className = text;
    if (element.classList && typeof element.classList.add === "function") {
      text.split(/\s+/).filter(Boolean).forEach(function (name) {
        element.classList.add(name);
      });
    }
  }

  function hasClass(element, name) {
    if (!element) return false;
    if (element.classList && typeof element.classList.contains === "function") {
      return element.classList.contains(name);
    }
    return (" " + String(element.className || "") + " ").indexOf(" " + name + " ") !== -1;
  }

  function toggleClass(element, name, force) {
    if (!element) return false;
    if (element.classList && typeof element.classList.toggle === "function") {
      return element.classList.toggle(name, force);
    }
    var names = String(element.className || "").split(/\s+/).filter(Boolean);
    var has = names.indexOf(name) !== -1;
    var next = force === undefined ? !has : Boolean(force);
    if (next && !has) names.push(name);
    if (!next && has) names = names.filter(function (item) { return item !== name; });
    setClassName(element, names.join(" "));
    return next;
  }

  function addClass(element, name) {
    return toggleClass(element, name, true);
  }

  function removeClass(element, name) {
    return toggleClass(element, name, false);
  }

  function setAttr(element, name, value) {
    if (!element || value == null) return;
    if (typeof element.setAttribute === "function") element.setAttribute(name, String(value));
    else if (name === "id") element.id = String(value);
    else if (name === "class" && typeof element.className === "string") element.className = String(value);
    if (name.indexOf("data-") === 0 && element.dataset) {
      var key = name.slice(5).replace(/-([a-z])/g, function (_, ch) { return ch.toUpperCase(); });
      element.dataset[key] = String(value);
    }
  }

  function setText(element, text) {
    if (element) element.textContent = String(text == null ? "" : text);
  }

  function on(element, type, handler, options) {
    if (!element || typeof element.addEventListener !== "function") return;
    element.addEventListener(type, handler, options);
  }

  function appendChild(parent, child) {
    if (!parent || !child) return child;
    if (typeof parent.appendChild === "function") parent.appendChild(child);
    return child;
  }

  function findById(root, id) {
    if (!root) return null;
    if (root.id === id) return root;
    if (Array.isArray(root.children)) {
      for (var i = 0; i < root.children.length; i += 1) {
        var found = findById(root.children[i], id);
        if (found) return found;
      }
    }
    return null;
  }

  function getById(doc, root, id) {
    if (doc && typeof doc.getElementById === "function") {
      var found = doc.getElementById(id);
      if (found) return found;
    }
    return findById(root, id);
  }

  function ensureElement(doc, root, parent, tag, id, className) {
    var existing = getById(doc, root, id);
    if (existing) return existing;
    var element = createElement(doc, tag, id, className);
    appendChild(parent || root, element);
    return element;
  }

  function ensureChild(doc, root, parent, tag, id, className) {
    var existing = getById(doc, root, id);
    if (existing) return existing;
    var element = createElement(doc, tag, id, className);
    appendChild(parent, element);
    return element;
  }

  function ensureSvgChild(doc, parent, tag, id, attrs) {
    if (id) {
      var existing = findById(parent, id);
      if (existing) return existing;
    }
    var element = createSvg(doc, tag, attrs || {});
    if (id) element.id = id;
    if (id && typeof element.setAttribute === "function") element.setAttribute("id", id);
    appendChild(parent, element);
    return element;
  }

  function ensureShell(doc, root) {
    if (!root && doc) root = doc.getElementById("atlas") || (doc.body || null);
    if (!root || !doc) return null;
    if (!root.id) root.id = "atlas";
    if (root.classList && typeof root.classList.add === "function") root.classList.add("screen");
    ensureStyles(doc);

    var stage = ensureElement(doc, root, root, "div", "atlas-stage", "atlas-stage");
    var art = ensureElement(doc, root, stage, "div", "atlas-art", "atlas-art");

    var baseMap = ensureElement(doc, art, art, "img", "atlas-base", "baseMap");
    setAttr(baseMap, "src", ATLAS_IMAGE);
    setAttr(baseMap, "alt", "实景山水底图");

    var svg = getById(doc, root, "atlas-svg");
    if (!svg) {
      svg = createSvg(doc, "svg", {
        id: "atlas-svg",
        viewBox: "0 0 1200 900",
        preserveAspectRatio: "none"
      });
      appendChild(art, svg);
    }
    var defs = ensureSvgChild(doc, svg, "defs", "atlas-defs", {});
    if (!findById(defs, "trailG")) {
      var gradient = ensureSvgChild(doc, defs, "linearGradient", "trailG", {
        x1: "0", y1: "0", x2: "1", y2: "0"
      });
      [
        { offset: "0", "stop-color": "#8a7f6c" },
        { offset: ".35", "stop-color": "#564a3a" },
        { offset: ".7", "stop-color": "#2a2016" },
        { offset: "1", "stop-color": "#100b07" }
      ].forEach(function (attrs) {
        ensureSvgChild(doc, gradient, "stop", "", attrs);
      });
    }
    if (!findById(defs, "inkBleed")) {
      var filter = ensureSvgChild(doc, defs, "filter", "inkBleed", {
        x: "-8%", y: "-8%", width: "116%", height: "116%"
      });
      ensureSvgChild(doc, filter, "feTurbulence", "", {
        type: "fractalNoise", baseFrequency: "0.035", numOctaves: "2",
        seed: "7", result: "inkNoise"
      });
      ensureSvgChild(doc, filter, "feDisplacementMap", "", {
        in: "SourceGraphic", in2: "inkNoise", scale: "4",
        xChannelSelector: "R", yChannelSelector: "G"
      });
    }
    var lines = ensureSvgChild(doc, svg, "g", "atlas-lines", {});
    var ink = getById(doc, root, "atlas-ink");
    if (!ink) {
      ink = createSvg(doc, "g", { id: "atlas-ink" });
      appendChild(svg, ink);
    }
    var dots = ensureSvgChild(doc, ink, "g", "atlas-dots", {});
    var trailPath = ensureSvgChild(doc, ink, "path", "atlas-trail", {
      fill: "none", stroke: "url(#trailG)", "stroke-width": "2.4",
      filter: "url(#inkBleed)", "stroke-linecap": "round"
    });
    var leadPath = ensureSvgChild(doc, ink, "path", "atlas-lead", {
      fill: "none", stroke: "#100b07", "stroke-width": "4.4",
      filter: "url(#inkBleed)", "stroke-linecap": "round", opacity: ".92"
    });
    var headHalo = ensureSvgChild(doc, ink, "circle", "atlas-head-halo", {
      r: "8", fill: "none", stroke: "#2D6670", "stroke-width": "1.2", opacity: "0"
    });
    var headDot = ensureSvgChild(doc, ink, "circle", "atlas-head-dot", {
      r: "5.5", fill: "#15120E", opacity: "0"
    });

    var head = ensureElement(doc, art, art, "div", "atlas-head", "atlas-head");
    var seal = head.children && head.children[0];
    if (!seal || !hasClass(seal, "seal")) {
      seal = createElement(doc, "div", "", "seal");
      setAttr(seal, "aria-label", "朱砂竖印 浑厚华滋");
      setText(seal, "浑厚华滋");
      appendChild(head, seal);
    }
    var copy = ensureChild(doc, head, head, "div", "atlas-head-copy", "atlas-head-copy");
    var heading = ensureChild(doc, copy, copy, "h2", "atlas-title", "");
    setText(heading, "何处山水中，见出一个黄宾虹");
    var guide = ensureChild(doc, copy, copy, "p", "atlas-guide", "atlas-guide");

    var years = ensureElement(doc, art, art, "div", "atlas-years", "atlas-years");
    var tools = ensureElement(doc, art, null, "div", "atlas-tools", "atlas-tools");
    if (!tools && getById(doc, root, "atlas-tools")) tools = getById(doc, root, "atlas-tools");
    var toggle = ensureElement(doc, art, tools, "button", "atlas-toggle", "atlas-toggle");
    setAttr(toggle, "type", "button");
    if (!toggle.children || !toggle.children.length) {
      var badge = createElement(doc, "span", "", "badge");
      setText(badge, "踪");
      var toggleText = createElement(doc, "span", "atlas-toggle-text", "toggle-text");
      setText(toggleText, "隐去游踪");
      appendChild(toggle, badge);
      appendChild(toggle, toggleText);
    }
    var toggleLabel = getById(doc, root, "atlas-toggle-text");
    if (!toggleLabel) {
      toggleLabel = createElement(doc, "span", "atlas-toggle-text", "toggle-text");
      setText(toggleLabel, "隐去游踪");
      appendChild(toggle, toggleLabel);
    }
    var replay = ensureElement(doc, art, null, "button", "atlas-replay", "atlas-replay");
    if (!replay && getById(doc, root, "atlas-replay")) replay = getById(doc, root, "atlas-replay");
    setAttr(replay, "type", "button");
    if (!replay.children || !replay.children.length) {
      var sealChar = createElement(doc, "span", "", "seal-char");
      setText(sealChar, "游");
      var sealText = createElement(doc, "span", "", "seal-text");
      setText(sealText, "重游");
      appendChild(replay, sealChar);
      appendChild(replay, sealText);
    }

    var modal = ensureElement(doc, art, art, "div", "atlas-modal", "atlas-overlay");
    var modalBody = ensureChild(doc, modal, modal, "div", "atlas-modal-body", "atlas-paper-panel");
    var detail = ensureElement(doc, art, art, "div", "atlas-detail", "atlas-overlay");
    var detailBody = ensureChild(doc, detail, detail, "div", "atlas-detail-body", "atlas-paper-card");
    var viewer = ensureElement(doc, art, art, "div", "atlas-viewer", "atlas-overlay");
    var viewerFrame = getById(doc, root, "atlas-viewer-frame");
    if (!viewerFrame) {
      viewerFrame = createElement(doc, "div", "atlas-viewer-frame", "viewer-frame");
      appendChild(viewer, viewerFrame);
    }
    var viewerClose = ensureChild(doc, viewerFrame, viewerFrame, "button", "atlas-viewer-close", "viewer-close");
    setAttr(viewerClose, "type", "button");
    setText(viewerClose, "×");
    var rods = viewerFrame.children ? Array.prototype.slice.call(viewerFrame.children).filter(function (child) {
      return hasClass(child, "rod");
    }) : [];
    if (rods.length < 2) {
      var topRod = createElement(doc, "div", "atlas-rod-top", "rod");
      var bottomRod = createElement(doc, "div", "atlas-rod-bottom", "rod");
      var viewerImg = getById(doc, root, "atlas-viewer-img");
      if (!viewerImg) {
        viewerImg = createElement(doc, "img", "atlas-viewer-img", "");
        appendChild(viewerFrame, topRod);
        appendChild(viewerFrame, viewerImg);
        appendChild(viewerFrame, bottomRod);
      } else {
        if (topRod.parentNode == null) {
          if (typeof viewerFrame.insertBefore === "function") viewerFrame.insertBefore(topRod, viewerImg);
          else appendChild(viewerFrame, topRod);
        }
        appendChild(viewerFrame, bottomRod);
      }
    }
    var viewerImg = ensureChild(doc, viewerFrame, viewerFrame, "img", "atlas-viewer-img", "");
    setAttr(viewerImg, "alt", "作品大图");
    var viewerCaption = ensureChild(doc, viewerFrame, viewerFrame, "div", "atlas-viewer-caption", "viewer-caption");

    var side = ensureElement(doc, root, stage, "aside", "atlas-side", "atlas-side");
    if (side && !side.tabIndex) side.tabIndex = 0;
    var sideHead = ensureElement(doc, side, side, "div", "atlas-side-head", "atlas-side-head");
    var sideTitle = ensureChild(doc, sideHead, sideHead, "h3", "atlas-side-title", "");
    setText(sideTitle, "图像旁列");
    var stats = ensureChild(doc, sideHead, sideHead, "div", "atlas-stats", "atlas-stats");
    var cats = ensureChild(doc, side, side, "div", "atlas-cats", "");

    return {
      root: root,
      stage: stage,
      art: art,
      side: side,
      baseMap: baseMap,
      svg: svg,
      lines: lines,
      dots: dots,
      ink: ink,
      trailPath: trailPath,
      leadPath: leadPath,
      headHalo: headHalo,
      headDot: headDot,
      seal: seal,
      heading: heading,
      guide: guide,
      years: years,
      tools: tools,
      toggle: toggle,
      toggleText: toggleLabel,
      replay: replay,
      modal: modal,
      modalBody: modalBody,
      detail: detail,
      detailBody: detailBody,
      viewer: viewer,
      viewerFrame: viewerFrame,
      viewerClose: viewerClose,
      viewerImg: viewerImg,
      viewerCaption: viewerCaption,
      sideHead: sideHead,
      stats: stats,
      cats: cats
    };
  }

  function renderYearTicks(doc, container, ticks) {
    if (!container) return;
    clearElement(container);
    (ticks || buildYearTicks()).forEach(function (tick) {
      var span = createElement(doc, "span", "", "atlas-year-tick" + (tick.major ? " major" : ""));
      span.style.left = tick.left + "%";
      setAttr(span, "data-year", tick.year);
      var mark = createElement(doc, "i", "", "");
      appendChild(span, mark);
      if (tick.major) {
        var label = createElement(doc, "b", "", "");
        setText(label, String(tick.year));
        appendChild(span, label);
      }
      appendChild(container, span);
    });
  }

  function renderStats(doc, container, model) {
    if (!container) return;
    clearElement(container);
    var rows = [
      { key: "places", label: "实景地点", value: model.stats.places },
      { key: "scenic", label: "实景山水", value: model.stats.scenic },
      { key: "works", label: "全部件数", value: model.stats.works },
      { key: "images", label: "存世图像", value: model.stats.images }
    ];
    rows.forEach(function (row) {
      var div = createElement(doc, "div", "", "");
      setAttr(div, "data-stat", row.key);
      var label = createElement(doc, "span", "", "");
      setText(label, row.label);
      var value = createElement(doc, "b", "", "");
      setText(value, String(row.value));
      appendChild(div, label);
      appendChild(div, value);
      appendChild(container, div);
    });
  }

  function reviewNote(work, placeName) {
    if (!isObject(work)) return "";
    if (typeof work.note === "string" && work.note.trim()) return work.note.trim();
    if (typeof work.review === "string" && work.review.trim()) return work.review.trim();
    var year = finiteNumber(work.year, NaN);
    var parts = [];
    if (Number.isFinite(year)) parts.push(year + " 年");
    parts.push(work.featured ? "重要作品" : "存目作品");
    if (placeName) parts.push("与" + placeName + "游踪相关");
    else if (work.category) parts.push("属" + work.category);
    if (work.genre) parts.push(work.genre);
    return parts.join(" · ");
  }

  function workMatchesPlace(work, place) {
    if (!work || !place) return false;
    var names = [place.name].concat(Array.isArray(place.aliases) ? place.aliases : []);
    var placeIds = Array.isArray(work.place_ids) ? work.place_ids : [];
    for (var i = 0; i < names.length; i += 1) {
      var name = names[i];
      if (placeIds.indexOf("place:" + name) !== -1) return true;
      if (placeIds.indexOf("scenic:" + name) !== -1) return true;
    }
    var terms = typeof AtlasTrail.atlasPlaceTerms === "function"
      ? AtlasTrail.atlasPlaceTerms(place) : [];
    names.concat(Array.isArray(terms) ? terms : []).forEach(function (term) {
      if (term && String(work.title || "").indexOf(term) !== -1) return true;
    });
    var title = String(work.title || "");
    for (var t = 0; t < terms.length; t += 1) {
      if (terms[t] && title.indexOf(terms[t]) !== -1) return true;
    }
    return false;
  }

  function worksForPlace(place, model) {
    return model.works.filter(function (work) {
      return workMatchesPlace(work, place);
    }).map(function (work) { return work; }).sort(function (a, b) {
      var ya = finiteNumber(a.year, 0);
      var yb = finiteNumber(b.year, 0);
      if (ya !== yb) return ya - yb;
      return compareText(a.title, b.title);
    });
  }

  function sortedCategoryWorks(category) {
    return (category.works || []).slice().sort(function (a, b) {
      var ya = finiteNumber(a.year, 0);
      var yb = finiteNumber(b.year, 0);
      if (ya !== yb) return ya - yb;
      return compareText(a.title, b.title);
    });
  }

  function createWorkList(doc, list, placeName, controller, onPick) {
    var ul = createElement(doc, "ul", "", "aw-list");
    if (!list.length) {
      var empty = createElement(doc, "p", "", "aw-empty");
      setText(empty, "暂无以该地入题的作品记录");
      return empty;
    }
    list.forEach(function (work, index) {
      var li = createElement(doc, "li", "", work.featured ? "star" : "");
      setAttr(li, "data-work-id", work.artwork_id);
      setAttr(li, "data-index", index);
      var thumb = work.thumb || (work.images && work.images[0]) || "";
      if (thumb) {
        var img = createElement(doc, "img", "", "li-thumb");
        setAttr(img, "src", thumb);
        setAttr(img, "alt", work.title || "");
        setAttr(img, "loading", "lazy");
        appendChild(li, img);
      } else {
        var noimg = createElement(doc, "span", "", "li-thumb");
        setText(noimg, "无图");
        appendChild(li, noimg);
      }
      var meta = createElement(doc, "div", "", "li-meta");
      var title = createElement(doc, "b", "", "");
      setText(title, (work.featured ? "★ " : "") +
        (work.year == null ? "" : String(work.year)) + " " + String(work.title || ""));
      var category = createElement(doc, "span", "", "");
      setText(category, String(work.category || work.genre || ""));
      var note = createElement(doc, "em", "", "");
      setText(note, reviewNote(work, placeName));
      appendChild(meta, title);
      appendChild(meta, category);
      appendChild(meta, note);
      appendChild(li, meta);
      var activate = function (event) {
        if (event && typeof event.stopPropagation === "function") event.stopPropagation();
        if (typeof onPick === "function") onPick(work, list, index);
      };
      on(li, "click", activate);
      on(li, "keydown", function (event) {
        if (event && (event.key === "Enter" || event.key === " ")) {
          if (typeof event.preventDefault === "function") event.preventDefault();
          activate(event);
        }
      });
      appendChild(ul, li);
    });
    return ul;
  }

  function closeOverlay(overlay) {
    if (!overlay) return;
    removeClass(overlay, "open");
    setAttr(overlay, "aria-hidden", "true");
  }

  function showOverlay(overlay) {
    if (!overlay) return;
    addClass(overlay, "open");
    setAttr(overlay, "aria-hidden", "false");
  }

  function anyOverlayOpen(elements) {
    return ["modal", "detail", "viewer"].some(function (key) {
      return elements && elements[key] && hasClass(elements[key], "open");
    });
  }

  function renderPlaceModal(controller, place) {
    var doc = controller.doc;
    var body = controller.elements.modalBody;
    clearElement(body);
    var inner = createElement(doc, "div", "", "atlas-panel-inner");
    var first = place.firstVisit || {};
    var works = worksForPlace(place, controller.model);
    var years = works.map(function (work) { return finiteNumber(work.year, NaN); })
      .filter(function (year) { return Number.isFinite(year); });
    var span = years.length
      ? Math.min.apply(null, years) + "–" + Math.max.apply(null, years)
      : String(place.year || "");
    var kicker = createElement(doc, "div", "", "panel-kicker");
    setText(kicker, "实景地点 · 首访 " + String(first.year || place.year || ""));
    var heading = createElement(doc, "h3", "", "");
    setText(heading, place.name);
    var meta = createElement(doc, "p", "", "panel-meta");
    setText(meta, "首访 " + String(first.year || place.year || "") +
      " · 作品年代 " + span + " · 共 " + works.length + " 件");
    var desc = createElement(doc, "p", "", "panel-desc");
    setText(desc, String(first.text || ""));
    var src = createElement(doc, "p", "", "panel-src");
    setText(src, "年谱第 " + String(first.page == null ? "" : first.page) +
      " 页 · " + String(first.source_type || "年谱"));
    var list = createWorkList(doc, works, place.name, controller, function (work, stack, index) {
      if (work.images && work.images.length) {
        controller.openViewer("scroll", {
          work: work, list: stack, index: index, placeName: place.name
        });
      } else {
        controller.openWork(work, stack, index, place.name);
      }
    });
    var actions = createElement(doc, "div", "", "panel-actions");
    var close = createElement(doc, "button", "", "atlas-close-btn");
    setAttr(close, "type", "button");
    setText(close, "关闭");
    on(close, "click", function (event) {
      if (event && typeof event.stopPropagation === "function") event.stopPropagation();
      closeAtlasModal(controller);
    });
    appendChild(actions, close);
    appendChild(inner, kicker);
    appendChild(inner, heading);
    appendChild(inner, meta);
    appendChild(inner, desc);
    appendChild(inner, src);
    appendChild(inner, list);
    appendChild(inner, actions);
    appendChild(body, inner);
    closeOverlay(controller.elements.detail);
    closeOverlay(controller.elements.viewer);
    showOverlay(controller.elements.modal);
    syncModalState(controller);
    return { kind: "place", place: place, works: works };
  }

  function renderCategoryModal(controller, category) {
    var doc = controller.doc;
    var body = controller.elements.modalBody;
    clearElement(body);
    var works = sortedCategoryWorks(category);
    var inner = createElement(doc, "div", "", "atlas-panel-inner");
    var kicker = createElement(doc, "div", "", "panel-kicker");
    setText(kicker, "图像旁列 · 分类时间轴");
    var heading = createElement(doc, "h3", "", "");
    setText(heading, category.name + " · 全部 " + works.length + " 件");
    var meta = createElement(doc, "p", "", "panel-meta");
    setText(meta, "按年份升序 · 红星 ★ 为重要作品");
    var list = createWorkList(doc, works, "", controller, function (work, stack, index) {
      if (work.images && work.images.length) {
        controller.openViewer("scroll", { work: work, list: stack, index: index, placeName: "" });
      } else {
        controller.openWork(work, stack, index, "");
      }
    });
    var actions = createElement(doc, "div", "", "panel-actions");
    var close = createElement(doc, "button", "", "atlas-close-btn");
    setAttr(close, "type", "button");
    setText(close, "关闭");
    on(close, "click", function (event) {
      if (event && typeof event.stopPropagation === "function") event.stopPropagation();
      closeAtlasModal(controller);
    });
    appendChild(actions, close);
    appendChild(inner, kicker);
    appendChild(inner, heading);
    appendChild(inner, meta);
    appendChild(inner, list);
    appendChild(inner, actions);
    appendChild(body, inner);
    closeOverlay(controller.elements.detail);
    closeOverlay(controller.elements.viewer);
    showOverlay(controller.elements.modal);
    syncModalState(controller);
    return { kind: "category", category: category, works: works };
  }

  function renderAtlasDetail(controller) {
    var detail = controller.detail;
    if (!detail || !detail.work) return null;
    var doc = controller.doc;
    var body = controller.elements.detailBody;
    clearElement(body);
    var work = detail.work;
    var list = Array.isArray(detail.list) && detail.list.length ? detail.list : [work];
    if (!Number.isInteger(detail.index) || detail.index < 0 || detail.index >= list.length) {
      detail.index = 0;
      work = list[0];
      detail.work = work;
    }
    var images = Array.isArray(work.images) ? work.images : [];
    if (!images.length && work.thumb) images = [work.thumb];
    detail.images = images;
    detail.page = Math.max(0, Math.min(Number(detail.page) || 0, Math.max(0, images.length - 1)));
    var image = images[detail.page] || "";
    var featured = Boolean(work.featured);
    var inner = createElement(doc, "div", "", "atlas-panel-inner");
    var kicker = createElement(doc, "div", "", "panel-kicker");
    setText(kicker, (featured ? "★ 重要作品 · " : "") + "单幅赏析");
    var heading = createElement(doc, "h3", "", "");
    setText(heading, work.title || "");
    var meta = createElement(doc, "p", "", "panel-meta");
    var metaText = String(work.year == null ? "" : work.year) + " · " +
      String(work.category || work.genre || "");
    if (work.genre && work.genre !== work.category) metaText += " · " + work.genre;
    setText(meta, metaText);
    var desc = createElement(doc, "p", "", "panel-desc detail-note");
    setText(desc, reviewNote(work, detail.placeName));
    if (image) {
      var img = createElement(doc, "img", "", "atlas-detail-img");
      setAttr(img, "src", image);
      setAttr(img, "alt", work.title || "");
      setAttr(img, "tabindex", "0");
      on(img, "click", function (event) {
        if (event && typeof event.stopPropagation === "function") event.stopPropagation();
        controller.openViewer("scroll", {
          work: work, images: images, page: detail.page,
          list: list, index: detail.index, placeName: detail.placeName
        });
      });
      on(img, "keydown", function (event) {
        if (event && (event.key === "Enter" || event.key === " ")) {
          if (typeof event.preventDefault === "function") event.preventDefault();
          controller.openViewer("scroll", {
            work: work, images: images, page: detail.page,
            list: list, index: detail.index, placeName: detail.placeName
          });
        }
      });
      appendChild(inner, img);
      if (images.length > 1) {
        var imgPager = createElement(doc, "div", "", "atlas-pager");
        var prevImg = createElement(doc, "button", "atlas-img-prev", "");
        setAttr(prevImg, "type", "button");
        setText(prevImg, "‹ 上一页");
        var counter = createElement(doc, "span", "atlas-img-count", "");
        setText(counter, (detail.page + 1) + " / " + images.length);
        var nextImg = createElement(doc, "button", "atlas-img-next", "");
        setAttr(nextImg, "type", "button");
        setText(nextImg, "下一页 ›");
        on(prevImg, "click", function () {
          detail.page = Math.max(0, detail.page - 1);
          renderAtlasDetail(controller);
        });
        on(nextImg, "click", function () {
          detail.page = Math.min(images.length - 1, detail.page + 1);
          renderAtlasDetail(controller);
        });
        appendChild(imgPager, prevImg);
        appendChild(imgPager, counter);
        appendChild(imgPager, nextImg);
        appendChild(inner, imgPager);
      }
    } else {
      var placeholder = createElement(doc, "div", "", "atlas-detail-img noimg-detail");
      setText(placeholder, work.title || "");
      appendChild(inner, placeholder);
    }
    if (list.length > 1) {
      var listPager = createElement(doc, "div", "", "atlas-pager list-pager");
      var prevWork = createElement(doc, "button", "atlas-work-prev", "");
      setAttr(prevWork, "type", "button");
      setText(prevWork, "‹ 上一件");
      var listCounter = createElement(doc, "span", "atlas-work-count", "");
      setText(listCounter, (detail.index + 1) + " / " + list.length);
      var nextWork = createElement(doc, "button", "atlas-work-next", "");
      setAttr(nextWork, "type", "button");
      setText(nextWork, "下一件 ›");
      on(prevWork, "click", function () {
        var nextIndex = (detail.index - 1 + list.length) % list.length;
        controller.openWork(list[nextIndex], list, nextIndex, detail.placeName);
      });
      on(nextWork, "click", function () {
        var nextIndex = (detail.index + 1) % list.length;
        controller.openWork(list[nextIndex], list, nextIndex, detail.placeName);
      });
      appendChild(listPager, prevWork);
      appendChild(listPager, listCounter);
      appendChild(listPager, nextWork);
      appendChild(inner, listPager);
    }
    var actions = createElement(doc, "div", "", "panel-actions");
    var close = createElement(doc, "button", "atlas-detail-close", "atlas-close-btn");
    setAttr(close, "type", "button");
    setText(close, "关闭");
    on(close, "click", function (event) {
      if (event && typeof event.stopPropagation === "function") event.stopPropagation();
      closeAtlasDetail(controller);
    });
    appendChild(actions, close);
    appendChild(inner, kicker);
    appendChild(inner, heading);
    appendChild(inner, meta);
    appendChild(inner, desc);
    appendChild(inner, actions);
    appendChild(body, inner);
    return detail;
  }

  function openWorkDetail(controller, work, list, index, placeName) {
    if (!work) return null;
    var stack = Array.isArray(list) && list.length ? list : [work];
    var idx = Number.isInteger(index) ? index : 0;
    if (idx < 0 || idx >= stack.length) idx = 0;
    closeOverlay(controller.elements.modal);
    controller.detail = {
      work: stack[idx] || work,
      list: stack,
      index: idx,
      page: 0,
      placeName: placeName || "",
      images: []
    };
    renderAtlasDetail(controller);
    showOverlay(controller.elements.detail);
    syncModalState(controller);
    return controller.detail;
  }

  function openScrollViewer(controller, payload) {
    var data = isObject(payload) ? payload : {};
    var work = isObject(data.work) ? data.work : null;
    var images = Array.isArray(data.images) && data.images.length
      ? data.images.slice()
      : (work && Array.isArray(work.images) && work.images.length
        ? work.images.slice()
        : (work && work.thumb ? [work.thumb] : []));
    var page = Math.max(0, Math.min(Number(data.page) || 0, Math.max(0, images.length - 1)));
    var src = data.src || images[page] || "";
    if (!src) return null;
    controller.viewer = {
      work: work,
      images: images,
      page: page,
      list: Array.isArray(data.list) ? data.list : (work ? [work] : []),
      index: Number.isInteger(data.index) ? data.index : 0,
      placeName: data.placeName || ""
    };
    var img = controller.elements.viewerImg;
    setAttr(img, "src", src);
    setAttr(img, "alt", work && work.title ? work.title : "作品大图");
    var caption = controller.elements.viewerCaption;
    if (caption) {
      if (work) {
        var captionText = [work.title, work.year == null ? "" : String(work.year),
          work.category || work.genre || ""].filter(Boolean).join(" · ");
        setText(caption, captionText);
      } else {
        setText(caption, "");
      }
    }
    showOverlay(controller.elements.viewer);
    if (!hasClass(controller.elements.detail, "open")) {
      closeOverlay(controller.elements.modal);
    }
    syncModalState(controller);
    return controller.viewer;
  }

  function closeAtlasModal(controller) {
    closeOverlay(controller.elements.modal);
    syncModalState(controller);
  }

  function closeAtlasDetail(controller) {
    closeOverlay(controller.elements.detail);
    syncModalState(controller);
  }

  function closeAtlasViewer(controller) {
    closeOverlay(controller.elements.viewer);
    syncModalState(controller);
  }

  function closeAllAtlasModals(controller) {
    closeOverlay(controller.elements.modal);
    closeOverlay(controller.elements.detail);
    closeOverlay(controller.elements.viewer);
    syncModalState(controller);
  }

  function syncModalState(controller) {
    if (!controller) return false;
    var open = anyOverlayOpen(controller.elements);
    controller.state.modal = open;
    if (open) {
      controller.pause();
    } else if (controller.state.visible && !controller.trailState.finished) {
      controller.play();
    }
    applyTrailState(controller);
    return open;
  }

  function findPlace(controller, reference) {
    if (!controller || !controller.model) return null;
    var name = typeof reference === "string" ? reference
      : (isObject(reference) ? (reference.name || reference.placeName || "") : "");
    if (!name && isObject(reference) && isObject(reference.place)) {
      name = reference.place.name || "";
    }
    var places = controller.model.places;
    if (!name) return places[0] || null;
    for (var i = 0; i < places.length; i += 1) {
      if (places[i].name === name) return places[i];
      if (Array.isArray(places[i].aliases) && places[i].aliases.indexOf(name) !== -1) {
        return places[i];
      }
    }
    if (name.indexOf("黄山") !== -1) {
      for (var j = 0; j < places.length; j += 1) {
        if (places[j].name === "黄山") return places[j];
      }
    }
    for (var k = 0; k < places.length; k += 1) {
      if (name.indexOf(places[k].name) !== -1 || places[k].name.indexOf(name) !== -1) {
        return places[k];
      }
    }
    return null;
  }

  function findCategory(controller, reference) {
    if (!controller || !controller.model) return null;
    var name = typeof reference === "string" ? reference
      : (isObject(reference) ? (reference.name || (reference.category && reference.category.name) || "") : "");
    var categories = controller.model.categories;
    for (var i = 0; i < categories.length; i += 1) {
      if (categories[i].name === name) return categories[i];
    }
    return categories[0] || null;
  }

  function resolveController(context) {
    if (!context) {
      if (global && global.__hbhAtlasController) return global.__hbhAtlasController;
      return null;
    }
    if (isObject(context) && typeof context.openPlace === "function" &&
      typeof context.openWork === "function") return context;
    if (isObject(context) && context.controller) return resolveController(context.controller);
    if (isObject(context) && context.__hbhAtlasController) {
      return context.__hbhAtlasController;
    }
    return null;
  }

  function openViewer(kind, payload, context) {
    var controller = resolveController(context);
    var mode = kind;
    var data = payload;
    if (isObject(kind)) {
      data = kind;
      mode = kind.mode || kind.kind || kind.type || kind.action;
    }
    if (!controller) return null;
    if (typeof mode === "string") {
      var lower = mode.toLowerCase();
      if (lower === "place" || lower === "huangshan" || lower === "location") {
        if (lower === "huangshan") {
          var explicit = isObject(data)
            ? (data.name || data.placeName || (data.place && data.place.name))
            : data;
          if (!explicit) data = "黄山";
        }
        var place = findPlace(controller, data || "");
        if (!place) throw assertionError("unknown atlas place: " + String(mode), mode);
        return renderPlaceModal(controller, place);
      }
      if (lower === "category") {
        var category = findCategory(controller, data);
        invariant(category, "unknown atlas category");
        return renderCategoryModal(controller, category);
      }
      if (lower === "work" || lower === "detail" || lower === "single") {
        var info = isObject(data) ? data : {};
        var work = info.work || info;
        var list = Array.isArray(info.list) ? info.list : [work];
        return openWorkDetail(controller, work, list, info.index, info.placeName);
      }
      if (lower === "scroll" || lower === "viewer" || lower === "hanging") {
        return openScrollViewer(controller, data || {});
      }
      if (lower === "close") {
        closeAllAtlasModals(controller);
        return null;
      }
    }
    if (isObject(data) && data.work) {
      return openScrollViewer(controller, data);
    }
    if (typeof kind === "string" && kind.length > 0) {
      return openScrollViewer(controller, { src: kind, work: payload });
    }
    return null;
  }

  function pulseWater(controller, x, y) {
    var art = controller && controller.elements ? controller.elements.art : null;
    if (!art) return [];
    var doc = controller.doc;
    var ripples = [];
    [0, 1].forEach(function (k) {
      var ripple = createElement(doc, "span", "", "atlas-ripple");
      ripple.style.left = finiteNumber(x, 0) + "px";
      ripple.style.top = finiteNumber(y, 0) + "px";
      ripple.style.animationDelay = (k * 0.16) + "s";
      setAttr(ripple, "data-ripple", String(k));
      appendChild(art, ripple);
      ripples.push(ripple);
      controller.timer(function () {
        if (ripple.parentNode && typeof ripple.parentNode.removeChild === "function") {
          ripple.parentNode.removeChild(ripple);
        }
      }, RIPPLE_LIFE_MS);
    });
    return ripples;
  }

  function applyTrailState(controller) {
    if (!controller || !controller.trail) return null;
    var state = controller.state;
    var trail = controller.trail;
    var base = AtlasTrail.advanceTrail(trail, state.elapsed, {
      playing: Boolean(state.playing && !state.modal && state.visible)
    });
    base.visible = state.visible !== false;
    base.hidden = !base.visible;
    base.modal = Boolean(state.modal);
    base.pausedByModal = Boolean(state.modal);
    base.dim = Boolean(state.modal);
    base.inkOpacity = state.modal ? ATLAS_DIM_OPACITY : 1;
    if (state.modal || !base.visible || base.finished) base.playing = false;
    else if (state.playing) base.playing = true;
    controller.trailState = base;
    var doc = controller.doc;
    var elementsMap = {};
    ["atlas-trail", "atlas-lead", "atlas-head-dot", "atlas-head-halo", "atlas-art"].forEach(function (id) {
      elementsMap[id] = doc && typeof doc.getElementById === "function" ? doc.getElementById(id) : null;
    });
    elementsMap["atlas-art"] = controller.elements.art;
    elementsMap["atlas-trail"] = controller.elements.trailPath;
    elementsMap["atlas-lead"] = controller.elements.leadPath;
    elementsMap["atlas-head-dot"] = controller.elements.headDot;
    elementsMap["atlas-head-halo"] = controller.elements.headHalo;
    AtlasTrail.applyTrail(trail, base, { document: doc, elements: elementsMap });
    AtlasTrail.applyTrailVisibility(controller.elements.art, base.visible);
    AtlasTrail.applyTrailDim(controller.elements.art, base.dim);
    if (controller.elements.ink && controller.elements.ink.style) {
      controller.elements.ink.style.opacity = String(base.inkOpacity);
    }
    setAttr(controller.elements.art, "data-ink-opacity", base.inkOpacity);
    if (controller.elements.toggleText) {
      setText(controller.elements.toggleText, base.visible ? "隐去游踪" : "显示游踪");
    }
    (controller.placements || []).forEach(function (item) {
      var bouncing = (base.bouncingNodes || []).indexOf(item.name) !== -1;
      toggleClass(item.plaque, "bounce", bouncing);
      toggleClass(item.plaque, "passed", (base.passedNodes || []).indexOf(item.name) !== -1);
    });
    return base;
  }

  function clearPlaques(controller) {
    var art = controller.elements.art;
    var doc = controller.doc;
    var existing = [];
    if (art && typeof art.querySelectorAll === "function") {
      try {
        existing = art.querySelectorAll(".atlas-plaque") || [];
      } catch (error) {
        existing = [];
      }
    }
    for (var i = existing.length - 1; i >= 0; i -= 1) {
      var node = existing[i];
      if (node.parentNode && typeof node.parentNode.removeChild === "function") {
        node.parentNode.removeChild(node);
      }
    }
    if (controller.elements.lines) clearElement(controller.elements.lines);
    if (controller.elements.dots) clearElement(controller.elements.dots);
    if (doc && controller.elements.art && typeof controller.elements.art.querySelectorAll === "function") {
      var notes = [];
      try {
        notes = controller.elements.art.querySelectorAll(".trail-note") || [];
      } catch (error) {
        notes = [];
      }
      for (var n = notes.length - 1; n >= 0; n -= 1) {
        var note = notes[n];
        if (note.parentNode && typeof note.parentNode.removeChild === "function") {
          note.parentNode.removeChild(note);
        }
      }
    }
  }

  function renderAtlasMap(controller) {
    var doc = controller.doc;
    var win = controller.win;
    var elements = controller.elements;
    var opts = controller.options;
    clearPlaques(controller);
    var art = elements.art;
    var width = finiteNumber(opts.width, NaN);
    var height = finiteNumber(opts.height, NaN);
    if (!Number.isFinite(width) || width <= 0) {
      width = finiteNumber(art && art.clientWidth, 0);
    }
    if (!Number.isFinite(height) || height <= 0) {
      height = finiteNumber(art && art.clientHeight, 0);
    }
    if ((!Number.isFinite(width) || width <= 0) && win) {
      var vh = finiteNumber(win.innerHeight, 900);
      var vw = finiteNumber(win.innerWidth, 1440);
      width = Math.max(320, Math.min(vh * 1.3333, vw - 360));
    }
    if (!Number.isFinite(height) || height <= 0) {
      height = win ? finiteNumber(win.innerHeight, 900) : 900;
    }
    if (!Number.isFinite(width) || width <= 0) width = 1200;
    if (!Number.isFinite(height) || height <= 0) height = 900;
    controller.width = width;
    controller.height = height;

    if (elements.svg) {
      setAttr(elements.svg, "viewBox", "0 0 " + width + " " + height);
      setAttr(elements.svg, "data-width", width);
      setAttr(elements.svg, "data-height", height);
    }

    var trail = AtlasTrail.buildTrail(controller.model.source, { width: width, height: height });
    controller.trail = trail;
    controller.placements = [];

    trail.places.forEach(function (place) {
      var raw = place.raw || place;
      var x = place.x;
      var plaqueY = place.plaqueY;
      var anchorX = place.anchorX;
      var anchorY = place.anchorY;
      var plaque = createElement(doc, "button", "", "atlas-plaque");
      setAttr(plaque, "type", "button");
      setAttr(plaque, "data-name", place.name);
      setAttr(plaque, "data-place-id", place.placeId || raw.place_id || "");
      setAttr(plaque, "data-year", place.year);
      setAttr(plaque, "data-x", x);
      setAttr(plaque, "data-anchor-x", anchorX);
      setAttr(plaque, "data-anchor-y", anchorY);
      setAttr(plaque, "title", "首访 " + String(place.year));
      setAttr(plaque, "aria-label", place.name + " 首访 " + String(place.year));
      plaque.style.left = x + "px";
      plaque.style.top = plaqueY + "px";
      var seal = createElement(doc, "span", "", "plaque-seal");
      var sealKind = /[江水溪河峡曲]/.test(place.name) ? "水" : "山";
      setText(seal, sealKind);
      setAttr(seal, "data-seal", sealKind);
      var label = createElement(doc, "span", "", "plaque-name");
      setText(label, place.name);
      appendChild(plaque, seal);
      appendChild(plaque, label);
      on(plaque, "click", function (event) {
        if (event && typeof event.stopPropagation === "function") event.stopPropagation();
        pulseWater(controller, anchorX, anchorY);
        controller.openPlace(raw);
      });
      appendChild(art, plaque);

      var leader = createSvg(doc, "line", {
        x1: x,
        y1: Math.min(anchorY - 1, plaqueY + 46),
        x2: anchorX,
        y2: anchorY,
        stroke: AtlasTrail.COLORS.ink,
        "stroke-width": "0.8",
        opacity: "0.55",
        "class": "atlas-leader"
      });
      setAttr(leader, "data-name", place.name);
      setAttr(leader, "data-anchor-x", anchorX);
      if (elements.lines) appendChild(elements.lines, leader);

      var anchor = createSvg(doc, "circle", {
        cx: anchorX,
        cy: anchorY,
        r: "4",
        fill: AtlasTrail.COLORS.ink,
        stroke: AtlasTrail.COLORS.paper,
        "stroke-width": "2",
        "class": "atlas-anchor"
      });
      setAttr(anchor, "data-name", place.name);
      if (elements.dots) appendChild(elements.dots, anchor);

      controller.placements.push({
        name: place.name,
        place: place,
        raw: raw,
        plaque: plaque,
        leader: leader,
        anchor: anchor,
        x: x,
        anchorX: anchorX,
        anchorY: anchorY,
        plaqueY: plaqueY
      });
    });

    var elapsed = finiteNumber(controller.state.elapsed, 0);
    controller.state.elapsed = Math.max(0, Math.min(trail.schedule.total, elapsed));
    applyTrailState(controller);
    return trail;
  }

  function renderSide(controller) {
    var doc = controller.doc;
    var model = controller.model;
    renderStats(doc, controller.elements.stats, model);
    var cats = controller.elements.cats;
    clearElement(cats);
    model.categories.forEach(function (category) {
      var section = createElement(doc, "section", "", "atlas-cat");
      setAttr(section, "data-category", category.name);
      var sep = createElement(doc, "div", "", "cat-sep");
      var pill = createElement(doc, "button", "", "cat-pill");
      setAttr(pill, "type", "button");
      setAttr(pill, "data-category", category.name);
      var pillName = createElement(doc, "span", "", "");
      setText(pillName, category.name);
      var pillCount = createElement(doc, "b", "", "");
      setText(pillCount, String(category.works.length));
      appendChild(pill, pillName);
      appendChild(pill, pillCount);
      on(pill, "click", function (event) {
        if (event && typeof event.stopPropagation === "function") event.stopPropagation();
        controller.openCategory(category);
      });
      appendChild(sep, pill);
      appendChild(section, sep);

      var grid = createElement(doc, "div", "", "atlas-grid");
      setAttr(grid, "data-cat", category.name);
      var step = 0;
      category.works.forEach(function (work, workIndex) {
        var thumb = work.thumb || (work.images && work.images[0]) || "";
        if (!thumb) return;
        var shape = work.featured ? "featured" : CARD_SHAPES[step % CARD_SHAPES.length];
        if (!work.featured) step += 1;
        var card = createElement(doc, "div", "", "aw-card " + shape);
        setAttr(card, "role", "button");
        setAttr(card, "tabindex", "0");
        setAttr(card, "data-work-id", work.artwork_id);
        setAttr(card, "data-category", category.name);
        setAttr(card, "data-shape", shape);
        setAttr(card, "data-index", workIndex);
        setAttr(card, "title", (work.title || "") +
          (work.year != null ? " · " + work.year : "") +
          (work.category ? " · " + work.category : ""));
        var img = createElement(doc, "img", "", "");
        setAttr(img, "src", thumb);
        setAttr(img, "alt", work.title || "");
        setAttr(img, "loading", "lazy");
        appendChild(card, img);
        if (work.featured) {
          var star = createElement(doc, "span", "", "aw-star");
          setText(star, "★");
          appendChild(card, star);
        }
        var open = function (event) {
          if (event && typeof event.stopPropagation === "function") event.stopPropagation();
          controller.openWork(work, category.works, workIndex, "");
        };
        on(card, "click", open);
        on(card, "keydown", function (event) {
          if (event && (event.key === "Enter" || event.key === " ")) {
            if (typeof event.preventDefault === "function") event.preventDefault();
            open(event);
          }
        });
        appendChild(grid, card);
      });
      appendChild(section, grid);
      appendChild(cats, section);
    });
  }

  function renderAtlasHtml(model) {
    var places = (model.places || []).map(function (place) {
      return '<button class="atlas-plaque" type="button" data-name="' + esc(place.name) +
        '" data-year="' + esc(place.year) + '"><span class="plaque-seal">' +
        (/[江水溪河峡曲]/.test(place.name) ? "水" : "山") + "</span>" +
        '<span class="plaque-name">' + esc(place.name) + "</span></button>";
    }).join("");
    var categories = (model.categories || []).map(function (category) {
      var cards = category.works.filter(function (work) {
        return work.thumb || (work.images && work.images.length);
      }).map(function (work) {
        var thumb = work.thumb || work.images[0];
        return '<div class="aw-card ' + (work.featured ? "featured" : "square") +
          '" data-work-id="' + esc(work.artwork_id) + '">' +
          (work.featured ? '<span class="aw-star">★</span>' : "") +
          '<img loading="lazy" src="' + esc(thumb) + '" alt="' + esc(work.title) + '"></div>';
      }).join("");
      return '<section class="atlas-cat" data-category="' + esc(category.name) +
        '"><div class="cat-sep"><button class="cat-pill" type="button" data-category="' +
        esc(category.name) + '"><span>' + esc(category.name) + "</span><b>" +
        category.works.length + '</b></button></div><div class="atlas-grid" data-cat="' +
        esc(category.name) + '">' + cards + "</div></section>";
    }).join("");
    return '<div class="atlas-stage"><div class="atlas-art" id="atlas-art">' +
      '<div class="atlas-head"><div class="seal">浑厚华滋</div>' +
      '<div class="atlas-head-copy"><h2>何处山水中，见出一个黄宾虹</h2>' +
      '<p class="atlas-guide" id="atlas-guide">' + esc(model.guide) + "</p></div></div>" +
      '<div id="atlas-lines">' + places + "</div>" +
      '<div id="atlas-modal" class="atlas-overlay"></div>' +
      '<div id="atlas-detail" class="atlas-overlay"></div>' +
      '<div id="atlas-viewer" class="atlas-overlay"></div></div>' +
      '<aside class="atlas-side" id="atlas-side"><div class="atlas-side-head">' +
      "<h3>图像旁列</h3><div class=\"atlas-stats\" id=\"atlas-stats\"></div></div>" +
      '<div id="atlas-cats">' + categories + "</div></aside></div>";
  }

  function parseAtlasArgs(arg1, arg2) {
    var root = null;
    var opts = {};
    var atlas = null;
    if (arg1 && typeof arg1 === "object" &&
      (typeof arg1.querySelector === "function" || typeof arg1.querySelectorAll === "function" ||
        (arg1.nodeType === 1 && typeof arg1.appendChild === "function"))) {
      root = arg1;
      opts = isObject(arg2) ? arg2 : {};
    } else if (isObject(arg1) && (arg1.document || arg1.window || arg1.root ||
      arg1.atlas || arg1.data || arg1.HBH_ATLAS)) {
      opts = arg1;
    } else if (arg1 && typeof arg1 === "object") {
      atlas = arg1;
      opts = isObject(arg2) ? arg2 : {};
    } else {
      opts = isObject(arg2) ? arg2 : {};
    }
    if (!atlas) {
      atlas = opts.atlas || opts.data || opts.HBH_ATLAS ||
        (global && global.HBH_ATLAS) || null;
    }
    if (!atlas && opts.views && opts.views.atlas) atlas = opts.views.atlas;
    if (opts.root) root = opts.root;
    var doc = opts.document || null;
    if (!doc && root && root.ownerDocument) doc = root.ownerDocument;
    if (!doc && root && typeof root.querySelector === "function" &&
      typeof root.createElement === "function") doc = root;
    if (!doc && global && global.document) doc = global.document;
    if (!root && opts.root && typeof opts.root === "string" && doc && doc.querySelector) {
      root = doc.querySelector(opts.root);
    }
    if (!root && doc) {
      root = (typeof doc.getElementById === "function" && doc.getElementById("atlas")) ||
        (doc.body || null);
    }
    var win = opts.window || (global && global.window) ||
      (doc && doc.defaultView) || null;
    return { root: root, doc: doc, win: win, opts: opts, atlas: atlas };
  }

  function mountAtlas(root, options) {
    var opts = isObject(options) ? options : {};
    var doc = opts.document || (root && root.ownerDocument) ||
      (global && global.document) || null;
    var win = opts.window || (global && global.window) ||
      (doc && doc.defaultView) || null;
    if (!root && doc) {
      root = (typeof doc.getElementById === "function" && doc.getElementById("atlas")) ||
        (doc.body || null);
    }
    invariant(root && doc, "mountAtlas requires a root element and document");
    var atlas = opts.atlas || opts.data || opts.HBH_ATLAS ||
      (global && global.HBH_ATLAS) || null;
    if (!atlas && opts.views && opts.views.atlas) atlas = opts.views.atlas;
    validateAtlas(atlas, opts);
    var model = buildAtlasModel(atlas, opts);
    var elements = ensureShell(doc, root);
    invariant(elements, "atlas shell could not be created");

    var timers = opts.timers || {
      setTimeout: function (fn, ms) {
        if (win && typeof win.setTimeout === "function") return win.setTimeout(fn, ms);
        if (typeof setTimeout === "function") return setTimeout(fn, ms);
        return 0;
      },
      clearTimeout: function (id) {
        if (win && typeof win.clearTimeout === "function") {
          win.clearTimeout(id);
          return;
        }
        if (typeof clearTimeout === "function") clearTimeout(id);
      }
    };
    var raf = opts.requestAnimationFrame || (win && typeof win.requestAnimationFrame === "function"
      ? function (fn) { return win.requestAnimationFrame(fn); } : null);
    var caf = opts.cancelAnimationFrame || (win && typeof win.cancelAnimationFrame === "function"
      ? function (id) { win.cancelAnimationFrame(id); } : null);

    var state = {
      elapsed: finiteNumber(opts.elapsed, 0),
      playing: false,
      modal: false,
      visible: opts.trailVisible !== false,
      finished: false,
      epoch: finiteNumber(opts.epoch, 0),
      suspended: false
    };

    var controller = {
      root: root,
      doc: doc,
      win: win,
      options: opts,
      model: model,
      elements: elements,
      state: state,
      trail: null,
      trailState: null,
      placements: [],
      detail: null,
      viewer: null,
      width: 0,
      height: 0,
      destroyed: false
    };

    function timer(fn, ms) {
      return timers.setTimeout(fn, ms);
    }

    var rafId = 0;
    var lastTs = 0;

    function cancelFrame() {
      if (rafId && caf) {
        try { caf(rafId); } catch (error) { /* ignore frame cancellation errors */ }
      }
      rafId = 0;
      lastTs = 0;
    }

    function scheduleFrame() {
      if (controller.destroyed || rafId || !raf) return;
      if (!state.playing || state.modal || !state.visible) return;
      rafId = raf(function (ts) {
        rafId = 0;
        if (controller.destroyed || !state.playing || state.modal || !state.visible) return;
        if (!lastTs) lastTs = ts;
        var dt = Math.max(0, Math.min(120, Number(ts) - lastTs));
        lastTs = ts;
        controller.tick(dt);
        if (state.playing && !state.modal && state.visible) scheduleFrame();
      });
    }

    controller.pause = function () {
      state.playing = false;
      cancelFrame();
      return controller.getState();
    };

    controller.play = function () {
      if (controller.destroyed) return controller.getState();
      var total = controller.trail ? controller.trail.schedule.total : 0;
      if (total > 0 && state.elapsed >= total) {
        state.elapsed = total;
        state.finished = true;
        state.playing = false;
        controller.apply();
        return controller.getState();
      }
      if (state.modal || !state.visible) {
        state.playing = false;
        return controller.getState();
      }
      state.playing = true;
      controller.apply();
      scheduleFrame();
      return controller.getState();
    };

    controller.resume = controller.play;

    controller.tick = function (dt) {
      var delta = finiteNumber(dt, 0);
      if (delta <= 0) return controller.getState();
      if (!state.playing || state.modal || !state.visible || !controller.trail) {
        return controller.getState();
      }
      var total = controller.trail.schedule.total;
      state.elapsed = Math.min(total, state.elapsed + delta);
      if (state.elapsed >= total) {
        state.elapsed = total;
        state.finished = true;
        state.playing = false;
        cancelFrame();
      }
      controller.apply();
      return controller.getState();
    };

    controller.seek = function (elapsed) {
      var total = controller.trail ? controller.trail.schedule.total : 0;
      state.elapsed = Math.max(0, Math.min(total, finiteNumber(elapsed, 0)));
      state.finished = total > 0 && state.elapsed >= total;
      controller.apply();
      return controller.getState();
    };

    controller.apply = function () {
      return applyTrailState(controller);
    };

    controller.replay = function () {
      state.elapsed = 0;
      state.finished = false;
      state.epoch += 1;
      state.playing = !state.modal && state.visible;
      controller.trailState = controller.trail
        ? AtlasTrail.replayTrail(controller.trail, {
          visible: state.visible, epoch: state.epoch - 1
        }) : null;
      clearTrailNotes(controller);
      controller.apply();
      if (state.playing) scheduleFrame();
      return controller.getState();
    };

    controller.toggleTrail = function () {
      state.visible = !state.visible;
      if (!state.visible) {
        state.playing = false;
        cancelFrame();
      } else if (!state.modal && !state.finished) {
        state.playing = true;
        scheduleFrame();
      }
      controller.apply();
      return state.visible;
    };

    controller.showTrail = function () {
      if (!state.visible) return controller.toggleTrail();
      return true;
    };

    controller.hideTrail = function () {
      if (state.visible) return !controller.toggleTrail();
      return false;
    };

    controller.openPlace = function (placeRef) {
      var place = placeRef && isObject(placeRef) && placeRef.firstVisit
        ? placeRef : findPlace(controller, placeRef);
      if (!place) return null;
      return renderPlaceModal(controller, place);
    };

    controller.openCategory = function (categoryRef) {
      var category = categoryRef && isObject(categoryRef) && Array.isArray(categoryRef.works)
        ? categoryRef : findCategory(controller, categoryRef);
      if (!category) return null;
      return renderCategoryModal(controller, category);
    };

    controller.openWork = function (work, list, index, placeName) {
      return openWorkDetail(controller, work, list, index, placeName);
    };

    controller.openScroll = function (payload) {
      return openScrollViewer(controller, payload);
    };

    controller.openViewer = function (kind, payload) {
      return openViewer(kind, payload, controller);
    };

    controller.closeModal = function () { closeAtlasModal(controller); };
    controller.closeDetail = function () { closeAtlasDetail(controller); };
    controller.closeViewer = function () { closeAtlasViewer(controller); };
    controller.closeAll = function () { closeAllAtlasModals(controller); };

    controller.pulseWater = function (x, y) {
      return pulseWater(controller, x, y);
    };

    controller.getState = function () {
      return {
        elapsed: state.elapsed,
        total: controller.trail ? controller.trail.schedule.total : 0,
        playing: state.playing,
        modal: state.modal,
        visible: state.visible,
        finished: state.finished,
        epoch: state.epoch,
        inkOpacity: controller.trailState ? controller.trailState.inkOpacity : 1,
        frac: controller.trailState ? controller.trailState.frac : 0,
        width: controller.width,
        height: controller.height
      };
    };

    controller.resize = function () {
      if (controller.destroyed) return controller.getState();
      renderAtlasMap(controller);
      return controller.getState();
    };

    controller.render = function () {
      renderSide(controller);
      renderYearTicks(doc, elements.years, model.yearTicks);
      renderAtlasMap(controller);
      return controller.getState();
    };

    controller.destroy = function () {
      controller.destroyed = true;
      state.playing = false;
      cancelFrame();
      if (controller.onResize && win && typeof win.removeEventListener === "function") {
        win.removeEventListener("resize", controller.onResize);
      }
    };

    controller.timer = timer;
    controller.applyTrailState = function () { return applyTrailState(controller); };

    setText(elements.guide, model.guide);

    renderSide(controller);
    renderYearTicks(doc, elements.years, model.yearTicks);
    renderAtlasMap(controller);

    on(elements.toggle, "click", function (event) {
      if (event && typeof event.stopPropagation === "function") event.stopPropagation();
      controller.toggleTrail();
    });
    on(elements.replay, "click", function (event) {
      if (event && typeof event.stopPropagation === "function") event.stopPropagation();
      controller.replay();
    });
    on(elements.viewerClose, "click", function (event) {
      if (event && typeof event.stopPropagation === "function") event.stopPropagation();
      closeAtlasViewer(controller);
    });
    ["modal", "detail", "viewer"].forEach(function (key) {
      var overlay = elements[key];
      on(overlay, "click", function (event) {
        if (event && event.target === overlay) {
          if (key === "modal") closeAtlasModal(controller);
          else if (key === "detail") closeAtlasDetail(controller);
          else closeAtlasViewer(controller);
        }
      });
    });
    on(elements.art, "click", function (event) {
      var target = event && event.target ? event.target : null;
      if (target && isInsideClass(target, elements.art, "atlas-plaque")) return;
      if (target && isInsideClass(target, elements.art, "atlas-overlay")) return;
      if (target === elements.art || target === elements.svg || target === elements.baseMap) {
        closeAllAtlasModals(controller);
      }
    });
    on(elements.side, "keydown", function (event) {
      if (!event || (event.key !== "ArrowDown" && event.key !== "ArrowUp")) return;
      if (typeof event.preventDefault === "function") event.preventDefault();
      var delta = event.key === "ArrowDown" ? SIDE_KEY_SCROLL_PX : -SIDE_KEY_SCROLL_PX;
      if (typeof elements.side.scrollBy === "function") {
        elements.side.scrollBy({ top: delta, behavior: "smooth" });
      } else {
        elements.side.scrollTop = Math.max(0, finiteNumber(elements.side.scrollTop, 0) + delta);
      }
    });

    var resizeTimer = 0;
    controller.onResize = function () {
      if (timers.clearTimeout) timers.clearTimeout(resizeTimer);
      resizeTimer = timers.setTimeout(function () {
        resizeTimer = 0;
        if (!controller.destroyed) controller.resize();
      }, opts.resizeDebounceMs == null ? RESIZE_DEBOUNCE_MS : opts.resizeDebounceMs);
    };
    if (win && typeof win.addEventListener === "function") {
      win.addEventListener("resize", controller.onResize);
    }

    if (global) global.__hbhAtlasController = controller;
    if (controller.elements.root) controller.elements.root.__hbhAtlasController = controller;

    if (opts.autoplay !== false && opts.paused !== true) {
      state.playing = true;
      controller.apply();
      scheduleFrame();
    } else {
      state.playing = false;
      controller.apply();
    }
    return controller;
  }

  function isInsideClass(node, boundary, className) {
    var current = node;
    while (current && current !== boundary) {
      if (current.classList && typeof current.classList.contains === "function" &&
        current.classList.contains(className)) return true;
      if ((" " + String(current.className || "") + " ").indexOf(" " + className + " ") !== -1) {
        return true;
      }
      current = current.parentNode || null;
    }
    return false;
  }

  function clearTrailNotes(controller) {
    var art = controller.elements && controller.elements.art;
    if (!art || typeof art.querySelectorAll !== "function") return;
    var notes = [];
    try { notes = art.querySelectorAll(".trail-note") || []; } catch (error) { notes = []; }
    for (var i = notes.length - 1; i >= 0; i -= 1) {
      var note = notes[i];
      if (note.parentNode && typeof note.parentNode.removeChild === "function") {
        note.parentNode.removeChild(note);
      }
    }
  }

  function renderAtlas(arg1, arg2) {
    var parsed = parseAtlasArgs(arg1, arg2);
    if (!parsed.atlas) {
      throw assertionError("renderAtlas requires atlas data");
    }
    if (!parsed.root || !parsed.doc) {
      var model = buildAtlasModel(parsed.atlas, parsed.opts);
      return renderAtlasHtml(model);
    }
    return mountAtlas(parsed.root, Object.assign({}, parsed.opts, {
      atlas: parsed.atlas,
      document: parsed.doc,
      window: parsed.win
    }));
  }

  function openAtlasPlace(reference, context) {
    return openViewer("place", reference, context);
  }

  function openAtlasCategory(reference, context) {
    return openViewer("category", reference, context);
  }

  function openAtlasWork(work, list, index, placeName, context) {
    if (isObject(work) && work.work) {
      return openViewer("work", work, context);
    }
    return openViewer("work", {
      work: work, list: list, index: index, placeName: placeName
    }, context);
  }

  function openAtlasViewer(src, work, context) {
    if (isObject(src)) return openViewer("scroll", src, context);
    return openViewer("scroll", { src: src, work: work }, context);
  }

  var api = {
    SVG_NS: SVG_NS,
    ATLAS_IMAGE: ATLAS_IMAGE,
    ATLAS_DIM_OPACITY: ATLAS_DIM_OPACITY,
    PLACE_NAMES: PLACE_NAMES,
    CATEGORY_NAMES: CATEGORY_NAMES,
    CARD_SHAPES: CARD_SHAPES,
    FEATURED_TITLES: FEATURED_TITLES,
    YEAR_START: YEAR_START,
    YEAR_END: YEAR_END,
    YEAR_STEP: YEAR_STEP,
    RESIZE_DEBOUNCE_MS: RESIZE_DEBOUNCE_MS,
    ATLAS_CSS: ATLAS_CSS,
    normalizeAtlasSource: normalizeAtlasSource,
    buildAssetIndex: buildAssetIndex,
    resolveWorkImages: resolveWorkImages,
    resolveWorkThumb: resolveWorkThumb,
    isFeaturedWork: isFeaturedWork,
    validateAtlas: validateAtlas,
    buildYearTicks: buildYearTicks,
    buildAtlasModel: buildAtlasModel,
    worksForPlace: worksForPlace,
    sortedCategoryWorks: sortedCategoryWorks,
    ensureStyles: ensureStyles,
    ensureShell: ensureShell,
    mountAtlas: mountAtlas,
    initAtlas: mountAtlas,
    renderAtlas: renderAtlas,
    renderAtlasHtml: renderAtlasHtml,
    openViewer: openViewer,
    openAtlasPlace: openAtlasPlace,
    openAtlasCategory: openAtlasCategory,
    openAtlasWork: openAtlasWork,
    openAtlasViewer: openAtlasViewer,
    closeAtlasModal: closeAtlasModal,
    closeAtlasDetail: closeAtlasDetail,
    closeAtlasViewer: closeAtlasViewer,
    closeAllAtlasModals: closeAllAtlasModals,
    esc: esc
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (global) {
    global.HBHAtlas = api;
    global.HBH = global.HBH || {};
    global.HBH.atlas = api;
    if (typeof global.renderAtlas === "undefined") global.renderAtlas = renderAtlas;
    if (typeof global.openViewer === "undefined") global.openViewer = openViewer;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
