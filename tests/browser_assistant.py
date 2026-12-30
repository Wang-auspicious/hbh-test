"""Real loopback and headless-browser checks for offline answers and the assistant."""
import sys
sys.dont_write_bytecode = True

import contextlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import tempfile
import time
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
HEALTH = "/api/health"
ASK = "/api/ask"
QUESTION = "黄宾虹晚年与傅雷的交往"
VIEWPORTS = ((1440, 900), (1100, 800))


def _free_port():
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        return sock.getsockname()[1]


def _two_ports():
    while True:
        first = _free_port()
        second = _free_port()
        if first != second:
            return first, second


def _terminate(process):
    if process is None:
        return
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)


def _raw_request(port, method="GET", path=HEALTH, body=None, headers=(), chunked=False,
                 timeout=20):
    client = http.client.HTTPConnection(HOST, port, timeout=timeout)
    try:
        names = [name.lower() for name, _ in headers]
        client.putrequest(method, path, skip_host="host" in names)
        for name, value in headers:
            client.putheader(name, value)
        if body is not None:
            if "content-type" not in names:
                client.putheader("Content-Type", "application/json")
            if chunked:
                client.putheader("Transfer-Encoding", "chunked")
                payload = [body[:32768], body[32768:65536], body[65536:]]
            else:
                if "content-length" not in names:
                    client.putheader("Content-Length", str(len(body)))
                payload = body
            client.endheaders(payload, encode_chunked=chunked)
        else:
            client.endheaders()
        response = client.getresponse()
        return response.status, response.getheaders(), response.read()
    finally:
        client.close()


class _DualService:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.entry_port, self.api_port = _two_ports()
        self.entry_origin = f"http://{HOST}:{self.entry_port}"
        self.api_origin = f"http://{HOST}:{self.api_port}"
        self.entry = None
        self.api = None
        self._api_stopped = False
        self._log_handles = []
        self._logs = {}

    def _environment(self):
        env = {key: value for key, value in os.environ.items()
               if not key.upper().endswith(("KEY", "TOKEN"))}
        env.update(
            HF_HUB_OFFLINE="1",
            TRANSFORMERS_OFFLINE="1",
            TRANSFORMERS_VERBOSITY="error",
            HF_HUB_DISABLE_PROGRESS_BARS="1",
            PYTHONDONTWRITEBYTECODE="1",
        )
        return env

    def _start(self, name, module):
        log_path = self.directory / f"{name}.log"
        handle = log_path.open("wb")
        self._log_handles.append(handle)
        self._logs[name] = log_path
        command = [
            sys.executable, "-m", module,
            "--root", str(ROOT),
            "--entry-origin", self.entry_origin,
            "--api-origin", self.api_origin,
        ]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        process = subprocess.Popen(
            command,
            cwd=ROOT,
            env=self._environment(),
            stdin=subprocess.DEVNULL,
            stdout=handle,
            stderr=subprocess.STDOUT,
            creationflags=flags,
        )
        return process

    def _log_tail(self, name):
        path = self._logs.get(name)
        if not path or not path.is_file():
            return ""
        text = path.read_text(encoding="utf-8", errors="replace")
        return text[-3000:]

    def start(self):
        self.entry = self._start("entry", "service.entry")
        self.api = self._start("api", "service.api")
        deadline = time.monotonic() + 180.0
        last_error = None
        while time.monotonic() < deadline:
            for name, process in (("entry", self.entry), ("api", self.api)):
                if process.poll() is not None:
                    raise RuntimeError(
                        f"{name} service exited with {process.returncode}: {self._log_tail(name)}"
                    )
            try:
                status, _, body = _raw_request(self.entry_port)
                if status == 200:
                    health = json.loads(body)
                    if health.get("retrieval") is True and health.get("index_version"):
                        return health
            except (OSError, ValueError) as error:
                last_error = error
            time.sleep(0.35)
        raise RuntimeError(
            "dual service health did not become ready within 180 seconds: "
            f"{last_error}; entry={self._log_tail('entry')}; api={self._log_tail('api')}"
        )

    def stop_api(self):
        if self._api_stopped:
            return
        _terminate(self.api)
        self._api_stopped = True

    def close(self):
        _terminate(self.entry)
        _terminate(self.api)
        for handle in self._log_handles:
            try:
                handle.close()
            except OSError:
                pass
        self._log_handles.clear()


@contextlib.contextmanager
def _dual_service():
    with tempfile.TemporaryDirectory(prefix="hbh_assistant_service_") as directory:
        service = _DualService(directory)
        try:
            service.start()
            yield service
        finally:
            service.close()


