"""Task 1.9.5: AC-29 independent visual acceptance for ten rendered states."""

import sys

sys.dont_write_bytecode = True

import copy
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import audit.visual as visual


class VisualAcceptanceTests(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory(prefix="hbh-visual-test-")
        cls.screenshot_dir = Path(cls.temp_dir.name) / "frames"
        cls.candidate = "visual-candidate-1"
        cls.records = visual.run_visual_suite(
            candidate=cls.candidate,
            screenshot_dir=cls.screenshot_dir,
        )
        cls.by_key = {
            (record["viewport"], record["view_id"]): record
            for record in cls.records
        }

    @classmethod
    def tearDownClass(cls):
        cls.temp_dir.cleanup()

    def assert_visual_error(self, callback, pattern):
        with self.assertRaises(AssertionError) as caught:
            callback()
        error = caught.exception
        self.assertEqual(
            getattr(error, "code", None),
            "ERR_ASSERTION",
            "validator must raise an AssertionError with frozen code",
        )
        self.assertRegex(str(error), pattern)
        return error

    def test_ac29_twenty_combinations_and_coverage_contract(self):
        expected_keys = {
            (viewport, view_id)
            for viewport in ("1440x900", "1100x800")
            for view_id in visual.VIEW_IDS
        }
        self.assertEqual(len(self.records), 20)
        self.assertEqual(set(self.by_key), expected_keys)
        self.assertTrue(visual.assert_visual_coverage(
            self.records, candidate=self.candidate
        ))
        for key, record in self.by_key.items():
            self.assertTrue(record["passed"], "%s: %s" % (key, record["error"]))
            self.assertEqual(record["status"], "passed")
            self.assertTrue(record["validated"])
            self.assertEqual(record["state"], visual.EXPECTED_STATES[record["view_id"]])
            screenshot = Path(record["screenshot"])
            self.assertTrue(screenshot.is_file(), "missing screenshot %s" % screenshot)
            self.assertGreater(record["frame_bytes"], 1000)
            self.assertEqual(screenshot.stat().st_size, record["frame_bytes"])
            snapshot = record["rendered"]
            self.assertEqual(snapshot["geometry"]["overlaps"], [])
            self.assertEqual(snapshot["geometry"]["clips"], [])
            self.assertEqual(snapshot["geometry"]["out_of_bounds"], [])
            self.assertGreaterEqual(snapshot["contrast"]["min_ratio"], 3.0)
            self.assertEqual(snapshot["text"]["garbled"], [])
            self.assertEqual(snapshot["images"]["broken"], [])
            self.assertEqual(snapshot["page_errors"], [])
            for value in snapshot["forbidden"].values():
                self.assertEqual(value, [])
        print(
            "[AC-29] 20/20 viewport/view combinations passed: "
            "1440x900 and 1100x800 x V01..V10"
        )

    def test_ac29_live_measurements_cover_geometry_contrast_endpoints_and_pixels(self):
        desktop_map = self.by_key[("1440x900", "V02")]["rendered"]
        map_facts = desktop_map["state_facts"]
        self.assertEqual(map_facts["cities"], 29)
        self.assertEqual(map_facts["important_cities"], 12)
        self.assertGreaterEqual(map_facts["routes_red"], 4)
        self.assertGreaterEqual(map_facts["routes_cyan"], 1)
        self.assertGreaterEqual(len(desktop_map["endpoints"]["items"]), 1)
        for item in desktop_map["endpoints"]["items"]:
            self.assertLessEqual(item["error"], item["tolerance"])
        self.assertGreater(len(desktop_map["endpoints"]["svg_paths"]), 0)

        city_map = self.by_key[("1100x800", "V03")]["rendered"]
        self.assertTrue(city_map["state_facts"]["paused"])
        self.assertIn(city_map["state_facts"]["year"], ("1937", "1948"))
        self.assertTrue(city_map["state_facts"]["side_has_all_events"])
        self.assertGreater(city_map["state_facts"]["city_notes"], 0)

        desktop_atlas = self.by_key[("1440x900", "V04")]["rendered"]
        atlas_facts = desktop_atlas["state_facts"]
        self.assertEqual(atlas_facts["plaques"], 18)
        self.assertEqual(atlas_facts["leaders"], 18)
        self.assertEqual(atlas_facts["anchors"], 18)
        self.assertEqual(atlas_facts["categories"], 8)
        self.assertGreater(atlas_facts["fan_cards"], 0)
        self.assertGreater(atlas_facts["trail_notes_visible"], 0)
        self.assertEqual(len(desktop_atlas["endpoints"]["items"]), 36)

        modal_atlas = self.by_key[("1440x900", "V05")]["rendered"]
        modal_facts = modal_atlas["state_facts"]
        self.assertTrue(modal_facts["place_modal_opened"])
        self.assertIn("黄山", modal_facts["place_modal_heading"])
        self.assertIn("atlas-viewer", modal_facts["open_overlays"])
        self.assertTrue(modal_facts["viewer_image_loaded"])
        self.assertTrue(modal_facts["viewer_overlay_covers"])

        for viewport in ("1440x900", "1100x800"):
            river = self.by_key[(viewport, "V06")]["rendered"]
            river_facts = river["state_facts"]
            self.assertEqual(river_facts["bands"], 6)
            self.assertEqual(river_facts["cards"], 12)
            self.assertEqual(river_facts["dots"], river_facts["river_persons"])
            self.assertEqual(river_facts["legend_items"], 6)
            self.assertEqual(len(river["endpoints"]["items"]), 12)
            life = self.by_key[(viewport, "V07")]["rendered"]
            life_facts = life["state_facts"]
            self.assertEqual(life_facts["life_rows"], 48)
            self.assertEqual(life_facts["badges"], 3)
            self.assertEqual(life_facts["periods"], 4)
            self.assertEqual(life_facts["sk_nodes_l"], 6)
            self.assertGreater(life_facts["sk_flows"], 0)
            zhang = self.by_key[(viewport, "V08")]["rendered"]
            zhang_facts = zhang["state_facts"]
            self.assertEqual(zhang_facts["selected_dot_id"], "张善孖")
            self.assertEqual(zhang_facts["selected_dots"], 1)
            self.assertEqual(
                zhang_facts["dim_dots"], zhang_facts["river_persons"] - 1
            )
            self.assertIn("张善孖", zhang_facts["side_heading"])
            self.assertTrue(zhang_facts["dossier_present"])

        desktop_brush = self.by_key[("1440x900", "V09")]["rendered"]
        brush_facts = desktop_brush["state_facts"]
        self.assertEqual(brush_facts["columns"], 6)
        self.assertEqual(brush_facts["compare_cells"], 4)
        self.assertEqual(brush_facts["hotspots"], 7)
        self.assertTrue(brush_facts["desk_scroll_ok"])
        canvas = desktop_brush["pixels"]["canvas"]
        self.assertEqual([row["pass"] for row in canvas["passes"]], [1, 6, 12])
        self.assertGreater(canvas["passes"][0]["luminance"], canvas["passes"][1]["luminance"])
        self.assertGreater(canvas["passes"][1]["luminance"], canvas["passes"][2]["luminance"])
        self.assertTrue(canvas["monotone"])

        desktop_assistant = self.by_key[("1440x900", "V10")]["rendered"]
        assistant_facts = desktop_assistant["state_facts"]
        self.assertTrue(assistant_facts["chat_open"])
        self.assertTrue(assistant_facts["badges_clickable"])
        self.assertGreaterEqual(assistant_facts["person_badges"], 1)
        self.assertGreaterEqual(assistant_facts["place_badges"], 1)
        self.assertIn("傅雷", assistant_facts["badge_labels"])
        self.assertTrue(assistant_facts["dialog_inside"])
        self.assertEqual(assistant_facts["assistant_health"], "ok")
        print(
            "[AC-29 evidence] geometry/contrast/endpoints/pixels measured for all 10 states; "
            "canvas=%r" % ([row["luminance"] for row in canvas["passes"]],)
        )

    def test_ac29_missing_narrow_v08_and_cross_version_substitution_fail(self):
        missing = [
            copy.deepcopy(record)
            for record in self.records
            if not (record["viewport"] == "1100x800" and record["view_id"] == "V08")
        ]
        self.assertEqual(len(missing), 19)
        self.assert_visual_error(
            lambda: visual.assert_visual_coverage(missing, candidate=self.candidate),
            r"missing visual keys.*1100x800/V08",
        )

        old_narrow_v08 = copy.deepcopy(self.by_key[("1100x800", "V08")])
        old_narrow_v08["candidate"] = "visual-candidate-old"
        old_narrow_v08["rendered"]["candidate"] = "visual-candidate-old"
        cross_version = missing + [old_narrow_v08]
        self.assert_visual_error(
            lambda: visual.assert_visual_coverage(
                cross_version, candidate=self.candidate
            ),
            r"mix candidates.*visual-candidate-old",
        )

        duplicate = copy.deepcopy(self.records) + [
            copy.deepcopy(self.by_key[("1440x900", "V01")])
        ]
        self.assert_visual_error(
            lambda: visual.assert_visual_coverage(
                duplicate, candidate=self.candidate
            ),
            r"duplicate visual key 1440x900/V01",
        )

        failed = copy.deepcopy(self.records)
        failed[3]["passed"] = False
        failed[3]["status"] = "failed"
        self.assert_visual_error(
            lambda: visual.assert_visual_coverage(failed, candidate=self.candidate),
            r"failed or unverified",
        )

        unverified = copy.deepcopy(self.records)
        unverified[5]["validated"] = False
        self.assert_visual_error(
            lambda: visual.assert_visual_coverage(
                unverified, candidate=self.candidate
            ),
            r"not independently validated",
        )

        wrong_size = copy.deepcopy(self.records)
        wrong_size[8]["width"] = 1439
        self.assert_visual_error(
            lambda: visual.assert_visual_coverage(
                wrong_size, candidate=self.candidate
            ),
            r"dimensions",
        )

        missing_frame = copy.deepcopy(self.records)
        missing_frame[1]["screenshot"] = str(
            Path(self.temp_dir.name) / "does-not-exist.png"
        )
        self.assert_visual_error(
            lambda: visual.assert_visual_coverage(
                missing_frame, candidate=self.candidate
            ),
            r"archived screenshot missing",
        )

        other_viewport = copy.deepcopy(self.records) + [
            copy.deepcopy(self.by_key[("1440x900", "V01")])
        ]
        other_viewport[-1]["viewport"] = "1440x901"
        self.assert_visual_error(
            lambda: visual.assert_visual_coverage(
                other_viewport, candidate=self.candidate
            ),
            r"unexpected viewport",
        )

    def test_ac29_mutated_rendered_outputs_fail_independent_validator(self):
        base_map = self.by_key[("1440x900", "V02")]["rendered"]
        base_river = self.by_key[("1440x900", "V06")]["rendered"]
        base_atlas = self.by_key[("1440x900", "V04")]["rendered"]
        base_brush = self.by_key[("1440x900", "V09")]["rendered"]
        base_prologue = self.by_key[("1440x900", "V01")]["rendered"]
        base_assistant = self.by_key[("1440x900", "V10")]["rendered"]

        mutated = copy.deepcopy(base_river)
        mutated["geometry"]["overlaps"].append({
            "kind": "injected", "a": "card-a", "b": "card-b",
            "width": 10, "height": 10, "area": 100,
        })
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"overlap detected"
        )

        mutated = copy.deepcopy(base_brush)
        mutated["geometry"]["clips"].append({
            "kind": "range-x", "name": "injected", "overflow": 8,
        })
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"text clipped"
        )

        mutated = copy.deepcopy(base_map)
        mutated["geometry"]["out_of_bounds"].append({
            "kind": "viewport-bounds", "name": "injected",
        })
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"out of viewport"
        )

        mutated = copy.deepcopy(base_river)
        mutated["contrast"]["samples"][0]["ratio"] = 1.2
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"contrast below threshold"
        )

        mutated = copy.deepcopy(base_river)
        mutated["contrast"]["min_ratio"] = round(mutated["contrast"]["min_ratio"] + 1.0, 3)
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"disagrees with samples"
        )

        mutated = copy.deepcopy(base_map)
        self.assertTrue(mutated["endpoints"]["items"])
        mutated["endpoints"]["items"][0]["error"] = (
            mutated["endpoints"]["items"][0]["tolerance"] + 2.0
        )
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"endpoint drift"
        )

        mutated = copy.deepcopy(base_atlas)
        self.assertTrue(mutated["endpoints"]["items"])
        mutated["endpoints"]["items"][0]["start"][0] += 5.0
        mutated["endpoints"]["items"][0]["error"] = 5.0
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"endpoint drift"
        )

        mutated = copy.deepcopy(base_atlas)
        self.assertTrue(mutated["endpoints"]["svg_paths"])
        mutated["endpoints"]["svg_paths"][0]["within"] = False
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"SVG path leaves"
        )

        mutated = copy.deepcopy(base_atlas)
        mutated["endpoints"]["svg_paths"][0]["finite"] = False
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"non-finite coordinates"
        )

        mutated = copy.deepcopy(base_prologue)
        mutated["pixels"]["screenshot"]["nonblank"] = False
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"pixels are blank"
        )

        mutated = copy.deepcopy(base_prologue)
        mutated["pixels"]["screenshot"]["edge_white_bands"] = 1
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"white edge band"
        )

        mutated = copy.deepcopy(base_prologue)
        mutated["pixels"]["screenshot"]["width"] = 100
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"screenshot size"
        )

        mutated = copy.deepcopy(base_brush)
        passes = mutated["pixels"]["canvas"]["passes"]
        passes[1]["luminance"] = passes[0]["luminance"]
        mutated["pixels"]["canvas"]["luminances"] = [
            row["luminance"] for row in passes
        ]
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"darken"
        )

        mutated = copy.deepcopy(base_prologue)
        mutated["text"]["garbled"] = ["NaN"]
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"garbled text"
        )

        mutated = copy.deepcopy(base_atlas)
        mutated["images"]["broken"].append({
            "src": "../assets/missing.png", "alt": "missing",
            "complete": True, "naturalWidth": 0,
        })
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"broken/undecoded image"
        )

        mutations = [
            ("kpi_cards", ["div.kpi-card"], r"KPI dashboard"),
            ("left_color_bars", ["div.callout"], r"left color bar"),
            ("blue_purple_gradient", ["div.gradient"], r"blue-purple"),
            ("neon_glow", ["div.glow"], r"neon glow"),
            ("generic_shell", ["div#dashboard-shell"], r"generic dashboard shell"),
        ]
        for field, value, pattern in mutations:
            with self.subTest(forbidden=field):
                mutated = copy.deepcopy(base_prologue)
                mutated["forbidden"][field] = value
                self.assert_visual_error(
                    lambda current=mutated: visual.assert_rendered(current),
                    pattern,
                )

        facts_mutations = [
            (base_atlas, lambda s: s["state_facts"].__setitem__("plaques", 17),
             r"18 plaques"),
            (self.by_key[("1440x900", "V05")]["rendered"],
             lambda s: s["state_facts"].__setitem__("place_modal_opened", False),
             r"place modal"),
            (base_map,
             lambda s: s["state_facts"].__setitem__("map_title_transparent", False),
             r"white block"),
            (self.by_key[("1440x900", "V08")]["rendered"],
             lambda s: s["state_facts"].__setitem__("selected_dot_id", "傅雷"),
             r"张善孖"),
            (self.by_key[("1440x900", "V07")]["rendered"],
             lambda s: s["state_facts"].__setitem__("life_rows", 47),
             r"48 lifeline rows"),
            (base_brush,
             lambda s: s["state_facts"].__setitem__("columns", 5),
             r"six broadsheet columns"),
            (base_assistant,
             lambda s: s["state_facts"].__setitem__("person_badges", 0),
             r"person badge missing"),
        ]
        for snapshot, mutate, pattern in facts_mutations:
            with self.subTest(fact=pattern):
                candidate_snapshot = copy.deepcopy(snapshot)
                mutate(candidate_snapshot)
                self.assert_visual_error(
                    lambda current=candidate_snapshot: visual.assert_rendered(current),
                    pattern,
                )

        mutated = copy.deepcopy(base_map)
        mutated["page_errors"] = ["TypeError: injected"]
        self.assert_visual_error(
            lambda: visual.assert_rendered(mutated), r"page errors must be zero"
        )

        print(
            "[AC-29 negative] missing narrow V08, cross-version fill, duplicate key, "
            "failed/unverified cell, geometry/contrast/endpoint/pixel/text/image "
            "mutations and all forbidden style items rejected"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
