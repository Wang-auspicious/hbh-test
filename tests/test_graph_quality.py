"""REQ-26 / AC-26: blind five-relation scoring and graph coverage audit tests."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from audit.graph_quality import (
    CORE_RELATIONS,
    assert_coverage,
    assert_graph_quality,
    audit_coverage,
    graph_quality,
)
from audit.sampling import (
    EVENT_COUNT,
    blind_label,
    freeze_sample,
    predictions_from_corpus,
    load_corpus,
)


class GraphQualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = load_corpus(ROOT)
        cls.frozen = freeze_sample(ROOT)
        cls.predictions = predictions_from_corpus(cls.corpus, cls.frozen)

    def blind_fixture(self, predictions):
        return {
            key: {
                "reviewer": "independent-graph-reviewer",
                "reason": "核对冻结事件原段与五类关系方向",
                **deepcopy(payload),
            }
            for key, payload in predictions.items()
        }

    def test_real_150_event_blind_sample_merges_five_relations(self):
        blind = self.blind_fixture(self.predictions)
        labeling = blind_label(self.frozen, blind, self.predictions)
        report = graph_quality(self.frozen, labeling, self.predictions)

        self.assertEqual(report["events"], EVENT_COUNT)
        self.assertEqual(report["events"], 150)
        self.assertEqual(list(report["core_relations"]), list(CORE_RELATIONS))
        self.assertEqual(set(report["per_type"]), set(CORE_RELATIONS))
        self.assertTrue(report["passed"])
        self.assertFalse(report["blocked"])
        self.assertEqual(report["blocked_items"], [])
        self.assertGreater(report["core"]["tp"], 0)
        self.assertEqual(report["core"]["micro_f1"], 1.0)
        self.assertEqual(report["merged"]["micro_f1"], 1.0)
        self.assertEqual(
            report["core"]["denominator"],
            2 * report["core"]["tp"]
            + report["core"]["fp"]
            + report["core"]["fn"],
        )
        self.assertEqual(
            sum(row["tp"] for row in report["per_type"].values()),
            report["core"]["tp"],
        )
        empty_classes = [
            name for name, row in report["per_type"].items()
            if row["tp"] == row["fp"] == row["fn"] == 0
        ]
        self.assertGreater(len(empty_classes), 0)
        for name in empty_classes:
            row = report["per_type"][name]
            self.assertEqual(row["precision"], "N/A")
            self.assertEqual(row["recall"], "N/A")
            self.assertEqual(row["f1"], "N/A")
        self.assertTrue(assert_graph_quality(report))

    def test_empty_merged_denominator_blocks_and_n_report_is_invalid(self):
        empty_predictions = {
            key: {"entities": [], "topics": [], "relations": []}
            for key in self.predictions
        }
        blind = self.blind_fixture(empty_predictions)
        labeling = blind_label(self.frozen, blind, empty_predictions)
        report = graph_quality(self.frozen, labeling, empty_predictions)

        self.assertFalse(report["passed"])
        self.assertTrue(report["blocked"])
        self.assertIn(
            "CORE_MICRO_F1_ZERO_DENOMINATOR", report["blocked_items"]
        )
        self.assertEqual(report["core"]["denominator"], 0)
        self.assertIsNone(report["core"]["micro_f1"])
        for row in report["per_type"].values():
            self.assertEqual(
                (row["tp"], row["fp"], row["fn"]), (0, 0, 0)
            )
            self.assertEqual(row["f1"], "N/A")
        with self.assertRaises(AssertionError) as blocked:
            assert_graph_quality(report)
        self.assertIn(
            "CORE_MICRO_F1_ZERO_DENOMINATOR", str(blocked.exception)
        )

        valid_blind = self.blind_fixture(self.predictions)
        valid_labeling = blind_label(
            self.frozen, valid_blind, self.predictions
        )
        valid = graph_quality(
            self.frozen, valid_labeling, self.predictions
        )
        mutated = deepcopy(valid)
        mutated["core"]["micro_f1"] = 0.5
        mutated["passed"] = True
        with self.assertRaises(AssertionError) as caught:
            assert_graph_quality(mutated)
        self.assertIn("GRAPH_QUALITY_INVALID", str(caught.exception))
        self.assertIn("MICRO_F1_MISMATCH", str(caught.exception))

        forged_class = deepcopy(valid)
        forged_class["per_type"]["WROTE_TO"]["f1"] = "N/A"
        with self.assertRaises(AssertionError) as class_error:
            assert_graph_quality(forged_class)
        self.assertIn(
            "CLASS_WROTE_TO_F1_MISMATCH", str(class_error.exception)
        )

    def test_real_coverage_audit_reports_directions_isolation_and_valleys(self):
        report = audit_coverage(ROOT)
        self.assertEqual(report["counts"]["nodes"], 5832)
        self.assertEqual(report["counts"]["edges"], 1811)
        self.assertEqual(report["direction"]["WROTE_TO"]["total"], 469)
        self.assertEqual(report["direction"]["WROTE_TO"]["accuracy"], 1.0)
        self.assertEqual(report["direction"]["GIFTED_ARTWORK"]["total"], 4)
        self.assertEqual(
            report["direction"]["GIFTED_ARTWORK"]["accuracy"], 1.0
        )
        self.assertEqual(report["taught"]["total"], 1)
        self.assertEqual(report["taught"]["rate"], 1.0)
        self.assertEqual(report["mourning"]["edges"], 1)
        self.assertGreater(report["mourning"]["missed_count"], 0)

        hbh = report["hbh_zero_edge"]
        self.assertEqual(hbh["total"], 448)
        self.assertEqual(hbh["zero_edge"], 261)
        self.assertAlmostEqual(hbh["rate"], 261 / 448, places=12)

        isolation = report["isolation"]
        self.assertEqual(set(isolation), {
            "events", "persons", "places", "artworks",
            "concepts", "organizations",
        })
        self.assertEqual(isolation["organizations"]["total"], 8)
        self.assertEqual(isolation["organizations"]["isolated"], 0)
        self.assertEqual(isolation["places"]["total"], 23)
        self.assertEqual(isolation["places"]["isolated"], 10)
        self.assertGreater(isolation["places"]["rate"], 0.05)

        valleys = report["valleys"]
        self.assertGreater(len(valleys), 0)
        years = {row["year"] for row in valleys}
        self.assertIn(1865, years)
        for row in valleys:
            self.assertGreaterEqual(row["events"], 10)
            self.assertLess(row["edge_per_event"], 0.5)
            self.assertEqual(
                row["edges"] / row["events"], row["edge_per_event"]
            )
            self.assertFalse(row["explained"])

        self.assertFalse(report["passed"])
        self.assertTrue(report["blocked"])
        self.assertIn("HBH_ZERO_EDGE_ABOVE_15", report["blocked_items"])
        self.assertIn("PLACES_ISOLATED_ABOVE_5", report["blocked_items"])
        self.assertIn(
            "VALLEY_EXPLANATION_MISSING", report["blocked_items"]
        )
        with self.assertRaises(AssertionError) as blocked:
            assert_coverage(report)
        self.assertIn("COVERAGE_BLOCKED", str(blocked.exception))

        forged = deepcopy(report)
        forged["passed"] = True
        forged["blocked"] = False
        forged["blocked_items"] = []
        forged["issues"] = []
        with self.assertRaises(AssertionError) as caught:
            assert_coverage(forged)
        self.assertIn("COVERAGE_INVALID", str(caught.exception))
        self.assertIn("BLOCKED_ITEMS_MISMATCH", str(caught.exception))

    def test_controlled_coverage_fixture_passes_and_mutation_is_rejected(self):
        graph = {
            "outputs": {
                "nodes": [
                    {"id": "ev1", "kind": "events", "label": "ev1",
                     "properties": {}},
                    {"id": "黄宾虹", "kind": "persons", "label": "黄宾虹",
                     "properties": {}},
                    {"id": "art1", "kind": "artworks", "label": "作品甲",
                     "properties": {}},
                    {"id": "place:杭州", "kind": "places", "label": "杭州",
                     "properties": {}},
                    {"id": "concept:笔墨", "kind": "concepts", "label": "笔墨",
                     "properties": {}},
                    {"id": "org:艺专", "kind": "organizations", "label": "艺专",
                     "properties": {}},
                ],
                "edges": [
                    {"id": "e1", "source": "黄宾虹", "target": "art1",
                     "type": "CREATED", "year": 1900, "event_id": "ev1",
                     "properties": {"direction": ["黄宾虹", "art1"]}},
                    {"id": "e2", "source": "ev1", "target": "concept:笔墨",
                     "type": "MENTIONS_CONCEPT", "year": 1900,
                     "event_id": "ev1",
                     "properties": {"direction": ["ev1", "concept:笔墨"]}},
                    {"id": "e3", "source": "ev1", "target": "org:艺专",
                     "type": "INVOLVES_ORG", "year": 1900, "event_id": "ev1",
                     "properties": {"direction": ["ev1", "org:艺专"]}},
                    {"id": "e4", "source": "黄宾虹", "target": "place:杭州",
                     "type": "TRAVELED_TO", "year": 1900, "event_id": "ev1",
                     "properties": {"direction": ["黄宾虹", "place:杭州"]}},
                ],
            }
        }
        events = {
            "outputs": {
                "events": [
                    {"event_id": "ev1", "year": 1900,
                     "source_type": "HBH自撰", "text": "作画并记游杭州。"},
                ],
            }
        }
        persons = {
            "outputs": {
                "persons": [
                    {"person_id": "黄宾虹", "standard_name": "黄宾虹",
                     "aliases": ["黄宾虹"], "bio_snippets": ["黄宾虹小传"]},
                ],
            }
        }
        tables = {
            "outputs": {"interactions": []},
        }
        creations = {"outputs": {"creations": []}}

        report = audit_coverage(
            ROOT,
            graph=graph,
            events=events,
            persons=persons,
            interactions=tables,
            creations=creations,
        )
        self.assertTrue(report["passed"])
        self.assertFalse(report["blocked"])
        self.assertEqual(report["blocked_items"], [])
        self.assertEqual(report["hbh_zero_edge"]["zero_edge"], 0)
        self.assertEqual(report["isolation"]["places"]["isolated"], 0)
        self.assertEqual(report["isolation"]["organizations"]["isolated"], 0)
        self.assertEqual(report["valleys"], [])
        self.assertEqual(
            report["direction"]["WROTE_TO"]["accuracy"], "N/A"
        )
        self.assertEqual(report["taught"]["rate"], "N/A")
        self.assertTrue(assert_coverage(report))

        mutated = deepcopy(report)
        mutated["isolation"]["places"]["isolated"] = 1
        mutated["isolation"]["places"]["rate"] = 1.0
        with self.assertRaises(AssertionError) as caught:
            assert_coverage(mutated)
        self.assertIn("COVERAGE_INVALID", str(caught.exception))
        self.assertIn("BLOCKED_ITEMS_MISMATCH", str(caught.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
