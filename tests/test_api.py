"""Real loopback integration suite, run with python tests/test_api.py."""
from copy import deepcopy
from http.client import HTTPConnection
import json
import multiprocessing
import os
from pathlib import Path
import socket
import sys
import time
import unittest

import psutil

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import retrieval_cases as cases
from service import api, entry

HOST = "127.0.0.1"
ASK = "/api/ask"
HEALTH = "/api/health"
STATIC = "data/art_history_cards.json"


def launch(backend, e, a):
    for key in list(os.environ):
        if key.upper().endswith(("KEY", "TOKEN")):
            del os.environ[key]
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      TRANSFORMERS_VERBOSITY="error", HF_HUB_DISABLE_PROGRESS_BARS="1")

    def loopback(event, args):
        if event in ("socket.connect", "socket.sendto", "socket.bind"):
            if args[1][0] != HOST:
                raise PermissionError("external network disabled")
        if event == "socket.getaddrinfo" and args[0] != HOST:
            raise PermissionError("external DNS disabled")

    sys.addaudithook(loopback)
    if backend:
        api.serve(ROOT, a, e)
    else:
        entry.serve_entry(ROOT, a, e, public=entry.public_files(ROOT) | {STATIC})


def stop(process):
    if process.is_alive():
        process.terminate()
    process.join(10)
    if process.is_alive():
        process.kill()
        process.join()


def request(port, method="GET", path=HEALTH, body=None, headers=(), chunked=False):
    client = HTTPConnection(HOST, port, timeout=15)
    try:
        client.putrequest(method, path, skip_host=any(k.lower() == "host" for k, _ in headers))
        for name, value in headers:
            client.putheader(name, value)
        if body is not None:
            client.putheader("Content-Type", "application/json")
            if chunked:
                client.putheader("Transfer-Encoding", "chunked")
                body = [body[:32768], body[32768:65536], body[65536:]]
            else:
                client.putheader("Content-Length", str(len(body)))
        client.endheaders(body, encode_chunked=chunked)
        response = client.getresponse()
        return response.status, response.getheaders(), response.read()
    finally:
        client.close()


