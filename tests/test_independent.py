"""AC-26: independent gold aggregation, display precheck and restore audit."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from audit import graph_quality, independent, sampling
from pipeline.build import activate, build


class A(unittest.TestCase):
    def gold(self):
        """A.gold"""
        display = independent.precheck_display(ROOT)
        self.assertTrue(display["passed"])
        self.assertEqual(display["views"], 6)
        self.assertEqual(display["scripts"], 6)
        self.assertEqual(display["txt"], 2)
        self.assertGreater(display["quotes"], 0)
        self.assertGreater(display["evidence_items"], 0)
        self.assertIn("indexes/retrieval.json", display["files"])
        for rel in (*independent.TWO_TXT, *(
                path for _, path in independent.JS_OUTPUTS.values())):
            self.assertIn(rel, display["files"])
            self.assertEqual(
                display["files"][rel],
                sha256((ROOT / rel).read_bytes()).hexdigest(),
                rel,
            )

        sources = independent.load_display_sources(ROOT)
        bundle, js_values = independent.load_display_outputs(ROOT)
        version = independent.validate_display_sources(sources, ROOT)
        independent.validate_display_bundle(bundle, sources, version)
        independent.validate_display_js(js_values, sources, version)
        independent.validate_display_conservation(sources, ROOT)
        independent.validate_display_quotes(sources["brush"], ROOT)
        independent.validate_index_manifest(ROOT)

        bad_bundle = deepcopy(bundle)
        bad_bundle["views"].pop("journey")
        with self.assertRaisesRegex(
                AssertionError, "VIEWS_BUNDLE_SIX_VIEWS_REQUIRED"):
            independent.validate_display_bundle(bad_bundle, sources, version)

        bad_brush = deepcopy(sources["brush"])
        bad_brush["quotes"][0]["quote"] = "伪造引文"
        with self.assertRaisesRegex(
                AssertionError, "BRUSH_QUOTE_NOT_ON_LINE"):
            independent.validate_display_quotes(bad_brush, ROOT)

        bad_js = deepcopy(js_values)
        bad_js["overview"] = deepcopy(sources["overview"])
        bad_js["overview"]["meta"]["metrics"]["persons"] += 1
        with self.assertRaisesRegex(AssertionError, "JS_PAYLOAD_MISMATCH"):
            independent.validate_display_js(bad_js, sources, version)

        with self.assertRaisesRegex(
                AssertionError, "JS_MULTIPLE_GLOBAL_ASSIGNMENTS"):
            independent.parse_js_text(
                "globalThis.X = {};\nglobalThis.X = {};\n", "X"
            )
        with self.assertRaisesRegex(AssertionError, "MISSING_FILE"):
            independent.precheck_display(
                ROOT / "__missing_independent_probe__"
            )

        corpus = sampling.load_corpus(ROOT)
        sample = sampling.freeze_sample(ROOT)
        self.assertEqual(sampling.validate_sample(sample, ROOT), [])
        self.assertTrue(sampling.assert_reproducible(sample, ROOT))
        predictions = sampling.predictions_from_corpus(corpus, sample)
        blind = {
            key: {
                "reviewer": "independent-audit-reviewer",
                "reason": "依据冻结原段页界逐项核对实体、主题与关系方向",
                "entities": deepcopy(payload["entities"]),
                "topics": deepcopy(payload["topics"]),
                "relations": deepcopy(payload["relations"]),
            }
            for key, payload in predictions.items()
        }
        labeling = sampling.blind_label(sample, blind, predictions)
        self.assertEqual(labeling["disagreements"], [])
        self.assertEqual(len(labeling["gold"]), 180)

        empty_predictions = {
            key: {"entities": [], "topics": [], "relations": []}
            for key in predictions
        }
        empty_blind = {
            key: {
                "reviewer": "independent-audit-reviewer",
                "reason": "核对零边与空标签边界",
                "entities": [],
                "topics": [],
                "relations": [],
            }
            for key in predictions
        }
        empty_labeling = sampling.blind_label(
            sample, empty_blind, empty_predictions
        )
        empty_report = independent.evaluate_gold(
            sample, empty_labeling, empty_predictions
        )
        self.assertFalse(empty_report["passed"])
        self.assertIn(
            "CORE_MICRO_F1_ZERO_DENOMINATOR",
            empty_report["blocked_items"],
        )
        self.assertIsNone(empty_report["core"]["micro_f1"])
        for row in empty_report["core"]["per_type"].values():
            self.assertEqual(row["precision"], "N/A")
            self.assertEqual(row["recall"], "N/A")
            self.assertEqual(row["f1"], "N/A")
        with self.assertRaisesRegex(
                AssertionError, "CORE_MICRO_F1_ZERO_DENOMINATOR"):
            independent.assert_gold(empty_report)

        missing_report = independent.evaluate_gold(
            sample, {"gold": {}}, predictions
        )
        self.assertFalse(missing_report["passed"])
        self.assertIn("MISSING_GOLD", missing_report["blocked_items"])
        with self.assertRaisesRegex(AssertionError, "MISSING_GOLD"):
            independent.assert_gold(missing_report)

        changed_predictions = deepcopy(predictions)
        target_key = next(
            key for key, payload in changed_predictions.items()
            if payload["relations"]
        )
        changed_predictions[target_key]["relations"] = []
        adjudication = {
            target_key: {
                "adjudicator": "second-independent-auditor",
                "reason": "回查冻结原段确认该关系有据存在",
                "decision": {
                    "entities": deepcopy(blind[target_key]["entities"]),
                    "topics": deepcopy(blind[target_key]["topics"]),
                    "relations": deepcopy(blind[target_key]["relations"]),
                },
            }
        }
        resolved = sampling.blind_label(
            sample, blind, changed_predictions, adjudication
        )
        self.assertEqual(resolved["disagreements"], [target_key])
        self.assertEqual(resolved["counts"]["adjudicated"], 1)
        resolved_lock = independent.lock_gold(
            sample, resolved, changed_predictions
        )
        self.assertTrue(independent.validate_gold_lock(resolved_lock))
        self.assertEqual(resolved_lock["disagreements"], [target_key])
        self.assertTrue(resolved_lock["gold"][target_key]["adjudicated"])
        self.assertNotEqual(
            resolved_lock["gold"][target_key]["reviewer"],
            resolved_lock["gold"][target_key]["adjudicator"],
        )
        bad_resolved_lock = deepcopy(resolved_lock)
        bad_resolved_lock["gold"][target_key]["adjudicator"] = (
            bad_resolved_lock["gold"][target_key]["reviewer"]
        )
        with self.assertRaisesRegex(
                AssertionError, "GOLD_LOCK_INVALID"):
            independent.validate_gold_lock(bad_resolved_lock)

        report = independent.evaluate_gold(
            ROOT, labeling, predictions, sample=sample
        )
        self.assertEqual(report["schema"], "independent-gold-v1")
        self.assertEqual(report["seed"], 42)
        self.assertEqual(report["sample_digest"], sample["digest"])

        integrity = report["integrity"]
        self.assertTrue(integrity["evaluated"])
        self.assertTrue(integrity["passed"])
        self.assertGreater(integrity["scanned_files"], 0)
        self.assertEqual(len(integrity["counts"]), 38)
        self.assertEqual(
            set(integrity["groups"]),
            {f"G{i:02d}" for i in range(1, 11)},
        )
        for item, count in integrity["counts"].items():
            self.assertEqual(count, 0, item)
        for group, payload in integrity["groups"].items():
            self.assertEqual(payload["total"], 0, group)
            self.assertTrue(payload["passed"], group)

        orthogonal = report["orthogonal"]
        recall = orthogonal["person_recall"]
        self.assertTrue(recall["passed"])
        self.assertGreater(recall["gold_count"], 0)
        self.assertGreaterEqual(recall["coverage"], 0.95)
        self.assertEqual(
            recall["matched_count"] + len(recall["unmatched"]),
            recall["gold_count"],
        )
        surnames = orthogonal["surname_diff"]
        self.assertEqual(
            surnames["candidate_total"], len(surnames["uncovered"])
        )
        self.assertEqual(
            surnames["unresolved_count"], len(surnames["unresolved"])
        )
        if surnames["unresolved_count"]:
            self.assertIn("SURNAME_UNRESOLVED", report["blocked_items"])
        for row in surnames["high_confidence"]:
            self.assertTrue(row["attribution"])
            self.assertTrue(row["evidence"])
        contexts = orthogonal["context_recall"]
        self.assertEqual(len(contexts["by_class"]), 4)
        self.assertEqual(contexts["unprocessed_count"], 0)
        saturation = orthogonal["saturation"]
        self.assertEqual(len(saturation["segments"]), 20)
        self.assertLess(saturation["last3_mean"], 5)
        self.assertEqual(len(saturation["last3_new_counts"]), 3)
        blind_report = orthogonal["compare_blind"]
        self.assertEqual(blind_report["count"], 30)
        self.assertEqual(blind_report["seed"], 42)
        self.assertEqual(blind_report["sample_digest"], sample["digest"])
        self.assertEqual(blind_report["manual_labeled"], 0)
        themes = orthogonal["themes"]
        self.assertTrue(themes["passed"])
        self.assertEqual(len(themes["themes"]), 7)
        for payload in themes["themes"].values():
            self.assertLessEqual(payload["fp_rate"], 0.05)
            self.assertTrue(payload["passed"])
        self.assertLessEqual(
            themes["other_interactions"]["other_ratio"], 0.15
        )
        priors = orthogonal["priors"]
        self.assertTrue(priors["passed"])
        for requested in ("佛禅意境", "诗文唱和", "寿辰贺画", "赈灾义卖"):
            self.assertTrue(priors["priors"][requested]["registered"])

        relations = report["relations"]
        self.assertEqual(relations["events"], 150)
        self.assertTrue(relations["passed"])
        self.assertEqual(relations["blocked_items"], [])
        self.assertGreater(relations["core"]["tp"], 0)
        self.assertEqual(relations["core"]["micro_f1"], 1.0)
        for row in relations["per_type"].values():
            if row["tp"] == row["fp"] == row["fn"] == 0:
                self.assertEqual(row["f1"], "N/A")
        self.assertTrue(graph_quality.assert_graph_quality(relations))
        mutated_relations = deepcopy(relations)
        mutated_relations["core"]["micro_f1"] = 0.5
        mutated_relations["passed"] = True
        with self.assertRaisesRegex(
                AssertionError, "GRAPH_QUALITY_INVALID"):
            graph_quality.assert_graph_quality(mutated_relations)

        coverage = report["coverage"]
        self.assertFalse(coverage["passed"])
        self.assertTrue(coverage["blocked"])
        self.assertIn("HBH_ZERO_EDGE_ABOVE_15", coverage["blocked_items"])
        self.assertIn("PLACES_ISOLATED_ABOVE_5", coverage["blocked_items"])
        self.assertIn(
            "VALLEY_EXPLANATION_MISSING", coverage["blocked_items"]
        )
        self.assertEqual(
            coverage["isolation"]["organizations"]["isolated"], 0
        )
        self.assertGreater(
            coverage["isolation"]["places"]["rate"], 0.05
        )
        self.assertGreater(len(coverage["valleys"]), 0)
        for row in coverage["valleys"]:
            self.assertGreaterEqual(row["events"], 10)
            self.assertLess(row["edge_per_event"], 0.5)
        with self.assertRaisesRegex(AssertionError, "COVERAGE_BLOCKED"):
            graph_quality.assert_coverage(coverage)
        forged_coverage = deepcopy(coverage)
        forged_coverage["passed"] = True
        forged_coverage["blocked"] = False
        forged_coverage["blocked_items"] = []
        forged_coverage["issues"] = []
        with self.assertRaisesRegex(AssertionError, "COVERAGE_INVALID"):
            graph_quality.assert_coverage(forged_coverage)

        lock = report["lock"]
        self.assertIsNotNone(lock)
        self.assertTrue(independent.validate_gold_lock(lock))
        self.assertEqual(lock["sample_digest"], sample["digest"])
        self.assertEqual(lock["disagreements"], [])
        self.assertEqual(len(lock["gold"]), 180)
        self.assertTrue(lock["evaluation"]["passed"])
        bad_lock = deepcopy(lock)
        bad_lock["lock_digest"] = "0" * 64
        with self.assertRaisesRegex(
                AssertionError, "LOCK_DIGEST_MISMATCH"):
            independent.validate_gold_lock(bad_lock)
        bad_gold_lock = deepcopy(lock)
        first_gold_key = next(iter(bad_gold_lock["gold"]))
        bad_gold_lock["gold"][first_gold_key]["reviewer"] = ""
        with self.assertRaisesRegex(AssertionError, "GOLD_LOCK_INVALID"):
            independent.validate_gold_lock(bad_gold_lock)

        self.assertFalse(report["passed"])
        self.assertTrue(report["blocked"])
        self.assertFalse(report["c3_ready"])
        self.assertEqual(
            report["blocked_items"], sorted(set(report["blocked_items"]))
        )
        self.assertIn("HBH_ZERO_EDGE_ABOVE_15", report["blocked_items"])
        self.assertIn("VALLEY_EXPLANATION_MISSING", report["blocked_items"])
        with self.assertRaisesRegex(AssertionError, "GOLD_BLOCKED"):
            independent.assert_gold(report)

        content = {
            "data/audit.txt": "同批数据\n",
            "web/data/audit.js": "globalThis.AUDIT = {};\n",
            "indexes/audit.json": '{"ok":true}\n',
        }

        def config(store, version, files):
            return {
                "store": store,
                "version": version,
                "provenance": {"source": "independent-probe"},
                "required": {
                    rel: sha256(text.encode("utf-8")).hexdigest()
                    for rel, text in files.items()
                },
            }

        with tempfile.TemporaryDirectory(
                dir=".", prefix=".checkpoint-test-") as directory:
            store = Path(directory).name
            first = build(
                "cp-1.1.3", content.items(), config(store, "A", content)
            )
            projection = activate(first)
            expected = {
                **config(store, "A", content)["required"],
                "manifest.json": first.digest,
            }
            verified = independent.verify_file_digests(projection, expected)
            self.assertEqual(verified, expected)
            (projection / "data/audit.txt").write_text(
                "被篡改\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(AssertionError, "DIGEST_MISMATCH"):
                independent.verify_file_digests(projection, expected)
            restored = independent.restore_and_verify(store)
            self.assertTrue(restored["passed"])
            self.assertEqual(restored["files"], expected)
            self.assertEqual(
                restored["files"]["manifest.json"], first.digest
            )
            (first.root / "web/data/audit.js").unlink()
            with self.assertRaisesRegex(AssertionError, "RESTORE_FAILED"):
                independent.restore_and_verify(store)

        print(
            "A.gold blocked:",
            ",".join(report["blocked_items"]),
            "display files:",
            len(display["files"]),
            flush=True,
        )


CASES = {"AC-26": "A.gold"}


def load_tests(loader, tests, pattern):
    if not __debug__:
        raise RuntimeError("Independent gold assertions require unoptimized Python")
    return unittest.TestSuite(A(title.split(".")[1]) for title in CASES.values())


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestIndependentGold(unittest.TestCase):
    def test_gold(self):
        """A.gold"""
        with self.subTest("A.gold", stage="display-precheck"):
            display = independent.precheck_display(ROOT)
            self.assertTrue(display["passed"])
            self.assertEqual(
                (display["views"], display["scripts"], display["txt"]),
                (6, 6, 2),
            )
            self.assertGreater(display["quotes"], 0)
            self.assertGreater(display["evidence_items"], 0)
            self.assertIn("indexes/retrieval.json", display["files"])
            for rel in (
                *independent.TWO_TXT,
                *(path for _, path in independent.JS_OUTPUTS.values()),
            ):
                self.assertEqual(
                    display["files"][rel],
                    sha256((ROOT / rel).read_bytes()).hexdigest(),
                    rel,
                )

            sources = independent.load_display_sources(ROOT)
            bundle, js_values = independent.load_display_outputs(ROOT)
            version = independent.validate_display_sources(sources, ROOT)
            self.assertTrue(
                independent.validate_display_bundle(bundle, sources, version)
            )
            self.assertTrue(
                independent.validate_display_js(js_values, sources, version)
            )
            self.assertTrue(
                independent.validate_display_conservation(sources, ROOT)
            )
            self.assertTrue(
                independent.validate_display_quotes(sources["brush"], ROOT)
            )
            self.assertTrue(independent.validate_index_manifest(ROOT))

            bad_bundle = deepcopy(bundle)
            bad_bundle["views"].pop("journey")
            with self.assertRaisesRegex(
                AssertionError, "VIEWS_BUNDLE_SIX_VIEWS_REQUIRED"
            ):
                independent.validate_display_bundle(bad_bundle, sources, version)
            bad_brush = deepcopy(sources["brush"])
            bad_brush["quotes"][0]["quote"] = "伪造引文"
            with self.assertRaisesRegex(
                AssertionError, "BRUSH_QUOTE_NOT_ON_LINE"
            ):
                independent.validate_display_quotes(bad_brush, ROOT)
            with self.assertRaisesRegex(AssertionError, "MISSING_FILE"):
                independent.precheck_display(ROOT / "__missing_independent_probe__")

        with self.subTest("A.gold", stage="evaluate-gold-and-lock"):
            sample = sampling.freeze_sample(ROOT)
            corpus = sampling.load_corpus(ROOT)
            predictions = sampling.predictions_from_corpus(corpus, sample)
            blind = {
                key: {
                    "reviewer": "independent-audit-reviewer",
                    "reason": "依据冻结原段页界逐项核对实体、主题与关系方向",
                    "entities": deepcopy(payload["entities"]),
                    "topics": deepcopy(payload["topics"]),
                    "relations": deepcopy(payload["relations"]),
                }
                for key, payload in predictions.items()
            }
            labeling = sampling.blind_label(sample, blind, predictions)
            self.assertEqual(labeling["disagreements"], [])
            self.assertEqual(len(labeling["gold"]), 180)

            report = independent.evaluate_gold(
                ROOT, labeling, predictions, sample=sample
            )
            self.assertEqual(report["schema"], "independent-gold-v1")
            self.assertEqual(report["seed"], 42)
            self.assertEqual(report["sample_digest"], sample["digest"])
            self.assertTrue(report["integrity"]["passed"])
            self.assertEqual(len(report["integrity"]["counts"]), 38)
            for item, count in report["integrity"]["counts"].items():
                self.assertEqual(count, 0, item)
            self.assertEqual(
                set(report["integrity"]["groups"]),
                {f"G{i:02d}" for i in range(1, 11)},
            )
            orthogonal = report["orthogonal"]
            self.assertTrue(orthogonal["person_recall"]["passed"])
            self.assertEqual(
                len(orthogonal["saturation"]["segments"]), 20
            )
            self.assertLess(orthogonal["saturation"]["last3_mean"], 5)
            self.assertEqual(orthogonal["compare_blind"]["count"], 30)
            self.assertTrue(orthogonal["themes"]["passed"])
            self.assertEqual(len(orthogonal["themes"]["themes"]), 7)
            self.assertTrue(orthogonal["priors"]["passed"])
            self.assertEqual(report["relations"]["events"], 150)
            self.assertEqual(report["relations"]["core"]["micro_f1"], 1.0)
            self.assertTrue(report["relations"]["passed"])
            self.assertFalse(report["coverage"]["passed"])
            self.assertIn(
                "HBH_ZERO_EDGE_ABOVE_15",
                report["coverage"]["blocked_items"],
            )
            self.assertIn(
                "VALLEY_EXPLANATION_MISSING",
                report["coverage"]["blocked_items"],
            )
            self.assertFalse(report["passed"])
            self.assertTrue(report["blocked"])
            self.assertFalse(report["c3_ready"])
            self.assertIn("HBH_ZERO_EDGE_ABOVE_15", report["blocked_items"])
            with self.assertRaisesRegex(AssertionError, "GOLD_BLOCKED"):
                independent.assert_gold(report)

            lock = report["lock"]
            self.assertIsNotNone(lock)
            self.assertTrue(independent.validate_gold_lock(lock))
            self.assertEqual(lock["sample_digest"], sample["digest"])
            self.assertEqual(len(lock["gold"]), 180)
            bad_lock = deepcopy(lock)
            bad_lock["lock_digest"] = "0" * 64
            with self.assertRaisesRegex(AssertionError, "LOCK_DIGEST_MISMATCH"):
                independent.validate_gold_lock(bad_lock)

            mutated_relations = deepcopy(report["relations"])
            mutated_relations["core"]["micro_f1"] = 0.5
            mutated_relations["passed"] = True
            with self.assertRaisesRegex(AssertionError, "GRAPH_QUALITY_INVALID"):
                graph_quality.assert_graph_quality(mutated_relations)

        with self.subTest("A.gold", stage="restore-digest-mutation"):
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                target = root / "data.txt"
                target.write_text("同批数据\n", encoding="utf-8")
                expected = {"data.txt": sha256(target.read_bytes()).hexdigest()}
                self.assertEqual(
                    independent.verify_file_digests(root, expected), expected
                )
                target.write_text("被篡改\n", encoding="utf-8")
                with self.assertRaisesRegex(AssertionError, "DIGEST_MISMATCH"):
                    independent.verify_file_digests(root, expected)
