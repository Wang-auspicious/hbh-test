"""Build an in-memory graph from pipeline outputs. No residence interpolation."""

import json
import re
from collections import Counter


OWNER = "黄宾虹"
PEERS = set("齐白石 王一亭 张大千 蔡元培 柳亚子".split())
INVALID = set("那些 与汪达川 逝世 佚名 未识别 家大人 画数帧 赠编者留念 不详 无名氏 未知".split())
CONCEPTS = {
    "墨法": "浓墨 淡墨 破墨 泼墨 积墨 焦墨 宿墨".split(),
    "笔法": "平 留 圆 重 变 中锋 侧锋 逆锋 藏锋".split(),
    "画学": "笔墨 画理 画法 画论 用笔 用墨 内美 气韵 生动 骨法 章法 布局 虚实 疏密 浑厚华滋 师造化 写生 意境 金石气 书画同源".split(),
    "情感": "孤寂 忧困 感恩 思念 喜悦".split(),
}
# Match phrases, not isolated characters. A contextual review is still required.
EMOTIONS = {
    "孤寂": ("孤寂", "孤独", "寂寞"), "忧困": ("忧困", "忧虑", "焦急"),
    "感恩": ("感恩", "感谢", "感激"), "思念": ("思念", "想念", "怀念"),
    "喜悦": ("喜悦", "欣喜", "愉快"),
}
ORGS = "新华艺专 中国文艺社 默社 中国画学研究会 京华美术学院 雪庐画社 湖社 粤华中学".split()
DIRECTIONS = {
    "CREATED": ("persons", "artworks"),
    "MENTIONS_CONCEPT": ("events", "concepts"),
    "WROTE_TO": ("persons", "persons"),
    "TRAVELED_TO": ("persons", "places"),
    "INVOLVES_ORG": ("events", "organizations"),
    "EXHIBITED_AT": ("persons", "organizations"),
    "GIFTED_ARTWORK": ("persons", "persons"),
    "MOURNED": ("persons", "persons"),
    "TAUGHT": ("persons", "persons"),
}
FIELDS = {"id", "source", "target", "type", "year", "event_id", "properties"}
EXHIBIT = re.compile(r"(?:^|[，。；])(?:黄宾虹)?(?:出品参加|作品参展|以作品参加|出品(?:《[^》]+》)?参展)")


def _valid(value):
    return isinstance(value, str) and bool(value.strip()) and value.strip() not in INVALID


def _life(event):
    return (event.get("trajectory_eligible") is True
            and not event.get("posthumous_or_addendum")
            and not event.get("death_boundary_unresolved")
            and event.get("source_type") not in ("引用文献", "编者按语"))


def _associated(name, text):
    return any(name in sentence and re.search(
        r"参加|任教|任职|加入|在|出品|参展|邀|举办|主办|任审查", sentence)
        for sentence in re.split("[。；]", text))


def _supported(kind, source, target, event, nodes, fact):
    """Check original roles and action, independently of the proposed endpoints."""
    s, t = source["id"], target["id"]
    name = target["label"]
    text = event["text"]
    if kind == "CREATED":
        work = target["properties"]
        return (fact.get("creator_id") == s == work.get("creator_id")
                and fact.get("artwork_id") == t and event["event_id"] in work["event_ids"]
                and fact.get("action") in ("作画", "题跋", "著述", "篆刻", "书法")
                and _valid(fact.get("title")) and fact["title"] in work["title"]
                and text[slice(*fact["title_span"])] == fact["title"]
                and text[slice(*fact["action_span"])] == fact["trigger"])
    if kind == "MENTIONS_CONCEPT":
        word = fact.get("match", "")
        if fact.get("concept_id") != t or len(word) < 2 or word not in text:
            return False
        if target["properties"]["category"] == "情感":
            return (event.get("source_type") == "HBH自撰" and event.get("confirmed") is True
                    and fact.get("context_confirmed") is True and word in EMOTIONS[name])
        return word == (name + "笔" if len(name) == 1 else name)
    if not _life(event):
        return False
    if kind == "TRAVELED_TO":
        start, end = fact["span"]
        left, right = fact["action_span"]
        return (fact.get("semantic_type") == "实际游历" and fact.get("subject") == s
                and fact.get("place_id") == t and fact.get("trajectory_eligible") is True
                and not fact.get("posthumous_or_addendum") and not fact.get("death_boundary_unresolved")
                and 0 <= left < right <= start < end <= len(text)
                and text[left:right] == fact["action"] and text[start:end] == fact["raw_name"]
                and fact.get("raw_name") in (name, *target["properties"].get("aliases", []))
                and text.rfind("《", 0, start) <= text.rfind("》", 0, start))
    if kind in ("INVOLVES_ORG", "EXHIBITED_AT"):
        if fact.get("organization_id") != t or not _associated(name, text):
            return False
        if kind == "INVOLVES_ORG":
            return fact.get("role") == "关联"
        return (s == fact.get("actor_id") and fact.get("role") == "参展"
                and any(name in sentence and EXHIBIT.search(sentence)
                        for sentence in re.split("[。；]", text)))
    if kind == "TAUGHT":
        # 求学动作的发起人是学生，图谱方向则从教师指向学生。
        bio = " ".join(target["properties"].get("bio_snippets", []))
        return (source["label"] == OWNER and fact.get("person_id") == t
                and not PEERS.intersection([t, name, *target["properties"].get("aliases", [])])
                and fact.get("whitelisted") is True and fact.get("type") == "师生"
                and name in bio and re.search("[黄黃][宾賓]虹", bio) is not None
                and ((name + "从师习画" in text and (t, s) == (fact["actor_id"], fact["recipient_id"]))
                     or ("收" + name + "为徒" in text and (s, t) == (fact["actor_id"], fact["recipient_id"]))))
    if (s, t) != (fact.get("actor_id"), fact.get("recipient_id")):
        return False
    if kind == "WROTE_TO":
        return (fact.get("type") == "通信" and fact.get("person_id") in (s, t)
                and fact.get("alias") in nodes[fact["person_id"]]["properties"].get("aliases", [])
                + [nodes[fact["person_id"]]["label"]] and fact["alias"] in text
                and bool(fact.get("action_span")))
    if kind == "MOURNED":
        return any(x in text for x in ("为" + name + "举行追悼会", "悼念" + name, "追悼" + name))
    if kind == "GIFTED_ARTWORK":
        work = nodes.get(fact.get("artwork_id"))
        return (work is not None and work["kind"] == "artworks" and _valid(work["label"])
                and work["properties"]["creator_id"] == s
                and event["event_id"] in work["properties"]["event_ids"]
                and _valid(fact.get("title")) and fact["title"] in work["label"]
                and f"《{fact['title']}》{fact.get('format', '')}赠{name}" in text)
    return False


