"""REQ-12/13/14/16 browser checks: shell health, paper tokens, navigation and prologue.

All checks drive the actual entry ``web/index.html`` in a real headless Chromium
through a loopback static server.  No page-provided pass flag is trusted: every
contract is measured from computed styles, layout boxes, URL hash, DOM state,
keyboard events, network events and loaded image dimensions.
"""

from contextlib import contextmanager
from copy import deepcopy
import http.server
import json
import mimetypes
import os
from pathlib import Path
import shutil
import socketserver
import subprocess
import sys
import threading
from urllib.parse import unquote, urlsplit

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]

SCREENS = ("prologue", "map", "atlas", "river", "brush")
PROLOGUE_WIDTHS = ((1440, 900), (1100, 800), (901, 800), (900, 800))

EXPECTED_VARS = {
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
EXPECTED_CIRCLES = ("#B06A3A", "#3F5E6E", "#9C4B43", "#5E7E61", "#45748A", "#A0823F")
EXPECTED_CIRCLE_FILLS = (
    "rgb(176, 106, 58)",
    "rgb(63, 94, 110)",
    "rgb(156, 75, 67)",
    "rgb(94, 126, 97)",
    "rgb(69, 116, 138)",
    "rgb(160, 130, 63)",
)
EXPECTED_FONTS = {
    "serif": ("Noto Serif SC", "Source Han Serif SC", "Songti SC", "SimSun", "serif"),
    "seal": ("KaiTi", "STKaiti", "serif"),
    "num": ("Georgia", "Times New Roman", "serif"),
}


class _StaticHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format_text, *args):
        return

    def _send_bytes(self, status, body, content_type, head_only=False):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def _handle(self, head_only=False):
        request_path = unquote(urlsplit(self.path).path)
        if request_path == "/api/health":
            body = json.dumps({
                "status": "ok",
                "index_version": "shell-probe",
            }).encode("utf-8")
            self._send_bytes(200, body, "application/json; charset=utf-8", head_only)
            return
        relative = request_path.lstrip("/")
        if not relative:
            relative = "web/index.html"
        root = self.server.document_root
        target = (root / relative).resolve()
        if not _inside(target, root):
            self._send_bytes(404, b"not found", "text/plain; charset=utf-8", head_only)
            return
        if not target.is_file() and relative.startswith("assets/"):
            fallback = self.server.asset_fallback
            if fallback is not None:
                candidate = (fallback / relative[len("assets/"):]).resolve()
                if _inside(candidate, fallback) and candidate.is_file():
                    target = candidate
        if not target.is_file():
            self._send_bytes(404, b"not found", "text/plain; charset=utf-8", head_only)
            return
        body = target.read_bytes()
        guessed = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if guessed.startswith("text/") or guessed in (
            "application/javascript", "application/json", "image/svg+xml"
        ):
            guessed += "; charset=utf-8"
        self._send_bytes(200, body, guessed, head_only)

    def do_GET(self):
        self._handle(False)

    def do_HEAD(self):
        self._handle(True)


class _LoopbackServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _inside(path, root):
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _asset_fallback():
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=str(ROOT),
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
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
        if candidate.is_dir():
            return candidate
    except (OSError, subprocess.SubprocessError):
        return None
    return None


def _ensure_playwright_node():
    try:
        import playwright
    except ImportError:
        return
    driver_node = Path(playwright.__file__).resolve().parent / "driver" / "node.exe"
    if not driver_node.is_file():
        node = shutil.which("node")
        if node:
            os.environ.setdefault("PLAYWRIGHT_NODEJS_PATH", node)


def _launch_browser(playwright_instance):
    try:
        return playwright_instance.chromium.launch(channel="msedge", headless=True), "msedge"
    except Exception:
        return playwright_instance.chromium.launch(headless=True), "chromium"


class ShellBrowser:
    """One isolated loopback server and one reusable headless browser."""

    def __init__(self):
        self._server = None
        self._thread = None
        self._playwright_manager = None
        self._playwright = None
        self.browser = None
        self.engine = None
        self.base_url = None
        self.browser_version = None

    def start(self):
        if self.browser is not None:
            return self
        document_root = ROOT.resolve()
        self._server = _LoopbackServer(("127.0.0.1", 0), _StaticHandler)
        self._server.document_root = document_root
        self._server.asset_fallback = _asset_fallback()
        port = self._server.server_address[1]
        self.base_url = "http://127.0.0.1:%d" % port
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

        _ensure_playwright_node()
        from playwright.sync_api import sync_playwright

        self._playwright_manager = sync_playwright()
        self._playwright = self._playwright_manager.start()
        self.browser, self.engine = _launch_browser(self._playwright)
        try:
            self.browser_version = self.browser.version
        except Exception:
            self.browser_version = None
        return self

    def close(self):
        if self.browser is not None:
            try:
                self.browser.close()
            except Exception:
                pass
            self.browser = None
        if self._playwright_manager is not None:
            try:
                self._playwright_manager.__exit__(None, None, None)
            except Exception:
                pass
            self._playwright_manager = None
            self._playwright = None
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    @contextmanager
    def scenario(self, width=1440, height=900):
        self.start()
        context = self.browser.new_context(
            viewport={"width": width, "height": height},
            locale="zh-CN",
        )
        page = context.new_page()
        page.set_default_timeout(8000)
        events = {
            "console_errors": [],
            "page_errors": [],
            "http_errors": [],
            "failed_requests": [],
            "requests": [],
        }

        def on_console(message):
            if message.type == "error":
                events["console_errors"].append(message.text)

        def on_page_error(error):
            events["page_errors"].append(str(error))

        def on_response(response):
            if response.status >= 400:
                events["http_errors"].append({
                    "status": response.status,
                    "url": response.url,
                })

        def on_request_failed(request):
            events["failed_requests"].append({
                "url": request.url,
                "failure": request.failure,
            })

        def on_request(request):
            events["requests"].append(request.url)

        page.on("console", on_console)
        page.on("pageerror", on_page_error)
        page.on("response", on_response)
        page.on("requestfailed", on_request_failed)
        page.on("request", on_request)
        try:
            yield page, events
        finally:
            context.close()


@contextmanager
def _session_scope(session):
    if session is not None:
        session.start()
        yield session
        return
    owned = ShellBrowser()
    owned.start()
    try:
        yield owned
    finally:
        owned.close()


def _entry_url(session):
    return session.base_url + "/web/index.html"


def _goto_entry(page, session, wait_ms=800):
    page.goto(_entry_url(session), wait_until="load")
    _wait_loaded_images(page)
    page.wait_for_timeout(wait_ms)


def _wait_loaded_images(page, timeout=5000):
    try:
        page.wait_for_function(
            """() => Array.from(document.images).every((img) => {
                const src = img.getAttribute("src");
                return !src || img.complete;
            })""",
            timeout=timeout,
        )
    except Exception:
        pass
    page.wait_for_timeout(60)


def _external_requests(events, base_url):
    external = []
    for url in events["requests"]:
        if url.startswith("data:") or url.startswith("blob:"):
            continue
        if url.startswith(base_url + "/") or url == base_url:
            continue
        external.append(url)
    return external


def _new_report(check_id, ac, title):
    return {
        "check_id": check_id,
        "ac": ac,
        "title": title,
        "passed": True,
        "issues": [],
        "first_error": None,
        "evidence": {},
    }


def _check(report, condition, code, detail=""):
    if condition:
        return True
    detail_text = str(detail)
    report["issues"].append({"code": code, "detail": detail_text})
    if report["first_error"] is None:
        report["first_error"] = "%s: %s" % (code, detail_text) if detail_text else code
    report["passed"] = False
    return False


def _font_list(value):
    return tuple(
        part.strip().strip('"').strip("'")
        for part in str(value or "").split(",")
        if part.strip()
    )


def _normalize_hex(value):
    return str(value or "").strip().upper()


def _normalize_text(value):
    return "".join(str(value or "").split())


def _rgb(hex_color):
    raw = str(hex_color).lstrip("#")
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    return "rgb(%d, %d, %d)" % (
        int(raw[0:2], 16),
        int(raw[2:4], 16),
        int(raw[4:6], 16),
    )


def _matrix_angle(transform):
    text = str(transform or "")
    if not text.startswith("matrix("):
        return None
    parts = text[len("matrix("):-1].split(",")
    if len(parts) < 4:
        return None
    a = float(parts[0])
    b = float(parts[1])
    import math

    return math.degrees(math.atan2(b, a))