def _prepare_playwright_node():
    import playwright
    driver_node = Path(playwright.__file__).resolve().parent / "driver" / "node.exe"
    if not driver_node.is_file():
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
        "--disable-features=msEdgeFirstRunExperience,msEdgeSidebarV2",
    ]
    try:
        return playwright.chromium.launch(channel="msedge", headless=True, args=args)
    except Exception:
        return playwright.chromium.launch(headless=True, args=args)


@contextlib.contextmanager
def _browser():
    _prepare_playwright_node()
    with tempfile.TemporaryDirectory(prefix="hbh_assistant_browser_") as profile_directory:
        with sync_playwright() as playwright:
            browser = _launch_browser(playwright)
            try:
                yield browser, Path(profile_directory)
            finally:
                browser.close()


def _new_guarded_page(browser, viewport, entry_port):
    width, height = viewport
    context = browser.new_context(
        viewport={"width": width, "height": height},
        locale="zh-CN",
        device_scale_factor=1,
        service_workers="block",
        accept_downloads=False,
    )
    external = []
    page_errors = []
    console_errors = []
    requests = []

    def route_handler(route, request):
        url = request.url
        scheme = url.split(":", 1)[0].lower()
        if scheme in ("http", "https"):
            parsed = url.split("://", 1)[1].split("/", 1)[0]
            if parsed != f"{HOST}:{entry_port}":
                external.append(url)
                route.abort()
                return
        route.continue_()

    context.route("**/*", route_handler)
    page = context.new_page()
    page.set_default_timeout(20000)
    page.set_default_navigation_timeout(30000)
    page.on("request", lambda request: requests.append(request.url))
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    page.on(
        "console",
        lambda message: console_errors.append(message.text)
        if message.type == "error" else None,
    )

    class GuardedPage:
        def __init__(self, page_obj, context_obj):
            self.page = page_obj
            self.context = context_obj
            self.external = external
            self.page_errors = page_errors
            self.console_errors = console_errors
            self.requests = requests

        def close(self):
            self.context.close()

    return GuardedPage(page, context)


def _unexpected_console_errors(guarded):
    return [
        text for text in guarded.console_errors
        if not text.startswith(
            "Failed to load resource: the server responded with a status of 404"
        )
    ]


def _load_entry(guarded, entry_origin, expect_status=200):
    response = guarded.page.goto(entry_origin + "/web/index.html", wait_until="load")
    if response is None:
        raise AssertionError("entry navigation returned no response")
    if response.status != expect_status:
        raise AssertionError(f"entry returned HTTP {response.status}, expected {expect_status}")
    if expect_status == 200:
        guarded.page.wait_for_function(
            """() => Boolean(
                window.HBH_STORE && window.HBH &&
                window.HBH.appController &&
                document.getElementById('assistant') &&
                document.getElementById('assistant').__assistantController
            )"""
        )
    return response


def _assert_no_wildcard_cors(case, headers):
    lowered = [name.lower() for name, _ in headers]
    case.assertNotIn("access-control-allow-origin", lowered)
    case.assertNotIn("access-control-allow-credentials", lowered)
    case.assertNotIn("location", lowered)


def _raw_status(case, port, expected, method="GET", path=HEALTH, body=None, headers=(), chunked=False):
    status, response_headers, raw = _raw_request(
        port, method=method, path=path, body=body, headers=headers, chunked=chunked
    )
    case.assertEqual(status, expected, raw[:500])
    _assert_no_wildcard_cors(case, response_headers)
    return raw


def _click_avatar(page):
    box = page.locator("#assistant .sprite").bounding_box()
    if not box:
        raise AssertionError("assistant sprite has no bounding box")
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)


def _open_assistant(page):
    win = page.locator("#chat-win")
    if "open" not in (win.get_attribute("class") or "").split():
        _click_avatar(page)
        page.wait_for_function("() => document.getElementById('chat-win').classList.contains('open')")


def _ask_ui(page, question):
    _open_assistant(page)
    before = page.locator("#chat-body .msg.assistant").count()
    page.fill("#chat-input", question)
    with page.expect_response(
        lambda response: response.url.endswith(ASK) and response.request.method == "POST",
        timeout=30000,
    ) as response_info:
        page.click("#chat-form button")
    response = response_info.value
    page.wait_for_function(
        "(count) => document.querySelectorAll('#chat-body .msg.assistant').length > count",
        arg=before,
    )
    return response


def _drag_avatar(page, dx, dy=0):
    box = page.locator("#assistant .sprite").bounding_box()
    if not box:
        raise AssertionError("assistant sprite has no bounding box")
    start_x = box["x"] + box["width"] / 2
    start_y = box["y"] + box["height"] / 2
    page.mouse.move(start_x, start_y)
    page.mouse.down()
    page.mouse.move(start_x + dx, start_y + dy, steps=1)
    page.mouse.up()


