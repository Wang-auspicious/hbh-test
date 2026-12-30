"""REQ-08 / REQ-26: independent person-recall and saturation tests."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from audit.person_recall import (
    CONTEXT_PATTERNS,
    RECALL_MIN,
    SATURATION_LAST3_MAX,
    SATURATION_PARTS,
    TEXT_SAMPLE_COUNT,
    compare_blind,
    context_recall,
    person_recall,
    saturation,
    surname_diff,
    validate_compare_blind,
    validate_context_recall,
    validate_person_recall,
    validate_saturation,
    validate_surname_diff,
)
from audit.sampling import freeze_sample


class PersonRecallTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recall = person_recall(ROOT)
        cls.surnames = surname_diff(ROOT)
        cls.contexts = context_recall(ROOT)
        cls.saturation = saturation(ROOT)
        cls.blind = compare_blind(ROOT)

    def assert_invalid_code(self, validator, report, expected):
        with self.assertRaises(AssertionError) as caught:
            validator(report)
        self.assertIsInstance(caught.exception, AssertionError)
        self.assertIn(expected, str(caught.exception))

    def test_person_recall_covers_lifespan_annotations_above_95_percent(self):
        report = self.recall
        self.assertGreater(report["event_count"], 0)
        self.assertGreater(report["gold_count"], 0)
        self.assertGreaterEqual(report["coverage"], RECALL_MIN)
        self.assertEqual(report["threshold"], RECALL_MIN)
        self.assertEqual(
            report["matched_count"] + len(report["unmatched"]),
            report["gold_count"],
        )
        self.assertAlmostEqual(
            report["coverage"],
            report["matched_count"] / report["gold_count"],
        )
        self.assertTrue(report["passed"])
        self.assertEqual(report["blocked_items"], [])
        self.assertTrue(validate_person_recall(report))

        for record in report["records"]:
            self.assertTrue(1750 <= record["birth_year"] <= 1950)
            self.assertLess(record["birth_year"], record["death_year"])
            self.assertLess(record["death_year"], record["birth_year"] + 110)
            self.assertIsInstance(record["canonical_name"], str)
        for record in report["invalid_range_records"]:
            self.assertFalse(record["valid_range"])
        for name in report["unmatched"]:
            self.assertNotIn(name, report["matched"])
        for record in report["unmatched_records"]:
            self.assertIn(record["canonical_name"], report["unmatched"])

    def test_surname_difference_is_exhaustive_and_attributed(self):
        report = self.surnames
        uncovered = report["uncovered"]
        self.assertGreater(report["candidate_total"], 0)
        self.assertEqual(report["candidate_total"], len(uncovered))
        names = [row["candidate"] for row in uncovered]
        self.assertEqual(len(names), len(set(names)))
        for row in uncovered:
            self.assertIn(len(row["candidate"]), (2, 3, 4))
            self.assertGreaterEqual(row["count"], 5)
        self.assertEqual(
            report["high_confidence_count"],
            len(report["high_confidence"]),
        )
        for row in report["high_confidence"]:
            self.assertTrue(row["attribution"])
            self.assertTrue(row["evidence"])
            self.assertIn(
                row["candidate"],
                set(names),
            )
        expected_unresolved = [
            row for row in report["high_confidence"]
            if row["needs_vocabulary_update"]
        ]
        self.assertEqual(report["unresolved"], expected_unresolved)
        self.assertEqual(report["unresolved_count"], len(expected_unresolved))
        self.assertTrue(validate_surname_diff(report))

    def test_context_recall_runs_four_independent_families(self):
        report = self.contexts
        self.assertEqual(
            report["families"], sorted(CONTEXT_PATTERNS)
        )
        self.assertEqual(len(report["by_class"]), 4)
        for family in CONTEXT_PATTERNS:
            row = report["by_class"][family]
            self.assertEqual(row["match_count"], len(row["matched"]))
            self.assertEqual(
                row["unmatched_count"], len(row["unmatched"])
            )
            self.assertGreaterEqual(row["occurrence_count"], 0)
            self.assertFalse(set(row["matched"]) & set(row["unmatched"]))
        self.assertEqual(
            report["multi_class_unmatched_count"],
            len(report["multi_class_unmatched"]),
        )
        self.assertEqual(
            len(report["multi_class_details"]),
            len(report["multi_class_unmatched"]),
        )
        for detail in report["multi_class_details"]:
            self.assertGreaterEqual(len(detail["families"]), 2)
            self.assertTrue(detail["evidence"])
            self.assertTrue(detail["processed"])
            self.assertIn(detail["status"], (
                "attributed_noise", "vocabulary_gap",
            ))
        self.assertEqual(report["unprocessed_count"], 0)
        self.assertEqual(report["multi_class_unprocessed"], [])
        self.assertTrue(report["passed"])
        self.assertTrue(validate_context_recall(report))

    def test_saturation_uses_twenty_segments_and_last_three_below_five(self):
        report = self.saturation
        self.assertEqual(report["parts"], SATURATION_PARTS)
        self.assertEqual(len(report["segments"]), SATURATION_PARTS)
        self.assertEqual(len(report["cumulative"]), SATURATION_PARTS)
        self.assertEqual(len(report["last3_new_counts"]), 3)
        self.assertLess(report["last3_mean"], SATURATION_LAST3_MAX)
        self.assertEqual(
            report["last3_mean"],
            sum(report["last3_new_counts"]) / 3.0,
        )
        self.assertTrue(report["passed"])
        self.assertEqual(report["blocked_items"], [])
        self.assertGreater(report["total_persons"], 0)

        running = 0
        for segment in report["segments"]:
            self.assertEqual(segment["new_count"], len(segment["new_persons"]))
            self.assertEqual(len(set(segment["new_persons"])), segment["new_count"])
            running += segment["new_count"]
            self.assertEqual(segment["cumulative_count"], running)
        self.assertEqual(report["total_persons"], running)
        self.assertTrue(validate_saturation(report))

    def test_compare_blind_uses_frozen_30_texts_without_manual_fabrication(self):
        report = self.blind
        frozen = freeze_sample(ROOT)
        self.assertEqual(report["expected_count"], TEXT_SAMPLE_COUNT)
        self.assertEqual(report["count"], TEXT_SAMPLE_COUNT)
        self.assertEqual(report["seed"], 42)
        self.assertEqual(report["sample_digest"], frozen["digest"])
        self.assertEqual(report["manual_labeled"], 0)
        records = report["records"]
        self.assertEqual(len(records), TEXT_SAMPLE_COUNT)
        self.assertEqual(
            [row["sample_key"] for row in records],
            [row["sample_key"] for row in frozen["texts"]],
        )
        keys = [row["sample_key"] for row in records]
        self.assertEqual(len(keys), len(set(keys)))
        for row in records:
            self.assertGreaterEqual(row["length"], 50)
            self.assertEqual(row["length"], len(row["raw_text"].strip()))
            self.assertIsNone(row["manual_persons"])
            self.assertEqual(row["review_status"], "pending_human_review")
            independent = set(row["independent_persons"])
            predicted = set(row["predicted_persons"])
            self.assertEqual(
                row["missing_from_prediction"],
                sorted(independent - predicted),
            )
            self.assertEqual(
                row["predicted_only"],
                sorted(predicted - independent),
            )
            self.assertEqual(
                row["differences"],
                sorted(independent ^ predicted),
            )
        self.assertTrue(report["passed"])
        self.assertEqual(report["blocked_items"], [])
        self.assertTrue(validate_compare_blind(report))

    def test_mutated_outputs_are_rejected_by_independent_validators(self):
        bad_recall = deepcopy(self.recall)
        bad_recall["coverage"] = 0.5
        bad_recall["matched_count"] = 0
        self.assert_invalid_code(
            validate_person_recall, bad_recall, "PERSON_RECALL_INVALID"
        )

        bad_surnames = deepcopy(self.surnames)
        bad_surnames["candidate_total"] += 1
        self.assert_invalid_code(
            validate_surname_diff, bad_surnames, "SURNAME_DIFF_INVALID"
        )

        bad_contexts = deepcopy(self.contexts)
        if bad_contexts["multi_class_details"]:
            bad_contexts["multi_class_details"][0]["evidence"] = ""
        self.assert_invalid_code(
            validate_context_recall, bad_contexts, "CONTEXT_RECALL_INVALID"
        )

        bad_saturation = deepcopy(self.saturation)
        bad_saturation["last3_mean"] = 9.0
        self.assert_invalid_code(
            validate_saturation, bad_saturation, "SATURATION_INVALID"
        )

        bad_blind = deepcopy(self.blind)
        bad_blind["records"][0]["differences"] = ["mutated"]
        self.assert_invalid_code(
            validate_compare_blind, bad_blind, "COMPARE_BLIND_INVALID"
        )

        bad_threshold = deepcopy(self.recall)
        bad_threshold["threshold"] = 0.5
        self.assert_invalid_code(
            validate_person_recall, bad_threshold, "PERSON_RECALL_INVALID"
        )


if __name__ == "__main__":
    unittest.main()
