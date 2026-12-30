"""逐事件主题；疾病以逐词核定表为准，其他主题沿用正文子句规则。"""

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.people import OWNER, _spans
from pipeline.themes import _RULES, _clauses, _subject, bind_creations
from scripts.build_health import OUTPUT as HEALTH_PATH, build_health, read


RULE_IDS = {"革命政治": "S1.66", "教学育人": "S1.67", "通信往来": "S1.68",
            "展览社集": "S1.69", "疾病健康": "S1.69"}
EXHIBIT_ACTION = re.compile(
    r"参加|参与|参观|观摩|举办|举行|出席|组织|发起|出品|受邀|主持|筹办|筹备|"
    r"参展|展出|赴.{0,18}雅集|开办(?:画展|个展|展览)"
)


def exhibition_subject(event, base, masked, match):
    prefix = masked[:match.start()]
    subject = _subject(event, base, prefix)
    if subject == "他人" or not EXHIBIT_ACTION.search(masked[:match.end()]):
        return None
    if re.search(r"闻悉|听说|得知|报道|转述|来信|未参加|未能|取消", prefix):
        return None
    # “中国画会总干事”等机构定语不构成参加画会的证据。
    if match[0] == "画会" and masked[match.end():].startswith(("总干事", "同仁", "同人", "、")):
        return None
    # 换句后不能把前一主语的展品、主办行为自动转给谱主。
    if not re.search(r"宾虹|宾老|谱主|黄先生|本人", prefix) and subject == "本人":
        if match[0] == "展出" and not re.search(r"所藏|亲莅|以画参加", event["text"]):
            return None
        if (base and re.search(r"发起|举办|举行", prefix)
                and not re.search(r"参加|参与|出品|参观|观摩|^与", prefix)
                and not re.search(r"(?:黄宾虹|宾老)(?:书画展|个展)", event["text"])):
            return None
    return subject


def classify(event, decisions):
    hits = defaultdict(list)

    def record(topic, start, end, subject=None, ruling=None):
        rule = RULE_IDS.get(topic, "S1.64")
        hits[topic].append(dict(
            topic=topic, trigger=event["text"][start:end], span=[start, end],
            subject=subject, ruling=ruling, rule_id=rule,
            evidence_spans=_spans(event, start, end, rule)))

    for base, masked, _ in _clauses(event["text"]):
        for name, pattern in _RULES.items():
            if name == "疾病健康":
                continue
            for match in pattern.finditer(masked):
                subject = None
                if name == "展览社集":
                    subject = exhibition_subject(event, base, masked, match)
                    if not subject:
                        continue
                record(name, base + match.start(), base + match.end(), subject)

    for work in bind_creations(event):
        start, end = work["action_span"][0], work["title_span"][1] + 1
        record("创作", start, end, "本人")
    for row in decisions:
        if row["topic_eligible"]:
            i = row["offset"]
            record("疾病健康", i, i + len(row["trigger"]), row["subject"], row["ruling"])

    topics = [name for name in _RULES if name in hits]
    matches = [hit for name in topics for hit in hits[name]]
    subjects = {hit["subject"] for hit in matches if hit["subject"]}
    owner_only = subjects == {"本人"}
    return dict(topics=topics or ["其他"], matches=matches,
                subject_id=OWNER if owner_only else None,
                subject_reason=None if owner_only else (
                    "亲属或多主语，见逐词裁定" if subjects else "无明确主语"),
                review_status=event["review_status"])


def build_topics():
    data = read("hbh_events_raw.json")
    layer = read("hbh_source_layer.json")
    report = json.loads(HEALTH_PATH.read_text(encoding="utf-8-sig"))
    # 从原件批次和锁定裁定复算，拒绝漏项、错版或被改写的候选表。
    if report != build_health():
        raise ValueError("病历与正文或核定结果不符")
    decisions = defaultdict(list)
    for row in report["outputs"]["health_candidates"]:
        decisions[row["event_id"]].append(row)

    sources = layer["outputs"]["sources"]
    by_id = {s["event_id"]: s for s in sources}
    events = data["outputs"]["events"]
    keys = {e["event_id"] for e in events}
    if (not keys or len(keys) != len(events) or len(sources) != len(events)
            or keys != by_id.keys() or not decisions.keys() <= keys):
        raise ValueError("事件与来源主键不一致")
    rows = []
    for event in events:
        eid = event["event_id"]
        source = by_id[eid]
        if event["kind"] != "content" or any(
                source[k] != event[k] for k in ("source_type", "confidence")):
            raise ValueError(eid)
        rows.append(dict(event, event=event, source=source,
                         **classify(event, decisions[eid])))
    counts = Counter(topic for row in rows for topic in row["topics"])
    return dict(provenance=data["provenance"], issues=data["issues"],
                outputs=dict(topics=rows), counts=dict(events=len(events), topics=len(rows),
                                                       by_topic=dict(counts)))


if __name__ == "__main__":
    result = build_topics()
    (ROOT / "data/hbh_topics.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(result["counts"])
