(function (global) {
  "use strict";

  var BASE_WIDTH = 1118;
  var WIDE_MIN = 1118;
  var NARROW_MAX = 900;
  var COL_GAP = 66;
  var SIDE_PADDING = 60;
  var LEFT_WIDTH = 392;
  var PORTRAIT_HEIGHT = 524;
  var FRAME_PADDING = 14;
  var RIGHT_WIDTH = 540;
  var PORTRAIT_OBJECT_POSITION = "center 12%";
  var PORTRAIT_SRC = "../assets/portraits/hbh_portrait.png";
  var PORTRAIT_ALT = "黄宾虹晚年留影";
  var PORTRAIT_CAPTION = "黄宾虹晚年留影";

  var DELAYS = Object.freeze([0.05, 0.12, 0.19, 0.26, 0.34, 0.42, 0.5, 0.6]);
  var ROLES = Object.freeze(["山水画家", "金石学者", "美术史家", "鉴藏家"]);
  var META = Object.freeze([
    Object.freeze({ label: "本名", value: "质 · 字朴存" }),
    Object.freeze({ label: "号", value: "宾虹 · 别署予向、虹叟" }),
    Object.freeze({ label: "画论", value: "五笔七墨" }),
    Object.freeze({ label: "并称", value: "南黄北齐" })
  ]);
  var LAYER_DEFS = Object.freeze([
    Object.freeze({ index: 1, key: "eyebrow", className: "pro-eyebrow", delay: DELAYS[0] }),
    Object.freeze({ index: 2, key: "title", className: "pro-title", delay: DELAYS[1] }),
    Object.freeze({ index: 3, key: "dates", className: "pro-dates", delay: DELAYS[2] }),
    Object.freeze({ index: 4, key: "roles", className: "pro-roles", delay: DELAYS[3] }),
    Object.freeze({ index: 5, key: "meta", className: "pro-meta", delay: DELAYS[4] }),
    Object.freeze({ index: 6, key: "bio", className: "pro-bio", delay: DELAYS[5] }),
    Object.freeze({ index: 7, key: "quote", className: "pro-quote", delay: DELAYS[6] }),
    Object.freeze({ index: 8, key: "actions", className: "pro-actions", delay: DELAYS[7] })
  ]);

  var SEALS = Object.freeze({
    main: Object.freeze({ text: "浑厚华滋", kind: "yang", className: "pro-seal-main" }),
    frame: Object.freeze({ text: "宾虹", kind: "yin", className: "pro-seal-frame" })
  });

  var PROLOGUE_CSS = [
    "#prologue{background:transparent}",
    ".pro-wrap{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding:0 60px;overflow:auto}",
    ".pro-cols{display:flex;align-items:center;justify-content:center;gap:66px;width:1118px;flex:0 0 auto;margin:auto;transform-origin:center center}",
    ".pro-left{position:relative;flex:0 0 392px;width:392px}",
    ".pro-frame{width:392px;height:524px;padding:14px;background:linear-gradient(145deg,#F4F1EA,#E6CFAA 48%,#D8CBAF);box-shadow:0 18px 38px rgba(58,46,34,.28),inset 0 0 0 1px rgba(138,119,87,.35);position:relative}",
    ".pro-frame::after{content:\"\";position:absolute;inset:22px;border:1px solid rgba(90,79,64,.34);pointer-events:none}",
    ".pro-portrait{width:100%;height:100%;overflow:hidden;position:relative;background:radial-gradient(ellipse at 50% 38%,#EFE7D8,#8C7E68 72%,#3A2E22)}",
    ".pro-portrait img{width:100%;height:100%;object-fit:cover;object-position:center 12%;display:block;filter:grayscale(1) sepia(.16) contrast(1.04)}",
    ".pro-portrait::after{content:\"\";position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse at 50% 42%,rgba(35,28,18,0) 48%,rgba(35,28,18,.34) 100%)}",
    ".pro-cap{text-align:center;font-size:11px;color:var(--ink5,#5A4F40);margin-top:8px;letter-spacing:.12em}",
    ".seal{font-family:var(--seal,\"KaiTi\",\"STKaiti\",serif);display:flex;align-items:center;justify-content:center;text-align:center;line-height:1.05;color:#fff;background:var(--red,#9A3B25);box-shadow:inset 0 0 0 2px rgba(255,240,220,.35)}",
    ".pro-seal-main{position:absolute;right:42px;top:44px;width:58px;height:58px;transform:rotate(2deg);font-size:22px;writing-mode:vertical-rl;letter-spacing:.04em;z-index:3}",
    ".pro-seal-frame{position:absolute;right:-13px;bottom:34px;width:52px;height:64px;transform:rotate(-3deg);font-size:17px;writing-mode:vertical-rl;background:transparent;color:var(--red2,#A92B22);border:2px solid var(--red2,#A92B22);box-shadow:none;z-index:3}",
    ".pro-right{width:540px;flex:0 0 540px;display:flex;flex-direction:column;gap:14px}",
    ".pro-right>*{opacity:0;transform:translateY(22px);animation:proRise .7s forwards}",
    ".pro-right>*:nth-child(1){animation-delay:0.05s}",
    ".pro-right>*:nth-child(2){animation-delay:0.12s}",
    ".pro-right>*:nth-child(3){animation-delay:0.19s}",
    ".pro-right>*:nth-child(4){animation-delay:0.26s}",
    ".pro-right>*:nth-child(5){animation-delay:0.34s}",
    ".pro-right>*:nth-child(6){animation-delay:0.42s}",
    ".pro-right>*:nth-child(7){animation-delay:0.50s}",
    ".pro-right>*:nth-child(8){animation-delay:0.60s}",
    "@keyframes proRise{to{opacity:1;transform:translateY(0)}}",
    ".pro-eyebrow{font-size:12.5px;letter-spacing:.42em;color:var(--red,#9A3B25);font-weight:700}",
    ".pro-title{margin:0;font-size:88px;line-height:1;letter-spacing:.08em;font-weight:800;color:var(--ink,#15120E)}",
    ".pro-title .red{color:var(--red2,#A92B22)}",
    ".pro-dates{display:flex;align-items:center;gap:16px;font-family:var(--num,Georgia,\"Times New Roman\",serif);font-size:18px;color:var(--ink4,#3A2E22)}",
    ".pro-dates .line{height:1px;width:40px;background:linear-gradient(90deg,var(--red,#9A3B25),transparent)}",
    ".pro-roles{display:flex;flex-wrap:wrap;gap:8px 18px;color:var(--ink4,#3A2E22);font-size:15px;letter-spacing:.08em}",
    ".pro-meta{display:grid;grid-template-columns:1fr 1fr;gap:10px 18px;padding-left:12px;border-left:2px solid var(--red,#9A3B25);font-size:13px;color:var(--ink4,#3A2E22)}",
    ".pro-meta b{color:var(--ink,#15120E)}",
    ".pro-bio{text-align:justify;line-height:1.9;font-size:14px;color:var(--ink4,#3A2E22);margin:0}",
    ".pro-bio em{font-style:normal;color:var(--red,#9A3B25);font-weight:700}",
    ".pro-quote{margin:0;padding-left:14px;border-left:3px solid var(--red,#9A3B25);font-size:16px;line-height:1.8;color:var(--ink3,#221B12)}",
    ".pro-quote small{display:block;text-align:right;color:var(--ink5,#5A4F40);font-size:12px;margin-top:4px}",
    ".pro-actions{display:flex;align-items:center;flex-wrap:wrap;gap:18px}",
    ".btn-red{border:0;background:var(--red,#9A3B25);color:#fff;padding:12px 24px;border-radius:2px;font-size:16px;letter-spacing:.08em;box-shadow:0 6px 16px rgba(154,59,37,.28);cursor:pointer;font-family:var(--serif,\"Noto Serif SC\",\"Source Han Serif SC\",\"Songti SC\",\"SimSun\",serif)}",
    ".pro-hint{font-size:12px;color:var(--ink5,#5A4F40)}",
    "@media(prefers-reduced-motion:reduce){.pro-right>*{opacity:1;transform:none;animation:none}}",
    "@media(max-width:900px){.pro-wrap{align-items:center;justify-content:center;padding:28px 22px;overflow:auto}.pro-cols{flex-direction:column;gap:28px;width:100%;zoom:1!important}.pro-left,.pro-right{flex:0 0 auto;width:min(540px,100%)}.pro-left{width:min(392px,100%)}.pro-frame{width:min(392px,100%);height:auto;aspect-ratio:392/524}.pro-title{font-size:64px}}"
  ].join("\n");

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"]/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;" }[ch];
    });
  }

  function isDocLike(value) {
    return !!value && typeof value === "object" &&
      typeof value.querySelector === "function" &&
      typeof value.createElement === "function";
  }

  function isElementLike(value) {
    return !!value && typeof value === "object" &&
      value.nodeType === 1 && typeof value.querySelector === "function";
  }

  function hasOwn(obj, key) {
    return Object.prototype.hasOwnProperty.call(obj, key);
  }

  function isRenderOptions(value) {
    if (!value || typeof value !== "object" || Array.isArray(value)) return false;
    var keys = ["document", "root", "overview", "data", "assets", "width", "height",
      "bind", "state", "button", "keyTarget", "navigate", "onOpenMap", "onNavigate"];
    for (var i = 0; i < keys.length; i += 1) {
      if (hasOwn(value, keys[i])) return true;
    }
    return false;
  }

  function isOverviewLike(value) {
    if (!value || typeof value !== "object" || Array.isArray(value)) return false;
    return hasOwn(value, "meta") || hasOwn(value, "timeline") ||
      hasOwn(value, "circles") || hasOwn(value, "sources") || hasOwn(value, "topics");
  }

  function normalizeOverview(value, opts) {
    var candidate = value;
    if (!candidate && opts) candidate = opts.overview || opts.data;
    if (!candidate && global) candidate = global.HBH_OVERVIEW;
    if (candidate && typeof candidate === "object" && !isOverviewLike(candidate)) {
      if (isOverviewLike(candidate.overview)) candidate = candidate.overview;
      else if (isOverviewLike(candidate.HBH_OVERVIEW)) candidate = candidate.HBH_OVERVIEW;
    }
    if (!candidate || typeof candidate !== "object") return {};
    return candidate;
  }

  function resolvePortraitSrc(opts) {
    if (opts && typeof opts.portrait === "string" && opts.portrait) return opts.portrait;
    if (opts && typeof opts.portraitSrc === "string" && opts.portraitSrc) return opts.portraitSrc;
    var assets = opts && opts.assets;
    if (assets && assets.portraits && typeof assets.portraits === "object") {
      var candidates = ["黄宾虹", "person:黄宾虹"];
      for (var i = 0; i < candidates.length; i += 1) {
        var hit = assets.portraits[candidates[i]];
        if (typeof hit === "string" && hit) return hit;
      }
    }
    return PORTRAIT_SRC;
  }

  function layoutPrologue(width, options) {
    var opts = options && typeof options === "object" ? options : {};
    if (width && typeof width === "object") {
      opts = width;
      width = opts.width;
    }
    var doc = opts.document || (typeof document !== "undefined" ? document : null);
    var root = opts.root || null;
    if (typeof root === "string" && doc && doc.querySelector) root = doc.querySelector(root);
    var w = Number(width);
    if (!Number.isFinite(w) || w <= 0) {
      var viewport = doc && doc.defaultView && Number(doc.defaultView.innerWidth);
      if (!Number.isFinite(viewport) || viewport <= 0) {
        viewport = global && Number(global.innerWidth);
      }
      w = Number.isFinite(viewport) && viewport > 0 ? viewport : WIDE_MIN;
    }

    var columns;
    var zoom = 1;
    var mode;
    var breakpoint;
    var scroll;
    if (w > NARROW_MAX && w < WIDE_MIN) {
      columns = 2;
      zoom = w / BASE_WIDTH;
      mode = "dual-zoom";
      breakpoint = "compact";
      scroll = false;
    } else if (w <= NARROW_MAX) {
      columns = 1;
      zoom = 1;
      mode = "single";
      breakpoint = "narrow";
      scroll = true;
    } else {
      columns = 2;
      zoom = 1;
      mode = "dual";
      breakpoint = "wide";
      scroll = false;
    }

    var result = {
      width: w,
      columns: columns,
      columnCount: columns,
      zoom: zoom,
      zoomCss: String(zoom),
      mode: mode,
      breakpoint: breakpoint,
      gap: COL_GAP,
      padding: SIDE_PADDING,
      baseWidth: BASE_WIDTH,
      leftWidth: LEFT_WIDTH,
      portraitHeight: PORTRAIT_HEIGHT,
      rightWidth: RIGHT_WIDTH,
      scroll: scroll
    };

    if (root || doc) {
      var cols = opts.cols || (root && root.querySelector ? root.querySelector(".pro-cols") : null);
      if (!cols && doc && doc.querySelector) cols = doc.querySelector(".pro-cols");
      if (cols) {
        if (!cols.style) cols.style = {};
        cols.style.zoom = result.zoomCss;
        if (typeof cols.setAttribute === "function") {
          cols.setAttribute("data-columns", String(columns));
          cols.setAttribute("data-zoom", result.zoomCss);
          cols.setAttribute("data-layout-mode", mode);
        }
      }
      var wrap = opts.wrap || (root && root.querySelector ? root.querySelector(".pro-wrap") : null);
      if (!wrap && doc && doc.querySelector) wrap = doc.querySelector(".pro-wrap");
      if (wrap) {
        if (!wrap.style) wrap.style = {};
        wrap.style.overflowY = "auto";
        if (typeof wrap.setAttribute === "function") {
          wrap.setAttribute("data-layout-mode", mode);
          wrap.setAttribute("data-scroll", scroll ? "vertical" : "none");
        }
      }
    }
    return result;
  }

  function buildPrologueModel(overview, options) {
    var opts = options && typeof options === "object" ? options : {};
    var ov = normalizeOverview(overview, opts);
    var meta = ov.meta && typeof ov.meta === "object" ? ov.meta : {};
    var metrics = meta.metrics && typeof meta.metrics === "object" ? meta.metrics : {};
    var version = typeof meta.version === "string" ? meta.version : "";
    var layers = LAYER_DEFS.map(function (def) {
      return {
        index: def.index,
        key: def.key,
        className: def.className,
        delay: def.delay
      };
    });
    return {
      overview: ov,
      version: version,
      metrics: {
        persons: Number(metrics.persons) || 0,
        interactions: Number(metrics.interactions) || 0,
        locations: Number(metrics.locations) || 0,
        creations: Number(metrics.creations) || 0,
        topics: Number(metrics.topics) || 0,
        kgEdges: Number(metrics.kgEdges) || 0
      },
      portrait: {
        src: resolvePortraitSrc(opts),
        alt: PORTRAIT_ALT,
        caption: PORTRAIT_CAPTION,
        objectPosition: PORTRAIT_OBJECT_POSITION
      },
      seals: {
        main: {
          text: SEALS.main.text,
          kind: SEALS.main.kind,
          className: SEALS.main.className
        },
        frame: {
          text: SEALS.frame.text,
          kind: SEALS.frame.kind,
          className: SEALS.frame.className
        }
      },
      layers: layers,
      delays: DELAYS.slice(),
      layout: layoutPrologue(opts.width, opts)
    };
  }

  function renderPrologueHtml(model) {
    var m = model || buildPrologueModel({}, {});
    var portrait = m.portrait;
    var seals = m.seals;
    var metrics = m.metrics || {};
    var metaRows = META.map(function (row) {
      return "<div><b>" + esc(row.label) + "</b> " + esc(row.value) + "</div>";
    }).join("");
    var roles = ROLES.map(function (role) {
      return "<span>" + esc(role) + "</span>";
    }).join("");
    var layers = m.layers || LAYER_DEFS;

    var layerHtml = {};
    layerHtml[1] = '<div class="pro-eyebrow" data-layer="1">' + esc("年谱数字人文 · 卷首") + "</div>";
    layerHtml[2] = '<h1 class="pro-title" data-layer="2"><span class="red">' +
      esc("黄") + "</span>" + esc("宾虹") + "</h1>";
    layerHtml[3] = '<div class="pro-dates" data-layer="3"><span>' +
      esc("一八六五 — 一九五五") +
      '</span><span class="line"></span><span>' +
      esc("浙江金华生 · 安徽歙县籍") + "</span></div>";
    layerHtml[4] = '<div class="pro-roles" data-layer="4">' + roles + "</div>";
    layerHtml[5] = '<div class="pro-meta" data-layer="5">' + metaRows + "</div>";
    layerHtml[6] = '<p class="pro-bio" data-layer="6">' +
      esc("黄宾虹（1865—1955），名质，字朴存，号宾虹，浙江金华人，籍贯安徽歙县。中国近现代") +
      "<em>" + esc("山水画一代宗师") + "</em>" +
      esc("，亦精金石、书画鉴定与画史画论。本展厅以") +
      "<em>" + esc("四卷") + "</em>" +
      esc("分述其九十年行迹、实景山水、交游长河与五笔七墨，依年谱真实数据逐项回查原段。") +
      "</p>";
    layerHtml[7] = '<blockquote class="pro-quote" data-layer="7">' +
      esc("中华大地，无山不美，无水不秀。") +
      "<small>" + esc("—— 黄宾虹") + "</small></blockquote>";
    layerHtml[8] = '<div class="pro-actions" data-layer="8">' +
      '<button id="enter-map" class="btn-red" type="button" data-open-map="true">' +
      esc("启卷 入「生命舆图」▸") + "</button>" +
      '<span class="pro-hint">' + esc("或移鼠标至屏幕顶端，择卷而读") + "</span></div>";

    var right = layers.map(function (layer) {
      return layerHtml[layer.index] || "";
    }).join("");

    var dataAttrs = "";
    if (m.version) dataAttrs += ' data-version="' + esc(m.version) + '"';
    if (metrics.persons) dataAttrs += ' data-persons="' + esc(metrics.persons) + '"';
    if (metrics.interactions) dataAttrs += ' data-interactions="' + esc(metrics.interactions) + '"';
    if (metrics.locations) dataAttrs += ' data-locations="' + esc(metrics.locations) + '"';
    if (metrics.creations) dataAttrs += ' data-creations="' + esc(metrics.creations) + '"';
    if (metrics.topics) dataAttrs += ' data-topics="' + esc(metrics.topics) + '"';
    if (metrics.kgEdges) dataAttrs += ' data-kg-edges="' + esc(metrics.kgEdges) + '"';

    var colsAttrs = ' data-columns="' + esc(m.layout.columns) +
      '" data-zoom="' + esc(m.layout.zoomCss) +
      '" data-layout-mode="' + esc(m.layout.mode) + '"';

    return '<div class="pro-wrap" data-layout-mode="' + esc(m.layout.mode) +
      '" data-scroll="' + (m.layout.scroll ? "vertical" : "none") + '"' + dataAttrs + ">" +
      '<div class="pro-cols"' + colsAttrs + ">" +
      '<div class="pro-left">' +
      '<div class="seal pro-seal-main" aria-label="' + esc("阳文印 浑厚华滋") + '">' +
      esc(seals.main.text) + "</div>" +
      '<div class="pro-frame"><div class="pro-portrait">' +
      '<img src="' + esc(portrait.src) + '" alt="' + esc(portrait.alt) + '"' +
      ' style="width:100%;height:100%;object-fit:cover;object-position:' +
      esc(portrait.objectPosition) +
      ';filter:grayscale(1) sepia(.16) contrast(1.04)">' +
      "</div></div>" +
      '<div class="pro-cap">' + esc(portrait.caption) + "</div>" +
      '<div class="seal pro-seal-frame" aria-label="' + esc("阴文印 宾虹") + '">' +
      esc(seals.frame.text) + "</div>" +
      "</div>" +
      '<div class="pro-right">' + right + "</div>" +
      "</div></div>";
  }

  function ensureStyles(doc) {
    if (!doc || !doc.head || typeof doc.getElementById !== "function") return;
    if (doc.getElementById("hbh-prologue-style")) return;
    if (typeof doc.createElement !== "function") return;
    var style = doc.createElement("style");
    style.id = "hbh-prologue-style";
    style.textContent = PROLOGUE_CSS;
    doc.head.appendChild(style);
  }

  function parseRenderArgs(arg1, arg2) {
    var root = null;
    var opts = {};
    var overview = null;
    if (isElementLike(arg1) || isDocLike(arg1)) {
      root = arg1;
      opts = arg2 && typeof arg2 === "object" ? arg2 : {};
    } else if (isRenderOptions(arg1)) {
      opts = arg1;
      overview = arg1.overview || arg1.data || null;
    } else {
      overview = arg1;
      opts = arg2 && typeof arg2 === "object" ? arg2 : {};
    }
    if (!overview) overview = opts.overview || opts.data || null;
    var doc = opts.document || null;
    if (!doc && root) {
      if (isDocLike(root)) doc = root;
      else if (root.ownerDocument) doc = root.ownerDocument;
    }
    if (!doc && typeof document !== "undefined") doc = document;
    if (!root && opts.root) root = opts.root;
    if (typeof root === "string" && doc && doc.querySelector) root = doc.querySelector(root);
    if (!root && doc && doc.querySelector) root = doc.querySelector("#prologue");
    return { root: root, doc: doc, opts: opts, overview: overview };
  }

  function renderPrologue(arg1, arg2) {
    var parsed = parseRenderArgs(arg1, arg2);
    var opts = parsed.opts;
    var doc = parsed.doc;
    var root = parsed.root;
    var model = buildPrologueModel(parsed.overview, opts);
    var html = renderPrologueHtml(model);

    if (!doc || !root || !isElementLike(root)) {
      return html;
    }

    ensureStyles(doc);
    root.innerHTML = html;
    if (typeof root.setAttribute === "function") {
      if (!root.getAttribute || !root.getAttribute("aria-label")) {
        root.setAttribute("aria-label", "卷首序幕");
      }
    }
    var layout = layoutPrologue(opts.width, {
      document: doc,
      root: root
    });
    model.layout = layout;

    var cols = root.querySelector ? root.querySelector(".pro-cols") : null;
    if (cols && cols.setAttribute) {
      cols.setAttribute("data-columns", String(layout.columns));
      cols.setAttribute("data-zoom", layout.zoomCss);
      cols.setAttribute("data-layout-mode", layout.mode);
    }

    var binding = null;
    if (opts.bind !== false) {
      binding = openMap({
        root: root,
        document: doc,
        button: opts.button || null,
        keyTarget: opts.keyTarget || null,
        state: opts.state || null,
        navigate: opts.navigate || null,
        onBeforeOpen: opts.onBeforeOpen || null,
        onOpenMap: opts.onOpenMap || null,
        onNavigate: opts.onNavigate || null,
        getScreen: opts.getScreen || null,
        setHash: opts.setHash || null,
        location: opts.location || null,
        manageDom: opts.manageDom
      });
    }

    var result = {
      root: root,
      element: root,
      container: root,
      html: html,
      model: model,
      layout: layout,
      layers: model.layers,
      portrait: model.portrait,
      seals: model.seals,
      binding: binding,
      openMap: function (mapOptions) {
        return openMap(Object.assign({
          root: root,
          document: doc,
          button: opts.button || null,
          keyTarget: opts.keyTarget || null,
          state: opts.state || null,
          navigate: opts.navigate || null,
          onOpenMap: opts.onOpenMap || null,
          onNavigate: opts.onNavigate || null
        }, mapOptions || {}));
      },
      applyLayout: function (width) {
        var next = layoutPrologue(width, { document: doc, root: root });
        model.layout = next;
        result.layout = next;
        return next;
      },
      destroy: function () {
        if (binding && typeof binding.destroy === "function") binding.destroy();
        binding = null;
        result.binding = null;
      },
      toString: function () {
        return html;
      }
    };
    return result;
  }

  function isEditable(target) {
    if (!target || typeof target !== "object") return false;
    var tag = target.tagName ? String(target.tagName).toUpperCase() : "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
    if (target.isContentEditable === true) return true;
    if (typeof target.getAttribute === "function") {
      var editable = target.getAttribute("contenteditable");
      if (editable === "" || editable === "true" || editable === "plaintext-only") return true;
    }
    if (typeof target.closest === "function") {
      var holder = target.closest("[contenteditable]");
      if (holder) {
        var value = holder.getAttribute ? holder.getAttribute("contenteditable") : null;
        if (value === "" || value === "true" || value === "plaintext-only") return true;
        if (value == null) return true;
      }
    }
    return false;
  }

  function parseOpenMapArgs(arg1, arg2) {
    var root = null;
    var doc = null;
    var opts = {};
    if (isElementLike(arg1)) {
      root = arg1;
      opts = arg2 && typeof arg2 === "object" ? arg2 : {};
    } else if (isDocLike(arg1)) {
      doc = arg1;
      opts = arg2 && typeof arg2 === "object" ? arg2 : {};
    } else {
      opts = arg1 && typeof arg1 === "object" ? arg1 : {};
    }
    if (!root && opts.root) root = opts.root;
    if (typeof root === "string") {
      if (!doc) {
        doc = opts.document || (typeof document !== "undefined" ? document : null);
      }
      if (doc && doc.querySelector) root = doc.querySelector(root);
    }
    if (!doc) {
      doc = opts.document || (root && root.ownerDocument) || null;
      if (!doc && typeof document !== "undefined") doc = document;
    }
    if (!root && doc && doc.querySelector) {
      root = doc.querySelector("#prologue");
    }
    return { root: root, doc: doc, opts: opts };
  }

  function openMap(arg1, arg2) {
    var parsed = parseOpenMapArgs(arg1, arg2);
    var root = parsed.root;
    var doc = parsed.doc;
    var opts = parsed.opts;

    var button = opts.button || null;
    if (typeof button === "string" && doc && doc.querySelector) {
      button = doc.querySelector(button);
    }
    if (button && !isElementLike(button) && typeof button.addEventListener !== "function") {
      button = null;
    }
    if (!button && root && root.querySelector) {
      button = root.querySelector("#enter-map") ||
        root.querySelector("[data-open-map]") ||
        root.querySelector(".btn-red");
    }
    if (!button && doc && doc.querySelector) {
      button = doc.querySelector("#enter-map") || doc.querySelector("[data-open-map]");
    }

    var keyTarget = opts.keyTarget || null;
    if (!keyTarget) {
      keyTarget = (doc && doc.defaultView) || doc || global || null;
    }
    if (keyTarget && typeof keyTarget.addEventListener !== "function") keyTarget = null;

    var state = opts.state || null;

    function currentScreen() {
      if (typeof opts.getScreen === "function") return opts.getScreen();
      if (state && typeof state.screen === "string") return state.screen;
      if (root && root.classList && typeof root.classList.contains === "function") {
        if (root.id === "prologue" && (root.classList.contains("active") ||
            !root.classList.contains("screen"))) {
          return "prologue";
        }
      }
      if (doc && typeof doc.querySelector === "function") {
        var active = doc.querySelector(".screen.active");
        if (active && active.id) return active.id;
      }
      if (root && root.id && root.classList && root.classList.contains("active")) {
        return root.id;
      }
      if (opts.screen) return opts.screen;
      return "prologue";
    }

    function updateDom() {
      if (opts.manageDom === false) return;
      if (doc && typeof doc.querySelectorAll === "function") {
        var screens = doc.querySelectorAll(".screen");
        if (screens) {
          for (var i = 0; i < screens.length; i += 1) {
            var screen = screens[i];
            if (!screen || !screen.classList) continue;
            if (screen.id === "map") {
              if (typeof screen.classList.add === "function") screen.classList.add("active");
              else screen.classList.toggle("active", true);
            } else {
              if (typeof screen.classList.remove === "function") screen.classList.remove("active");
              else screen.classList.toggle("active", false);
            }
            if (typeof screen.setAttribute === "function") {
              screen.setAttribute("aria-hidden", screen.id === "map" ? "false" : "true");
            }
          }
        }
      }
      if (state && typeof state === "object") state.screen = "map";
    }

    function updateHash() {
      if (typeof opts.setHash === "function") {
        opts.setHash("#map");
        return;
      }
      var loc = opts.location || null;
      if (!loc && doc && doc.defaultView && doc.defaultView.location) {
        loc = doc.defaultView.location;
      }
      if (!loc && typeof location !== "undefined") loc = location;
      if (loc) {
        try {
          if (loc.hash !== "#map") loc.hash = "#map";
        } catch (error) {
          // ignore read-only location shims
        }
      }
    }

    function enterMap(source) {
      var detail = {
        screen: "map",
        hash: "#map",
        source: source || "api",
        opened: true
      };
      if (typeof opts.onBeforeOpen === "function") {
        var allowed = opts.onBeforeOpen(detail);
        if (allowed === false) {
          detail.opened = false;
          return detail;
        }
      }
      updateDom();
      if (typeof opts.navigate === "function") {
        opts.navigate("map", detail);
      } else {
        updateHash();
      }
      if (typeof opts.onNavigate === "function") opts.onNavigate(detail);
      if (typeof opts.onOpenMap === "function") opts.onOpenMap(detail);
      return detail;
    }

    function clickHandler(event) {
      if (event && typeof event.preventDefault === "function") event.preventDefault();
      return enterMap("click");
    }

    function keyHandler(event) {
      if (!event || event.key !== "Enter") return false;
      if (event.isComposing === true || event.keyCode === 229) return false;
      if (isEditable(event.target)) return false;
      if (currentScreen() !== "prologue") return false;
      if (typeof event.preventDefault === "function") event.preventDefault();
      enterMap("key");
      return true;
    }

    var previous = button && button.__hbhOpenMapBinding;
    if (previous && typeof previous.destroy === "function") previous.destroy();

    if (button && typeof button.addEventListener === "function") {
      button.addEventListener("click", clickHandler);
    }
    if (keyTarget && typeof keyTarget.addEventListener === "function") {
      keyTarget.addEventListener("keydown", keyHandler, true);
    }

    var binding = {
      root: root,
      document: doc,
      button: button,
      keyTarget: keyTarget,
      clickHandler: clickHandler,
      keyHandler: keyHandler,
      open: enterMap,
      openMap: enterMap,
      handleKey: keyHandler,
      currentScreen: currentScreen,
      destroy: function () {
        if (button && typeof button.removeEventListener === "function") {
          button.removeEventListener("click", clickHandler);
        }
        if (keyTarget && typeof keyTarget.removeEventListener === "function") {
          keyTarget.removeEventListener("keydown", keyHandler, true);
        }
        if (button && button.__hbhOpenMapBinding === binding) {
          button.__hbhOpenMapBinding = null;
        }
      }
    };
    if (button) button.__hbhOpenMapBinding = binding;
    return binding;
  }

  var api = {
    BASE_WIDTH: BASE_WIDTH,
    WIDE_MIN: WIDE_MIN,
    NARROW_MAX: NARROW_MAX,
    COL_GAP: COL_GAP,
    SIDE_PADDING: SIDE_PADDING,
    LEFT_WIDTH: LEFT_WIDTH,
    PORTRAIT_HEIGHT: PORTRAIT_HEIGHT,
    FRAME_PADDING: FRAME_PADDING,
    RIGHT_WIDTH: RIGHT_WIDTH,
    PORTRAIT_OBJECT_POSITION: PORTRAIT_OBJECT_POSITION,
    PORTRAIT_SRC: PORTRAIT_SRC,
    DELAYS: DELAYS,
    ROLES: ROLES,
    META: META,
    LAYERS: LAYER_DEFS,
    SEALS: SEALS,
    PROLOGUE_CSS: PROLOGUE_CSS,
    layoutPrologue: layoutPrologue,
    buildPrologueModel: buildPrologueModel,
    renderPrologueHtml: renderPrologueHtml,
    renderPrologue: renderPrologue,
    openMap: openMap,
    isEditable: isEditable
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
  if (global) {
    global.HBH_Prologue = global.HBH_Prologue || api;
    global.HBHPrologue = global.HBHPrologue || api;
    if (typeof global.renderPrologue === "undefined") global.renderPrologue = renderPrologue;
    if (typeof global.openMap === "undefined") global.openMap = openMap;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
