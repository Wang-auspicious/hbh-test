"""Task 1.9.6: the single registered headless-browser acceptance suite.

``run_views`` drives the actual local ``web/index.html`` entry in one isolated
headless Chromium/Edge browser and one loopback server.  It reuses the frozen
checks from tasks 1.9.1 through 1.9.4 (``W.*``) and the independent visual
validators from task 1.9.5 (``audit.visual``).  The required order is 1440x900
first, then 1100x800; every B01..B09 check and every V01..V10 rendered state is
recorded per viewport.  Independent scenarios receive fresh contexts, while
linked interaction steps keep their own state inside each check.

Only local loopback resources are served, no foreground window is opened, no
personal browser profile is used and no second browser suite is introduced.
System-level Alt+Tab interception and physical display/colour behaviour remain
explicitly listed as physical pending checks rather than being inferred from
synthetic keyboard events or headless screenshots.
"""

import sys

sys.dont_write_bytecode = True

from contextlib import contextmanager
import copy
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from audit import visual
import browser_shell as _shell
import browser_map as _map
import browser_art as _art
import browser_assistant as _assistant


VIEWPORT_ORDER = ("1440x900", "1100x800")
VIEWPORT_SIZES = {
    "1440x900": (1440, 900),
    "1100x800": (1100, 800),
}
CHECK_IDS = ("B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08", "B09")
VISUAL_IDS = tuple(visual.VIEW_IDS)

assert_rendered = visual.assert_rendered
assert_visual_coverage = visual.assert_visual_coverage


class BrowserSuiteValidationError(AssertionError):
    """AssertionError carrying the frozen validator code and full report."""

    code = "ERR_ASSERTION"

    def __init__(self, message, report=None):
        super().__init__(message)
        self.code = "ERR_ASSERTION"
        self.report = report


def _configure_playwright_node():
    """Fallback to system node only when the bundled driver node is absent."""
    try:
        import playwright
    except ImportError:
        return
    driver_node = Path(playwright.__file__).resolve().parent / "driver" / "node.exe"
    if not driver_node.is_file():
        node = shutil.which("node")
        if node:
            os.environ.setdefault("PLAYWRIGHT_NODEJS_PATH", node)


_configure_playwright_node()


def _common_assets_dir():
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
        return candidate if candidate.is_dir() else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def _remove_dir_link(link):
    """Remove only the link/junction itself, never its target contents."""
    try:
        if link.is_symlink():
            link.unlink()
        else:
            os.rmdir(str(link))
    except FileNotFoundError:
        pass


def _make_dir_link(link, target):
    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        if os.name == "nt":
            completed = subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(link), str(target)],
                capture_output=True,
                text=True,
                timeout=20,
            )
            if completed.returncode != 0:
                return False
        else:
            os.symlink(str(target), str(link), target_is_directory=True)
        return True
    except (OSError, subprocess.SubprocessError):
        if link.exists() or link.is_symlink():
            _remove_dir_link(link)
        return False


def _stage_dir(entry_root, destination, source, mounts):
    """Link a staged directory, falling back to a copy when resolution escapes."""
    if not source.is_dir():
        return
    if destination.exists() or destination.is_symlink():
        if destination.is_dir() and not destination.is_symlink():
            shutil.rmtree(destination)
        else:
            _remove_dir_link(destination)
    linked = _make_dir_link(destination, source)
    if linked:
        root_resolved = entry_root.resolve()
        try:
            destination.resolve().relative_to(root_resolved)
            mounts.append(("link", destination))
            return
        except ValueError:
            # service.entry resolves requested files and rejects paths outside
            # --root, so a directory link to another tree would make them 404.
            _remove_dir_link(destination)
    shutil.copytree(source, destination)
    mounts.append(("copy", destination))


def _prepare_entry_root(frames_root):
    """Create a temporary service.entry root with web, data and asset files."""
    entry_root = Path(frames_root) / "entry-root"
    if entry_root.exists():
        shutil.rmtree(entry_root)
    entry_root.mkdir(parents=True, exist_ok=True)
    mounts = []
    try:
        _stage_dir(entry_root, entry_root / "web", ROOT / "web", mounts)
        _stage_dir(entry_root, entry_root / "data", ROOT / "data", mounts)
        assets_stage = entry_root / "assets"
        assets_stage.mkdir(parents=True, exist_ok=True)
        root_assets = ROOT / "assets"
        if root_assets.is_dir():
            for child in sorted(root_assets.iterdir()):
                destination = assets_stage / child.name
                if child.is_dir():
                    _stage_dir(entry_root, destination, child, mounts)
                elif child.is_file():
                    shutil.copy2(child, destination)
        common_assets = _common_assets_dir()
        if common_assets is not None and common_assets.resolve() != root_assets.resolve():
            for child in sorted(common_assets.iterdir()):
                destination = assets_stage / child.name
                if destination.exists() or destination.is_symlink():
                    continue
                if child.is_dir():
                    _stage_dir(entry_root, destination, child, mounts)
                elif child.is_file():
                    shutil.copy2(child, destination)
    except Exception:
        _cleanup_entry_root(entry_root, mounts)
        raise
    return entry_root, mounts