def validate_tokens_contract(observed):
    """Independent validator for the frozen paper/ink contract."""
    if not isinstance(observed, dict):
        raise AssertionError("TOKEN_OBSERVATION_INVALID: observation must be an object")
    css_vars = observed.get("css_vars")
    if not isinstance(css_vars, dict):
        raise AssertionError("TOKEN_OBSERVATION_INVALID: missing css_vars")
    for name, expected in EXPECTED_VARS.items():
        actual = _normalize_hex(css_vars.get(name))
        if actual != expected:
            raise AssertionError(
                "PAPER_TOKEN_MISMATCH: %s expected %s got %r"
                % (name, expected, css_vars.get(name))
            )
    circles = css_vars.get("--circles", "")
    parsed_circles = tuple(
        _normalize_hex(item)
        for item in str(circles).split(",")
        if item.strip()
    )
    if parsed_circles != EXPECTED_CIRCLES:
        raise AssertionError(
            "CIRCLE_ORDER_MISMATCH: expected %r got %r"
            % (EXPECTED_CIRCLES, parsed_circles)
        )
    circle_fills = tuple(observed.get("circle_fills") or ())
    if circle_fills != EXPECTED_CIRCLE_FILLS:
        raise AssertionError(
            "CIRCLE_FILL_MISMATCH: expected %r got %r"
            % (EXPECTED_CIRCLE_FILLS, circle_fills)
        )

    if _font_list(css_vars.get("--serif")) != EXPECTED_FONTS["serif"]:
        raise AssertionError(
            "FONT_STACK_MISMATCH: --serif=%r" % css_vars.get("--serif")
        )
    if _font_list(css_vars.get("--seal")) != EXPECTED_FONTS["seal"]:
        raise AssertionError(
            "FONT_STACK_MISMATCH: --seal=%r" % css_vars.get("--seal")
        )
    if _font_list(css_vars.get("--num")) != EXPECTED_FONTS["num"]:
        raise AssertionError(
            "FONT_STACK_MISMATCH: --num=%r" % css_vars.get("--num")
        )
    for key, observed_key in (
        ("serif", "body_font"),
        ("seal", "seal_font"),
        ("num", "num_font"),
    ):
        if _font_list(observed.get(observed_key))[:len(EXPECTED_FONTS[key])] != EXPECTED_FONTS[key]:
            raise AssertionError(
                "COMPUTED_FONT_MISMATCH: %s=%r"
                % (observed_key, observed.get(observed_key))
            )

    if observed.get("body_background") != _rgb("#E9DFC9"):
        raise AssertionError(
            "BODY_PAPER_MISMATCH: %r" % observed.get("body_background")
        )
    if observed.get("body_color") != _rgb("#15120E"):
        raise AssertionError(
            "BODY_INK_MISMATCH: %r" % observed.get("body_color")
        )

    before_bg = str(observed.get("body_before_background") or "")
    if before_bg.count("radial-gradient") < 2:
        raise AssertionError("PAPER_WARM_GRADIENT_MISSING: %r" % before_bg)
    if "repeating-linear-gradient(7deg" not in before_bg:
        raise AssertionError("PAPER_CURTAIN_7DEG_MISSING: %r" % before_bg)
    if "repeating-linear-gradient(95deg" not in before_bg:
        raise AssertionError("PAPER_CURTAIN_95DEG_MISSING: %r" % before_bg)

    if observed.get("grain_mix_blend") != "multiply":
        raise AssertionError(
            "GRAIN_BLEND_MISMATCH: %r" % observed.get("grain_mix_blend")
        )
    if observed.get("grain_svg_rect_blend") != "multiply":
        raise AssertionError(
            "GRAIN_RECT_BLEND_MISMATCH: %r" % observed.get("grain_svg_rect_blend")
        )
    turbulence = observed.get("turbulence") or {}
    if turbulence.get("type") != "fractalNoise":
        raise AssertionError("TURBULENCE_TYPE_MISMATCH: %r" % turbulence)
    if str(turbulence.get("baseFrequency")) != "0.82":
        raise AssertionError("TURBULENCE_FREQUENCY_MISMATCH: %r" % turbulence)
    if str(turbulence.get("numOctaves")) != "2":
        raise AssertionError("TURBULENCE_OCTAVES_MISMATCH: %r" % turbulence)

    grain_bg = str(observed.get("grain_background") or "")
    if "url(" not in grain_bg:
        raise AssertionError("PAPER_GRAIN_BACKGROUND_MISSING: %r" % grain_bg)
    if "data:" not in grain_bg and ("http://" in grain_bg or "https://" in grain_bg):
        raise AssertionError("EXTERNAL_TEXTURE_PRESENT: %r" % grain_bg)
    external_urls = observed.get("external_background_urls") or []
    if external_urls:
        raise AssertionError("EXTERNAL_TEXTURE_PRESENT: %r" % (external_urls,))
    if observed.get("external_requests"):
        raise AssertionError("EXTERNAL_REQUEST_PRESENT: %r" % (observed["external_requests"],))

    banned_globals = observed.get("banned_globals") or {}
    for library, present in banned_globals.items():
        if present:
            raise AssertionError("BANNED_CHART_LIBRARY_PRESENT: %s" % library)
    banned_scripts = observed.get("banned_scripts") or []
    if banned_scripts:
        raise AssertionError("BANNED_SKIN_PRESENT: %r" % (banned_scripts,))
    if int(observed.get("native_svg_count") or 0) <= 0:
        raise AssertionError("NATIVE_SVG_MISSING: %r" % observed.get("native_svg_count"))
    if int(observed.get("native_canvas_count") or 0) <= 0:
        raise AssertionError("NATIVE_CANVAS_MISSING: %r" % observed.get("native_canvas_count"))
    return True


TOKENS_OBSERVATION_JS = r"""
() => {
  const rootStyle = getComputedStyle(document.documentElement);
  const names = [
    "--paper","--paper2","--paper3","--bright","--shadow1","--shadow2",
    "--dark","--ink","--ink2","--ink3","--ink4","--ink5","--gray1",
    "--gray2","--red","--red2","--red3","--blue","--blue2",
    "--c1","--c2","--c3","--c4","--c5","--c6","--circles",
    "--serif","--seal","--num"
  ];
  const cssVars = {};
  for (const name of names) cssVars[name] = rootStyle.getPropertyValue(name).trim();
  const grain = document.querySelector(".paper-grain");
  const grainSvgRect = document.querySelector(".paper-grain svg rect");
  const turb = document.querySelector("#paperNoise feTurbulence");
  const sealProbe = document.querySelector(".pro-seal-main");
  const numProbe = document.querySelector(".pro-dates") || document.querySelector(".pro-title");
  const externalBackgrounds = [];
  for (const element of Array.from(document.querySelectorAll("*"))) {
    const bg = getComputedStyle(element).backgroundImage || "";
    if (/url\(\s*['"]?https?:\/\//i.test(bg)) externalBackgrounds.push(bg);
  }
  const bannedScripts = Array.from(document.querySelectorAll("script[src]"))
    .map((script) => script.getAttribute("src") || "")
    .filter((src) => /(echarts|chart(?:\.min)?\.js|chart\.umd|d3(?:\.min)?\.js|\/d3@)/i.test(src));
  return {
    css_vars: cssVars,
    body_background: getComputedStyle(document.body).backgroundColor,
    body_color: getComputedStyle(document.body).color,
    body_font: getComputedStyle(document.body).fontFamily,
    body_before_background: getComputedStyle(document.body, "::before").backgroundImage,
    grain_mix_blend: grain ? getComputedStyle(grain).mixBlendMode : null,
    grain_background: grain ? getComputedStyle(grain).backgroundImage : null,
    grain_svg_rect_blend: grainSvgRect ? getComputedStyle(grainSvgRect).mixBlendMode : null,
    turbulence: turb ? {
      type: turb.getAttribute("type"),
      baseFrequency: turb.getAttribute("baseFrequency"),
      numOctaves: turb.getAttribute("numOctaves")
    } : null,
    seal_font: sealProbe ? getComputedStyle(sealProbe).fontFamily : null,
    num_font: numProbe ? getComputedStyle(numProbe).fontFamily : null,
    external_background_urls: externalBackgrounds,
    banned_globals: {
      echarts: typeof window.echarts !== "undefined",
      Chart: typeof window.Chart !== "undefined",
      d3: typeof window.d3 !== "undefined"
    },
    banned_scripts: bannedScripts
  };
}
"""


