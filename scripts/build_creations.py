"""由年谱动作建立作品目录。year 沿用事件编年，不另推作品断代。"""

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.people import OWNER, _spans
from pipeline.themes import _REFERENCE, _genre, bind_creations

DATA = ROOT / "data"
SEAL = re.compile(r'自刻“([^“”]{2,40})[”“](?=白文印|朱文印|闲章|印章)')
PERSON = re.compile(r"^[\s“「]*(?:宾虹|谱主|宾老|黄先生|本人|鄙人|余|仆|吾|我)")
CONTEXT = re.compile(
    r"[甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥\d一二三四五六七八九十廿卅"
    r"年月日本是此际约时初春夏秋冬仲暮新腊间之早晚重上下旬至]+|"
    r"应.{1,18}(?:请|约|命)|.{0,16}(?:索画|乞画|约稿)|聘为主编|任主编|"
    r"闻讯如隔世重生|重游.{2,8}|归沪|将南下|为[^，。]+题署")


def read(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8-sig"))


def candidates(event, aliases):
    """等长替换只供主题规则识别，返回的各区间始终切原文。"""
    text = event["text"]
    normalized = aliases.sub(lambda m: "宾虹".ljust(len(m[0])), text)
    normalized = SEAL.sub(lambda m: f"自刻《{m[1]}》", normalized)
    normalized = re.sub(r"发表(?=了?《)", "出版", normalized)
    last_end = last_title = None
    subject = event.get("subject") or ""
    if aliases.fullmatch(subject):
        subject = OWNER
    for hit in bind_creations(dict(event, text=normalized, subject=subject)):
        i, j = hit["clause_span"]
        a, b = hit["action_span"]
        l, r = hit["title_span"]
        prefix, title = normalized[i:a], text[l:r]
        if "》" in prefix:
            # 换动作可以承接上一个已核实的主语，但不能跨过新主语。
            if (last_end != j or not re.fullmatch(
                    r"[\s、并且又及和与再]*", text[last_title+1:a])):
                continue
            prefix = ""
        if "《" in title or not title.strip() or _REFERENCE.search(title):
            continue
        if "《" in text[b:l-1] and not re.fullmatch(
                r"(?:[了有成\s]*(?:《[^《》]{2,40}》[、及与和并\s]+)+)", text[b:l-1]):
            continue
        # “为某题张某所作《…》”中最近的“作”不是题跋人的动作。
        if re.search(r"题|跋|所$|来信|转述|委托|代请|未曾|并未|请人|让|命令", prefix):
            continue
        if re.match(r"(?:卷)?题(?:诗|跋|耑|词)", text[r+1:j]):
            continue
        if not PERSON.match(prefix) and last_end != j:
            if event.get("subject") and not aliases.fullmatch(event["subject"]):
                continue
            # 省略主语仅接受编年起句、时令及明确的应请等上下文。
            previous = re.split(r"[，,；;。！？!?\n：:]", text[:max(0, i-1)])[-1]
            if (i and last_end != i-1 and not CONTEXT.fullmatch(previous)
                    and not (event.get("source_type") == "HBH自撰" and text[a:b] == "自题")):
                continue
            if re.match(r"(?:著|编著)有|以新作|赴京与编", text[a:j]) or "邮寄自著" in prefix:
                continue
        kind = hit["creation_type"]
        genre = _genre(kind, title)
        if kind == "作画" and re.search(r"感言|叙言|序$|得.字$", title):
            kind, genre = "著述", "其他"
        elif kind == "作画" and re.search(r"财神|慰亲|仕女|人物", title):
            genre = "人物"
        elif kind == "作画" and re.search(r"花卉|百合|蔬果", title):
            genre = "花鸟"
        last_end, last_title = j, r
        yield dict(title=title, action=kind, genre=genre, trigger=text[a:b],
                   clause=text[i:j], clause_span=[i, j], action_span=[a, b],
                   title_span=[l, r])


def build_creations():
    data = read("hbh_events_raw")
    aliases, places, locations = map(read, ("alias_map", "places", "hbh_locations"))
    if any(x["provenance"] != data["provenance"] for x in (aliases, places, locations)):
        raise ValueError("来源批次不一致")
    names = {a["alias"] for a in aliases["outputs"]["aliases"]
             if a["person_id"] == OWNER and a["standard_name"] == OWNER}
    if OWNER not in names:
        raise ValueError("缺少谱主")
    owner = re.compile("|".join(map(re.escape, sorted(names, key=lambda s: (-len(s), s)))))
    valid_places = {p["place_id"] for p in places["outputs"]["places"]}
    by_event = defaultdict(list)
    for loc in locations["outputs"]["locations"]:
        if loc["place_id"] not in valid_places:
            raise ValueError(loc["location_id"])
        by_event[loc["event_id"]].append(loc)

    rows, works = [], {}
    for event in data["outputs"]["events"]:
        if event["kind"] != "content":
            continue
        eid, year = event["event_id"], event["year"]
        for hit in candidates(event, owner):
            left, right = hit["title_span"]
            # 动作表保留原题及偏移。题跋的创作对象是题跋文字，不能据此认定原作作者。
            title = hit["title"]
            if hit["action"] == "题跋":
                title = f"{OWNER}题跋《{title}》"
            aid = f"artwork:{OWNER}:{year}:{title}"
            evidence = _spans(event, *hit["clause_span"], "S1.72")
            row = dict(hit, creation_id=f"creation:{eid}:{left}:{right}",
                       artwork_id=aid, creator_id=OWNER, year=year, event_id=eid,
                       source_type=event["source_type"], evidence=evidence)
            rows.append(row)
            work = works.setdefault(aid, dict(
                artwork_id=aid, creator_id=OWNER, title=title, year=year,
                genre=hit["genre"], place_ids=set(), event_ids=set(), asset_ids=[],
                provenance=[], featured=False))
            work["event_ids"].add(eid)
            work["provenance"].extend(evidence)
            for loc in by_event[eid]:
                start, end = loc["span"]
                if left <= start < end <= right:
                    work["place_ids"].add(loc["place_id"])
    for work in works.values():
        for field in ("event_ids", "place_ids"):
            work[field] = sorted(work[field])
    return rows, list(works.values()), data["provenance"], data["issues"]


if __name__ == "__main__":
    creations, artworks, provenance, issues = build_creations()
    for name, key, rows in (("hbh_creations", "creations", creations),
                            ("artworks", "artworks", artworks)):
        counts = {key: len(rows), "by_genre": dict(Counter(r["genre"] for r in rows))}
        if key == "creations":
            counts["by_action"] = dict(Counter(r["action"] for r in rows))
        result = dict(outputs={key: rows}, counts=counts, provenance=provenance, issues=issues)
        (DATA / f"{name}.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(counts)