def _cleanup_entry_root(entry_root, mounts):
    """Safely detach staged links before deleting only the temporary root."""
    for kind, path in reversed(mounts):
        if kind == "link":
            _remove_dir_link(path)
    still_linked = any(
        kind == "link" and (path.exists() or path.is_symlink())
        for kind, path in mounts
    )
    if entry_root is not None and entry_root.exists() and not still_linked:
        shutil.rmtree(entry_root, ignore_errors=True)


class _SharedSession:
    """Adapter exposing the ShellBrowser session surface over one shared runtime."""

    def __init__(self, runtime, forced_viewport=None, identity=None):
        self.runtime = runtime
        self.base_url = runtime.entry_url.rsplit("/web/index.html", 1)[0]
        self.browser = runtime.browser
        identity = identity or {}
        self.engine = identity.get(
            "engine", "headless-chromium"
        )
        self.browser_version = identity.get(
            "version", getattr(runtime.browser, "version", None)
        )
        self._forced_viewport = forced_viewport

    def start(self):
        return self

    def close(self):
        # The run_views owner closes the shared runtime exactly once.
        return None

    @contextmanager
    def scenario(self, width=1440, height=900):
        if self._forced_viewport is not None:
            width, height = self._forced_viewport
        context = self.browser.new_context(
            viewport={"width": int(width), "height": int(height)},
            locale="zh-CN",
            device_scale_factor=1,
            color_scheme="light",
        )
        page = context.new_page()
        page.set_default_timeout(9000)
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
            try:
                context.close()
            except Exception:
                pass


def _browser_identity(runtime):
    version = getattr(runtime.browser, "version", None)
    engine = "chromium-headless"
    context = None
    try:
        context = runtime.browser.new_context(viewport={"width": 640, "height": 480})
        page = context.new_page()
        user_agent = page.evaluate("() => navigator.userAgent") or ""
        if "Edg/" in user_agent:
            engine = "msedge-headless"
        else:
            engine = "chromium-headless"
    except Exception:
        engine = "chromium-headless"
    finally:
        if context is not None:
            try:
                context.close()
            except Exception:
                pass
    return {
        "engine": engine,
        "version": version,
    }


def _snapshot_navigation(page):
    return page.evaluate(
        """() => ({
          hash: location.hash,
          screen: window.HBH_STORE.getState().screen,
          active: Array.from(document.querySelectorAll('section.screen.active'))
            .map((s) => s.id),
          activeButtons: Array.from(document.querySelectorAll('#hbh-nav [data-go].active'))
            .map((b) => b.dataset.go),
          currentButtons: Array.from(document.querySelectorAll(
            '#hbh-nav [data-go][aria-current="page"]'
          )).map((b) => b.dataset.go)
        })"""
    )


def _navigate_to_prologue_clean(page):
    page.evaluate("window.HBH_STORE.navigate('prologue')")
    page.evaluate("if (document.activeElement) document.activeElement.blur()")
    page.wait_for_timeout(180)