def validate_edge(edge, nodes, evidence):
    """Return validity against a node ID index and an independent source fact."""
    if isinstance(nodes, list):
        nodes = {n["id"]: n for n in nodes}
    if not isinstance(edge, dict) or set(edge) != FIELDS or not isinstance(evidence, dict):
        return False
    if not all(_valid(edge[k]) for k in ("id", "source", "target", "type", "event_id")):
        return False
    s, t, eid, kind = (edge[k] for k in ("source", "target", "event_id", "type"))
    if s == t or not {s, t, eid} <= nodes.keys():
        return False
    a, b, ev = nodes[s], nodes[t], nodes[eid]
    if (ev["kind"] != "events" or DIRECTIONS.get(kind) != (a["kind"], b["kind"])
            or (a["kind"] == "events" and s != eid)
            or not all(_valid(n["label"]) for n in (a, b))):
        return False
    event = ev["properties"]
    props = edge["properties"]
    spans = evidence.get("evidence")
    if (not isinstance(props, dict) or type(edge["year"]) is not int
            or edge["year"] != event["year"] or evidence.get("year") != edge["year"]
            or evidence.get("event_id") != eid or evidence.get("verified") is not True
            or props.get("verified") is not True or props.get("direction") != [s, t]
            or not _valid(props.get("rule_id")) or props["rule_id"] != evidence.get("rule_id")
            or not spans or not isinstance(props.get("evidence"), list)
            or any(span not in props["evidence"] for span in spans)
            or any(not isinstance(p, dict) or p.get("event_id") != eid
                   or p.get("para_id") != event["para_id"] or not p.get("rule_id")
                   or not p.get("page") or not event["raw_start"] <= p.get("raw_start", -1)
                   < p.get("raw_end", -1) <= event["raw_end"] for p in props["evidence"])
            or any(props.get(k) != evidence.get(k) for k in
                   ("artwork_id", "place_id", "match", "role", "context_confirmed"))):
        return False
    try:
        return _supported(kind, a, b, event, nodes, evidence)
    except (TypeError, KeyError, ValueError):
        return False


def _rows(tables, name):
    data = tables.get(name, ())
    if isinstance(data, dict):
        return data.get("outputs", data)[name]
    return data


