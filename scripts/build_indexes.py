"""Build the offline retrieval envelope; publish its manifest last."""
from hashlib import sha256, file_digest
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys
from time import perf_counter

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                  HF_HUB_DISABLE_PROGRESS_BARS="1", TRANSFORMERS_VERBOSITY="error")
from retrieval import index


GRAPH = ("hbh_events_raw", "hbh_source_layer", "hbh_persons", "hbh_interactions",
         "places", "hbh_locations", "artworks", "hbh_creations")
SOCIAL = ("hbh_events_raw", "hbh_source_layer", "alias_map")
TABLES = GRAPH + ("alias_map", "hbh_knowledge_graph", "page_boundaries",
                  "paragraphs", "art_history_cards")
DOC = "raw_data/黄賓虹年譜黄賓虹年譜1.doc"
MODEL_VERSION = "c6b4308245b018fc4d50e5d6dbd1cd5b2939de1194fb19642fdc8007a7e36524"
OUTPUT = "indexes/retrieval.json"
THREADS = 12


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def encode(value):
    text = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":"))
    if "??" in text or "\ufffd" in text:
        raise ValueError("invalid snapshot text")
    return text.encode("utf-8")


def dependencies():
    import jieba
    model = index._model_path()
    files = {p.name: digest(p) for p in model.iterdir()
             if p.suffix in {".json", ".txt", ".safetensors", ".bin"}}
    if index._digest(files) != MODEL_VERSION:
        raise ValueError("local BGE snapshot mismatch")
    with jieba.Tokenizer().get_dict_file() as stream:
        dictionary = file_digest(stream, "sha256").hexdigest()
    return dict(model_files=files, jieba_dictionary=dictionary,
                packages={k: version(k) for k in ("jieba", "torch", "transformers", "tokenizers")})


def read_batch():
    inputs = {p: digest(ROOT / p) for p in (DOC, "config/circles.json", "retrieval/index.py")}
    tables = {}
    for name in TABLES:
        path = f"data/{name}.json"
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha256(raw).hexdigest()
        tables[name] = json.loads(raw.decode("utf-8-sig"))
    batch = tables["hbh_events_raw"]["provenance"]
    pages = tables["page_boundaries"]
    if (batch["source"] != DOC or inputs[DOC] != batch["document_id"]
            or any(pages[k] != batch[k] for k in ("document_id", "layout_id"))):
        raise ValueError("document/page version mismatch")
    for name in GRAPH + ("alias_map", "hbh_knowledge_graph"):
        meta = tables[name]["provenance"]
        if any(meta[k] != v for k, v in batch.items()):
            raise ValueError(f"{name}: batch mismatch")
    for name in ("hbh_knowledge_graph", "hbh_persons", "hbh_interactions"):
        paths = [f"data/{n}.json" for n in (GRAPH if name == "hbh_knowledge_graph" else SOCIAL)]
        if name != "hbh_knowledge_graph":
            paths.append("config/circles.json")
        if tables[name]["provenance"]["inputs"] != {p: inputs[p] for p in paths}:
            raise ValueError(f"{name}: stale inputs")
    return tables, inputs


def vector_checksums(outputs):
    # Bind each normalized float32 row to its source, independently of JSON order.
    from struct import Struct
    row = Struct("<512f")
    checksums = {}
    for records, key, vectors in (
        (outputs["chunks"], "chunk_id", outputs["vectors"]),
        (outputs["cards"].values(), "card_id", outputs["card_vectors"]),
    ):
        for record in records:
            cid = record[key]
            prefix = encode([MODEL_VERSION, cid, record["text"]])
            checksums[cid] = sha256(prefix + row.pack(*vectors[cid])).hexdigest()
    return checksums


def build_indexes():
    start = perf_counter()
    tables, inputs = read_batch()
    deps = dependencies()
    import torch
    torch.set_num_threads(THREADS)
    threads = torch.get_num_threads()
    if threads != THREADS:
        raise RuntimeError("unexpected torch thread count")
    from transformers.utils import logging
    logging.disable_progress_bar()
    ready = perf_counter()
    print(f"inputs/dependencies={ready-start:.2f}s torch_threads={threads}", flush=True)
    result = index.build_index(tables["hbh_events_raw"], tables["hbh_knowledge_graph"],
                               tables["art_history_cards"])
    built = perf_counter()
    print(f"BM25/adjacency/full BGE={built-ready:.2f}s", flush=True)
    meta = result["provenance"]
    if torch.get_num_threads() != threads or meta["model_version"] != MODEL_VERSION or dependencies() != deps:
        raise ValueError("model or dictionary changed during build")
    nodes = tables["hbh_knowledge_graph"]["outputs"]["nodes"]
    vocabulary = {
        "aliases": {a["alias"]: a["person_id"] for a in tables["alias_map"]["outputs"]["aliases"]},
        "entities": {n["id"]: [n["kind"], n["label"], n["properties"].get("aliases", [])]
                     for n in nodes if n["kind"] != "events"},
        "names": result["outputs"]["bm25"]["names"],
        "dictionary": deps["jieba_dictionary"],
    }
    payload = encode(result)
    manifest = dict(schema=1, inputs=inputs, dependencies=deps, vocabulary=vocabulary,
                    torch_threads=threads, vector_checksums=vector_checksums(result["outputs"]),
                    vocabulary_version=index._digest(vocabulary), provenance=meta,
                    index_version=meta["index_version"], counts=result["counts"], issues=[],
                    outputs={OUTPUT: sha256(payload).hexdigest()})
    manifest["snapshot_version"] = index._digest(manifest)
    header = encode(manifest)
    for path, expected in inputs.items():
        if digest(ROOT / path) != expected:
            raise ValueError(f"{path}: input changed during build")
    (ROOT / "indexes").mkdir(exist_ok=True)
    (ROOT / OUTPUT).write_bytes(payload)
    (ROOT / "indexes/manifest.json").write_bytes(header)
    end = perf_counter()
    print(f"verify/serialize/publish={end-built:.2f}s total={end-start:.2f}s", flush=True)
    return manifest


if __name__ == "__main__":
    print(build_indexes()["counts"])