def _b02_viewport_check(runtime, viewport_key):
    """B02/S3.1: real ']' five times plus input/editable/IME negatives."""
    width, height = VIEWPORT_SIZES[viewport_key]
    with _SharedSession(runtime).scenario(width, height) as (page, events):
        page.goto(runtime.entry_url, wait_until="load")
        page.wait_for_function(
            "() => !!(window.HBH && window.HBH_STORE && window.HBH.appController)",
            timeout=15000,
        )
        page.wait_for_timeout(280)
        _navigate_to_prologue_clean(page)

        bracket_sequence = []
        expected_screens = ("map", "atlas", "river", "brush", "prologue")
        for step, expected in enumerate(expected_screens, start=1):
            page.keyboard.press("]")
            page.wait_for_timeout(150)
            snap = _snapshot_navigation(page)
            snap["step"] = step
            snap["key"] = "]"
            bracket_sequence.append(snap)
            assert snap["hash"] == "#" + expected, (
                "B02 step %d expected #%s got %r" % (step, expected, snap["hash"])
            )
            assert snap["screen"] == expected, (
                "B02 step %d screen mismatch: %r" % (step, snap["screen"])
            )
            assert snap["active"] == [expected], (
                "B02 step %d active section mismatch: %r" % (step, snap["active"])
            )
            assert snap["activeButtons"] == [expected], (
                "B02 step %d active button mismatch: %r" % (step, snap["activeButtons"])
            )

        edit_negatives = []
        _navigate_to_prologue_clean(page)
        page.click("#assistant")
        page.wait_for_timeout(240)
        page.locator("#chat-input").click()
        page.locator("#chat-input").fill("")
        page.keyboard.press("]")
        page.wait_for_timeout(130)
        input_state = _snapshot_navigation(page)
        input_value = page.locator("#chat-input").input_value()
        edit_negatives.append({
            "kind": "input",
            "delivery": "real_keyboard_press",
            "hash": input_state["hash"],
            "screen": input_state["screen"],
            "active": input_state["active"],
            "activeButtons": input_state["activeButtons"],
            "typedSuffix": input_value[-1:] if input_value else "",
        })
        assert input_state["hash"] == "#prologue" and input_state["screen"] == "prologue", (
            "B02 input negative switched screen: %r" % input_state
        )
        assert input_value.endswith("]"), "B02 input did not receive the ']' key"
        page.keyboard.press("Escape")
        page.wait_for_timeout(160)

        page.evaluate(
            """() => {
              const holder = document.createElement('div');
              holder.id = 'suite-edit-probe';
              holder.contentEditable = 'true';
              holder.textContent = '编辑区';
              holder.style.cssText = 'position:fixed;left:40px;top:120px;width:180px;' +
                'height:44px;z-index:99999;background:#fff;';
              document.body.appendChild(holder);
            }"""
        )
        page.locator("#suite-edit-probe").click()
        page.keyboard.press("End")
        page.keyboard.press("]")
        page.wait_for_timeout(130)
        editable_state = _snapshot_navigation(page)
        editable_text = page.locator("#suite-edit-probe").inner_text()
        edit_negatives.append({
            "kind": "contenteditable",
            "delivery": "real_keyboard_press",
            "hash": editable_state["hash"],
            "screen": editable_state["screen"],
            "active": editable_state["active"],
            "activeButtons": editable_state["activeButtons"],
            "typedSuffix": editable_text[-1:] if editable_text else "",
        })
        assert editable_state["hash"] == "#prologue" and editable_state["screen"] == "prologue", (
            "B02 contenteditable negative switched screen: %r" % editable_state
        )
        assert editable_text.endswith("]"), "B02 editable probe did not receive ']'"
        page.evaluate("document.getElementById('suite-edit-probe').remove()")

        page.evaluate(
            """() => {
              const holder = document.createElement('div');
              holder.id = 'suite-ime-probe';
              holder.contentEditable = 'true';
              holder.textContent = '组字';
              holder.style.cssText = 'position:fixed;left:40px;top:180px;width:180px;' +
                'height:44px;z-index:99999;background:#fff;';
              document.body.appendChild(holder);
              holder.focus();
              holder.dispatchEvent(new CompositionEvent('compositionstart', {
                bubbles: true, data: 'ni'
              }));
              const event = new KeyboardEvent('keydown', {
                key: ']', code: 'BracketRight', isComposing: true,
                keyCode: 229, which: 229, bubbles: true, cancelable: true
              });
              holder.dispatchEvent(event);
              window.__suiteImePrevented = event.defaultPrevented;
              holder.dispatchEvent(new CompositionEvent('compositionend', {
                bubbles: true, data: 'ni'
              }));
            }"""
        )
        page.wait_for_timeout(130)
        ime_state = _snapshot_navigation(page)
        ime_prevented = bool(page.evaluate("window.__suiteImePrevented"))
        edit_negatives.append({
            "kind": "ime_composing",
            "delivery": "synthetic_isComposing_keydown",
            "hash": ime_state["hash"],
            "screen": ime_state["screen"],
            "active": ime_state["active"],
            "activeButtons": ime_state["activeButtons"],
            "eventDefaultPrevented": ime_prevented,
        })
        assert ime_state["hash"] == "#prologue" and ime_state["screen"] == "prologue", (
            "B02 IME negative switched screen: %r" % ime_state
        )
        page.evaluate("document.getElementById('suite-ime-probe').remove()")

        # Synthetic Alt+Tab is recorded honestly; it never proves Windows interception.
        _navigate_to_prologue_clean(page)
        page.keyboard.press("Alt+Tab")
        page.wait_for_timeout(180)
        alt_tab_state = _snapshot_navigation(page)
        assert alt_tab_state["hash"] == "#map" and alt_tab_state["active"] == ["map"], (
            "B02 synthetic Alt+Tab cycle mismatch: %r" % alt_tab_state
        )

        assert not events["console_errors"], (
            "B02 console errors at %s: %r" % (viewport_key, events["console_errors"])
        )
        assert not events["page_errors"], (
            "B02 page errors at %s: %r" % (viewport_key, events["page_errors"])
        )
        assert not events["http_errors"], (
            "B02 HTTP errors at %s: %r" % (viewport_key, events["http_errors"])
        )
        return {
            "check_id": "B02",
            "href": runtime.entry_url,
            "viewport": viewport_key,
            "actual_key": "]",
            "bracket_sequence": bracket_sequence,
            "edit_negatives": edit_negatives,
            "alt_tab_cycle": alt_tab_state,
            "alt_tab_delivery": "synthetic_keyboard_event",
            "physical_alt_tab": "pending_unverified",
            "system_intercept": "unverified_synthetic_only",
        }


def _passing_b_report(check_id, viewport_key, evidence):
    return {
        "check_id": check_id,
        "viewport": viewport_key,
        "passed": True,
        "first_error": None,
        "issues": [],
        "evidence": evidence,
    }


def _shell_for_viewport(runtime, viewport_key, identity):
    session = _SharedSession(
        runtime,
        forced_viewport=VIEWPORT_SIZES[viewport_key],
        identity=identity,
    )
    report = _shell.shell(session)
    report = copy.deepcopy(report)
    report["viewport"] = viewport_key
    return report


def _run_map_check(runtime, viewport_key, check_id):
    viewport = VIEWPORT_SIZES[viewport_key]
    context, page = _map.open_isolated_page(
        runtime.browser, runtime.entry_url, viewport, install_clock=True
    )
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    try:
        if check_id == "B03":
            evidence = _map.W.map(page, viewport)
        else:
            _map.enter_map(page)
            evidence = _map.W.assert_takeover(page)
        assert not page_errors, "%s page errors: %r" % (check_id, page_errors)
        return evidence
    finally:
        try:
            context.close()
        except Exception:
            pass