def _assistant_position(page):
    return page.evaluate(
        """() => {
            const root = document.getElementById('assistant');
            const rect = root.getBoundingClientRect();
            return {left: rect.left, top: rect.top, width: rect.width, height: rect.height};
        }"""
    )


def _dialog_box(page):
    return page.locator("#chat-win").bounding_box()


def _assert_dialog_inside(case, page, viewport):
    box = _dialog_box(page)
    case.assertIsNotNone(box)
    case.assertAlmostEqual(box["width"], 344.0, delta=0.75)
    case.assertAlmostEqual(box["height"], 476.0, delta=0.75)
    case.assertGreaterEqual(box["x"], -0.5)
    case.assertGreaterEqual(box["y"], -0.5)
    case.assertLessEqual(box["x"] + box["width"], viewport[0] + 0.5)
    case.assertLessEqual(box["y"] + box["height"], viewport[1] + 0.5)
    return box


def _state(page):
    return page.evaluate("() => window.HBH_STORE.getState()")


def _selected_state(page):
    return page.evaluate(
        """() => {
            const state = window.HBH_STORE.getState();
            const map = document.getElementById('map');
            const ctrl = map && map.__mapController;
            const snap = ctrl && typeof ctrl.getSnapshot === 'function' ? ctrl.getSnapshot() : null;
            return {
                screen: state.screen,
                map: {
                    year: state.map.year,
                    cityId: state.map.cityId,
                    playhead: state.map.playhead,
                    holdRemaining: state.map.holdRemaining,
                    playing: state.map.playing,
                    paused: state.map.paused,
                    frameActive: state.map.frameActive
                },
                river: {
                    personId: state.river.personId,
                    deepRead: state.river.deepRead,
                    view: state.river.view,
                    scope: state.river.scope
                },
                assistant: {
                    open: state.assistant.open,
                    health: state.assistant.health,
                    epoch: state.assistant.epoch
                },
                hash: location.hash,
                mapSnapshot: snap ? {
                    year: snap.year,
                    residence: snap.residence,
                    cityId: snap.cityId,
                    cityMode: snap.cityMode,
                    playhead: snap.playhead,
                    holdRemaining: snap.holdRemaining,
                    playing: snap.playing,
                    paused: snap.paused,
                    mode: snap.mode
                } : null
            };
        }"""
    )


