"""AC-09 地名逐次落表。span 是事件内简体码点，evidence 是原文全局半开区间。"""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.geography import ALIASES, CENTERS, SCENIC_ONLY, resolve_places
from pipeline.word_pages import SOURCE
from scripts.build_sources import evidence

DATA = Path("data")
INDIRECT = "画题/间接提及"


def build_places():
    for name, (lat, lng) in CENTERS.items():
        aliases = sorted(a for a, target in ALIASES.items() if target == name)
        yield dict(place_id=f"place:{name}", name=name, aliases=aliases,
                   lat=lat, lng=lng, scenic_only=name in SCENIC_ONLY,
                   coordinate_source="pipeline/geography.py:CENTERS",
                   display_names=[name, *aliases])


# 年谱中兼作人名、国名等的字不能只凭邻近动词认作城市。
NON_CITY = re.compile(r"(?<=江)苏|苏(?:东坡|子瞻|曼殊|干英|里文|联|溪场|稽镇|、米)|杭堇浦")
OTHER_LEAD = re.compile(
    r"族侄|吴与鲍|潘飞声|哲夫社长|胡适|黄节|孙中山|容庚|邱石冥|陈隽甫|张虹|过旭初|过惕生")


def contextual_rule(hit):
    """复核跨分句主语及动词歧义；不把叙述年份当作追述中的到访年份。"""
    text, start, end = hit["text"], hit["start"], hit["end"]
    if not hit["action"]:
        return hit["rule_id"]
    a, b = hit["action_span"]
    lead = text[:a]
    gap = text[b:start]
    if (re.match(r"寄存|住屋|回信|至今|过旭初|过惕生|寓得暇", text[a:])
            or re.match(r"(?:至|到)[初年月日一二三四五六七八九十0-9]", text[a:])
            or re.search(r"未|应在|鉴定）", text[end:end+5])
            or re.search(r"\d{4}年|去年|自幼", lead[-24:])
            or re.search(r"任|组织|省通志馆", gap)):
        return "动作歧义"
    sentence = re.split(r"[。！？；]", lead)[-1]
    if (re.match(r"报导：|孙中山|初春，张虹|《夏承焘集", text)
            or OTHER_LEAD.search(sentence) and not re.search(r"黄宾虹|谱主|鄙人|仆", sentence)):
        return "他人叙事"
    return hit["rule_id"]


def records(event, places):
    for hit in resolve_places(event, places):
        start, end = hit["start"], hit["end"]
        if len(hit["surface"]) == 1 and NON_CITY.match(event["text"], start):
            continue
        rule = contextual_rule(hit)
        action_span = hit["action_span"] if rule == hit["rule_id"] else None
        # 回信地址也属通信去向，不能把“回信”的“回”当作返程。
        mail = re.search(r"(?:转寄|函寄|寄|致函|致电|去函)(?:至|往|给|到)?$", event["text"][:start])
        if mail and rule != "画题" and len(hit["surface"]) > 1:
            rule = "通信去向"
            action_span = list(mail.span())
        direct = action_span is not None
        personal = direct and rule != "通信去向"
        left, right = start, end
        if action_span:
            left, right = min(left, action_span[0]), max(right, action_span[1])
        key = f"location:{event['event_id']}:{hit['place_id']}:{start}:{end}"
        yield dict(
            location_id=key, event_id=event["event_id"], place_id=hit["place_id"],
            place=hit["place"], year=event["year"], date=event["date"],
            date_raw=event["date_raw"], precision=event["precision"],
            date_precision=event["date_precision"], source_type=event["source_type"],
            posthumous_or_addendum=event["posthumous_or_addendum"],
            trajectory_eligible=event["trajectory_eligible"],
            raw_name=hit["surface"], span=[start, end],
            semantic_type=rule if direct else INDIRECT,
            subject="黄宾虹" if personal else None,
            action=event["text"][slice(*action_span)] if direct else None,
            action_span=action_span, verified=direct, rule_id=rule,
            reason=None if personal else ("仅核去向" if direct else rule),
            evidence=evidence(event, rule, (left, right)),
        )


def build_locations():
    table = json.loads((DATA / "hbh_events_raw.json").read_text(encoding="utf-8-sig"))
    provenance = table["provenance"]
    if sha256(SOURCE.read_bytes()).hexdigest() != provenance["document_id"]:
        raise ValueError("年谱原件不匹配")
    events = table["outputs"]["events"]
    if (not events or len(events) != table["counts"]["events"]
            or len({e["event_id"] for e in events}) != len(events)
            or any(e["kind"] != "content" for e in events)):
        raise ValueError("正文事件缺失或重复")
    places = list(build_places())
    locations = [row for event in events for row in records(event, places)]
    counts = dict(places=len(places), locations=len(locations),
                  by_type=Counter(r["semantic_type"] for r in locations))
    outputs = []
    for filename, name, rows in (("places.json", "places", places),
                                 ("hbh_locations.json", "locations", locations)):
        target = DATA / filename
        stats = {name: len(rows)}
        if name == "locations":
            stats["by_type"] = counts["by_type"]
        result = dict(outputs={name: rows}, counts=stats, issues=[], provenance=provenance)
        target.write_bytes(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode())
        outputs.append(target.as_posix())
    return dict(outputs=outputs, counts=counts, issues=[], provenance=provenance)


if __name__ == "__main__":
    print(json.dumps(build_locations(), ensure_ascii=False))