def tokens(session=None):
    """AC-13 / W.tokens: computed paper/ink tokens, fonts, texture and native graphics."""
    report = _new_report("W.tokens", "AC-13", "宣纸水墨色板、字体、纸纹与原生图形")
    with _session_scope(session) as active:
        with active.scenario(1440, 900) as (page, events):
            _goto_entry(page, active, 900)
            observed = page.evaluate(TOKENS_OBSERVATION_JS)

            page.evaluate("window.HBH_STORE.navigate('river')")
            page.wait_for_timeout(700)
            observed["circle_fills"] = page.evaluate(
                """() => Array.from(document.querySelectorAll('#river .river-legend-item rect'))
                  .map((rect) => getComputedStyle(rect).fill)"""
            )

            page.evaluate("window.HBH_STORE.navigate('brush')")
            page.wait_for_timeout(500)
            observed["native_canvas_count"] = page.evaluate(
                "document.querySelectorAll('#brush canvas').length"
            )
            observed["native_svg_count"] = page.evaluate(
                "document.querySelectorAll('#map svg, #atlas svg, #river svg, #brush svg, body > svg').length"
            )
            observed["external_requests"] = _external_requests(events, active.base_url)
            report["evidence"]["observed"] = observed
            try:
                validate_tokens_contract(observed)
            except AssertionError as exc:
                _check(report, False, "TOKEN_CONTRACT", str(exc))
            _check(report, not events["console_errors"], "CONSOLE_ERROR",
                   events["console_errors"])
            _check(report, not events["page_errors"], "PAGE_ERROR",
                   events["page_errors"])
            _check(report, not events["http_errors"], "HTTP_ERROR",
                   events["http_errors"])
    return report


