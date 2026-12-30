"""Task 1.9.6 acceptance: one registered headless-browser suite run_views."""

import sys

sys.dont_write_bytecode = True

import copy
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

import browser_suite as suite


class BrowserSuiteAcceptanceTests(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory(prefix="hbh-browser-suite-test-")
        cls.screenshot_dir = Path(cls.temp_dir.name) / "frames"
        cls.candidate = "browser-suite-candidate-1"
        cls.report = suite.run_views(
            candidate=cls.candidate,
            screenshot_dir=cls.screenshot_dir,
        )
        cls.records = cls.report["visual_records"]
        cls.by_key = {
            (record["viewport"], record["view_id"]): record
            for record in cls.records
        }

    @classmethod
    def tearDownClass(cls):
        cls.temp_dir.cleanup()

    def assert_suite_error(self, callback, pattern):
        with self.assertRaises(AssertionError) as caught:
            callback()
        error = caught.exception
        self.assertEqual(getattr(error, "code", None), "ERR_ASSERTION")
        self.assertRegex(str(error), pattern)
        return error

    def test_ac28_b01_b09_and_both_viewport_order_confirmed(self):
        report = self.report
        self.assertTrue(report["passed"], report["first_error"])
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["issues"], [])
        self.assertIsNone(report["first_error"])
        self.assertEqual(report["viewport_order"], ["1440x900", "1100x800"])
        self.assertEqual(
            list(report["viewports"].keys()),
            ["1440x900", "1100x800"],
        )
        self.assertTrue(report["browser"].get("version"))
        self.assertIn(
            report["browser"].get("engine"),
            ("msedge-headless", "chromium-headless"),
        )
        for viewport in ("1440x900", "1100x800"):
            view = report["viewports"][viewport]
            self.assertEqual(view["width"], 1440 if viewport == "1440x900" else 1100)
            self.assertEqual(view["height"], 900 if viewport == "1440x900" else 800)
            for check_id in suite.CHECK_IDS:
                self.assertIn(check_id, view["checks"])
                entry = view["checks"][check_id]
                self.assertTrue(entry["passed"], "%s/%s: %s" % (
                    viewport, check_id, entry["first_error"]
                ))
                self.assertEqual(entry["issues"], [])
                self.assertIsNotNone(entry["evidence"])
        self.assertTrue(report["screens_ac15"]["validated"])
        self.assertEqual(len(report["screens_ac15"]["records"]), 10)
        print(
            "[AC-28] B01..B09 passed at 1440x900 then 1100x800; "
            "AC-15 screens=10; browser=%s %s"
            % (
                report["browser"].get("engine"),
                report["browser"].get("version"),
            )
        )

    def test_ac14_b02_real_bracket_five_times_and_three_edit_negatives(self):
        for viewport in ("1440x900", "1100x800"):
            evidence = self.report["viewports"][viewport]["checks"]["B02"]["evidence"]
            self.assertEqual(evidence["actual_key"], "]")
            sequence = evidence["bracket_sequence"]
            self.assertEqual([row["hash"] for row in sequence], [
                "#map", "#atlas", "#river", "#brush", "#prologue",
            ])
            self.assertEqual([row["screen"] for row in sequence], [
                "map", "atlas", "river", "brush", "prologue",
            ])
            self.assertEqual([row["active"] for row in sequence], [
                ["map"], ["atlas"], ["river"], ["brush"], ["prologue"],
            ])
            self.assertEqual([row["activeButtons"] for row in sequence], [
                ["map"], ["atlas"], ["river"], ["brush"], ["prologue"],
            ])
            self.assertEqual([row["key"] for row in sequence], ["]"] * 5)
            edits = evidence["edit_negatives"]
            self.assertEqual([row["kind"] for row in edits], [
                "input", "contenteditable", "ime_composing",
            ])
            for row in edits:
                self.assertEqual(row["hash"], "#prologue")
                self.assertEqual(row["screen"], "prologue")
                self.assertEqual(row["active"], ["prologue"])
                self.assertEqual(row["activeButtons"], ["prologue"])
            self.assertEqual(edits[0]["typedSuffix"], "]")
            self.assertEqual(edits[1]["typedSuffix"], "]")
            self.assertEqual(evidence["physical_alt_tab"], "pending_unverified")
            self.assertEqual(
                evidence["system_intercept"], "unverified_synthetic_only"
            )
            self.assertEqual(
                evidence["alt_tab_delivery"], "synthetic_keyboard_event"
            )
        self.assertEqual(
            self.report["reused_reports"]["W.navigation"]["evidence"]["actual_key"],
            "]",
        )
        print(
            "[AC-14/B02] five real ']' presses cycle map,atlas,river,brush,prologue; "
            "input/contenteditable/IME negatives stay on #prologue; "
            "synthetic Alt+Tab recorded while physical interception stays pending"
        )

    def test_ac29_twenty_visual_combinations_and_independent_rounds(self):
        self.assertTrue(self.report["visual_coverage"])
        self.assertEqual(len(self.records), 20)
        expected_keys = {
            (viewport, view_id)
            for viewport in ("1440x900", "1100x800")
            for view_id in suite.VISUAL_IDS
        }
        self.assertEqual(set(self.by_key), expected_keys)
        self.assertTrue(suite.assert_visual_coverage(
            self.records, candidate=self.candidate
        ))
        ordered = [
            (record["viewport"], record["view_id"])
            for record in self.records
        ]
        self.assertEqual(ordered, [
            (viewport, view_id)
            for viewport in ("1440x900", "1100x800")
            for view_id in suite.VISUAL_IDS
        ])
        for key, record in self.by_key.items():
            self.assertTrue(record["passed"], "%s: %s" % (key, record["error"]))
            self.assertEqual(record["status"], "passed")
            self.assertTrue(record["validated"])
            self.assertTrue(suite.assert_rendered(
                record["rendered"],
                view_id=record["view_id"],
                viewport=record["viewport"],
                candidate=self.candidate,
            ))
            screenshot = Path(record["screenshot"])
            self.assertTrue(screenshot.is_file(), "missing screenshot %s" % screenshot)
            self.assertEqual(screenshot.stat().st_size, record["frame_bytes"])
            snapshot = record["rendered"]
            self.assertEqual(snapshot["geometry"]["overlaps"], [])
            self.assertEqual(snapshot["geometry"]["clips"], [])
            self.assertEqual(snapshot["geometry"]["out_of_bounds"], [])
            self.assertEqual(snapshot["text"]["garbled"], [])
            self.assertEqual(snapshot["images"]["broken"], [])
            self.assertEqual(snapshot["page_errors"], [])
        print(
            "[AC-29] 20/20 frozen viewport/view combinations validated per key "
            "in order: 1440x900 and 1100x800 x V01..V10"
        )

    def test_ac29_missing_key_fails_and_mutated_invariants_rejected(self):
        missing = [
            copy.deepcopy(record)
            for record in self.records
            if not (record["viewport"] == "1100x800" and record["view_id"] == "V08")
        ]
        self.assertEqual(len(missing), 19)
        error = self.assert_suite_error(
            lambda: suite.assert_visual_coverage(
                missing, candidate=self.candidate
            ),
            r"missing visual keys.*1100x800/V08",
        )
        self.assertEqual(getattr(error, "code", None), "ERR_ASSERTION")

        duplicate = copy.deepcopy(self.records) + [
            copy.deepcopy(self.by_key[("1440x900", "V01")])
        ]
        self.assert_suite_error(
            lambda: suite.assert_visual_coverage(
                duplicate, candidate=self.candidate
            ),
            r"duplicate visual key 1440x900/V01",
        )

        base_map = copy.deepcopy(self.by_key[("1440x900", "V02")]["rendered"])
        mutation = copy.deepcopy(base_map)
        mutation["geometry"]["overlaps"].append({
            "kind": "injected",
            "a": "card-a",
            "b": "card-b",
            "width": 12,
            "height": 12,
            "area": 144,
        })
        self.assert_suite_error(
            lambda: suite.assert_rendered(mutation),
            r"overlap detected",
        )

        mutation = copy.deepcopy(base_map)
        mutation["state_facts"]["cities"] = 28
        self.assert_suite_error(
            lambda: suite.assert_rendered(mutation),
            r"29|city",
        )

        base_atlas = copy.deepcopy(self.by_key[("1440x900", "V04")]["rendered"])
        mutation = copy.deepcopy(base_atlas)
        mutation["state_facts"]["plaques"] = 17
        self.assert_suite_error(
            lambda: suite.assert_rendered(mutation),
            r"18 plaques",
        )

        base_prologue = copy.deepcopy(self.by_key[("1440x900", "V01")]["rendered"])
        mutation = copy.deepcopy(base_prologue)
        mutation["forbidden"]["kpi_cards"] = ["div.kpi-card"]
        self.assert_suite_error(
            lambda: suite.assert_rendered(mutation),
            r"KPI dashboard",
        )
        print(
            "[AC-29 negative] missing 1100x800/V08, duplicate key, overlap, "
            "city/plaque count and forbidden KPI mutations rejected with ERR_ASSERTION"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
