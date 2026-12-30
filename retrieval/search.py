"""Offline retrieval over one pinned event, graph and index snapshot."""
from collections import defaultdict
from copy import deepcopy
from functools import lru_cache
from hashlib import file_digest, sha256
from importlib.metadata import version
import json
import math
from pathlib import Path
import re
from statistics import median

from retrieval import index


ROOT = Path(__file__).resolve().parents[1]
OWNER = "黄宾虹"
PRIORITY = {
    "WROTE_TO": 0, "MOURNED": 0, "TAUGHT": 0, "GIFTED_ARTWORK": 0,
    "INVOLVES_ORG": 1, "EXHIBITED_AT": 1, "MENTIONS_CONCEPT": 2,
    "TRAVELED_TO": 3, "CREATED": 4,
}
# Only dated chronology entries, not retrospective mentions in letters or notes.
MILESTONE = re.compile(
    r"^\d{1,2}月\d{1,2}日，[^。]{0,50}(?:事变|战争爆发|投降|解放|共和国成立|宪法》颁布|起义爆发)"
)


def _checked_json(root, path, expected):
    raw = (root / path).read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"snapshot mismatch: {path}")
    return json.loads(raw.decode("utf-8-sig"))


def _tokenizer(header, bm):
    import jieba
    tokenizer = jieba.Tokenizer()
    with tokenizer.get_dict_file() as stream:
        if file_digest(stream, "sha256").hexdigest() != header["vocabulary"]["dictionary"]:
            raise ValueError("jieba dictionary mismatch")
        stream.seek(0)
        tokenizer.FREQ, tokenizer.total = tokenizer.gen_pfdict(stream)
    tokenizer.initialized = True
    if jieba.__version__ != bm["jieba_version"]:
        raise ValueError("jieba version mismatch")
    for name in bm["names"]:
        tokenizer.add_word(name, freq=bm["name_frequency"])
    return tokenizer


def load_snapshot(root=ROOT):
    root = Path(root)
    header = json.loads((root / "indexes/manifest.json").read_bytes())
    snapshot = header.pop("snapshot_version")
    vocab = header["vocabulary"]
    if (header["schema"] != 1 or snapshot != index._digest(header)
            or header["vocabulary_version"] != index._digest(vocab) or header["issues"]):
        raise ValueError("invalid snapshot manifest")
    path = "indexes/retrieval.json"
    payload = _checked_json(root, path, header["outputs"][path])
    meta, out = payload["provenance"], payload["outputs"]
    if (meta != header["provenance"] or meta["index_version"] != header["index_version"]
            or meta["model"] != index.MODEL or meta["dimension"] != index.DIMENSION
            or meta["model_version"] != index._digest(header["dependencies"]["model_files"])
            or payload["issues"] or payload["counts"] != header["counts"]):
        raise ValueError("index version mismatch")
    unsigned = meta.copy()
    if unsigned.pop("index_version") != index._digest([unsigned, index._digest(out)]):
        raise ValueError("index content mismatch")

    graph_path = "data/hbh_knowledge_graph.json"
    inputs = header["inputs"]
    graph = _checked_json(root, graph_path, inputs[graph_path])
    if index._digest(graph) != meta["graph_version"]:
        raise ValueError("graph version mismatch")
    for name, expected in inputs.items():
        if name == graph_path:
            continue
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError("invalid input path")
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"snapshot mismatch: {name}")

    chunks = {row["chunk_id"]: row for row in out["chunks"]}
    edges = {row["id"]: row for row in graph["outputs"]["edges"]}
    by_event = defaultdict(list)
    for edge in edges.values():
        by_event[edge["event_id"]].append(edge["id"])
    issues = []
    tokenizer = None
    if out.get("bm25"):
        try:
            tokenizer = _tokenizer(header, out["bm25"])
        except ImportError:
            pass
    if tokenizer is None:
        issues.append("BM25 不可用，检索降级")
    if not out.get("vectors"):
        issues.append("BGE 不可用，检索降级")
    elif out["vectors"].keys() != chunks.keys() or out["card_vectors"].keys() != out["cards"].keys():
        raise ValueError("vector source mismatch")
    return dict(version=snapshot, header=header, out=out, chunks=chunks, edges=edges,
                by_event=by_event, tokenizer=tokenizer, issues=issues)


