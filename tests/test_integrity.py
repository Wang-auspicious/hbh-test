"""AC-25: ten-group integrity checks against the real batch and injected faults."""

from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from audit.integrity import ITEMS, assert_integrity, check_integrity


REAL_INPUTS = (
    "data/hbh_events_raw.json",
    "data/hbh_topics.json",
    "data/hbh_source_layer.json",
    "data/hbh_knowledge_graph.json",
    "data/hbh_interactions.json",
    "data/hbh_persons.json",
    "data/hbh_creations.json",
    "data/hbh_locations.json",
    "data/hbh_residences.json",
    "data/places.json",
    "data/alias_map.json",
)


def read_table(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8-sig"))


class IntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = {rel: read_table(rel) for rel in REAL_INPUTS}

    def test_real_batch_every_item_zero(self):
        result = check_integrity(ROOT)
        self.assertTrue(result["evaluated"])
        self.assertGreater(result["scanned_files"], 0)
        self.assertEqual(set(result["groups"]), {f"G{i:02d}" for i in range(1, 11)})
        for group, items in ITEMS.items():
            self.assertEqual(
                set(result["groups"][group]["items"]),
                {item for item, _ in items},
                group,
            )
            self.assertEqual(result["groups"][group]["total"], 0, group)
            self.assertTrue(result["groups"][group]["passed"], group)
        self.assertEqual(set(result["counts"]), {item for rows in ITEMS.values() for item, _ in rows})
        self.assertEqual(len(result["counts"]), 38)
        for item, count in result["counts"].items():
            self.assertEqual(count, 0, item)
        self.assertEqual(result["issues"], {})
        self.assertTrue(result["passed"])
        self.assertTrue(assert_integrity(ROOT)["passed"])

    def test_g01_negative_scan_and_url_query_exclusion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "clean.txt").write_text(
                "参考 https://example.test/page?q=?? 的查询串\n", encoding="utf-8"
            )
            (root / "bom.json").write_bytes(b'\xef\xbb\xbf{"ok": true}\n')
            (root / "corrupt.txt").write_text("坏\ufffd字??尾\n", encoding="utf-8")
            result = check_integrity(root)
            self.assertEqual(result["scanned_files"], 3)
            self.assertEqual(result["counts"]["G01.bom"], 1)
            self.assertEqual(result["counts"]["G01.replacement_char"], 1)
            self.assertEqual(result["counts"]["G01.non_url_double_question"], 1)
            self.assertFalse(result["passed"])
            self.assertEqual(result["issues"]["G01.bom"][0]["file"], "bom.json")

    def test_injected_dangling_target_yields_g10_count_one(self):
        graph = deepcopy(self.tables["data/hbh_knowledge_graph.json"])
        injected = deepcopy(graph["outputs"]["edges"][0])
        injected["id"] = "edge:injected:dangling-target"
        injected["target"] = "missing:node:injected"
        injected["properties"]["direction"] = [injected["source"], injected["target"]]
        graph["outputs"]["edges"].append(injected)
        overrides = {"data/hbh_knowledge_graph.json": graph}

        result = check_integrity(ROOT, overrides=overrides)
        self.assertEqual(result["counts"]["G10.dangling_target"], 1)
        self.assertEqual(result["groups"]["G10"]["total"], 1)
        self.assertFalse(result["groups"]["G10"]["passed"])
        self.assertFalse(result["passed"])
        self.assertEqual(result["issues"]["G10.dangling_target"][0]["key"],
                         "edge:injected:dangling-target")
        with self.assertRaises(AssertionError) as caught:
            assert_integrity(ROOT, overrides=overrides)
        message = str(caught.exception)
        self.assertIn("G10.dangling_target=1", message)
        self.assertIn("missing:node:injected", message)

    def test_every_group_and_subitem_rejects_mutation(self):
        events = deepcopy(self.tables["data/hbh_events_raw.json"])
        topics = deepcopy(self.tables["data/hbh_topics.json"])
        sources = deepcopy(self.tables["data/hbh_source_layer.json"])
        graph = deepcopy(self.tables["data/hbh_knowledge_graph.json"])
        interactions = deepcopy(self.tables["data/hbh_interactions.json"])
        persons = deepcopy(self.tables["data/hbh_persons.json"])
        creations = deepcopy(self.tables["data/hbh_creations.json"])
        locations = deepcopy(self.tables["data/hbh_locations.json"])
        residences = deepcopy(self.tables["data/hbh_residences.json"])
        places = deepcopy(self.tables["data/places.json"])
        aliases = deepcopy(self.tables["data/alias_map.json"])

        # G02 + G07 events date/base table.
        events["outputs"]["events"][5]["year"] = 1800
        events["outputs"]["events"][0]["date"] = "1865/01/27"
        events["outputs"]["headings"][0]["text"] = (
            "公元1865年清穆宗同治四年乙丑二岁。这是一段被误吞为年头标题的正文，"
            "含有句号、逗号以及“引号”，明显超出正常年头标题的长度限制。"
        )

        # G03 key-set, duplicate key, and source type mismatches.
        topics["outputs"]["topics"][-1]["event_id"] = "event:missing:injected"
        topics["outputs"]["topics"].append(deepcopy(topics["outputs"]["topics"][0]))
        sources["outputs"]["sources"][0]["source_type"] = "伪造来源"

        # G08 mutations on independent rows.
        by_index = topics["outputs"]["topics"]
        by_index[20]["topics"] = ["其他", "创作"]
        by_index[20]["matches"] = []
        by_index[21]["topics"] = ["疾病健康"]
        by_index[21]["matches"] = [{
            "topic": "疾病健康", "trigger": "病", "span": [0, 1],
            "subject": "他人", "ruling": "他",
        }]
        by_index[22]["text"] = "民国三年"
        by_index[22]["topics"] = ["革命政治"]
        by_index[22]["matches"] = [{
            "topic": "革命政治", "trigger": "民国", "span": [0, 2],
        }]
        for index, token in ((23, "百函"), (24, "石函"), (25, "函谷")):
            by_index[index]["text"] = token
            by_index[index]["topics"] = ["通信往来"]
            by_index[index]["matches"] = []

        # G05 alias collision, duplicate standard_name, inverted mention bounds.
        alias_extra = deepcopy(aliases["outputs"]["aliases"][0])
        alias_extra["alias"] = "黄宾虹"
        alias_extra["standard_name"] = "伪造标准名"
        aliases["outputs"]["aliases"].append(alias_extra)
        person_extra = deepcopy(persons["outputs"]["persons"][0])
        persons["outputs"]["persons"].append(person_extra)
        persons["outputs"]["persons"][1]["first_mention"] = 2000
        persons["outputs"]["persons"][1]["last_mention"] = 1800

        # G04 interactions + G06 scholar/cross-generation.
        interaction_extra = deepcopy(interactions["outputs"]["interactions"][0])
        interaction_extra.update({
            "interaction_id": "interaction:injected",
            "event_id": "event:missing:injected",
            "person_id": "王伯敏",
            "standard_name": "王伯敏",
            "alias": "王伯敏",
            "is_scholar_source": False,
            "year": 1865,
            "birth_year": 1900,
        })
        interactions["outputs"]["interactions"].append(interaction_extra)

        # G04 creations bad FK.
        creation_extra = deepcopy(creations["outputs"]["creations"][0])
        creation_extra["creation_id"] = "creation:injected"
        creation_extra["event_id"] = "event:missing:injected"
        creations["outputs"]["creations"].append(creation_extra)

        # G04 locations + G07 scenic residence.
        location_extra = deepcopy(locations["outputs"]["locations"][0])
        location_extra.update({
            "location_id": "location:injected",
            "event_id": "event:missing:injected",
            "semantic_type": "居住",
            "place": "黄山",
            "place_id": "place:黄山",
        })
        locations["outputs"]["locations"].append(location_extra)

        # G07 coordinate bounds, overlap and residence structure.
        places["outputs"]["places"][0]["lat"] = 60
        places["outputs"]["places"][1]["lng"] = 200
        residences["outputs"]["residences"].extend([
            {"residence_id": "residence:inj:1", "place_id": "place:上海",
             "start": "1920-01-01", "end_exclusive": "1925-01-01"},
            {"residence_id": "residence:inj:2", "place_id": "place:上海",
             "start": "1924-01-01", "end_exclusive": "1926-01-01"},
        ])

        # G03/G04/G06/G09/G10 graph mutations based on untouched real edges.
        base_edges = deepcopy(graph["outputs"]["edges"])
        base_nodes = deepcopy(graph["outputs"]["nodes"])
        social = next(e for e in base_edges if e["type"] == "WROTE_TO")
        social_bad = deepcopy(social)
        social_bad["id"] = "edge:injected:scholar"
        social_bad["source"] = "王伯敏"
        social_bad["properties"]["direction"] = [social_bad["source"], social_bad["target"]]
        graph["outputs"]["edges"].append(social_bad)

        emotion_node = next(
            n for n in base_nodes
            if n["kind"] == "concepts" and n["properties"].get("category") == "情感"
        )
        non_hbh = next(
            e for e in events["outputs"]["events"]
            if e["source_type"] != "HBH自撰"
        )
        concept_edge = next(e for e in base_edges if e["type"] == "MENTIONS_CONCEPT")
        emotion_bad = deepcopy(concept_edge)
        emotion_bad["id"] = "edge:injected:emotion"
        emotion_bad["source"] = non_hbh["event_id"]
        emotion_bad["target"] = emotion_node["id"]
        emotion_bad["event_id"] = non_hbh["event_id"]
        emotion_bad["year"] = non_hbh["year"]
        emotion_bad["properties"]["match"] = emotion_node["label"][0]
        emotion_bad["properties"]["direction"] = [emotion_bad["source"], emotion_bad["target"]]
        emotion_bad["properties"]["context_confirmed"] = False
        graph["outputs"]["edges"].append(emotion_bad)

        bad_fk_edge = deepcopy(base_edges[0])
        bad_fk_edge["id"] = "edge:injected:bad-fk"
        bad_fk_edge["event_id"] = "event:missing:injected"
        graph["outputs"]["edges"].append(bad_fk_edge)

        graph["outputs"]["edges"].append(deepcopy(base_edges[0]))  # duplicate key

        for marker, source, target in (
            ("source", "missing:source:injected", base_edges[0]["target"]),
            ("target", base_edges[0]["source"], "missing:target:injected"),
            ("empty", base_edges[0]["source"], ""),
        ):
            edge = deepcopy(base_edges[0])
            edge["id"] = f"edge:injected:{marker}"
            edge["source"] = source
            edge["target"] = target
            edge["properties"]["direction"] = [source, target]
            graph["outputs"]["edges"].append(edge)

        created = next(e for e in base_edges if e["type"] == "CREATED")
        mixed = deepcopy(created)
        mixed["id"] = "edge:injected:mixed-target"
        mixed["target"] = mixed["event_id"]
        mixed["properties"]["direction"] = [mixed["source"], mixed["target"]]
        graph["outputs"]["edges"].append(mixed)

        unsupported = deepcopy(social)
        unsupported["id"] = "edge:injected:unsupported"
        unsupported["event_id"] = events["outputs"]["events"][1]["event_id"]
        unsupported["year"] = events["outputs"]["events"][1]["year"]
        unsupported["properties"]["evidence"] = []
        graph["outputs"]["edges"].append(unsupported)

        overrides = {
            "data/hbh_events_raw.json": events,
            "data/hbh_topics.json": topics,
            "data/hbh_source_layer.json": sources,
            "data/hbh_knowledge_graph.json": graph,
            "data/hbh_interactions.json": interactions,
            "data/hbh_persons.json": persons,
            "data/hbh_creations.json": creations,
            "data/hbh_locations.json": locations,
            "data/hbh_residences.json": residences,
            "data/places.json": places,
            "data/alias_map.json": aliases,
        }
        result = check_integrity(ROOT, overrides=overrides)
        expected = [
            "G02.year_regression", "G02.heading_body_merged", "G02.year_out_of_range",
            "G03.event_set_mismatch", "G03.duplicate_event_id", "G03.source_type_mismatch",
            "G04.locations_bad_event_fk", "G04.interactions_bad_event_fk",
            "G04.creations_bad_event_fk", "G04.graph_edges_bad_event_fk",
            "G05.alias_collision", "G05.duplicate_standard_name", "G05.first_after_last",
            "G06.scholar_interaction", "G06.scholar_social_edge",
            "G06.cross_generation_interaction",
            "G07.lat_out_of_range", "G07.lng_out_of_range", "G07.scenic_residence",
            "G07.residence_overlap", "G07.invalid_date",
            "G08.topic_other_coexist", "G08.other_health_topic",
            "G08.republic_mis_trigger", "G08.comm_baihan", "G08.comm_shihan",
            "G08.comm_hangu",
            "G09.emotion_non_hbh", "G09.single_char_emotion",
            "G10.duplicate_edge", "G10.dangling_source", "G10.dangling_target",
            "G10.empty_endpoint", "G10.mixed_target_type", "G10.unsupported_relation",
        ]
        for item in expected:
            self.assertGreaterEqual(result["counts"][item], 1, item)
            self.assertIn(item, result["issues"], item)
            self.assertFalse(result["groups"][item[:3]]["passed"], item[:3])
        self.assertFalse(result["passed"])
        with self.assertRaises(AssertionError):
            assert_integrity(ROOT, overrides=overrides)

    def test_missing_files_and_empty_tables_never_count_as_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = check_integrity(Path(tmp))
            self.assertFalse(result["passed"])
            self.assertEqual(result["scanned_files"], 0)
            for item, count in result["counts"].items():
                self.assertGreaterEqual(count, 1, item)
            with self.assertRaises(AssertionError):
                assert_integrity(Path(tmp))

        graph = deepcopy(self.tables["data/hbh_knowledge_graph.json"])
        graph["outputs"]["edges"] = []
        result = check_integrity(ROOT, overrides={"data/hbh_knowledge_graph.json": graph})
        self.assertGreaterEqual(result["counts"]["G10.duplicate_edge"], 1)
        self.assertGreaterEqual(result["counts"]["G09.emotion_non_hbh"], 1)
        self.assertFalse(result["passed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