def shell(session=None):
    """AC-12 / W.shell: five isolated fixed layers, shared nav, B01 health."""
    report = _new_report("W.shell", "AC-12", "五层共享导航、单源状态与五屏健康")
    with _session_scope(session) as active:
        with active.scenario(1440, 900) as (page, events):
            _goto_entry(page, active, 500)

            initial = page.evaluate(
                """() => ({
                  sectionIds: Array.from(document.querySelectorAll('section.screen')).map((s) => s.id),
                  sectionStyles: Array.from(document.querySelectorAll('section.screen')).map((s) => {
                    const cs = getComputedStyle(s);
                    return {
                      id: s.id,
                      position: cs.position,
                      top: cs.top, right: cs.right, bottom: cs.bottom, left: cs.left,
                      display: cs.display,
                      active: s.classList.contains('active'),
                      ariaHidden: s.getAttribute('aria-hidden'),
                      inert: Boolean(s.inert)
                    };
                  }),
                  navCount: document.querySelectorAll('#hbh-nav').length,
                  navBrand: (document.querySelector('#hbh-nav .brand') || {}).textContent || '',
                  navButtons: Array.from(document.querySelectorAll('#hbh-nav [data-go]')).map((b) => b.dataset.go),
                  dataScripts: Array.from(document.querySelectorAll('script[src]'))
                    .map((s) => s.getAttribute('src') || '')
                    .filter((src) => src.indexOf('data/') === 0),
                  inlineScripts: document.querySelectorAll('script:not([src])').length,
                  globals: {
                    journey: Boolean(window.LIFE_JOURNEY),
                    overview: Boolean(window.HBH_OVERVIEW),
                    atlas: Boolean(window.HBH_ATLAS),
                    river: Boolean(window.HBH_RIVER),
                    brush: Boolean(window.HBH_BRUSH),
                    labels: Boolean(window.HBH_CUSTOM_LABELS),
                    store: Boolean(window.HBH_STORE)
                  },
                  stateSlices: (() => {
                    const state = window.HBH_STORE.getState();
                    return {
                      screen: state.screen,
                      map: Boolean(state.map),
                      atlas: Boolean(state.atlas),
                      river: Boolean(state.river),
                      brush: Boolean(state.brush),
                      nav: Boolean(state.nav),
                      viewport: state.viewport
                    };
                  })(),
                  hash: location.hash
                })"""
            )
            report["evidence"]["initial"] = initial

            _check(report, tuple(initial["sectionIds"]) == SCREENS,
                   "FIVE_LAYERS_MISSING", initial["sectionIds"])
            for info in initial["sectionStyles"]:
                _check(report, info["position"] == "fixed",
                       "LAYER_NOT_FIXED", info)
                _check(report, info["top"] == "0px" and info["right"] == "0px" and
                       info["bottom"] == "0px" and info["left"] == "0px",
                       "LAYER_INSET_MISMATCH", info)
            _check(report, initial["navCount"] == 1, "SHARED_NAV_COUNT",
                   initial["navCount"])
            _check(report, initial["navBrand"].strip() == "数字黄宾虹",
                   "NAV_BRAND_MISMATCH", initial["navBrand"])
            _check(report, tuple(initial["navButtons"]) == SCREENS,
                   "NAV_BUTTONS_MISMATCH", initial["navButtons"])
            _check(report, len(initial["dataScripts"]) == 6,
                   "EXTERNAL_DATA_SCRIPT_COUNT", initial["dataScripts"])
            _check(report, initial["inlineScripts"] == 0,
                   "INLINE_DATA_SCRIPT_PRESENT", initial["inlineScripts"])
            _check(report, all(initial["globals"].values()),
                   "DATA_GLOBAL_MISSING", initial["globals"])
            _check(report, all(initial["stateSlices"][k] for k in
                               ("map", "atlas", "river", "brush", "nav")),
                   "STATE_SLICE_MISSING", initial["stateSlices"])
            _check(report, initial["hash"] == "#prologue",
                   "INITIAL_HASH_MISMATCH", initial["hash"])

            def screen_snapshot(expected):
                return page.evaluate(
                    """(expected) => {
                      const sections = Array.from(document.querySelectorAll('section.screen'));
                      const activeSections = sections.filter((s) => s.classList.contains('active'));
                      const visibleSections = sections.filter((s) => getComputedStyle(s).display !== 'none');
                      const activeSection = document.getElementById(expected);
                      const rect = activeSection ? activeSection.getBoundingClientRect() : null;
                      const activeButtons = Array.from(document.querySelectorAll('#hbh-nav [data-go]'))
                        .filter((b) => b.classList.contains('active'))
                        .map((b) => b.dataset.go);
                      const currentButtons = Array.from(document.querySelectorAll('#hbh-nav [data-go][aria-current="page"]'))
                        .map((b) => b.dataset.go);
                      const button = document.querySelector('#hbh-nav [data-go="' + expected + '"]');
                      const buttonStyle = button ? getComputedStyle(button) : null;
                      return {
                        expected,
                        active: activeSections.map((s) => s.id),
                        visible: visibleSections.map((s) => s.id),
                        activeButtons,
                        currentButtons,
                        hash: location.hash,
                        storeScreen: window.HBH_STORE.getState().screen,
                        activeAriaHidden: activeSection ? activeSection.getAttribute('aria-hidden') : null,
                        activeInert: activeSection ? Boolean(activeSection.inert) : null,
                        otherStates: sections.filter((s) => s.id !== expected).map((s) => ({
                          id: s.id,
                          ariaHidden: s.getAttribute('aria-hidden'),
                          inert: Boolean(s.inert),
                          display: getComputedStyle(s).display
                        })),
                        rect: rect ? {x: rect.x, y: rect.y, width: rect.width, height: rect.height} : null,
                        viewport: {width: innerWidth, height: innerHeight},
                        childCount: activeSection ? activeSection.children.length : 0,
                        buttonBackground: buttonStyle ? buttonStyle.backgroundColor : null,
                        buttonColor: buttonStyle ? buttonStyle.color : null
                      };
                    }""",
                    expected,
                )

            visited = []
            for target in SCREENS:
                if target != "prologue":
                    page.mouse.move(720, 20)
                    page.wait_for_timeout(80)
                    page.locator('#hbh-nav [data-go="%s"]' % target).click()
                _wait_loaded_images(page)
                page.wait_for_timeout(350)
                snap = screen_snapshot(target)
                visited.append(target)
                _check(report, snap["active"] == [target] and snap["visible"] == [target],
                       "ACTIVE_LAYER_MISMATCH", snap)
                _check(report, snap["hash"] == "#" + target,
                       "HASH_SCREEN_MISMATCH", snap)
                _check(report, snap["storeScreen"] == target,
                       "STORE_SCREEN_MISMATCH", snap)
                _check(report, snap["activeButtons"] == [target] and
                       snap["currentButtons"] == [target],
                       "ACTIVE_NAV_MISMATCH", snap)
                _check(report, snap["activeAriaHidden"] == "false" and
                       snap["activeInert"] is False,
                       "ACTIVE_ACCESSIBILITY_MISMATCH", snap)
                for other in snap["otherStates"]:
                    _check(report, other["ariaHidden"] == "true" and
                           other["inert"] is True and other["display"] == "none",
                           "HIDDEN_LAYER_INTERACTIVE", other)
                rect = snap["rect"] or {}
                _check(report, abs(rect.get("x", -1)) <= 1 and
                       abs(rect.get("y", -1)) <= 1 and
                       abs(rect.get("width", 0) - snap["viewport"]["width"]) <= 1 and
                       abs(rect.get("height", 0) - snap["viewport"]["height"]) <= 1,
                       "ACTIVE_LAYER_NOT_FULLSCREEN", snap)
                _check(report, snap["childCount"] > 0,
                       "SCREEN_NOT_MOUNTED", target)
                _check(report, snap["buttonBackground"] == "rgb(184, 109, 79)" and
                       snap["buttonColor"] == "rgb(255, 255, 255)",
                       "ACTIVE_NAV_STYLE", snap)

                # Hidden layer must not respond to a click or change the active screen.
                hidden_response = page.evaluate(
                    """(target) => {
                      const hidden = Array.from(document.querySelectorAll('section.screen'))
                        .find((s) => s.id !== target);
                      if (!hidden) return {ok: false};
                      hidden.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}));
                      return {
                        ok: true,
                        screen: window.HBH_STORE.getState().screen,
                        hash: location.hash,
                        active: Array.from(document.querySelectorAll('section.screen.active'))
                          .map((s) => s.id)
                      };
                    }""",
                    target,
                )
                _check(report, hidden_response.get("screen") == target and
                       hidden_response.get("hash") == "#" + target and
                       hidden_response.get("active") == [target],
                       "HIDDEN_LAYER_RESPONDED", hidden_response)

                # Repeated activation of the same nav item must stay on that screen.
                if target == "atlas":
                    page.mouse.move(720, 20)
                    page.wait_for_timeout(80)
                    page.locator('#hbh-nav [data-go="atlas"]').click()
                    page.wait_for_timeout(150)
                    repeat_snap = screen_snapshot("atlas")
                    _check(report, repeat_snap["active"] == ["atlas"] and
                           repeat_snap["activeButtons"] == ["atlas"] and
                           repeat_snap["hash"] == "#atlas",
                           "REPEATED_CLICK_TOGGLED", repeat_snap)

                    # B01: traverse every modal/popup health path on atlas.
                    popups = []
                    page.locator('.atlas-plaque[data-name="黄山"]').click()
                    page.wait_for_timeout(400)
                    popup_state = _popup_state(page)
                    popups.append("place-modal")
                    _check(report, popup_state.get("atlas-modal") == "open",
                           "PLACE_MODAL_NOT_OPEN", popup_state)
                    page.locator('#atlas-modal li[data-work-id]').first.click()
                    page.wait_for_timeout(400)
                    popup_state = _popup_state(page)
                    popups.append("work-detail")
                    _check(report,
                           popup_state.get("atlas-detail") == "open" or
                           popup_state.get("atlas-viewer") == "open",
                           "WORK_DETAIL_NOT_OPEN", popup_state)
                    if popup_state.get("atlas-detail") == "open":
                        thumb = page.locator('#atlas-modal li[data-work-id]:has(img)').first
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(150)
                        page.locator('.atlas-plaque[data-name="黄山"]').click()
                        page.wait_for_timeout(250)
                        if thumb.count() > 0:
                            page.locator('#atlas-modal li[data-work-id]:has(img)').first.click()
                            page.wait_for_timeout(400)
                            viewer_state = _popup_state(page)
                            popups.append("viewer-or-detail")
                            _check(report,
                                   viewer_state.get("atlas-viewer") == "open" or
                                   viewer_state.get("atlas-detail") == "open",
                                   "VIEWER_NOT_OPEN", viewer_state)
                            if viewer_state.get("atlas-detail") == "open":
                                detail_img = page.locator(".atlas-detail-img").first
                                if detail_img.count() > 0:
                                    detail_img.click()
                                    page.wait_for_timeout(400)
                                    viewer_state = _popup_state(page)
                                    popups.append("scroll-viewer")
                                    _check(report, viewer_state.get("atlas-viewer") == "open",
                                           "VIEWER_NOT_OPEN", viewer_state)
                    for _ in range(4):
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(100)
                    page.locator('.cat-pill').first.click()
                    page.wait_for_timeout(350)
                    cat_state = _popup_state(page)
                    popups.append("category-modal")
                    _check(report, cat_state.get("atlas-modal") == "open",
                           "CATEGORY_MODAL_NOT_OPEN", cat_state)
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(200)
                    report["evidence"]["atlas_popups"] = popups

            page.evaluate("window.HBH_STORE.navigate('prologue')")
            page.wait_for_timeout(250)
            page.click("#assistant")
            page.wait_for_timeout(300)
            chat_state = _popup_state(page)
            _check(report, chat_state.get("chat-win") == "open",
                   "ASSISTANT_DIALOG_NOT_OPEN", chat_state)
            page.keyboard.press("Escape")
            page.wait_for_timeout(150)

            _wait_loaded_images(page)
            broken_images = page.evaluate(
                """() => Array.from(document.images)
                  .filter((img) => {
                    const src = img.getAttribute('src');
                    return src && img.complete && img.naturalWidth === 0;
                  })
                  .map((img) => img.getAttribute('src'))"""
            )
            external = _external_requests(events, active.base_url)
            report["evidence"].update({
                "screens_visited": visited,
                "console_errors": list(events["console_errors"]),
                "page_errors": list(events["page_errors"]),
                "http_errors": list(events["http_errors"]),
                "failed_requests": list(events["failed_requests"]),
                "broken_images": broken_images,
                "external_requests": external,
                "browser_engine": active.engine,
                "browser_version": active.browser_version,
            })
            _check(report, not events["console_errors"], "CONSOLE_ERROR",
                   events["console_errors"])
            _check(report, not events["page_errors"], "PAGE_ERROR",
                   events["page_errors"])
            _check(report, not events["http_errors"], "HTTP_ERROR",
                   events["http_errors"])
            _check(report, not events["failed_requests"], "REQUEST_FAILED",
                   events["failed_requests"])
            _check(report, not broken_images, "BROKEN_IMAGE", broken_images)
            _check(report, not external, "EXTERNAL_REQUEST", external)
    return report


def _popup_state(page):
    return page.evaluate(
        """() => {
          const result = {};
          for (const id of ['atlas-modal', 'atlas-detail', 'atlas-viewer', 'chat-win']) {
            const el = document.getElementById(id);
            if (!el) { result[id] = 'missing'; continue; }
            result[id] = el.classList.contains('open') ? 'open' :
              (getComputedStyle(el).display !== 'none' ? 'visible' : 'closed');
          }
          return result;
        }"""
    )


def _navigation_snapshot(page, expected):
    return page.evaluate(
        """(expected) => ({
          hash: location.hash,
          screen: window.HBH_STORE.getState().screen,
          active: Array.from(document.querySelectorAll('section.screen.active')).map((s) => s.id),
          activeButtons: Array.from(document.querySelectorAll('#hbh-nav [data-go].active'))
            .map((b) => b.dataset.go),
          currentButtons: Array.from(document.querySelectorAll('#hbh-nav [data-go][aria-current="page"]'))
            .map((b) => b.dataset.go),
          expected,
          url: location.href
        })""",
        expected,
    )