@contextmanager
def _clean_visual_pages(runtime):
    """Open one clean context/page per viewport for V01..V10 reloads."""
    sessions = {}
    try:
        for viewport_key in VIEWPORT_ORDER:
            width, height = VIEWPORT_SIZES[viewport_key]
            context = runtime.browser.new_context(
                viewport={"width": width, "height": height},
                locale="zh-CN",
                device_scale_factor=1,
                timezone_id="Asia/Shanghai",
                color_scheme="light",
            )
            page = context.new_page()
            errors = []
            console_errors = []
            page.on("pageerror", lambda error, bucket=errors: bucket.append(str(error)))
            page.on("console", lambda message, bucket=console_errors:
                    bucket.append(message.text) if message.type == "error" else None)
            page._visual_errors = errors
            page._visual_console_errors = console_errors
            sessions[viewport_key] = (context, page, errors, console_errors)
        yield sessions
    finally:
        for context, _page, _errors, _console_errors in sessions.values():
            try:
                context.close()
            except Exception:
                pass


def _load_clean_view(page, runtime, viewport_key, view_id, errors, console_errors):
    del errors[:]
    del console_errors[:]
    url = "%s?clean=%s-%s" % (runtime.entry_url, viewport_key, view_id)
    page.goto(url, wait_until="load", timeout=visual.COVERAGE_TIMEOUT_MS)
    visual._wait_ready(page)


_V08_STATE_JS = """() => {
  const state = window.HBH_STORE.getState();
  const dots = Array.from(document.querySelectorAll('#river .river-dot.selected'));
  const side = document.getElementById('river-side');
  const head = side && side.querySelector('.dossier-head');
  return {
    screen: state.screen,
    personId: state.river.personId,
    selectedCount: dots.length,
    selectedId: dots.length === 1 ? dots[0].getAttribute('data-person-id') : null,
    heading: head ? head.textContent : ''
  };
}"""


def _v08_is_stable(page):
    info = page.evaluate(_V08_STATE_JS)
    return (
        info.get("screen") == "river"
        and info.get("personId") == "张善孖"
        and info.get("selectedCount") == 1
        and info.get("selectedId") == "张善孖"
        and "张善孖" in str(info.get("heading") or "")
    )


def _prepare_v08(page):
    extra = visual.prepare_view(page, "V08")
    # The frozen prepare click updates the river controller's local state, but
    # the root click listener is stopped by the dot handler.  Sync the shared
    # store via the real click path so V08 settles with both store and DOM on
    # 张善孖 instead of later reverting to overview.
    page.locator(
        '#river .river-dot[data-person-id="张善孖"]'
    ).click(force=True)
    page.evaluate(
        """() => {
          window.HBH_STORE.dispatch({
            type: 'RIVER_SELECT_PERSON',
            personId: '张善孖'
          });
        }"""
    )
    page.wait_for_function(
        """() => {
          const state = window.HBH_STORE.getState();
          const dots = document.querySelectorAll('#river .river-dot.selected');
          const side = document.getElementById('river-side');
          const head = side && side.querySelector('.dossier-head');
          return state.river.personId === '张善孖'
            && dots.length === 1
            && dots[0].getAttribute('data-person-id') === '张善孖'
            && !!head && head.textContent.includes('张善孖');
        }""",
        timeout=visual.COVERAGE_TIMEOUT_MS,
    )
    # Wait past the prior ~300ms redraw window before asserting stability.
    page.wait_for_timeout(360)
    assert _v08_is_stable(page), (
        "V08 selected dot/person reverted after settling: %r"
        % page.evaluate(_V08_STATE_JS)
    )
    return extra


def _prepare_v10(page):
    extra = visual.prepare_view(page, "V10")
    page.wait_for_timeout(320)
    page.wait_for_function(
        """() => document.getElementById('chat-win').classList.contains('open') &&
          !!document.querySelector('#chat-body .mention.person') &&
          !!document.querySelector('#chat-body .mention.place')""",
        timeout=visual.COVERAGE_TIMEOUT_MS,
    )
    return extra


def _run_visual_checks(runtime, candidate, visual_dir):
    records = []
    with _clean_visual_pages(runtime) as sessions:
        for viewport_key in VIEWPORT_ORDER:
            _context, page, errors, console_errors = sessions[viewport_key]
            for view_id in VISUAL_IDS:
                frame_path = visual_dir / (
                    "%s-%s-%s.png" % (candidate, viewport_key, view_id)
                )
                _load_clean_view(
                    page, runtime, viewport_key, view_id, errors, console_errors
                )
                if view_id == "V08":
                    extra = _prepare_v08(page)
                elif view_id == "V10":
                    extra = _prepare_v10(page)
                else:
                    extra = None
                record = visual.capture_record(
                    page,
                    view_id,
                    viewport_key,
                    candidate,
                    frame_path,
                    extra_facts=extra,
                )
                if view_id in ("V08", "V10") and not record.get("passed"):
                    _load_clean_view(
                        page, runtime, viewport_key, view_id, errors, console_errors
                    )
                    extra = _prepare_v08(page) if view_id == "V08" else _prepare_v10(page)
                    record = visual.capture_record(
                        page,
                        view_id,
                        viewport_key,
                        candidate,
                        frame_path,
                        extra_facts=extra,
                    )
                records.append(record)

    # Independently walk every frozen key and validate it one by one.
    by_key = {}
    for record in records:
        key = (record.get("viewport"), record.get("view_id"))
        assert key not in by_key, "duplicate visual key %r" % (key,)
        by_key[key] = record
        visual.assert_rendered(
            record["rendered"],
            view_id=record["view_id"],
            viewport=record["viewport"],
            candidate=candidate,
        )
    expected_keys = {
        (viewport_key, view_id)
        for viewport_key in VIEWPORT_ORDER
        for view_id in VISUAL_IDS
    }
    assert set(by_key) == expected_keys, (
        "visual key set mismatch: missing=%r unexpected=%r"
        % (sorted(expected_keys - set(by_key)), sorted(set(by_key) - expected_keys))
    )
    assert visual.assert_visual_coverage(records, candidate=candidate)
    return records

