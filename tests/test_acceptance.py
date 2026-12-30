"""Task 1.9.9: five-layer acceptance verdict and evidence summary tests."""

import sys

sys.dont_write_bytecode = True

from copy import deepcopy
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import batch
from audit import acceptance as acceptance_audit
from audit import delivery as delivery_audit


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
            make_entry("AC-25", ["G01"]),
            make_entry("AC-26", ["G01"]),
            make_entry("AC-01", ["AC-25", "AC-26"]),
            make_entry("B01@1440x900", ["AC-01"], ["1440x900"]),
            make_entry("AC-28", ["AC-01"], ["1440x900", "1100x800"]),
            make_entry("V01@1440x900", ["AC-28"], ["1440x900"]),
            make_entry("AC-29", ["AC-28"], ["1440x900", "1100x800"]),
        ],
    }


def make_lock(candidate="accept-candidate", version="1.0.0"):
    return {
        "candidate": candidate,
        "stage": "C5",
        "version": version,
        "lock_digest": "lock-" + candidate,
        "manifest_digest": "manifest-" + candidate,
        "outputs": {},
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


def make_identities():
    return {
        str(layer): {
            "reviewer": f"independent-reviewer-{layer}",
            "implementer": "core-builder",
            "independent": True,
        }
        for layer in range(1, 6)
    }


def make_registered(lock, registry, records=None):
    by_id = {entry["check_id"]: entry for entry in registry["entries"]}
    if records is None:
        records = {
            check_id: make_record(entry, lock, "passed")
            for check_id, entry in by_id.items()
        }
    records = deepcopy(records)
    layers = {
        str(index): {
            "passed": True,
            "checks": [],
            "failed": [],
            "missing": [],
            "stale": [],
            "blocked": [],
            "physical_pending": [],
        }
        for index in range(1, 6)
    }
    for check_id in records:
        layer = delivery_audit._layer_for(check_id)
        layers[layer]["checks"].append(check_id)
    for summary in layers.values():
        if summary["checks"]:
            summary["passed"] = all(
                records[check_id].get("status") == "passed"
                for check_id in summary["checks"]
            )
    return {
        "schema_version": 1,
        "candidate": lock["candidate"],
        "stage": lock["stage"],
        "version": lock["version"],
        "lock_digest": lock["lock_digest"],
        "checks": records,
        "layers": layers,
        "identities": make_identities(),
        "exclusions": {
            "print": "no_system_print_dialog_invoked",
            "frontend_window": "none_opened_headless_only",
        },
    }


def positive_fixture():
    registry = make_registry()
    lock = make_lock()
    by_id = {entry["check_id"]: entry for entry in registry["entries"]}
    records = {
        "G01": make_record(by_id["G01"], lock),
        "AC-25": make_record(by_id["AC-25"], lock),
        "AC-26": make_record(
            by_id["AC-26"], lock,
            metrics={"micro_f1": 0.95, "tp": 20, "fp": 0, "fn": 0},
        ),
        "AC-01": make_record(by_id["AC-01"], lock),
        "B01@1440x900": make_record(by_id["B01@1440x900"], lock),
        "AC-28": make_record(
            by_id["AC-28"], lock,
            evidence={"metrics": {"browser_assertions": 240}},
        ),
        "V01@1440x900": make_record(by_id["V01@1440x900"], lock),
        "AC-29": make_record(by_id["AC-29"], lock),
    }
    return registry, lock, by_id, records


class A(unittest.TestCase):
    maxDiff = None

    def positive(self):
        """AC-24 positive five-layer evidence passes acceptance and summary."""
        registry, lock, by_id, records = positive_fixture()
        report = acceptance_audit.acceptance(
            registry,
            make_registered(lock, registry, records),
            lock=lock,
        )
        self.assertTrue(report["passed"], report["first_error"])
        self.assertEqual(set(report["layers"]), {"1", "2", "3", "4", "5"})
        for layer in ("1", "2", "3", "4", "5"):
            self.assertTrue(report["layers"][layer]["passed"], layer)
            self.assertEqual(
                report["identities"][layer]["reviewer"],
                f"independent-reviewer-{layer}",
            )
        summary = acceptance_audit.summarize(report)
        self.assertTrue(summary["passed"], summary["first_error"])
        self.assertEqual(summary["status"], "passed")
        self.assertEqual(summary["counts"]["total"], len(records))
        self.assertEqual(summary["counts"]["passed"], len(records))
        self.assertEqual(summary["counts"]["physical_pending"], 0)
        self.assertEqual(summary["physical_pending"], [])
        self.assertEqual(
            summary["exclusions"]["print"],
            "no_system_print_dialog_invoked",
        )
        rows = {row["check_id"]: row for row in summary["metric_rows"]}
        self.assertEqual(rows["AC-26"]["metrics"]["micro_f1"], 0.95)
        self.assertEqual(
            rows["AC-28"]["metrics"]["browser_assertions"], 240
        )
        for layer in ("1", "2", "3", "4", "5"):
            self.assertTrue(summary["layers"][layer]["passed"], layer)
        print(
            "[AC-24 acceptance] checks=%d layers=5 identities=5 "
            "exclusions=%d" % (
                summary["counts"]["total"],
                len(summary["exclusions"]),
            ),
            flush=True,
        )

    def negatives(self):
        """AC-24 redline, missing, stale, skipped, blocked and pending reject."""
        registry, lock, by_id, records = positive_fixture()

        failed_records = deepcopy(records)
        failed_records["G01"] = make_record(by_id["G01"], lock, "failed")
        failed = acceptance_audit.acceptance(
            registry,
            make_registered(lock, registry, failed_records),
            lock=lock,
        )
        self.assertFalse(failed["passed"])
        self.assertEqual(failed["zero_tolerance_failures"], ["G01"])
        self.assertIn("G01", failed["failed"])
        self.assertIn("ZERO_TOLERANCE_FAILED", failed["first_error"])
        failed_summary = acceptance_audit.summarize(failed)
        self.assertFalse(failed_summary["passed"])
        self.assertEqual(failed_summary["failed_checks"], ["G01"])
        self.assertIn("G01", failed_summary["zero_tolerance_failures"])

        missing_records = deepcopy(records)
        del missing_records["V01@1440x900"]
        missing = acceptance_audit.acceptance(
            registry,
            make_registered(lock, registry, missing_records),
            lock=lock,
        )
        self.assertFalse(missing["passed"])
        self.assertEqual(missing["missing"], ["V01@1440x900"])
        missing_summary = acceptance_audit.summarize(missing)
        self.assertFalse(missing_summary["passed"])
        self.assertEqual(
            missing_summary["missing_checks"], ["V01@1440x900"]
        )

        stale_records = deepcopy(records)
        stale_records["AC-26"] = make_record(
            by_id["AC-26"], lock, entry_digest="0" * 64,
        )
        stale = acceptance_audit.acceptance(
            registry,
            make_registered(lock, registry, stale_records),
            lock=lock,
        )
        self.assertFalse(stale["passed"])
        self.assertIn("AC-26", stale["stale"])
        stale_summary = acceptance_audit.summarize(stale)
        self.assertFalse(stale_summary["passed"])
        self.assertIn("AC-26", stale_summary["stale_checks"])
        self.assertNotIn("AC-26", stale_summary["passed_checks"])

        explicit_stale_records = deepcopy(records)
        explicit_stale_records["AC-01"] = make_record(
            by_id["AC-01"], lock, "stale",
        )
        explicit_stale = acceptance_audit.acceptance(
            registry,
            make_registered(lock, registry, explicit_stale_records),
            lock=lock,
        )
        self.assertFalse(explicit_stale["passed"])
        self.assertIn("AC-01", explicit_stale["stale"])

        blocked_records = deepcopy(records)
        blocked_records["AC-01"] = make_record(
            by_id["AC-01"], lock, "failed",
        )
        blocked_records["B01@1440x900"] = make_record(
            by_id["B01@1440x900"], lock, "blocked",
        )
        blocked = acceptance_audit.acceptance(
            registry,
            make_registered(lock, registry, blocked_records),
            lock=lock,
        )
        self.assertFalse(blocked["passed"])
        self.assertIn("B01@1440x900", blocked["blocked"])

        skipped_records = deepcopy(records)
        skipped_records["AC-25"] = make_record(
            by_id["AC-25"], lock, skipped=True,
        )
        skipped = acceptance_audit.acceptance(
            registry,
            make_registered(lock, registry, skipped_records),
            lock=lock,
        )
        self.assertFalse(skipped["passed"])
        self.assertEqual(skipped["skipped"], ["AC-25"])
        self.assertIn("SKIPPED_RESULT", skipped["first_error"])

        pending_records = deepcopy(records)
        pending_records["V01@1440x900"] = make_record(
            by_id["V01@1440x900"], lock, "physical_pending",
        )
        pending = acceptance_audit.acceptance(
            registry,
            make_registered(lock, registry, pending_records),
            lock=lock,
        )
        self.assertFalse(pending["passed"])
        self.assertIn("V01@1440x900", pending["physical_pending"])
        pending_summary = acceptance_audit.summarize(pending)
        self.assertFalse(pending_summary["passed"])
        self.assertFalse(pending_summary["status"] == "passed")
        self.assertIn("V01@1440x900", pending_summary["physical_pending"])
        self.assertIn(
            "V01@1440x900", pending_summary["physical_pending_checks"]
        )
        self.assertNotIn(
            "V01@1440x900", pending_summary["passed_checks"]
        )
        self.assertEqual(
            pending_summary["counts"]["physical_pending"], 1
        )
        self.assertEqual(
            pending_summary["metrics"]["physical_pending"], 1
        )
        self.assertFalse(
            pending_summary["layers"]["5"]["passed"]
        )

        print(
            "[AC-24 negatives] failed=%s missing=%s stale=%s blocked=%s "
            "skipped=%s pending=%s" % (
                failed["failed"],
                missing["missing"],
                stale["stale"],
                blocked["blocked"],
                skipped["skipped"],
                pending["physical_pending"],
            ),
            flush=True,
        )

    def identities(self):
        """AC-24 requires independent identity for every layer."""
        registry, lock, _, records = positive_fixture()

        same_identity = make_registered(lock, registry, records)
        same_identity["identities"]["2"] = {
            "reviewer": "core-builder",
            "implementer": "core-builder",
            "independent": True,
        }
        report = acceptance_audit.acceptance(
            registry, same_identity, lock=lock
        )
        self.assertFalse(report["passed"])
        self.assertIn("IDENTITY_INVALID", report["first_error"])
        self.assertTrue(any(
            issue["code"] == "IDENTITY_INVALID"
            and issue["detail"].startswith("layer 2:")
            for issue in report["issues"]
        ))

        missing_identity = make_registered(lock, registry, records)
        missing_identity["identities"]["4"] = {
            "reviewer": "independent-reviewer-4",
            "implementer": "",
            "independent": True,
        }
        report = acceptance_audit.acceptance(
            registry, missing_identity, lock=lock
        )
        self.assertFalse(report["passed"])
        self.assertTrue(any(
            issue["code"] == "IDENTITY_INVALID"
            and issue["detail"].startswith("layer 4:")
            for issue in report["issues"]
        ))

        not_independent = make_registered(lock, registry, records)
        not_independent["identities"]["5"] = {
            "reviewer": "independent-reviewer-5",
            "implementer": "core-builder",
            "independent": False,
        }
        report = acceptance_audit.acceptance(
            registry, not_independent, lock=lock
        )
        self.assertFalse(report["passed"])
        self.assertTrue(any(
            issue["code"] == "IDENTITY_INVALID"
            and issue["detail"].startswith("layer 5:")
            for issue in report["issues"]
        ))

        no_identities = make_registered(lock, registry, records)
        del no_identities["identities"]
        report = acceptance_audit.acceptance(
            registry, no_identities, lock=lock
        )
        self.assertFalse(report["passed"])
        self.assertEqual(
            sum(1 for issue in report["issues"]
                if issue["code"] == "IDENTITY_INVALID"),
            5,
        )

        per_record = make_registered(lock, registry, records)
        del per_record["identities"]
        for check_id, record in per_record["checks"].items():
            layer = delivery_audit._layer_for(check_id)
            record["reviewer"] = f"record-reviewer-{layer}"
            record["implementer"] = "core-builder"
            record["independent"] = True
        report = acceptance_audit.acceptance(
            registry, per_record, lock=lock
        )
        self.assertTrue(report["passed"], report["first_error"])
        self.assertEqual(
            report["identities"]["1"]["reviewer"],
            "record-reviewer-1",
        )
        print(
            "[AC-24 identity] same=rejected missing=rejected "
            "not_independent=rejected global=none per_record=passed",
            flush=True,
        )

    def mutation(self):
        """Frozen invariant mutation raises AssertionError via validator."""
        registry, lock, by_id, records = positive_fixture()
        mutated = make_registered(lock, registry, records)
        mutated["checks"]["AC-01"]["owner"] = "forged-owner"
        with self.assertRaises(AssertionError) as caught:
            acceptance_audit.acceptance(registry, mutated, lock=lock)
        self.assertEqual(
            getattr(caught.exception, "code", None), "ERR_ASSERTION"
        )
        self.assertIn("owner mismatch", str(caught.exception))

        mutated_layer = make_registered(lock, registry, records)
        mutated_layer["checks"]["G01"] = make_record(
            by_id["G01"], lock, "failed"
        )
        mutated_layer["layers"]["1"]["passed"] = True
        report = acceptance_audit.acceptance(
            registry, mutated_layer, lock=lock
        )
        self.assertFalse(report["passed"])
        self.assertTrue(any(
            issue["code"] == "LAYER_SUMMARY_MISMATCH"
            for issue in report["issues"]
        ))

        summary = acceptance_audit.summarize(report)
        self.assertFalse(summary["passed"])
        self.assertEqual(summary["source_passed"], False)
        print(
            "[AC-24 mutation] owner=ERR_ASSERTION "
            "layer_summary_mismatch=rejected summary_passed=%s"
            % summary["passed"],
            flush=True,
        )


CASES = {
    "AC-24-positive": "A.positive",
    "AC-24-negatives": "A.negatives",
    "AC-24-identities": "A.identities",
    "AC-24-mutation": "A.mutation",
}


class B(unittest.TestCase):
    maxDiff = None

    def test_summary_never_counts_pending_or_exclusion_as_passed(self):
        registry, lock, by_id, records = positive_fixture()
        records["V01@1440x900"] = make_record(
            by_id["V01@1440x900"], lock, "physical_pending",
            physical_pending=["physical_display_colour_and_readability"],
        )
        report = acceptance_audit.acceptance(
            registry,
            make_registered(lock, registry, records),
            lock=lock,
        )
        summary = acceptance_audit.summarize(report)
        self.assertFalse(summary["passed"])
        self.assertIn("V01@1440x900", summary["physical_pending"])
        self.assertIn(
            "physical_display_colour_and_readability",
            summary["physical_pending"],
        )
        self.assertNotIn("V01@1440x900", summary["passed_checks"])
        self.assertEqual(summary["counts"]["passed"], len(records) - 1)
        self.assertEqual(summary["counts"]["physical_pending"], 1)
        self.assertIn(
            "no_system_print_dialog_invoked",
            summary["exclusions"].values(),
        )
        self.assertEqual(
            summary["metrics"]["layers_passed"]["5"], False
        )
        with self.assertRaises(AssertionError) as caught:
            acceptance_audit.assert_acceptance(summary)
        self.assertEqual(
            getattr(caught.exception, "code", None), "ERR_ASSERTION"
        )


def load_tests(loader, tests, pattern):
    if not __debug__:
        raise RuntimeError(
            "Frozen acceptance assertions require unoptimized Python"
        )
    suite = unittest.TestSuite(
        A(title.split(".")[1]) for title in CASES.values()
    )
    suite.addTests(loader.loadTestsFromTestCase(B))
    return suite


if __name__ == "__main__":
    unittest.main(verbosity=2)
