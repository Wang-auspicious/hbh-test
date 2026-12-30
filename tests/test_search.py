"""AC-23 task checks against the actual candidate. No service or network."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
from statistics import median
import sys
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from retrieval import search


QUESTION = "黄宾虹晚年与傅雷的交往"


def setUpModule():
    global snapshot
    env = {k: v for k, v in os.environ.items() if not k.upper().endswith(("KEY", "TOKEN"))}
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               HF_HUB_DISABLE_PROGRESS_BARS="1", TRANSFORMERS_VERBOSITY="error")
    guard = patch.dict(os.environ, env, clear=True)
    guard.start()
    unittest.addModuleCleanup(guard.stop)
    for obj, name in ((socket, "getaddrinfo"), (socket.socket, "connect"),
                      (socket.socket, "connect_ex"), (socket.socket, "sendto")):
        guard = patch.object(obj, name, side_effect=AssertionError("network access"))
        mock = guard.start()
        unittest.addModuleCleanup(guard.stop)
        unittest.addModuleCleanup(mock.assert_not_called)
    snapshot = search._default_snapshot()


class Evidence(unittest.TestCase):
    def test_five_vocabularies(self):
        vocab = snapshot["header"]["vocabulary"]
        query = "黄朴存与傅怒庵在北平谈中锋、中国画学研究会及黄白山黄山诗意图"
        ids = search.link_entities(query, vocab)
        self.assertEqual(ids, ["傅雷", "place:北京", "concept:中锋", "org:中国画学研究会",
                               "artwork:黄宾虹:1899:黄白山黄山诗意图"])
        self.assertEqual(search.link_entities("黄宾虹先生、黄质、宾虹", vocab), [])

    def check_citations(self, bundle):
        for c in bundle["chunks"] + bundle["background"]:
            original = snapshot["chunks"][c["chunk_id"]]
            self.assertEqual(c, dict(original, age=original["year"] - 1865 + 2))
            self.assertGreater(c["page"], 0)
        for edge in bundle["triples"]:
            original = snapshot["edges"][edge["id"]]
            ref = original["properties"]["evidence"][0]
            self.assertEqual(edge, dict(original, page=ref["page"], age=original["year"] - 1863))
            self.assertEqual(ref["event_id"], edge["event_id"])
        for card in bundle["cards"]:
            self.assertTrue(card["text"].startswith("画史一般认为"))
            self.assertEqual(card["text"], snapshot["out"]["cards"][card["card_id"]]["text"])

    def test_fu_lei(self):
        bundle = search.retrieve(QUESTION, [])
        self.assertEqual(bundle["status"], "ok")
        self.assertEqual(bundle["issues"], [])
        self.assertEqual(bundle["entities"], ["傅雷"])
        ranks = bundle["rankings"]
        out = snapshot["out"]
        self.assertEqual([len(set(ranks[k])) for k in ("bm25", "dense", "fused")], [40, 40, 30])
        scores = Counter()
        for term in snapshot["tokenizer"].cut(QUESTION, HMM=False):
            scores.update(out["bm25"]["postings"].get(term, {}))
        self.assertEqual(ranks["bm25"], sorted(scores, key=lambda k: (-scores[k], k))[:40])
        self.assertTrue(set(ranks["dense"]) <= out["vectors"].keys())
        rrf = Counter()
        for route in ("bm25", "dense"):
            for i, key in enumerate(ranks[route]):
                rrf[key] += 1 / (61 + i)
        self.assertEqual(ranks["fused"], sorted(rrf, key=lambda k: (-rrf[k], k))[:30])
        edges = [e for e in snapshot["edges"].values() if "傅雷" in (e["source"], e["target"])]
        hops = {cid for e in edges for cid in out["event_chunks"][e["event_id"]]}
        self.assertEqual(set(ranks["one_hop"]), hops)
        ids = {c["chunk_id"] for c in bundle["chunks"]}
        self.assertEqual(len(ids), 8)
        self.assertTrue(ids <= hops)
        self.assertTrue(any("傅雷" in c["text"] for c in bundle["chunks"]))
        self.assertEqual(bundle["triples"][0]["type"], "WROTE_TO")
        self.assertEqual({e["id"] for e in bundle["triples"][:len(edges)]}, {e["id"] for e in edges})
        self.assertLessEqual(len(bundle["triples"]), 28)
        center = median(c["year"] for c in bundle["chunks"])
        self.assertTrue(0 < len(bundle["background"]) <= 4)
        for c in bundle["background"]:
            self.assertLessEqual(abs(c["year"] - center), 8)
        self.check_citations(bundle)
        bundle["chunks"][0]["text"] += "《伪造引文》"
        with self.assertRaises(AssertionError):
            self.check_citations(bundle)

    def test_triple_priority(self):
        types = ["CREATED", "TRAVELED_TO", "MENTIONS_CONCEPT", "EXHIBITED_AT",
                 "INVOLVES_ORG", "GIFTED_ARTWORK", "TAUGHT", "MOURNED", "WROTE_TO"]
        edges = [dict(id=str(i), source="黄宾虹", target="傅雷", type=t, year=1940+i)
                 for i, t in enumerate(types)]
        others = [dict(edges[-1], id=f"other{i}", target="他人", year=1950) for i in range(30)]
        ranked = search.rank_triples(others + edges, ["傅雷"], 1950)
        self.assertEqual(len(ranked), 28)
        self.assertEqual(ranked[:9], edges[::-1])

    def test_background_boundaries(self):
        rows = [dict(event_id=i, raw_start=i, year=y, text="1月1日，战争爆发。")
                for i, y in enumerate([1931, 1932, 1948, 1949])]
        selected = [dict(event_id=-i, year=y) for i, y in enumerate([1900, 1939, 1941, 1942], 1)]
        self.assertEqual([c["year"] for c in search._background(rows, selected)], [1932, 1948])

    def test_card_cutoffs(self):
        for first, second, count in ((.579, .5, 0), (.580, .5, 1), (.8, .629, 1), (.8, .630, 2)):
            with self.subTest(first=first, second=second):
                self.assertEqual(search.select_cards({"b": second, "a": first}), ["a", "b"][:count])
        card = next(iter(snapshot["out"]["cards"].values()))
        result = search.retrieve(card["text"], [])
        self.assertEqual(result["cards"][0]["card_id"], card["card_id"])
        self.check_citations(result)

    def test_owner_and_missing(self):
        for question in ("", "  \t", None):
            with self.assertRaises(ValueError):
                search.retrieve(question, [])
        owner = search.retrieve("黄宾虹", [])
        self.assertEqual(owner["entities"], [])
        self.assertEqual(owner["rankings"]["one_hop"], [])
        self.assertEqual(owner["triples"], [])
        for query, status in (("ZXQ987654321", "no_hit"),
                              ("傅雷是否在2099年获赠《月球轨道图》？", "not_recorded")):
            result = search.retrieve(query, [{"role": "user", "content": "《月球轨道图》"}])
            self.assertEqual(result["status"], status)
            self.assertIn("未命中" if status == "no_hit" else "未载", result["message"])
            for field in ("chunks", "triples", "background", "cards"):
                self.assertEqual(result[field], [])
            self.assertNotIn("月球轨道图", result["message"])

    def test_missing_route_and_mixed_versions(self):
        with patch.object(search.index, "_encode", side_effect=RuntimeError("missing local BGE")):
            result = search.retrieve(QUESTION, [])
            self.assertEqual(result["rankings"]["dense"], [])
            self.assertTrue(result["rankings"]["bm25"])
            self.assertIn("降级", result["issues"][0])
        with patch.object(search.index, "_encode", return_value=({}, "old")):
            with self.assertRaisesRegex(ValueError, "BGE version mismatch"):
                search.retrieve(QUESTION, [])
        manifest = ROOT / "indexes/manifest.json"
        header = json.loads(manifest.read_bytes())
        header.pop("snapshot_version")
        header["inputs"]["data/alias_map.json"] = sha256(b"other batch").hexdigest()
        header["snapshot_version"] = search.index._digest(header)
        read = Path.read_bytes
        with patch.object(Path, "read_bytes", lambda p: json.dumps(header).encode()
                          if p == manifest else read(p)):
            with self.assertRaisesRegex(ValueError, "alias_map"):
                search.load_snapshot()


if __name__ == "__main__":
    unittest.main(verbosity=2)