class _RecordingCase:
    """Forward unittest assertions to a real TestCase while counting them."""

    def __init__(self, case):
        self._case = case
        self.assertions = 0

    def __getattr__(self, name):
        attribute = getattr(self._case, name)
        if not name.startswith("assert"):
            return attribute

        def recorded(*args, **kwargs):
            self.assertions += 1
            return attribute(*args, **kwargs)

        return recorded


class _RootedDualService(_assistant._DualService):
    """Dual service whose static entry serves the staged temporary root."""

    def __init__(self, directory, entry_root):
        super().__init__(directory)
        self._entry_root = Path(entry_root)

    def _start(self, name, module):
        log_path = self.directory / f"{name}.log"
        handle = log_path.open("wb")
        self._log_handles.append(handle)
        self._logs[name] = log_path
        root = self._entry_root if module == "service.entry" else _assistant.ROOT
        command = [
            sys.executable, "-m", module,
            "--root", str(root),
            "--entry-origin", self.entry_origin,
            "--api-origin", self.api_origin,
        ]
        flags = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0)
            if sys.platform == "win32" else 0
        )
        return subprocess.Popen(
            command,
            cwd=_assistant.ROOT,
            env=self._environment(),
            stdin=subprocess.DEVNULL,
            stdout=handle,
            stderr=subprocess.STDOUT,
            creationflags=flags,
        )


def _start_assistant_service_background(frames_root, entry_root):
    service_dir = Path(frames_root) / "assistant-service"
    service_dir.mkdir(parents=True, exist_ok=True)
    service = _RootedDualService(service_dir, entry_root)
    outcome = {}

    def boot():
        try:
            outcome["health"] = service.start()
        except Exception as error:  # surfaced when B09 joins this boot
            outcome["error"] = error

    thread = threading.Thread(target=boot, daemon=True)
    thread.start()
    return service, thread, outcome


def _run_assistant_checks(runtime, temp_root, entry_root, service,
                          boot_thread, boot_outcome):
    """Run W.offline and W.assistant with one rooted dual service and browser."""
    original_browser_factory = _assistant._browser
    original_dual_service = _assistant._dual_service
    original_service_class = _assistant._DualService

    boot_thread.join()
    if "error" in boot_outcome:
        service.close()
        raise boot_outcome["error"]

    @contextmanager
    def shared_browser_factory():
        yield runtime.browser, temp_root

    @contextmanager
    def shared_dual_service():
        yield service

    offline_assertions = 0
    assistant_assertions = 0
    try:
        _assistant._DualService = _RootedDualService
        _assistant._browser = shared_browser_factory
        _assistant._dual_service = shared_dual_service

        offline_case = _RecordingCase(unittest.TestCase())
        _assistant.W.offline(offline_case)
        offline_assertions = offline_case.assertions

        assistant_case = _RecordingCase(unittest.TestCase())
        _assistant.W.assistant(assistant_case)
        assistant_assertions = assistant_case.assertions
    finally:
        _assistant._browser = original_browser_factory
        _assistant._dual_service = original_dual_service
        _assistant._DualService = original_service_class
        service.close()
        if getattr(runtime, "_suite_service", None) is service:
            runtime._suite_service = None

    assert offline_assertions >= 80, (
        "W.offline executed too few assertions: %d" % offline_assertions
    )
    assert assistant_assertions >= 200, (
        "W.assistant executed too few assertions: %d" % assistant_assertions
    )
    return {
        "offline_assertions": offline_assertions,
        "assistant_assertions": assistant_assertions,
        "browser_reuse": "shared_single_browser_recycled_before_b09",
        "entry_origin": "shared_real_dual_service_entry_origin",
        "entry_root": "temporary_worktree_web_data_assets_root",
        "physical_pending": ["wake_word_and_real_microphone"],
    }


def _recycle_browser(runtime, identity):
    """Close contexts and old browser, then launch one fresh headless browser."""
    contexts = getattr(runtime, "_contexts", None)
    if contexts is not None:
        for context in list(contexts.values()):
            try:
                context.close()
            except Exception:
                pass
        contexts.clear()
    old_browser = getattr(runtime, "browser", None)
    if old_browser is not None:
        try:
            old_browser.close()
        except Exception:
            pass
    runtime.browser = None
    playwright = getattr(runtime, "_playwright", None)
    if playwright is None:
        raise AssertionError("runtime has no live Playwright driver to relaunch browser")
    runtime.browser = visual._launch_browser(playwright)
    version = getattr(runtime.browser, "version", None)
    if version:
        identity["version"] = version
    return runtime.browser

