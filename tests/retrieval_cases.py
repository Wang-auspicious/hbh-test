"""AC-23: check the wire answer against the candidate, not the answer builder."""
from collections import Counter
import os
from statistics import median
from unittest.mock import patch

from retrieval import search

QUESTION = "黄宾虹晚年与傅雷的交往"
MISSING = "傅雷是否在2099年获赠《月球轨道图》？"


def citations(t, result, snapshot):
    t.assertEqual(result["mode"], "evidence")
    t.assertEqual(result["index_version"], snapshot["header"]["index_version"])
    t.assertEqual(result["snapshot_version"], snapshot["version"])
    chunks = {c["chunk_id"]: c for c in result["chunks"]}
    edges = {e["id"]: e for e in result["triples"]}
    cards = {c["card_id"]: c for c in result["cards"]}
    for c in result["chunks"] + result["background"]:
        original = snapshot["chunks"][c["chunk_id"]]
        t.assertEqual(c, dict(original, age=original["year"] - 1863))
        t.assertGreater(c["page"], 0)
    for key, edge in edges.items():
        original = snapshot["edges"][key]
        ref = original["properties"]["evidence"][0]
        t.assertEqual(edge, dict(original, age=original["year"] - 1863, page=ref["page"]))
        t.assertEqual(edge["event_id"], ref["event_id"])
    for key, card in cards.items():
        t.assertEqual(card["text"], snapshot["out"]["cards"][key]["text"])
        t.assertTrue(card["text"].startswith("画史一般认为"))

    claims = result["claims"]
    t.assertTrue(claims)
    t.assertEqual(len({c["claim_id"] for c in claims}), len(claims))
    t.assertEqual(len(result["answer"].splitlines()), len(claims))
    t.assertEqual({m["claim_id"] for m in result["mentions"]} -
                  {c["claim_id"] for c in claims if c["type"] == "fact"}, set())
    reviews = []
    for line, claim in zip(result["answer"].splitlines(), claims, strict=True):
        text = claim["text"]
        t.assertTrue(text.strip())
        if claim["type"] == "review":
            t.assertEqual(set(claim), {"type", "text", "claim_id", "card_ids"})
            key, = claim["card_ids"]
            reviews.append(key)
            t.assertEqual(line, cards[key]["text"])
            t.assertEqual(line, text)
            continue
        t.assertEqual(claim["type"], "fact")
        t.assertNotIn("card_ids", claim)
        key, = claim["chunk_ids"]
        c = chunks[key]
        t.assertIn(text, c["text"])
        t.assertEqual(claim["pages"], [c["page"]])
        t.assertEqual(claim["year"], c["year"])
        t.assertEqual(claim["age_sui"], c["year"] - 1863)
        t.assertEqual(claim["event_ids"], [c["event_id"]])
        for eid in claim["edge_ids"]:
            e = edges[eid]
            t.assertEqual((e["event_id"], e["page"]), (c["event_id"], c["page"]))
        expected = f'{c["year"]}年（虚岁{c["age"]}，年谱第{c["page"]}页）' + text
        for m in result["mentions"]:
            if m["claim_id"] != claim["claim_id"]:
                continue
            kind, label, aliases = snapshot["header"]["vocabulary"]["entities"][m["id"]]
            t.assertEqual(m["display_name"], label)
            t.assertEqual(m["type"], {"places": "地名", "persons": "人物"}[kind])
            t.assertTrue(any(term in text for term in [label, *aliases]))
            expected += f'[[{m["type"]}:{label}]]'
        t.assertEqual(line, expected)
    t.assertCountEqual(reviews, cards.keys())


