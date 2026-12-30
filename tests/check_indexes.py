"""AC-01/05/23 snapshot checks. Never write or repair the candidate."""
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import socket
import sys
from time import perf_counter
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                  HF_HUB_DISABLE_PROGRESS_BARS="1", TRANSFORMERS_VERBOSITY="error")
from retrieval import index

MANIFEST = "indexes/manifest.json"
PAYLOAD = "indexes/retrieval.json"
DOC = "raw_data/黄賓虹年譜黄賓虹年譜1.doc"
GRAPH = "hbh_events_raw hbh_source_layer hbh_persons hbh_interactions places hbh_locations artworks hbh_creations".split()
TABLES = GRAPH + "alias_map hbh_knowledge_graph page_boundaries paragraphs art_history_cards".split()


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def digest(obj):
    return sha256(canonical(obj)).hexdigest()


def checksum(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read(path):
    return (ROOT / path).read_bytes()


def setUpModule():
    global started, candidate
    started = perf_counter()
    for obj, method in ((socket, "getaddrinfo"), (socket.socket, "connect"),
                        (socket.socket, "connect_ex"), (socket.socket, "sendto")):
        guard = patch.object(obj, method, side_effect=AssertionError("network access"))
        mock = guard.start()
        unittest.addModuleCleanup(guard.stop)
        unittest.addModuleCleanup(mock.assert_not_called)
    snapshot = Snapshot()
    header, result = snapshot.load(read)
    tables = snapshot.inputs(header)
    snapshot.versions(header, result, tables)
    candidate = header, result, tables
    print(f"AC-01/05/23 offline read/versions={perf_counter()-started:.2f}s", flush=True)


def tearDownModule():
    global candidate
    del candidate
    print(f"AC-01/05/23 readback total={perf_counter()-started:.2f}s", flush=True)


class Snapshot(unittest.TestCase):
    def decode(self, data):
        text = data.decode("utf-8")
        self.assertFalse(text.startswith("\ufeff") or "??" in text or "\ufffd" in text)
        obj = json.loads(text)
        self.assertTrue(data == canonical(obj), "noncanonical or duplicate JSON fields")
        return obj

    def load(self, fetch):
        header = self.decode(fetch(MANIFEST))
        self.assertEqual(header["schema"], 1)
        self.assertEqual(header["torch_threads"], 12)
        unsigned = header.copy()
        self.assertEqual(unsigned.pop("snapshot_version"), digest(unsigned), "manifest checksum")
        raw = fetch(PAYLOAD)
        self.assertEqual(header["outputs"], {PAYLOAD: sha256(raw).hexdigest()}, "payload checksum")
        return header, self.decode(raw)

    def inputs(self, header):
        paths = {f"data/{n}.json" for n in TABLES} | {DOC, "config/circles.json", "retrieval/index.py"}
        hashes = {p: checksum(ROOT / p) for p in paths}
        self.assertEqual(header["inputs"], hashes)
        tables = {n: json.loads(read(f"data/{n}.json").decode("utf-8-sig")) for n in TABLES}
        batch = tables["hbh_events_raw"]["provenance"]
        self.assertEqual(batch["source"], DOC)
        self.assertEqual(batch["document_id"], hashes[DOC])
        for k in ("layout_id", "document_id"):
            self.assertEqual(tables["page_boundaries"][k], batch[k])
        for name in GRAPH + ["alias_map", "hbh_knowledge_graph"]:
            meta = tables[name]["provenance"]
            self.assertEqual({k: meta[k] for k in batch}, batch)
            if name in ("hbh_persons", "hbh_interactions", "hbh_knowledge_graph"):
                keys = ({f"data/{n}.json" for n in GRAPH} if name == "hbh_knowledge_graph" else
                        {"config/circles.json", "data/alias_map.json", "data/hbh_events_raw.json",
                         "data/hbh_source_layer.json"})
                self.assertEqual(meta["inputs"], {p: hashes[p] for p in keys})
        return tables

    def versions(self, h, result, tables):
        import jieba
        files = {p.name: checksum(p) for p in index._model_path().iterdir()
                 if p.suffix in (".bin", ".safetensors", ".txt", ".json")}
        with jieba.Tokenizer().get_dict_file() as stream:
            dictionary = sha256(stream.read()).hexdigest()
        packages = {k: version(k) for k in ("torch", "transformers", "tokenizers", "jieba")}
        self.assertEqual(h["dependencies"], dict(model_files=files, jieba_dictionary=dictionary,
                                                packages=packages), "local dependency mismatch")
        self.assertEqual(digest(files), "c6b4308245b018fc4d50e5d6dbd1cd5b2939de1194fb19642fdc8007a7e36524")
        meta = dict(tables["hbh_events_raw"]["provenance"], schema=1, dimension=512,
                    model="BAAI/bge-small-zh-v1.5", model_version=digest(files),
                    events_version=digest(tables["hbh_events_raw"]),
                    graph_version=digest(tables["hbh_knowledge_graph"]),
                    cards_version=digest(tables["art_history_cards"]), jieba_version=jieba.__version__)
        meta["index_version"] = digest([meta, digest(result["outputs"])])
        self.assertEqual(result["provenance"], meta)
        self.assertEqual(h["provenance"], meta)
        self.assertEqual(h["index_version"], meta["index_version"])
        self.assertEqual(h["counts"], result["counts"])
        self.assertEqual(result["issues"], [])
        self.assertEqual(h["issues"], [])
        vocab = h["vocabulary"]
        self.assertEqual(h["vocabulary_version"], digest(vocab))
        self.assertEqual(vocab["dictionary"], dictionary)
        nodes = tables["hbh_knowledge_graph"]["outputs"]["nodes"]
        names = sorted({n["label"] for n in nodes if n["kind"] == "persons" and len(n["label"]) > 1})
        self.assertEqual(vocab["names"], names)
        self.assertEqual(result["outputs"]["bm25"]["names"], names)
        self.assertCountEqual(vocab["aliases"].items(), [(a["alias"], a["person_id"])
                              for a in tables["alias_map"]["outputs"]["aliases"]])
        entities = vocab["entities"]
        self.assertCountEqual(entities, [n["id"] for n in nodes if n["kind"] != "events"])
        for n in nodes:
            if n["kind"] != "events":
                self.assertEqual(entities[n["id"]], [n["kind"], n["label"], n["properties"].get("aliases", [])])

    def evidence(self, out, tables):
        layout = tables["page_boundaries"]
        pages = {p["page"]: p for p in layout["pages"]}
        paras = {}
        for p, bounds in zip(tables["paragraphs"], layout["paragraphs"], strict=True):
            self.assertEqual(p, dict(bounds, raw_para=p["raw_para"]))
            paras[p["para_id"]] = p
        sources = {s["event_id"]: s["source_type"] for s in tables["hbh_source_layer"]["outputs"]["sources"]}
        chunks = {c["chunk_id"]: c for c in out["chunks"]}
        self.assertEqual(len(chunks), len(out["chunks"]))
        used = []
        for e in tables["hbh_events_raw"]["outputs"]["events"]:
            eid = e["event_id"]
            para = paras[e["para_id"]]
            ids = out["event_chunks"][eid]
            expected_ids = [
                f"{eid}@{f['page']}:{a}:{min(a+384, f['end'])}"
                for f in e["fragments"] for a in range(f["start"], f["end"], 384)
            ]
            self.assertEqual(ids, expected_ids, eid)
            used.extend(ids)
            parts = [chunks[i] for i in ids]
            spans = []
            for c in parts:
                a, b = c["raw_start"], c["raw_end"]
                self.assertEqual(c["chunk_id"], f"{eid}@{c['page']}:{a}:{b}")
                page = pages[c["page"]]
                self.assertTrue(page["raw_start"] <= a < b <= page["raw_end"], eid)
                start = para["raw_start"]
                self.assertTrue(start <= a < b <= para["raw_end"], eid)
                self.assertEqual(c["raw_text"], para["raw_para"][a-start:b-start], "original span " + eid)
                self.assertEqual(c["source_type"], sources[eid])
                for k in ("year", "event_id", "para_id", "source_type", "trajectory_eligible", "posthumous_or_addendum"):
                    self.assertEqual(c[k], e[k], eid)
                spans.extend(range(a, b))
            self.assertEqual(spans, [i for f in e["fragments"] for i in range(f["start"], f["end"])])
            for k in ("raw_text", "text"):
                self.assertEqual("".join(c[k] for c in parts), e[k], eid)
        self.assertEqual(used, list(chunks))
        self.assertEqual(out["event_chunks"].keys(), sources.keys())
        expected = defaultdict(list)
        for edge in tables["hbh_knowledge_graph"]["outputs"]["edges"]:
            for node in {edge["source"], edge["target"]} - {"黄宾虹"} - sources.keys():
                expected[node].append(dict(edge_id=edge["id"], event_id=edge["event_id"]))
        self.assertTrue(expected["傅雷"])
        self.assertEqual(out["adjacency"], dict(expected))
        self.assertEqual(out["cards"], {c["card_id"]: c for c in tables["art_history_cards"]})

    def check_bm25(self, out):
        import jieba
        bm = out["bm25"]
        tokenizer = jieba.Tokenizer()
        tokenizer.FREQ, tokenizer.total = tokenizer.gen_pfdict(tokenizer.get_dict_file())
        tokenizer.initialized = True
        for name in bm["names"]:
            tokenizer.add_word(name, freq=100000)
        lengths = {}
        frequencies = defaultdict(dict)
        for chunk in out["chunks"]:
            cid = chunk["chunk_id"]
            words = Counter(w for w in tokenizer.cut(chunk["text"], HMM=False) if w.strip())
            lengths[cid] = sum(words.values())
            for word, count in words.items():
                frequencies[word][cid] = count
        n = len(lengths)
        avg = sum(lengths.values()) / n
        self.assertEqual(bm["lengths"], lengths)
        self.assertEqual((bm["avgdl"], bm["k1"], bm["b"], bm["hmm"], bm["name_frequency"]),
                         (avg, 1.5, 0.75, False, 100000))
        self.assertEqual(bm["postings"].keys(), frequencies.keys())
        for word, hits in frequencies.items():
            actual = bm["postings"][word]
            self.assertEqual(actual.keys(), hits.keys())
            idf = math.log1p((n - len(hits) + .5) / (len(hits) + .5))
            for cid, tf in hits.items():
                norm = 1.5 * (.25 + .75 * lengths[cid] / avg)
                self.assertAlmostEqual(actual[cid], 2.5 * idf * tf / (tf + norm), places=12)

    def test_offline_snapshot(self):
        start = perf_counter()
        h, result, tables = candidate
        out = result["outputs"]
        self.evidence(out, tables)
        self.check_bm25(out)
        self.assertTrue(out["bm25"]["postings"]["傅雷"])
        ready = perf_counter()
        print(f"AC-23 evidence/slices/adjacency/BM25={ready-start:.2f}s", flush=True)

        for missing in (MANIFEST, PAYLOAD):
            def absent(path):
                if path == missing:
                    raise FileNotFoundError(path)
                return read(path)
            with self.assertRaises(FileNotFoundError):
                self.load(absent)
        with self.assertRaisesRegex(AssertionError, "payload checksum"):
            self.load(lambda p: b"{}" if p == PAYLOAD else read(p))
        wrong = dict(h, schema=2)
        with self.assertRaises(AssertionError):
            self.load(lambda p: canonical(wrong) if p == MANIFEST else read(p))
        chunk = out["chunks"][0]
        with patch.dict(chunk, raw_text=""), self.assertRaisesRegex(AssertionError, "original span"):
            self.evidence(out, tables)
        with patch.dict(h["inputs"], {"data/alias_map.json": "old"}), self.assertRaises(AssertionError):
            self.inputs(h)
        with patch.dict(h["dependencies"]["model_files"], {"config.json": "old"}):
            with self.assertRaisesRegex(AssertionError, "local dependency mismatch"):
                self.versions(h, result, tables)
        print(f"AC-01/05/23 rejection checks={perf_counter()-ready:.2f}s", h["counts"], flush=True)


class VectorReplay(unittest.TestCase):
    """Verify every binding and compare one complete offline rebuild."""

    def check_row(self, header, key, text, vector):
        from array import array
        values = array("f", vector)
        self.assertEqual(len(values), 512)
        self.assertEqual(values.tolist(), vector, key)
        self.assertAlmostEqual(math.hypot(*values), 1, places=5)
        if sys.byteorder != "little":
            values.byteswap()
        binding = [header["provenance"]["model_version"], key, text]
        actual = sha256(canonical(binding) + values.tobytes()).hexdigest()
        self.assertEqual(header["vector_checksums"][key], actual, "vector binding " + key)

    def test_vector_replay(self):
        start = perf_counter()
        header, result, tables = candidate
        import torch
        torch.set_num_threads(12)
        self.assertEqual(torch.get_num_threads(), 12)
        self.assertEqual(header["torch_threads"], 12)
        from transformers.utils import logging
        logging.disable_progress_bar()
        out = result["outputs"]
        Snapshot().evidence(out, tables)
        chunks = {c["chunk_id"]: c["text"] for c in out["chunks"]}
        cards = {c["card_id"]: c["text"] for c in tables["art_history_cards"]}
        self.assertTrue(chunks.keys().isdisjoint(cards))
        texts = chunks | cards
        self.assertEqual(texts.keys(), header["vector_checksums"].keys())
        self.assertEqual(out["vectors"].keys(), chunks.keys())
        self.assertEqual(out["card_vectors"].keys(), cards.keys())
        vectors = out["vectors"] | out["card_vectors"]
        for key, text in texts.items():
            self.check_row(header, key, text, vectors[key])
        key = next(iter(chunks))
        with self.assertRaisesRegex(AssertionError, "vector binding"):
            self.check_row(header, key, chunks[key], [-x for x in vectors[key]])
        verified = perf_counter()
        print(f"AC-23 bindings={len(texts)} time={verified-start:.2f}s torch_threads=12", flush=True)

        # Use source order, including ties in the encoder's length sort, not JSON key order.
        rebuilt = index.build_index(tables["hbh_events_raw"], tables["hbh_knowledge_graph"],
                                    tables["art_history_cards"])
        self.assertEqual(torch.get_num_threads(), 12)
        actual = rebuilt["outputs"]
        for field in ("chunks", "event_chunks", "adjacency", "cards", "bm25"):
            self.assertTrue(actual[field] == out[field], field)
        for field in ("vectors", "card_vectors"):
            self.assertEqual(actual[field].keys(), out[field].keys())
            for key, row in actual[field].items():
                self.assertEqual(row, vectors[key], key)
        built = perf_counter()
        print(f"AC-23 BGE recomputed={len(texts)} full rebuild={built-verified:.2f}s", flush=True)
        self.assertEqual(digest(rebuilt), header["outputs"][PAYLOAD], "offline rebuild mismatch")
        print(f"AC-23 byte-identical offline rebuild digest={perf_counter()-built:.2f}s", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
