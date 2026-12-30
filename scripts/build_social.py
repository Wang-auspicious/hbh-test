"""按原文位置分计提及和有双方依据的交游。"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import people
from pipeline.word_pages import SOURCE


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def index(table, name, key):
    rows = table["outputs"][name]
    result = {r[key]: r for r in rows}
    if not rows or len(result) != len(rows) or len(rows) != table["counts"][name]:
        raise ValueError(name)
    return result


def offset(e, raw):
    prior = 0
    for part in e["fragments"]:
        if part["start"] <= raw < part["end"]:
            return prior + raw - part["start"]
        prior += part["end"] - part["start"]
    raise ValueError((e["event_id"], raw))


def direction(e, row):
    """返回相对于谱主的方向；标题、旁述或方向不明时不从共现推断。"""
    text = e["text"]
    name = row["alias"]
    x, y = row["start"], row["end"]
    left = offset(e, row["action_start"])
    right = offset(e, row["action_end"] - 1) + 1
    verb = text[left:right]
    before = re.split("[，。；！？]", text[:min(x, left)])[-1]
    if right <= x and re.search(r"(?:又|并|随后|继而|然后|再)$", before):
        before = re.sub(r"^(?:致函|寄信|访|晤|赠|寄|致)[一-鿿]{2,6}(?:又|并|随后|继而|然后|再)$", "", before)
    if text[:x].rfind("《") > text[:x].rfind("》"):
        return None
    if row["type"] == "见面会谈" and re.search("未遇|不遇|未晤|未见|友人晤", text[y:y+24]):
        return None
    if row["type"] == "通信":
        if left == 0 and verb == "与" + name + "书":
            return "out"
        if x == 0 and y == left and verb in ("书", "函", "笺"):
            return "in"
    # 年谱叙事省略谱主；只接受句首、日期或明确谱主后的动宾结构。
    if re.search("[：“”]", text[:max(y, right)]) or re.search("待考|未见|疑为|似曾|笔者", text):
        return None
    prefix = r"(?:[0-9年月日初上中下旬春夏秋冬是本同间旋又并曾遂再赴回抵在沪京平杭]|黄宾虹|宾虹|谱主|余)*"
    if row["type"] == "收藏交易" and verb in ("订购画件", "订购作品", "购画", "买画"):
        return "out"
    if not re.fullmatch(prefix, before):
        return joint_direction(e, row, left, right)
    if y == left and verb in ("来书", "来信", "来函", "来访", "来谒", "来晤", "来见",
                               "介绍", "推荐", "引荐", "过访", "登门"):
        return "in"
    # “寄陈叔通、傅雷书”：并列宾语共用同一动作；不跨越“赴”等新动词。
    if right <= x and re.fullmatch(r"(?:[一-鿿]{2,4}、)*", text[right:x]) and verb in (
                               "致", "寄", "寄信", "寄函", "致函", "致书", "致信", "复函", "致电",
                               "赠", "赠予", "赠画", "画赠", "写赠", "绘赠", "题赠",
                               "晤", "访", "拜访", "造访", "拜会", "会见", "从师",
                               "师从", "偕", "偕同", "宴请", "邀约", "邀请", "介绍"):
        return "out"
    if verb.startswith("为" + name) and x == left + 1:
        return "out"
    return joint_direction(e, row, left, right)


def joint_direction(e, row, a, b):
    """与、偕、为等引出并列名单；逐人保留同一个原段动作。"""
    if not e["trajectory_eligible"] or e["source_type"] != "他人记述":
        return None
    text = e["text"]
    x, y = row["start"], row["end"]
    if re.search("[：“”]|未见|待考|笔者", text[:max(b, y)]):
        return None
    start = max(text.rfind(mark, 0, min(a, x)) for mark in "，。；") + 1
    clause = text[start:max(b, y)]
    if "《" in text[start:x] or re.search("[，。；]", clause):
        return None
    if x >= b and row["type"] == "同游" and re.fullmatch(r"(?:曾|又|并)?偕(?:同)?[^《赴往至访]*", clause):
        return "out"
    if y <= a and re.match(r"(?:黄宾虹|宾虹|旋|曾|并|又)?与", clause):
        if row["type"] in ("同游", "合作", "见面会谈", "题跋鉴赏", "其他"):
            return "out"
    if y <= a and clause.startswith("为") and row["type"] == "题跋鉴赏":
        return "out"
    if y <= a and clause.startswith("经") and row["type"] == "引荐":
        return "in"
    if y <= a and re.fullmatch(r".{2,4}介绍.{2,4}从师", clause) and clause.endswith(row["alias"] + "从师"):
        return "in"
    return None


def orders(e, m):
    # “参加某人……个展预展会，题词并订购画件”跨逗号，单句候选器不覆盖。
    match = re.match(r"(?:在[^，。；]{1,20}举行的)?个展(?:预展会)?，(?:题词并)?(订购画件|订购作品|购画|买画)", e["text"][m["end"]:])
    if not match or not e["text"][:m["start"]].endswith("参加"):
        return
    a, b = (m["end"] + n for n in match.span(1))
    spans = people._spans(e, a, b, "S1.50")
    first, last = spans[0]["raw_start"], spans[-1]["raw_end"]
    yield dict(**m, action_id=f"{m['para_id']}:{first}:{last}", action_start=first,
               action_end=last, action_text=e["raw_text"][a:b], action_spans=spans,
               type="收藏交易", mentions=[[m["raw_start"], m["raw_end"]]])


def build_social(events, aliases, sources, circles, exclusions):
    mentions = people.extract_mentions(events.values(), aliases)
    evidence = defaultdict(list)
    candidates = people.extract_interactions(events.values(), aliases)
    for m in mentions:
        evidence[m["person_id"]].extend(m["evidence_spans"])
        event = events[m["event_id"]]
        if event["trajectory_eligible"] and people._eligible(m, event["text"]):
            candidates.extend(orders(event, m))

    rows = {}
    owner = aliases[people.OWNER]["person_id"]
    for r in candidates:
        pid, eid = r["person_id"], r["event_id"]
        if pid in exclusions:
            if exclusions[pid]["spans"] != r["evidence_spans"]:
                raise ValueError("stale exclusion")
            continue
        e = events[eid]
        if not e["trajectory_eligible"] or e["source_type"] in ("编者按语", "引用文献"):
            continue
        flow = direction(e, r)
        if not flow:
            continue
        actor, recipient = (owner, pid) if flow == "out" else (pid, owner)
        key = eid, pid, r["action_id"]
        rows[key] = dict(
            **r, interaction_id="interaction:" + ":".join(key), actor_id=actor,
            recipient_id=recipient, circle=circles[pid]["primary_circle"],
            alias_span=[r["raw_start"], r["raw_end"]],
            action_span=[r["action_start"], r["action_end"]],
            context=e["raw_text"][max(0, r["start"]-100):r["end"]+100],
            rule_id="S1.50", evidence=r["evidence_spans"] + r["action_spans"],
            source_rule_id=sources[eid]["rule_id"], verified=True,
            review_status=e["review_status"])

    persons = people.profile_people(mentions, rows.values(), circles)
    for p in persons:
        pid = p["person_id"]
        identity = aliases[p["standard_name"]]
        snippets = []
        for span in identity["life_evidence"]:
            e = events[span["event_id"]]
            pos = offset(e, span["raw_start"])
            snippets.append(e["raw_text"][pos:pos+100])
        p.update(aliases=identity["aliases"], death_year=identity["death_year"],
                 years_reason=identity["years_reason"], circle=p["primary_circle"],
                 life_evidence=identity["life_evidence"], bio_snippets=snippets,
                 evidence=evidence[pid], review_status=identity["review_status"])
        if not p["category"]:
            p["category"] = "谱主" if pid == owner else "年谱人物"
        if not p["circle"]:
            p["circle_reason"] = exclusions.get(pid, {}).get("reason", "无圈层原证")
        if not p["total"]:
            p["interaction_reason"] = "无核验交游"
    return persons, list(rows.values())


def main():
    paths = ["data/hbh_events_raw.json", "data/alias_map.json",
             "data/hbh_source_layer.json", "config/circles.json"]
    raw, names, layer, config = map(load, paths)
    provenance = raw["provenance"]
    inputs = {p: digest(p) for p in paths}
    lock = config["provenance"]
    if (provenance["source"] != SOURCE.as_posix() or digest(SOURCE) != provenance["document_id"]
            or names["provenance"] != provenance or layer["provenance"] != provenance
            or any(lock[k] != v for k, v in provenance.items())
            or lock["inputs"] != {p: inputs[p] for p in paths[:2]}):
        raise ValueError("source mismatch")
    events = index(raw, "events", "event_id")
    aliases = index(names, "aliases", "alias")
    sources = index(layer, "sources", "event_id")
    if events.keys() != sources.keys() or any(
            e[k] != sources[eid][k] for eid, e in events.items() for k in ("source_type", "confidence")):
        raise ValueError("source layer mismatch")
    persons, rows = build_social(events, aliases, sources, **config["outputs"])
    counts = Counter(r["type"] for r in rows)
    if not rows or counts["其他"] > .15 * len(rows):
        raise ValueError(counts)
    for name, records in (("persons", persons), ("interactions", rows)):
        table = dict(outputs={name: records}, counts={name: len(records)}, issues=[],
                     provenance=dict(provenance, inputs=inputs, circle_version=lock["version"]))
        Path(f"data/hbh_{name}.json").write_bytes(
            json.dumps(table, ensure_ascii=False, separators=(",", ":")).encode())
    print(len(persons), len(rows), counts)


if __name__ == "__main__":
    main()
