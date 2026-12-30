"""AC-11: reconstruct the candidate ledger from disk, without pipeline imports."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "events": "hbh_events_raw", "sources": "hbh_source_layer",
    "persons": "hbh_persons", "places": "places", "artworks": "artworks",
    "creations": "hbh_creations", "locations": "hbh_locations",
    "interactions": "hbh_interactions",
}
OWNER = "黄宾虹"
ROLES = {
    "CREATED": ("persons", "artworks"), "TRAVELED_TO": ("persons", "places"),
    "MENTIONS_CONCEPT": ("events", "concepts"), "INVOLVES_ORG": ("events", "organizations"),
    "EXHIBITED_AT": ("persons", "organizations"),
    **dict.fromkeys(("WROTE_TO", "MOURNED", "GIFTED_ARTWORK", "TAUGHT"), ("persons", "persons")),
}
BAD = set("那些 与汪达川 佚名 未识别 家大人 画数帧 赠编者留念 逝世 不详 未知 无名氏".split())
TERMS = {
    "墨法": "浓墨 淡墨 破墨 泼墨 积墨 焦墨 宿墨",
    "笔法": "平 留 圆 重 变 中锋 侧锋 逆锋 藏锋",
    "画学": "笔墨 画理 画法 画论 用笔 用墨 内美 气韵 生动 骨法 章法 布局 虚实 疏密 浑厚华滋 师造化 写生 意境 金石气 书画同源",
    "情感": "孤寂 忧困 感恩 思念 喜悦",
}
EMOTION = ("孤寂 孤独 寂寞", "忧困 忧虑 焦急", "感恩 感谢 感激", "思念 想念 怀念", "喜悦 欣喜 愉快")
ORGS = "新华艺专 中国文艺社 默社 中国画学研究会 京华美术学院 雪庐画社 湖社 粤华中学".split()


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def inputs():
    tables, hashes, versions = {}, {}, {}
    for name, stem in FILES.items():
        path = f"data/{stem}.json"
        raw = (ROOT / path).read_bytes()
        hashes[path] = sha256(raw).hexdigest()
        data = json.loads(raw.decode("utf-8-sig"))
        versions[name] = data["provenance"]
        tables[name] = data["outputs"][name]
        assert len(tables[name]) == data["counts"][name] > 0, path
    batch = versions["events"]
    assert batch["source"] == "raw_data/黄賓虹年譜黄賓虹年譜1.doc"
    assert versions["persons"] == versions["interactions"]
    for name, version in versions.items():
        assert batch.items() <= version.items(), name
    for path in ("data/hbh_events_raw.json", "data/hbh_source_layer.json"):
        assert versions["persons"]["inputs"][path] == hashes[path]
    return tables, dict(batch, inputs=hashes)


def index(rows, field):
    result = {r[field]: r for r in rows}
    assert len(result) == len(rows), field
    return result


def life(event):
    return (event["trajectory_eligible"] is True and not event["posthumous_or_addendum"]
            and not event["death_boundary_unresolved"]
            and event["source_type"] in {"HBH自撰", "他人记述"})


def key(edge):
    return edge["source"], edge["target"], edge["type"], edge["event_id"]


def original_candidates(tables):
    """Group positive evidence by key; keep negative occurrences including null targets."""
    events = index(tables["events"], "event_id")
    persons = index(tables["persons"], "person_id")
    works = index(tables["artworks"], "artwork_id")
    places = index(tables["places"], "place_id")
    names = {p["standard_name"]: pid for pid, p in persons.items()}
    expected, rejected, orgs = {}, [], defaultdict(list)

    def record(row, relation, src, dst, valid, rule, **metadata):
        eid = row["event_id"]
        event = events[eid]
        assert row["year"] == event["year"] and row["source_type"] == event["source_type"]
        spans = row["evidence"] if "evidence" in row else event["evidence_spans"]
        k = src, dst, relation, eid
        props = dict(direction=[src, dst], verified=True, rule_id=rule, evidence=[], **metadata)
        if not valid:
            rejected.append((k, dict(props, evidence=spans)))
            return
        saved = expected.setdefault(k, props)
        for span in spans:
            if span not in saved["evidence"]:
                saved["evidence"].append(span)

    for row in tables["locations"]:
        if row["semantic_type"] != "实际游历":
            continue
        event = events[row["event_id"]]
        place = places[row["place_id"]]
        i, j = row["span"]
        a, b = row["action_span"]
        text = event["text"]
        assert row["verified"] is True and row["subject"] == OWNER
        assert row["trajectory_eligible"] and not row["posthumous_or_addendum"]
        assert not row.get("death_boundary_unresolved")
        assert text[a:b] == row["action"] and 0 <= a < b <= i < j <= len(text)
        assert text[i:j] == row["raw_name"] in [place["name"], *place["aliases"]]
        assert text[:i].count("《") == text[:i].count("》")
        record(row, "TRAVELED_TO", OWNER, row["place_id"], life(event), row["rule_id"],
               place_id=row["place_id"])

    for row in tables["interactions"]:
        event = events[row["event_id"]]
        pid = row["person_id"]
        actor, recipient = row["actor_id"], row["recipient_id"]
        assert row["verified"] is True and not persons[pid]["is_scholar_source"]
        if row["type"] == "通信":
            assert life(event) and {actor, recipient} == {OWNER, pid}
            assert row["alias"] in [persons[pid]["standard_name"], *persons[pid]["aliases"]]
            assert row["alias"] in event["text"]
            a, b = row["action_span"]
            offset = event["raw_start"]
            assert event["raw_text"][a-offset:b-offset] == row["action_text"]
            record(row, "WROTE_TO", actor, recipient, True, row["rule_id"])
        elif row["type"] == "师生":
            bio = "".join(persons[pid]["bio_snippets"])
            ok = (life(event) and pid == "林散之" and pid in bio and re.search("[黄黃][宾賓]虹", bio)
                  and (actor, recipient) == (pid, OWNER) and pid+"从师习画" in event["text"])
            record(row, "TAUGHT", OWNER, pid, ok, row["rule_id"])
        elif row["type"] == "作画赠予":
            assert not row.get("artwork_id")
            record(row, "GIFTED_ARTWORK", actor, recipient, False, row["rule_id"])

    index(tables["creations"], "creation_id")
    for row in tables["creations"]:
        eid, aid = row["event_id"], row["artwork_id"]
        event, work = events[eid], works[aid]
        assert row["creator_id"] == work["creator_id"] == OWNER and eid in work["event_ids"]
        assert row["title"] in work["title"] and row.get("verified", True) is True
        for field, span in (("title", "title_span"), ("trigger", "action_span"), ("clause", "clause_span")):
            assert event["text"][slice(*row[span])] == row[field]
        ok = row["action"] in {"作画", "著述", "书法", "题跋", "篆刻"}
        record(row, "CREATED", OWNER, aid, ok, "S1.72", artwork_id=aid)
        if row["action"] == "作画":
            suffix = event["text"][row["title_span"][1]:]
            gift = re.match(r"》(?:图册十二叶|山水画|卷寄|横披寄|寄)?赠([一-鿿]{2,5})(?:[，；。]|$)", suffix)
            if gift:
                target = names.get(gift[1])
                record(row, "GIFTED_ARTWORK", OWNER, target, life(event) and target is not None,
                       "S1.72", artwork_id=aid)

    words = {name if len(name) > 1 else name+"笔": name
             for category, terms in TERMS.items() if category != "情感" for name in terms.split()}
    for eid, event in events.items():
        text = event["text"]
        for term, name in words.items():
            if term in text:
                record(event, "MENTIONS_CONCEPT", eid, "concept:"+name, True, "S1.79",
                       match=term, context_confirmed=False)
        # No independent contextual confirmations are supplied with these inputs.
        for group in EMOTION:
            for term in group.split():
                if term in text:
                    record(event, "MENTIONS_CONCEPT", eid, "concept:"+group.split()[0], False,
                           "S1.79", match=term, context_confirmed=False)
        if not life(event):
            continue
        sentences = re.split("[。；]", text)
        for name in ORGS:
            related = [s for s in sentences if name in s]
            if not any(re.search("参加|任教|任职|加入|在|出品|参展|邀|举办|主办|任审查", s) for s in related):
                continue
            oid = "org:"+name
            orgs[oid].extend(event["evidence_spans"])
            record(event, "INVOLVES_ORG", eid, oid, True, "S1.82", role="关联")
            if re.search("参展|出品|审查|作品参加", text):
                shown = any(re.search(r"(?:^|，)(?:黄宾虹)?(?:作品参展|以作品参加|出品参加|出品(?:《.+?》)?参展)", s)
                            for s in related)
                record(event, "EXHIBITED_AT", OWNER, oid, shown, "S1.82", role="参展" if shown else "待核")
        for clause in re.split("[，。；]", text):
            m = re.fullmatch(r"(?:黄宾虹|在湖社)?(?:为([一-鿿]{2,4})举行追悼会|(?:追悼|悼念)([一-鿿]{2,4}))", clause)
            if m:
                target = names.get(m[1] or m[2])
                record(event, "MOURNED", OWNER, target, bool(target), "S1.83")
    return expected, rejected, orgs


def check_nodes(rows, tables, orgs):
    nodes = index(rows, "id")
    sources = index(tables["sources"], "event_id")
    assert sources.keys() == index(tables["events"], "event_id").keys()
    assert len(sources) == 5192
    seen = set()

    def compare(kind, uid, label, props, evidence, **extra):
        assert uid not in seen and uid in nodes, uid
        assert all(v.strip() and v.strip() not in BAD for v in (label, uid)), uid
        assert nodes[uid] == dict(id=uid, kind=kind, label=label, properties=props,
                                  evidence=evidence, **extra), uid
        seen.add(uid)

    for event in tables["events"]:
        eid = event["event_id"]
        src = sources[eid]
        assert event["kind"] == "content"
        assert all(event[f] == src[f] for f in ("source_type", "confidence"))
        assert type(src["confirmed"]) is bool and 0 < src["confidence"] <= 1
        compare("events", eid, eid, dict(event, confirmed=src["confirmed"]), event["evidence_spans"],
                event_id=eid, source_type=src["source_type"])
    for kind, pk, label in (("persons", "person_id", "standard_name"), ("places", "place_id", "name"),
                            ("artworks", "artwork_id", "title")):
        for row in tables[kind]:
            compare(kind, row[pk], row[label], row, row.get("evidence", row.get("provenance", [])))
    for category, terms in TERMS.items():
        for term in terms.split():
            compare("concepts", "concept:"+term, term, {"category": category}, [])
    for oid, spans in orgs.items():
        name = oid[4:]
        compare("organizations", oid, name, {"name": name}, spans)
    assert seen == nodes.keys()
    return nodes


def check_edges(edges, nodes, expected):
    seen, ids = set(), set()
    for edge in edges:
        assert set(edge) == set("id source target type year event_id properties".split())
        k = key(edge)
        s, t, kind, eid = k
        assert k not in seen and edge["id"] not in ids and edge["id"].strip(), k
        assert s != t and {s, t, eid} <= nodes.keys(), k
        assert nodes[eid]["kind"] == "events" and kind in ROLES, k
        assert (nodes[s]["kind"], nodes[t]["kind"]) == ROLES[kind], k
        assert nodes[s]["kind"] != "events" or s == eid
        for endpoint in (s, t):
            if nodes[endpoint]["kind"] == "persons":
                person = nodes[endpoint]["properties"]
                assert not person["is_scholar_source"] and person["category"] != "研究源", k
        if kind == "TAUGHT":
            assert not {"齐白石", "王一亭", "张大千", "蔡元培", "柳亚子"}.intersection(
                [t, nodes[t]["label"], *nodes[t]["properties"]["aliases"]])
        event = nodes[eid]["properties"]
        props = edge["properties"]
        assert type(edge["year"]) is int and edge["year"] == event["year"], k
        assert k in expected and props == expected[k], k
        assert props["verified"] is True and props["evidence"]
        for span in props["evidence"]:
            assert span["event_id"] == eid and span["para_id"] == event["para_id"], k
            assert event["raw_start"] <= span["raw_start"] < span["raw_end"] <= event["raw_end"], k
            assert event["page_start"] <= span["page"] <= event["page_end"] and span["rule_id"], k
        seen.add(k)
        ids.add(edge["id"])
    assert seen == expected.keys(), next(iter(expected.keys()-seen), None)
    assert {k[2] for k in seen} == ROLES.keys()


def check_rejections(rows, rejected, tables, expected):
    def signature(k, props):
        return k, json.dumps(props, sort_keys=True, ensure_ascii=False)

    events = index(tables["events"], "event_id")
    remaining = Counter(signature(k, props) for k, props in rejected)
    for item in rows:
        edge = item["edge"]
        k = key(edge)
        assert k not in expected and edge["year"] == events[k[3]]["year"], k
        assert item["reason"] == "unsupported "+k[2] and item["detail"].strip()
        sig = signature(k, edge["properties"])
        assert remaining[sig] > 0, k
        remaining[sig] -= 1
    assert not any(remaining.values())
    actions = tables["creations"]
    created = {k for k in expected if k[2] == "CREATED"}
    action_keys = {(r["creator_id"], r["artwork_id"], "CREATED", r["event_id"]) for r in actions}
    publication, = [r for r in actions if r["action"] == "出版"]
    refusal, = [i for i in rows if i["edge"]["type"] == "CREATED"]
    assert len(actions) == len(action_keys) == 210 and len(created) == 209
    assert action_keys-created == {key(refusal["edge"])}
    assert refusal["creation_id"] == publication["creation_id"]
    assert refusal["action"] == "出版" and refusal["trigger"] == publication["trigger"] == "发表"
    assert publication["title"] == "古画出洋" and publication["evidence"][0]["page"] == 153


class GraphFiles(unittest.TestCase):
    def test_disk_graph(self):
        tables, batch = inputs()
        graph = read("data/hbh_knowledge_graph.json")
        audit = read("audit/results/rejected_edges.json")
        assert graph["provenance"] == audit["provenance"] == batch
        assert set(graph["outputs"]) == {"nodes", "edges"} and set(audit["outputs"]) == {"rejected_edges"}
        expected, rejected, orgs = original_candidates(tables)
        nodes = check_nodes(graph["outputs"]["nodes"], tables, orgs)
        edges = graph["outputs"]["edges"]
        rows = audit["outputs"]["rejected_edges"]
        check_edges(edges, nodes, expected)
        check_rejections(rows, rejected, tables, expected)
        counts = dict(nodes=Counter(n["kind"] for n in nodes.values()),
                      edges=Counter(e["type"] for e in edges), rejected=len(rows))
        assert graph["counts"] == counts and audit["counts"] == {"rejected_edges": len(rows)}
        self.assertEqual(len(counts["nodes"]), 6)
        for relation, change in (
            ("CREATED", lambda e: dict(target=e["event_id"])),
            ("WROTE_TO", lambda e: dict(source=e["target"], target=e["source"],
                                       properties=dict(e["properties"], direction=[e["target"], e["source"]]))),
            ("TRAVELED_TO", lambda e: dict(properties=dict(e["properties"], evidence=[]))),
        ):
            pos = next(i for i, edge in enumerate(edges) if edge["type"] == relation)
            broken = edges.copy()
            broken[pos] = dict(edges[pos], **change(edges[pos]))
            with self.assertRaises(AssertionError):
                check_edges(broken, nodes, expected)
        for broken in (edges[:-1], edges+[edges[0]]):
            with self.assertRaises(AssertionError):
                check_edges(broken, nodes, expected)
        print("AC-11", len(nodes), len(edges), counts)
        print("210 actions, 209 CREATED; p.153 古画出洋: 出版/发表; duplicate, dangling, mixed target: 0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