class Q(unittest.TestCase):
    def id(self):
        return "Q.evidence"

    def __str__(self):
        return self.id()

    def status(self, expected, *args, **kwargs):
        code, headers, raw = request(*args, **kwargs)
        self.assertEqual(code, expected, raw[:250])
        self.assertFalse(any(k.lower() in ("access-control-allow-origin", "location")
                             for k, _ in headers))
        return raw

    def evidence(self):
        with socket.socket() as first, socket.socket() as second:
            first.bind((HOST, 0))
            second.bind((HOST, 0))
            e, a = first.getsockname()[1], second.getsockname()[1]
        self.assertNotEqual(e, a)
        origin = f"http://{HOST}:{e}"
        upstream = f"http://{HOST}:{a}"
        valid = [("Origin", origin)]
        services = []
        for backend in (False, True):
            process = multiprocessing.get_context("spawn").Process(
                target=launch, args=(backend, origin, upstream))
            process.start()
            services.append(process)
            self.addCleanup(stop, process)
        self.assertNotEqual(services[0].pid, services[1].pid)
        snapshot = cases.search.load_snapshot(ROOT)
        deadline = time.monotonic() + 180
        for service, port in zip(services, (e, a)):
            while time.monotonic() < deadline and service.is_alive():
                listeners = [c.laddr for c in psutil.Process(service.pid).net_connections("tcp")
                             if c.status == psutil.CONN_LISTEN]
                if listeners:
                    self.assertEqual(listeners, [(HOST, port)])
                    break
                service.join(.2)
            else:
                self.fail(f"listener {port} not ready: exit={service.exitcode}")

        health = json.loads(self.status(200, e))
        self.assertEqual(health, json.loads(self.status(200, a)))
        self.assertTrue(health["retrieval"])
        self.assertFalse(health["generation"])
        self.assertEqual(health["index_version"], snapshot["header"]["index_version"])
        payload = dict(question=cases.QUESTION, history=[], index_version=health["index_version"])

        def encode(**changes):
            return json.dumps(payload | changes, ensure_ascii=False).encode()

        def ask(code=200, **changes):
            return json.loads(self.status(code, e, "POST", ASK, encode(**changes), valid))

        answer = ask()
        cases.evidence(self, answer, snapshot)
        for field, value in (("pages", [0]), ("text", "伪造引文。"), ("age_sui", -1)):
            broken = deepcopy(answer)
            broken["claims"][0][field] = value
            with self.assertRaises(AssertionError):
                cases.citations(self, broken, snapshot)

        card = next(iter(snapshot["out"]["cards"].values()))
        review = ask(question=card["text"])
        self.assertEqual(review["cards"][0]["card_id"], card["card_id"])
        cases.citations(self, review, snapshot)
        for question, status, message in (("ZXQ987654321", "no_hit", "未命中"),
                                          (cases.MISSING, "not_recorded", "未载")):
            refusal = ask(question=question, history=[{"role": "user", "content": cases.MISSING}])
            self.assertEqual(refusal["status"], status)
            self.assertIn(message, refusal["answer"])
            self.assertNotIn("月球轨道图", refusal["answer"])
            for key in ("claims", "mentions", "chunks", "triples", "cards", "background"):
                self.assertEqual(refusal[key], [])
        owner = ask(question="黄宾虹")
        self.assertEqual(owner["rankings"]["one_hop"], [])
        self.assertEqual(owner["triples"], [])
        ask(400, question="  ")
        ask(409, index_version="other")
        ask(409, history=[{"index_version": "old"}])
        ask(400, upstream=upstream)

        body = encode()
        for port, other in ((e, a), (a, e)):
            for host in ("evil.example", f"{HOST}:{other}", HOST):
                self.status(400, port, "POST", ASK, body, valid + [("Host", host)])
            for bad in ("null", "https://evil.example", upstream, origin + "/",
                        origin.replace("http:", "https:"), origin + ", " + origin, ""):
                self.status(403, port, "POST", ASK, body, [("Origin", bad)])
            self.status(403, port, "OPTIONS", ASK, headers=[
                ("Origin", "https://evil.example"), ("Access-Control-Request-Method", "POST")])
            self.status(403, port, "POST", ASK, body, valid * 2)
            self.status(403, port, "POST", ASK, body)
            self.status(403, port, headers=[("Origin", "null")])
            self.status(413, port, "POST", ASK, headers=valid + [("Content-Length", "65537")])
            for chunked in (False, True):
                accepted = self.status(200, port, "POST", ASK, body.ljust(65536), valid, chunked)
                self.assertEqual(json.loads(accepted)["claims"], answer["claims"])
                self.status(413, port, "POST", ASK, body.ljust(65537), valid, chunked)
        self.status(200, e, headers=[("X-Forwarded-Host", "evil.example"),
                                     ("X-Forwarded-Proto", "https")])
        for method, path in (("GET", ASK), ("POST", HEALTH), ("GET", "/api/other"),
                             ("GET", HEALTH + "?upstream=" + upstream), ("GET", "/service/api.py")):
            self.status(404, e, method, path, headers=valid)
        static = (ROOT / STATIC).read_bytes()
        self.assertEqual(self.status(200, e, path="/" + STATIC), static)
        self.status(403, e, path="/" + STATIC, headers=[("Origin", "null")])

        # Stall the actual upstream. A partial upload consumes part of the same deadline.
        server = psutil.Process(services[1].pid)
        server.suspend()
        try:
            with socket.create_connection((HOST, e), timeout=14) as conn:
                start = time.monotonic()
                conn.sendall((f"POST {ASK} HTTP/1.1\r\nHost: {HOST}:{e}\r\nOrigin: {origin}\r\n"
                              f"Content-Length: {len(body)}\r\n\r\n").encode() + body[:1])
                services[0].join(2)
                conn.sendall(body[1:])
                proxy = psutil.Process(services[0].pid)
                while time.monotonic() - start < 9:
                    connections = proxy.net_connections("tcp")
                    if any(c.raddr == (HOST, a) and c.status == psutil.CONN_ESTABLISHED
                           for c in connections):
                        break
                    services[0].join(.1)
                else:
                    self.fail(f"no upstream connection: {connections}, response={conn.recv(512)!r}")
                self.assertIn(b" 504 ", conn.recv(512).splitlines()[0])
                self.assertTrue(9.5 <= time.monotonic() - start < 11.5)
                self.assertFalse(any(c.raddr == (HOST, a) and c.status == psutil.CONN_ESTABLISHED
                                     for c in proxy.net_connections("tcp")))
        finally:
            server.resume()
        stop(services[1])
        detail = ask(503)["detail"]
        for item in ("降级", "python -m service.api", origin, upstream):
            self.assertIn(item, detail)
        self.status(503, e)
        self.assertEqual(self.status(200, e, path="/" + STATIC), static)
        self.assertTrue(services[0].is_alive())


def load_tests(loader, tests, pattern):
    return unittest.TestSuite([Q("evidence")])


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestReviewIsolation(unittest.TestCase):
    def test_evidence(self):
        with self.subTest("Q.evidence"):
            snapshot = api.load(ROOT)
            card = next(iter(snapshot["out"]["cards"].values()))
            payload = dict(question=card["text"], history=[],
                           index_version=snapshot["header"]["index_version"])
            result = api.ask(payload, snapshot)
            self.assertEqual(result["mode"], "evidence")
            self.assertEqual(result["cards"][0]["card_id"], card["card_id"])
            self.assertGreaterEqual(result["cards"][0]["cosine"], 0.580)
            cases.citations(self, result, snapshot)
            review = next(c for c in result["claims"] if c["type"] == "review")
            self.assertEqual(review["card_ids"], [card["card_id"]])
            self.assertEqual(review["text"], card["text"])
            self.assertNotIn("event_ids", review)
            self.assertNotIn("pages", review)
            broken = deepcopy(result)
            forged = next(c for c in broken["claims"] if c["type"] == "review")
            forged["pages"] = [1]
            with self.assertRaises(AssertionError):
                cases.citations(self, broken, snapshot)
