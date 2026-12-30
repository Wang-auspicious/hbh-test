"""Task 1.10.1: single registered batch and AC-24 delivery verdict tests."""

import sys

sys.dont_write_bytecode = True

from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import batch
from audit import delivery as delivery_audit
import run_acceptance as runner


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    )
    path.write_bytes((text + "\n").encode("utf-8"))


def write_text(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(value.encode("utf-8"))


def make_entry(check_id, dependencies=(), viewport=()):
    return {
        "check_id": check_id,
        "req_id": "REQ-24",
        "prd_id": "P-24",
        "ac_id": "AC-24",
        "owner": f"owner-{check_id}",
        "function": f"tests/sample.py:{check_id}",
        "inputs": [f"input:{check_id}"],
        "expected": f"expected:{check_id}",
        "dependencies": list(dependencies),
        "viewport": list(viewport),
        "kind": "ui" if viewport else "integration",
    }


def make_registry():
    return {
        "schema_version": 1,
        "entries": [
            make_entry("G01"),
            make_entry("AC-26"),
            make_entry("AC-01"),
            make_entry("B01@1440x900", ["AC-01"], ["1440x900"]),
            make_entry("V01@1440x900", ["B01@1440x900"], ["1440x900"]),
        ],
    }


def make_identities():
    return {
        str(layer): {
            "reviewer": f"independent-reviewer-{layer}",
            "implementer": "core-builder",
            "independent": True,
        }
        for layer in range(1, 6)
    }


def make_record(entry, lock, status="passed", **extra):
    record = {
        "check_id": entry["check_id"],
        "status": status,
        "candidate": lock["candidate"],
        "version": lock["version"],
        "owner": entry["owner"],
        "function": entry["function"],
        "entry_digest": delivery_audit.entry_digest(entry),
    }
    if "@" in entry["check_id"]:
        record["viewport"] = entry["check_id"].rsplit("@", 1)[1]
    if status == "passed":
        record["passed"] = True
        record["issues"] = []
    else:
        record["passed"] = False
        record["issues"] = [{
            "code": status.upper(),
            "detail": entry["check_id"],
        }]
    record.update(extra)
    return record


def make_registered(lock, registry, records=None, identities=None):
    by_id = {entry["check_id"]: entry for entry in registry["entries"]}
    if records is None:
        records = {
            check_id: make_record(entry, lock, "passed")
            for check_id, entry in by_id.items()
        }
    records = deepcopy(records)
    layers = {
        str(index): {
            "passed": False,
            "checks": [],
        }
        for index in range(1, 6)
    }
    for check_id, record in records.items():
        layer = delivery_audit._layer_for(check_id)
        layers[layer]["checks"].append(check_id)
    for layer in layers:
        checks = layers[layer]["checks"]
        layers[layer]["passed"] = bool(checks) and all(
            records[check_id].get("status") == "passed"
            for check_id in checks
        )
    return {
        "schema_version": 1,
        "candidate": lock["candidate"],
        "stage": lock["stage"],
        "version": lock["version"],
        "lock_digest": lock["lock_digest"],
        "checks": records,
        "layers": layers,
        "identities": deepcopy(
            identities if identities is not None else make_identities()
        ),
        "exclusions": {
            "print": "no_system_print_dialog_invoked",
            "frontend_window": "none_opened_headless_only",
        },
    }


def build_fixture(base):
    root = Path(base)
    root.mkdir(parents=True, exist_ok=True)
    write_text(root / "artifact.txt", "locked-candidate\n")
    manifest = {
        "candidate": "a" * 32,
        "stage": "C5",
        "version": "1.0.0",
        "outputs": {
            "artifact.txt": delivery_audit.sha256_file(
                root / "artifact.txt"
            ),
        },
        "provenance": {"document_id": "d" * 64},
        "issues": [],
    }
    write_json(root / "manifest.json", manifest)
    registry = make_registry()
    write_json(root / "registry.json", registry)
    lock = batch.lock_candidate(root / "manifest.json", root)
    return {
        "root": root,
        "manifest": manifest,
        "registry": registry,
        "lock": lock,
        "result_path": (
            root / "tests" / "results" / lock["candidate"] / "registered.json"
        ),
    }


class FakeProcess:
    pid = 4321


class AcceptanceVerdictTests(unittest.TestCase):
    maxDiff = None

    def assert_validation_error(self, callback, pattern):
        with self.assertRaises(AssertionError) as caught:
            callback()
        error = caught.exception
        self.assertEqual(getattr(error, "code", None), "ERR_ASSERTION")
        self.assertRegex(str(error), pattern)
        return error

    def test_ac24_five_layers_and_independent_identities_deliver(self):
        with tempfile.TemporaryDirectory(prefix="hbh-run-accept-") as temp:
            fixture = build_fixture(Path(temp))
            lock = fixture["lock"]
            registered = make_registered(lock, fixture["registry"])
            write_json(fixture["result_path"], registered)
            verdict = runner.acceptance(
                registry=fixture["root"] / "registry.json",
                registered=fixture["result_path"],
                root=fixture["root"],
                lock=lock,
            )
            self.assertTrue(verdict["passed"], verdict["first_error"])
            self.assertTrue(verdict["deliverable"])
            self.assertEqual(verdict["status"], "delivered")
            self.assertTrue(verdict["five_layers_passed"])
            self.assertEqual(verdict["failed"], [])
            self.assertEqual(verdict["missing"], [])
            self.assertEqual(verdict["stale"], [])
            self.assertEqual(verdict["skipped"], [])
            self.assertEqual(verdict["physical_pending"], [])
            self.assertEqual(verdict["counts"]["total"], 5)
            self.assertEqual(verdict["counts"]["passed"], 5)
            for layer in runner.LAYERS:
                self.assertTrue(verdict["layers"][layer]["passed"], layer)
                identity = verdict["identities"][layer]
                self.assertTrue(identity["independent"])
                self.assertNotEqual(
                    identity["reviewer"].casefold(),
                    identity["implementer"].casefold(),
                )
            self.assertIs(runner.assert_deliverable(verdict), verdict)
            print(
                "[AC-24 delivery] checks=5 layers=5 independent_identities=5 "
                "status=delivered",
                flush=True,
            )

    def test_ac24_failed_missing_stale_skipped_blocked_pending_reject(self):
        with tempfile.TemporaryDirectory(prefix="hbh-run-reject-") as temp:
            fixture = build_fixture(Path(temp))
            lock = fixture["lock"]
            registry = fixture["registry"]
            by_id = {
                entry["check_id"]: entry
                for entry in registry["entries"]
            }
            base_records = {
                check_id: make_record(entry, lock, "passed")
                for check_id, entry in by_id.items()
            }

            cases = {}
            failed_records = deepcopy(base_records)
            failed_records["G01"] = make_record(
                by_id["G01"], lock, "failed"
            )
            cases["failed"] = (failed_records, "failed", "G01")
            cases["failed"][0]["G01"]["issues"] = [{
                "code": "ZERO_TOLERANCE",
                "detail": "G01 broken",
            }]

            missing_records = deepcopy(base_records)
            del missing_records["AC-26"]
            cases["missing"] = (missing_records, "missing", "AC-26")

            stale_records = deepcopy(base_records)
            stale_records["AC-01"] = make_record(
                by_id["AC-01"], lock, "passed", entry_digest="0" * 64
            )
            cases["stale"] = (stale_records, "stale", "AC-01")

            skipped_records = deepcopy(base_records)
            skipped_records["V01@1440x900"] = make_record(
                by_id["V01@1440x900"], lock, "passed", skipped=True
            )
            cases["skipped"] = (skipped_records, "skipped", "V01@1440x900")

            blocked_records = deepcopy(base_records)
            blocked_records["AC-01"] = make_record(
                by_id["AC-01"], lock, "failed"
            )
            blocked_records["B01@1440x900"] = make_record(
                by_id["B01@1440x900"], lock, "blocked"
            )
            cases["blocked"] = (blocked_records, "blocked", "B01@1440x900")

            pending_records = deepcopy(base_records)
            pending_records["V01@1440x900"] = make_record(
                by_id["V01@1440x900"], lock, "physical_pending"
            )
            cases["physical_pending"] = (
                pending_records,
                "physical_pending",
                "V01@1440x900",
            )

            for name, (records, field, check_id) in cases.items():
                with self.subTest(name=name):
                    document = make_registered(lock, registry, records)
                    write_json(fixture["result_path"], document)
                    verdict = runner.acceptance(
                        registry=fixture["root"] / "registry.json",
                        registered=fixture["result_path"],
                        root=fixture["root"],
                        lock=lock,
                    )
                    self.assertFalse(verdict["passed"], name)
                    self.assertFalse(verdict["deliverable"], name)
                    self.assertEqual(verdict["status"], "rejected", name)
                    self.assertIn(check_id, verdict[field], name)
                    self.assertIn(check_id, verdict["summary"][field + "_checks"] if field != "physical_pending" else verdict["physical_pending"])
                    with self.assertRaises(AssertionError) as caught:
                        runner.assert_deliverable(verdict)
                    self.assertEqual(
                        getattr(caught.exception, "code", None),
                        "ERR_ASSERTION",
                    )
            print(
                "[AC-24 verdict negatives] failed,missing,stale,skipped,"
                "blocked,physical_pending all rejected",
                flush=True,
            )

    def test_ac24_self_signed_or_missing_identity_rejects(self):
        with tempfile.TemporaryDirectory(prefix="hbh-run-ident-") as temp:
            fixture = build_fixture(Path(temp))
            lock = fixture["lock"]
            registry = fixture["registry"]

            cases = {
                "same_reviewer_and_implementer": {
                    "2": {
                        "reviewer": "core-builder",
                        "implementer": "core-builder",
                        "independent": True,
                    },
                },
                "missing_reviewer": {
                    "4": {
                        "reviewer": "",
                        "implementer": "core-builder",
                        "independent": True,
                    },
                },
                "not_independent": {
                    "5": {
                        "reviewer": "independent-reviewer-5",
                        "implementer": "core-builder",
                        "independent": False,
                    },
                },
            }
            for name, replacement in cases.items():
                with self.subTest(name=name):
                    identities = make_identities()
                    identities.update(replacement)
                    document = make_registered(
                        lock, registry, identities=identities
                    )
                    write_json(fixture["result_path"], document)
                    verdict = runner.acceptance(
                        registry=fixture["root"] / "registry.json",
                        registered=fixture["result_path"],
                        root=fixture["root"],
                        lock=lock,
                    )
                    self.assertFalse(verdict["passed"], name)
                    self.assertIn("IDENTITY_INVALID", verdict["first_error"])
                    self.assertEqual(verdict["status"], "rejected")

            no_identity = make_registered(lock, registry)
            del no_identity["identities"]
            write_json(fixture["result_path"], no_identity)
            verdict = runner.acceptance(
                registry=fixture["root"] / "registry.json",
                registered=fixture["result_path"],
                root=fixture["root"],
                lock=lock,
            )
            self.assertFalse(verdict["passed"])
            self.assertEqual(
                sum(
                    1 for issue in verdict["issues"]
                    if issue["code"] == "IDENTITY_INVALID"
                    and "missing reviewer identity" in issue["detail"]
                ),
                5,
            )
            print(
                "[AC-24 identity negatives] self_sign,missing,not_independent,"
                "no_identities rejected",
                flush=True,
            )

    def test_validator_rejects_mutated_registered_output(self):
        with tempfile.TemporaryDirectory(prefix="hbh-run-mutate-") as temp:
            fixture = build_fixture(Path(temp))
            lock = fixture["lock"]
            mutated = make_registered(lock, fixture["registry"])
            mutated["checks"]["AC-01"]["owner"] = "forged-owner"
            write_json(fixture["result_path"], mutated)
            with self.assertRaises(AssertionError) as caught:
                runner.acceptance(
                    registry=fixture["root"] / "registry.json",
                    registered=fixture["result_path"],
                    root=fixture["root"],
                    lock=lock,
                )
            self.assertEqual(
                getattr(caught.exception, "code", None), "ERR_ASSERTION"
            )
            self.assertRegex(str(caught.exception), "owner mismatch")
            print(
                "[AC-24 mutation] forged owner rejected with ERR_ASSERTION",
                flush=True,
            )


class BatchEntryTests(unittest.TestCase):
    maxDiff = None

    def assert_validation_error(self, callback, pattern):
        with self.assertRaises(AssertionError) as caught:
            callback()
        error = caught.exception
        self.assertEqual(getattr(error, "code", None), "ERR_ASSERTION")
        self.assertRegex(str(error), pattern)
        return error

    def test_argument_validation_rejects_unsafe_and_invalid_inputs(self):
        with tempfile.TemporaryDirectory(prefix="hbh-run-args-") as temp:
            fixture = build_fixture(Path(temp))
            root = fixture["root"]
            self.assert_validation_error(
                lambda: runner.validate_arguments(
                    "../manifest.json", "registry.json", "failed", root=root
                ),
                r"project-relative path",
            )
            self.assert_validation_error(
                lambda: runner.validate_arguments(
                    str(root / "manifest.json"),
                    "registry.json",
                    "failed",
                    root=root,
                ),
                r"project-relative path",
            )
            self.assert_validation_error(
                lambda: runner.validate_arguments(
                    "sub\\manifest.json", "registry.json", "failed", root=root
                ),
                r"project-relative path",
            )
            self.assert_validation_error(
                lambda: runner.validate_arguments(
                    "manifest.json", "registry.json", "passed", root=root
                ),
                r"selected statuses must be subset",
            )
            self.assert_validation_error(
                lambda: runner.validate_arguments(
                    "manifest.json", "registry.json", "", root=root
                ),
                r"selected statuses must be subset",
            )
            self.assert_validation_error(
                lambda: runner.validate_arguments(
                    "missing.json", "registry.json", "failed", root=root
                ),
                r"missing candidate manifest",
            )
            normalized = runner.validate_arguments(
                "manifest.json",
                "registry.json",
                "failed, missing, stale",
                root=root,
            )
            self.assertEqual(normalized["candidate"], "manifest.json")
            self.assertEqual(normalized["registry"], "registry.json")
            self.assertEqual(normalized["select"], "failed,missing,stale")
            self.assertFalse(normalized["background"])
            print(
                "[AC-24 args] traversal,absolute,backslash,invalid selection "
                "and missing manifest rejected",
                flush=True,
            )

    def test_background_schedules_exactly_one_single_batch(self):
        with tempfile.TemporaryDirectory(prefix="hbh-run-bg-") as temp:
            fixture = build_fixture(Path(temp))
            root = fixture["root"]
            calls = []

            def fake_popen(command, **kwargs):
                calls.append((command, kwargs))
                return FakeProcess()

            result = runner.run_acceptance(
                "manifest.json",
                "registry.json",
                "failed,missing,stale",
                background=True,
                root=root,
                spawn=fake_popen,
            )
            self.assertTrue(result["background"])
            self.assertEqual(result["pid"], 4321)
            self.assertEqual(result["candidate"], "manifest.json")
            self.assertEqual(result["registry"], "registry.json")
            self.assertEqual(result["select"], "failed,missing,stale")
            self.assertEqual(result["batch"], "run_acceptance")
            self.assertEqual(len(calls), 1)
            command, kwargs = calls[0]
            self.assertEqual(
                command,
                [
                    sys.executable,
                    "tests/run_acceptance.py",
                    "--candidate", "manifest.json",
                    "--registry", "registry.json",
                    "--select", "failed,missing,stale",
                ],
            )
            self.assertNotIn("--background", command)
            self.assertEqual(command.count("--candidate"), 1)
            self.assertEqual(command.count("--registry"), 1)
            self.assertEqual(command.count("--select"), 1)
            self.assertEqual(kwargs["cwd"], str(root.resolve()))
            self.assertIs(kwargs["stdin"], runner.subprocess.DEVNULL)
            self.assertIs(kwargs["stdout"], runner.subprocess.DEVNULL)
            self.assertIs(kwargs["stderr"], runner.subprocess.DEVNULL)

            with mock.patch.object(
                runner.subprocess, "Popen", side_effect=fake_popen
            ):
                stdout = io.StringIO()
                stderr = io.StringIO()
                with mock.patch("sys.stdout", stdout):
                    with mock.patch("sys.stderr", stderr):
                        code = runner.main([
                            "--candidate", "manifest.json",
                            "--registry", "registry.json",
                            "--select", "failed,missing,stale",
                            "--background",
                        ])
            self.assertEqual(code, 2)
            self.assertIn("missing candidate manifest", stderr.getvalue())

            with mock.patch.object(
                runner.subprocess, "Popen", side_effect=lambda c, **k: FakeProcess()
            ):
                stdout = io.StringIO()
                with mock.patch("sys.stdout", stdout):
                    code = runner.main([
                        "--candidate", "checkpoints/C5/current/manifest.json",
                        "--registry", "tests/registry.json",
                        "--select", "failed,missing,stale",
                        "--background",
                    ])
            self.assertEqual(code, 0)
            payload = json.loads(stdout.getvalue())
            self.assertTrue(payload["background"])
            self.assertEqual(payload["pid"], 4321)
            print(
                "[AC-24 background] one detached batch command with no "
                "recursive --background flag",
                flush=True,
            )

    def test_foreground_runs_single_batch_once_then_requires_qasignature(self):
        with tempfile.TemporaryDirectory(prefix="hbh-run-fg-") as temp:
            fixture = build_fixture(Path(temp))
            root = fixture["root"]
            called = []

            def executor(entry, candidate_lock):
                self.assertEqual(
                    candidate_lock["candidate"], fixture["lock"]["candidate"]
                )
                called.append(entry["check_id"])
                return {
                    "status": "passed",
                    "evidence": {"check_id": entry["check_id"]},
                }

            verdict = runner.run_acceptance(
                "manifest.json",
                "registry.json",
                "failed,missing,stale",
                root=root,
                executor=executor,
            )
            expected = [
                entry["check_id"] for entry in fixture["registry"]["entries"]
            ]
            self.assertEqual(called, expected)
            self.assertEqual(verdict["batch"]["scheduled"], expected)
            self.assertEqual(
                [row["check_id"] for row in verdict["batch"]["executed"]],
                expected,
            )
            self.assertEqual(verdict["batch"]["reused"], [])
            self.assertTrue(verdict["batch_passed"])
            self.assertFalse(verdict["passed"])
            self.assertFalse(verdict["deliverable"])
            self.assertIn("IDENTITY_INVALID", verdict["first_error"])
            self.assertTrue(fixture["result_path"].is_file())

            saved = json.loads(
                fixture["result_path"].read_text(encoding="utf-8")
            )
            self.assertTrue(all(
                record["status"] == "passed"
                for record in saved["checks"].values()
            ))
            saved["identities"] = make_identities()
            write_json(fixture["result_path"], saved)
            signed = runner.acceptance(
                registry=root / "registry.json",
                registered=fixture["result_path"],
                root=root,
                lock=runner.batch.lock_candidate(root / "manifest.json", root),
            )
            self.assertTrue(signed["passed"], signed["first_error"])
            self.assertTrue(signed["deliverable"])
            self.assertEqual(signed["status"], "delivered")
            print(
                "[AC-24 foreground] one batch executed=%d; unsigned rejected; "
                "independent QA signature delivered" % len(called),
                flush=True,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
