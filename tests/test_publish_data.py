"""Task 1.7.1: same-batch presentation projection and negative gates."""

from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from audit.integrity import check_integrity
from pipeline.publish_data import (
    assert_views,
    build_journey,
    build_river,
    build_views,
    load_tables,
    project_views,
    validate_views,
)


EXPECTED_VIEWS = {"journey", "overview", "labels", "atlas", "river", "brush"}
EXPECTED_FILES = {
    "data/life_journey.json",
    "web/data/life_journey.js",
    "web/data/hbh_overview_data.js",
    "web/data/hbh_custom_labels.js",
    "web/data/hbh_atlas_data.js",
    "web/data/hbh_river_data.js",
    "web/data/hbh_brush_data.js",
}
CIRCLES = ("书画同道", "金石考古", "诗文师友", "出版传媒", "教育弟子", "政商护持")


class PublishDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_tables(ROOT)
        cls.result = build_views(cls.tables, cls.tables["graph"], None, root=ROOT)
        cls.views = cls.result["views"]

    def test_real_batch_projects_six_views_and_seven_files(self):
        self.assertEqual(set(self.views), EXPECTED_VIEWS)
        self.assertEqual(set(self.result["outputs"]), EXPECTED_FILES)
        self.assertEqual(self.result["counts"]["views"], 6)
        self.assertEqual(self.result["counts"]["files"], 7)
        self.assertEqual(self.result["issues"], [])
        self.assertTrue(self.result["provenance"]["first_layer_passed"])
        self.assertEqual(
            self.result["version"],
            self.result["views"]["overview"]["meta"]["version"],
        )
        for content in self.result["outputs"].values():
            self.assertIsInstance(content, str)
            self.assertFalse(content.startswith("\ufeff"))
            self.assertNotIn("??", content)
            self.assertNotIn("\ufffd", content)

    def test_journey_and_external_js_are_identical_and_cover_91_years(self):
        journey = self.views["journey"]
        json_text = self.result["outputs"]["data/life_journey.json"]
        js_text = self.result["outputs"]["web/data/life_journey.js"]
        self.assertTrue(js_text.startswith("globalThis.LIFE_JOURNEY = "))
        self.assertTrue(js_text.endswith(";\n"))
        parsed_js = json.loads(js_text[len("globalThis.LIFE_JOURNEY = "):].rstrip(";\n"))
        self.assertEqual(json.loads(json_text), journey)
        self.assertEqual(parsed_js, journey)

        self.assertEqual(len(journey["years"]), 91)
        self.assertEqual([row["year"] for row in journey["years"]],
                         list(range(1865, 1956)))
        cities = journey["cities"]
        self.assertEqual(len(cities), len(self.tables["places"]["outputs"]["places"]))
        city_ids = {city["place_id"] for city in cities.values()}
        self.assertGreater(len(journey["anchors"]), 0)
        for anchor in journey["anchors"]:
            self.assertIn(anchor["place"], cities)
            self.assertIn(anchor["place_id"], city_ids)
        self.assertGreater(len(journey["moves"]), 0)
        for move in journey["moves"]:
            self.assertIn(move["from"], cities)
            self.assertIn(move["to"], cities)
        self.assertGreater(len(journey["travels"]), 0)
        for travel in journey["travels"]:
            self.assertIn(travel["place"], cities)

    def test_overview_metrics_equal_upstream_array_lengths(self):
        metrics = self.views["overview"]["meta"]["metrics"]
        self.assertEqual(metrics, {
            "persons": len(self.tables["persons"]["outputs"]["persons"]),
            "interactions": len(self.tables["interactions"]["outputs"]["interactions"]),
            "locations": len(self.tables["locations"]["outputs"]["locations"]),
            "creations": len(self.tables["creations"]["outputs"]["creations"]),
            "topics": len(self.tables["topics"]["outputs"]["topics"]),
            "kgEdges": len(self.tables["graph"]["outputs"]["edges"]),
        })
        self.assertEqual(metrics["persons"], 364)
        self.assertEqual(metrics["interactions"], 538)
        self.assertEqual(metrics["locations"], 3055)
        self.assertEqual(metrics["creations"], 210)
        self.assertEqual(metrics["topics"], 5192)
        self.assertEqual(metrics["kgEdges"], 1811)

    def test_river_conservation_and_person_loads(self):
        interactions = self.tables["interactions"]["outputs"]["interactions"]
        river = self.views["river"]
        self.assertEqual(river["layerNames"], list(CIRCLES))
        self.assertEqual(len(river["years"]), 91)
        self.assertEqual(sum(row["total"] for row in river["years"]), len(interactions))
        for row in river["years"]:
            self.assertEqual(set(row["layers"]), set(CIRCLES))
            self.assertEqual(row["total"], sum(row["layers"].values()))

        expected_years = defaultdict(Counter)
        expected_by_person = defaultdict(list)
        for row in interactions:
            expected_years[row["year"]][row["circle"]] += 1
            expected_by_person[row["person_id"]].append(row)
        for row in river["years"]:
            for circle in CIRCLES:
                self.assertEqual(row["layers"][circle],
                                 expected_years[row["year"]][circle])
        persons = {row["person_id"]: row for row in river["persons"]}
        self.assertEqual(set(persons), set(expected_by_person))
        self.assertEqual(len(persons), 133)
        self.assertEqual(sum(row["total"] for row in persons.values()), len(interactions))
        for person_id, rows in expected_by_person.items():
            person = persons[person_id]
            years = Counter(row["year"] for row in rows)
            types = Counter(row["type"] for row in rows)
            self.assertEqual(person["total"], len(rows))
            self.assertEqual(person["firstInteraction"], min(years))
            self.assertEqual(person["lastInteraction"], max(years))
            peak = max(years.values())
            self.assertEqual(person["peakYear"],
                             min(year for year, count in years.items() if count == peak))
            self.assertEqual(person["byYear"],
                             {str(year): years[year] for year in sorted(years)})
            self.assertEqual(person["typeCounts"],
                             {name: types[name] for name in sorted(types)})
            self.assertEqual(sum(person["byYear"].values()), len(rows))
            self.assertEqual(sum(person["typeCounts"].values()), len(rows))

    def test_labels_are_display_only_and_brush_quotes_match_lines(self):
        labels = self.views["labels"]
        self.assertIs(labels["meta"]["statsEditable"], False)
        self.assertIsInstance(labels["meta"]["statsEditable"], bool)
        self.assertNotIn("metrics", labels)
        for category, mapping in labels["labels"].items():
            for key, value in mapping.items():
                self.assertNotIn(key, {"metrics", "counts", "stats", "total"})
                self.assertIsInstance(value, str)

        lines = (ROOT / "data/huangbinhong_simplified.txt").read_text(
            encoding="utf-8").splitlines()
        quotes = self.views["brush"]["quotes"]
        self.assertGreater(len(quotes), 0)
        for quote in quotes:
            self.assertTrue(1 <= quote["line"] <= len(lines))
            self.assertIn(quote["quote"], lines[quote["line"] - 1])

    def test_missing_table_rejected(self):
        missing_topics = dict(self.tables)
        del missing_topics["topics"]
        with self.assertRaises(ValueError):
            build_views(missing_topics, missing_topics.get("graph"), None, root=ROOT)

        missing_graph = dict(self.tables)
        del missing_graph["graph"]
        with self.assertRaises(ValueError):
            build_views(missing_graph, None, None, root=ROOT)

        missing_persons = dict(self.tables)
        del missing_persons["persons"]
        with self.assertRaises(ValueError):
            project_views(missing_persons, missing_persons.get("graph"), None, root=ROOT)

    def test_mixed_batch_version_rejected(self):
        mixed_layout = deepcopy(self.tables)
        mixed_layout["persons"]["provenance"]["layout_id"] = "0" * 64
        with self.assertRaises(ValueError):
            build_views(mixed_layout, mixed_layout["graph"], None, root=ROOT)

        mixed_graph_hash = deepcopy(self.tables)
        mixed_graph_hash["graph"]["provenance"]["inputs"][
            "data/hbh_events_raw.json"] = "f" * 64
        with self.assertRaises(ValueError):
            build_views(mixed_graph_hash, mixed_graph_hash["graph"], None, root=ROOT)

        mixed_circle_version = deepcopy(self.tables)
        mixed_circle_version["persons"]["provenance"]["circle_version"] = "old"
        with self.assertRaises(ValueError):
            project_views(mixed_circle_version, mixed_circle_version["graph"], None,
                          root=ROOT)

    def test_label_number_tampering_rejected(self):
        with self.assertRaises(ValueError):
            project_views(self.tables, self.tables["graph"], None, root=ROOT,
                          labels={"topics": {"创作": 123}})
        with self.assertRaises(ValueError):
            project_views(self.tables, self.tables["graph"], None, root=ROOT,
                          labels={"metrics": {"persons": 1}})
        with self.assertRaises(ValueError):
            project_views(self.tables, self.tables["graph"], None, root=ROOT,
                          labels={"topics": {"伪造主题": "伪造标签"}})

        numeric_label = deepcopy(self.views)
        numeric_label["labels"]["labels"]["topics"]["创作"] = 123
        with self.assertRaises(ValueError):
            validate_views(numeric_label, self.tables, self.tables["graph"], root=ROOT)

        injected_stats = deepcopy(self.views)
        injected_stats["labels"]["labels"]["metrics"] = {"persons": 1}
        with self.assertRaises(ValueError):
            validate_views(injected_stats, self.tables, self.tables["graph"], root=ROOT)

        editable_stats = deepcopy(self.views)
        editable_stats["labels"]["meta"]["statsEditable"] = True
        with self.assertRaises(ValueError):
            validate_views(editable_stats, self.tables, self.tables["graph"], root=ROOT)

    def test_first_layer_gate_rejects_unpassed_or_faulty_data(self):
        real_report = check_integrity(ROOT)
        self.assertTrue(real_report["passed"])
        failed_report = dict(real_report, passed=False)
        with self.assertRaises(ValueError):
            build_views(self.tables, self.tables["graph"], None,
                        root=ROOT, layer1=failed_report)

        faulty = deepcopy(self.tables)
        faulty["topics"]["outputs"]["topics"][0]["topics"] = ["创作", "其他"]
        faulty["topics"]["outputs"]["topics"][0]["matches"] = []
        with self.assertRaises(ValueError) as caught:
            build_views(faulty, faulty["graph"], None, root=ROOT)
        self.assertIn("first-layer", str(caught.exception))

    def test_independent_validator_catches_mutated_outputs(self):
        mutations = []

        bad_overview = deepcopy(self.views)
        bad_overview["overview"]["meta"]["metrics"]["persons"] += 1
        mutations.append(("overview metric", bad_overview))

        bad_river_sum = deepcopy(self.views)
        bad_river_sum["river"]["years"][0]["total"] += 1
        mutations.append(("river year total", bad_river_sum))

        bad_river_layer = deepcopy(self.views)
        bad_river_layer["river"]["years"][30]["layers"]["书画同道"] += 1
        bad_river_layer["river"]["years"][30]["total"] += 1
        mutations.append(("river layer", bad_river_layer))

        bad_years = deepcopy(self.views)
        bad_years["journey"]["years"].pop()
        mutations.append(("journey years", bad_years))

        bad_move = deepcopy(self.views)
        bad_move["journey"]["moves"][0]["to"] = "不存在城"
        mutations.append(("journey move", bad_move))

        bad_anchor = deepcopy(self.views)
        bad_anchor["journey"]["anchors"][0]["place"] = "不存在城"
        mutations.append(("journey anchor", bad_anchor))

        bad_label = deepcopy(self.views)
        bad_label["labels"]["labels"]["screens"]["map"] = 1
        mutations.append(("label numeric", bad_label))

        bad_quote_line = deepcopy(self.views)
        bad_quote_line["brush"]["quotes"][0]["line"] = 999999
        mutations.append(("brush line", bad_quote_line))

        bad_quote_text = deepcopy(self.views)
        bad_quote_text["brush"]["quotes"][0]["quote"] = "伪造引文"
        mutations.append(("brush quote", bad_quote_text))

        for label, mutated in mutations:
            with self.subTest(label=label):
                with self.assertRaises(ValueError):
                    validate_views(mutated, self.tables, self.tables["graph"], root=ROOT)

        bad_metric = deepcopy(self.views)
        bad_metric["overview"]["meta"]["metrics"]["kgEdges"] -= 1
        with self.assertRaises(AssertionError):
            assert_views(bad_metric, self.tables, self.tables["graph"], root=ROOT)

    def test_direct_builders_detect_duplicate_interaction_and_bad_place(self):
        persons = self.tables["persons"]
        circles = self.tables["circles"]
        rows = self.tables["interactions"]["outputs"]["interactions"]
        duplicate = deepcopy(rows[:2])
        duplicate[1]["interaction_id"] = duplicate[0]["interaction_id"]
        with self.assertRaises(ValueError):
            build_river(duplicate, persons, circles)

        bad_places = deepcopy(self.tables)
        bad_places["locations"]["outputs"]["locations"][0]["place"] = "不存在城"
        with self.assertRaises(ValueError):
            build_journey(bad_places)


if __name__ == "__main__":
    unittest.main(verbosity=2)