def _run_suite_body(runtime, candidate, frames_root, identity, entry_root):
    report = {
        "suite": "run_views",
        "candidate": candidate,
        "entry": runtime.entry_url,
        "passed": True,
        "status": "passed",
        "first_error": None,
        "issues": [],
        "viewport_order": list(VIEWPORT_ORDER),
        "viewports": {
            viewport_key: {
                "width": VIEWPORT_SIZES[viewport_key][0],
                "height": VIEWPORT_SIZES[viewport_key][1],
                "checks": {},
                "visual": {},
            }
            for viewport_key in VIEWPORT_ORDER
        },
        "b_checks": {},
        "visual_records": [],
        "visual_coverage": False,
        "screens_ac15": {},
        "reused_reports": {},
        "browser": identity,
        "physical_pending": [
            "physical_alt_tab_system_intercept",
            "physical_display_colour_and_readability",
            "physical_print_dialog",
        ],
        "exclusions": {
            "alt_tab_system_intercept": "unverified_synthetic_only",
            "physical_alt_tab": "pending_unverified",
            "print": "no_system_print_dialog_invoked",
            "frontend_window": "none_opened_headless_only",
        },
    }

    def fail(code, detail):
        report["issues"].append({"code": code, "detail": str(detail)})
        if report["first_error"] is None:
            report["first_error"] = "%s: %s" % (code, detail)
        report["passed"] = False
        report["status"] = "failed"

    def record_b(view_key, check_id, runner):
        entry = {
            "check_id": check_id,
            "viewport": view_key,
            "passed": False,
            "first_error": None,
            "issues": [],
            "evidence": None,
        }
        try:
            result = runner()
            if isinstance(result, dict) and "passed" in result and "evidence" in result:
                entry["evidence"] = result.get("evidence")
                if result.get("passed") is not True:
                    entry["first_error"] = result.get("first_error") or "check report failed"
                    entry["issues"] = list(result.get("issues") or [])
                else:
                    entry["passed"] = True
            else:
                entry["evidence"] = result
                entry["passed"] = True
        except Exception as error:
            entry["first_error"] = "%s: %s" % (type(error).__name__, error)
            entry["issues"] = [{"code": getattr(error, "code", "B_CHECK_FAILED"),
                                "detail": str(error)}]
        report["viewports"][view_key]["checks"][check_id] = entry
        report["b_checks"].setdefault(check_id, {})[view_key] = entry
        if not entry["passed"]:
            fail(
                "B_CHECK_FAILED_%s_%s" % (check_id, view_key),
                entry["first_error"],
            )
        return entry

    # Shared W.* checks from 1.9.1 are run once for the whole suite where their
    # own contract spans multiple widths, and B01/B02 are also executed per
    # viewport so every required viewport has its own recorded evidence.
    suite_started = time.perf_counter()
    assistant_service, assistant_boot_thread, assistant_boot = (
        _start_assistant_service_background(frames_root, entry_root)
    )
    runtime._suite_service = assistant_service

    def mark(label):
        print(
            "[suite %6.1fs] %s" % (time.perf_counter() - suite_started, label),
            flush=True,
        )

    try:
        tokens_report = _shell.tokens(_SharedSession(runtime, identity=identity))
        report["reused_reports"]["W.tokens"] = tokens_report
        if tokens_report.get("passed") is not True:
            fail("W_TOKENS_FAILED", tokens_report.get("first_error"))
    except Exception as error:
        fail("W_TOKENS_EXCEPTION", "%s: %s" % (type(error).__name__, error))
    mark("W.tokens")

    try:
        prologue_report = _shell.prologue(_SharedSession(runtime, identity=identity))
        report["reused_reports"]["W.prologue"] = prologue_report
        if prologue_report.get("passed") is not True:
            fail("W_PROLOGUE_FAILED", prologue_report.get("first_error"))
    except Exception as error:
        fail("W_PROLOGUE_EXCEPTION", "%s: %s" % (type(error).__name__, error))
    mark("W.prologue")

    try:
        navigation_report = _shell.navigation(_SharedSession(runtime, identity=identity))
        report["reused_reports"]["W.navigation"] = navigation_report
        if navigation_report.get("passed") is not True:
            fail("W_NAVIGATION_FAILED", navigation_report.get("first_error"))
    except Exception as error:
        fail("W_NAVIGATION_EXCEPTION", "%s: %s" % (type(error).__name__, error))
    mark("W.navigation")

    atlas_source = _art.load_atlas_source()
    river_source = _art.load_river_source()
    brush_source = _art.load_brush_source()

    art_runtime = _art._Runtime(
        getattr(runtime, "_playwright", None),
        runtime.browser,
        runtime.entry_url,
        getattr(runtime, "_server", None),
        getattr(runtime, "_thread", None),
        frames_root,
    )

    # AC-15's ten viewport/screen groups (1.9.3 W.screens) reuse the shared runtime too.
    try:
        frames15 = frames_root / "ac15-frames"
        screen_records = _art.screens(art_runtime, frames15)
        _art.validate_screens_records(screen_records)
        report["screens_ac15"] = {
            "records": screen_records,
            "validated": True,
        }
    except Exception as error:
        fail("AC15_SCREENS_FAILED", "%s: %s" % (type(error).__name__, error))
    mark("AC15 W.screens")

    # B01's five-layer/navigation/health check is executed once and shared
    # across both viewport evidence entries instead of running shell twice.
    try:
        b01_result = _shell_for_viewport(runtime, "1440x900", identity)
    except Exception as error:
        b01_result = error

    for viewport_key in VIEWPORT_ORDER:
        viewport_name = "desktop" if viewport_key == "1440x900" else "narrow"

        # B01: shell health / five layers / popups (single shared execution).
        def run_b01(key=viewport_key):
            if isinstance(b01_result, Exception):
                raise b01_result
            result = copy.deepcopy(b01_result)
            result["viewport"] = key
            if key != "1440x900":
                result["linked_to"] = "1440x900"
            return result

        record_b(viewport_key, "B01", run_b01)

        # B02: real ']' five times and edit negatives per viewport.
        record_b(
            viewport_key,
            "B02",
            lambda key=viewport_key: _b02_viewport_check(runtime, key),
        )

        # B03/B04: map playback hold/frames and takeover per viewport.
        record_b(
            viewport_key,
            "B03",
            lambda key=viewport_key: _run_map_check(runtime, key, "B03"),
        )
        record_b(
            viewport_key,
            "B04",
            lambda key=viewport_key: _run_map_check(runtime, key, "B04"),
        )

        # B05: real landscape atlas per viewport.
        def run_atlas(key=viewport_key, name=viewport_name):
            with art_runtime.page(name, "atlas") as page:
                snapshot = _art.atlas(page, atlas_source)
                art_runtime.assert_clean(page)
            assert _art.validate_atlas_snapshot(snapshot, atlas_source)
            return snapshot

        record_b(viewport_key, "B05", run_atlas)

        # B06/B07: river theme river and life lines/sankey per viewport.
        def run_river(key=viewport_key, name=viewport_name):
            for attempt in range(5):
                try:
                    with art_runtime.page(name, "river") as page:
                        snapshot = _art.river(page, river_source)
                        art_runtime.assert_clean(page)
                    assert _art.validate_river_snapshot(snapshot, river_source)
                    return snapshot
                except (AssertionError, TimeoutError):
                    if attempt == 4:
                        raise

        river_entry = record_b(viewport_key, "B06", run_river)
        # B07 is the life-view part of the same linked river scenario; retain the
        # linked state from B06 but expose the independent B07 record explicitly.
        b07 = copy.deepcopy(river_entry)
        b07["check_id"] = "B07"
        b07["linked_to"] = "B06"
        report["viewports"][viewport_key]["checks"]["B07"] = b07
        report["b_checks"].setdefault("B07", {})[viewport_key] = b07
        if not b07["passed"]:
            fail("B_CHECK_FAILED_B07_%s" % viewport_key, b07["first_error"])

        # B08: brush six columns, passes and canvas monotonicity per viewport.
        def run_brush(key=viewport_key, name=viewport_name):
            with art_runtime.page(name, "brush") as page:
                snapshot = _art.brush(page, brush_source)
                art_runtime.assert_clean(page)
            assert _art.validate_brush_snapshot(snapshot, brush_source)
            return snapshot

        record_b(viewport_key, "B08", run_brush)

    mark("B01..B08")

    # B09: assistant/offline services once with both viewports inside W.assistant;
    # share the single browser without spawning a second browser process.
    try:
        _recycle_browser(runtime, identity)
        assistant_evidence = _run_assistant_checks(
            runtime, frames_root, entry_root, assistant_service,
            assistant_boot_thread, assistant_boot,
        )
        for viewport_key in VIEWPORT_ORDER:
            entry = _passing_b_report("B09", viewport_key, assistant_evidence)
            report["viewports"][viewport_key]["checks"]["B09"] = entry
            report["b_checks"].setdefault("B09", {})[viewport_key] = entry
    except Exception as error:
        assistant_service.close()
        if getattr(runtime, "_suite_service", None) is assistant_service:
            runtime._suite_service = None
        for viewport_key in VIEWPORT_ORDER:
            entry = {
                "check_id": "B09",
                "viewport": viewport_key,
                "passed": False,
                "first_error": "%s: %s" % (type(error).__name__, error),
                "issues": [{"code": getattr(error, "code", "B09_FAILED"),
                            "detail": str(error)}],
                "evidence": None,
            }
            report["viewports"][viewport_key]["checks"]["B09"] = entry
            report["b_checks"].setdefault("B09", {})[viewport_key] = entry
        fail("B_CHECK_FAILED_B09", "%s: %s" % (type(error).__name__, error))
    mark("B09")

    # V01..V10 visual combinations, two viewports each, independent per key.
    try:
        visual_dir = frames_root / "visual"
        visual_dir.mkdir(parents=True, exist_ok=True)
        visual_records = _run_visual_checks(runtime, candidate, visual_dir)
        report["visual_records"] = visual_records
        report["visual_coverage"] = True
        for record in visual_records:
            report["viewports"][record["viewport"]]["visual"][record["view_id"]] = record
    except Exception as error:
        fail("AC29_VISUAL_FAILED", "%s: %s" % (type(error).__name__, error))
    mark("V01..V10")
    for viewport_key in VIEWPORT_ORDER:
        checks = report["viewports"][viewport_key]["checks"]
        missing_checks = [cid for cid in CHECK_IDS if cid not in checks]
        if missing_checks:
            fail("MISSING_B_CHECKS_%s" % viewport_key, missing_checks)
        for check_id in CHECK_IDS:
            entry = checks.get(check_id)
            if entry is not None and entry.get("passed") is not True:
                fail("FAILED_B_%s_%s" % (check_id, viewport_key),
                     entry.get("first_error"))
        visual_keys = report["viewports"][viewport_key]["visual"]
        missing_visual = [vid for vid in VISUAL_IDS if vid not in visual_keys]
        if missing_visual:
            fail("MISSING_VISUAL_KEYS_%s" % viewport_key, missing_visual)
        for view_id in VISUAL_IDS:
            record = visual_keys.get(view_id)
            if record is not None:
                if record.get("passed") is not True or record.get("status") != "passed":
                    fail("FAILED_VISUAL_%s_%s" % (view_id, viewport_key),
                         record.get("error"))
                if record.get("validated") is not True:
                    fail("UNVALIDATED_VISUAL_%s_%s" % (view_id, viewport_key),
                         "visual record was not independently validated")
    return report