def offline(case):
    """W.offline: real dual services, Fu Lei question, same-origin and rejection boundaries."""
    with _dual_service() as service:
        e, a = service.entry_port, service.api_port
        entry_origin = service.entry_origin
        api_origin = service.api_origin
        health = json.loads(_raw_status(case, e, 200))
        backend_health = json.loads(_raw_status(case, a, 200))
        case.assertEqual(health, backend_health)
        case.assertTrue(health["retrieval"])
        case.assertFalse(health["generation"])
        manifest = json.loads((ROOT / "indexes/manifest.json").read_bytes())
        case.assertEqual(health["index_version"], manifest["index_version"])

        valid_origin = ("Origin", entry_origin)
        payload = {
            "question": QUESTION,
            "history": [],
            "index_version": health["index_version"],
        }

        def encode(**changes):
            return json.dumps(payload | changes, ensure_ascii=False).encode("utf-8")

        body = encode()
        raw_answer = json.loads(
            _raw_status(case, e, 200, "POST", ASK, body, [valid_origin])
        )
        case.assertEqual(raw_answer["mode"], "evidence")
        case.assertEqual(raw_answer["index_version"], health["index_version"])
        case.assertIn("傅雷", raw_answer["answer"])
        case.assertIn("[[人物:傅雷]]", raw_answer["answer"])
        case.assertRegex(raw_answer["answer"], r"\[\[地名:[^\]]+\]\]")
        case.assertTrue(raw_answer["claims"])
        case.assertTrue(raw_answer["chunks"])
        facts = [claim for claim in raw_answer["claims"] if claim.get("type") == "fact"]
        case.assertTrue(facts)
        for fact in facts:
            case.assertIsInstance(fact.get("year"), int)
            case.assertGreaterEqual(fact["year"], 1865)
            case.assertLessEqual(fact["year"], 1955)
            case.assertIsInstance(fact.get("age_sui"), int)
            case.assertGreaterEqual(fact["age_sui"], 1)
            case.assertTrue(fact.get("pages"))
            case.assertTrue(all(isinstance(page_no, int) and page_no > 0
                                for page_no in fact["pages"]))
        for claim in raw_answer["claims"]:
            if claim.get("type") == "review":
                case.assertTrue(claim["text"].startswith("画史一般认为"))
        case.assertTrue(any(
            mention.get("type") == "人物" and mention.get("display_name") == "傅雷"
            for mention in raw_answer["mentions"]
        ))
        case.assertTrue(any(
            mention.get("type") == "地名" for mention in raw_answer["mentions"]
        ))

        for port, other in ((e, a), (a, e)):
            for host in ("evil.example", f"{HOST}:{other}", HOST):
                _raw_status(
                    case, port, 400, "POST", ASK, body,
                    [valid_origin, ("Host", host)],
                )
            for bad_origin in (
                "null",
                "https://evil.example",
                api_origin,
                entry_origin + "/",
                entry_origin.replace("http:", "https:"),
                entry_origin + ", " + entry_origin,
                "",
            ):
                _raw_status(
                    case, port, 403, "POST", ASK, body,
                    [("Origin", bad_origin)],
                )
            _raw_status(
                case, port, 403, "OPTIONS", ASK,
                headers=[
                    ("Origin", "https://evil.example"),
                    ("Access-Control-Request-Method", "POST"),
                ],
            )
            _raw_status(case, port, 403, "POST", ASK, body)
            _raw_status(case, port, 403, "POST", ASK, body, [valid_origin, valid_origin])
            _raw_status(case, port, 403, "GET", HEALTH, headers=[("Origin", "null")])
            _raw_status(
                case, port, 413, "POST", ASK, body,
                [valid_origin, ("Content-Length", "65537")],
            )
            for chunked in (False, True):
                accepted = _raw_status(
                    case, port, 200, "POST", ASK,
                    body.ljust(65536), [valid_origin], chunked=chunked,
                )
                case.assertEqual(json.loads(accepted)["claims"], raw_answer["claims"])
                _raw_status(
                    case, port, 413, "POST", ASK,
                    body.ljust(65537), [valid_origin], chunked=chunked,
                )

        _raw_status(
            case, e, 200, headers=[
                ("X-Forwarded-Host", "evil.example"),
                ("X-Forwarded-Proto", "https"),
            ],
        )
        for method, path in (
            ("GET", ASK),
            ("POST", HEALTH),
            ("GET", "/api/other"),
            ("GET", HEALTH + "?upstream=" + api_origin),
            ("GET", "/service/api.py"),
        ):
            _raw_status(case, e, 404, method, path, headers=[valid_origin])
        _raw_status(case, e, 400, "POST", ASK, b"{", [valid_origin])
        _raw_status(case, e, 400, "POST", ASK, encode(extra=True), [valid_origin])
        _raw_status(case, e, 409, "POST", ASK, encode(index_version="other"), [valid_origin])
        static = (ROOT / "web/assistant.js").read_bytes()
        case.assertEqual(_raw_status(case, e, 200, path="/web/assistant.js"), static)
        _raw_status(
            case, e, 403, path="/web/assistant.js",
            headers=[("Origin", "null")],
        )

        with _browser() as (browser, _):
            guarded = _new_guarded_page(browser, (1440, 900), e)
            try:
                page = guarded.page
                _load_entry(guarded, entry_origin)
                health_in_page = page.evaluate(
                    """async () => {
                        const response = await fetch('/api/health', {cache:'no-store'});
                        return {status: response.status, body: await response.json()};
                    }"""
                )
                case.assertEqual(health_in_page["status"], 200)
                case.assertEqual(
                    health_in_page["body"]["index_version"], health["index_version"]
                )
                response = _ask_ui(page, QUESTION)
                case.assertEqual(response.status, 200)
                api_answer = response.json()
                case.assertEqual(api_answer["mode"], "evidence")
                case.assertIn("[[人物:傅雷]]", api_answer["answer"])
                case.assertIn("傅雷", page.locator("#chat-body").inner_text())
                case.assertRegex(page.locator("#chat-body").inner_text(), r"\d{4}年（虚岁\d+")
                case.assertRegex(page.locator("#chat-body").inner_text(), r"年谱第\d+页")
                case.assertTrue(page.locator("#chat-body .mention.person").count() >= 1)
                case.assertTrue(page.locator("#chat-body .mention.place").count() >= 1)
                case.assertTrue(all(url.startswith(entry_origin + "/")
                                    for url in guarded.requests
                                    if url.startswith(("http://", "https://"))))
                case.assertEqual(guarded.external, [])
                case.assertEqual(guarded.page_errors, [])
                case.assertEqual(_unexpected_console_errors(guarded), [])
            finally:
                guarded.close()