def build_graph(tables, rules=None):
    """Use logical table names (events, sources, ...), lists or stage envelopes.

    rules: students (person IDs), organizations (names), emotion_reviews
    (event_id, match, context_confirmed). Issues retain rejected candidates.
    """
    rules = rules or {}
    nodes, edges, rejected = {}, {}, []

    def node(kind, key, label, row, spans=()):
        if key in nodes or not _valid(key) or not _valid(label):
            raise ValueError(f"invalid or duplicate {kind}: {key}")
        nodes[key] = dict(id=key, kind=kind, label=label, properties=row, evidence=list(spans))

    sources = {r["event_id"]: r for r in _rows(tables, "sources")}
    events = {}
    for row in _rows(tables, "events"):
        eid = row["event_id"]
        src = sources[eid]
        if src["source_type"] != row["source_type"] or src["confidence"] != row["confidence"]:
            raise ValueError(f"source mismatch: {eid}")
        events[eid] = dict(row, confirmed=src["confirmed"])
        node("events", eid, eid, events[eid], row["evidence_spans"])
    for kind, key, label in (("persons", "person_id", "standard_name"),
                             ("places", "place_id", "name"), ("artworks", "artwork_id", "title")):
        for row in _rows(tables, kind):
            node(kind, row[key], row[label], row, row.get("evidence", row.get("provenance", [])))

    def emit(kind, s, t, fact):
        eid = fact["event_id"]
        key = s, t, kind, eid
        props = {k: fact[k] for k in ("rule_id", "verified", "artwork_id", "place_id", "match",
                                       "role", "context_confirmed") if k in fact}
        props.update(direction=[s, t], evidence=list(fact["evidence"]))
        edge = dict(id="edge:" + json.dumps(key, ensure_ascii=False, separators=(",", ":")),
                    source=s, target=t, type=kind, year=fact["year"], event_id=eid, properties=props)
        if not validate_edge(edge, nodes, fact):
            rejected.append(dict(edge=edge, reason="unsupported " + kind))
            return
        saved = edges.setdefault(key, edge)["properties"]["evidence"]
        for span in props["evidence"]:
            if span not in saved:
                saved.append(span)

    for row in _rows(tables, "locations"):
        if row["semantic_type"] == "实际游历":
            emit("TRAVELED_TO", row["subject"], row["place_id"], row)
    people = {n["label"]: n["id"] for n in nodes.values() if n["kind"] == "persons"}
    owner = people.get(OWNER)
    for row in _rows(tables, "interactions"):
        s, t = row["actor_id"], row["recipient_id"]
        if row["type"] == "通信":
            emit("WROTE_TO", s, t, row)
        elif row["type"] == "师生":
            student = row["person_id"]
            emit("TAUGHT", owner, student, dict(row, whitelisted=student in rules.get("students", ("林散之",))))
        elif row["type"] == "作画赠予":
            emit("GIFTED_ARTWORK", s, t, row)
    for row in _rows(tables, "creations"):
        fact = dict(row, verified=row.get("verified", True), rule_id="S1.72")
        emit("CREATED", row["creator_id"], row["artwork_id"], fact)
        if row["action"] == "作画" and row["event_id"] in events:
            text = events[row["event_id"]]["text"]
            gift = re.search("《" + re.escape(row["title"]) + "》(图册十二叶|卷寄|横披寄|山水画|寄)?赠([一-鿿]{2,5})(?=[，。；]|$)", text)
            if gift:
                recipient = people.get(gift[2])
                emit("GIFTED_ARTWORK", row["creator_id"], recipient,
                     dict(fact, actor_id=row["creator_id"], recipient_id=recipient, format=gift[1] or ""))

    terms = {}
    for category, labels in CONCEPTS.items():
        for label in labels:
            cid = "concept:" + label
            node("concepts", cid, label, {"category": category})
            for term in EMOTIONS.get(label, (label + "笔" if len(label) == 1 else label,)):
                terms[term] = cid
    reviews = {(r["event_id"], r["match"]) for r in rules.get("emotion_reviews", ())
               if r["context_confirmed"] is True}
    for eid, event in events.items():
        text = event["text"]
        base = dict(event_id=eid, year=event["year"], evidence=event["evidence_spans"], verified=True)
        for word, cid in terms.items():
            if word in text:
                emit("MENTIONS_CONCEPT", eid, cid, dict(base, rule_id="S1.79", concept_id=cid,
                     match=word, context_confirmed=(eid, word) in reviews))
        if not _life(event):
            continue
        for name in rules.get("organizations", ORGS):
            if name not in text or not _associated(name, text):
                continue
            oid = "org:" + name
            if oid not in nodes:
                node("organizations", oid, name, {"name": name})
            nodes[oid]["evidence"].extend(base["evidence"])
            org = dict(base, rule_id="S1.82", organization_id=oid, actor_id=owner)
            emit("INVOLVES_ORG", eid, oid, dict(org, role="关联"))
            if re.search("参展|出品|审查|作品参加", text):
                emit("EXHIBITED_AT", owner, oid, dict(org, role="参展" if EXHIBIT.search(text) else "待核"))
        for match in re.finditer(r"(?:^|[，。；])(?:黄宾虹|在湖社)?(?:为([一-鿿]{2,4})举行追悼会|(?:追悼|悼念)([一-鿿]{2,4})(?=[，。；]|$))", text):
            target = people.get(match[1] or match[2])
            emit("MOURNED", owner, target, dict(base, rule_id="S1.83", actor_id=owner, recipient_id=target))

    return {"outputs": {"nodes": list(nodes.values()), "edges": list(edges.values())},
            "counts": {"nodes": dict(Counter(n["kind"] for n in nodes.values())),
                       "edges": dict(Counter(e["type"] for e in edges.values())), "rejected": len(rejected)},
            "issues": rejected, "provenance": {"tables": sorted(tables), "rules": rules}}