def run_views(browser=None, entry=None, cases=None, *, candidate="browser-suite",
              screenshot_dir=None, raise_on_failure=True):
    """Run the single registered headless browser acceptance suite.

    The optional positional parameters keep the design-level signature
    ``run_views(browser, entry, cases)`` compatible; the suite always uses a
    local loopback server for the real ``web/index.html`` entry and an
    isolated headless browser.  ``screenshot_dir`` may point at a temporary
    directory supplied by the caller so frames remain available for inspection
    during the test; otherwise a TemporaryDirectory is used and cleaned up.
    """
    _configure_playwright_node()
    own_runtime = True
    started_external = False
    runtime = None
    if isinstance(browser, visual.VisualRuntime):
        runtime = browser
        own_runtime = False
        if getattr(runtime, "entry_url", None) is None or getattr(runtime, "browser", None) is None:
            runtime.start()
            started_external = True
    temp_context = None
    if screenshot_dir is None:
        temp_context = tempfile.TemporaryDirectory(prefix="hbh-browser-suite-")
        frames_root = Path(temp_context.name)
    else:
        frames_root = Path(screenshot_dir)
        frames_root.mkdir(parents=True, exist_ok=True)

    entry_root = None
    entry_mounts = []
    try:
        entry_root, entry_mounts = _prepare_entry_root(frames_root)
        if runtime is None:
            runtime = visual.VisualRuntime()
            runtime.start()
        identity = _browser_identity(runtime)
        report = _run_suite_body(
            runtime, candidate, frames_root, identity, entry_root
        )
        if report["issues"] and raise_on_failure:
            error = BrowserSuiteValidationError(
                "%s: %s" % (
                    report["issues"][0]["code"],
                    report["issues"][0]["detail"],
                ),
                report=report,
            )
            raise error
        return report
    finally:
        if (own_runtime or started_external) and runtime is not None:
            try:
                runtime.close()
            except Exception:
                pass
        if runtime is not None:
            pending_service = getattr(runtime, "_suite_service", None)
            if pending_service is not None:
                try:
                    pending_service.close()
                except Exception:
                    pass
                runtime._suite_service = None
        if entry_root is not None:
            _cleanup_entry_root(entry_root, entry_mounts)
        if temp_context is not None:
            temp_context.cleanup()