def _check_drag_thresholds(case, browser, entry_port, entry_origin, viewport):
    width, height = viewport

    guarded = _new_guarded_page(browser, viewport, entry_port)
    try:
        page = guarded.page
        _load_entry(guarded, entry_origin)
        before = _assistant_position(page)
        _drag_avatar(page, 4)
        state = _selected_state(page)
        case.assertTrue(state["assistant"]["open"])
        after = _assistant_position(page)
        case.assertAlmostEqual(after["left"], before["left"], delta=0.75)
        case.assertAlmostEqual(after["top"], before["top"], delta=0.75)
        _assert_dialog_inside(case, page, viewport)
        page.click("#chat-close")
        case.assertFalse(_selected_state(page)["assistant"]["open"])
        case.assertEqual(guarded.page_errors, [])
        case.assertEqual(guarded.external, [])
    finally:
        guarded.close()

    for distance in (5, 21):
        guarded = _new_guarded_page(browser, viewport, entry_port)
        try:
            page = guarded.page
            _load_entry(guarded, entry_origin)
            before = _assistant_position(page)
            _drag_avatar(page, -distance)
            state = _selected_state(page)
            case.assertFalse(
                state["assistant"]["open"],
                f"drag {distance}px must not open the dialog",
            )
            after = _assistant_position(page)
            case.assertAlmostEqual(after["left"], before["left"] - distance, delta=1.5)
            case.assertAlmostEqual(after["top"], before["top"], delta=0.75)
            _click_avatar(page)
            case.assertTrue(_selected_state(page)["assistant"]["open"])
            _assert_dialog_inside(case, page, viewport)
            page.click("#chat-close")
            case.assertFalse(_selected_state(page)["assistant"]["open"])
            case.assertEqual(guarded.page_errors, [])
            case.assertEqual(guarded.external, [])
        finally:
            guarded.close()

    guarded = _new_guarded_page(browser, viewport, entry_port)
    try:
        page = guarded.page
        _load_entry(guarded, entry_origin)
        _drag_avatar(page, -int(width * 0.62))
        state = _selected_state(page)
        case.assertFalse(state["assistant"]["open"])
        moved = _assistant_position(page)
        case.assertLess(moved["left"], width / 2)
        _click_avatar(page)
        case.assertTrue(_selected_state(page)["assistant"]["open"])
        left_box = _assert_dialog_inside(case, page, viewport)
        case.assertLess(left_box["x"] + left_box["width"] / 2, width / 2 + 1)
        page.set_viewport_size({"width": max(900, width - 180), "height": max(640, height - 80)})
        page.wait_for_timeout(350)
        resized = {"width": max(900, width - 180), "height": max(640, height - 80)}
        _assert_dialog_inside(case, page, (resized["width"], resized["height"]))
        case.assertEqual(guarded.page_errors, [])
        case.assertEqual(guarded.external, [])
    finally:
        guarded.close()