# A service process keeps one complete batch until explicitly reloaded.
_default_snapshot = lru_cache(maxsize=1)(load_snapshot)


def link_entities(question, vocabulary):
    """Resolve longest spans first; owner aliases consume spans but never seed a hop."""
    terms = {}
    for key, (kind, label, aliases) in vocabulary["entities"].items():
        for term in [label, *aliases]:
            if term:
                terms.setdefault(term, key)
    terms.update(vocabulary["aliases"])
    spans = []
    for term, key in terms.items():
        start = question.find(term)
        while start >= 0:
            spans.append((-len(term), start, key))
            start = question.find(term, start + 1)
    occupied, hits = set(), []
    for size, start, key in sorted(spans):
        span = range(start, start - size)
        if occupied.isdisjoint(span):
            occupied.update(span)
            if key != OWNER:
                hits.append((start, key))
    return list(dict.fromkeys(key for _, key in sorted(hits)))


def _rank(scores, limit):
    return sorted(scores, key=lambda key: (-scores[key], key))[:limit]


def select_cards(scores):
    return [key for key, threshold in zip(_rank(scores, 2), (0.58, 0.63))
            if scores[key] >= threshold]


def _dense(question, snapshot):
    import numpy as np
    import torch
    header = snapshot["header"]
    if torch.get_num_threads() > header["torch_threads"]:
        torch.set_num_threads(header["torch_threads"])
    for package in ("torch", "transformers", "tokenizers"):
        if version(package) != header["dependencies"]["packages"][package]:
            raise ValueError(f"{package} version mismatch")
    vectors, model = index._encode({"query": question})
    if model != header["provenance"]["model_version"]:
        raise ValueError("BGE version mismatch")
    # Both query and stored CLS rows are unit vectors from the same encoder.
    query = np.asarray(vectors["query"])
    out = snapshot["out"]
    scores = np.asarray(list(out["vectors"].values())) @ query
    cards = {key: float(query @ row) for key, row in out["card_vectors"].items()}
    return _rank(dict(zip(out["vectors"], scores)), 40), cards


def rank_chunks(question, snapshot, focus=()):
    out = snapshot["out"]
    issues = list(snapshot["issues"])
    scores = defaultdict(float)
    tokenizer = snapshot["tokenizer"]
    if tokenizer is not None:
        bm = out["bm25"]
        for term in tokenizer.cut(question, HMM=bm["hmm"]):
            for cid, weight in bm["postings"].get(term, {}).items():
                scores[cid] += weight
    sparse = _rank(scores, 40)
    dense, cards = [], {}
    if out.get("vectors"):
        try:
            dense, cards = _dense(question, snapshot)
        except (ImportError, RuntimeError, OSError) as exc:
            if "incomplete BGE weights" in str(exc):
                raise ValueError("invalid BGE snapshot") from exc
            issues.append("BGE 不可用，检索降级")
    if tokenizer is None and not dense:
        raise RuntimeError("BM25 和 BGE 均不可用")

    rrf = defaultdict(float)
    for route in (sparse, dense):
        for position, cid in enumerate(route, 1):
            rrf[cid] += 1 / (60 + position)
    fused = _rank(rrf, 30)
    hops = {}
    anchored = set()
    for key in focus:
        for ref in out["adjacency"].get(key, ()):
            evidence = snapshot["edges"][ref["edge_id"]]["properties"]["evidence"][0]
            for cid in out["event_chunks"][ref["event_id"]]:
                hops[cid] = None
                chunk = snapshot["chunks"][cid]
                if chunk["raw_start"] <= evidence["raw_start"] < chunk["raw_end"]:
                    anchored.add(cid)
    # Prefer the slice bearing the edge evidence over continuations of long letters.
    pool = dict.fromkeys([*fused, *hops])
    final = sorted(pool, key=lambda cid: (cid not in anchored, cid not in hops))[:8]
    return dict(bm25=sparse, dense=dense, fused=fused, one_hop=list(hops),
                final=final, card_scores=cards, issues=issues)


