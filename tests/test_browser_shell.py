"""Task 1.9.1: AC-12/13/14/16 browser shell, tokens, navigation and prologue."""

from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import browser_shell as W


class BrowserShellTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.browser = W.ShellBrowser()
        cls.browser.start()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()

    def assert_report(self, report):
        self.assertTrue(report["passed"], report["first_error"])
        self.assertIsNone(report["first_error"])
        self.assertEqual(report["issues"], [])

    def test_ac12_shell_five_layers_shared_nav_and_health(self):
        report = W.shell(self.browser)
        print(json.dumps({
            "check": report["check_id"],
            "ac": report["ac"],
            "passed": report["passed"],
            "screens": report["evidence"].get("screens_visited"),
            "popups": report["evidence"].get("atlas_popups"),
            "console_errors": len(report["evidence"].get("console_errors", [])),
            "page_errors": len(report["evidence"].get("page_errors", [])),
            "http_errors": len(report["evidence"].get("http_errors", [])),
            "broken_images": len(report["evidence"].get("broken_images", [])),
            "external_requests": len(report["evidence"].get("external_requests", [])),
        }, ensure_ascii=False), flush=True)
        self.assert_report(report)
        self.assertEqual(report["evidence"]["screens_visited"],
                         ["prologue", "map", "atlas", "river", "brush"])
        self.assertEqual(report["evidence"]["console_errors"], [])
        self.assertEqual(report["evidence"]["page_errors"], [])
        self.assertEqual(report["evidence"]["http_errors"], [])
        self.assertEqual(report["evidence"]["broken_images"], [])
        self.assertEqual(report["evidence"]["external_requests"], [])

    def test_ac13_tokens_paper_ink_and_negative_validator(self):
        report = W.tokens(self.browser)
        observed = report["evidence"]["observed"]
        print(json.dumps({
            "check": report["check_id"],
            "ac": report["ac"],
            "passed": report["passed"],
            "paper": observed["css_vars"]["--paper"],
            "ink": observed["css_vars"]["--ink"],
            "circles": observed["css_vars"]["--circles"],
            "canvas": observed["native_canvas_count"],
            "svg": observed["native_svg_count"],
        }, ensure_ascii=False), flush=True)
        self.assert_report(report)
        self.assertEqual(observed["css_vars"]["--paper"], "#E9DFC9")
        self.assertEqual(observed["css_vars"]["--ink"], "#15120E")
        self.assertEqual(observed["circle_fills"], list(W.EXPECTED_CIRCLE_FILLS))
        self.assertTrue(W.validate_tokens_contract(observed))

        mutated_paper = deepcopy(observed)
        mutated_paper["css_vars"]["--paper"] = "#FFFFFF"
        with self.assertRaisesRegex(AssertionError, "PAPER_TOKEN_MISMATCH"):
            W.validate_tokens_contract(mutated_paper)

        mutated_circles = deepcopy(observed)
        mutated_circles["circle_fills"] = list(reversed(observed["circle_fills"]))
        with self.assertRaisesRegex(AssertionError, "CIRCLE_FILL_MISMATCH"):
            W.validate_tokens_contract(mutated_circles)

        mutated_texture = deepcopy(observed)
        mutated_texture["turbulence"]["baseFrequency"] = "0.50"
        with self.assertRaisesRegex(AssertionError, "TURBULENCE_FREQUENCY_MISMATCH"):
            W.validate_tokens_contract(mutated_texture)

    def test_ac14_navigation_hash_b02_keys_and_lifecycle(self):
        report = W.navigation(self.browser)
        seq = report["evidence"].get("bracket_sequence", [])
        edit = report["evidence"].get("edit_negatives", [])
        print(json.dumps({
            "check": report["check_id"],
            "ac": report["ac"],
            "passed": report["passed"],
            "bracket_hashes": [row["hash"] for row in seq],
            "bracket_active": [row["activeButtons"] for row in seq],
            "edit_negatives": [row["kind"] + ":" + row["hash"] for row in edit],
            "alt_tab": report["evidence"].get("alt_tab_cycle", {}).get("hash"),
            "physical_alt_tab": report["evidence"].get("physical_alt_tab"),
            "system_intercept": report["evidence"].get("system_intercept"),
            "actual_key": report["evidence"].get("actual_key"),
            "hover_autohide": report["evidence"].get("hover_autohide"),
            "resize": report["evidence"].get("resize"),
        }, ensure_ascii=False), flush=True)
        self.assert_report(report)
        self.assertEqual([row["hash"] for row in seq],
                         ["#map", "#atlas", "#river", "#brush", "#prologue"])
        self.assertEqual([row["activeButtons"] for row in seq],
                         [["map"], ["atlas"], ["river"], ["brush"], ["prologue"]])
        self.assertEqual(report["evidence"]["actual_key"], "]")
        self.assertEqual(report["evidence"]["physical_alt_tab"], "pending_unverified")
        self.assertEqual(report["evidence"]["system_intercept"],
                         "unverified_synthetic_only")
        self.assertEqual([row["kind"] for row in edit], [
            "input", "contenteditable", "ime_composing"
        ])
        for row in edit:
            self.assertEqual(row["hash"], "#prologue")
            self.assertEqual(row["screen"], "prologue")
            self.assertEqual(row["active"], ["prologue"])
        self.assertEqual(report["evidence"]["alt_tab_cycle"]["hash"], "#map")
        self.assertTrue(report["evidence"]["hover_autohide"]["hover_kept"])
        self.assertTrue(report["evidence"]["hover_autohide"]["open_after_900ms"])
        self.assertFalse(report["evidence"]["hover_autohide"]["closed_after_2500ms"])
        self.assertEqual(report["evidence"]["map_lifecycle"]["leave"]["frameActive"], False)
        self.assertGreater(report["evidence"]["resize"]["after"]["generation"],
                           report["evidence"]["resize"]["before"]["generation"])

    def test_ac16_prologue_four_widths_and_both_entries(self):
        report = W.prologue(self.browser)
        widths = report["evidence"].get("widths", {})
        summary = {}
        for key in ("1440x900", "1100x800", "901x800", "900x800"):
            obs = widths.get(key, {})
            summary[key] = {
                "zoom": obs.get("cols", {}).get("zoom"),
                "left": obs.get("left"),
                "right": obs.get("right"),
                "click": (obs.get("entry") or {}).get("click", {}).get("hash"),
                "enter": (obs.get("entry") or {}).get("enter", {}).get("hash"),
            }
        print(json.dumps({
            "check": report["check_id"],
            "ac": report["ac"],
            "passed": report["passed"],
            "widths": summary,
        }, ensure_ascii=False), flush=True)
        self.assert_report(report)
        for key, expected_zoom in (
            ("1440x900", 1.0),
            ("1100x800", 1100 / 1118),
            ("901x800", 901 / 1118),
            ("900x800", 1.0),
        ):
            obs = widths[key]
            self.assertAlmostEqual(obs["cols"]["zoom"], expected_zoom, delta=0.002)
        self.assertEqual(widths["1440x900"]["cols"]["flexDirection"], "row")
        self.assertEqual(widths["1100x800"]["cols"]["flexDirection"], "row")
        self.assertEqual(widths["901x800"]["cols"]["flexDirection"], "row")
        self.assertEqual(widths["900x800"]["cols"]["flexDirection"], "column")
        for key in ("1440x900", "1100x800", "901x800", "900x800"):
            self.assertEqual(widths[key]["entry"]["click"]["hash"], "#map")
            self.assertEqual(widths[key]["entry"]["enter"]["hash"], "#map")
            self.assertEqual(widths[key]["entry"]["click"]["active"], ["map"])
            self.assertEqual(widths[key]["entry"]["enter"]["active"], ["map"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