def _check_badges(case, browser, entry_port, entry_origin, viewport, health_version):
    guarded = _new_guarded_page(browser, viewport, entry_port)
    try:
        page = guarded.page
        _load_entry(guarded, entry_origin)
        response = _ask_ui(page, QUESTION)
        case.assertEqual(response.status, 200)
        answer = response.json()
        case.assertIn("[[人物:傅雷]]", answer["answer"])
        person_badges = page.locator("#chat-body .mention.person")
        case.assertTrue(person_badges.count() >= 1)
        case.assertEqual(person_badges.first.inner_text().strip(), "傅雷")
        case.assertRegex(person_badges.first.get_attribute("data-id") or "", r"^傅雷$")
        place_badges = page.locator("#chat-body .mention.place")
        case.assertTrue(place_badges.count() >= 1)
        place_label = place_badges.first.inner_text().strip()
        place_id = place_badges.first.get_attribute("data-id") or place_label
        case.assertTrue(place_id)

        person_badges.first.click()
        person_state = _selected_state(page)
        case.assertEqual(person_state["screen"], "river")
        case.assertEqual(person_state["hash"], "#river")
        case.assertEqual(person_state["river"]["personId"], "傅雷")
        case.assertTrue(person_state["river"]["deepRead"])
        case.assertIn("傅雷", page.locator("#river-side").inner_text())
        case.assertTrue(page.locator("#river.active").count() == 1)
        case.assertTrue(page.evaluate("() => window.HBH.appController.validate()"))

        page.locator("#chat-body .mention.place").first.click()
        city_state = _selected_state(page)
        case.assertEqual(city_state["screen"], "map")
        case.assertEqual(city_state["hash"], "#map")
        case.assertEqual(city_state["map"]["cityId"], place_id)
        case.assertTrue(city_state["map"]["paused"])
        case.assertFalse(city_state["map"]["playing"])
        case.assertEqual(city_state["mapSnapshot"]["cityId"], place_id)
        case.assertTrue(city_state["mapSnapshot"]["cityMode"])
        case.assertIn(f"{place_id}｜全部事件", page.locator("#map").inner_text())
        case.assertTrue(page.evaluate("() => window.HBH.appController.validate()"))

        negative = page.evaluate(
            """() => {
                const host = document.createElement('div');
                host.id = 'negative-badge-host';
                host.style.cssText = 'position:fixed;left:0;top:0;z-index:200000;background:#fff;';
                document.body.appendChild(host);
                const model = window.HBH.assistant.renderAnswer({
                    answer: '[[人物:王伯敏]][[地名:东京]][[人物:无据者]][[人物:傅雷]][[地名:北平]]',
                    mentions: [
                        {type: '人物', id: '傅雷', display_name: '傅雷'},
                        {type: '地名', id: 'place:北京', display_name: '北平'}
                    ],
                    index_version: %s
                }, {
                    container: host,
                    document: document,
                    expectedVersion: %s,
                    journey: window.LIFE_JOURNEY,
                    river: window.HBH_RIVER,
                    atlas: window.HBH_ATLAS
                });
                const badges = Array.from(host.querySelectorAll('.mention')).map(el => ({
                    text: el.textContent,
                    type: el.getAttribute('data-type'),
                    id: el.getAttribute('data-id')
                }));
                const text = host.innerText;
                return {badges, text, suppressed: model.suppressed};
            }""" % (json.dumps(health_version), json.dumps(health_version))
        )
        case.assertEqual(
            negative["badges"],
            [
                {"text": "傅雷", "type": "人物", "id": "傅雷"},
                {"text": "北京", "type": "地名", "id": "北京"},
            ],
        )
        case.assertIn("未发徽标", negative["text"])
        case.assertIn("无核验交往档案", negative["text"])
        case.assertIn("非29城", negative["text"])
        case.assertNotIn("王伯敏", [badge["text"] for badge in negative["badges"]])
        case.assertNotIn("东京", [badge["text"] for badge in negative["badges"]])

        page.locator("#negative-badge-host .mention.place").click()
        beijing = _selected_state(page)
        case.assertEqual(beijing["screen"], "map")
        case.assertEqual(beijing["map"]["cityId"], "北京")
        case.assertTrue(beijing["map"]["paused"])
        case.assertFalse(beijing["map"]["playing"])
        case.assertEqual(guarded.page_errors, [])
        case.assertEqual(guarded.external, [])
        case.assertEqual(_unexpected_console_errors(guarded), [])
    finally:
        guarded.close()


def _check_history(case, browser, entry_port, entry_origin, viewport):
    guarded = _new_guarded_page(browser, viewport, entry_port)
    try:
        page = guarded.page
        _load_entry(guarded, entry_origin)
        _open_assistant(page)
        for index in range(1, 8):
            response = _ask_ui(page, f"黄宾虹晚年与傅雷的交往（第{index}轮）")
            case.assertEqual(response.status, 200)
            payload = response.json()
            case.assertEqual(payload["mode"], "evidence")
            page.wait_for_function(
                "(count) => document.getElementById('assistant').__assistantController"
                ".session.rounds.length >= Math.min(count, 6)",
                arg=index,
            )
        session = page.evaluate(
            """() => {
                const s = document.getElementById('assistant').__assistantController.session;
                return {
                    history: s.history.map(row => ({role: row.role, content: row.content})),
                    rounds: s.rounds.map(row => row.question)
                };
            }"""
        )
        case.assertEqual(len(session["history"]), 12)
        case.assertEqual(session["history"][0]["role"], "user")
        case.assertIn("第2轮", session["history"][0]["content"])
        case.assertIn("第7轮", session["history"][-2]["content"])
        case.assertEqual(session["history"][-1]["role"], "assistant")
        case.assertEqual(len(session["rounds"]), 6)
        case.assertIn("第2轮", session["rounds"][0])
        case.assertIn("第7轮", session["rounds"][-1])
        case.assertFalse(any("第1轮" in row["content"] for row in session["history"]))
        case.assertEqual(guarded.page_errors, [])
        case.assertEqual(guarded.external, [])
        case.assertEqual(_unexpected_console_errors(guarded), [])
    finally:
        guarded.close()


def _paused_snapshot(page):
    return page.evaluate(
        """() => {
            const state = window.HBH_STORE.getState();
            const ctrl = document.getElementById('map').__mapController;
            const snap = ctrl.getSnapshot();
            return {
                screen: state.screen,
                cityId: state.map.cityId,
                playhead: state.map.playhead,
                holdRemaining: state.map.holdRemaining,
                playing: state.map.playing,
                paused: state.map.paused,
                ctrlCityId: snap.cityId,
                ctrlPlayhead: snap.playhead,
                ctrlHold: snap.holdRemaining,
                ctrlPaused: snap.paused,
                ctrlPlaying: snap.playing,
                year: snap.year,
                mode: snap.mode
            };
        }"""
    )


