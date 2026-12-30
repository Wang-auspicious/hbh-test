"""AC-27: 独立复算概览六指标、来源统计与编辑标签边界。"""

from collections import Counter
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]

CIRCLES = ("书画同道", "金石考古", "诗文师友", "出版传媒", "教育弟子", "政商护持")
LABEL_CATEGORIES = {
    "topics", "circles", "screens", "places", "interactionTypes", "sources",
}
FORBIDDEN_LABEL_KEYS = {
    "metrics", "counts", "stats", "statistics", "total", "totals", "numbers",
    "persons", "interactions", "locations", "creations", "topicsStats", "kgEdges",
}


def read_json(path):
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    assert not text.startswith("\ufeff"), path
    assert "\ufffd" not in text and "??" not in text, path
    return json.loads(text)


def load_inputs(root=ROOT):
    root = Path(root)
    names = {
        "events": "hbh_events_raw",
        "sources": "hbh_source_layer",
        "graph": "hbh_knowledge_graph",
        "persons": "hbh_persons",
        "interactions": "hbh_interactions",
        "locations": "hbh_locations",
        "creations": "hbh_creations",
        "topics": "hbh_topics",
        "places": "places",
    }
    tables = {}
    for key, name in names.items():
        payload = read_json(root / f"data/{name}.json")
        tables[key] = payload["outputs"]
    return tables


def expected_overview(tables):
    metrics = {
        "persons": len(tables["persons"]["persons"]),
        "interactions": len(tables["interactions"]["interactions"]),
        "locations": len(tables["locations"]["locations"]),
        "creations": len(tables["creations"]["creations"]),
        "topics": len(tables["topics"]["topics"]),
        "kgEdges": len(tables["graph"]["edges"]),
    }
    year_counts = Counter(row["year"] for row in tables["events"]["events"])
    timeline = [
        {"year": year, "events": year_counts.get(year, 0)}
        for year in range(1865, 1956)
    ]
    topic_counts = Counter()
    for row in tables["topics"]["topics"]:
        for name in row.get("topics", []):
            topic_counts[name] += 1
    circle_counts = Counter(
        row.get("circle") for row in tables["interactions"]["interactions"]
    )
    source_counts = Counter(
        row.get("source_type") for row in tables["sources"]["sources"]
    )
    return {
        "metrics": metrics,
        "timeline": timeline,
        "topics": topic_counts,
        "circles": {name: circle_counts.get(name, 0) for name in CIRCLES},
        "sources": source_counts,
    }


def expected_labels(tables):
    topic_names = []
    for row in tables["topics"]["topics"]:
        for name in row.get("topics", []):
            if name not in topic_names:
                topic_names.append(name)
    source_names = []
    for row in tables["sources"]["sources"]:
        name = row.get("source_type")
        if name and name not in source_names:
            source_names.append(name)
    interaction_types = sorted({
        row["type"] for row in tables["interactions"]["interactions"]
    })
    return {
        "topics": {name: name for name in topic_names},
        "circles": {name: name for name in CIRCLES},
        "screens": {
            "prologue": "卷首序幕",
            "map": "第一卷 生命舆图",
            "atlas": "第二卷 实景山水",
            "river": "第三卷 交游长河",
            "brush": "第四卷 五笔七墨",
        },
        "places": {row["name"]: row["name"] for row in tables["places"]["places"]},
        "interactionTypes": {name: name for name in interaction_types},
        "sources": {name: name for name in source_names},
    }