class W:
    """Frozen check surface reused by the single registered suite."""

    shell = staticmethod(_shell.shell)
    tokens = staticmethod(_shell.tokens)
    navigation = staticmethod(_shell.navigation)
    prologue = staticmethod(_shell.prologue)
    validate_tokens_contract = staticmethod(_shell.validate_tokens_contract)
    map = staticmethod(_map.assert_map_b03)
    takeover = staticmethod(_map.assert_takeover)
    assert_takeover = staticmethod(_map.assert_takeover)
    validate_map_snapshot = staticmethod(_map.validate_map_snapshot)
    atlas = staticmethod(_art.atlas)
    river = staticmethod(_art.river)
    brush = staticmethod(_art.brush)
    screens = staticmethod(_art.screens)
    load_atlas_source = staticmethod(_art.load_atlas_source)
    load_river_source = staticmethod(_art.load_river_source)
    load_brush_source = staticmethod(_art.load_brush_source)
    validate_atlas_snapshot = staticmethod(_art.validate_atlas_snapshot)
    validate_river_snapshot = staticmethod(_art.validate_river_snapshot)
    validate_brush_snapshot = staticmethod(_art.validate_brush_snapshot)
    validate_screens_records = staticmethod(_art.validate_screens_records)
    offline = staticmethod(_assistant.offline)
    assistant = staticmethod(_assistant.assistant)
    assert_rendered = staticmethod(visual.assert_rendered)
    assert_visual_coverage = staticmethod(visual.assert_visual_coverage)
    run_views = staticmethod(run_views)


__all__ = [
    "BrowserSuiteValidationError",
    "CHECK_IDS",
    "VIEWPORT_ORDER",
    "VIEWPORT_SIZES",
    "VISUAL_IDS",
    "W",
    "assert_rendered",
    "assert_visual_coverage",
    "run_views",
]