def navigation(session=None):
    """AC-14 / W.navigation: hash sync, B02 width/keys, edit guards and navigation timing."""
    report = _new_report("W.navigation", "AC-14", "导航、按键、hash 同步与休眠重算")
    with _session_scope(session) as active:
        with active.scenario(1440, 900) as (page, events):
            _goto_entry(page, active, 300)

            # Direct hash navigation in both directions and invalid hash fallback.
            hash_checks = []
            for target in ("map", "atlas", "river", "brush", "prologue"):
                page.evaluate("(value) => { location.hash = value; }", "#" + target)
                page.wait_for_timeout(180)
                snap = _navigation_snapshot(page, target)
                hash_checks.append(snap)
                _check(report, snap["hash"] == "#" + target and
                       snap["screen"] == target and snap["active"] == [target] and
                       snap["activeButtons"] == [target] and
                       snap["currentButtons"] == [target],
                       "HASH_NAVIGATION_MISMATCH", snap)
            page.evaluate("location.hash = '#not-a-screen'")
            page.wait_for_timeout(220)
            invalid_snap = _navigation_snapshot(page, "prologue")
            report["evidence"]["invalid_hash"] = invalid_snap
            _check(report, invalid_snap["hash"] == "#prologue" and
                   invalid_snap["screen"] == "prologue" and
                   invalid_snap["active"] == ["prologue"] and
                   invalid_snap["activeButtons"] == ["prologue"],
                   "INVALID_HASH_NOT_FALLBACK", invalid_snap)

            # S3.1/B02: actual browser key presses of ']' five times from prologue.
            page.evaluate("window.HBH_STORE.navigate('prologue')")
            page.evaluate("if (document.activeElement) document.activeElement.blur()")
            page.wait_for_timeout(200)
            bracket_sequence = []
            expected_screens = ("map", "atlas", "river", "brush", "prologue")
            for index, expected in enumerate(expected_screens, start=1):
                page.keyboard.press("]")
                page.wait_for_timeout(140)
                snap = _navigation_snapshot(page, expected)
                snap["step"] = index
                snap["key"] = "]"
                bracket_sequence.append(snap)
                _check(report, snap["hash"] == "#" + expected and
                       snap["screen"] == expected and snap["active"] == [expected] and
                       snap["activeButtons"] == [expected] and
                       snap["currentButtons"] == [expected],
                       "BRACKET_SEQUENCE_MISMATCH", snap)
            report["evidence"]["bracket_sequence"] = bracket_sequence
            report["evidence"]["actual_key"] = "]"
            report["evidence"]["physical_alt_tab"] = "pending_unverified"
            report["evidence"]["system_intercept"] = "unverified_synthetic_only"

            # Three editing-state negatives: input, editable area, IME composing.
            edit_results = []
            page.evaluate("window.HBH_STORE.navigate('prologue')")
            page.wait_for_timeout(150)

            page.click("#assistant")
            page.wait_for_timeout(250)
            page.locator("#chat-input").click()
            page.locator("#chat-input").fill("")
            page.keyboard.press("]")
            page.wait_for_timeout(120)
            input_state = _navigation_snapshot(page, "prologue")
            input_state["inputValue"] = page.locator("#chat-input").input_value()
            edit_results.append({"kind": "input", **input_state})
            _check(report, input_state["hash"] == "#prologue" and
                   input_state["screen"] == "prologue" and
                   input_state["active"] == ["prologue"] and
                   input_state["inputValue"].endswith("]"),
                   "INPUT_BRACKET_SWITCHED", input_state)
            page.keyboard.press("Escape")
            page.wait_for_timeout(150)

            page.evaluate(
                """() => {
                  const holder = document.createElement('div');
                  holder.id = 'shell-edit-probe';
                  holder.contentEditable = 'true';
                  holder.textContent = '编辑区';
                  holder.style.cssText = 'position:fixed;left:40px;top:120px;width:180px;height:44px;z-index:9999;background:#fff;';
                  document.body.appendChild(holder);
                }"""
            )
            page.locator("#shell-edit-probe").click()
            page.keyboard.press("End")
            page.keyboard.press("]")
            page.wait_for_timeout(120)
            editable_state = _navigation_snapshot(page, "prologue")
            editable_state["editableText"] = page.locator("#shell-edit-probe").inner_text()
            edit_results.append({"kind": "contenteditable", **editable_state})
            _check(report, editable_state["hash"] == "#prologue" and
                   editable_state["screen"] == "prologue" and
                   editable_state["active"] == ["prologue"] and
                   editable_state["editableText"].endswith("]"),
                   "EDITABLE_BRACKET_SWITCHED", editable_state)
            page.evaluate("document.getElementById('shell-edit-probe').remove()")

            page.evaluate(
                """() => {
                  const holder = document.createElement('div');
                  holder.id = 'shell-ime-probe';
                  holder.contentEditable = 'true';
                  holder.textContent = '组字';
                  holder.style.cssText = 'position:fixed;left:40px;top:180px;width:180px;height:44px;z-index:9999;background:#fff;';
                  document.body.appendChild(holder);
                  holder.focus();
                  holder.dispatchEvent(new CompositionEvent('compositionstart', {bubbles: true, data: 'ni'}));
                  const event = new KeyboardEvent('keydown', {
                    key: ']', code: 'BracketRight', isComposing: true,
                    keyCode: 229, which: 229, bubbles: true, cancelable: true
                  });
                  holder.dispatchEvent(event);
                  holder.dispatchEvent(new CompositionEvent('compositionend', {bubbles: true, data: 'ni'}));
                  if (event.defaultPrevented) window.__shellImePrevented = true;
                }"""
            )
            page.wait_for_timeout(120)
            ime_state = _navigation_snapshot(page, "prologue")
            ime_state["composingEvent"] = "synthetic-keydown-isComposing"
            edit_results.append({"kind": "ime_composing", **ime_state})
            _check(report, ime_state["hash"] == "#prologue" and
                   ime_state["screen"] == "prologue" and
                   ime_state["active"] == ["prologue"],
                   "IME_BRACKET_SWITCHED", ime_state)
            page.evaluate("document.getElementById('shell-ime-probe').remove()")
            report["evidence"]["edit_negatives"] = edit_results

            # Alt+Tab cycle as received by the page; synthetic delivery is recorded honestly.
            page.evaluate("window.HBH_STORE.navigate('prologue')")
            page.evaluate("if (document.activeElement) document.activeElement.blur()")
            page.wait_for_timeout(150)
            page.keyboard.press("Alt+Tab")
            page.wait_for_timeout(180)
            alt_tab_state = _navigation_snapshot(page, "map")
            alt_tab_state["delivery"] = "browser_cdp_keyboard_synthetic"
            report["evidence"]["alt_tab_cycle"] = alt_tab_state
            _check(report, alt_tab_state["hash"] == "#map" and
                   alt_tab_state["screen"] == "map" and
                   alt_tab_state["active"] == ["map"] and
                   alt_tab_state["activeButtons"] == ["map"],
                   "ALT_TAB_CYCLE_MISMATCH", alt_tab_state)

            # Navigation reveal / hover keep / 2.2s auto-hide.
            page.evaluate("window.HBH_STORE.navigate('prologue')")
            page.evaluate("window.HBH_STORE.hideNav()")
            page.wait_for_timeout(650)
            hidden_before = _nav_open(page)
            page.mouse.move(720, 64)
            page.wait_for_timeout(300)
            edge_open = _nav_open(page)
            nav_box = page.locator("#hbh-nav").bounding_box()
            report["evidence"]["hot_edge"] = {
                "y": 64,
                "hidden_before": hidden_before,
                "open": edge_open,
                "nav_box": nav_box,
                "viewport": page.viewport_size,
            }
            _check(report, hidden_before is False and edge_open is True,
                   "TOP_EDGE_HOTZONE_MISMATCH", report["evidence"]["hot_edge"])
            _check(report, nav_box is not None and nav_box["y"] >= 0 and
                   nav_box["width"] < 1440,
                   "NAV_NOT_CAPSULE_OR_OFFSCREEN", nav_box)

            nav_center_x = nav_box["x"] + nav_box["width"] / 2 if nav_box else 720
            nav_center_y = nav_box["y"] + nav_box["height"] / 2 if nav_box else 30
            page.mouse.move(nav_center_x, nav_center_y)
            page.wait_for_timeout(2500)
            hover_kept = _nav_open(page)
            page.mouse.move(720, 320)
            page.wait_for_timeout(900)
            still_open_early = _nav_open(page)
            page.wait_for_timeout(1600)
            closed_later = _nav_open(page)
            report["evidence"]["hover_autohide"] = {
                "hover_kept": hover_kept,
                "open_after_900ms": still_open_early,
                "closed_after_2500ms": closed_later,
            }
            _check(report, hover_kept is True,
                   "HOVER_DID_NOT_KEEP_NAV", report["evidence"]["hover_autohide"])
            _check(report, still_open_early is True and closed_later is False,
                   "AUTOHIDE_TIMING_MISMATCH", report["evidence"]["hover_autohide"])

            # Lazy initialization, offscreen suspension and resize debounce recalculation.
            page.evaluate("window.HBH_STORE.navigate('prologue')")
            page.wait_for_timeout(150)
            page.evaluate("window.HBH_STORE.navigate('map')")
            _wait_loaded_images(page)
            page.wait_for_timeout(600)
            map_state_enter = page.evaluate(
                """() => {
                  const state = window.HBH_STORE.getState();
                  const map = document.getElementById('map');
                  return {
                    screen: state.screen,
                    frameActive: state.map.frameActive,
                    playing: state.map.playing,
                    childCount: map.children.length,
                    rect: (() => {
                      const r = map.getBoundingClientRect();
                      return {x: r.x, y: r.y, width: r.width, height: r.height};
                    })()
                  };
                }"""
            )
            page.evaluate("window.HBH_STORE.navigate('river')")
            page.wait_for_timeout(250)
            map_state_leave = page.evaluate(
                """() => {
                  const state = window.HBH_STORE.getState();
                  return {screen: state.screen, frameActive: state.map.frameActive,
                          playing: state.map.playing, paused: state.map.paused};
                }"""
            )
            page.evaluate("window.HBH_STORE.navigate('map')")
            page.wait_for_timeout(350)
            map_state_return = page.evaluate(
                """() => {
                  const state = window.HBH_STORE.getState();
                  return {screen: state.screen, childCount: document.getElementById('map').children.length,
                          active: document.querySelectorAll('#map.active').length};
                }"""
            )
            report["evidence"]["map_lifecycle"] = {
                "enter": map_state_enter,
                "leave": map_state_leave,
                "return": map_state_return,
            }
            _check(report, map_state_enter["childCount"] > 0 and
                   map_state_enter["screen"] == "map",
                   "MAP_NOT_LAZILY_MOUNTED", map_state_enter)
            _check(report, map_state_leave["screen"] == "river" and
                   map_state_leave["frameActive"] is False and
                   map_state_leave["playing"] is False,
                   "MAP_FRAME_NOT_SUSPENDED", map_state_leave)
            _check(report, map_state_return["screen"] == "map" and
                   map_state_return["childCount"] > 0 and
                   map_state_return["active"] == 1,
                   "MAP_NOT_RESTORED", map_state_return)

            page.evaluate("window.HBH_STORE.navigate('prologue')")
            page.wait_for_timeout(200)
            before_resize = page.evaluate(
                """() => ({
                  width: window.HBH_STORE.getState().viewport.width,
                  height: window.HBH_STORE.getState().viewport.height,
                  generation: window.HBH_STORE.getState().viewport.generation,
                  zoom: getComputedStyle(document.querySelector('.pro-cols')).zoom
                })"""
            )
            page.set_viewport_size({"width": 1100, "height": 800})
            page.wait_for_timeout(450)
            after_resize = page.evaluate(
                """() => ({
                  width: window.HBH_STORE.getState().viewport.width,
                  height: window.HBH_STORE.getState().viewport.height,
                  generation: window.HBH_STORE.getState().viewport.generation,
                  zoom: parseFloat(getComputedStyle(document.querySelector('.pro-cols')).zoom)
                })"""
            )
            report["evidence"]["resize"] = {
                "before": before_resize,
                "after": after_resize,
                "expected_zoom": 1100 / 1118,
            }
            _check(report, after_resize["width"] == 1100 and
                   after_resize["height"] == 800 and
                   after_resize["generation"] > before_resize["generation"],
                   "RESIZE_VIEWPORT_NOT_UPDATED", report["evidence"]["resize"])
            _check(report, abs(after_resize["zoom"] - 1100 / 1118) < 0.002,
                   "RESIZE_RECALC_MISMATCH", report["evidence"]["resize"])

            _wait_loaded_images(page)
            external = _external_requests(events, active.base_url)
            report["evidence"].update({
                "console_errors": list(events["console_errors"]),
                "page_errors": list(events["page_errors"]),
                "http_errors": list(events["http_errors"]),
                "external_requests": external,
            })
            _check(report, not events["console_errors"], "CONSOLE_ERROR",
                   events["console_errors"])
            _check(report, not events["page_errors"], "PAGE_ERROR",
                   events["page_errors"])
            _check(report, not events["http_errors"], "HTTP_ERROR",
                   events["http_errors"])
            _check(report, not external, "EXTERNAL_REQUEST", external)
    return report


