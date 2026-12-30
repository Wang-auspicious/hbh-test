"""AC-27 / A.contracts: independent display-data and local-resource conservation."""

from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from audit.contracts import (
    ASSET_ZONES,
    CIRCLES,
    JS_FILES,
    JSON_FILES,
    TWO_TXT,
    assert_contracts,
    check_contracts,
)


def read_json(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8-sig"))


class A(unittest.TestCase):
    def _rejects(self, pattern, overrides):
        with self.assertRaisesRegex(AssertionError, pattern):
            assert_contracts(ROOT, overrides=overrides)

    def contracts(self):
        """A.contracts"""
        report = check_contracts(ROOT)
        self.assertTrue(report["evaluated"])
        self.assertTrue(report["passed"], report["first_error"])
        self.assertIsNone(report["first_error"])
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["counts"]["total"], 0)
        for category in (
                "batch", "metrics", "river", "persons", "journey",
                "quotes", "resources", "dead_data"):
            self.assertEqual(report["counts"][category], 0, category)
        summary = report["summary"]
        self.assertEqual(summary["json_files"], len(JSON_FILES))
        self.assertEqual(summary["js_files"], len(JS_FILES))
        self.assertEqual(summary["txt_files"], len(TWO_TXT))
        self.assertEqual(summary["years"], 91)
        self.assertEqual(summary["interactions"], 538)
        self.assertEqual(summary["river_persons"], 133)
        self.assertEqual(summary["quotes"], 203)
        self.assertEqual(summary["assets"], 237)
        self.assertEqual(len(CIRCLES), 6)
        self.assertEqual(len(ASSET_ZONES), 6)
        self.assertEqual(len(JS_FILES), 6)
        self.assertEqual(len(TWO_TXT), 2)
        self.assertTrue(assert_contracts(ROOT)["passed"])

        overview = read_json(JSON_FILES["overview"])
        self.assertEqual(overview["meta"]["metrics"], {
            "persons": 364,
            "interactions": 538,
            "locations": 3055,
            "creations": 210,
            "topics": 5192,
            "kgEdges": 1811,
        })
        journey = read_json(JSON_FILES["journey"])
        self.assertEqual(
            [row["year"] for row in journey["years"]],
            list(range(1865, 1956)),
        )
        self.assertTrue(journey["anchors"])
        for anchor in journey["anchors"]:
            self.assertIn(anchor["place"], journey["cities"])
        for move in journey["moves"]:
            self.assertIn(move["from"], journey["cities"])
            self.assertIn(move["to"], journey["cities"])
        for travel in journey["travels"]:
            self.assertIn(travel["place"], journey["cities"])
        river = read_json(JSON_FILES["river"])
        self.assertEqual(
            sum(row["total"] for row in river["years"]),
            len(read_json(JSON_FILES["interactions"])["outputs"]["interactions"]),
        )

        # A zero-total-preserving wrong layer must still fail.
        bad_river = deepcopy(river)
        target_year = next(row for row in bad_river["years"] if row["total"] > 0)
        donor = next(name for name in CIRCLES
                     if target_year["layers"][name] > 0)
        receiver = next(name for name in CIRCLES if name != donor)
        target_year["layers"][donor] -= 1
        target_year["layers"][receiver] += 1
        self._rejects(
            "RIVER_YEAR_LAYERS_MISMATCH",
            {JSON_FILES["river"]: bad_river},
        )

        # Wrong circle on a real interaction row, even if totals are unchanged.
        interactions = read_json(JSON_FILES["interactions"])
        bad_interactions = deepcopy(interactions)
        first_row = bad_interactions["outputs"]["interactions"][0]
        first_row["circle"] = next(
            name for name in CIRCLES if name != first_row["circle"]
        )
        self._rejects(
            "INTERACTION_CIRCLE_MISMATCH",
            {JSON_FILES["interactions"]: bad_interactions},
        )

        # Six-metric deviation is detected with zero ambiguity.
        bad_overview = deepcopy(overview)
        bad_overview["meta"]["metrics"]["persons"] += 1
        self._rejects(
            "OVERVIEW_METRIC_MISMATCH",
            {JSON_FILES["overview"]: bad_overview},
        )

        # Per-person mention recount and interaction load are independent.
        persons = read_json(JSON_FILES["persons"])
        bad_persons = deepcopy(persons)
        fu_lei = next(
            row for row in bad_persons["outputs"]["persons"]
            if row["person_id"] == "傅雷"
        )
        fu_lei["mentionByYear"]["1930"] += 1
        self._rejects(
            "PERSON_MENTION_YEAR_MISMATCH",
            {JSON_FILES["persons"]: bad_persons},
        )

        bad_load = deepcopy(persons)
        active = next(
            row for row in bad_load["outputs"]["persons"]
            if row["person_id"] == "傅雷"
        )
        active["total"] += 1
        self._rejects(
            "PERSON_INTERACTION_FIELD_MISMATCH",
            {JSON_FILES["persons"]: bad_load},
        )

        # Missing journey move endpoint is rejected even if nothing else changes.
        bad_journey = deepcopy(journey)
        del bad_journey["moves"][0]["to"]
        self._rejects(
            "JOURNEY_",
            {JSON_FILES["journey"]: bad_journey},
        )

        # Wrong quote line is rejected against the real simplified text.
        brush = read_json(JSON_FILES["brush"])
        bad_brush = deepcopy(brush)
        bad_brush["quotes"][0]["line"] = 999999
        self._rejects(
            "BRUSH_QUOTE_LINE_OUT_OF_RANGE",
            {JSON_FILES["brush"]: bad_brush},
        )

        # External JS drifting from its JSON source is rejected.
        overview_js = (ROOT / JS_FILES["overview"][1]).read_text(
            encoding="utf-8"
        )
        bad_js = overview_js.replace('"persons":364', '"persons":365', 1)
        self.assertNotEqual(bad_js, overview_js)
        self._rejects(
            "JS_PAYLOAD_MISMATCH",
            {JS_FILES["overview"][1]: bad_js},
        )

        # Missing asset file, duplicate dead entry and broken web image path.
        manifest = read_json("assets/manifest.json")
        bad_manifest = deepcopy(manifest)
        bad_manifest["artworks"][0]["path"] = (
            "assets/artworks/__missing_contract_asset__.jpg"
        )
        self._rejects(
            "ASSET_FILE_MISSING",
            {"assets/manifest.json": bad_manifest},
        )

        duplicate_manifest = deepcopy(manifest)
        duplicate = deepcopy(duplicate_manifest["artworks"][0])
        duplicate["asset_id"] = "artworks:duplicate-contract-probe.jpg"
        duplicate_manifest["artworks"].append(duplicate)
        self._rejects(
            "DUPLICATE_ASSET_PATH",
            {"assets/manifest.json": duplicate_manifest},
        )

        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        bad_html = html.replace(
            "</body>",
            '<img src="assets/__missing_web_contract__.png" alt="">\n</body>',
            1,
        )
        self.assertNotEqual(bad_html, html)
        self._rejects(
            "WEB_IMAGE_MISSING",
            {"web/index.html": bad_html},
        )

        print(
            "A.contracts",
            "metrics_delta=0",
            "years=91",
            "interactions=538",
            "river_persons=133",
            "quotes=203",
            "assets=237",
            "broken_links=0",
            "dead_data=0",
        )


