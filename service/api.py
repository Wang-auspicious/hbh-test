"""Offline extractive answers. Only indexed text can become an answer sentence."""
import asyncio
from functools import lru_cache
import json
from pathlib import Path
import re

from fastapi import HTTPException
from fastapi.responses import JSONResponse

from retrieval import search
from service.entry import API, ASK, ENTRY, HEALTH, ROOT, arguments, route, run_listener


@lru_cache(maxsize=1)
def load(root=ROOT):
    root = Path(root)
    snapshot = search.load_snapshot(root)
    people = json.loads((root / "data/hbh_persons.json").read_bytes())["outputs"]["persons"]
    places = json.loads((root / "data/places.json").read_bytes())["outputs"]["places"]
    targets = {p["person_id"]: ("人物", p["standard_name"]) for p in people
               if p["total"] and not p["is_scholar_source"] and p["person_id"] != search.OWNER}
    targets.update({p["place_id"]: ("地名", p["name"]) for p in places if not p["scenic_only"]})
    snapshot["targets"] = targets
    return snapshot


def health(snapshot=None):
    snapshot = snapshot or load()
    return dict(status="degraded" if snapshot["issues"] else "ok",
                index_version=snapshot["header"]["index_version"],
                snapshot_version=snapshot["version"], retrieval=True, generation=False,
                reason="仅使用本地检索证据", warnings=snapshot["issues"])


def excerpts(chunk, focus, targets):
    # Preserve source wording; include the location context even in long letters.
    sentences = re.findall(r"[^。！？\n]+[。！？]?", chunk["text"])
    primary = next((s for s in sentences if any(name in s for name in focus)), None)
    if sentences:
        yield primary or sentences[0]
    for sentence in sentences:
        if sentence != (primary or sentences[0]) and any(
                kind == "地名" and label in sentence for kind, label in targets.values()):
            yield sentence
            break


def assemble(bundle, snapshot):
    claims, mentions, lines = [], [], []
    vocab = snapshot["header"]["vocabulary"]
    focus = [vocab["entities"][key][1] for key in bundle["entities"]]
    for chunk in bundle["chunks"]:
        edges = [e["id"] for e in bundle["triples"] if e["event_id"] == chunk["event_id"]
                 and e["page"] == chunk["page"] and any(
                     chunk["raw_start"] <= ref["raw_start"] < chunk["raw_end"]
                     for ref in e["properties"]["evidence"])]
        for text in excerpts(chunk, focus, snapshot["targets"]):
            cid = f"fact-{len(claims)+1}"
            claims.append(dict(claim_id=cid, type="fact", text=text, year=chunk["year"],
                               age_sui=chunk["age"], pages=[chunk["page"]],
                               event_ids=[chunk["event_id"]], chunk_ids=[chunk["chunk_id"]],
                               edge_ids=edges))
            badges = []
            for key in search.link_entities(text, vocab):
                target = snapshot["targets"].get(key)
                if target:
                    kind, label = target
                    mentions.append(dict(type=kind, id=key, display_name=label, claim_id=cid))
                    badges.append(f"[[{kind}:{label}]]")
            lines.append(f'{chunk["year"]}年（虚岁{chunk["age"]}，年谱第{chunk["page"]}页）'
                         + text + "".join(badges))

    for card in bundle["cards"]:
        text = card["text"]
        if not text.startswith("画史一般认为"):
            raise ValueError("unlabelled review")
        claims.append(dict(claim_id=f'review-{card["card_id"]}', type="review",
                           text=text, card_ids=[card["card_id"]]))
        lines.append(text)
    return dict(mode="evidence", answer="\n".join(lines) or bundle["message"],
                claims=claims, mentions=mentions, warnings=bundle["issues"],
                index_version=snapshot["header"]["index_version"],
                **{k: bundle[k] for k in ("snapshot_version", "status", "chunks", "triples",
                                         "cards", "background", "rankings")})


def ask(request, snapshot=None):
    snapshot = snapshot or load()
    if not isinstance(request, dict) or set(request) != {"question", "history", "index_version"}:
        raise HTTPException(400, "Invalid ask request")
    question, history = request["question"], request["history"]
    if not isinstance(question, str) or not question.strip() or not isinstance(history, list):
        raise HTTPException(400, "Invalid question or history")
    version = snapshot["header"]["index_version"]
    if request["index_version"] != version or any(
            not isinstance(turn, dict) or turn.get("index_version", version) != version
            for turn in history):
        raise HTTPException(409, "Index version mismatch")
    bundle = search.retrieve(question, history[-6:], snapshot=snapshot)
    return assemble(bundle, snapshot)


def serve(root=ROOT, api_origin=API, entry_origin=ENTRY):
    snapshot = load(root)
    # Initialize local model imports before accepting any timed request.
    snapshot["issues"] = search.rank_chunks("年谱", snapshot)["issues"]

    async def dispatch(request):
        if request.scope["query_string"]:
            raise HTTPException(404)
        if route(request) == HEALTH:
            return JSONResponse(health(snapshot))
        if route(request) != ASK:
            raise HTTPException(404)
        try:
            data = json.loads(request.state.body.decode("utf-8"))
        except (ValueError, RecursionError):
            raise HTTPException(400, "Invalid JSON")
        try:
            return JSONResponse(await asyncio.to_thread(ask, data, snapshot))
        except (ValueError, RuntimeError):
            raise HTTPException(503, "本地检索不可用，请检查索引和模型版本")

    run_listener(entry_origin, api_origin, dispatch, backend=True)


if __name__ == "__main__":
    serve(**arguments())