def _nav_open(page):
    return page.evaluate("document.getElementById('hbh-nav').classList.contains('open')")


def _prologue_observation(page, width, height):
    return page.evaluate(
        """({width, height}) => {
          const $ = (selector) => document.querySelector(selector);
          const css = (el, pseudo) => el ? getComputedStyle(el, pseudo) : null;
          const rect = (el) => {
            if (!el) return null;
            const r = el.getBoundingClientRect();
            return {x: r.x, y: r.y, width: r.width, height: r.height,
                    right: r.right, bottom: r.bottom};
          };
          const left = $('.pro-left');
          const right = $('.pro-right');
          const cols = $('.pro-cols');
          const wrap = $('.pro-wrap');
          const seal = $('.pro-seal-main');
          const frameSeal = $('.pro-seal-frame');
          const frame = $('.pro-frame');
          const portrait = $('.pro-portrait img');
          const eyebrow = $('.pro-eyebrow');
          const title = $('.pro-title');
          const titleRed = $('.pro-title .red');
          const datesLine = $('.pro-dates .line');
          const meta = $('.pro-meta');
          const bio = $('.pro-bio');
          const quote = $('.pro-quote');
          const button = $('#enter-map');
          const hint = $('.pro-hint');
          const caption = $('.pro-cap');
          const style = (el) => css(el);
          const rightChildren = Array.from(document.querySelectorAll('.pro-right > *'));
          return {
            viewport: {width: innerWidth, height: innerHeight},
            requested: {width, height},
            cols: {
              zoom: parseFloat(css(cols).zoom || '1'),
              flexDirection: css(cols).flexDirection,
              rect: rect(cols)
            },
            left: rect(left),
            right: rect(right),
            wrap: {
              rect: rect(wrap),
              clientWidth: wrap.clientWidth,
              clientHeight: wrap.clientHeight,
              scrollWidth: wrap.scrollWidth,
              scrollHeight: wrap.scrollHeight,
              overflowY: css(wrap).overflowY
            },
            document: {
              scrollWidth: document.documentElement.scrollWidth,
              scrollHeight: document.documentElement.scrollHeight
            },
            layers: {
              count: rightChildren.length,
              delays: rightChildren.map((el) => css(el).animationDelay),
              names: rightChildren.map((el) => css(el).animationName),
              opacity: rightChildren.map((el) => css(el).opacity)
            },
            seal: seal ? {
              rect: rect(seal),
              width: css(seal).width,
              height: css(seal).height,
              top: css(seal).top,
              right: css(seal).right,
              writingMode: css(seal).writingMode,
              fontFamily: css(seal).fontFamily,
              backgroundColor: css(seal).backgroundColor,
              transform: css(seal).transform,
              text: seal.textContent.trim()
            } : null,
            frameSeal: frameSeal ? {
              rect: rect(frameSeal),
              width: css(frameSeal).width,
              height: css(frameSeal).height,
              right: css(frameSeal).right,
              bottom: css(frameSeal).bottom,
              backgroundColor: css(frameSeal).backgroundColor,
              color: css(frameSeal).color,
              borderColor: css(frameSeal).borderColor,
              borderWidth: css(frameSeal).borderWidth,
              fontFamily: css(frameSeal).fontFamily,
              transform: css(frameSeal).transform,
              writingMode: css(frameSeal).writingMode,
              text: frameSeal.textContent.trim()
            } : null,
            frame: frame ? {
              rect: rect(frame),
              width: css(frame).width,
              height: css(frame).height,
              padding: css(frame).padding,
              backgroundImage: css(frame).backgroundImage,
              boxShadow: css(frame).boxShadow,
              afterBorderStyle: css(frame, '::after').borderStyle,
              afterBorderWidth: css(frame, '::after').borderWidth
            } : null,
            portrait: portrait ? {
              src: portrait.getAttribute('src'),
              naturalWidth: portrait.naturalWidth,
              objectPosition: css(portrait).objectPosition,
              filter: css(portrait).filter,
              rect: rect(portrait)
            } : null,
            caption: caption ? {fontSize: css(caption).fontSize, text: caption.textContent.trim()} : null,
            eyebrow: eyebrow ? {
              fontSize: css(eyebrow).fontSize,
              letterSpacing: css(eyebrow).letterSpacing,
              color: css(eyebrow).color,
              text: eyebrow.textContent.trim()
            } : null,
            title: title ? {
              fontSize: css(title).fontSize,
              fontWeight: css(title).fontWeight,
              color: css(title).color,
              redColor: titleRed ? css(titleRed).color : null,
              text: title.textContent.trim()
            } : null,
            dates: {
              text: ($('.pro-dates') || {}).textContent || '',
              lineWidth: datesLine ? css(datesLine).width : null,
              lineHeight: datesLine ? css(datesLine).height : null,
              lineBackground: datesLine ? css(datesLine).backgroundImage : null
            },
            roles: Array.from(document.querySelectorAll('.pro-roles span')).map((el) => el.textContent.trim()),
            meta: meta ? {
              text: meta.innerText,
              borderLeftWidth: css(meta).borderLeftWidth,
              borderLeftColor: css(meta).borderLeftColor,
              gridTemplateColumns: css(meta).gridTemplateColumns
            } : null,
            bio: bio ? {
              text: bio.innerText,
              emColor: bio.querySelector('em') ? css(bio.querySelector('em')).color : null,
              textAlign: css(bio).textAlign
            } : null,
            quote: quote ? {
              text: quote.innerText,
              borderLeftWidth: css(quote).borderLeftWidth,
              borderLeftColor: css(quote).borderLeftColor
            } : null,
            button: button ? {
              text: button.textContent.trim(),
              backgroundColor: css(button).backgroundColor,
              color: css(button).color,
              rect: rect(button),
              visible: css(button).display !== 'none' && css(button).visibility !== 'hidden'
            } : null,
            hint: hint ? hint.textContent.trim() : null,
            bodyBackground: css(document.body).backgroundColor,
            screenBackgrounds: {
              map: css($('#map')).backgroundColor,
              atlas: css($('#atlas')).backgroundColor,
              brush: css($('#brush')).backgroundColor
            }
          };
        }""",
        {"width": width, "height": height},
    )


