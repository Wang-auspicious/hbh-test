"""Offline event index. BGE_MODEL_PATH overrides project and cached snapshots."""
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
import json
import math
import os
from pathlib import Path

MODEL = "BAAI/bge-small-zh-v1.5"
DIMENSION = 512
CHARS = 384


def _digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":"))
    return sha256(data.encode("utf-8")).hexdigest()


def _unique(rows, key):
    result = {}
    for row in rows:
        name = row[key]
        if not name or name in result:
            raise ValueError(f"invalid or duplicate {key}: {name}")
        result[name] = row
    if not result:
        raise ValueError(f"empty {key} table")
    return result


def _slice(event):
    # Text concatenates retained runs; absolute offsets can skip inline headings.
    raw, text = event["raw_text"], event["text"]
    cursor = 0
    last = event["raw_start"]
    eid = event["event_id"]
    if len(raw) != len(text) or not text.strip() or "??" in text or "\ufffd" in text:
        raise ValueError(f"invalid event text: {eid}")
    for run in event["fragments"]:
        start, end, page = run["start"], run["end"], run["page"]
        if (not last <= start < end <= event["raw_end"] or page < 1
                or (not cursor and (start != last or page != event["page"]))):
            raise ValueError(f"invalid fragment: {eid}")
        for left in range(start, end, CHARS):
            right = min(left + CHARS, end)
            stop = cursor + right - left
            yield dict(chunk_id=f"{eid}@{page}:{left}:{right}", event_id=eid,
                       para_id=event["para_id"], page=page, raw_start=left, raw_end=right,
                       raw_text=raw[cursor:stop], text=text[cursor:stop],
                       year=event["year"], source_type=event["source_type"],
                       posthumous_or_addendum=event["posthumous_or_addendum"],
                       trajectory_eligible=event["trajectory_eligible"])
            cursor = stop
        last = end
    if cursor != len(text) or last != event["raw_end"]:
        raise ValueError(f"incomplete fragments: {eid}")


def _prepare(events, graph, cards):
    versions = events["provenance"]
    for key in ("document_id", "layout_id", "converter", "source", "offsets"):
        if not versions[key] or versions[key] != graph["provenance"][key]:
            raise ValueError(f"graph/event version mismatch: {key}")
    rows = _unique(events["outputs"]["events"], "event_id")
    nodes = _unique(graph["outputs"]["nodes"], "id")
    if {i for i, n in nodes.items() if n["kind"] == "events"} != rows.keys():
        raise ValueError("graph event set mismatch")
    chunks = []
    by_event = {}
    for eid, event in rows.items():
        props = nodes[eid]["properties"]
        if any(props.get(k) != v for k, v in event.items()):
            raise ValueError(f"graph/event mismatch: {eid}")
        parts = list(_slice(event))
        by_event[eid] = [c["chunk_id"] for c in parts]
        chunks.extend(parts)

    adjacency = defaultdict(list)
    for edge in _unique(graph["outputs"]["edges"], "id").values():
        eid = edge["event_id"]
        if eid not in rows or rows[eid]["year"] != edge["year"]:
            raise ValueError(f"invalid edge evidence: {eid}")
        for endpoint in (edge["source"], edge["target"]):
            if endpoint not in nodes:
                raise ValueError(f"unknown endpoint: {endpoint}")
            if endpoint != "黄宾虹" and nodes[endpoint]["kind"] != "events":
                adjacency[endpoint].append(dict(event_id=eid, edge_id=edge["id"]))
    card_map = _unique(cards, "card_id")
    for card in cards:
        if not card["text"].startswith("画史一般认为") or not all(
                card[k] for k in ("scope", "citation", "source", "review_status")):
            raise ValueError(f"invalid review card: {card['card_id']}")
    return dict(chunks=chunks, event_chunks=by_event, adjacency=dict(adjacency),
                cards=card_map)


def _bm25(chunks, nodes):
    try:
        import jieba
    except ImportError as exc:
        raise RuntimeError("blocked: missing jieba for BM25") from exc
    tokenizer = jieba.Tokenizer()
    # Build from the installed dictionary in memory, not a shared temp cache.
    tokenizer.FREQ, tokenizer.total = tokenizer.gen_pfdict(tokenizer.get_dict_file())
    tokenizer.initialized = True
    names = sorted({n["label"] for n in nodes
                    if n["kind"] == "persons" and len(n["label"]) > 1})
    for name in names:
        tokenizer.add_word(name, freq=100000)
    postings = defaultdict(dict)
    lengths = {}
    for chunk in chunks:
        cid = chunk["chunk_id"]
        terms = Counter(t for t in tokenizer.cut(chunk["text"], HMM=False) if t.strip())
        lengths[cid] = sum(terms.values())
        for term, tf in terms.items():
            postings[term][cid] = tf
    n = len(lengths)
    avg = sum(lengths.values()) / n
    k1, b = 1.5, 0.75
    for docs in postings.values():
        idf = math.log((n + 1) / (len(docs) + 0.5))
        for cid, tf in docs.items():
            docs[cid] = idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * lengths[cid] / avg))
    return dict(postings=dict(postings), lengths=lengths, avgdl=avg, k1=k1, b=b,
                jieba_version=jieba.__version__, hmm=False, names=names, name_frequency=100000)


