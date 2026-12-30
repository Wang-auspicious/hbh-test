"""Task 1.9.3: real headless-browser checks for AC-15 and AC-18..20."""

import sys

sys.dont_write_bytecode = True

import copy
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
TEST_DIR = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(TEST_DIR) not in sys.path:
    sys.path.insert(0, str(TEST_DIR))

import browser_art as W


class BrowserArtAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.atlas_source = W.load_atlas_source()
        cls.river_source = W.load_river_source()
        cls.brush_source = W.load_brush_source()
        cls._runtime_ctx = W.browser_runtime()
        cls.runtime = cls._runtime_ctx.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls._runtime_ctx.__exit__(None, None, None)

    def test_ac15_screens_ten_groups_and_negative_mutation(self):
        frames_dir = self.runtime.temp_dir / "ac15-frames"
        records = W.screens(self.runtime, frames_dir)
        self.assertTrue(W.validate_screens_records(records))
        self.assertEqual(len(records), 10)
        self.assertEqual(
            {(item["viewport"], item["screen"]) for item in records},
            {
                (viewport, screen)
                for viewport in ("desktop", "narrow")
                for screen in W.SCREEN_NAMES
            },
        )
        self.assertTrue(all(item["passed"] for item in records))

        missing_group = copy.deepcopy(records[:-1])
        with self.assertRaisesRegex(AssertionError, "10 groups|10"):
            W.validate_screens_records(missing_group)

        failed_group = copy.deepcopy(records)
        failed_group[0]["checks"]["injected_failure"] = False
        failed_group[0]["passed"] = False
        with self.assertRaisesRegex(AssertionError, "screen group failed"):
            W.validate_screens_records(failed_group)

    def test_ac18_atlas_both_viewports_and_negative_mutations(self):
        for viewport in ("desktop", "narrow"):
            with self.subTest(viewport=viewport):
                with self.runtime.page(viewport, "atlas") as page:
                    snapshot = W.atlas(page, self.atlas_source)
                    self.runtime.assert_clean(page)
                self.assertTrue(W.validate_atlas_snapshot(snapshot, self.atlas_source))
                self.assertTrue(snapshot["checks"])
                self.assertTrue(all(snapshot["checks"].values()))

        base = copy.deepcopy(snapshot)
        base["leaders"][0]["x2"] += 1.0
        with self.assertRaisesRegex(AssertionError, "strictly vertical"):
            W.validate_atlas_snapshot(base, self.atlas_source)

        missing_place = copy.deepcopy(snapshot)
        missing_place["places"].pop()
        with self.assertRaisesRegex(AssertionError, "18 plaques"):
            W.validate_atlas_snapshot(missing_place, self.atlas_source)

        duplicate_work = copy.deepcopy(snapshot)
        duplicate_work["categories"][1]["work_ids"].append(
            duplicate_work["categories"][1]["work_ids"][0]
        )
        with self.assertRaisesRegex(AssertionError, "duplicate DOM card"):
            W.validate_atlas_snapshot(duplicate_work, self.atlas_source)

    def test_ac19_river_both_viewports_and_negative_mutations(self):
        snapshots = []
        for viewport in ("desktop", "narrow"):
            with self.subTest(viewport=viewport):
                with self.runtime.page(viewport, "river") as page:
                    snapshot = W.river(page, self.river_source)
                    self.runtime.assert_clean(page)
                self.assertTrue(W.validate_river_snapshot(snapshot, self.river_source))
                self.assertTrue(snapshot["checks"])
                self.assertTrue(all(snapshot["checks"].values()))
                snapshots.append(snapshot)

        if not snapshots:
            return
        overlap = copy.deepcopy(snapshots[-1])
        overlap["cards"][1]["left"] = overlap["cards"][0]["left"]
        overlap["cards"][1]["top"] = overlap["cards"][0]["top"]
        with self.assertRaisesRegex(AssertionError, "cards overlap"):
            W.validate_river_snapshot(overlap, self.river_source)

        dimmed = copy.deepcopy(snapshots[-1])
        dimmed["bands"][0]["opacity"] = 0.5
        with self.assertRaisesRegex(AssertionError, "overview band opacity"):
            W.validate_river_snapshot(dimmed, self.river_source)

        missing_dot = copy.deepcopy(snapshots[-1])
        missing_dot["dots"].pop()
        with self.assertRaisesRegex(AssertionError, "source person count"):
            W.validate_river_snapshot(missing_dot, self.river_source)

    def test_ac20_brush_both_viewports_and_negative_mutations(self):
        snapshots = []
        for viewport in ("desktop", "narrow"):
            with self.subTest(viewport=viewport):
                with self.runtime.page(viewport, "brush") as page:
                    snapshot = W.brush(page, self.brush_source)
                    self.runtime.assert_clean(page)
                self.assertTrue(W.validate_brush_snapshot(snapshot, self.brush_source))
                self.assertTrue(snapshot["checks"])
                self.assertTrue(all(snapshot["checks"].values()))
                snapshots.append(snapshot)

        if not snapshots:
            return
        flat_pixels = copy.deepcopy(snapshots[-1])
        flat_pixels["passes"][2]["luminance"] = flat_pixels["passes"][1]["luminance"] + 1.0
        with self.assertRaisesRegex(AssertionError, "strictly darken"):
            W.validate_brush_snapshot(flat_pixels, self.brush_source)

        missing_hotspot = copy.deepcopy(snapshots[-1])
        missing_hotspot["hotspots"].pop()
        with self.assertRaisesRegex(AssertionError, "seven hotspots"):
            W.validate_brush_snapshot(missing_hotspot, self.brush_source)

        wrong_compare = copy.deepcopy(snapshots[-1])
        wrong_compare["compare"][0]["text"] = "54% vs 12%"
        with self.assertRaisesRegex(AssertionError, "tone comparison grid"):
            W.validate_brush_snapshot(wrong_compare, self.brush_source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
