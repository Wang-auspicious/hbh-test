"""REQ-29 visual acceptance: ten rendered states across two viewports.

The module exposes the independent snapshot validator ``assert_rendered`` and
the archive-key validator ``assert_visual_coverage``.  ``run_visual_suite``
drives the real local entry in one isolated headless browser and measures
geometry, contrast, SVG endpoints, screenshot pixels and canvas pixels for the
frozen V01..V10 states at 1440x900 and 1100x800.
"""

import sys

sys.dont_write_bytecode = True

from contextlib import contextmanager
import functools
import http.server
import json
import math
import os
from pathlib import Path
import shutil
import tempfile
import threading
import zlib

ROOT = Path(__file__).resolve().parents[1]
ENTRY_REL = "web/index.html"

VIEW_IDS = ("V01", "V02", "V03", "V04", "V05", "V06", "V07", "V08", "V09", "V10")
VIEWPORTS = {
    "1440x900": (1440, 900),
    "1100x800": (1100, 800),
}
EXPECTED_STATES = {
    "V01": "prologue",
    "V02": "map_play",
    "V03": "map_city_events",
    "V04": "atlas_full",
    "V05": "atlas_huangshan_viewer",
    "V06": "river_theme",
    "V07": "river_life_48",
    "V08": "river_zhang_shanzi",
    "V09": "brush_six_columns",
    "V10": "assistant_badges",
}
EXPECTED_SCREENS = {
    "V01": "prologue",
    "V02": "map",
    "V03": "map",
    "V04": "atlas",
    "V05": "atlas",
    "V06": "river",
    "V07": "river",
    "V08": "river",
    "V09": "brush",
    "V10": "prologue",
}
COVERAGE_TIMEOUT_MS = 30000


class VisualValidationError(AssertionError):
    """AssertionError subclass carrying the frozen validator error code."""

    code = "ERR_ASSERTION"

    def __init__(self, message):
        super().__init__(message)
        self.code = "ERR_ASSERTION"


def _require(condition, message):
    if not condition:
        raise VisualValidationError(message)


def _prepare_playwright_node():
    try:
        import playwright
    except ImportError:
        return
    driver_node = Path(playwright.__file__).resolve().parent / "driver" / "node.exe"
    if driver_node.is_file():
        return
    node = shutil.which("node")
    if node:
        os.environ.setdefault("PLAYWRIGHT_NODEJS_PATH", node)


def _launch_browser(playwright):
    args = [
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-networking",
        "--disable-component-update",
        "--disable-sync",
        "--metrics-recording-only",
    ]
    try:
        return playwright.chromium.launch(channel="msedge", headless=True, args=args)
    except Exception:
        return playwright.chromium.launch(headless=True, args=args)


def _asset_fallback_root():
    try:
        import subprocess
        completed = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=str(ROOT), check=True, capture_output=True, text=True, timeout=10,
        )
        common_text = completed.stdout.strip()
        if not common_text:
            return None
        common = Path(common_text)
        if not common.is_absolute():
            common = (ROOT / common).resolve()
        else:
            common = common.resolve()
        candidate = common.parent / "assets"
        return candidate if candidate.is_dir() else None
    except (OSError, Exception):
        return None


def _png_dimensions(data):
    _require(isinstance(data, (bytes, bytearray)), "screenshot payload must be bytes")
    _require(len(data) > 24 and bytes(data[:8]) == b"\x89PNG\r\n\x1a\n", "screenshot is not a PNG")
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    return width, height


def _decode_png_rgba(data):
    """Decode an 8-bit RGB/RGBA non-interlaced PNG into sampled pixels."""
    width, height = _png_dimensions(data)
    bit_depth = data[24]
    color_type = data[25]
    interlace = data[28]
    _require(bit_depth == 8 and color_type in (2, 6) and interlace == 0,
             "unsupported screenshot PNG format")
    channels = 4 if color_type == 6 else 3
    offset = 8
    compressed = bytearray()
    while offset + 8 <= len(data):
        length = int.from_bytes(data[offset:offset + 4], "big")
        kind = bytes(data[offset + 4:offset + 8])
        body_start = offset + 8
        body_end = body_start + length
        if kind == b"IDAT":
            compressed.extend(data[body_start:body_end])
        offset = body_end + 4
    raw = zlib.decompress(bytes(compressed))
    stride = width * channels
    rows = []
    previous = bytearray(stride)
    position = 0
    for _ in range(height):
        filter_type = raw[position]
        position += 1
        row = bytearray(raw[position:position + stride])
        position += stride
        if filter_type == 1:
            for i in range(channels, stride):
                row[i] = (row[i] + row[i - channels]) & 0xFF
        elif filter_type == 2:
            for i in range(stride):
                row[i] = (row[i] + previous[i]) & 0xFF
        elif filter_type == 3:
            for i in range(stride):
                left = row[i - channels] if i >= channels else 0
                row[i] = (row[i] + ((left + previous[i]) >> 1)) & 0xFF
        elif filter_type == 4:
            for i in range(stride):
                left = row[i - channels] if i >= channels else 0
                up = previous[i]
                upper_left = previous[i - channels] if i >= channels else 0
                p = left + up - upper_left
                pa = abs(p - left)
                pb = abs(p - up)
                pc = abs(p - upper_left)
                predictor = left if pa <= pb and pa <= pc else (up if pb <= pc else upper_left)
                row[i] = (row[i] + predictor) & 0xFF
        elif filter_type != 0:
            raise VisualValidationError("unsupported PNG filter %s" % filter_type)
        rows.append(row)
        previous = row
    return width, height, channels, rows