def _validate_prologue_style(report, obs):
    eyebrow = obs.get("eyebrow") or {}
    _check(report, eyebrow.get("text") == "年谱数字人文 · 卷首",
           "PROLOGUE_EYEBROW_TEXT", eyebrow)
    _check(report, eyebrow.get("fontSize") == "12.5px" and
           abs(float(str(eyebrow.get("letterSpacing", "0")).replace("px", "")) - 5.25) < 0.05 and
           eyebrow.get("color") == "rgb(154, 59, 37)",
           "PROLOGUE_EYEBROW_STYLE", eyebrow)

    title = obs.get("title") or {}
    _check(report, title.get("fontSize") == "88px" and
           title.get("fontWeight") == "800" and
           title.get("color") == "rgb(21, 18, 14)" and
           title.get("redColor") == "rgb(169, 43, 34)" and
           title.get("text") == "黄宾虹",
           "PROLOGUE_TITLE_STYLE", title)

    dates = obs.get("dates") or {}
    dates_text = _normalize_text(dates.get("text"))
    _check(report, "一八六五—一九五五" in dates_text and
           "浙江金华生·安徽歙县籍" in dates_text,
           "PROLOGUE_DATES_TEXT", dates)
    _check(report, dates.get("lineWidth") == "40px" and
           "linear-gradient" in str(dates.get("lineBackground")) and
           "rgb(154, 59, 37)" in str(dates.get("lineBackground")),
           "PROLOGUE_DATES_LINE", dates)

    _check(report, tuple(obs.get("roles") or ()) ==
           ("山水画家", "金石学者", "美术史家", "鉴藏家"),
           "PROLOGUE_ROLES", obs.get("roles"))

    meta = obs.get("meta") or {}
    meta_text = _normalize_text(meta.get("text"))
    _check(report, meta_text == "本名质·字朴存号宾虹·别署予向、虹叟画论五笔七墨并称南黄北齐",
           "PROLOGUE_META_TEXT", meta.get("text"))
    _check(report, meta.get("borderLeftWidth") == "2px" and
           meta.get("borderLeftColor") == "rgb(154, 59, 37)" and
           len(str(meta.get("gridTemplateColumns", "")).split()) >= 2,
           "PROLOGUE_META_STYLE", meta)

    bio = obs.get("bio") or {}
    bio_text = _normalize_text(bio.get("text"))
    _check(report, "山水画一代宗师" in bio_text and "四卷" in bio_text,
           "PROLOGUE_BIO_TEXT", bio)
    _check(report, bio.get("emColor") == "rgb(154, 59, 37)" and
           bio.get("textAlign") == "justify",
           "PROLOGUE_BIO_STYLE", bio)

    quote = obs.get("quote") or {}
    quote_text = _normalize_text(quote.get("text"))
    _check(report, "中华大地，无山不美，无水不秀。" in quote_text and
           "黄宾虹" in quote_text,
           "PROLOGUE_QUOTE_TEXT", quote)
    _check(report, quote.get("borderLeftWidth") == "3px" and
           quote.get("borderLeftColor") == "rgb(154, 59, 37)",
           "PROLOGUE_QUOTE_LINE", quote)

    button = obs.get("button") or {}
    _check(report, button.get("text") == "启卷 入「生命舆图」▸" and
           button.get("backgroundColor") == "rgb(154, 59, 37)" and
           button.get("color") == "rgb(255, 255, 255)" and
           button.get("visible") is True,
           "PROLOGUE_BUTTON_STYLE", button)
    _check(report, "或移鼠标至屏幕顶端，择卷而读" in str(obs.get("hint")),
           "PROLOGUE_HINT_MISSING", obs.get("hint"))

    seal = obs.get("seal") or {}
    angle = _matrix_angle(seal.get("transform"))
    _check(report, seal.get("width") == "58px" and seal.get("height") == "58px" and
           seal.get("top") == "44px" and seal.get("right") == "42px" and
           seal.get("writingMode") == "vertical-rl" and
           seal.get("backgroundColor") == "rgb(154, 59, 37)" and
           "KaiTi" in str(seal.get("fontFamily")) and
           seal.get("text") == "浑厚华滋" and
           angle is not None and abs(angle - 2.0) < 0.1,
           "PROLOGUE_MAIN_SEAL", seal)

    frame_seal = obs.get("frameSeal") or {}
    frame_angle = _matrix_angle(frame_seal.get("transform"))
    _check(report, frame_seal.get("width") == "52px" and
           frame_seal.get("height") == "64px" and
           frame_seal.get("right") == "-13px" and
           frame_seal.get("backgroundColor") == "rgba(0, 0, 0, 0)" and
           frame_seal.get("color") == "rgb(169, 43, 34)" and
           frame_seal.get("borderColor") == "rgb(169, 43, 34)" and
           frame_seal.get("borderWidth") == "2px" and
           "KaiTi" in str(frame_seal.get("fontFamily")) and
           frame_seal.get("text") == "宾虹" and
           frame_angle is not None and abs(frame_angle + 3.0) < 0.1,
           "PROLOGUE_FRAME_SEAL", frame_seal)

    frame = obs.get("frame") or {}
    _check(report, frame.get("width") == "392px" and frame.get("height") == "524px" and
           frame.get("padding") == "14px" and
           "linear-gradient" in str(frame.get("backgroundImage")) and
           frame.get("boxShadow") not in (None, "none", "") and
           frame.get("afterBorderStyle") not in (None, "none", ""),
           "PROLOGUE_PORTRAIT_FRAME", frame)

    portrait = obs.get("portrait") or {}
    _check(report, portrait.get("naturalWidth", 0) > 0 and
           str(portrait.get("src", "")).endswith("assets/portraits/hbh_portrait.png") and
           portrait.get("objectPosition") in ("50% 12%", "center 12%") and
           "grayscale" in str(portrait.get("filter")) and
           "sepia" in str(portrait.get("filter")),
           "PROLOGUE_PORTRAIT_IMAGE", portrait)
    caption = obs.get("caption") or {}
    _check(report, caption.get("fontSize") == "11px" and
           caption.get("text") == "黄宾虹晚年留影",
           "PROLOGUE_CAPTION", caption)

    layers = obs.get("layers") or {}
    delays = layers.get("delays") or []
    parsed_delays = []
    for delay in delays:
        text = str(delay).strip()
        parsed_delays.append(float(text[:-1]) if text.endswith("s") else float(text))
    _check(report, layers.get("count") == 8 and
           len(parsed_delays) == 8 and
           abs(parsed_delays[0] - 0.05) < 0.001 and
           abs(parsed_delays[-1] - 0.6) < 0.001 and
           all(parsed_delays[i] < parsed_delays[i + 1] for i in range(7)) and
           all(name == "proRise" for name in (layers.get("names") or [])),
           "PROLOGUE_LAYER_DELAYS", layers)
    _check(report, all(float(opacity) > 0.99 for opacity in (layers.get("opacity") or [])),
           "PROLOGUE_LAYERS_NOT_VISIBLE", layers.get("opacity"))

    _check(report, obs.get("bodyBackground") == "rgb(233, 223, 201)" and
           (obs.get("screenBackgrounds") or {}).get("map") == "rgb(216, 203, 175)" and
           (obs.get("screenBackgrounds") or {}).get("atlas") == "rgb(239, 231, 216)",
           "PROLOGUE_PAPER_BACKGROUNDS",
           {"body": obs.get("bodyBackground"), "screens": obs.get("screenBackgrounds")})