CASES = {"AC-27": "A.contracts"}


def load_tests(loader, tests, pattern):
    if not __debug__:
        raise RuntimeError("Contract assertions require unoptimized Python")
    suite = unittest.TestSuite(
        A(title.split(".")[1]) for title in CASES.values()
    )
    suite.addTests(loader.loadTestsFromTestCase(TestContractsEvidence))
    return suite


class TestContractsEvidence(unittest.TestCase):
    """Standard-discovery AC-27 evidence with direct positive and negative assertions."""

    def test_contracts_conservation_and_rejection(self):
        with self.subTest("A.contracts"):
            report = check_contracts(ROOT)
            self.assertTrue(report["evaluated"])
            self.assertTrue(report["passed"], report["first_error"])
            self.assertIsNone(report["first_error"])
            self.assertEqual(report["counts"]["total"], 0)
            self.assertEqual(report["counts"]["metrics"], 0)
            self.assertEqual(report["counts"]["river"], 0)
            self.assertEqual(report["counts"]["journey"], 0)
            self.assertEqual(report["counts"]["quotes"], 0)
            self.assertEqual(report["counts"]["resources"], 0)
            self.assertEqual(report["counts"]["dead_data"], 0)

            overview = read_json(JSON_FILES["overview"])
            persons = len(read_json(JSON_FILES["persons"])["outputs"]["persons"])
            interactions = len(
                read_json(JSON_FILES["interactions"])["outputs"]["interactions"]
            )
            self.assertEqual(overview["meta"]["metrics"]["persons"], persons)
            self.assertEqual(
                overview["meta"]["metrics"]["interactions"], interactions
            )
            river = read_json(JSON_FILES["river"])
            self.assertEqual(sum(y["total"] for y in river["years"]), interactions)
            for year in river["years"]:
                self.assertEqual(year["total"], sum(year["layers"].values()))

        # Negative mutation: swap one layer count while keeping the year total
        # unchanged; the validator must still reject the cross-circle defect.
        bad_river = deepcopy(river)
        target_year = next(y for y in bad_river["years"] if y["total"] > 0)
        donor = next(name for name in CIRCLES if target_year["layers"][name] > 0)
        receiver = next(name for name in CIRCLES if name != donor)
        target_year["layers"][donor] -= 1
        target_year["layers"][receiver] += 1
        self.assertEqual(
            sum(y["total"] for y in bad_river["years"]), interactions
        )
        self.assertEqual(
            target_year["total"], sum(target_year["layers"].values())
        )
        with self.assertRaisesRegex(
            AssertionError, "RIVER_YEAR_LAYERS_MISMATCH"
        ):
            assert_contracts(ROOT, overrides={JSON_FILES["river"]: bad_river})


if __name__ == "__main__":
    unittest.main(verbosity=2)
