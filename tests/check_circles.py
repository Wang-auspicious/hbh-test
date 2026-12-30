"""AC-08: independently replay the role index on original paragraph coordinates."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest import TestCase

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline.people import extract_interactions
from scripts.build_circles import CONCORDANCE, ADJUDICATIONS, decide

ORDER = "书画同道 金石考古 诗文师友 出版传媒 教育弟子 政商护持".split()
VERSION = "1.3.3-r1"


def unique(pairs):
    obj = dict(pairs)
    assert len(obj) == len(pairs), "duplicate JSON key"
    return obj


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def replay(events, aliases, paragraphs):
    # Project raw offsets into event space without using the builder's span helper.
    index = {}
    for role, entries in CONCORDANCE.items():
        assert role in ORDER + ["社团"]
        for line in entries.splitlines():
            if line:
                pid, start, delta, cue = line.split()
                index.setdefault(int(start), []).append((pid, role, int(delta), cue))
    expected = defaultdict(dict)
    for event in events:
        p = paragraphs[event["para_id"]]
        points = []
        for f in event["fragments"]:
            assert any(g["page"] == f["page"] and g["start"] <= f["start"] < f["end"] <= g["end"]
                       for g in p["fragments"])
            points.extend((i, f["page"]) for i in range(f["start"], f["end"]))
        raw = "".join(p["raw_para"][i-p["raw_start"]] for i, page in points)
        assert raw == event["raw_text"] and len(raw) == len(event["text"])
        for i, (start, page) in enumerate(points):
            for pid, role, delta, cue in index.pop(start, []):
                token = max((a for a in aliases if event["text"].startswith(a, i)), key=len)
                name = aliases[token]
                assert name["person_id"] == pid and not name["is_scholar_source"]
                j = i + delta
                assert j >= 0 and event["text"][j:j+len(cue)] == cue
                a = max(0, min(i, j)-12)
                b = min(len(raw), max(i+len(token), j+len(cue))+16)
                spans = []
                for offset, sheet in points[a:b]:
                    if spans and sheet == spans[-1]["page"] and offset == spans[-1]["raw_end"]:
                        spans[-1]["raw_end"] += 1
                    else:
                        spans.append(dict(event_id=event["event_id"], para_id=p["para_id"],
                                          raw_start=offset, raw_end=offset+1, page=sheet, rule_id="REQ-08"))
                key = role, event["event_id"]
                assert key not in expected[pid]
                expected[pid][key] = dict(
                    role=role, cue=cue, event_id=event["event_id"], para_id=p["para_id"],
                    year=event["year"], page=page, alias=token, raw_start=start,
                    raw_end=points[i+len(token)-1][0]+1, evidence_spans=spans, basis=raw[a:b],
                    source_type=event["source_type"], confidence=event["confidence"],
                    reviewer="scripts/build_circles.py:source-check", review_status="unreviewed")
    assert not index and expected
    return expected


def validate(record, pid, evidence):
    assert record["person_id"] == pid and record["version"] == VERSION
    seen = set()
    for row in record["roles"]:
        key = row["role"], row["event_id"]
        assert key not in seen and row == evidence.get(key), (pid, key)
        seen.add(key)
    assert seen == evidence.keys()
    votes = Counter(role for role, eid in evidence)
    counts = [votes[c] for c in ORDER]
    assert max(counts) > 0 and record["votes"] == dict(zip(ORDER, counts))
    review = ADJUDICATIONS.get(pid)
    assert record["adjudication"] == review
    verified = None
    if review is not None:
        verified = review["primary"]
        assert verified in ORDER and (verified, review["event_id"]) in evidence
        assert review["version"] == VERSION and review["reviewer"] and review["basis"]
    assert record["verified_primary"] == verified
    assert record["primary_circle"] == (verified or ORDER[counts.index(max(counts))])
    assert record["cross_circle"] is bool(sum(counts[:3]) and (counts[5] or votes["社团"]))


def boundaries():
    art, seal = ORDER[:2]
    rows = [dict(role=c, event_id=e) for c in (seal, art) for e in ("a", "b")]
    main, cross, votes = decide(rows + [rows[0]])
    assert main == art and not cross and votes[seal] == votes[art] == 2
    assert decide(rows, seal)[0] == seal
    assert decide(rows + [dict(role=seal, event_id="c")])[0] == seal
    assert decide(rows + [dict(role="社团", event_id="a")])[1]
    assert not decide([dict(role=c, event_id="a") for c in ORDER[3:]])[1]
    for invalid, primary in [([], None), (rows, ORDER[-1]), ([dict(role="社团", event_id="a")], None)]:
        with TestCase().assertRaises(ValueError):
            decide(invalid, primary)


def main():
    result = read("config/circles.json")
    paths = ["data/hbh_events_raw.json", "data/alias_map.json"]
    source, names = map(read, paths)
    doc = Path("raw_data/黄賓虹年譜黄賓虹年譜1.doc")
    provenance = source["provenance"]
    assert names["provenance"] == provenance and doc.as_posix() == provenance["source"]
    assert sha256(doc.read_bytes()).hexdigest() == provenance["document_id"]
    inputs = {p: sha256(Path(p).read_bytes()).hexdigest() for p in paths}
    assert result["provenance"] == dict(provenance, version=VERSION, inputs=inputs)
    assert result["issues"] == []
    aliases = {a["alias"]: a for a in names["outputs"]["aliases"]}
    events = source["outputs"]["events"]
    paragraphs = {p["para_id"]: p for p in read("data/paragraphs.json")}
    expected = replay(events, aliases, paragraphs)
    excluded = result["outputs"]["exclusions"]
    assert set(excluded) == {"许恭寿", "汪宝瑜"}
    candidates = defaultdict(list)
    for action in extract_interactions(events, aliases):
        candidates[action["person_id"]].append(action)
    for pid, phrase in [("许恭寿", "收藏品三项"), ("汪宝瑜", "罗时镕与汪宝瑜书")]:
        action, = candidates.pop(pid)
        event = next(e for e in events if e["event_id"] == action["event_id"])
        assert phrase in event["text"][max(0, action["start"]-5):action["end"]+5]
        assert excluded[pid]["basis"] == phrase and excluded[pid]["reason"]
        assert excluded[pid]["spans"] == action["evidence_spans"]
    circles = result["outputs"]["circles"]
    assert candidates.keys() == circles.keys() == expected.keys()
    for pid, evidence in expected.items():
        validate(circles[pid], pid, evidence)
    assert result["counts"] == dict(persons=len(expected), roles=sum(map(len, expected.values())),
                                    cross_circle=sum(r["cross_circle"] for r in circles.values()),
                                    excluded=len(excluded))
    pid, row = next(iter(circles.items()))
    for change in [dict(primary_circle=ORDER[(ORDER.index(row["primary_circle"])+1) % len(ORDER)]),
                   dict(cross_circle=not row["cross_circle"]), dict(roles=row["roles"]*2),
                   dict(roles=[dict(row["roles"][0], page=0), *row["roles"][1:]])]:
        with TestCase().assertRaises(AssertionError):
            validate(dict(row, **change), pid, expected[pid])
    boundaries()
    print("AC-08 circles OK", result["counts"])


if __name__ == "__main__":
    main()