def _validate_prologue_layout(report, obs, expected_columns):
    left = obs.get("left") or {}
    right = obs.get("right") or {}
    cols = obs.get("cols") or {}
    viewport = obs.get("viewport") or {}
    width = viewport.get("width", 0)
    if expected_columns == 2:
        _check(report, left.get("x", -1) >= -1 and
               right.get("right", width + 1) <= width + 1 and
               right.get("x", 0) >= left.get("right", 0) - 1,
               "PROLOGUE_DUAL_COLUMN_OVERLAP_OR_CLIP", {"left": left, "right": right})
        actual_gap = right.get("x", 0) - left.get("right", 0)
        scale = (left.get("width", 0) / 392 + right.get("width", 0) / 540) / 2
        _check(report, abs(actual_gap - 66 * scale) < 1.5,
               "PROLOGUE_COLUMN_GAP", {"gap": actual_gap, "scale": scale})
        _check(report, cols.get("flexDirection") == "row",
               "PROLOGUE_DUAL_DIRECTION", cols)
    else:
        _check(report, right.get("y", 0) >= left.get("bottom", 0) - 1,
               "PROLOGUE_SINGLE_COLUMN_OVERLAP", {"left": left, "right": right})
        _check(report, cols.get("flexDirection") == "column",
               "PROLOGUE_SINGLE_DIRECTION", cols)
        _check(report, left.get("x", -1) >= -1 and
               left.get("right", width + 1) <= width + 1 and
               right.get("x", -1) >= -1 and
               right.get("right", width + 1) <= width + 1,
               "PROLOGUE_SINGLE_HORIZONTAL_CLIP", {"left": left, "right": right})
        # A narrow viewport may scroll vertically when the content is taller than 800px.
        _check(report, obs.get("wrap", {}).get("overflowY") in ("auto", "scroll"),
               "PROLOGUE_NARROW_NOT_SCROLLABLE", obs.get("wrap"))

    if expected_columns == 2:
        expected_zoom = width / 1118 if 900 < width < 1118 else 1.0
        _check(report, abs(float(cols.get("zoom", 0)) - expected_zoom) < 0.002,
               "PROLOGUE_ZOOM_MISMATCH",
               {"width": width, "zoom": cols.get("zoom"), "expected": expected_zoom})
        _check(report, abs(left.get("width", 0) - 392 * expected_zoom) < 2 and
               abs(right.get("width", 0) - 540 * expected_zoom) < 2,
               "PROLOGUE_LOGICAL_WIDTH_MISMATCH",
               {"left": left.get("width"), "right": right.get("width"),
                "expected_zoom": expected_zoom})
        _check(report, abs(left.get("y", 0) - right.get("y", 0)) < left.get("height", 0) and
               left.get("y", 0) < right.get("bottom", 0) and
               right.get("y", 0) < left.get("bottom", 0),
               "PROLOGUE_COLUMNS_NOT_SHARED_ROW", {"left": left, "right": right})
    else:
        _check(report, abs(float(cols.get("zoom", 0)) - 1.0) < 0.001,
               "PROLOGUE_NARROW_ZOOM_NOT_ONE", cols)
        _check(report, left.get("width", 999) <= 392.5 and
               right.get("width", 999) <= 540.5,
               "PROLOGUE_NARROW_WIDTH_CLIP", {"left": left, "right": right})


def prologue(session=None):
    """AC-16 / W.prologue: four-width layout, eight layers, two entry paths."""
    report = _new_report("W.prologue", "AC-16", "卷首四宽布局、排印与启卷")
    with _session_scope(session) as active:
        widths_evidence = {}
        for width, height in PROLOGUE_WIDTHS:
            with active.scenario(width, height) as (page, events):
                _goto_entry(page, active, 1400)
                obs = _prologue_observation(page, width, height)
                widths_evidence["%dx%d" % (width, height)] = obs
                expected_columns = 1 if width <= 900 else 2
                _validate_prologue_layout(report, obs, expected_columns)
                if width == 1440:
                    _validate_prologue_style(report, obs)
                else:
                    # Content stays present and non-clipped at every width.
                    _check(report, (obs.get("title") or {}).get("text") == "黄宾虹" and
                           len(obs.get("roles") or []) == 4 and
                           (obs.get("layers") or {}).get("count") == 8,
                           "PROLOGUE_CONTENT_MISSING_%d" % width, obs.get("title"))
                    _check(report, (obs.get("portrait") or {}).get("naturalWidth", 0) > 0,
                           "PROLOGUE_PORTRAIT_BROKEN_%d" % width, obs.get("portrait"))

                user_w = width
                title_size = (obs.get("title") or {}).get("fontSize")
                if user_w >= 901:
                    _check(report, title_size == "88px",
                           "PROLOGUE_DESKTOP_TITLE_SIZE_%d" % width, title_size)

                # Click path.
                button = page.locator("#enter-map")
                button.scroll_into_view_if_needed()
                button.click()
                page.wait_for_timeout(250)
                click_state = _navigation_snapshot(page, "map")
                _check(report, click_state["hash"] == "#map" and
                       click_state["screen"] == "map" and
                       click_state["active"] == ["map"] and
                       click_state["activeButtons"] == ["map"],
                       "PROLOGUE_CLICK_DID_NOT_ENTER_MAP_%d" % width, click_state)

                # Reset to prologue through the hash and test Enter on a non-editable target.
                page.evaluate("window.HBH_STORE.navigate('prologue')")
                page.evaluate("if (document.activeElement) document.activeElement.blur()")
                page.wait_for_timeout(220)
                page.keyboard.press("Enter")
                page.wait_for_timeout(250)
                enter_state = _navigation_snapshot(page, "map")
                _check(report, enter_state["hash"] == "#map" and
                       enter_state["screen"] == "map" and
                       enter_state["active"] == ["map"] and
                       enter_state["activeButtons"] == ["map"],
                       "PROLOGUE_ENTER_DID_NOT_ENTER_MAP_%d" % width, enter_state)
                widths_evidence["%dx%d" % (width, height)]["entry"] = {
                    "click": click_state,
                    "enter": enter_state,
                }
                _check(report, not events["console_errors"], "CONSOLE_ERROR_%d" % width,
                       events["console_errors"])
                _check(report, not events["page_errors"], "PAGE_ERROR_%d" % width,
                       events["page_errors"])
                _check(report, not events["http_errors"], "HTTP_ERROR_%d" % width,
                       events["http_errors"])
        report["evidence"]["widths"] = widths_evidence
    return report
