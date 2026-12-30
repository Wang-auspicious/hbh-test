"""AC-23: offline index checks against the current data tables."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import socket
import sys
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from retrieval import index


def read(name):
    return json.loads((ROOT / "data" / (name + ".json")).read_text(encoding="utf-8-sig"))


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":")).encode("utf-8")).hexdigest()


class OfflineIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target, method in ((socket.socket, "connect"), (socket.socket, "connect_ex"),
                               (socket, "getaddrinfo")):
            guard = patch.object(target, method, side_effect=AssertionError("network access"))
            setattr(cls, method, guard.start())
            cls.addClassCleanup(guard.stop)
        cls.inputs = (read("hbh_events_raw"), read("hbh_knowledge_graph"),
                      read("art_history_cards"))
        cls.pages = read("page_boundaries")
        cls.paras = {p["para_id"]: p for p in read("paragraphs")}
        cls.sources = {s["event_id"]: s["source_type"]
                       for s in read("hbh_source_layer")["outputs"]["sources"]}

    def tearDown(self):
        for guard in (self.connect, self.connect_ex, self.getaddrinfo):
            guard.assert_not_called()

    def check_chunks(self, out):
        events, graph, cards = self.inputs
        pages = {p["page"]: p for p in self.pages["pages"]}
        chunks = {c["chunk_id"]: c for c in out["chunks"]}
        self.assertEqual(len(chunks), len(out["chunks"]))
        used = []
        for event in events["outputs"]["events"]:
            eid = event["event_id"]
            ids = out["event_chunks"][eid]
            used.extend(ids)
            para = self.paras[event["para_id"]]
            parts = [chunks[i] for i in ids]
            spans = []
            for c in parts:
                start, end = c["raw_start"], c["raw_end"]
                pg = pages[c["page"]]
                self.assertTrue(pg["raw_start"] <= start < end <= pg["raw_end"])
                self.assertTrue(para["raw_start"] <= start < end <= para["raw_end"])
                offset = start - para["raw_start"]
                self.assertEqual(c["raw_text"], para["raw_para"][offset:offset + end - start])
                self.assertEqual((c["event_id"], c["para_id"], c["year"], c["source_type"]),
                                 (eid, para["para_id"], event["year"], self.sources[eid]))
                spans.extend(range(start, end))
            self.assertEqual(spans, [i for f in event["fragments"]
                                     for i in range(f["start"], f["end"])])
            for key in ("raw_text", "text"):
                self.assertEqual("".join(c[key] for c in parts), event[key])
        self.assertCountEqual(used, list(chunks))
        self.assertEqual(set(out["event_chunks"]), self.sources.keys())
        expected = defaultdict(list)
        event_ids = set(out["event_chunks"])
        for edge in graph["outputs"]["edges"]:
            for node in {edge["source"], edge["target"]} - {"黄宾虹"} - event_ids:
                expected[node].append({"edge_id": edge["id"], "event_id": edge["event_id"]})
        self.assertEqual(out["adjacency"], expected)
        self.assertTrue(expected["傅雷"])
        self.assertEqual(out["cards"], {c["card_id"]: c for c in cards})
        self.assertTrue(chunks.keys().isdisjoint(out["cards"]))

    def test_01_page_evidence_and_adjacency(self):
        out = index._prepare(*self.inputs)
        self.check_chunks(out)
        print(f"AC-23 events={len(out['event_chunks'])} chunks={len(out['chunks'])} "
              f"entities={len(out['adjacency'])} evidence_errors=0", flush=True)
        out["chunks"][0]["raw_start"] += 1
        with self.assertRaises(AssertionError):
            self.check_chunks(out)

    def test_02_versions(self):
        events, graph, cards = self.inputs
        for key in ("document_id", "layout_id"):
            self.assertEqual(events["provenance"][key], self.pages[key])
            bad = dict(graph, provenance=dict(graph["provenance"], **{key: "other"}))
            with self.assertRaisesRegex(ValueError, key):
                index.build_index(events, bad, cards)

    def test_03_bm25(self):
        chunks = index._prepare(*self.inputs)["chunks"]
        nodes = self.inputs[1]["outputs"]["nodes"]
        bm = index._bm25(chunks, nodes)
        import jieba
        tokenizer = jieba.Tokenizer()
        tokenizer.FREQ, tokenizer.total = tokenizer.gen_pfdict(tokenizer.get_dict_file())
        tokenizer.initialized = True
        for name in bm["names"]:
            tokenizer.add_word(name, freq=bm["name_frequency"])
        self.assertIn("傅雷", tokenizer.lcut("黄宾虹晚年与傅雷的交往", HMM=False))
        counts = {}
        lengths = {}
        for c in chunks:
            words = Counter(t for t in tokenizer.cut(c["text"], HMM=False) if t.strip())
            lengths[c["chunk_id"]] = sum(words.values())
            if words["傅雷"]:
                counts[c["chunk_id"]] = words["傅雷"]
        self.assertTrue(counts)
        self.assertEqual(lengths, bm["lengths"])
        hits = bm["postings"]["傅雷"]
        self.assertEqual(hits.keys(), counts.keys())
        n, df = len(chunks), len(counts)
        for cid, tf in counts.items():
            norm = lengths[cid] * n / sum(lengths.values())
            score = math.log1p((n - df + .5) / (df + .5)) * 2.5 * tf / (tf + 1.5 * (.25 + .75 * norm))
            self.assertAlmostEqual(hits[cid], score)
        print(f"AC-23 BM25 傅雷 df={df} score_errors=0", flush=True)

    def test_04_missing_model_blocks(self):
        with patch.dict(os.environ, BGE_MODEL_PATH="tests/test_index.py"):
            with self.assertRaisesRegex(RuntimeError, "blocked: missing local"):
                index._encode({"query": "傅雷"})

    def test_05_offline_build(self):
        result = index.build_index(*self.inputs)
        out = result["outputs"]
        self.check_chunks(out)
        meta = result["provenance"].copy()
        self.assertEqual(meta["model"], "BAAI/bge-small-zh-v1.5")
        self.assertEqual(meta["dimension"], 512)
        self.assertRegex(meta["model_version"], r"^[0-9a-f]{64}$")
        for key in ("document_id", "layout_id"):
            self.assertEqual(meta[key], self.pages[key])
        for name, table in zip(("events", "graph", "cards"), self.inputs):
            self.assertEqual(meta[name + "_version"], digest(table))
        version = meta.pop("index_version")
        self.assertEqual(version, digest([meta, digest(out)]))
        self.assertEqual(set(out["vectors"]), {c["chunk_id"] for c in out["chunks"]})
        self.assertEqual(out["card_vectors"].keys(), out["cards"].keys())
        for vectors in (out["vectors"], out["card_vectors"]):
            for vector in vectors.values():
                self.assertEqual(len(vector), 512)
                self.assertAlmostEqual(math.hypot(*vector), 1, places=5)
        self.assertNotEqual(*list(out["vectors"].values())[:2])
        print(f"AC-23 BGE vectors={len(out['vectors'])} dimension=512 version_errors=0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