def _model_path():
    missing = f"blocked: missing local {MODEL}"
    if "BGE_MODEL_PATH" in os.environ:
        configured = os.environ["BGE_MODEL_PATH"].strip()
        if not configured or not Path(configured).expanduser().is_dir():
            raise RuntimeError(f"{missing}; BGE_MODEL_PATH is not a snapshot directory")
        return Path(configured).expanduser()
    models = Path(__file__).resolve().parents[1] / "models"
    for root in (models / MODEL, models / MODEL.split("/")[-1]):
        if root.is_dir():
            return root
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    home = Path(os.environ.get("HF_HOME", cache / "huggingface"))
    default = os.environ.get("HUGGINGFACE_HUB_CACHE", home / "hub")
    hub = Path(os.environ.get("HF_HUB_CACHE", default)).expanduser()
    repo = hub / ("models--" + MODEL.replace("/", "--"))
    ref = repo / "refs/main"
    if ref.is_file():
        revision = ref.read_text(encoding="utf-8-sig").strip()
        snapshot = repo / "snapshots" / revision
        if revision and snapshot.is_dir():
            return snapshot
        raise RuntimeError(f"{missing}; cached refs/main has no local snapshot; set BGE_MODEL_PATH")
    # A snapshot copied by revision may have no branch reference.
    snapshots = [p for p in (repo / "snapshots").glob("*") if p.is_dir()]
    if len(snapshots) == 1:
        return snapshots[0]
    if snapshots:
        raise RuntimeError(f"blocked: multiple local {MODEL} snapshots without refs/main; "
                           "select one with BGE_MODEL_PATH")
    raise RuntimeError(
        f"{missing}; no project model or cached snapshot; set BGE_MODEL_PATH "
        "to the offline directory containing config.json, tokenizer and model weights"
    )


def _encode(texts):
    path = _model_path()
    try:
        import torch
        from transformers import BertModel, BertTokenizerFast
        tokenizer = BertTokenizerFast.from_pretrained(str(path), local_files_only=True)
        model, info = BertModel.from_pretrained(str(path), local_files_only=True,
                                                output_loading_info=True)
    except (ImportError, OSError, ValueError, RuntimeError, TypeError) as exc:
        raise RuntimeError(f"blocked: cannot load local {MODEL} with torch/transformers: {exc}") from exc
    if info["missing_keys"] or info["mismatched_keys"] or model.config.hidden_size != DIMENSION:
        raise RuntimeError("blocked: incomplete BGE weights or wrong dimension")
    model.eval()
    result = {}
    ordered = sorted(texts, key=lambda key: len(texts[key]))
    with torch.inference_mode():
        for i in range(0, len(ordered), 16):
            keys = ordered[i:i + 16]
            tokens = tokenizer([texts[k] for k in keys], padding=True,
                               truncation=False, return_tensors="pt")
            if tokens.input_ids.shape[1] > model.config.max_position_embeddings:
                raise ValueError("BGE token limit exceeded")
            cls = model(**tokens).last_hidden_state[:, 0]
            vectors = torch.nn.functional.normalize(cls, dim=1)
            if not torch.allclose(vectors.norm(dim=1), torch.ones(len(keys))):
                raise ValueError("invalid BGE vectors")
            result.update(zip(keys, vectors.tolist(), strict=True))
    files = {}
    for file in sorted(path.iterdir()):
        if file.suffix in {".json", ".txt", ".bin", ".safetensors"}:
            with file.open("rb") as stream:
                files[file.name] = file_digest(stream, "sha256").hexdigest()
    return result, _digest(files)


def build_index(events, graph, cards):
    """Consume the two pipeline envelopes and external card list; no file writes."""
    outputs = _prepare(events, graph, cards)
    chunks = outputs["chunks"]
    outputs["bm25"] = _bm25(chunks, graph["outputs"]["nodes"])
    texts = {c["chunk_id"]: c["text"] for c in chunks}
    if texts.keys() & outputs["cards"].keys():
        raise ValueError("card/chunk ID collision")
    texts.update({k: c["text"] for k, c in outputs["cards"].items()})
    vectors, model_version = _encode(texts)
    outputs["card_vectors"] = {k: vectors.pop(k) for k in outputs["cards"]}
    outputs["vectors"] = vectors
    provenance = dict(events["provenance"], events_version=_digest(events),
                      graph_version=_digest(graph), cards_version=_digest(cards),
                      model=MODEL, model_version=model_version, dimension=DIMENSION,
                      jieba_version=outputs["bm25"]["jieba_version"], schema=1)
    provenance["index_version"] = _digest([provenance, _digest(outputs)])
    counts = {k: len(outputs[k]) for k in ("chunks", "vectors", "adjacency", "cards")}
    counts["events"] = len(outputs["event_chunks"])
    return dict(outputs=outputs, counts=counts, issues=[], provenance=provenance)