def _pixel_summary(data, expected_width, expected_height):
    width, height = _png_dimensions(data)
    _require(width == expected_width and height == expected_height,
             "screenshot dimensions %dx%d != expected %dx%d"
             % (width, height, expected_width, expected_height))
    step_x = max(1, width // 180)
    step_y = max(1, height // 120)
    rows = None
    channels = 4
    rgb_image = None
    try:
        from PIL import Image
        import io
        with Image.open(io.BytesIO(data)) as image:
            rgb_image = image.convert("RGB").copy()
    except Exception:
        rgb_image = None
        _width, _height, channels, rows = _decode_png_rgba(data)
    luminance_sum = 0.0
    luminance_sq = 0.0
    samples = 0
    unique = set()
    dark = 0
    white = 0
    for y in range(0, height, step_y):
        row = rows[y] if rows is not None else None
        for x in range(0, width, step_x):
            if rgb_image is not None:
                r, g, b = rgb_image.getpixel((x, y))
            else:
                index = x * channels
                r = row[index]
                g = row[index + 1]
                b = row[index + 2]
            lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
            luminance_sum += lum
            luminance_sq += lum * lum
            samples += 1
            unique.add((r >> 4, g >> 4, b >> 4))
            if lum < 0.2:
                dark += 1
            if r >= 248 and g >= 248 and b >= 248:
                white += 1
    mean = luminance_sum / max(1, samples)
    variance = luminance_sq / max(1, samples) - mean * mean
    stddev = math.sqrt(max(0.0, variance))
    edge_white_bands = 0
    for y in (0, height - 1):
        row = rows[y] if rows is not None else None
        pure = 0
        checks = 0
        for x in range(0, width, max(1, width // 200)):
            if rgb_image is not None:
                r, g, b = rgb_image.getpixel((x, y))
            else:
                index = x * channels
                r = row[index]
                g = row[index + 1]
                b = row[index + 2]
            if r >= 250 and g >= 250 and b >= 250:
                pure += 1
            checks += 1
        if checks and pure / checks > 0.92:
            edge_white_bands += 1
    for x in (0, width - 1):
        pure = 0
        checks = 0
        for y in range(0, height, max(1, height // 200)):
            if rgb_image is not None:
                r, g, b = rgb_image.getpixel((x, y))
            else:
                row = rows[y]
                index = x * channels
                r = row[index]
                g = row[index + 1]
                b = row[index + 2]
            if r >= 250 and g >= 250 and b >= 250:
                pure += 1
            checks += 1
        if checks and pure / checks > 0.92:
            edge_white_bands += 1
    return {
        "width": width,
        "height": height,
        "bytes": len(data),
        "nonblank": len(unique) >= 24 and stddev > 0.015,
        "unique_buckets": len(unique),
        "mean_luminance": round(mean, 4),
        "stddev_luminance": round(stddev, 4),
        "dark_ratio": round(dark / max(1, samples), 4),
        "white_ratio": round(white / max(1, samples), 4),
        "edge_white_bands": edge_white_bands,
    }


_COLLECT_JS = r"""
(viewId) => {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const SVG_NS = "http://www.w3.org/2000/svg";
  const toNumber = (value) => {
    const n = Number(value);
    return Number.isFinite(n) ? n : NaN;
  };
  const visible = (el) => {
    if (!el) return false;
    const style = getComputedStyle(el);
    if (!style || style.display === "none" || style.visibility === "hidden") return false;
    if (Number(style.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0.2 && r.height > 0.2;
  };
  const rectOf = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return {
      left: r.left, top: r.top, right: r.right, bottom: r.bottom,
      width: r.width, height: r.height
    };
  };
  const labelOf = (el) => {
    if (!el) return "missing";
    const id = el.id ? "#" + el.id : "";
    const cls = el.className && typeof el.className === "string"
      ? "." + el.className.trim().split(/\s+/).slice(0, 2).join(".")
      : "";
    const text = (el.textContent || "").trim().replace(/\s+/g, " ").slice(0, 18);
    return (el.tagName || "node").toLowerCase() + id + cls + (text ? "[" + text + "]" : "");
  };
  const rectsOverlap = (a, b) => {
    const x = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    return { x, y, area: Math.max(0, x) * Math.max(0, y) };
  };
  const collectPairOverlaps = (elements, kind) => {
    const textTags = {
      P: true, SPAN: true, B: true, SMALL: true, EM: true, STRONG: true, LABEL: true
    };
    const rectsFor = (el) => {
      const tag = (el.tagName || "").toUpperCase();
      const useText = textTags[tag] || (el.children.length === 0 && (el.textContent || "").trim());
      if (useText) {
        const range = document.createRange();
        range.selectNodeContents(el);
        const rects = Array.from(range.getClientRects())
          .map((r) => ({ left: r.left, top: r.top, right: r.right, bottom: r.bottom }))
          .filter((r) => r.right - r.left > 0.5 && r.bottom - r.top > 0.5);
        if (rects.length) return rects;
      }
      const r = rectOf(el);
      return r ? [r] : [];
    };
    const rows = elements.filter(visible).map((el) => ({
      el, rects: rectsFor(el), name: labelOf(el)
    }));
    const overlaps = [];
    for (let i = 0; i < rows.length; i += 1) {
      for (let j = i + 1; j < rows.length; j += 1) {
        const a = rows[i];
        const b = rows[j];
        if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
        let best = null;
        for (const ra of a.rects) {
          for (const rb of b.rects) {
            const hit = rectsOverlap(ra, rb);
            if (hit.x > 1.5 && hit.y > 1.5 && hit.area > 2.0 &&
                (!best || hit.area > best.area)) best = hit;
          }
        }
        if (best) {
          overlaps.push({
            kind: kind, a: a.name, b: b.name,
            width: Number(best.x.toFixed(2)), height: Number(best.y.toFixed(2)),
            area: Number(best.area.toFixed(2))
          });
        }
      }
    }
    return overlaps;
  };
  const parseRgba = (value) => {
    if (!value) return null;
    const text = String(value);
    const match = text.match(/rgba?\(([^)]+)\)/i);
    if (!match) return null;
    const parts = match[1].split(/[,\s\/]+/).filter(Boolean).map(Number);
    if (parts.length < 3 || parts.slice(0, 3).some((n) => !Number.isFinite(n))) return null;
    const alpha = parts.length >= 4 && Number.isFinite(parts[3]) ? parts[3] : 1;
    return [parts[0], parts[1], parts[2], alpha];
  };
  const blend = (base, top) => {
    const a = Math.max(0, Math.min(1, top[3]));
    return [
      base[0] * (1 - a) + top[0] * a,
      base[1] * (1 - a) + top[1] * a,
      base[2] * (1 - a) + top[2] * a,
      1
    ];
  };
  const gradientAverage = (image) => {
    const colors = [];
    const re = /rgba?\([^)]+\)/gi;
    let match;
    while ((match = re.exec(image)) !== null) {
      const parsed = parseRgba(match[0]);
      if (parsed) colors.push(parsed);
    }
    if (!colors.length) return null;
    const sum = [0, 0, 0, 0];
    colors.forEach((c) => {
      sum[0] += c[0] * c[3]; sum[1] += c[1] * c[3]; sum[2] += c[2] * c[3];
      sum[3] += c[3];
    });
    const alphaSum = sum[3] || 1;
    return [sum[0] / alphaSum, sum[1] / alphaSum, sum[2] / alphaSum,
      Math.min(1, sum[3] / colors.length)];
  };
  const effectiveBackground = (el) => {
    const chain = [];
    let node = el;
    while (node && node.nodeType === 1) {
      chain.push(node);
      node = node.parentElement;
    }
    chain.reverse();
    let color = [233, 223, 201, 1];
    chain.forEach((item) => {
      const style = getComputedStyle(item);
      const bg = parseRgba(style.backgroundColor);
      if (bg && bg[3] > 0.01) color = blend(color, bg);
      if (style.backgroundImage && style.backgroundImage.includes("gradient")) {
        const size = style.backgroundSize || "";
        const repeat = style.backgroundRepeat || "";
        const pxSizes = (size.match(/[0-9.]+px/g) || []).map((v) => parseFloat(v));
        const tinyNoRepeat = /no-repeat/.test(repeat) && pxSizes.length > 0 &&
          Math.max.apply(null, pxSizes) <= 4;
        if (!tinyNoRepeat) {
          const avg = gradientAverage(style.backgroundImage);
          if (avg && avg[3] > 0.01) color = blend(color, avg);
        }
      }
    });
    return color;
  };
  const foregroundColor = (el) => {
    const style = getComputedStyle(el);
    const isSvg = el.namespaceURI === SVG_NS;
    if (isSvg) {
      const fill = style.fill || el.getAttribute("fill") || "";
      const parsed = parseRgba(fill);
      if (parsed) return parsed;
      if (fill && fill !== "none") {
        const probe = parseRgba(el.getAttribute("fill"));
        if (probe) return probe;
      }
    }
    return parseRgba(style.color) || [21, 18, 14, 1];
  };
  const luminance = (c) => {
    const values = c.slice(0, 3).map((v) => {
      const x = v / 255;
      return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * values[0] + 0.7152 * values[1] + 0.0722 * values[2];
  };
  const contrastRatio = (fg, bg) => {
    const composed = blend(bg, fg);
    const l1 = luminance(composed);
    const l2 = luminance(bg);
    const hi = Math.max(l1, l2);
    const lo = Math.min(l1, l2);
    return (hi + 0.05) / (lo + 0.05);
  };
  const selectAll = (selectors, base) => {
    const root = base || document;
    const out = [];
    const seen = new Set();
    selectors.forEach((selector) => {
      let nodes = [];
      try { nodes = Array.from(root.querySelectorAll(selector)); } catch (error) { nodes = []; }
      nodes.forEach((node) => {
        if (!seen.has(node)) { seen.add(node); out.push(node); }
      });
    });
    return out;
  };
  const viewConfig = {
    V01: {
      screen: "prologue",
      overlapGroups: [
        ["#prologue .pro-title", "#prologue .pro-bio", "#prologue .pro-quote",
         "#prologue .pro-actions", "#prologue .pro-dates", "#prologue .pro-roles",
         "#prologue .pro-meta", "#prologue .pro-cap", "#prologue .pro-eyebrow"],
        ["#prologue .pro-left", "#prologue .pro-right"]
      ],
      clipSelectors: ["#prologue .pro-title", "#prologue .pro-bio", "#prologue .pro-quote",
        "#prologue .pro-actions", "#prologue .pro-dates", "#prologue .pro-meta",
        "#prologue .pro-cap", "#enter-map"],
      boundsSelectors: ["#prologue .pro-wrap", "#prologue .pro-left", "#prologue .pro-right"],
      contrastSelectors: ["#prologue .pro-title", "#prologue .pro-bio", "#prologue .pro-quote",
        "#prologue .pro-eyebrow", "#prologue .pro-dates", "#prologue .pro-roles",
        "#prologue .pro-meta", "#prologue .pro-cap", "#prologue .pro-hint", "#enter-map"],
      pathSelectors: []
    },
    V02: {
      screen: "map",
      overlapGroups: [
        ["#map .map-title", "#map .map-headline", "#map .map-side",
         "#map .map-timeline", "#map .map-pause"]
      ],
      clipSelectors: ["#map .map-title h1", "#map .map-subtitle", "#map .map-side-title",
        "#map .map-year", "#map .map-dates", "#map .map-side .note-body", "#map .map-pause"],
      boundsSelectors: ["#map .map-title", "#map .map-headline", "#map .map-side",
        "#map .map-timeline", "#map .map-pause"],
      contrastSelectors: ["#map .map-title h1", "#map .map-subtitle", "#map .map-eyebrow",
        "#map .map-year", "#map .map-dates", "#map .map-side-title", "#map .map-pause",
        "#map .city-note-body b", "#map .city-note-body span", "#map .map-timeline"],
      pathSelectors: ["#map .route-red", "#map .route-cyan", "#map .route-trail",
        "#map .map-leader"]
    },
    V03: {
      screen: "map",
      overlapGroups: [
        ["#map .map-title", "#map .map-headline", "#map .map-side",
         "#map .map-timeline", "#map .map-pause"],
        ["#map .city-note"]
      ],
      clipSelectors: ["#map .map-side-title", "#map .city-note .city-note-body b",
        "#map .city-note .city-note-body span", "#map .map-detail h2",
        "#map .map-detail .detail-raw", "#map .map-detail .detail-source"],
      boundsSelectors: ["#map .map-title", "#map .map-headline", "#map .map-side",
        "#map .map-timeline", "#map .map-pause"],
      contrastSelectors: ["#map .map-title h1", "#map .map-subtitle", "#map .map-year",
        "#map .map-side-title", "#map .city-note .city-note-year",
        "#map .city-note .city-note-body b", "#map .city-note .city-note-body span",
        "#map .city-note .tag"],
      pathSelectors: ["#map .route-red", "#map .route-cyan", "#map .route-trail",
        "#map .map-leader"]
    },
    V04: {
      screen: "atlas",
      overlapGroups: [
        ["#atlas .atlas-plaque"],
        ["#atlas .atlas-head h2", "#atlas .atlas-guide", "#atlas .atlas-head .seal",
         "#atlas .atlas-plaque", "#atlas .trail-note.show"],
        ["#atlas .atlas-tools", "#atlas .atlas-replay", "#atlas .atlas-plaque"]
      ],
      clipSelectors: ["#atlas .atlas-head h2", "#atlas .atlas-guide", "#atlas .plaque-name",
        "#atlas .atlas-side-head h3", "#atlas .atlas-stats", "#atlas .cat-pill"],
      boundsSelectors: ["#atlas .atlas-head", "#atlas .atlas-side", "#atlas .atlas-tools",
        "#atlas .atlas-replay", "#atlas .atlas-plaque"],
      contrastSelectors: ["#atlas .atlas-head h2", "#atlas .atlas-guide",
        "#atlas .atlas-side-head h3", "#atlas .atlas-stats", "#atlas .cat-pill",
        "#atlas .plaque-name", "#atlas .trail-note.show", "#atlas .atlas-replay"],
      pathSelectors: ["#atlas-lead", "#atlas-ink", "#atlas-trail"]
    },
    V05: {
      screen: "atlas",
      overlapGroups: [
        ["#atlas .atlas-overlay.open .atlas-paper-card h3",
         "#atlas .atlas-overlay.open .atlas-paper-card .panel-meta",
         "#atlas .atlas-overlay.open .atlas-paper-card .panel-desc"],
        ["#atlas .atlas-overlay.open .atlas-paper-panel h3",
         "#atlas .atlas-overlay.open .atlas-paper-panel .panel-meta",
         "#atlas .atlas-overlay.open .atlas-paper-panel .panel-desc"]
      ],
      clipSelectors: ["#atlas .atlas-overlay.open h3", "#atlas .atlas-overlay.open .panel-meta",
        "#atlas .atlas-overlay.open .panel-desc", "#atlas .atlas-overlay.open .panel-src",
        "#atlas .viewer-caption"],
      boundsSelectors: ["#atlas .atlas-overlay.open .atlas-paper-panel",
        "#atlas .atlas-overlay.open .atlas-paper-card",
        "#atlas .atlas-overlay.open .viewer-frame",
        "#atlas #atlas-viewer-img"],
      contrastSelectors: ["#atlas .atlas-overlay.open h3",
        "#atlas .atlas-overlay.open .panel-meta", "#atlas .atlas-overlay.open .panel-desc",
        "#atlas .atlas-overlay.open .panel-src", "#atlas .atlas-overlay.open .aw-list li",
        "#atlas .viewer-caption"],
      pathSelectors: []
    },
    V06: {
      screen: "river",
      overlapGroups: [
        ["#river .p-card"],
        ["#river .river-head", "#river .river-toggle"],
        ["#river .river-legend-item"]
      ],
      clipSelectors: ["#river .river-head h2", "#river .river-sub",
        "#river .p-card .pc-name", "#river .p-card .pc-note",
        "#river .river-side h2", "#river .river-kicker"],
      boundsSelectors: ["#river .river-main", "#river .river-head",
        "#river .river-side", "#river .river-toggle", "#river .p-card"],
      contrastSelectors: ["#river .river-head h2", "#river .river-sub",
        "#river .river-kicker", "#river .p-card .pc-name", "#river .p-card .pc-note",
        "#river .river-band-label", "#river .river-legend-item",
        "#river .river-side h2", "#river .river-side p"],
      pathSelectors: ["#river .river-band", "#river .river-leader"]
    },
    V07: {
      screen: "river",
      overlapGroups: [
        ["#river .sk-node-l .sk-node-label"],
        ["#river .life-badge"]
      ],
      clipSelectors: ["#river .life-name", "#river .river-side h2",
        "#river .river-side p", "#river .river-side h4", "#river .sk-node-label"],
      boundsSelectors: ["#river .river-main", "#river .river-side",
        "#river #river-svg", "#river .river-toggle"],
      contrastSelectors: ["#river .river-side h2", "#river .river-side p",
        "#river .river-side h4", "#river .life-name", "#river .sk-node-label",
        "#river .river-big4", "#river .life-period-label"],
      pathSelectors: ["#river .sk-flow", "#river .life-bar", "#river .life-row"]
    },
    V08: {
      screen: "river",
      overlapGroups: [
        ["#river .dossier-head", "#river .dossier-meta", "#river .dossier-note",
         "#river .year-chart-wrap", "#river #river-back", "#river .river-bars"],
        ["#river .river-dot.selected"]
      ],
      clipSelectors: ["#river .dossier-head h2", "#river .dossier-meta",
        "#river .dossier-note", "#river .dossier-head .dossier-kicker",
        "#river .river-back", "#river .river-bar-row"],
      boundsSelectors: ["#river .river-main", "#river .river-side",
        "#river #river-svg", "#river .river-toggle"],
      contrastSelectors: ["#river .dossier-head h2", "#river .dossier-meta",
        "#river .dossier-note", "#river .dossier-kicker", "#river .river-back",
        "#river .river-bar-row", "#river .year-chart-axis"],
      pathSelectors: ["#river .river-band", "#river .river-leader",
        "#river .year-chart rect"]
    },
    V09: {
      screen: "brush",
      overlapGroups: [
        ["#brush .brush-grid > .b-col"],
        ["#brush .hot"],
        ["#brush .bt-node"],
        ["#brush .seals-pair .seal"]
      ],
      clipSelectors: ["#brush .b1-title", "#brush .b2-bio", "#brush .b2-h",
        "#brush .b3-sub", "#brush .ink-detail", "#brush #pass-copy",
        "#brush .b5-sub", "#brush .b5-note", "#brush .quote-block p",
        "#brush #bt-read", "#brush .bt-node", "#brush .brush-foot"],
      boundsSelectors: ["#brush .brush-grid", "#brush .b-col", "#brush .brush-foot",
        "#brush .brush-time"],
      contrastSelectors: ["#brush .b1-title", "#brush .b2-bio", "#brush .b2-h",
        "#brush .b3-sub", "#brush .ink-detail", "#brush #pass-copy",
        "#brush .b5-sub", "#brush .b5-note", "#brush .quote-block p",
        "#brush #bt-read", "#brush .bt-node", "#brush .brush-foot",
        "#brush #cmp [data-tone]"],
      pathSelectors: ["#brush .stroke-row svg path", "#brush .chp path",
        "#brush .num3 svg path", "#brush .diagram-block svg path"]
    },
    V10: {
      screen: "prologue",
      overlapGroups: [
        ["#chat-win .msg"],
        ["#chat-win header", "#chat-body", "#chat-form"]
      ],
      clipSelectors: ["#chat-win header", "#chat-body .msg",
        "#chat-body .mention", "#chat-form input", "#chat-win #chat-close"],
      boundsSelectors: ["#assistant", "#chat-win", "#chat-win header",
        "#chat-body", "#chat-form"],
      contrastSelectors: ["#chat-win header", "#chat-body .msg", "#chat-body .mention",
        "#chat-form input", "#chat-form button"],
      pathSelectors: []
    }
  };
  const config = viewConfig[viewId] || viewConfig.V01;

  const overlaps = [];
  config.overlapGroups.forEach((selectors, index) => {
    const elements = selectAll(selectors);
    collectPairOverlaps(elements, viewId + "-group-" + index).forEach((row) => overlaps.push(row));
  });

  const clips = [];
  selectAll(config.clipSelectors).forEach((el) => {
    if (!visible(el)) return;
    const ownStyle = getComputedStyle(el);
    const clampStyle = ownStyle.textOverflow === "ellipsis" ||
      (ownStyle.webkitLineClamp && ownStyle.webkitLineClamp !== "none");
    if (!clampStyle) {
      if ((ownStyle.overflowX === "hidden" || ownStyle.overflowX === "clip") &&
          el.scrollWidth > el.clientWidth + 2) {
        clips.push({ kind: "horizontal-text", name: labelOf(el),
          overflow: Number((el.scrollWidth - el.clientWidth).toFixed(2)) });
      }
      if ((ownStyle.overflowY === "hidden" || ownStyle.overflowY === "clip") &&
          el.scrollHeight > el.clientHeight + 2) {
        clips.push({ kind: "vertical-text", name: labelOf(el),
          overflow: Number((el.scrollHeight - el.clientHeight).toFixed(2)) });
      }
    }
    if (clampStyle) return;
    const range = document.createRange();
    range.selectNodeContents(el);
    const rects = Array.from(range.getClientRects()).filter((r) => r.width > 0.5 && r.height > 0.5);
    if (!rects.length) return;
    let ancestor = el.parentElement;
    while (ancestor && ancestor !== document.body && ancestor !== document.documentElement) {
      const style = getComputedStyle(ancestor);
      const ox = style.overflowX;
      const oy = style.overflowY;
      if (ox === "auto" || ox === "scroll" || oy === "auto" || oy === "scroll") break;
      const clippedX = ox === "hidden" || ox === "clip";
      const clippedY = oy === "hidden" || oy === "clip";
      if (clippedX || clippedY) {
        const ar = ancestor.getBoundingClientRect();
        for (const rect of rects) {
          if (clippedX && (rect.left < ar.left - 1.5 || rect.right > ar.right + 1.5)) {
            clips.push({ kind: "range-x", name: labelOf(el), container: labelOf(ancestor),
              overflow: Number(Math.max(ar.left - rect.left, rect.right - ar.right).toFixed(2)) });
            break;
          }
          if (clippedY && (rect.top < ar.top - 1.5 || rect.bottom > ar.bottom + 1.5)) {
            clips.push({ kind: "range-y", name: labelOf(el), container: labelOf(ancestor),
              overflow: Number(Math.max(ar.top - rect.top, rect.bottom - ar.bottom).toFixed(2)) });
            break;
          }
        }
      }
      ancestor = ancestor.parentElement;
    }
  });

  const outOfBounds = [];
  selectAll(config.boundsSelectors).forEach((el) => {
    if (!visible(el)) return;
    const r = rectOf(el);
    const tolerance = 2.0;
    if (r.left < -tolerance || r.top < -tolerance ||
        r.right > vw + tolerance || r.bottom > vh + tolerance) {
      outOfBounds.push({ kind: "viewport-bounds", name: labelOf(el),
        rect: r, viewport: { width: vw, height: vh } });
    }
  });

  const contrastSamples = [];
  const seenContrast = new Set();
  selectAll(config.contrastSelectors).forEach((el) => {
    if (seenContrast.has(el) || !visible(el)) return;
    seenContrast.add(el);
    const text = (el.textContent || "").trim();
    if (!text) return;
    const style = getComputedStyle(el);
    const fontSize = parseFloat(style.fontSize) || 12;
    const fontWeightRaw = style.fontWeight || "400";
    const fontWeight = fontWeightRaw === "bold" ? 700 : Number(fontWeightRaw) || 400;
    const large = fontSize >= 24 || (fontSize >= 18.66 && fontWeight >= 700);
    const required = 3.0;
    const fg = foregroundColor(el);
    const bg = effectiveBackground(el);
    const ratio = contrastRatio(fg, bg);
    contrastSamples.push({
      name: labelOf(el),
      ratio: Number(ratio.toFixed(3)),
      required: required,
      foreground: fg.map((v) => Math.round(v)),
      background: bg.map((v) => Math.round(v))
    });
  });

  const pathItems = [];
  const svgPaths = [];
  selectAll(config.pathSelectors).forEach((el) => {
    if (!visible(el)) return;
    const tag = (el.tagName || "").toLowerCase();
    if (tag === "line") {
      const x1 = toNumber(el.getAttribute("x1"));
      const y1 = toNumber(el.getAttribute("y1"));
      const x2 = toNumber(el.getAttribute("x2"));
      const y2 = toNumber(el.getAttribute("y2"));
      const length = Math.hypot(x2 - x1, y2 - y1);
      const finite = [x1, y1, x2, y2].every(Number.isFinite);
      const r = el.getBoundingClientRect();
      const within = finite && length > 0 &&
        r.left >= -3 && r.top >= -3 && r.right <= vw + 3 && r.bottom <= vh + 3;
      svgPaths.push({ name: labelOf(el), tag: tag, length: Number(length.toFixed(2)),
        finite: finite, nonempty: length > 0, within: within });
      return;
    }
    if (tag !== "path") return;
    const d = el.getAttribute("d") || "";
    let length = 0;
    let finite = d.length > 0 && !/NaN|undefined|Infinity/i.test(d);
    let points = [];
    try {
      length = typeof el.getTotalLength === "function" ? el.getTotalLength() : 0;
      if (finite && Number.isFinite(length) && length > 0) {
        const ctm = el.getScreenCTM();
        if (ctm) {
          const start = el.getPointAtLength(0).matrixTransform(ctm);
          const end = el.getPointAtLength(length).matrixTransform(ctm);
          points = [start, end];
          finite = [start.x, start.y, end.x, end.y].every(Number.isFinite);
        }
      }
    } catch (error) {
      finite = false;
      points = [];
    }
    const ownerSvg = el.ownerSVGElement || (el.closest ? el.closest("svg") : null);
    const svgRect = ownerSvg ? ownerSvg.getBoundingClientRect() : { left: 0, top: 0, right: vw, bottom: vh };
    const within = finite && points.length === 2 &&
      points.every((p) => p.x >= svgRect.left - 3 && p.y >= svgRect.top - 3 &&
        p.x <= svgRect.right + 3 && p.y <= svgRect.bottom + 3);
    svgPaths.push({ name: labelOf(el), tag: tag, length: Number(length.toFixed(2)),
      finite: finite, nonempty: length > 0.1, within: within });
  });

  const endpointItems = [];
  const pushEndpoint = (name, start, expected, tolerance) => {
    const finite = start.concat(expected).every(Number.isFinite);
    const error = finite ? Math.hypot(start[0] - expected[0], start[1] - expected[1]) : NaN;
    endpointItems.push({
      name: name,
      start: start.map((v) => Number(v.toFixed(3))),
      expected: expected.map((v) => Number(v.toFixed(3))),
      error: Number.isFinite(error) ? Number(error.toFixed(3)) : None_placeholder,
      tolerance: tolerance
    });
  };
  if (viewId === "V02" || viewId === "V03") {
    const dotsByIndex = new Map();
    document.querySelectorAll("#map .map-leader-dot").forEach((dot) => {
      dotsByIndex.set(dot.getAttribute("data-index"), dot);
    });
    document.querySelectorAll("#map .map-leader").forEach((path) => {
      let end = null;
      try {
        const ctm = path.getScreenCTM();
        const point = path.getPointAtLength(0).matrixTransform(ctm);
        end = [point.x, point.y];
      } catch (error) { end = [NaN, NaN]; }
      const dot = dotsByIndex.get(path.getAttribute("data-index"));
      if (dot) {
        const cx = toNumber(dot.getAttribute("cx"));
        const cy = toNumber(dot.getAttribute("cy"));
        const ctm = dot.getScreenCTM();
        const p = ctm ? { x: ctm.a * cx + ctm.c * cy + ctm.e, y: ctm.b * cx + ctm.d * cy + ctm.f }
          : { x: cx, y: cy };
        pushEndpoint(path.getAttribute("data-city") || "map-leader", end, [p.x, p.y], 1.5);
      }
    });
  }
  if (viewId === "V04") {
    const anchors = new Map();
    document.querySelectorAll("#atlas .atlas-anchor").forEach((anchor) => {
      anchors.set(anchor.getAttribute("data-name"), anchor);
    });
    document.querySelectorAll("#atlas .atlas-leader").forEach((leader) => {
      const name = leader.getAttribute("data-name") || "atlas-leader";
      const anchor = anchors.get(name);
      if (!anchor) return;
      const x1 = toNumber(leader.getAttribute("x1"));
      const y1 = toNumber(leader.getAttribute("y1"));
      const x2 = toNumber(leader.getAttribute("x2"));
      const y2 = toNumber(leader.getAttribute("y2"));
      const cx = toNumber(anchor.getAttribute("cx"));
      const cy = toNumber(anchor.getAttribute("cy"));
      pushEndpoint(name + ":top", [x1, y1], [cx, y1], 1.5);
      pushEndpoint(name + ":bottom", [x2, y2], [cx, cy], 1.5);
    });
  }
  if (viewId === "V06" || viewId === "V08") {
    const dots = new Map();
    document.querySelectorAll("#river .river-dot").forEach((dot) => {
      dots.set(dot.getAttribute("data-person-id"), dot);
    });
    document.querySelectorAll("#river .river-leader").forEach((line) => {
      const id = line.getAttribute("data-person-id") || "";
      const dot = dots.get(id);
      if (!dot) return;
      const cx = toNumber(dot.getAttribute("cx"));
      const cy = toNumber(dot.getAttribute("cy"));
      const x2 = toNumber(line.getAttribute("x2"));
      const y2 = toNumber(line.getAttribute("y2"));
      pushEndpoint("river-leader:" + id, [x2, y2], [cx, cy], 1.5);
    });
  }

  const allText = (document.body && document.body.innerText) ? document.body.innerText : "";
  const garbled = [];
  const bannedTokens = ["??", "NaN", "undefined", "[object Object]", "\uFFFD"];
  bannedTokens.forEach((token) => {
    if (allText.includes(token)) garbled.push(token);
  });

  const brokenImages = [];
  const images = Array.from(document.images || []);
  const actuallyShown = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width <= 0.5 || r.height <= 0.5) return false;
    if (r.right <= 0 || r.bottom <= 0 || r.left >= vw || r.top >= vh) return false;
    let parent = el.parentElement;
    while (parent && parent !== document.body) {
      const ps = getComputedStyle(parent);
      const clip = (value) => value === "hidden" || value === "clip" ||
        value === "auto" || value === "scroll";
      if (clip(ps.overflowX) || clip(ps.overflowY)) {
        const pr = parent.getBoundingClientRect();
        if (r.right <= pr.left || r.left >= pr.right || r.bottom <= pr.top || r.top >= pr.bottom) {
          return false;
        }
      }
      parent = parent.parentElement;
    }
    return true;
  };
  images.forEach((img) => {
    if (!img.complete || img.naturalWidth === 0) {
      const src = img.getAttribute("src") || "";
      if (!src) return;
      if (img.getAttribute("loading") === "lazy") {
        if (!img.complete) return;
        if (!actuallyShown(img)) return;
      }
      brokenImages.push({
        src: src,
        alt: img.getAttribute("alt") || "",
        complete: Boolean(img.complete),
        naturalWidth: Number(img.naturalWidth || 0)
      });
    }
  });

  const visibleElements = Array.from(document.querySelectorAll("body *")).filter(visible);
  const kpiCards = visibleElements.filter((el) => {
    const token = ((el.id || "") + " " + (typeof el.className === "string" ? el.className : "")).toLowerCase();
    return /(^|[\s_-])(kpi|metric-card|stat-card|dashboard-shell|admin-shell|generic-shell|kanban)([\s_-]|$)/.test(token);
  }).map(labelOf);
  const leftColorBars = visibleElements.filter((el) => {
    const token = ((el.id || "") + " " + (typeof el.className === "string" ? el.className : "")).toLowerCase();
    if (/(callout|alert-box|notice-box|left-bar|color-bar|tip-card|left-stripe)/.test(token)) return true;
    const style = getComputedStyle(el);
    const width = parseFloat(style.borderLeftWidth) || 0;
    if (width < 3) return false;
    const color = parseRgba(style.borderLeftColor);
    if (!color || color[3] < 0.6) return false;
    const max = Math.max(color[0], color[1], color[2]);
    const min = Math.min(color[0], color[1], color[2]);
    const saturated = max - min > 55;
    const blocky = parseFloat(style.paddingLeft) >= 8 &&
      (style.backgroundColor !== "rgba(0, 0, 0, 0)" && style.backgroundColor !== "transparent");
    return saturated && blocky;
  }).map(labelOf);
  const bluePurpleGradient = [];
  const neonGlow = [];
  visibleElements.forEach((el) => {
    const style = getComputedStyle(el);
    const image = style.backgroundImage || "";
    if (image.includes("gradient")) {
      const colors = [];
      const re = /rgba?\([^)]+\)/gi;
      let match;
      while ((match = re.exec(image)) !== null) {
        const c = parseRgba(match[0]);
        if (c) colors.push(c);
      }
      const bad = colors.some((c) => {
        const [r, g, b, a] = c;
        if (a < 0.2) return false;
        const blueDominant = b > r + 28 && b > g + 8 && b > 115;
        const purple = r > 85 && b > 125 && b > g + 35 && r > g + 18;
        return blueDominant || purple;
      });
      if (bad) bluePurpleGradient.push(labelOf(el));
    }
    const shadow = style.boxShadow || style.textShadow || "";
    if (shadow && shadow !== "none") {
      const re = /rgba?\([^)]+\)/gi;
      let match;
      while ((match = re.exec(shadow)) !== null) {
        const c = parseRgba(match[0]);
        if (!c || c[3] < 0.4) continue;
        const [r, g, b] = c;
        const bright = Math.max(r, g, b) > 150;
        const cool = b > r + 35 || g > r + 35 || (r > 100 && b > 140 && b > g + 25);
        if (bright && cool) {
          neonGlow.push(labelOf(el));
          break;
        }
      }
    }
  });

  const active = document.querySelector(".screen.active");
  const stateFacts = {
    active_screen: active ? active.id : "",
    active_screen_count: document.querySelectorAll(".screen.active").length,
    hash: location.hash,
    viewport: { width: vw, height: vh },
    title: document.title,
    doc_scroll_height: document.documentElement.scrollHeight,
    nav_active: Array.from(document.querySelectorAll("#hbh-nav [data-go].active"))
      .map((el) => el.getAttribute("data-go"))
  };

  if (viewId === "V01") {
    const cols = document.querySelector("#prologue .pro-cols");
    const wrap = document.querySelector("#prologue .pro-wrap");
    const title = document.querySelector("#prologue .pro-title");
    stateFacts.layers = document.querySelectorAll("#prologue [data-layer]").length;
    stateFacts.columns = cols ? cols.getAttribute("data-columns") : "";
    stateFacts.zoom = cols ? Number(cols.getAttribute("data-zoom")) : NaN;
    stateFacts.layout_mode = wrap ? wrap.getAttribute("data-layout-mode") : "";
    stateFacts.enter_button = Boolean(document.querySelector("#enter-map"));
    stateFacts.title_present = Boolean(title && title.textContent.trim());
  }
  if (viewId === "V02" || viewId === "V03") {
    const map = document.getElementById("map");
    const mapRect = map ? map.getBoundingClientRect() : null;
    const title = document.querySelector("#map .map-title");
    const titleRect = title ? title.getBoundingClientRect() : null;
    const titleStyle = title ? getComputedStyle(title) : null;
    const base = document.querySelector("#map .base-map, #map .map-base, #map img");
    const baseRect = base ? base.getBoundingClientRect() : null;
    const timeline = document.querySelector("#map .map-timeline");
    const side = document.querySelector("#map .map-side");
    const ctrl = map && map.__mapController;
    const snap = ctrl && typeof ctrl.getSnapshot === "function" ? ctrl.getSnapshot() : {};
    stateFacts.map_full_bleed = Boolean(mapRect && Math.abs(mapRect.width - vw) <= 1 &&
      Math.abs(mapRect.height - vh) <= 1);
    stateFacts.map_title_inside = Boolean(titleRect && mapRect &&
      titleRect.left >= mapRect.left - 0.5 && titleRect.top >= mapRect.top - 0.5 &&
      titleRect.right <= mapRect.right + 0.5 && titleRect.bottom <= mapRect.bottom + 0.5);
    stateFacts.map_title_transparent = Boolean(titleStyle && titleStyle.backgroundColor === "rgba(0, 0, 0, 0)" &&
      (!titleStyle.backgroundImage || titleStyle.backgroundImage === "none"));
    stateFacts.base_map_covers = Boolean(baseRect && baseRect.left <= 2 &&
      baseRect.top <= 2 && baseRect.right >= (vw - 340) - 2 && baseRect.bottom >= vh - 2);
    stateFacts.cities = document.querySelectorAll("#map .city").length;
    const cityNames = Array.from(document.querySelectorAll("#map .city"))
      .map((g) => g.getAttribute("data-city") || "");
    stateFacts.city_names = cityNames;
    let importantCount = 0;
    if (window.HBHMapRoutes && typeof window.HBHMapRoutes.buildCities === "function") {
      const built = window.HBHMapRoutes.buildCities(window.LIFE_JOURNEY || {}, {
        year: Number(snap.year || 1865)
      });
      const names = new Set((built.cities || []).filter((c) => c.important).map((c) => c.name));
      importantCount = cityNames.filter((name) => names.has(name)).length;
      stateFacts.important_city_names = Array.from(names);
    }
    stateFacts.important_cities = importantCount;
    stateFacts.routes_red = document.querySelectorAll("#map .route-red").length;
    stateFacts.routes_cyan = document.querySelectorAll("#map .route-cyan").length;
    stateFacts.leaders_count = document.querySelectorAll("#map .map-leader").length;
    stateFacts.notes_count = document.querySelectorAll("#map .note").length;
    stateFacts.timeline_visible = visible(timeline);
    stateFacts.side_visible = visible(side);
    stateFacts.paused = Boolean(snap.paused);
    stateFacts.playing = Boolean(snap.playing);
    stateFacts.year = String(snap.year || "");
    stateFacts.mode = String(snap.mode || "");
    stateFacts.city_id = snap.cityId == null ? "" : String(snap.cityId);
    stateFacts.city_mode = Boolean(snap.cityMode);
    const sideTitle = document.querySelector("#map #map-side-title");
    stateFacts.side_title = sideTitle ? sideTitle.textContent.trim() : "";
    stateFacts.side_has_all_events = stateFacts.side_title.includes("｜全部事件");
    stateFacts.city_notes = document.querySelectorAll("#map .city-note").length;
  }
  if (viewId === "V04" || viewId === "V05") {
    stateFacts.plaques = document.querySelectorAll("#atlas .atlas-plaque").length;
    stateFacts.leaders = document.querySelectorAll("#atlas .atlas-leader").length;
    stateFacts.anchors = document.querySelectorAll("#atlas .atlas-anchor").length;
    stateFacts.plaque_names = Array.from(document.querySelectorAll("#atlas .atlas-plaque"))
      .map((el) => el.getAttribute("data-name"));
    stateFacts.categories = document.querySelectorAll("#atlas .atlas-cat").length;
    stateFacts.work_cards = document.querySelectorAll("#atlas .aw-card").length;
    stateFacts.fan_cards = document.querySelectorAll("#atlas .aw-card.fan").length;
    const trail = document.getElementById("atlas-trail");
    const lead = document.getElementById("atlas-lead");
    stateFacts.trail_path_nonempty = Boolean(trail && (trail.getAttribute("d") || "").length > 20);
    stateFacts.trail_lead_nonempty = Boolean(lead && (lead.getAttribute("d") || "").length > 20);
    stateFacts.trail_notes_visible = Array.from(document.querySelectorAll("#atlas .trail-note.show"))
      .filter(visible).length;
    stateFacts.open_overlays = Array.from(document.querySelectorAll("#atlas .atlas-overlay.open"))
      .map((el) => el.id);
    const viewerImg = document.getElementById("atlas-viewer-img");
    stateFacts.viewer_image_loaded = Boolean(viewerImg && viewerImg.complete && viewerImg.naturalWidth > 0);
    const caption = document.getElementById("atlas-viewer-caption");
    stateFacts.viewer_caption = caption ? caption.textContent.trim() : "";
    const modal = document.getElementById("atlas-modal");
    stateFacts.place_modal_open = Boolean(modal && modal.classList.contains("open"));
    const modalHeading = modal ? modal.querySelector("h3") : null;
    stateFacts.place_modal_heading = modalHeading ? modalHeading.textContent.trim() : "";
    const viewer = document.getElementById("atlas-viewer");
    const viewerRect = viewer ? viewer.getBoundingClientRect() : null;
    const artEl = document.getElementById("atlas-art");
    const artRect = artEl ? artEl.getBoundingClientRect() : null;
    stateFacts.viewer_overlay_covers = Boolean(viewerRect && artRect &&
      Math.abs(viewerRect.left - artRect.left) <= 1 && Math.abs(viewerRect.top - artRect.top) <= 1 &&
      Math.abs(viewerRect.width - artRect.width) <= 1 && Math.abs(viewerRect.height - artRect.height) <= 1);
  }
  if (viewId === "V06" || viewId === "V07" || viewId === "V08") {
    const ctrlRoot = document.getElementById("river-main") || document.getElementById("river");
    const ctrl = ctrlRoot && ctrlRoot.__riverController;
    const storeState = window.HBH_STORE_INSTANCE ? window.HBH_STORE_INSTANCE.getState() : {};
    const riverState = storeState.river || {};
    stateFacts.view = riverState.view || "river";
    stateFacts.side_visible = visible(document.getElementById("river-side"));
    stateFacts.river_persons = (window.HBH_RIVER && Array.isArray(window.HBH_RIVER.persons))
      ? window.HBH_RIVER.persons.length : 0;
    stateFacts.bands = document.querySelectorAll("#river .river-band").length;
    stateFacts.dots = document.querySelectorAll("#river .river-dot").length;
    stateFacts.cards = document.querySelectorAll("#river .p-card").length;
    stateFacts.legend_items = document.querySelectorAll("#river .river-legend-item").length;
    stateFacts.life_rows = document.querySelectorAll("#river .life-row").length;
    stateFacts.sk_flows = document.querySelectorAll("#river .sk-flow").length;
    stateFacts.sk_nodes_l = document.querySelectorAll("#river .sk-node-l").length;
    stateFacts.sk_nodes_r = document.querySelectorAll("#river .sk-node-r").length;
    stateFacts.badges = document.querySelectorAll("#river .life-badge").length;
    stateFacts.periods = document.querySelectorAll("#river .life-period").length;
    stateFacts.life_view = Boolean(document.querySelector("#river .river-main.life"));
    const selectedDots = Array.from(document.querySelectorAll("#river .river-dot.selected"));
    stateFacts.selected_dots = selectedDots.length;
    stateFacts.selected_dot_id = selectedDots.length ? selectedDots[0].getAttribute("data-person-id") : "";
    stateFacts.selected_dot_opacity = selectedDots.length ? toNumber(selectedDots[0].getAttribute("opacity")) : NaN;
    const allDots = Array.from(document.querySelectorAll("#river .river-dot"));
    stateFacts.dim_dots = allDots.filter((dot) => {
      const op = toNumber(dot.getAttribute("opacity"));
      return Number.isFinite(op) && Math.abs(op - 0.12) < 0.02;
    }).length;
    const side = document.getElementById("river-side");
    stateFacts.side_heading = side && side.querySelector("h2") ? side.querySelector("h2").textContent.trim() : "";
    stateFacts.dossier_present = Boolean(side && side.querySelector(".dossier-head"));
    stateFacts.dossier_kicker = side && side.querySelector(".dossier-kicker")
      ? side.querySelector(".dossier-kicker").textContent.trim() : "";
    stateFacts.dossier_meta = side && side.querySelector(".dossier-meta")
      ? side.querySelector(".dossier-meta").textContent.trim() : "";
    stateFacts.dossier_bars = side ? side.querySelectorAll(".river-bar-row").length : 0;
    stateFacts.dossier_year_rects = side ? side.querySelectorAll(".year-chart rect").length : 0;
    stateFacts.store_person_id = riverState.personId == null ? "" : String(riverState.personId);
    stateFacts.store_deep_read = Boolean(riverState.deepRead);
  }
  if (viewId === "V09") {
    const grid = document.querySelector("#brush .brush-grid");
    const slider = document.getElementById("pass-slider");
    const warn = document.getElementById("bxWarn");
    stateFacts.columns = document.querySelectorAll("#brush .brush-grid > .b-col").length;
    stateFacts.grid_columns = grid ? getComputedStyle(grid).gridTemplateColumns : "";
    stateFacts.grid_width = grid ? grid.getBoundingClientRect().width : 0;
    stateFacts.pass_value = slider ? Number(slider.value) : NaN;
    stateFacts.pass_num = (document.getElementById("pass-num") || {}).textContent || "";
    stateFacts.compare_cells = document.querySelectorAll("#brush #cmp [data-tone]").length;
    stateFacts.hotspots = document.querySelectorAll("#brush .hot").length;
    stateFacts.strokes = document.querySelectorAll("#brush .stroke-row").length;
    stateFacts.stroke_svgs_nonempty = Array.from(document.querySelectorAll("#brush .stroke-row svg"))
      .filter((svg) => {
        const path = svg.querySelector("path");
        return Boolean(path && (path.getAttribute("d") || "").trim().length > 0);
      }).length;
    stateFacts.warn_on = Boolean(warn && warn.classList.contains("on"));
    stateFacts.desk_scroll_ok = document.documentElement.scrollHeight <= vh + 1;
  }
  if (viewId === "V10") {
    const win = document.getElementById("chat-win");
    const header = win ? win.querySelector("header") : null;
    const msgs = Array.from(document.querySelectorAll("#chat-body .msg"));
    const badges = Array.from(document.querySelectorAll("#chat-body .mention"));
    stateFacts.chat_open = Boolean(win && win.classList.contains("open"));
    stateFacts.dialog_visible = visible(win);
    stateFacts.user_messages = msgs.filter((el) => el.classList.contains("user")).length;
    stateFacts.assistant_messages = msgs.filter((el) => el.classList.contains("assistant")).length;
    stateFacts.person_badges = document.querySelectorAll("#chat-body .mention.person").length;
    stateFacts.place_badges = document.querySelectorAll("#chat-body .mention.place").length;
    stateFacts.badges_clickable = badges.length > 0 && badges.every((el) =>
      el.getAttribute("role") === "button" && el.getAttribute("tabindex") === "0" &&
      Boolean(el.getAttribute("data-id")) && getComputedStyle(el).cursor === "pointer");
    stateFacts.badge_labels = badges.map((el) => el.textContent.trim());
    stateFacts.badge_ids = badges.map((el) => el.getAttribute("data-id") || "");
    stateFacts.dialog_header_text = header ? header.textContent.trim() : "";
    const winRect = win ? win.getBoundingClientRect() : null;
    stateFacts.dialog_inside = Boolean(winRect && winRect.left >= -0.5 && winRect.top >= -0.5 &&
      winRect.right <= vw + 0.5 && winRect.bottom <= vh + 0.5);
    stateFacts.assistant_health = (window.HBH_STORE_INSTANCE &&
      window.HBH_STORE_INSTANCE.getState().assistant &&
      window.HBH_STORE_INSTANCE.getState().assistant.health) || "";
  }

  if (viewId === "V10") {
    stateFacts.assistant_health = String(stateFacts.assistant_health || "");
  }

  return {
    viewport: { width: vw, height: vh },
    view_id: viewId,
    hash: location.hash,
    active_screen: stateFacts.active_screen,
    state_facts: stateFacts,
    geometry: {
      overlaps: overlaps,
      clips: clips,
      out_of_bounds: outOfBounds
    },
    contrast: {
      samples: contrastSamples,
      min_ratio: contrastSamples.length
        ? Math.min.apply(null, contrastSamples.map((s) => s.ratio)) : 0
    },
    endpoints: {
      svg_paths: svgPaths,
      items: endpointItems
    },
    pixels: {
      canvas: null
    },
    text: {
      garbled: garbled
    },
    images: {
      total: images.length,
      broken: brokenImages
    },
    forbidden: {
      kpi_cards: kpiCards,
      left_color_bars: leftColorBars,
      blue_purple_gradient: bluePurpleGradient,
      neon_glow: neonGlow,
      generic_shell: []
    },
    page_errors: []
  };
}
"""


# Sentinel used inside JavaScript: JSON has no NaN literal, so the collector
# replaces this token after evaluation by evaluating a small wrapper.
_COLLECT_JS = _COLLECT_JS.replace("None_placeholder", "null")


_PREPARE_VIEW_JS = r"""
(viewId) => {
  const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  window.__visualWait = window.__visualWait || wait;
  return true;
}
"""


def _wait_ready(page):
    page.wait_for_function(
        "() => !!(window.HBH && window.HBH.appController && window.HBH_STORE_INSTANCE)",
        timeout=COVERAGE_TIMEOUT_MS,
    )
    page.wait_for_function(
        "() => Array.from(document.images || []).every((img) => img.complete)",
        timeout=COVERAGE_TIMEOUT_MS,
    )
    try:
        page.evaluate("() => { if (document.fonts && document.fonts.ready) return document.fonts.ready; return true; }")
    except Exception:
        pass


def _click_selector_js(page, selector):
    page.evaluate(
        """(selector) => {
          const el = document.querySelector(selector);
          if (!el) throw new Error("missing selector: " + selector);
          el.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
        }""",
        selector,
    )


def prepare_view(page, view_id):
    """Drive the real entry into the frozen rendered state for ``view_id``."""
    _require(view_id in VIEW_IDS, "unknown view id: %r" % (view_id,))
    extra = {}
    if view_id == "V01":
        _click_selector_js(page, '#hbh-nav [data-go="prologue"]')
        page.wait_for_function(
            "() => document.querySelector('#prologue.active') && document.querySelectorAll('#prologue [data-layer]').length === 8",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.wait_for_timeout(180)
    elif view_id == "V02":
        page.evaluate("() => window.HBH.appController.navigate('map', { play: true })")
        page.wait_for_function(
            "() => document.querySelectorAll('#map .city').length === 29 && !!document.querySelector('#map .map-title')",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.wait_for_function(
            "() => { const map=document.getElementById('map'); const ctrl=map && map.__mapController;"
            " const snap=ctrl && ctrl.getSnapshot ? ctrl.getSnapshot() : null;"
            " return !!(snap && snap.playing && !snap.paused && snap.mode !== 'intro' &&"
            " document.querySelectorAll('#map .map-leader').length > 0 &&"
            " document.querySelectorAll('#map .note').length > 0); }",
            timeout=12000,
        )
        page.wait_for_timeout(120)
    elif view_id == "V03":
        page.evaluate("() => window.HBH.appController.navigate('map', { play: true })")
        page.wait_for_function(
            "() => document.querySelectorAll('#map .city').length === 29",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.wait_for_timeout(220)
        page.locator("#map-pause").click()
        page.wait_for_timeout(120)
        page.evaluate(
            """() => {
              const map = document.getElementById('map');
              const ctrl = map && map.__mapController;
              if (ctrl && ctrl.seekToYear) ctrl.seekToYear(1937);
              if (ctrl && ctrl.pause) ctrl.pause();
            }"""
        )
        page.wait_for_function(
            "() => { const map=document.getElementById('map'); const c=map && map.__mapController;"
            " const s=c && c.getSnapshot ? c.getSnapshot() : null; return s && String(s.year)==='1937'; }",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.wait_for_timeout(220)
        _click_selector_js(page, '#map .city[data-city="北京"]')
        page.wait_for_function(
            "() => document.querySelectorAll('#map .city-note').length > 0 &&"
            " document.querySelector('#map #map-side-title') &&"
            " document.querySelector('#map #map-side-title').textContent.includes('全部事件')",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.wait_for_timeout(180)
    elif view_id == "V04":
        page.evaluate("() => window.HBH.appController.navigate('atlas')")
        page.wait_for_function(
            "() => document.querySelectorAll('#atlas .atlas-plaque').length === 18 &&"
            " document.querySelectorAll('#atlas .aw-card').length > 0",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.evaluate(
            """() => {
              const ctrl = window.__hbhAtlasController;
              if (ctrl && ctrl.trail && ctrl.trail.schedule) {
                ctrl.seek(ctrl.trail.schedule.total * 0.55);
                if (ctrl.pause) ctrl.pause();
              }
            }"""
        )
        page.wait_for_timeout(180)
    elif view_id == "V05":
        page.evaluate("() => window.HBH.appController.navigate('atlas')")
        page.wait_for_function(
            "() => document.querySelectorAll('#atlas .atlas-plaque').length === 18",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.wait_for_timeout(180)
        page.locator('#atlas .atlas-plaque[data-name="黄山"]').click(force=True)
        page.wait_for_function(
            "() => document.querySelector('#atlas #atlas-modal.open') &&"
            " document.querySelector('#atlas #atlas-modal h3') &&"
            " document.querySelector('#atlas #atlas-modal h3').textContent.includes('黄山')",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        extra["place_modal_opened"] = True
        extra["place_modal_heading"] = page.evaluate(
            "() => document.querySelector('#atlas #atlas-modal h3').textContent.trim()"
        )
        page.evaluate(
            """() => {
              const ctrl = window.__hbhAtlasController;
              const works = (ctrl && ctrl.model && ctrl.model.works) || [];
              const byId = {};
              works.forEach((work) => { if (work && work.artwork_id) byId[work.artwork_id] = work; });
              const items = Array.from(document.querySelectorAll('#atlas-modal .aw-list li'));
              let target = null;
              for (const li of items) {
                const work = byId[li.getAttribute('data-work-id')];
                if (work && Array.isArray(work.images) && work.images.length) { target = li; break; }
              }
              if (!target) {
                const chosen = works.find((work) => work && Array.isArray(work.images) && work.images.length);
                if (!chosen) throw new Error('no atlas work with image');
                ctrl.openViewer('scroll', { work: chosen, placeName: '黄山' });
              } else {
                target.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
              }
            }"""
        )
        page.wait_for_function(
            "() => { const v=document.getElementById('atlas-viewer'); if(!v || !v.classList.contains('open')) return false;"
            " const img=document.getElementById('atlas-viewer-img');"
            " return !!(img && img.complete && img.naturalWidth > 0); }",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.wait_for_timeout(160)
    elif view_id == "V06":
        page.evaluate("() => window.HBH.appController.navigate('river')")
        page.wait_for_function(
            "() => document.querySelectorAll('#river .p-card').length === 12 &&"
            " document.querySelectorAll('#river .river-band').length === 6 &&"
            " document.querySelectorAll('#river .river-dot').length ==="
            " ((window.HBH_RIVER && window.HBH_RIVER.persons) || []).length",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.wait_for_timeout(220)
    elif view_id == "V07":
        page.evaluate("() => window.HBH.appController.navigate('river')")
        page.wait_for_function(
            "() => document.querySelectorAll('#river .river-dot').length ==="
            " ((window.HBH_RIVER && window.HBH_RIVER.persons) || []).length",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.locator("#view-life").dispatch_event("click")
        page.wait_for_function(
            "() => document.querySelectorAll('#river .life-row').length === 48 &&"
            " document.querySelectorAll('#river .sk-flow').length > 0",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.wait_for_timeout(200)
    elif view_id == "V08":
        page.evaluate("() => window.HBH.appController.navigate('river')")
        page.wait_for_function(
            "() => document.querySelectorAll('#river .river-dot').length ==="
            " ((window.HBH_RIVER && window.HBH_RIVER.persons) || []).length",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.wait_for_timeout(180)
        _click_selector_js(page, '#river .river-dot[data-person-id="张善孖"]')
        page.wait_for_function(
            "() => { const s=document.getElementById('river-side');"
            " const h=s && s.querySelector('.dossier-head');"
            " return !!(h && h.textContent.includes('张善孖')); }",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.wait_for_timeout(220)
    elif view_id == "V09":
        page.evaluate("() => window.HBH.appController.navigate('brush')")
        page.wait_for_function(
            "() => document.querySelectorAll('#brush .brush-grid > .b-col').length === 6 &&"
            " !!document.getElementById('ink-canvas') && !!document.getElementById('pass-slider')",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.wait_for_timeout(220)
    elif view_id == "V10":
        _click_selector_js(page, '#hbh-nav [data-go="prologue"]')
        page.wait_for_function(
            "() => !!document.querySelector('#prologue.active') && !!document.getElementById('chat-win')",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.evaluate(
            """() => {
              const root = document.getElementById('assistant');
              const ctrl = root && root.__assistantController;
              if (ctrl && ctrl.open) ctrl.open();
            }"""
        )
        page.wait_for_function(
            "() => document.getElementById('chat-win').classList.contains('open')",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.fill("#chat-input", "黄宾虹晚年与傅雷的交往")
        page.locator("#chat-form button").click()
        page.wait_for_function(
            "() => document.querySelector('#chat-body .mention.person') &&"
            " document.querySelector('#chat-body .mention.place') &&"
            " document.querySelectorAll('#chat-body .msg.assistant').length > 0",
            timeout=COVERAGE_TIMEOUT_MS,
        )
        page.wait_for_timeout(180)
    try:
        page.wait_for_function(
            "() => Array.from(document.images || []).every((img) =>"
            " img.complete || img.getAttribute('loading') === 'lazy')",
            timeout=10000,
        )
    except Exception:
        pass
    return extra


_BRUSH_CANVAS_JS = r"""
() => {
  const canvas = document.getElementById('ink-canvas');
  if (!canvas) return null;
  const ctx = canvas.getContext('2d');
  const data = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
  let sum = 0;
  let count = 0;
  const unique = new Set();
  for (let i = 0; i < data.length; i += 4) {
    const lum = 0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2];
    sum += lum;
    count += 1;
    unique.add((data[i] >> 4) + ',' + (data[i + 1] >> 4) + ',' + (data[i + 2] >> 4));
  }
  return {
    width: canvas.width,
    height: canvas.height,
    luminance: sum / Math.max(1, count),
    unique_buckets: unique.size
  };
}
"""


def _brush_pixels(page):
    output = []
    for pass_value in (1, 6, 12):
        page.locator("#pass-slider").evaluate(
            """(el, value) => {
              el.value = String(value);
              el.setAttribute('aria-valuenow', String(value));
              el.dispatchEvent(new Event('input', { bubbles: true }));
              el.dispatchEvent(new Event('change', { bubbles: true }));
            }""",
            pass_value,
        )
        page.wait_for_timeout(150)
        info = page.evaluate(_BRUSH_CANVAS_JS)
        _require(isinstance(info, dict), "brush canvas pixels unavailable")
        output.append({
            "pass": pass_value,
            "luminance": round(float(info["luminance"]), 4),
            "unique_buckets": int(info["unique_buckets"]),
            "width": int(info["width"]),
            "height": int(info["height"]),
            "nonblank": int(info["unique_buckets"]) > 8,
        })
    page.locator("#pass-slider").evaluate(
        """(el, value) => {
          el.value = String(value);
          el.setAttribute('aria-valuenow', String(value));
          el.dispatchEvent(new Event('input', { bubbles: true }));
          el.dispatchEvent(new Event('change', { bubbles: true }));
        }""",
        6,
    )
    page.wait_for_timeout(160)
    luminances = [row["luminance"] for row in output]
    return {
        "passes": output,
        "luminances": luminances,
        "monotone": luminances[0] > luminances[1] > luminances[2],
        "nonblank": all(row["nonblank"] for row in output),
    }


def measure_view(page, view_id, candidate=None, screenshot_path=None, extra_facts=None):
    """Prepare and measure one rendered state, returning a snapshot dict."""
    _require(view_id in VIEW_IDS, "unknown view id: %r" % (view_id,))
    facts = prepare_view(page, view_id) if extra_facts is None else dict(extra_facts)
    page.wait_for_timeout(120)
    snapshot = page.evaluate(_COLLECT_JS, view_id)
    snapshot["view_id"] = view_id
    snapshot["candidate"] = candidate
    snapshot["state"] = EXPECTED_STATES[view_id]
    snapshot["state_facts"].update(facts or {})
    snapshot["page_errors"] = []
    if view_id == "V09":
        canvas = _brush_pixels(page)
        snapshot["pixels"]["canvas"] = canvas
        snapshot["state_facts"]["pass_value"] = page.evaluate(
            "() => Number(document.getElementById('pass-slider').value)"
        )
        snapshot["state_facts"]["pass_num"] = page.evaluate(
            "() => ((document.getElementById('pass-num') || {}).textContent || '').trim()"
        )
    png = page.screenshot(full_page=False)
    if screenshot_path is not None:
        target = Path(screenshot_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(png)
    expected_width = int(snapshot["viewport"]["width"])
    expected_height = int(snapshot["viewport"]["height"])
    snapshot["pixels"]["screenshot"] = _pixel_summary(png, expected_width, expected_height)
    return snapshot


def _assert_geometry(snapshot):
    geometry = snapshot.get("geometry")
    _require(isinstance(geometry, dict), "rendered snapshot lacks geometry measurements")
    _require(geometry.get("overlaps") == [], "text/card/plaque/legend overlap detected: %r"
             % (geometry.get("overlaps"),))
    _require(geometry.get("clips") == [], "text clipped by container: %r"
             % (geometry.get("clips"),))
    _require(geometry.get("out_of_bounds") == [], "element out of viewport bounds: %r"
             % (geometry.get("out_of_bounds"),))


def _assert_contrast(snapshot):
    contrast = snapshot.get("contrast")
    _require(isinstance(contrast, dict), "rendered snapshot lacks contrast measurements")
    samples = contrast.get("samples")
    _require(isinstance(samples, list) and len(samples) >= 1,
             "contrast sample set must not be empty")
    for sample in samples:
        _require(isinstance(sample, dict), "contrast sample must be an object")
        ratio = sample.get("ratio")
        required = sample.get("required", 4.5)
        _require(isinstance(ratio, (int, float)) and math.isfinite(ratio),
                 "contrast ratio must be finite: %r" % (sample,))
        _require(isinstance(required, (int, float)) and required >= 3.0,
                 "contrast threshold must be at least 3.0: %r" % (sample,))
        _require(ratio >= required, "contrast below threshold for %s: %.2f < %.2f"
                 % (sample.get("name"), float(ratio), float(required)))
    computed_min = min(float(sample["ratio"]) for sample in samples)
    reported_min = contrast.get("min_ratio")
    _require(isinstance(reported_min, (int, float)) and math.isfinite(reported_min),
             "contrast min_ratio must be finite")
    _require(abs(float(reported_min) - computed_min) < 0.01,
             "reported min contrast %.3f disagrees with samples %.3f"
             % (float(reported_min), computed_min))
    _require(computed_min >= 3.0, "minimum contrast %.2f below 3.0" % computed_min)


def _assert_endpoints(snapshot):
    endpoints = snapshot.get("endpoints")
    _require(isinstance(endpoints, dict), "rendered snapshot lacks endpoint measurements")
    paths = endpoints.get("svg_paths")
    _require(isinstance(paths, list), "svg path measurements must be a list")
    for path in paths:
        _require(isinstance(path, dict), "svg path entry must be an object")
        _require(path.get("finite") is True, "SVG path has non-finite coordinates: %r" % (path,))
        _require(path.get("nonempty") is True, "SVG line/path is empty or broken: %r" % (path,))
        _require(path.get("within") is True, "SVG path leaves its canvas/viewport: %r" % (path,))
        length = path.get("length")
        _require(isinstance(length, (int, float)) and math.isfinite(length) and length > 0,
                 "SVG path length must be positive and finite: %r" % (path,))
    items = endpoints.get("items")
    _require(isinstance(items, list), "endpoint anchor measurements must be a list")
    for item in items:
        _require(isinstance(item, dict), "endpoint item must be an object")
        error = item.get("error")
        tolerance = item.get("tolerance")
        _require(isinstance(error, (int, float)) and math.isfinite(error),
                 "endpoint drift is non-finite for %r" % (item,))
        _require(isinstance(tolerance, (int, float)) and tolerance >= 0,
                 "endpoint tolerance invalid for %r" % (item,))
        _require(error <= tolerance,
                 "endpoint drift for %s: %.3f > %.3f"
                 % (item.get("name"), float(error), float(tolerance)))
        start = item.get("start")
        expected = item.get("expected")
        _require(isinstance(start, list) and len(start) == 2 and
                 isinstance(expected, list) and len(expected) == 2 and
                 all(isinstance(v, (int, float)) and math.isfinite(v) for v in start + expected),
                 "endpoint coordinates must be finite pairs for %r" % (item,))
        recomputed = math.hypot(float(start[0]) - float(expected[0]),
                                float(start[1]) - float(expected[1]))
        _require(abs(recomputed - float(error)) <= 0.01,
                 "endpoint error %.3f disagrees with coordinates %.3f for %s"
                 % (float(error), recomputed, item.get("name")))


def _assert_pixels(snapshot, view_id, viewport_key):
    pixels = snapshot.get("pixels")
    _require(isinstance(pixels, dict), "rendered snapshot lacks pixel measurements")
    screenshot = pixels.get("screenshot")
    _require(isinstance(screenshot, dict), "screenshot pixel summary missing")
    width, height = VIEWPORTS[viewport_key]
    _require(screenshot.get("width") == width and screenshot.get("height") == height,
             "screenshot size %sx%s != %dx%d"
             % (screenshot.get("width"), screenshot.get("height"), width, height))
    _require(isinstance(screenshot.get("bytes"), int) and screenshot.get("bytes") > 1000,
             "screenshot payload is empty")
    _require(screenshot.get("nonblank") is True, "screenshot pixels are blank")
    _require(int(screenshot.get("unique_buckets", 0)) >= 24,
             "screenshot pixel buckets too limited: %r" % (screenshot.get("unique_buckets"),))
    _require(float(screenshot.get("stddev_luminance", 0)) > 0.015,
             "screenshot luminance variance too low: %r" % (screenshot.get("stddev_luminance"),))
    _require(screenshot.get("edge_white_bands") == 0,
             "white edge band detected in screenshot pixels: %r"
             % (screenshot.get("edge_white_bands"),))
    canvas = pixels.get("canvas")
    if view_id == "V09":
        _require(isinstance(canvas, dict), "brush accumulation canvas pixels missing")
        passes = canvas.get("passes")
        _require(isinstance(passes, list) and len(passes) == 3,
                 "brush accumulation must measure passes 1, 6, 12")
        _require([row.get("pass") for row in passes] == [1, 6, 12],
                 "brush accumulation pass order mismatch")
        luminances = [row.get("luminance") for row in passes]
        _require(all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0
                     for v in luminances), "brush canvas luminance invalid")
        _require(luminances[0] > luminances[1] > luminances[2],
                 "brush canvas must strictly darken from pass 1 to 6 to 12: %r" % (luminances,))
        _require(canvas.get("luminances") == luminances,
                 "brush luminance summary disagrees with pass rows")
        _require(canvas.get("monotone") is True and canvas.get("nonblank") is True,
                 "brush canvas monotone/nonblank check failed")
        _require(all(row.get("nonblank") is True for row in passes),
                 "brush canvas pass frame is blank")
    else:
        _require(canvas is None, "canvas pixels should only be measured for V09")


def _state_facts_require(facts, key, message=None):
    _require(key in facts, message or ("missing rendered state fact: %s" % key))


def _validate_state_facts(snapshot, view_id, viewport_key):
    facts = snapshot.get("state_facts")
    _require(isinstance(facts, dict), "rendered snapshot lacks state facts")
    _require(snapshot.get("state") == EXPECTED_STATES[view_id],
             "state label mismatch for %s: %r" % (view_id, snapshot.get("state")))
    _require(snapshot.get("active_screen") == EXPECTED_SCREENS[view_id],
             "active screen mismatch for %s: %r" % (view_id, snapshot.get("active_screen")))
    _require(snapshot.get("hash") == "#" + EXPECTED_SCREENS[view_id],
             "hash mismatch for %s: %r" % (view_id, snapshot.get("hash")))
    _require(facts.get("active_screen") == EXPECTED_SCREENS[view_id],
             "state facts active screen mismatch for %s" % view_id)
    _require(facts.get("active_screen_count") == 1,
             "exactly one screen must be active, got %r" % (facts.get("active_screen_count"),))
    _require(facts.get("nav_active") == [EXPECTED_SCREENS[view_id]],
             "navigation active mismatch for %s: %r" % (view_id, facts.get("nav_active")))

    if view_id == "V01":
        _require(facts.get("layers") == 8, "prologue must render eight layers: %r" % facts.get("layers"))
        _require(facts.get("columns") == "2", "prologue must keep two logical columns")
        _require(facts.get("enter_button") is True, "prologue enter button missing")
        _require(facts.get("title_present") is True, "prologue title missing")
        expected_zoom = 1.0 if viewport_key == "1440x900" else 1100 / 1118.0
        _require(isinstance(facts.get("zoom"), (int, float)) and
                 abs(float(facts["zoom"]) - expected_zoom) < 0.002,
                 "prologue zoom mismatch: %r" % (facts.get("zoom"),))
    elif view_id == "V02":
        _require(facts.get("map_full_bleed") is True, "map must fill viewport without white edge")
        _require(facts.get("map_title_inside") is True, "map title must stay inside map")
        _require(facts.get("map_title_transparent") is True,
                 "map title must not sit on an independent white block")
        _require(facts.get("base_map_covers") is True, "ancient map base must cover viewport")
        _require(facts.get("cities") == 29, "map must render 29 canonical cities")
        _require(facts.get("important_cities") == 12, "map must render 12 important cities")
        _require(int(facts.get("routes_red", 0)) >= 4, "map must render four red migration routes")
        _require(int(facts.get("routes_cyan", 0)) >= 1, "map must render cyan travel route")
        _require(int(facts.get("leaders_count", 0)) >= 1,
                 "map play state must expose leaders/leaders cross-boundary")
        _require(int(facts.get("notes_count", 0)) >= 1, "map play state must expose annual notes")
        _require(facts.get("timeline_visible") is True, "map timeline must be visible")
        _require(facts.get("side_visible") is True, "map side chronicle must be visible")
        _require(facts.get("playing") is True and facts.get("paused") is False,
                 "V02 must be in playback state")
        _require(facts.get("mode") != "intro", "V02 must leave intro hold")
    elif view_id == "V03":
        _require(facts.get("map_full_bleed") is True, "map must fill viewport in V03")
        _require(facts.get("map_title_inside") is True, "map title inside check failed")
        _require(facts.get("map_title_transparent") is True, "map title white block in V03")
        _require(facts.get("paused") is True and facts.get("playing") is False,
                 "V03 must be paused")
        _require(facts.get("year") in ("1937", "1948"),
                 "V03 must jump to 1937 or 1948: %r" % facts.get("year"))
        _require(facts.get("city_mode") is True and str(facts.get("city_id", "")) != "",
                 "V03 must select a city")
        _require(facts.get("side_has_all_events") is True,
                 "V03 side must expand all events for selected city")
        _require(int(facts.get("city_notes", 0)) >= 1, "V03 city events list is empty")
    elif view_id == "V04":
        _require(facts.get("plaques") == 18, "atlas must render exactly 18 plaques")
        _require(facts.get("leaders") == 18, "atlas must render 18 vertical leaders")
        _require(facts.get("anchors") == 18, "atlas must render 18 anchors")
        _require(len(set(facts.get("plaque_names") or [])) == 18,
                 "atlas plaque names must be 18 unique places")
        _require(facts.get("categories") == 8, "atlas side must show eight categories")
        _require(int(facts.get("work_cards", 0)) > 0, "atlas works stream missing")
        _require(int(facts.get("fan_cards", 0)) >= 1, "atlas side must include round fan cards")
        _require(facts.get("trail_path_nonempty") is True, "atlas ink trail missing")
        _require(facts.get("trail_lead_nonempty") is True, "atlas trail lead missing")
        _require(int(facts.get("trail_notes_visible", 0)) >= 1,
                 "atlas floating place notes must be visible")
    elif view_id == "V05":
        _require(facts.get("place_modal_opened") is True,
                 "V05 must first open the Huangshan place modal")
        _require("黄山" in str(facts.get("place_modal_heading", "")),
                 "V05 place modal heading must name 黄山")
        _require("atlas-viewer" in (facts.get("open_overlays") or []),
                 "V05 scroll viewer overlay must be open")
        _require(facts.get("viewer_image_loaded") is True, "V05 scroll viewer image not decoded")
        _require(bool(str(facts.get("viewer_caption", "")).strip()),
                 "V05 scroll viewer caption missing")
        _require(facts.get("viewer_overlay_covers") is True,
                 "V05 scroll viewer overlay must cover atlas stage")
    elif view_id == "V06":
        _require(facts.get("view") == "river", "V06 must show ThemeRiver view")
        _require(facts.get("bands") == 6, "ThemeRiver must render six circle bands")
        expected_persons = int(facts.get("river_persons", 0))
        _require(expected_persons > 0, "ThemeRiver source persons missing")
        _require(facts.get("dots") == expected_persons,
                 "ThemeRiver must render all %d persons" % expected_persons)
        _require(facts.get("cards") == 12, "ThemeRiver must render 12 portrait cards")
        _require(facts.get("legend_items") == 6, "ThemeRiver must render six legend items")
        _require(facts.get("side_visible") is True, "ThemeRiver side panel missing")
    elif view_id == "V07":
        _require(facts.get("view") == "life", "V07 must show life view")
        _require(facts.get("life_view") is True, "V07 life main class missing")
        _require(facts.get("life_rows") == 48, "V07 must render 48 lifeline rows")
        _require(int(facts.get("sk_flows", 0)) >= 1, "V07 sankey flows missing")
        _require(facts.get("sk_nodes_l") == 6, "V07 sankey must have six circle nodes")
        _require(int(facts.get("sk_nodes_r", 0)) >= 1, "V07 sankey form nodes missing")
        _require(facts.get("badges") == 3, "V07 must render three life badges")
        _require(facts.get("periods") == 4, "V07 must render four period bands")
        _require(facts.get("side_visible") is True, "V07 side panel missing")
    elif view_id == "V08":
        _require(facts.get("selected_dots") == 1, "V08 must spotlight exactly one dot")
        _require(facts.get("selected_dot_id") == "张善孖",
                 "V08 selected dot must be 张善孖")
        _require(abs(float(facts.get("selected_dot_opacity", 0)) - 1.0) < 0.01,
                 "V08 selected dot must stay at full opacity")
        expected_others = max(0, int(facts.get("river_persons", 1)) - 1)
        _require(int(facts.get("dim_dots", 0)) >= expected_others,
                 "V08 must dim all other %d dots to 0.12" % expected_others)
        _require("张善孖" in str(facts.get("side_heading", "")),
                 "V08 dossier heading must name 张善孖")
        _require(facts.get("dossier_present") is True, "V08 personal dossier missing")
        _require(bool(str(facts.get("dossier_meta", "")).strip()),
                 "V08 personal dossier metadata missing")
        _require(int(facts.get("dossier_bars", 0)) > 0, "V08 dossier type bars missing")
        _require(int(facts.get("dossier_year_rects", 0)) > 0,
                 "V08 dossier year histogram missing")
    elif view_id == "V09":
        _require(facts.get("columns") == 6, "V09 must render six broadsheet columns")
        _require(str(facts.get("grid_columns", "")).strip() != "",
                 "V09 grid columns missing")
        _require(facts.get("pass_value") == 6, "V09 must settle on accumulation pass 6")
        _require(str(facts.get("pass_num", "")).strip() == "6",
                 "V09 pass number display mismatch")
        _require(facts.get("compare_cells") == 4, "V09 tone comparison must have 4 cells")
        _require(facts.get("hotspots") == 7, "V09 must render seven ink hotspots")
        _require(facts.get("strokes") == 5, "V09 must render five stroke rows")
        _require(facts.get("stroke_svgs_nonempty") == 5,
                 "V09 must render five non-empty stroke SVGs")
        _require(facts.get("warn_on") is False, "V09 warning state must stay off")
        if viewport_key == "1440x900":
            _require(facts.get("desk_scroll_ok") is True,
                     "V09 desktop broadsheet must fit within 900px height")
    elif view_id == "V10":
        _require(facts.get("chat_open") is True and facts.get("dialog_visible") is True,
                 "V10 assistant dialog must be open")
        _require(int(facts.get("user_messages", 0)) >= 1, "V10 user message missing")
        _require(int(facts.get("assistant_messages", 0)) >= 1, "V10 assistant answer missing")
        _require(int(facts.get("person_badges", 0)) >= 1, "V10 person badge missing")
        _require(int(facts.get("place_badges", 0)) >= 1, "V10 place badge missing")
        _require(facts.get("badges_clickable") is True,
                 "V10 badges must be clickable button-like entities")
        _require("傅雷" in (facts.get("badge_labels") or []),
                 "V10 person badge must display 傅雷")
        _require(facts.get("dialog_inside") is True,
                 "V10 dialog must remain inside viewport")
        _require(facts.get("assistant_health") == "ok",
                 "V10 assistant service health must be ok")


def assert_rendered(snapshot, view_id=None, viewport=None, candidate=None):
    """Independently reject any geometry/contrast/endpoint/pixel defect in a snapshot."""
    _require(isinstance(snapshot, dict), "rendered snapshot must be an object")
    v_id = view_id or snapshot.get("view_id")
    _require(v_id in VIEW_IDS, "rendered snapshot has invalid view id: %r" % (v_id,))
    _require(snapshot.get("view_id") == v_id,
             "snapshot view_id %r does not match expected %r" % (snapshot.get("view_id"), v_id))

    vp = snapshot.get("viewport")
    _require(isinstance(vp, dict), "rendered snapshot lacks viewport dimensions")
    width = vp.get("width")
    height = vp.get("height")
    key = None
    for candidate_key, dims in VIEWPORTS.items():
        if width == dims[0] and height == dims[1]:
            key = candidate_key
            break
    _require(key is not None, "unsupported rendered viewport: %r" % (vp,))
    if viewport is not None:
        expected_key = viewport if isinstance(viewport, str) else "%dx%d" % (viewport[0], viewport[1])
        _require(key == expected_key, "snapshot viewport %s != expected %s" % (key, expected_key))
    if candidate is not None:
        _require(snapshot.get("candidate") == candidate,
                 "snapshot candidate %r != expected %r"
                 % (snapshot.get("candidate"), candidate))

    _require(snapshot.get("page_errors") == [],
             "page errors must be zero: %r" % (snapshot.get("page_errors"),))

    text = snapshot.get("text")
    _require(isinstance(text, dict), "rendered snapshot lacks text scan")
    _require(text.get("garbled") == [],
             "garbled text tokens detected: %r" % (text.get("garbled"),))

    images = snapshot.get("images")
    _require(isinstance(images, dict), "rendered snapshot lacks image scan")
    _require(int(images.get("total", 0)) >= 1, "page must decode at least one image")
    _require(images.get("broken") == [],
             "broken/undecoded image detected: %r" % (images.get("broken"),))

    forbidden = snapshot.get("forbidden")
    _require(isinstance(forbidden, dict), "rendered snapshot lacks forbidden style scan")
    _require(forbidden.get("kpi_cards") == [],
             "forbidden KPI dashboard card detected: %r" % (forbidden.get("kpi_cards"),))
    _require(forbidden.get("left_color_bars") == [],
             "forbidden modern left color bar callout detected: %r"
             % (forbidden.get("left_color_bars"),))
    _require(forbidden.get("blue_purple_gradient") == [],
             "forbidden blue-purple tech gradient detected: %r"
             % (forbidden.get("blue_purple_gradient"),))
    _require(forbidden.get("neon_glow") == [],
             "forbidden neon glow border detected: %r" % (forbidden.get("neon_glow"),))
    _require(forbidden.get("generic_shell") == [],
             "forbidden generic dashboard shell detected: %r"
             % (forbidden.get("generic_shell"),))

    _validate_state_facts(snapshot, v_id, key)
    _assert_geometry(snapshot)
    _assert_contrast(snapshot)
    _assert_endpoints(snapshot)
    _assert_pixels(snapshot, v_id, key)
    return True


def assert_visual_coverage(records, candidate=None, required_viewports=None):
    """Verify a single candidate has the exact two-viewport x ten-view key set."""
    _require(isinstance(records, (list, tuple)), "visual records must be a list")
    _require(len(records) > 0, "visual coverage records must not be empty")
    viewports = tuple(required_viewports) if required_viewports is not None else tuple(VIEWPORTS.keys())
    for viewport_key in viewports:
        _require(viewport_key in VIEWPORTS, "unknown required viewport key: %r" % (viewport_key,))

    candidates = set()
    seen = {}
    for record in records:
        _require(isinstance(record, dict), "visual coverage record must be an object")
        record_candidate = record.get("candidate")
        _require(isinstance(record_candidate, str) and record_candidate.strip() != "",
                 "visual record lacks candidate version")
        candidates.add(record_candidate)
    if candidate is not None:
        _require(candidates == {candidate},
                 "visual records mix candidates %r; expected only %r"
                 % (sorted(candidates), candidate))
        active_candidate = candidate
    else:
        _require(len(candidates) == 1,
                 "visual records must belong to one candidate, got %r" % (sorted(candidates),))
        active_candidate = next(iter(candidates))

    expected_keys = {
        (viewport_key, view_id)
        for viewport_key in viewports
        for view_id in VIEW_IDS
    }
    for record in records:
        viewport_key = record.get("viewport")
        view_id = record.get("view_id")
        _require(viewport_key in VIEWPORTS,
                 "visual record uses unexpected viewport %r" % (viewport_key,))
        _require(view_id in VIEW_IDS, "visual record uses unknown view id %r" % (view_id,))
        width, height = VIEWPORTS[viewport_key]
        _require(record.get("width") == width and record.get("height") == height,
                 "visual record %s/%s dimensions %rx%r != %dx%d"
                 % (viewport_key, view_id, record.get("width"), record.get("height"),
                    width, height))
        key = (viewport_key, view_id)
        _require(key not in seen,
                 "duplicate visual key %s/%s cannot fill a missing slot" % (viewport_key, view_id))
        seen[key] = record
        _require(record.get("candidate") == active_candidate,
                 "cross-candidate record %r cannot fill %s/%s"
                 % (record.get("candidate"), viewport_key, view_id))
        _require(record.get("passed") is True and record.get("status") == "passed",
                 "visual state %s/%s is failed or unverified" % (viewport_key, view_id))
        _require(record.get("validated") is True,
                 "visual state %s/%s was not independently validated" % (viewport_key, view_id))
        _require(isinstance(record.get("frame_bytes"), int) and record.get("frame_bytes") > 0,
                 "visual state %s/%s lacks archived screenshot bytes" % (viewport_key, view_id))
        screenshot = record.get("screenshot")
        _require(isinstance(screenshot, str) and screenshot.strip() != "",
                 "visual state %s/%s lacks archived screenshot path" % (viewport_key, view_id))
        screenshot_path = Path(screenshot)
        if not screenshot_path.is_absolute():
            screenshot_path = Path.cwd() / screenshot_path
        _require(screenshot_path.is_file() and screenshot_path.stat().st_size == record.get("frame_bytes"),
                 "archived screenshot missing or size mismatch for %s/%s"
                 % (viewport_key, view_id))
        snapshot = record.get("rendered")
        _require(isinstance(snapshot, dict),
                 "visual state %s/%s lacks rendered snapshot" % (viewport_key, view_id))
        assert_rendered(snapshot, view_id=view_id, viewport=viewport_key,
                        candidate=active_candidate)
        _require(record.get("state") == snapshot.get("state"),
                 "visual record state mismatch for %s/%s" % (viewport_key, view_id))

    missing = sorted(expected_keys - set(seen.keys()))
    unexpected = sorted(set(seen.keys()) - expected_keys)
    _require(not unexpected,
             "unexpected visual keys outside frozen cartesian product: %r" % (unexpected,))
    _require(not missing,
             "missing visual keys for %s: %r" % (active_candidate, ["%s/%s" % key for key in missing]))
    return True


class _VisualHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format_text, *args):
        return

    def _send_json(self, status, payload, head_only=False):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def _handle(self, head_only=False):
        raw_path = self.path.split("?", 1)[0]
        if raw_path == "/api/health":
            self._send_json(200, {
                "status": "ok",
                "retrieval": True,
                "generation": False,
                "index_version": "visual-fixture-v1",
            }, head_only)
            return
        if raw_path == "/api/ask" and self.command == "POST":
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length:
                self.rfile.read(length)
            self._send_json(200, {
                "mode": "evidence",
                "status": "ok",
                "index_version": "visual-fixture-v1",
                "answer": "黄宾虹晚年与傅雷往来频密，1948年居杭州。[[人物:傅雷]] [[地名:杭州]]",
                "claims": [
                    {"type": "fact", "year": 1948, "age_sui": 85, "pages": [612]},
                    {"type": "review", "text": "画史一般认为黄宾虹晚年笔墨浑厚。"}
                ],
                "mentions": [
                    {"type": "人物", "id": "傅雷", "display_name": "傅雷"},
                    {"type": "地名", "id": "杭州", "display_name": "杭州"}
                ]
            })
            return
        relative = raw_path.lstrip("/") or ENTRY_REL
        target = (ROOT / relative).resolve()
        try:
            target.relative_to(ROOT.resolve())
        except ValueError:
            self.send_error(404)
            return
        if not target.is_file() and relative.startswith("assets/"):
            fallback = _asset_fallback_root()
            if fallback is not None:
                candidate = (fallback / relative[len("assets/"):]).resolve()
                try:
                    candidate.relative_to(fallback.resolve())
                    if candidate.is_file():
                        target = candidate
                except ValueError:
                    pass
        if not target.is_file():
            self.send_error(404)
            return
        body = target.read_bytes()
        content_type = "application/octet-stream"
        lower = target.name.lower()
        if lower.endswith(".html"):
            content_type = "text/html; charset=utf-8"
        elif lower.endswith(".css"):
            content_type = "text/css; charset=utf-8"
        elif lower.endswith(".js"):
            content_type = "application/javascript; charset=utf-8"
        elif lower.endswith(".json"):
            content_type = "application/json; charset=utf-8"
        elif lower.endswith(".svg"):
            content_type = "image/svg+xml"
        elif lower.endswith(".png"):
            content_type = "image/png"
        elif lower.endswith(".jpg") or lower.endswith(".jpeg"):
            content_type = "image/jpeg"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=120")
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def do_GET(self):
        self._handle(False)

    def do_HEAD(self):
        self._handle(True)

    def do_POST(self):
        self._handle(False)


class _VisualServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        import sys as _sys
        exc = _sys.exc_info()[1]
        if isinstance(exc, (ConnectionError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


class VisualRuntime:
    """One isolated loopback server and one reusable headless browser."""

    def __init__(self):
        self._server = None
        self._thread = None
        self._playwright = None
        self.browser = None
        self.entry_url = None
        self._contexts = {}

    def start(self):
        if self.browser is not None:
            return self
        self._server = _VisualServer(("127.0.0.1", 0), _VisualHandler)
        port = self._server.server_address[1]
        self.entry_url = "http://127.0.0.1:%d/%s" % (port, ENTRY_REL)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        _prepare_playwright_node()
        from playwright.sync_api import sync_playwright

        self._playwright = sync_playwright().start()
        self.browser = _launch_browser(self._playwright)
        return self

    @contextmanager
    def page(self, viewport_key):
        _require(viewport_key in VIEWPORTS, "unknown viewport: %r" % (viewport_key,))
        width, height = VIEWPORTS[viewport_key]
        context = self._contexts.get(viewport_key)
        if context is None:
            context = self.browser.new_context(
                viewport={"width": width, "height": height},
                device_scale_factor=1,
                locale="zh-CN",
                timezone_id="Asia/Shanghai",
                color_scheme="light",
            )
            self._contexts[viewport_key] = context
        page = context.new_page()
        errors = []
        console_errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: console_errors.append(message.text)
                if message.type == "error" else None)
        page._visual_errors = errors
        page._visual_console_errors = console_errors
        page.goto(self.entry_url, wait_until="load", timeout=COVERAGE_TIMEOUT_MS)
        _wait_ready(page)
        try:
            yield page
        finally:
            try:
                page.close()
            except Exception:
                pass

    def close(self):
        try:
            for context in list(self._contexts.values()):
                try:
                    context.close()
                except Exception:
                    pass
            self._contexts.clear()
            if self.browser is not None:
                self.browser.close()
        finally:
            self.browser = None
            try:
                if self._playwright is not None:
                    self._playwright.stop()
            finally:
                self._playwright = None
                if self._server is not None:
                    self._server.shutdown()
                    self._server.server_close()
                    self._server = None
                if self._thread is not None:
                    self._thread.join(timeout=5)
                    self._thread = None

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc, tb):
        self.close()


@contextmanager
def visual_runtime():
    runtime = VisualRuntime()
    runtime.start()
    try:
        yield runtime
    finally:
        runtime.close()


def capture_record(page, view_id, viewport_key, candidate, screenshot_path, extra_facts=None):
    """Measure one view, validate it and produce a coverage record."""
    width, height = VIEWPORTS[viewport_key]
    snapshot = measure_view(
        page, view_id, candidate=candidate,
        screenshot_path=screenshot_path, extra_facts=extra_facts,
    )
    errors = list(getattr(page, "_visual_errors", []))
    snapshot["page_errors"] = errors
    passed = False
    error_message = None
    try:
        assert_rendered(snapshot, view_id=view_id, viewport=viewport_key, candidate=candidate)
        passed = True
    except AssertionError as error:
        error_message = str(error)
    png_size = Path(screenshot_path).stat().st_size if Path(screenshot_path).is_file() else 0
    return {
        "candidate": candidate,
        "viewport": viewport_key,
        "width": width,
        "height": height,
        "view_id": view_id,
        "state": snapshot.get("state"),
        "status": "passed" if passed else "failed",
        "passed": passed,
        "validated": passed,
        "error": error_message,
        "screenshot": str(screenshot_path),
        "frame_bytes": png_size,
        "rendered": snapshot,
    }


def run_visual_suite(candidate="visual-candidate", screenshot_dir=None, views=None, runtime=None):
    """Drive and validate all twenty frozen combinations in one browser suite."""
    view_list = tuple(views) if views is not None else VIEW_IDS
    own_runtime = runtime is None
    if screenshot_dir is None:
        temp_context = tempfile.TemporaryDirectory(prefix="hbh-visual-")
        screenshot_root = Path(temp_context.name)
    else:
        temp_context = None
        screenshot_root = Path(screenshot_dir)
        screenshot_root.mkdir(parents=True, exist_ok=True)
    records = []
    try:
        if own_runtime:
            runtime = VisualRuntime().start()
        try:
            for viewport_key in VIEWPORTS:
                for view_id in view_list:
                    frame_path = screenshot_root / ("%s-%s-%s.png" % (candidate, viewport_key, view_id))
                    with runtime.page(viewport_key) as page:
                        record = capture_record(page, view_id, viewport_key, candidate, frame_path)
                    records.append(record)
        finally:
            if own_runtime and runtime is not None:
                runtime.close()
        assert_visual_coverage(records, candidate=candidate)
        return records
    finally:
        if temp_context is not None:
            temp_context.cleanup()