def validate_overview(overview, labels, tables):
    assert isinstance(overview, dict), "概览必须是对象"
    assert set(overview) == {"meta", "timeline", "topics", "circles", "sources"}
    meta = overview["meta"]
    assert isinstance(meta, dict) and set(meta) == {"version", "metrics"}
    assert isinstance(meta["version"], str) and meta["version"]
    metrics = meta["metrics"]
    assert isinstance(metrics, dict)
    assert all(isinstance(value, int) and not isinstance(value, bool) and value >= 0
               for value in metrics.values())
    expected = expected_overview(tables)
    assert metrics == expected["metrics"], (metrics, expected["metrics"])

    timeline = overview["timeline"]
    assert isinstance(timeline, list) and len(timeline) == 91
    assert timeline == expected["timeline"]

    topics = overview["topics"]
    assert isinstance(topics, list) and topics
    topic_pairs = [(row["topic"], row["count"]) for row in topics]
    assert all(isinstance(name, str) and name and
               isinstance(count, int) and not isinstance(count, bool) and count > 0
               for name, count in topic_pairs)
    assert len({name for name, _ in topic_pairs}) == len(topic_pairs)
    assert dict(topic_pairs) == dict(expected["topics"])
    assert sum(count for _, count in topic_pairs) == sum(expected["topics"].values())

    circles = overview["circles"]
    assert isinstance(circles, list)
    assert [row["circle"] for row in circles] == list(CIRCLES)
    assert {row["circle"]: row["interactions"] for row in circles} == expected["circles"]

    sources = overview["sources"]
    assert isinstance(sources, list) and sources
    source_pairs = [(row["source_type"], row["events"]) for row in sources]
    assert len({name for name, _ in source_pairs}) == len(source_pairs)
    assert dict(source_pairs) == dict(expected["sources"])
    assert sum(count for _, count in source_pairs) == len(tables["sources"]["sources"])

    assert isinstance(labels, dict) and set(labels) == {"meta", "labels"}
    label_meta = labels["meta"]
    assert isinstance(label_meta, dict)
    assert set(label_meta) == {"version", "kind", "statsEditable"}
    assert label_meta["version"] == meta["version"]
    assert label_meta["kind"] == "display_labels"
    assert label_meta["statsEditable"] is False

    mapping = labels["labels"]
    assert isinstance(mapping, dict) and set(mapping) == LABEL_CATEGORIES
    expected_labels_mapping = expected_labels(tables)
    for category, rows in mapping.items():
        assert isinstance(rows, dict) and rows
        expected_rows = expected_labels_mapping[category]
        assert set(rows) == set(expected_rows), category
        for key, value in rows.items():
            assert key not in FORBIDDEN_LABEL_KEYS, (category, key)
            assert isinstance(key, str) and key
            assert isinstance(value, str) and value.strip(), (category, key)
            assert not isinstance(value, (int, float, bool)), (category, key)
            assert value == expected_rows[key], (category, key, value)
    assert "metrics" not in mapping
    return True


class Overview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_inputs(ROOT)
        cls.overview = read_json(ROOT / "data/overview.json")
        cls.labels = read_json(ROOT / "data/custom_labels.json")

    def test_six_metrics_have_zero_delta_from_source_arrays(self):
        validate_overview(self.overview, self.labels, self.tables)
        metrics = self.overview["meta"]["metrics"]
        expected = expected_overview(self.tables)["metrics"]
        delta = {key: metrics[key] - expected[key] for key in expected}
        self.assertEqual(set(delta.values()), {0})
        self.assertEqual(metrics, {
            "persons": 364,
            "interactions": 538,
            "locations": 3055,
            "creations": 210,
            "topics": 5192,
            "kgEdges": 1811,
        })
        print("AC-27 metrics delta:", delta,
              "timeline:", len(self.overview["timeline"]),
              "label_categories:", len(self.labels["labels"]))

    def test_editorial_labels_cannot_edit_statistics(self):
        labels = self.labels["labels"]
        expected_labels_mapping = expected_labels(self.tables)
        for category, rows in labels.items():
            for key, value in rows.items():
                self.assertEqual(value, expected_labels_mapping[category][key],
                                 (category, key))
        self.assertNotIn("metrics", labels)
        mutated = json.loads(json.dumps(self.overview))
        mutated["meta"]["metrics"]["persons"] += 1
        with self.assertRaises(AssertionError):
            validate_overview(mutated, self.labels, self.tables)
        tampered_labels = json.loads(json.dumps(self.labels))
        tampered_labels["meta"]["statsEditable"] = True
        with self.assertRaises(AssertionError):
            validate_overview(self.overview, tampered_labels, self.tables)
        numeric = json.loads(json.dumps(self.labels))
        numeric["labels"]["topics"]["创作"] = 123
        with self.assertRaises(AssertionError):
            validate_overview(self.overview, numeric, self.tables)


if __name__ == "__main__":
    unittest.main(verbosity=2)
