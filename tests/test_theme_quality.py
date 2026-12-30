"""AC-26: independent theme false-positive, interaction share and prior scan tests."""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from audit.theme_quality import (
    FALSE_POSITIVE_RATE_MAX,
    OTHER_INTERACTION_RATIO_MAX,
    PRIOR_PATTERNS,
    SEVEN_THEMES,
    ThemeQualityError,
    assert_priors,
    assert_theme_quality,
    scan_priors,
    theme_quality,
)


def read_json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8-sig"))


class ThemeQualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.topics_doc = read_json("data/hbh_topics.json")
        cls.interactions_doc = read_json("data/hbh_interactions.json")
        cls.topics_rows = cls.topics_doc["outputs"]["topics"]
        cls.interaction_rows = cls.interactions_doc["outputs"]["interactions"]
        cls.report = theme_quality(
            ROOT, topics=cls.topics_doc, interactions=cls.interactions_doc
        )
        cls.priors = scan_priors(ROOT, topics=cls.topics_doc)

    def test_real_seven_theme_false_positives_match_independent_counts(self):
        self.assertTrue(self.report["passed"])
        self.assertEqual(self.report["issues"], [])
        self.assertEqual(set(self.report["themes"]), set(SEVEN_THEMES))
        self.assertEqual(
            self.report["thresholds"]["false_positive_rate_max"],
            FALSE_POSITIVE_RATE_MAX,
        )
        self.assertLessEqual(FALSE_POSITIVE_RATE_MAX, 0.05)

        negative_text = (
            "民国三年，学校学堂学院学生，石函百函函谷，"
            "杂志报纸，西藏，笔意。"
        )
        for name in SEVEN_THEMES:
            item = self.report["themes"][name]
            predicted = [
                row for row in self.topics_rows if name in row["topics"]
            ]
            self.assertGreater(item["hits"], 0)
            self.assertEqual(item["hits"], len(predicted))
            self.assertEqual(item["false_positives"], 0)
            self.assertEqual(item["fp_rate"], 0.0)
            self.assertLessEqual(item["fp_rate"], 0.05)
            self.assertTrue(item["passed"])
            self.assertEqual(item["directed_negative_false_positives"], 0)
            self.assertEqual(item["false_positive_events"], [])
            for row in predicted:
                self.assertNotIn(negative_text, row["text"])

    def test_real_interaction_other_share_and_type_counts(self):
        other = self.report["other_interactions"]
        counts = Counter(row["type"] for row in self.interaction_rows)
        self.assertEqual(other["total"], len(self.interaction_rows))
        self.assertEqual(other["other"], counts.get("其他", 0))
        self.assertEqual(other["by_type"], dict(sorted(counts.items())))
        expected_ratio = counts.get("其他", 0) / len(self.interaction_rows)
        self.assertAlmostEqual(other["other_ratio"], expected_ratio)
        self.assertLessEqual(other["other_ratio"], OTHER_INTERACTION_RATIO_MAX)
        self.assertEqual(OTHER_INTERACTION_RATIO_MAX, 0.15)
        self.assertTrue(other["passed"])

    def test_scan_priors_finds_buddhist_poetry_birthday_and_relief(self):
        self.assertTrue(self.priors["passed"])
        self.assertEqual(self.priors["issues"], [])
        self.assertEqual(
            set(self.priors["priors"]), set(PRIOR_PATTERNS)
        )
        for requested in ("佛禅意境", "诗文唱和", "寿辰贺画", "赈灾义卖"):
            self.assertIn(requested, self.priors["priors"])
            item = self.priors["priors"][requested]
            self.assertTrue(item["registered"])
            self.assertGreater(item["candidates"], 0)
            self.assertGreater(item["predicted"], 0)
            self.assertTrue(item["high_frequency"])
            self.assertEqual(
                item["missed"],
                item["candidates"] - item["candidate_predicted"],
            )
            self.assertIn(requested, self.priors["registered_topics"])

    def test_negative_mutated_topics_and_interactions_raise_assertion(self):
        mutated_topics = deepcopy(self.topics_doc)
        negative_text = (
            "民国三年，学校学堂学院学生，石函百函函谷，"
            "杂志报纸，西藏，笔意。"
        )
        for row in mutated_topics["outputs"]["topics"]:
            if set(row["topics"]) & set(SEVEN_THEMES):
                row["text"] = negative_text
        with self.assertRaises(AssertionError) as caught:
            assert_theme_quality(
                ROOT,
                topics=mutated_topics,
                interactions=self.interactions_doc,
            )
        message = str(caught.exception)
        for name in SEVEN_THEMES:
            self.assertIn(f"FALSE_POSITIVE_RATE_EXCEEDED:{name}", message)

        mutated_interactions = deepcopy(self.interactions_doc)
        for index, row in enumerate(
            mutated_interactions["outputs"]["interactions"]
        ):
            if index % 3 == 0:
                row["type"] = "其他"
        with self.assertRaises(AssertionError) as ratio_error:
            assert_theme_quality(
                ROOT,
                topics=self.topics_doc,
                interactions=mutated_interactions,
            )
        self.assertIn(
            "OTHER_INTERACTION_RATIO_EXCEEDED", str(ratio_error.exception)
        )

    def test_negative_mutated_topic_coexist_and_missing_prior_label_raise(self):
        coexisting = deepcopy(self.topics_doc)
        target = next(
            row for row in coexisting["outputs"]["topics"]
            if set(row["topics"]) & set(SEVEN_THEMES)
        )
        target["topics"] = target["topics"] + ["其他"]
        with self.assertRaises(AssertionError) as caught:
            assert_theme_quality(
                ROOT, topics=coexisting, interactions=self.interactions_doc
            )
        self.assertIn("TOPIC_OTHER_COEXISTS", str(caught.exception))

        missing_prior = deepcopy(self.topics_doc)
        for row in missing_prior["outputs"]["topics"]:
            if "佛禅意境" in row["topics"]:
                row["topics"] = ["其他"]
        with self.assertRaises(AssertionError) as prior_error:
            assert_priors(ROOT, topics=missing_prior)
        self.assertIn(
            "PRIOR_TOPIC_UNREGISTERED:佛禅意境",
            str(prior_error.exception),
        )

    def test_invalid_input_tables_raise_stable_codes(self):
        with self.assertRaises(ThemeQualityError) as topics_error:
            theme_quality(
                ROOT,
                topics=[],
                interactions=self.interactions_doc,
            )
        self.assertEqual(topics_error.exception.code, "INVALID_TOPICS")
        with self.assertRaises(ThemeQualityError) as interactions_error:
            theme_quality(
                ROOT,
                topics=self.topics_doc,
                interactions=[{"type": None}],
            )
        self.assertEqual(
            interactions_error.exception.code, "INVALID_INTERACTIONS"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
