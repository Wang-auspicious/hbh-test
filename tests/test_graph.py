"""AC-11: original tables, directed roles and adversarial evidence."""
import json
import sys
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.graph import build_graph, validate_edge


ROLES = {
    "CREATED": ("persons", "artworks"),
    "MENTIONS_CONCEPT": ("events", "concepts"),
    "TRAVELED_TO": ("persons", "places"),
    "INVOLVES_ORG": ("events", "organizations"),
    "EXHIBITED_AT": ("persons", "organizations"),
    **{k: ("persons", "persons") for k in ("TAUGHT", "WROTE_TO", "GIFTED_ARTWORK", "MOURNED")},
}


def check_topology(case, graph):
    nodes = {n["id"]: n for n in graph["nodes"]}
    case.assertEqual(len(nodes), len(graph["nodes"]))
    keys, ids = set(), set()
    for edge in graph["edges"]:
        case.assertEqual(set(edge), set("id source target type year event_id properties".split()))
        s, t, k, eid = (edge[x] for x in ("source", "target", "type", "event_id"))
        case.assertNotIn(edge["id"], ids)
        ids.add(edge["id"])
        case.assertNotIn((s, t, k, eid), keys)
        keys.add((s, t, k, eid))
        for endpoint in (s, t, eid):
            case.assertIn(endpoint, nodes)
            case.assertTrue(endpoint.strip())
            case.assertNotIn(nodes[endpoint]["label"], "那些 与汪达川 逝世 佚名 未识别 家大人 画数帧 赠编者留念".split())
        case.assertEqual((nodes[s]["kind"], nodes[t]["kind"]), ROLES[k])
        if nodes[s]["kind"] == "events":
            case.assertEqual(s, eid)
        case.assertEqual(nodes[eid]["kind"], "events")
        case.assertEqual(edge["year"], nodes[eid]["properties"]["year"])
        case.assertEqual(edge["properties"]["direction"], [s, t])
        case.assertIs(edge["properties"]["verified"], True)
        case.assertTrue(edge["properties"]["evidence"])
        for p in edge["properties"]["evidence"]:
            case.assertEqual(p["event_id"], eid)
            case.assertLess(p["raw_start"], p["raw_end"])
    return keys