def rank_triples(edges, focus, year=None):
    focus = set(focus) - {OWNER}

    def order(edge):
        linked = edge["source"] in focus or edge["target"] in focus
        distance = abs(edge["year"] - year) if year is not None else 0
        return not linked, PRIORITY[edge["type"]], distance, edge["id"]

    return sorted(edges, key=order)[:28]


def _cited(row):
    # The chronology counts two sui at birth (1865), ninety-two at death (1955).
    return dict(row, age=row["year"] - 1863)


def _background(chunks, selected):
    midpoint = median(c["year"] for c in selected)
    used = {c["event_id"] for c in selected}
    candidates = [c for c in chunks if c["event_id"] not in used
                  and abs(c["year"] - midpoint) <= 8 and MILESTONE.search(c["text"])]
    candidates.sort(key=lambda c: (abs(c["year"] - midpoint), c["raw_start"]))
    return [_cited(c) for c in candidates[:4]]


def _has_anchor(question, snapshot, selected):
    aliases = snapshot["header"]["vocabulary"]["aliases"]
    for name in sorted((a for a, key in aliases.items() if key == OWNER), key=len, reverse=True):
        question = question.replace(name, " ")
    tokenizer = snapshot["tokenizer"]
    if tokenizer:
        terms = tokenizer.cut(question, HMM=False)
    else:
        terms = (question[i:i+2] for i in range(len(question)-1))
    return any(len(term) > 1 and term not in {"什么", "如何", "是否", "哪里", "哪些", "何时", "请问"}
               and any(term in c["text"] for c in selected) for term in terms)


def retrieve(question, history=(), *, snapshot=None):
    """Return extractive evidence only. Conversation text is never a source."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("empty question")
    question = question.strip()
    if snapshot is None:
        snapshot = _default_snapshot()
    vocab = snapshot["header"]["vocabulary"]
    focus = link_entities(question, vocab)
    ranks = rank_chunks(question, snapshot, focus)
    out = snapshot["out"]
    selected = [_cited(snapshot["chunks"][cid]) for cid in ranks["final"]]
    cards = [dict(out["cards"][key], cosine=ranks["card_scores"][key])
             for key in select_cards(ranks["card_scores"])]
    year_match = re.search(r"(?<!\d)(\d{4})(?!\d)", question)
    year = int(year_match[1]) if year_match else None
    titles = re.findall(r"《([^》]+)》|“([^”]+)”", question)
    references = [c["text"] for c in selected + cards]
    supported = all(any((title or quote) in text for text in references)
                    for title, quote in titles)
    if year is not None:
        supported &= any(c["year"] == year or str(year) in c["text"] for c in selected)
    # Dense nearest neighbours exist even for nonsense. Do not cite them on their own.
    matched = bool(ranks["one_hop"] or _has_anchor(question, snapshot, selected))
    if not matched:
        selected = []
    result = dict(snapshot_version=snapshot["version"], entities=focus, rankings=ranks,
                  issues=ranks["issues"], chunks=[], triples=[], background=[], cards=[])
    if not (matched or cards) or not supported:
        result.update(status="not_recorded" if matched else "no_hit",
                      message="所检史料未载。" if matched else "未命中相关证据，不能断言史料未载。")
        return result

    edge_ids = {ref["edge_id"] for key in focus for ref in out["adjacency"].get(key, ())}
    for chunk in selected:
        edge_ids.update(snapshot["by_event"].get(chunk["event_id"], ()))
    triples = rank_triples((snapshot["edges"][key] for key in edge_ids), focus, year)
    cited = [dict(_cited(deepcopy(e)), page=e["properties"]["evidence"][0]["page"])
             for e in triples]
    result.update(status="ok", message="", chunks=selected, triples=cited, cards=cards,
                  background=_background(out["chunks"], selected) if selected else [])
    return result
