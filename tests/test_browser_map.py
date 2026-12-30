import sys

sys.dont_write_bytecode = True

import copy
import re
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import browser_map as bm


class BrowserMapAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = bm.StaticSiteServer(bm.PROJECT_ROOT)
        cls.entry_url = cls.server.start()
        cls.playwright = bm.sync_playwright().start()
        cls.browser = bm.launch_browser(cls.playwright)

    @classmethod
    def tearDownClass(cls):
        try:
            if getattr(cls, "browser", None) is not None:
                cls.browser.close()
        finally:
            try:
                if getattr(cls, "playwright", None) is not None:
                    cls.playwright.stop()
            finally:
                cls.server.stop()

    def _open_page(self, viewport):
        context, page = bm.open_isolated_page(
            self.browser,
            self.entry_url,
            viewport,
            install_clock=True,
        )
        return context, page

    def assert_throws(self, callback, pattern):
        try:
            callback()
        except AssertionError as error:
            code = getattr(error, "code", None)
            self.assertIn(code, (None, "ERR_ASSERTION"), "unexpected AssertionError code: %r" % (code,))
            self.assertRegex(str(error), pattern)
            return error
        self.fail("expected AssertionError matching %r" % pattern)

    def test_b03_desktop_full_bleed_cities_and_2999_3000_frames(self):
        context, page = self._open_page((1440, 900))
        try:
            evidence = bm.W.map(page, (1440, 900))
            self.assertEqual(evidence["cities"], 29)
            self.assertEqual(evidence["important"], 12)
            frames = evidence["frames"]
            self.assertEqual(frames["2999"]["now"], 2999)
            self.assertEqual(frames["2999"]["yearText"], "1865")
            self.assertEqual(frames["2999"]["mode"], "intro")
            self.assertEqual(frames["3000"]["now"], 3000)
            self.assertEqual(frames["3000"]["yearText"], "1865")
            self.assertEqual(frames["3000"]["mode"], "play")
            self.assertEqual(frames["1866"]["yearText"], "1866")
            self.assertGreaterEqual(frames["travel_1873"]["cyanCurrent"], 1)
            self.assertIsNotNone(frames["travel_1873"]["dot"])
            self.assertGreaterEqual(frames["read_1873"]["notes"], 1)
            self.assertEqual(frames["read_1873"]["leaders"], frames["read_1873"]["notes"])
            print(
                "[AC-17 B03 1440x900] cities=29 important=12 hold2999=intro hold3000=play 1866+=play travel1873=cyan+dot read1873=notes+leaders"
            )
        finally:
            context.close()

    def test_b03_narrow_full_bleed_cities_and_2999_3000_frames(self):
        context, page = self._open_page((1100, 800))
        try:
            evidence = bm.W.map(page, (1100, 800))
            self.assertEqual(evidence["cities"], 29)
            self.assertEqual(evidence["important"], 12)
            frames = evidence["frames"]
            self.assertEqual(frames["2999"]["yearText"], "1865")
            self.assertEqual(frames["2999"]["mode"], "intro")
            self.assertEqual(frames["3000"]["yearText"], "1865")
            self.assertEqual(frames["3000"]["mode"], "play")
            self.assertEqual(frames["1866"]["yearText"], "1866")
            print(
                "[AC-17 B03 1100x800] cities=29 important=12 hold2999=intro hold3000=play 1866+=play"
            )
        finally:
            context.close()

    def test_b04_desktop_takeover_four_years_cities_and_locked_leaders(self):
        context, page = self._open_page((1440, 900))
        try:
            bm.enter_map(page)
            evidence = bm.assert_takeover(page)
            for matcher in (evidence["click"], evidence["drag"]):
                self.assertEqual(matcher["1907"]["residence"], "定居 上海｜43 岁")
                self.assertEqual(matcher["1937"]["residence"], "定居 北平｜73 岁")
                self.assertEqual(matcher["1948"]["residence"], "定居 杭州｜84 岁")
                self.assertEqual(matcher["1955"]["residence"], "定居 杭州｜91 岁")
            self.assertGreaterEqual(evidence["zoom"]["zoom"], 0.72)
            self.assertLessEqual(evidence["zoom"]["zoom"], 2.45)
            self.assertGreater(evidence["cities"]["上海"], 0)
            self.assertGreater(evidence["cities"]["黄山"], 0)
            self.assertGreater(evidence["leaders_locked"], 0)
            print(
                "[AC-17 B04 1440x900] click+drag 1907/1937/1948/1955 residence sync, zoom/pan leaders locked, 上海=%d 黄山=%d"
                % (evidence["cities"]["上海"], evidence["cities"]["黄山"])
            )
        finally:
            context.close()

    def test_b04_narrow_takeover_four_years_cities_and_locked_leaders(self):
        context, page = self._open_page((1100, 800))
        try:
            bm.enter_map(page)
            evidence = bm.assert_takeover(page)
            for matcher in (evidence["click"], evidence["drag"]):
                self.assertEqual(matcher["1907"]["residence"], "定居 上海｜43 岁")
                self.assertEqual(matcher["1937"]["residence"], "定居 北平｜73 岁")
                self.assertEqual(matcher["1948"]["residence"], "定居 杭州｜84 岁")
                self.assertEqual(matcher["1955"]["residence"], "定居 杭州｜91 岁")
            self.assertEqual(evidence["click"]["1955"]["year"], "1955")
            self.assertEqual(evidence["drag"]["1955"]["year"], "1955")
            print(
                "[AC-17 B04 1100x800] click+drag 1907/1937/1948/1955 residence sync, 上海=%d 黄山=%d"
                % (evidence["cities"]["上海"], evidence["cities"]["黄山"])
            )
        finally:
            context.close()

    def test_negative_independent_validator_rejects_28_and_30_city_sets_and_endpoint_drift(self):
        context, page = self._open_page((1440, 900))
        try:
            bm.enter_map(page)
            page.locator("#map-pause").click()
            bm.click_timeline_year(page, 1937)
            valid = bm.collect_map_snapshot(page)
            bm.validate_map_snapshot(valid)
            self.assertEqual(len(valid["cities"]), 29)
            self.assertEqual(len(valid["leaders"]), len(valid["notes"]))
            self.assertGreater(len(valid["leaders"]), 0)

            bad_28 = copy.deepcopy(valid)
            bad_28["cities"] = bad_28["cities"][:-1]
            error_28 = self.assert_throws(
                lambda: bm.validate_map_snapshot(bad_28),
                r"total=28|canonical=28|expected 29 canonical",
            )
            self.assertEqual(getattr(error_28, "code", None), "ERR_ASSERTION")

            canonical_28 = [
                copy.deepcopy(city) for city in valid["cities"] if city["name"] != "金华"
            ]
            duplicate = copy.deepcopy(canonical_28[0])
            unknown = copy.deepcopy(canonical_28[1])
            unknown["name"] = "未知城"
            unknown["cityId"] = "place:未知城"
            unknown["labelText"] = "未知城"
            bad_30 = copy.deepcopy(valid)
            bad_30["cities"] = canonical_28 + [duplicate, unknown]
            self.assertEqual(len(bad_30["cities"]), 30)
            error_30 = self.assert_throws(
                lambda: bm.validate_map_snapshot(bad_30),
                r"total=30.*canonical_unique=28|duplicate=1.*unknown=1",
            )
            self.assertEqual(getattr(error_30, "code", None), "ERR_ASSERTION")

            bad_endpoint = copy.deepcopy(valid)
            bad_endpoint["leaders"][0]["dotCenter"][0] += 7.0
            error_endpoint = self.assert_throws(
                lambda: bm.validate_map_snapshot(bad_endpoint),
                r"start endpoint must lock to city center|endpoint",
            )
            self.assertEqual(getattr(error_endpoint, "code", None), "ERR_ASSERTION")

            bad_control = copy.deepcopy(valid)
            match = bm.LEADER_RE.match(bad_control["leaders"][0]["d"])
            values = [float(value) for value in match.groups()]
            values[2] += 5.0
            values[3] += 5.0
            bad_control["leaders"][0]["d"] = (
                "M%g %g C%g %g %g %g %g %g" % tuple(values)
            )
            error_control = self.assert_throws(
                lambda: bm.validate_map_snapshot(bad_control),
                r"C1 must be horizontal|C1",
            )
            self.assertEqual(getattr(error_control, "code", None), "ERR_ASSERTION")
            print(
                "[AC-17 negative] 28-city rejected; 30-entry/28-canonical rejected; endpoint drift and control drift rejected"
            )
        finally:
            context.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
