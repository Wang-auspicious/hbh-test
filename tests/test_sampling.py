"""REQ-26 / AC-26: frozen sampling, blind adjudication and gold blocking tests."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from audit.sampling import (
    AdjudicationError,
    EVENT_COUNT,
    MissingAdjudication,
    SEED,
    SampleIntegrityError,
    TEXT_COUNT,
    assert_gold,
    assert_reproducible,
    blind_label,
    evaluate_gold,
    freeze_sample,
    load_corpus,
    predictions_from_corpus,
    validate_sample,
)


class SamplingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = load_corpus(ROOT)
        cls.frozen = freeze_sample(ROOT)

    def blind_fixture(self, predictions):
        return {
            key: {
                "reviewer": "independent-reviewer",
                "reason": "核对冻结原段页界与上下文",
                **deepcopy(payload),
            }
            for key, payload in predictions.items()
        }

    def test_freeze_real_batch_is_reproducible_and_withholds_predictions(self):
        frozen = self.frozen
        self.assertEqual(frozen["seed"], SEED)
        self.assertEqual(frozen["counts"], {
            "texts": TEXT_COUNT,
            "events": EVENT_COUNT,
        })
        self.assertEqual(len(frozen["texts"]), 30)
        self.assertEqual(len(frozen["events"]), 150)
        self.assertTrue(frozen["frozen"])
        self.assertEqual(validate_sample(frozen, ROOT), [])
        self.assertTrue(assert_reproducible(frozen, ROOT))

        repeated = freeze_sample(ROOT)
        self.assertEqual(repeated["digest"], frozen["digest"])
        self.assertEqual(
            [row["sample_key"] for row in repeated["texts"]],
            [row["sample_key"] for row in frozen["texts"]],
        )
        self.assertEqual(
            [row["sample_key"] for row in repeated["events"]],
            [row["sample_key"] for row in frozen["events"]],
        )

        keys = [row["sample_key"] for row in frozen["texts"]]
        keys.extend(row["sample_key"] for row in frozen["events"])
        self.assertEqual(len(keys), len(set(keys)))
        for row in frozen["texts"]:
            self.assertGreaterEqual(row["length"], 50)
            self.assertGreaterEqual(len(row["text"].strip()), 50)
            self.assertNotIn("predictions", row)
            self.assertNotIn("predicted_relations", row)
        for row in frozen["events"]:
            self.assertEqual(row["sample_key"], f"event:{row['event_id']}")
            self.assertNotIn("predictions", row)
            self.assertNotIn("predicted_relations", row)

        predictions = predictions_from_corpus(self.corpus, frozen)
        zero_edge = [
            row for row in frozen["events"]
            if not predictions[row["sample_key"]]["relations"]
        ]
        self.assertGreater(len(zero_edge), 0)

    def test_frozen_seed_criteria_and_counts_cannot_change(self):
        with self.assertRaises(SampleIntegrityError) as seed_error:
            freeze_sample(ROOT, seed=41)
        self.assertEqual(seed_error.exception.code, "SEED_FIXED")

        with self.assertRaises(SampleIntegrityError) as criteria_error:
            freeze_sample(ROOT, criteria={"text_count": 29})
        self.assertEqual(
            criteria_error.exception.code, "FROZEN_CRITERIA_MISMATCH"
        )

        with self.assertRaises(SampleIntegrityError) as count_error:
            freeze_sample(ROOT, n={"texts": 30, "events": 149})
        self.assertEqual(
            count_error.exception.code, "FROZEN_COUNTS_MISMATCH"
        )

    def test_mutated_frozen_output_is_caught_by_reproducibility_validator(self):
        mutated = deepcopy(self.frozen)
        mutated["events"][0]["event_id"] = "para_0:forged"
        mutated["events"][0]["sample_key"] = "event:para_0:forged"
        with self.assertRaises(AssertionError) as caught:
            assert_reproducible(mutated, ROOT)
        message = str(caught.exception)
        self.assertIn("SAMPLE_INTEGRITY", message)
        self.assertIn("DIGEST_MISMATCH", message)

        mutated_digest = deepcopy(self.frozen)
        mutated_digest["digest"] = "0" * 64
        with self.assertRaises(AssertionError) as digest_error:
            assert_reproducible(mutated_digest, ROOT)
        self.assertIn(
            "DIGEST_MISMATCH", str(digest_error.exception)
        )

    def test_blind_label_seals_labels_and_rejects_prediction_leak(self):
        predictions = predictions_from_corpus(self.corpus, self.frozen)
        blind = self.blind_fixture(predictions)
        first_key = self.frozen["events"][0]["sample_key"]
        blind[first_key]["predicted_relations"] = []
        with self.assertRaises(AdjudicationError) as leaked:
            blind_label(self.frozen, blind, predictions)
        self.assertEqual(leaked.exception.code, "BLIND_LABEL_LEAK")

        clean_blind = self.blind_fixture(predictions)
        result = blind_label(self.frozen, clean_blind, predictions)
        self.assertTrue(result["passed"])
        self.assertFalse(result["blocked"])
        self.assertEqual(result["disagreements"], [])
        self.assertEqual(len(result["gold"]), 180)
        self.assertTrue(result["sealed_blind_digest"])
        event_key = self.frozen["events"][0]["sample_key"]
        event_gold = result["gold"][event_key]
        self.assertEqual(event_gold["page_range"], {
            "start": self.frozen["events"][0]["page_start"],
            "end": self.frozen["events"][0]["page_end"],
        })
        self.assertIn("adjudicated", event_gold)

    def test_missing_or_nonindependent_adjudication_blocks_gold(self):
        predictions = predictions_from_corpus(self.corpus, self.frozen)
        blind = self.blind_fixture(predictions)
        target_key = next(
            row["sample_key"] for row in self.frozen["events"]
            if predictions[row["sample_key"]]["relations"]
        )
        changed_predictions = deepcopy(predictions)
        changed_predictions[target_key]["relations"] = []

        with self.assertRaises(MissingAdjudication) as missing:
            blind_label(self.frozen, blind, changed_predictions)
        self.assertEqual(missing.exception.code, "MISSING_ADJUDICATION")
        self.assertIn(target_key, str(missing.exception))

        same_reviewer = {
            target_key: {
                "adjudicator": "independent-reviewer",
                "reason": "试图由原盲标者自裁",
                "decision": blind[target_key],
            }
        }
        with self.assertRaises(MissingAdjudication) as not_independent:
            blind_label(
                self.frozen, blind, changed_predictions, same_reviewer
            )
        self.assertEqual(
            not_independent.exception.code,
            "ADJUDICATOR_NOT_INDEPENDENT",
        )

        valid_adjudication = {
            target_key: {
                "adjudicator": "second-independent-reviewer",
                "reason": "依据原段核实该关系确实存在",
                "decision": {
                    "entities": blind[target_key]["entities"],
                    "topics": blind[target_key]["topics"],
                    "relations": blind[target_key]["relations"],
                },
            }
        }
        resolved = blind_label(
            self.frozen, blind, changed_predictions, valid_adjudication
        )
        self.assertEqual(resolved["disagreements"], [target_key])
        self.assertEqual(resolved["counts"]["disagreements"], 1)
        self.assertEqual(resolved["counts"]["adjudicated"], 1)
        record = resolved["gold"][target_key]
        self.assertTrue(record["adjudicated"])
        self.assertEqual(record["status"], "adjudicated")
        self.assertEqual(
            record["adjudicator"], "second-independent-reviewer"
        )
        self.assertIn("原段", record["adjudication_reason"])

    def test_evaluate_gold_reports_core_micro_f1_and_empty_class_na(self):
        predictions = predictions_from_corpus(self.corpus, self.frozen)
        blind = self.blind_fixture(predictions)
        labeling = blind_label(self.frozen, blind, predictions)
        report = evaluate_gold(self.frozen, labeling, predictions)
        self.assertTrue(report["passed"])
        self.assertFalse(report["blocked"])
        self.assertEqual(report["blocked_items"], [])
        self.assertGreater(report["core"]["tp"], 0)
        self.assertEqual(report["core"]["micro_f1"], 1.0)
        self.assertTrue(assert_gold(report))
        empty_classes = [
            row for row in report["core"]["per_type"].values()
            if row["tp"] == row["fp"] == row["fn"] == 0
        ]
        self.assertGreater(len(empty_classes), 0)
        for row in empty_classes:
            self.assertEqual(row["precision"], "N/A")
            self.assertEqual(row["recall"], "N/A")
            self.assertEqual(row["f1"], "N/A")

    def test_evaluate_gold_blocks_zero_denominator_and_missing_gold(self):
        predictions = predictions_from_corpus(self.corpus, self.frozen)
        empty_predictions = {
            key: {"entities": [], "topics": [], "relations": []}
            for key in predictions
        }
        empty_blind = self.blind_fixture(empty_predictions)
        labeling = blind_label(
            self.frozen, empty_blind, empty_predictions
        )
        report = evaluate_gold(self.frozen, labeling, empty_predictions)
        self.assertFalse(report["passed"])
        self.assertTrue(report["blocked"])
        self.assertIn(
            "CORE_MICRO_F1_ZERO_DENOMINATOR", report["blocked_items"]
        )
        self.assertIsNone(report["core"]["micro_f1"])
        for row in report["core"]["per_type"].values():
            self.assertEqual(row["precision"], "N/A")
            self.assertEqual(row["recall"], "N/A")
            self.assertEqual(row["f1"], "N/A")
        with self.assertRaises(AssertionError) as blocked:
            assert_gold(report)
        self.assertIn(
            "CORE_MICRO_F1_ZERO_DENOMINATOR", str(blocked.exception)
        )

        complete_predictions = predictions_from_corpus(
            self.corpus, self.frozen
        )
        complete_blind = self.blind_fixture(complete_predictions)
        complete_labeling = blind_label(
            self.frozen, complete_blind, complete_predictions
        )
        missing_key = self.frozen["texts"][0]["sample_key"]
        del complete_labeling["gold"][missing_key]
        missing_report = evaluate_gold(
            self.frozen, complete_labeling, complete_predictions
        )
        self.assertFalse(missing_report["passed"])
        self.assertIn("MISSING_GOLD", missing_report["blocked_items"])
        with self.assertRaises(AssertionError) as missing_error:
            assert_gold(missing_report)
        self.assertIn("MISSING_GOLD", str(missing_error.exception))


if __name__ == "__main__":
    unittest.main()
