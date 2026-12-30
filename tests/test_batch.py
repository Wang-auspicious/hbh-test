"""Task 1.9.8: A.delivery (AC-01) and A.results (AC-24) acceptance tests."""

import sys

sys.dont_write_bytecode = True

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

import batch
from audit import delivery as delivery_audit


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, ensure_ascii=False, sort_keys=True,
                      allow_nan=False, separators=(",", ":"))
    path.write_bytes((text + "\n").encode("utf-8"))


def write_text(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(value.encode("utf-8"))


def build_delivery_fixture(base, candidate="a" * 32, version="1.0.0"):
    base = Path(base)
    candidate_root = base / "checkpoints" / "C5" / "candidates" / candidate
    raw_para = "甲子年迁上海。"
    paragraphs = [{
        "para_id": "para_1",
        "page": 1,
        "raw_start": 0,
        "raw_end": len(raw_para),
        "raw_para": raw_para,
    }]
    provenance = {
        "converter": "zhconv:zh-hans",
        "offsets": "codepoints",
        "source": "raw_data/黄賓虹年譜黄賓虹年譜1.doc",
        "document_id": "d" * 64,
        "layout_id": "l" * 64,
    }
    event = {
        "event_id": "e1",
        "para_id": "para_1",
        "page": 1,
        "year": 1865,
        "raw_text": raw_para,
        "text": raw_para,
        "evidence_spans": [{
            "event_id": "e1",
            "para_id": "para_1",
            "page": 1,
            "raw_start": 0,
            "raw_end": len(raw_para),
            "rule_id": "paragraph_content",
        }],
    }
    events = {
        "outputs": {"events": [event]},
        "counts": {"events": 1},
        "issues": [],
        "provenance": provenance,
    }
    graph = {
        "outputs": {
            "nodes": [{"id": "n1", "kind": "persons"},
                      {"id": "n2", "kind": "artworks"}],
            "edges": [{"id": "edge:1", "source": "n1", "target": "n2",
                       "type": "CREATED", "event_id": "e1"}],
        },
        "counts": {"nodes": 2, "edges": 1},
        "issues": [],
        "provenance": provenance,
    }
    overview = {
        "meta": {"version": version, "metrics": {"events": 1}},
        "provenance": provenance,
    }
    brush = {"meta": {"version": version, "metrics": {"quotes": 0}}}

    write_json(candidate_root / "data" / "paragraphs.json", paragraphs)
    write_json(candidate_root / "data" / "hbh_events_raw.json", events)
    write_json(candidate_root / "data" / "hbh_knowledge_graph.json", graph)
    write_json(candidate_root / "data" / "overview.json", overview)
    write_json(candidate_root / "data" / "brush.json", brush)
    html = (
        "<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<link rel=\"stylesheet\" href=\"paper.css\"></head><body>"
        "<section id=\"prologue\" class=\"screen active\"></section>"
        "<section id=\"map\" class=\"screen\"></section>"
        "<section id=\"atlas\" class=\"screen\"></section>"
        "<section id=\"river\" class=\"screen\"></section>"
        "<section id=\"brush\" class=\"screen\"></section>"
        "<script src=\"app.js\"></script></body></html>"
    )
    write_text(candidate_root / "web" / "index.html", html)
    write_text(candidate_root / "web" / "paper.css", "body{margin:0}")
    write_text(candidate_root / "web" / "app.js", "globalThis.APP=true;\n")

    events_version = delivery_audit.digest_value(events)
    graph_version = delivery_audit.digest_value(graph)
    payload = {
        "outputs": {"chunks": []},
        "counts": {"events": 1},
        "issues": [],
        "provenance": {
            "index_version": f"idx-{version}",
            "events_version": events_version,
            "graph_version": graph_version,
        },
    }
    payload_path = candidate_root / "indexes" / "retrieval.json"
    write_json(payload_path, payload)
    inputs = {}
    for relative in (
        "data/paragraphs.json",
        "data/hbh_events_raw.json",
        "data/hbh_knowledge_graph.json",
    ):
        inputs[relative] = delivery_audit.sha256_file(candidate_root / relative)
    index_manifest = {
        "schema": 1,
        "inputs": inputs,
        "outputs": {
            "indexes/retrieval.json": delivery_audit.sha256_file(payload_path)
        },
        "provenance": payload["provenance"],
        "counts": payload["counts"],
        "issues": [],
        "index_version": payload["provenance"]["index_version"],
    }
    index_manifest["snapshot_version"] = delivery_audit.digest_value(index_manifest)
    write_json(candidate_root / "indexes" / "manifest.json", index_manifest)

    output_names = (
        "web/index.html",
        "web/paper.css",
        "web/app.js",
        "data/paragraphs.json",
        "data/hbh_events_raw.json",
        "data/hbh_knowledge_graph.json",
        "data/overview.json",
        "data/brush.json",
        "indexes/manifest.json",
        "indexes/retrieval.json",
    )
    outputs = {
        relative: delivery_audit.sha256_file(candidate_root / relative)
        for relative in output_names
    }
    manifest = {
        "candidate": candidate,
        "stage": "C5",
        "version": version,
        "outputs": outputs,
        "counts": {"files": len(outputs)},
        "issues": [],
        "provenance": provenance,
    }
    manifest_path = candidate_root / "manifest.json"
    write_json(manifest_path, manifest)
    current = base / "checkpoints" / "C5" / "current"
    write_json(current / "manifest.json", manifest)
    lock = batch.lock_candidate(current / "manifest.json", base)
    registered = {
        "schema_version": 1,
        "candidate": candidate,
        "stage": "C5",
        "version": version,
        "lock_digest": lock["lock_digest"],
        "checks": {
            "AC-01": {
                "check_id": "AC-01",
                "status": "passed",
                "candidate": candidate,
                "version": version,
                "passed": True,
                "issues": [],
            },
        },
        "layers": {
            str(index): {"passed": True, "checks": []}
            for index in range(1, 6)
        },
    }
    result_path = base / "tests" / "results" / candidate / "registered.json"
    write_json(result_path, registered)
    return {
        "base": base,
        "candidate": candidate,
        "version": version,
        "candidate_root": candidate_root,
        "manifest_path": current / "manifest.json",
        "result_path": result_path,
        "lock": lock,
    }


def refresh_manifest(fixture):
    manifest_path = fixture["candidate_root"] / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for relative in list(manifest["outputs"]):
        target = fixture["candidate_root"] / relative
        manifest["outputs"][relative] = delivery_audit.sha256_file(target)
    write_json(manifest_path, manifest)
    write_json(fixture["manifest_path"], manifest)


def make_registry():
    def entry(check_id, dependencies=(), viewport=()):
        return {
            "check_id": check_id,
            "req_id": "REQ-01",
            "prd_id": "P-01",
            "ac_id": "AC-01",
            "owner": f"owner-{check_id}",
            "function": f"tests/sample.py:{check_id}",
            "inputs": [f"input:{check_id}"],
            "expected": f"expected:{check_id}",
            "dependencies": list(dependencies),
            "viewport": list(viewport),
            "kind": "integration",
        }

    return {
        "schema_version": 1,
        "entries": [
            entry("AC-01"),
            entry("AC-02", ["AC-01"]),
            entry("AC-03", ["AC-01"]),
            entry("AC-04", ["AC-02", "AC-03"]),
            entry("AC-05", ["AC-03"]),
            entry("B01@1440x900", [], ["1440x900"]),
            entry("V01@1440x900", [], ["1440x900"]),
            entry("G01"),
            entry("AC-25", ["G01"]),
            entry("AC-26", ["AC-01"]),
        ],
    }


def make_record(entry, lock, status, **extra):
    record = {
        "check_id": entry["check_id"],
        "status": status,
        "candidate": lock["candidate"],
        "version": lock["version"],
        "owner": entry["owner"],
        "function": entry["function"],
        "entry_digest": batch.entry_digest(entry),
    }
    if "@" in entry["check_id"]:
        record["viewport"] = entry["check_id"].rsplit("@", 1)[1]
    if status == "passed":
        record["passed"] = True
        record["issues"] = []
    else:
        record["passed"] = False
        record["issues"] = [{"code": status.upper(), "detail": entry["check_id"]}]
    record.update(extra)
    return record


def results_lock(candidate="candidate-results", version="1.0.0"):
    return {
        "candidate": candidate,
        "stage": "C5",
        "version": version,
        "lock_digest": "lock-" + candidate,
        "manifest_digest": "manifest-" + candidate,
        "outputs": {},
    }


def registered_document(lock, records):
    return {
        "schema_version": 1,
        "candidate": lock["candidate"],
        "stage": lock["stage"],
        "version": lock["version"],
        "lock_digest": lock["lock_digest"],
        "checks": records,
        "layers": {
            str(index): {"passed": False, "checks": []}
            for index in range(1, 6)
        },
    }


class A(unittest.TestCase):
    maxDiff = None

    def assert_delivery_error(self, callback, pattern):
        with self.assertRaises(AssertionError) as caught:
            callback()
        error = caught.exception
        self.assertEqual(getattr(error, "code", None), "ERR_ASSERTION")
        self.assertRegex(str(error), pattern)
        return error

    def delivery(self):
        """A.delivery"""
        with tempfile.TemporaryDirectory(prefix="hbh-batch-delivery-") as temp:
            base = Path(temp)
            fixture = build_delivery_fixture(base / "ok")
            report = batch.delivery(fixture["base"])
            self.assertTrue(report["passed"], report["first_error"])
            self.assertEqual(report["candidate"], fixture["candidate"])
            self.assertEqual(report["stage"], "C5")
            self.assertEqual(report["version"], fixture["version"])
            self.assertEqual(report["entry"], "web/index.html")
            self.assertEqual(report["events"], 1)
            self.assertEqual(report["traceable_events"], 1)
            self.assertEqual(report["graph_nodes"], 2)
            self.assertEqual(report["graph_edges"], 1)
            self.assertEqual(report["index_version"], "idx-1.0.0")
            self.assertEqual(report["results_checks"], 1)
            self.assertEqual(report["layers"], ["1", "2", "3", "4", "5"])

            missing_index = build_delivery_fixture(base / "missing-index")
            (missing_index["candidate_root"] / "indexes" / "retrieval.json").unlink()
            self.assert_delivery_error(
                lambda: batch.delivery(missing_index["base"]),
                r"missing candidate output",
            )

            broken_link = build_delivery_fixture(base / "broken-link")
            entry_path = broken_link["candidate_root"] / "web" / "index.html"
            html = entry_path.read_text(encoding="utf-8")
            entry_path.write_bytes(html.replace("app.js", "missing.js").encode("utf-8"))
            refresh_manifest(broken_link)
            self.assert_delivery_error(
                lambda: batch.delivery(broken_link["base"]),
                r"missing local reference: missing\.js",
            )

            version_mix = build_delivery_fixture(base / "version-mix")
            events_path = (version_mix["candidate_root"] / "data"
                           / "hbh_events_raw.json")
            mixed = json.loads(events_path.read_text(encoding="utf-8"))
            mixed["provenance"]["document_id"] = "f" * 64
            write_json(events_path, mixed)
            refresh_manifest(version_mix)
            self.assert_delivery_error(
                lambda: batch.delivery(version_mix["base"]),
                r"version mix",
            )

            trace = build_delivery_fixture(base / "trace")
            trace_events_path = (trace["candidate_root"] / "data"
                                 / "hbh_events_raw.json")
            trace_doc = json.loads(trace_events_path.read_text(encoding="utf-8"))
            trace_doc["outputs"]["events"][0]["raw_text"] = "篡改原文"
            write_json(trace_events_path, trace_doc)
            refresh_manifest(trace)
            self.assert_delivery_error(
                lambda: batch.delivery(trace["base"]),
                r"does not match cited paragraph span",
            )

            missing_results = build_delivery_fixture(base / "missing-results")
            missing_results["result_path"].unlink()
            self.assert_delivery_error(
                lambda: batch.delivery(missing_results["base"]),
                r"missing registered results",
            )

            wrong_results = build_delivery_fixture(base / "wrong-results")
            result_doc = json.loads(wrong_results["result_path"].read_text(
                encoding="utf-8"))
            result_doc["candidate"] = "b" * 32
            write_json(wrong_results["result_path"], result_doc)
            self.assert_delivery_error(
                lambda: batch.delivery(wrong_results["base"]),
                r"registered results candidate mismatch",
            )

            print(
                "[AC-01 delivery] candidate=%s outputs=%d events=%d traceable=%d "
                "graph=%d/%d index=%s negatives=missing_index,bad_link,version_mix,"
                "traceability,missing_results,candidate_mismatch"
                % (
                    report["candidate"],
                    report["outputs_verified"],
                    report["events"],
                    report["traceable_events"],
                    report["graph_nodes"],
                    report["graph_edges"],
                    report["index_version"],
                ),
                flush=True,
            )

    def results(self):
        """A.results"""
        registry = make_registry()
        by_id = {entry["check_id"]: entry for entry in registry["entries"]}
        lock = results_lock()
        records = {
            "AC-01": make_record(by_id["AC-01"], lock, "passed"),
            "AC-02": make_record(by_id["AC-02"], lock, "passed"),
            "AC-03": make_record(by_id["AC-03"], lock, "failed"),
            "AC-04": make_record(by_id["AC-04"], lock, "blocked"),
            "B01@1440x900": make_record(by_id["B01@1440x900"], lock, "passed"),
            "V01@1440x900": make_record(by_id["V01@1440x900"], lock,
                                        "physical_pending"),
            "G01": make_record(by_id["G01"], lock, "passed"),
            "AC-25": make_record(by_id["AC-25"], lock, "passed"),
            "AC-26": make_record(by_id["AC-26"], lock, "stale"),
        }
        report = batch.results(
            registry,
            registered_document(lock, records),
            lock=lock,
        )
        self.assertFalse(report["passed"])
        self.assertEqual(report["failed"], ["AC-03"])
        self.assertEqual(report["blocked"], ["AC-04"])
        self.assertEqual(report["missing"], ["AC-05"])
        self.assertEqual(report["stale"], ["AC-26"])
        self.assertEqual(report["physical_pending"], ["V01@1440x900"])
        self.assertEqual(report["selected"], ["AC-03", "AC-05", "AC-26"])
        self.assertEqual(
            report["reused"],
            ["AC-01", "AC-02", "B01@1440x900", "G01", "AC-25"],
        )
        self.assertEqual(report["zero_tolerance_failures"], ["AC-03"])
        self.assertEqual(report["statuses"]["V01@1440x900"], "physical_pending")
        self.assertNotIn("V01@1440x900", report["selected"])
        with self.assertRaisesRegex(AssertionError, "acceptance batch failed"):
            batch.assert_results(report)

        recovered = deepcopy(records)
        recovered["AC-03"] = make_record(by_id["AC-03"], lock, "passed")
        recovered["AC-04"] = make_record(
            by_id["AC-04"], lock, "blocked",
        )
        recovered["AC-05"] = make_record(
            by_id["AC-05"], lock, "blocked", previous_status="failed",
        )
        recovered["AC-26"] = make_record(by_id["AC-26"], lock, "passed")
        recovery = batch.results(
            registry,
            registered_document(lock, recovered),
            lock=lock,
        )
        self.assertEqual(recovery["statuses"]["AC-03"], "passed")
        self.assertEqual(recovery["statuses"]["AC-04"], "missing")
        self.assertEqual(recovery["statuses"]["AC-05"], "stale")
        self.assertEqual(recovery["missing"], ["AC-04"])
        self.assertEqual(recovery["stale"], ["AC-05"])
        self.assertEqual(recovery["selected"], ["AC-04", "AC-05"])
        self.assertNotIn("AC-03", recovery["selected"])

        invalidated = deepcopy(recovered)
        invalidated["AC-01"] = make_record(
            by_id["AC-01"], lock, "passed", entry_digest="0" * 64,
        )
        invalidated["AC-04"] = make_record(by_id["AC-04"], lock, "passed")
        invalidated["AC-05"] = make_record(by_id["AC-05"], lock, "passed")
        invalidation = batch.results(
            registry,
            registered_document(lock, invalidated),
            lock=lock,
        )
        self.assertEqual(invalidation["statuses"]["AC-01"], "stale")
        self.assertEqual(invalidation["statuses"]["AC-02"], "stale")
        self.assertEqual(invalidation["statuses"]["AC-26"], "stale")
        for check_id in ("AC-01", "AC-02", "AC-26"):
            self.assertIn(check_id, invalidation["selected"])

        physical = deepcopy(recovered)
        physical["V01@1440x900"] = make_record(
            by_id["V01@1440x900"], lock, "physical_pending",
            physical=True,
            physical_measurement={
                "candidate": lock["candidate"],
                "viewport": "1440x900",
                "independent": True,
                "measured": True,
                "status": "passed",
                "reviewer": "independent-hardware-reviewer",
            },
        )
        physical_report = batch.results(
            registry,
            registered_document(lock, physical),
            lock=lock,
        )
        self.assertEqual(
            physical_report["statuses"]["V01@1440x900"], "passed",
        )
        invalid_physical = deepcopy(physical)
        invalid_physical["V01@1440x900"] = make_record(
            by_id["V01@1440x900"], lock, "physical_pending",
            physical=True,
            physical_measurement={
                "candidate": "other-candidate",
                "viewport": "1440x900",
                "independent": True,
                "measured": True,
                "status": "passed",
            },
        )
        self.assert_delivery_error(
            lambda: batch.results(
                registry,
                registered_document(lock, invalid_physical),
                lock=lock,
            ),
            r"physical measurement candidate mismatch",
        )

        duplicate = [
            make_record(by_id["AC-01"], lock, "passed"),
            make_record(by_id["AC-01"], lock, "passed"),
        ]
        self.assert_delivery_error(
            lambda: batch.results(
                registry,
                registered_document(lock, duplicate),
                lock=lock,
            ),
            r"duplicate result key: AC-01",
        )

        mismatch_candidate = registered_document(lock, recovered)
        mismatch_candidate["candidate"] = "other"
        self.assert_delivery_error(
            lambda: batch.results(registry, mismatch_candidate, lock=lock),
            r"result candidate mismatch",
        )

        wrong_owner = deepcopy(recovered)
        wrong_owner["AC-01"] = make_record(
            by_id["AC-01"], lock, "passed", owner="wrong-owner",
        )
        self.assert_delivery_error(
            lambda: batch.results(
                registry,
                registered_document(lock, wrong_owner),
                lock=lock,
            ),
            r"result owner mismatch",
        )

        wrong_viewport = deepcopy(recovered)
        wrong_viewport["B01@1440x900"] = make_record(
            by_id["B01@1440x900"], lock, "passed", viewport="1100x800",
        )
        self.assert_delivery_error(
            lambda: batch.results(
                registry,
                registered_document(lock, wrong_viewport),
                lock=lock,
            ),
            r"result viewport mismatch",
        )

        bad_passed = deepcopy(recovered)
        bad_passed["AC-01"] = make_record(
            by_id["AC-01"], lock, "passed",
            issues=[{"code": "INJECTED", "detail": "must fail"}],
        )
        self.assert_delivery_error(
            lambda: batch.results(
                registry,
                registered_document(lock, bad_passed),
                lock=lock,
            ),
            r"passed result has issues",
        )

        with tempfile.TemporaryDirectory(prefix="hbh-batch-run-") as temp:
            run_root = Path(temp)
            candidate = "b" * 32
            candidate_root = (run_root / "checkpoints" / "C5" / "candidates"
                              / candidate)
            write_text(candidate_root / "artifact.txt", "locked-candidate\n")
            manifest = {
                "candidate": candidate,
                "stage": "C5",
                "version": "2.0.0",
                "outputs": {
                    "artifact.txt": delivery_audit.sha256_file(
                        candidate_root / "artifact.txt"
                    ),
                },
                "provenance": {"document_id": "d" * 64},
                "issues": [],
            }
            manifest_path = candidate_root / "manifest.json"
            write_json(manifest_path, manifest)
            current_path = (run_root / "checkpoints" / "C5" / "current"
                            / "manifest.json")
            write_json(current_path, manifest)
            run_lock = batch.lock_candidate(current_path, run_root)
            run_records = {
                entry["check_id"]: make_record(entry, run_lock, "passed")
                for entry in registry["entries"]
            }
            run_records["AC-02"] = make_record(
                by_id["AC-02"], run_lock, "missing",
            )
            run_records["AC-03"] = make_record(
                by_id["AC-03"], run_lock, "failed",
            )
            prior = registered_document(run_lock, run_records)
            prior["checks"] = {
                key: value for key, value in prior["checks"].items()
                if value["status"] != "missing"
            }
            prior_path = (run_root / "tests" / "results" / candidate
                          / "registered.json")
            write_json(prior_path, prior)
            called = []

            def executor(entry, candidate_lock):
                self.assertEqual(candidate_lock["candidate"], candidate)
                called.append(entry["check_id"])
                return {"status": "passed", "evidence": {"check": entry["check_id"]}}

            ran = batch.run_candidate(
                current_path,
                selected="failed,missing,stale",
                registry=registry,
                root=run_root,
                executor=executor,
                write_results=True,
            )
            self.assertEqual(called, ["AC-02", "AC-03", "AC-04", "AC-05"])
            self.assertEqual(
                ran["scheduled"], ["AC-02", "AC-03", "AC-04", "AC-05"]
            )
            self.assertEqual(ran["candidate"], candidate)
            self.assertEqual(ran["lock"]["stage"], "C5")
            self.assertTrue(ran["passed"], ran["first_error"])
            self.assertTrue(prior_path.is_file())
            saved = json.loads(prior_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["candidate"], candidate)
            self.assertEqual(saved["lock_digest"], run_lock["lock_digest"])
            self.assertTrue(all(
                record["status"] == "passed"
                for record in saved["checks"].values()
            ))

            second_calls = []

            def second_executor(entry, candidate_lock):
                second_calls.append(entry["check_id"])
                return {"status": "passed"}

            rerun = batch.run_candidate(
                current_path,
                selected="failed,missing,stale",
                registry=registry,
                root=run_root,
                executor=second_executor,
                write_results=False,
            )
            self.assertEqual(second_calls, [])
            self.assertEqual(rerun["scheduled"], [])
            self.assertEqual(len(rerun["reused"]), len(registry["entries"]))
            self.assertTrue(rerun["passed"], rerun["first_error"])

            bad_lock_root = (run_root / "checkpoints" / "C5" / "candidates"
                             / ("c" * 32))
            write_text(bad_lock_root / "artifact.txt", "changed\n")
            bad_manifest = deepcopy(manifest)
            bad_manifest["candidate"] = "c" * 32
            bad_manifest["outputs"]["artifact.txt"] = "0" * 64
            bad_path = bad_lock_root / "manifest.json"
            write_json(bad_path, bad_manifest)
            self.assert_delivery_error(
                lambda: batch.lock_candidate(bad_path, run_root),
                r"output digest mismatch",
            )

        print(
            "[AC-24 results] selected=%s reused=%d blocked=%s physical_pending=%s "
            "recovery_missing=%s recovery_stale=%s locked_run=%s"
            % (
                report["selected"],
                len(report["reused"]),
                report["blocked"],
                report["physical_pending"],
                recovery["missing"],
                recovery["stale"],
                called,
            ),
            flush=True,
        )


CASES = {"AC-01": "A.delivery", "AC-24": "A.results"}


class B(unittest.TestCase):
    maxDiff = None

    def test_selective_scheduling_invalidates_results_and_rejects_mutation(self):
        """Selective batch reruns only failed/missing/stale and rejects tampering."""
        registry = make_registry()
        by_id = {entry["check_id"]: entry for entry in registry["entries"]}
        lock = results_lock(candidate="repair-candidate")
        records = {
            "AC-01": make_record(by_id["AC-01"], lock, "passed"),
            "AC-02": make_record(by_id["AC-02"], lock, "passed"),
            "AC-03": make_record(by_id["AC-03"], lock, "failed"),
            "AC-04": make_record(by_id["AC-04"], lock, "blocked"),
            "AC-05": make_record(by_id["AC-05"], lock, "stale"),
            "B01@1440x900": make_record(
                by_id["B01@1440x900"], lock, "passed"
            ),
            "V01@1440x900": make_record(
                by_id["V01@1440x900"], lock, "passed"
            ),
            "G01": make_record(by_id["G01"], lock, "passed"),
            "AC-25": make_record(by_id["AC-25"], lock, "passed"),
            "AC-26": make_record(by_id["AC-26"], lock, "passed"),
        }
        baseline = batch.results(
            registry,
            registered_document(lock, records),
            lock=lock,
        )
        self.assertEqual(baseline["selected"], ["AC-03", "AC-05"])
        self.assertNotIn("AC-01", baseline["selected"])
        self.assertNotIn("AC-02", baseline["selected"])
        self.assertNotIn("G01", baseline["selected"])

        dependency_recovered = deepcopy(records)
        dependency_recovered["AC-03"] = make_record(
            by_id["AC-03"], lock, "passed"
        )
        recovered = batch.results(
            registry,
            registered_document(lock, dependency_recovered),
            lock=lock,
        )
        self.assertEqual(recovered["statuses"]["AC-04"], "missing")
        self.assertIn("AC-04", recovered["selected"])
        self.assertIn("AC-05", recovered["selected"])
        self.assertNotIn("AC-03", recovered["selected"])
        self.assertEqual(
            recovered["reused"],
            ["AC-01", "AC-02", "AC-03", "B01@1440x900", "V01@1440x900",
             "G01", "AC-25", "AC-26"],
        )

        tampered_digest = deepcopy(records)
        tampered_digest["AC-01"] = make_record(
            by_id["AC-01"], lock, "passed", entry_digest="0" * 64
        )
        invalidated = batch.results(
            registry,
            registered_document(lock, tampered_digest),
            lock=lock,
        )
        self.assertEqual(invalidated["statuses"]["AC-01"], "stale")
        self.assertEqual(invalidated["statuses"]["AC-02"], "stale")
        self.assertIn("AC-01", invalidated["selected"])
        self.assertIn("AC-02", invalidated["selected"])
        self.assertNotIn("B01@1440x900", invalidated["selected"])

        missing_result = deepcopy(records)
        del missing_result["G01"]
        missing_report = batch.results(
            registry,
            registered_document(lock, missing_result),
            lock=lock,
        )
        self.assertIn("G01", missing_report["missing"])
        self.assertIn("G01", missing_report["selected"])
        self.assertIn("AC-25", missing_report["selected"])

        with self.assertRaises(AssertionError) as caught:
            batch.results(
                registry,
                registered_document(lock, {
                    **records,
                    "AC-01": make_record(
                        by_id["AC-01"], lock, "passed", owner="forged-owner"
                    ),
                }),
                lock=lock,
            )
        self.assertEqual(getattr(caught.exception, "code", None),
                         "ERR_ASSERTION")
        self.assertIn("owner mismatch", str(caught.exception))

        with tempfile.TemporaryDirectory(prefix="hbh-batch-repair-") as temp:
            base = Path(temp)
            fixture = build_delivery_fixture(base / "delivery")
            registry_entry = {
                "check_id": "AC-01",
                "req_id": "REQ-01",
                "prd_id": "P-01",
                "ac_id": "AC-01",
                "owner": "owner-AC-01",
                "function": "tests/sample.py:check",
                "inputs": ["input:AC-01"],
                "expected": "expected:AC-01",
                "dependencies": [],
                "viewport": [],
                "kind": "integration",
            }
            single_registry = {
                "schema_version": 1,
                "entries": [registry_entry],
            }
            fixture["result_path"].write_bytes((json.dumps({
                "schema_version": 1,
                "candidate": fixture["candidate"],
                "stage": "C5",
                "version": fixture["version"],
                "lock_digest": fixture["lock"]["lock_digest"],
                "checks": {
                    "AC-01": make_record(
                        registry_entry, fixture["lock"], "failed"
                    ),
                },
                "layers": {
                    str(index): {"passed": False, "checks": []}
                    for index in range(1, 6)
                },
            }, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
            chosen = []

            def executor(entry, candidate_lock):
                chosen.append(entry["check_id"])
                return {"status": "passed", "value": entry["check_id"]}

            first = batch.run_candidate(
                fixture["manifest_path"],
                selected="failed,missing,stale",
                registry=single_registry,
                root=fixture["base"],
                executor=executor,
                write_results=True,
            )
            self.assertEqual(first["scheduled"], ["AC-01"])
            self.assertEqual(chosen, ["AC-01"])
            self.assertTrue(first["passed"], first["first_error"])

            chosen.clear()
            second = batch.run_candidate(
                fixture["manifest_path"],
                selected="failed,missing,stale",
                registry=single_registry,
                root=fixture["base"],
                executor=executor,
                write_results=False,
            )
            self.assertEqual(second["scheduled"], [])
            self.assertEqual(chosen, [])
            self.assertEqual(second["reused"], ["AC-01"])
            self.assertTrue(second["passed"], second["first_error"])

            mutated = build_delivery_fixture(base / "mutated")
            index_path = mutated["candidate_root"] / "indexes" / "retrieval.json"
            payload = json.loads(index_path.read_text(encoding="utf-8"))
            payload["counts"]["events"] = 999
            write_json(index_path, payload)
            refresh_manifest(mutated)
            with self.assertRaises(AssertionError) as caught:
                batch.delivery(mutated["base"])
            self.assertEqual(getattr(caught.exception, "code", None),
                             "ERR_ASSERTION")
            self.assertTrue(
                "version mix" in str(caught.exception).lower()
                or "index" in str(caught.exception).lower(),
                str(caught.exception),
            )


def load_tests(loader, tests, pattern):
    if not __debug__:
        raise RuntimeError("Frozen acceptance assertions require unoptimized Python")
    suite = unittest.TestSuite(
        A(title.split(".")[1]) for title in CASES.values()
    )
    suite.addTests(loader.loadTestsFromTestCase(B))
    return suite


if __name__ == "__main__":
    unittest.main(verbosity=2)