def _wait_for_map_progress(case, page, minimum_playhead=650):
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        snap = _paused_snapshot(page)
        if snap["ctrlHold"] <= 0 and snap["ctrlPlayhead"] >= minimum_playhead:
            return snap
        page.wait_for_timeout(80)
    case.fail(f"map playback did not pass the intro hold: {_paused_snapshot(page)}")


def _check_city_resume(case, browser, entry_port, entry_origin, viewport):
    guarded = _new_guarded_page(browser, viewport, entry_port)
    try:
        page = guarded.page
        _load_entry(guarded, entry_origin)
        result = page.evaluate(
            "() => window.HBH.onMention('地名', '上海')"
        )
        case.assertTrue(result["ok"])
        first = _paused_snapshot(page)
        case.assertEqual(first["screen"], "map")
        case.assertEqual(first["cityId"], "上海")
        case.assertTrue(first["paused"])
        case.assertFalse(first["playing"])
        case.assertAlmostEqual(first["holdRemaining"], 3000.0, delta=1.0)
        case.assertEqual(first["playhead"], 0)
        case.assertEqual(first["year"], 1865)
        case.assertEqual(first["mode"], "city")
        case.assertIn("上海｜全部事件", page.locator("#map").inner_text())
        page.wait_for_timeout(3100)
        remained = _paused_snapshot(page)
        case.assertEqual(remained["cityId"], "上海")
        case.assertTrue(remained["paused"])
        case.assertFalse(remained["playing"])
        case.assertAlmostEqual(remained["holdRemaining"], 3000.0, delta=1.0)
        case.assertAlmostEqual(remained["ctrlHold"], 3000.0, delta=1.0)
        case.assertEqual(remained["playhead"], 0)
        case.assertEqual(remained["mode"], "city")
        case.assertEqual(page.locator("#map-pause").inner_text().strip(), "继续")

        page.click("#map-pause")
        page.wait_for_function(
            "() => window.HBH_STORE.getState().map.cityId === null && "
            "window.HBH_STORE.getState().map.playing === true"
        )
        resumed = _paused_snapshot(page)
        case.assertIsNone(resumed["cityId"])
        case.assertFalse(resumed["paused"])
        case.assertTrue(resumed["playing"])
        case.assertGreater(resumed["ctrlHold"], 2700.0)
        case.assertLessEqual(resumed["ctrlHold"], 3000.0)
        case.assertLessEqual(resumed["ctrlPlayhead"], 1.0)
        page.wait_for_timeout(1000)
        mid = _paused_snapshot(page)
        case.assertGreaterEqual(mid["ctrlHold"], 1400.0)
        case.assertLessEqual(mid["ctrlHold"], 2200.0)
        case.assertLessEqual(mid["ctrlPlayhead"], 1.0)
        page.wait_for_timeout(2300)
        progressed = _paused_snapshot(page)
        case.assertLessEqual(progressed["ctrlHold"], 1.0)
        case.assertGreater(progressed["ctrlPlayhead"], 100.0)
        case.assertTrue(progressed["playing"])
        case.assertFalse(progressed["paused"])
        case.assertEqual(guarded.page_errors, [])
        case.assertEqual(guarded.external, [])
    finally:
        guarded.close()

    guarded = _new_guarded_page(browser, viewport, entry_port)
    try:
        page = guarded.page
        _load_entry(guarded, entry_origin)
        page.evaluate("() => window.HBH_STORE.navigate('map')")
        page.wait_for_function(
            "() => window.HBH_STORE.getState().screen === 'map' && "
            "document.getElementById('map').__mapController"
        )
        before_city = _wait_for_map_progress(case, page)
        before_playhead = before_city["ctrlPlayhead"]
        case.assertGreater(before_playhead, 500.0)
        result = page.evaluate("() => window.HBH.onMention('地名', '上海')")
        case.assertTrue(result["ok"])
        page.wait_for_timeout(60)
        city = _paused_snapshot(page)
        case.assertEqual(city["cityId"], "上海")
        case.assertTrue(city["paused"])
        case.assertFalse(city["playing"])
        case.assertLessEqual(city["ctrlHold"], 1.0)
        case.assertGreaterEqual(city["ctrlPlayhead"], before_playhead - 1.0)
        held_playhead = city["ctrlPlayhead"]
        page.wait_for_timeout(650)
        still = _paused_snapshot(page)
        case.assertEqual(still["cityId"], "上海")
        case.assertTrue(still["paused"])
        case.assertAlmostEqual(still["ctrlPlayhead"], held_playhead, delta=1.0)

        page.click("#map-pause")
        page.wait_for_function(
            "() => window.HBH_STORE.getState().map.cityId === null && "
            "window.HBH_STORE.getState().map.playing === true"
        )
        page.wait_for_timeout(40)
        resumed = _paused_snapshot(page)
        case.assertIsNone(resumed["cityId"])
        case.assertTrue(resumed["playing"])
        case.assertFalse(resumed["paused"])
        case.assertGreaterEqual(resumed["ctrlPlayhead"], held_playhead - 2.0)
        latest = resumed["ctrlPlayhead"]
        page.wait_for_timeout(650)
        advanced = _paused_snapshot(page)
        case.assertGreater(advanced["ctrlPlayhead"], latest + 350.0)
        case.assertTrue(advanced["playing"])
        case.assertFalse(advanced["paused"])
        case.assertEqual(guarded.page_errors, [])
        case.assertEqual(guarded.external, [])
    finally:
        guarded.close()