def evidence(t, result, snapshot):
    citations(t, result, snapshot)
    t.assertEqual(result["status"], "ok")
    t.assertEqual(result["warnings"], [])
    t.assertIn("[[人物:傅雷]]", result["answer"])
    t.assertIn("[[地名:上海]]", result["answer"])
    t.assertTrue(any(c.get("edge_ids") and "傅雷" in c["text"] for c in result["claims"]))
    ranks = result["rankings"]
    out = snapshot["out"]
    sparse = Counter()
    for term in snapshot["tokenizer"].cut(QUESTION, HMM=False):
        sparse.update(out["bm25"]["postings"].get(term, {}))
    t.assertEqual(ranks["bm25"], sorted(sparse, key=lambda k: (-sparse[k], k))[:40])
    fusion = Counter()
    for route in ("bm25", "dense"):
        t.assertEqual(len(ranks[route]), 40)
        t.assertEqual(len(set(ranks[route])), 40)
        t.assertTrue(set(ranks[route]) <= out["vectors"].keys())
        for i, key in enumerate(ranks[route], 1):
            fusion[key] += 1 / (60 + i)
    t.assertEqual(ranks["fused"], sorted(fusion, key=lambda k: (-fusion[k], k))[:30])
    links = [e for e in snapshot["edges"].values() if "傅雷" in (e["source"], e["target"])]
    hops = {cid for e in links for cid in out["event_chunks"][e["event_id"]]}
    t.assertEqual(set(ranks["one_hop"]), hops)
    t.assertEqual(ranks["final"], [c["chunk_id"] for c in result["chunks"]])
    t.assertEqual(len(set(ranks["final"])), 8)
    t.assertTrue(set(ranks["final"]) <= hops)
    priority = dict(WROTE_TO=0, MOURNED=0, TAUGHT=0, GIFTED_ARTWORK=0, INVOLVES_ORG=1,
                    EXHIBITED_AT=1, MENTIONS_CONCEPT=2, TRAVELED_TO=3, CREATED=4)
    events = {c["event_id"] for c in result["chunks"]}
    eligible = [e for e in snapshot["edges"].values() if e["event_id"] in events or e in links]
    eligible.sort(key=lambda e: (e not in links, priority[e["type"]], e["id"]))
    t.assertEqual([e["id"] for e in result["triples"]], [e["id"] for e in eligible[:28]])
    t.assertEqual(result["triples"][0]["type"], "WROTE_TO")
    center = median(c["year"] for c in result["chunks"])
    t.assertTrue(0 < len(result["background"]) <= 4)
    for c in result["background"]:
        t.assertLessEqual(abs(c["year"] - center), 8)
    for first, second, count in ((.579, .5, 0), (.580, .5, 1), (.8, .629, 1), (.8, .630, 2)):
        t.assertEqual(search.select_cards({"a": first, "b": second}), ["a", "b"][:count])
    with patch.dict(os.environ, BGE_MODEL_PATH=""):
        degraded = search.retrieve(QUESTION, snapshot=snapshot)
    t.assertEqual(degraded["rankings"]["dense"], [])
    t.assertTrue(degraded["chunks"])
    t.assertIn("降级", degraded["issues"][0])

    # A real card ID is still not a valid source for a chronology sentence.
    fact = next(c for c in result["claims"] if c["type"] == "fact" and "傅雷" in c["text"])
    contaminated = dict(fact, card_ids=[next(iter(out["cards"]))])
    mixed = dict(result, claims=[contaminated if c is fact else c for c in result["claims"]])
    with t.assertRaises(AssertionError):
        citations(t, mixed, snapshot)

    # A matching event/page alone cannot justify a link to another slice.
    edges = {edge["id"]: edge for edge in result["triples"]}
    for claim in result["claims"]:
        if claim["type"] != "fact":
            continue
        chunk = snapshot["chunks"][claim["chunk_ids"][0]]
        for key in claim["edge_ids"]:
            refs = edges[key]["properties"]["evidence"]
            t.assertTrue(any(ref["event_id"] == chunk["event_id"]
                             and ref["page"] == chunk["page"]
                             and chunk["raw_start"] <= ref["raw_start"] < chunk["raw_end"]
                             for ref in refs), (claim["claim_id"], key))
