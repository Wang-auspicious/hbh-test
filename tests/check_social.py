"""AC-08：独立从正文、圈层原证和落盘动作重算两组画像。"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.build_social import build_social

CIRCLES = "书画同道 金石考古 诗文师友 出版传媒 教育弟子 政商护持".split()
TYPES = "作画赠予 合作 通信 题跋鉴赏 见面会谈 师生 同游 引荐 来访 收藏交易 其他".split()
SCHOLARS = set("王伯敏 黄警吾 汪世清 王中秀 卞孝萱 石谷风".split())


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def unique(rows, key):
    result = {r[key]: r for r in rows}
    assert len(result) == len(rows) > 0
    return result


def check_profile(p, hits, actions):
    years = Counter(str(y) for y in hits.values())
    start, end = int(min(years)), int(max(years))
    assert p["mentionByYear"] == years and p["total_mentions"] == len(hits)
    assert (p["first_mention"], p["last_mention"]) == (start, end)
    assert p["long_companion"] is (end-start >= 40 and len(hits) >= 5 and not p["is_scholar_source"])
    annual = Counter(str(y) for y, kind in actions.values())
    kinds = Counter(kind for y, kind in actions.values())
    assert p["byYear"] == dict(annual) and p["typeCounts"] == dict(kinds)
    assert p["total"] == len(actions) == sum(annual.values()) == sum(kinds.values())
    peaks = sorted(int(y) for y in annual if annual[y] == max(annual.values()))
    assert p["peakYears"] == peaks
    assert p["peakYear"] == min(peaks, default=None)
    assert p["firstInteraction"] == min(map(int, annual), default=None)
    assert p["lastInteraction"] == max(map(int, annual), default=None)


def example():
    # 仅在内存中走完整构建入口，两个不同原文动作，同一规范收信人。
    names = {"黄宾虹": "黄宾虹", "甲某": "甲某", "甲君": "甲某", "乙某": "乙某"}
    aliases = {t: dict(person_id=n, standard_name=n, aliases=[k for k in names if names[k] == n],
                       death_year=None, years_reason="fixture", life_evidence=[], review_status="unreviewed")
               for t, n in names.items()}
    events = {}
    for year, text in [(1930, "甲某、乙某。" * 10), (1940, "致函甲某又寄信甲君。")]:
        eid = str(year)
        events[eid] = dict(year=year, event_id=eid, para_id=eid, text=text, raw_text=text,
                           raw_start=0, trajectory_eligible=True, source_type="他人记述",
                           review_status="unreviewed", rule_id="sample",
                           fragments=[dict(page=1, start=0, end=len(text))])
    role = dict(role=CIRCLES[0], page=1, event_id="1940", para_id="1940",
                reviewer="fixture", basis="fixture")
    circles = {"甲某": dict(roles=[role], primary_circle=CIRCLES[0])}
    persons, rows = build_social(events, aliases, events, circles, {})
    p = unique(json.loads(json.dumps(persons)), "person_id")
    assert len(rows) == len({r["action_id"] for r in rows}) == 2
    assert all(r["type"] == "通信" and r["year"] == 1940 and r["person_id"] == "甲某" for r in rows)
    hits = dict.fromkeys(range(10), 1930)
    actions = {r["action_id"]: (1940, "通信") for r in rows}
    check_profile(p["乙某"], hits, {})
    hits.update({10: 1940, 11: 1940})
    check_profile(p["甲某"], hits, actions)
    assert p["甲某"]["mentionByYear"]["1930"] == 10
    assert p["甲某"]["firstInteraction"] == p["甲某"]["lastInteraction"] == p["甲某"]["peakYear"] == 1940
    assert p["甲某"]["byYear"] == {"1940": 2} and p["甲某"]["typeCounts"] == {"通信": 2}
    p["甲某"]["peakYear"] = 1930
    with unittest.TestCase().assertRaises(AssertionError):
        check_profile(p["甲某"], hits, actions)
    # 同人别名合并，共同行动分圈；失败拜访、第三方信件不计。
    circles["乙某"] = dict(roles=[dict(role, role=CIRCLES[1])], primary_circle=CIRCLES[1])
    text = "与甲某、甲君、乙某同游。访乙某，未遇。甲某致函乙某。寄甲某、乙某书。"
    events["1940"].update(text=text, raw_text=text, fragments=[dict(page=1, start=0, end=len(text))])
    _, joint = build_social(events, aliases, events, circles, {})
    assert len(joint) == 4
    for kind in ("同游", "通信"):
        group = [r for r in joint if r["type"] == kind]
        assert len({r["action_id"] for r in group}) == 1
        assert {r["person_id"]: r["circle"] for r in group} == {"甲某": CIRCLES[0], "乙某": CIRCLES[1]}
    print("AC-08 sample: 1930 mentions=10; 1940 letters=2; peak=1940; mutation rejected")


def coordinates(e):
    return [(n, f["page"]) for f in e["fragments"] for n in range(f["start"], f["end"])]


def scan(events, aliases):
    hits = defaultdict(dict)
    spans = defaultdict(list)
    lengths = sorted({len(t) for t in aliases}, reverse=True)
    for eid, e in events.items():
        assert e["kind"] == "content"
        text = e["text"]
        coords = coordinates(e)
        assert len(coords) == len(text)
        used = set()
        for length in lengths:
            for x in range(len(text)-length+1):
                y = x + length
                token = text[x:y]
                if token not in aliases or not used.isdisjoint(range(x, y)):
                    continue
                used.update(range(x, y))
                pid = aliases[token]["person_id"]
                key = eid, coords[x][0], coords[y-1][0]+1
                assert key not in hits[pid]
                hits[pid][key] = e["year"]
                for f in e["fragments"]:
                    a, b = max(key[1], f["start"]), min(key[2], f["end"])
                    if a < b:
                        spans[pid].append((eid, e["para_id"], f["page"], a, b))
    return hits, spans


def circle(record, events, hits):
    votes = defaultdict(set)
    for role in record["roles"]:
        eid = role["event_id"]
        e = events[eid]
        assert (eid, role["raw_start"], role["raw_end"]) in hits
        assert role["reviewer"] and role["basis"] in e["raw_text"] and role["cue"] in e["text"]
        assert role["para_id"] == e["para_id"] and e["page_start"] <= role["page"] <= e["page_end"]
        votes[role["role"]].add(eid)
    primary = record["verified_primary"] or max(CIRCLES, key=lambda k: len(votes.get(k, ())))
    assert primary in CIRCLES and votes[primary]
    cross = bool(set(votes).intersection(CIRCLES[:3]) and set(votes).intersection(["政商护持", "社团"]))
    return primary, cross


def check_disk():
    paths = ["data/hbh_events_raw.json", "data/alias_map.json", "data/hbh_source_layer.json",
             "config/circles.json"]
    raw, names, layer, config = map(read, paths)
    events = unique(raw["outputs"]["events"], "event_id")
    aliases = unique(names["outputs"]["aliases"], "alias")
    sources = unique(layer["outputs"]["sources"], "event_id")
    roles = config["outputs"]["circles"]
    inputs = {path: sha256(Path(path).read_bytes()).hexdigest() for path in paths}
    origin = raw["provenance"]
    assert sha256(Path(origin["source"]).read_bytes()).hexdigest() == origin["document_id"]
    tables = {}
    for name in ("persons", "interactions"):
        table = json.loads(Path(f"data/hbh_{name}.json").read_text(encoding="utf-8"))
        assert table["provenance"] == dict(origin, inputs=inputs, circle_version=config["provenance"]["version"])
        tables[name] = table["outputs"][name]
        assert len(tables[name]) == table["counts"][name]
    persons = unique(tables["persons"], "person_id")
    assert SCHOLARS <= unique(tables["persons"], "standard_name").keys()
    rows = unique(tables["interactions"], "interaction_id")
    hits, spans = scan(events, aliases)
    assert persons.keys() == hits.keys()
    actions = defaultdict(dict)
    owner = aliases["黄宾虹"]["person_id"]
    for r in rows.values():
        eid, pid = r["event_id"], r["person_id"]
        e, p = events[eid], persons[pid]
        assert r["verified"] is True and e["trajectory_eligible"] and r["year"] == e["year"]
        assert pid in roles and r["circle"] == p["circle"] and not p["is_scholar_source"]
        assert pid != owner and {r["actor_id"], r["recipient_id"]} == {pid, owner}
        assert p["birth_year"] is None or e["year"] >= p["birth_year"]-2
        assert all(r[k] == sources[eid][k] == e[k] for k in ("source_type", "confidence"))
        assert r["source_rule_id"] == sources[eid]["rule_id"]
        assert (eid, *r["alias_span"]) in hits[pid]
        x, y = r["start"], r["end"]
        assert e["text"][x:y] == r["alias"] and aliases[r["alias"]]["person_id"] == pid
        assert e["raw_text"][max(0,x-100):y+100] == r["context"]
        window = e["text"][max(0,x-50):y+50]
        assert not re.search("倣|仿|临|摹|师法|笔意|宗法", window) or re.search("[致寄赠访晤偕同会]", window)
        coords = coordinates(e)
        assert r["alias_span"] == [coords[x][0], coords[y-1][0]+1]
        a, b = r["action_span"]
        points = [j for j, (n, page) in enumerate(coords) if a <= n < b]
        assert coords[points[0]][0] == a and coords[points[-1]][0]+1 == b
        assert x-100 <= points[0] <= points[-1] < y+100
        assert r["action_text"] == e["raw_text"][points[0]:points[-1]+1]
        assert r["action_id"] == f"{e['para_id']}:{a}:{b}"
        assert r["evidence"] == r["evidence_spans"] + r["action_spans"]
        for s in r["evidence"]:
            assert s["event_id"] == eid and s["para_id"] == e["para_id"] and s["rule_id"]
            assert any(f["page"] == s["page"] and f["start"] <= s["raw_start"] < s["raw_end"] <= f["end"]
                       for f in e["fragments"])
        key = eid, pid, r["action_id"]
        assert key not in actions[pid] and r["type"] in TYPES
        actions[pid][key] = e["year"], r["type"]
    for pid, p in persons.items():
        identity = aliases[p["standard_name"]]
        assert all(identity[k] == p[k] for k in ("aliases", "birth_year", "death_year", "is_scholar_source"))
        assert p["category"] and isinstance(p["bio_snippets"], list)
        if p["standard_name"] in SCHOLARS or p["is_scholar_source"]:
            assert p["is_scholar_source"] and p["category"] == "研究源" and not actions[pid]
        expected = circle(roles[pid], events, hits[pid]) if pid in roles else (None, False)
        assert (p["circle"], p["cross_circle"]) == expected
        keys = ("event_id", "para_id", "page", "raw_start", "raw_end")
        assert sorted(tuple(s[k] for k in keys) for s in p["evidence"]) == sorted(spans[pid])
        check_profile(p, hits[pid], actions[pid])
    counts = Counter(r["type"] for r in rows.values())
    assert counts["其他"] * 100 <= len(rows) * 15
    print(f"AC-08 disk: persons={len(persons)}, mentions={sum(map(len,hits.values()))}, "
          f"interactions={len(rows)}, active={sum(bool(v) for v in actions.values())}, "
          f"other={counts['其他']/len(rows):.2%}")


if __name__ == "__main__":
    example()
    check_disk()