class Graph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = {}
        for file in ("hbh_events_raw", "hbh_source_layer", "hbh_persons", "places",
                     "artworks", "hbh_creations", "hbh_interactions", "hbh_locations"):
            data = json.loads((ROOT / "data" / (file + ".json")).read_text(encoding="utf-8-sig"))
            cls.tables.update(data["outputs"])
        cls.result = build_graph(cls.tables, {})
        cls.graph = cls.result["outputs"]
        cls.nodes = {n["id"]: n for n in cls.graph["nodes"]}
        print("AC-11", cls.result["counts"])

    def edge(self, kind):
        return next(e for e in self.graph["edges"] if e["type"] == kind)

    def test_full_graph(self):
        keys = check_topology(self, self.graph)
        self.assertEqual({k for _, _, k, _ in keys}, set(ROLES))
        self.assertEqual({n["kind"] for n in self.nodes.values()},
                         set("events persons places artworks concepts organizations".split()))
        concepts = [n for n in self.nodes.values() if n["kind"] == "concepts"]
        self.assertEqual(Counter(n["properties"]["category"] for n in concepts),
                         {"墨法": 7, "笔法": 9, "画学": 20, "情感": 5})
        for name, field in (("persons", "person_id"), ("events", "event_id"),
                            ("artworks", "artwork_id"), ("places", "place_id")):
            self.assertEqual({r[field] for r in self.tables[name]},
                             {n["id"] for n in self.nodes.values() if n["kind"] == name})
        for r in self.tables["sources"]:
            for key in ("confirmed", "confidence", "source_type"):
                self.assertEqual(self.nodes[r["event_id"]]["properties"][key], r[key])
        for r in self.tables["interactions"]:
            if r["type"] == "通信":
                self.assertIn((r["actor_id"], r["recipient_id"], "WROTE_TO", r["event_id"]), keys)
        trips = {(r["subject"], r["place_id"], r["event_id"]) for r in self.tables["locations"]
                 if r["verified"] and r["semantic_type"] == "实际游历" and r["trajectory_eligible"]}
        for s, t, k, eid in keys:
            if k == "TRAVELED_TO":
                self.assertIn((s, t, eid), trips)
            if k == "MENTIONS_CONCEPT" and self.nodes[t]["properties"]["category"] == "情感":
                self.fail("no contextual review supplied")
            if k == "CREATED":
                self.assertIn(eid, self.nodes[t]["properties"]["event_ids"])
        self.assertIn(("黄宾虹", "林散之", "TAUGHT", "para_401571:0:17"), keys)
        self.assertIn(("黄宾虹", "潘飞声", "MOURNED", "para_552317:0:18"), keys)
        self.assertIn(("黄宾虹", "黄节", "GIFTED_ARTWORK", "para_160892:0:19"), keys)
        self.assertIn(("黄宾虹", "org:新华艺专", "EXHIBITED_AT", "para_660202:0:24"), keys)

    def test_mutations(self):
        edge = deepcopy(self.edge("CREATED"))
        edge["target"] = edge["event_id"]
        with self.assertRaises(AssertionError):
            check_topology(self, {"nodes": self.graph["nodes"], "edges": [edge]})
        letter = self.edge("WROTE_TO")
        fact = next(r for r in self.tables["interactions"] if r["event_id"] == letter["event_id"]
                    and r["type"] == "通信" and r["recipient_id"] == letter["target"])
        self.assertTrue(validate_edge(letter, self.nodes, fact))
        for key in letter:
            broken = letter.copy()
            del broken[key]
            self.assertFalse(validate_edge(broken, self.nodes, fact))
        for change in (dict(extra=True), dict(year=0), dict(source=""), dict(target="missing"),
                       dict(event_id=letter["source"]), dict(properties={})):
            self.assertFalse(validate_edge(dict(letter, **change), self.nodes, fact))
        self.check_direction(letter, fact)
        for kind in ("MENTIONS_CONCEPT", "MOURNED", "EXHIBITED_AT", "INVOLVES_ORG", "CREATED"):
            e = self.edge(kind)
            event = self.nodes[e["event_id"]]["properties"]
            fact = dict(event_id=event["event_id"], year=event["year"], verified=True,
                        evidence=event["evidence_spans"], actor_id="黄宾虹")
            if kind == "CREATED":
                row = next(r for r in self.tables["creations"] if r["event_id"] == e["event_id"]
                           and r["artwork_id"] == e["target"])
                fact = dict(row, verified=True, rule_id="S1.72")
                self.assertFalse(validate_edge(edge, self.nodes, fact))
            elif kind == "MENTIONS_CONCEPT":
                fact.update(rule_id="S1.79", concept_id=e["target"], match=e["properties"]["match"],
                            context_confirmed=False)
            elif kind == "MOURNED":
                fact.update(rule_id="S1.83", recipient_id="潘飞声")
                nodes = self.nodes.copy()
                nodes["潘飞声"] = dict(nodes["潘飞声"], label="逝世")
                self.assertFalse(validate_edge(e, nodes, fact))
            else:
                fact.update(rule_id="S1.82", organization_id=e["target"],
                            role="参展" if kind == "EXHIBITED_AT" else "关联")
            self.check_direction(e, fact)

    def check_direction(self, edge, fact):
        self.assertTrue(validate_edge(edge, self.nodes, fact), edge["type"])
        reversed_edge = deepcopy(edge)
        reversed_edge.update(source=edge["target"], target=edge["source"])
        reversed_edge["properties"]["direction"].reverse()
        self.assertFalse(validate_edge(reversed_edge, self.nodes, fact), edge["type"])

    def test_emotion_and_committee(self):
        raw = self.tables["events"][0]
        eid = raw["event_id"]
        review = {"event_id": eid, "match": "孤寂", "context_confirmed": True}
        for source, confirmed, context, expected in (
                ("HBH自撰", True, True, True), ("HBH自撰", False, True, False),
                ("他人记述", True, True, False), ("HBH自撰", True, False, False)):
            text = "冷、守、寂、甘、孤、难、急、困、感、谢、恩、思、念、快。我深感孤寂。在湖社仅任审查委员。"
            tables = {"events": [dict(raw, text=text, source_type=source)],
                      "persons": self.tables["persons"][:1],
                      "sources": [dict(event_id=eid, source_type=source, confidence=raw["confidence"], confirmed=confirmed)]}
            result = build_graph(tables, {"emotion_reviews": [dict(review, context_confirmed=context)]})
            edges = result["outputs"]["edges"]
            self.assertEqual([e["target"] for e in edges if e["type"] == "MENTIONS_CONCEPT"],
                             ["concept:孤寂"] if expected else [])
            self.assertTrue(any(e["type"] == "INVOLVES_ORG" for e in edges))
            self.assertFalse(any(e["type"] == "EXHIBITED_AT" for e in edges))
            self.assertTrue(any(i["edge"]["type"] == "EXHIBITED_AT" for i in result["issues"]))

    def test_exclusions(self):
        taught = self.edge("TAUGHT")
        row = next(r for r in self.tables["interactions"] if r["event_id"] == taught["event_id"])
        fact = dict(row, whitelisted=True)
        self.check_direction(taught, fact)
        for name in "齐白石 王一亭 张大千 蔡元培 柳亚子".split():
            nodes = self.nodes.copy()
            n = nodes[taught["target"]]
            ev = nodes[taught["event_id"]]
            nodes[n["id"]] = dict(n, label=name, properties=dict(n["properties"], bio_snippets=[name+"师从黄宾虹"]))
            nodes[ev["id"]] = dict(ev, properties=dict(ev["properties"], text=name+"从师习画"))
            self.assertFalse(validate_edge(taught, nodes, fact))
        self.assertFalse(validate_edge(taught, self.nodes, dict(fact, whitelisted=False)))
        gift = self.edge("GIFTED_ARTWORK")
        row = next(r for r in self.tables["creations"] if r["event_id"] == gift["event_id"])
        fact = dict(row, actor_id=gift["source"], recipient_id=gift["target"], verified=True, rule_id="S1.72")
        self.check_direction(gift, fact)
        for label in ["", "那些", "与汪达川", "佚名", "未识别", "家大人", "画数帧", "赠编者留念"]:
            nodes = self.nodes.copy()
            nodes[gift["target"]] = dict(nodes[gift["target"]], label=label)
            self.assertFalse(validate_edge(gift, nodes, fact))

    def test_travel_and_merge(self):
        edge = self.edge("TRAVELED_TO")
        fact = next(r for r in self.tables["locations"] if r["event_id"] == edge["event_id"]
                    and r["verified"] and r["place_id"] == edge["target"])
        self.check_direction(edge, fact)
        for change in (dict(verified=False), dict(semantic_type="画题/间接提及"),
                       dict(death_boundary_unresolved=True), dict(trajectory_eligible=False)):
            self.assertFalse(validate_edge(edge, self.nodes, dict(fact, **change)))
        eid = edge["event_id"]
        raw = self.nodes[eid]["properties"]
        nodes = self.nodes.copy()
        nodes[eid] = dict(nodes[eid], properties=dict(raw, text="游《杭州图》"))
        self.assertFalse(validate_edge(edge, nodes, fact))
        tables = {"events": [raw], "sources": [raw], "persons": self.tables["persons"],
                  "places": self.tables["places"], "residences": [{"status": "pending", "start": None}],
                  "locations": [fact, fact, dict(fact, evidence=raw["evidence_spans"])]}
        graph = build_graph(tables)["outputs"]
        trips = [e for e in graph["edges"] if e["type"] == "TRAVELED_TO"]
        self.assertEqual(len(trips), 1)
        self.assertEqual(trips[0]["properties"]["evidence"], fact["evidence"] + raw["evidence_spans"])
        tables["events"] = [dict(raw, death_boundary_unresolved=True)]
        graph = build_graph(tables)["outputs"]
        self.assertFalse(any(e["type"] == "TRAVELED_TO" for e in graph["edges"]))
        event = next(n for n in graph["nodes"] if n["id"] == eid)
        self.assertEqual(event["properties"], tables["events"][0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