def _check_stop_api(case, service, browser, viewport):
    guarded = _new_guarded_page(browser, viewport, service.entry_port)
    try:
        page = guarded.page
        _load_entry(guarded, service.entry_origin)
        response = _ask_ui(page, QUESTION)
        case.assertEqual(response.status, 200)
        first_answer = response.json()
        case.assertTrue(first_answer["answer"])
        service.stop_api()
        case.assertIsNotNone(service.api.poll())

        payload = {
            "question": QUESTION,
            "history": [],
            "index_version": first_answer["index_version"],
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        raw_body = _raw_status(
            case, service.entry_port, 503, "POST", ASK, body,
            [("Origin", service.entry_origin)],
        )
        detail = json.loads(raw_body)["detail"]
        for expected in ("降级", "python -m service.api", service.entry_origin, service.api_origin):
            case.assertIn(expected, detail)
        _raw_status(case, service.entry_port, 503)
        _raw_status(case, service.entry_port, 200, path="/web/assistant.js")
        _raw_status(case, service.entry_port, 200, path="/web/index.html")
        with case.assertRaises(OSError):
            _raw_request(service.api_port, timeout=1)

        before = page.locator("#chat-body .msg.assistant").count()
        page.fill("#chat-input", QUESTION)
        with page.expect_response(
            lambda response: response.url.endswith(ASK) and response.request.method == "POST",
            timeout=20000,
        ) as response_info:
            page.click("#chat-form button")
        case.assertEqual(response_info.value.status, 503)
        page.wait_for_function(
            "(count) => document.querySelectorAll('#chat-body .msg.assistant').length > count",
            arg=before,
        )
        latest = page.locator("#chat-body .msg.assistant").last.inner_text()
        case.assertIn("降级", latest)
        case.assertIn("python -m service.api", latest)
        case.assertIn("python -m service.entry", latest)

        page.evaluate("() => window.HBH.appController.navigate('map')")
        page.wait_for_function("() => document.getElementById('map').classList.contains('active')")
        case.assertTrue(page.evaluate("() => window.HBH.appController.validate()"))
        page.evaluate("() => window.HBH.appController.navigate('brush')")
        page.wait_for_function("() => document.getElementById('brush').classList.contains('active')")
        case.assertTrue(page.evaluate("() => window.HBH.appController.validate()"))
        case.assertEqual(guarded.page_errors, [])
        case.assertEqual(guarded.external, [])
    finally:
        guarded.close()

    guarded = _new_guarded_page(browser, viewport, service.entry_port)
    try:
        _load_entry(guarded, service.entry_origin)
        case.assertEqual(guarded.page.title(), "数字黄宾虹 · 五屏宣纸水墨展厅")
        case.assertTrue(guarded.page.locator("#assistant .sprite").count() == 1)
        case.assertEqual(guarded.page_errors, [])
        case.assertEqual(guarded.external, [])
    finally:
        guarded.close()


def assistant(case):
    """W.assistant: drag threshold, evidenced badges, city resume and stopped API degradation."""
    with _dual_service() as service:
        health = json.loads(_raw_status(case, service.entry_port, 200))
        with _browser() as (browser, _):
            for viewport in VIEWPORTS:
                _check_drag_thresholds(
                    case, browser, service.entry_port, service.entry_origin, viewport
                )
                _check_badges(
                    case, browser, service.entry_port, service.entry_origin,
                    viewport, health["index_version"],
                )
                _check_city_resume(
                    case, browser, service.entry_port, service.entry_origin, viewport
                )
            _check_history(
                case, browser, service.entry_port, service.entry_origin, VIEWPORTS[0]
            )
            _check_stop_api(case, service, browser, VIEWPORTS[0])


class W:
    offline = staticmethod(offline)
    assistant = staticmethod(assistant)
