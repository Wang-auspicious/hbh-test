"""按年谱原句定位边界。未决候选只供核查，不能交给默认锚点查询。"""
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.geography import build_residences as index_residences
from pipeline.word_pages import SOURCE

DATA = Path("data")
TARGET = DATA / "hbh_residences.json"


def read(name):
    return json.loads((DATA / name).read_text(encoding="utf-8-sig"))


def calendar_outputs(rows):
    """年度范围是检索窗口，不是迁居日。暂住返程与举家迁回分别列证。"""
    periods = {}
    for row in rows:
        year = row["boundary_evidence"]["start"][0]["year"]
        if row["period"] not in periods:
            if periods:
                previous = list(periods.values())[-1]
                previous.update(end_year=year, end_exclusive=row["start"])
            periods[row["period"]] = dict(period=row["period"], start_year=year,
                                          start=row["start"], residence_ids=[])
        periods[row["period"]]["residence_ids"].append(row["residence_id"])
    stop = date.fromisoformat(rows[-1]["end_exclusive"])
    periods["杭州"].update(end_year=(stop - timedelta(days=1)).year,
                           end_exclusive=stop.isoformat())

    windows = []
    for i, row in enumerate(rows):
        if row["start"]:
            continue
        sources = row["boundary_evidence"]["start"]
        if row["place"] == "歙县":
            groups = [("暂住歙县及返金华均无确日", sources[:3]),
                      ("举家迁回歙县记载异年，迁入日未明", sources[3:])]
        elif row["place"] == "上海":
            groups = [("来沪日期存考，逃往上海及次年重游均不能确定移居日", sources)]
        elif row["place"] == "杭州":
            groups = [("赴杭与闻讯致信仅限定区间，入住杭州无确日", sources)]
        else:
            raise ValueError(f"{row['place']}缺少确证日界")
        for label, group in groups:
            dated = sorted(s["date"] for s in group if s["precision"] == "day")
            years = [s["year"] for s in group]
            lower, upper = (dated if row["place"] == "杭州" else
                            (str(min(years)), str(max(years))))
            windows.append(dict(
                reason=label, evidence_range=[lower, upper],
                candidates=[r["residence_id"] for r in rows[i-1:i+1]],
                event_ids=[s["event_id"] for s in group],
                pages=[[s["page"], s["page_end"]] for s in group]))

    daily, annual = [], []
    day = date.fromisoformat(rows[0]["start"])
    while day < stop:
        key = day.isoformat()
        pending = [w for w in windows
                   if w["evidence_range"][0] <= key[:len(w["evidence_range"][0])]
                   and key[:len(w["evidence_range"][1])] <= w["evidence_range"][1]]
        if len(pending) > 1:
            raise ValueError(f"{key} 过渡区间重叠")
        if pending:
            anchor = dict(date=key, status="unresolved_transition",
                          residence_id=None, place_id=None, **pending[0])
        else:
            # 未定迁入日只按证据窗口以外的期别推导，不回写精确日界。
            current = rows[0]
            for row in rows[1:]:
                if row["start"]:
                    reached = key >= row["start"]
                else:
                    upper = next(w["evidence_range"][1] for w in reversed(windows)
                                 if w["candidates"][-1] == row["residence_id"])
                    reached = key[:len(upper)] > upper
                if reached:
                    current = row
            anchor = dict(date=key, status="boundary" if key == current["start"] else "inferred",
                          residence_id=current["residence_id"], place_id=current["place_id"])
        daily.append(anchor)
        day += timedelta(days=1)
        if day == stop or day.year != int(key[:4]):
            annual.append(dict(year=int(key[:4]), **anchor))
    return dict(periods=list(periods.values()), daily_anchors=daily, annual_anchors=annual)


def build_residences():
    events_table = read("hbh_events_raw.json")
    provenance = events_table["provenance"]
    if sha256(SOURCE.read_bytes()).hexdigest() != provenance["document_id"]:
        raise ValueError("年谱原件不匹配")

    def rows(table, key, pk):
        items = table["outputs"][key]
        if (table["provenance"] != provenance or not items
                or len(items) != table["counts"][key]
                or len({r[pk] for r in items}) != len(items)):
            raise ValueError(f"{key} 来源、数量或主键异常")
        return items

    events = rows(events_table, "events", "event_id")
    locations = rows(read("hbh_locations.json"), "locations", "location_id")
    places = {p["name"]: p for p in rows(read("places.json"), "places", "place_id")}
    paragraphs = {p["para_id"]: p for p in read("paragraphs.json")}

    def cite(year, phrase, role, city=None):
        matches = [e for e in events if e["year"] == year and phrase in e["text"]
                   and e["kind"] == "content" and e["trajectory_eligible"]
                   and not e["posthumous_or_addendum"]]
        if len(matches) != 1:
            raise ValueError(f"{year} {role} 原证缺失或不唯一：{phrase}")
        e = matches[0]
        p = paragraphs[e["para_id"]]
        offset = e["raw_start"] - p["raw_start"]
        pages = [f["page"] for f in p["fragments"]
                 if f["start"] < e["raw_end"] and f["end"] > e["raw_start"]]
        if (not pages or (pages[0], pages[-1]) != (e["page"], e["page_end"])
                or p["raw_para"][offset:e["raw_end"] - p["raw_start"]] != e["raw_text"]):
            raise ValueError(f"{role} 原段错位")
        hits = []
        if city:
            hits = [l for l in locations if l["event_id"] == e["event_id"]
                    and l["place_id"] == places[city]["place_id"]
                    and l["date"] == e["date"] and l["trajectory_eligible"]
                    and not l["posthumous_or_addendum"]]
            if not hits:
                raise ValueError(f"{year} {role} 缺少{city}地点关联")
        fields = ("event_id", "para_id", "page", "page_end", "raw_start", "raw_end", "raw_text",
                  "year", "date", "date_raw", "precision", "calendar", "leap_month",
                  "source_type", "review_status")
        return dict({k: e[k] for k in fields}, rule_id=role,
                    location_ids=[l["location_id"] for l in hits],
                    location_evidence=[{k: l[k] for k in (
                        "location_id", "place_id", "raw_name", "semantic_type", "verified"
                    )} for l in hits])

    # 同址看房与入住合读；旅馆、离沪、来函日期均不作迁入日。
    boundaries = [
        ("金华", "歙县/金华", [
            cite(1865, "生于浙江金华县城西之铁岭头", "出生", "金华"),
            cite(1875, "居金华。于五经之外", "居住旁证", "金华")]),
        ("歙县", "歙县/金华", [
            cite(1878, "在歙县住二伯父家", "居住旁证", "歙县"),
            cite(1877, "宾老自己接腔说住潭渡", "应试期间住址旁证", "歙县"),
            cite(1879, "春，返金华。考入金华丽正书院", "返金华，不能据前次暂住推定连续定居"),
            cite(1889, "举家迁回原籍歙县潭渡村", "举家迁回", "歙县"),
            cite(1890, "先父将金华店务清理完毕后，全家返歙", "来信异年记载", "歙县")]),
        ("上海", "上海", [
            cite(1907, "星夜逃亡上海", "逃往上海", "上海"),
            cite(1907, "我们无从推知黄宾虹来沪的准确日期",
                 "存考：七月下旬仅为推测，来沪与后来移居有别", "上海"),
            cite(1907, "秋月离沪返里", "返乡旁证", "上海"),
            cite(1908, "春，重游沪江", "次年重游，非定居日", "上海")]),
        ("北京", "北平", [
            cite(1937, "入住石驸马后宅七号", "入住"),
            cite(1937, "看石驸马后宅7号屋", "同址看房", "北京")]),
        ("杭州", "杭州", [
            cite(1948, "至杭州，入住艺专宿舍栖霞岭十九号", "入住", "杭州"),
            cite(1948, "离沪赴杭", "出发，非入住记录", "杭州"),
            cite(1948, "陈中凡闻讯迁居杭州", "闻讯致信，非入住记录", "杭州")]),
    ]
    death = cite(1955, "医药罔效，长辞人间", "卒日")
    for source, expected in [(boundaries[0][2][0], "1865-01-27"),
                             (boundaries[3][2][0], "1937-06-22"), (death, "1955-03-25")]:
        if source["precision"] != "day" or source["date"] != expected:
            raise ValueError(f"{source['rule_id']}日界与原证不符")
    stop = (date.fromisoformat(death["date"]) + timedelta(days=1)).isoformat()
    issues = []
    candidates = []
    for city, period, sources in boundaries:
        primary = sources[0]
        start = None
        if primary["precision"] == "day" and primary["rule_id"] in ("出生", "入住"):
            start = date.fromisoformat(primary["date"]).isoformat()
        if not start:
            details = []
            for source in sources:
                when = source["date"]
                if source["precision"] == "year":
                    when += "年" + (source["date_raw"] or "")
                semantics = sorted({l["semantic_type"] + ("" if l["verified"] else "未核实")
                                    for l in source["location_evidence"]})
                label = "，".join([source["rule_id"], *semantics])
                pages = str(source["page"])
                if source["page_end"] != source["page"]:
                    pages += f"–{source['page_end']}"
                details.append(f"第{pages}页{when}（{label}）")
            issues.append(f"{city}缺核实迁入日：" + "；".join(details))
        candidates.append(dict(
            residence_id=f"residence:{places[city]['place_id']}:{primary['event_id']}",
            place_id=places[city]["place_id"], place=city, period=period,
            event_id=primary["event_id"], date=start, start=start,
            precision=primary["precision"], boundary_evidence={"start": sources}))

    for i, row in enumerate(candidates):
        following = candidates[i + 1] if i + 1 < len(candidates) else None
        row["end_exclusive"] = following["start"] if following else stop
        evidence = row["boundary_evidence"]
        evidence["end_exclusive"] = following["boundary_evidence"]["start"] if following else [death]
        row["event_ids"] = [s["event_id"] for group in evidence.values() for s in group]
        row["status"] = "resolved" if row["start"] and row["end_exclusive"] else "unresolved"

    outputs = calendar_outputs(candidates)
    # 默认索引只接受完整确证链；诊断期表不能作为其输入。
    if issues:
        outputs.update(residences=[], candidates=candidates)
    else:
        outputs.update(residences=index_residences(candidates).periods, candidates=[])
    result = dict(outputs=outputs, counts={k: len(v) for k, v in outputs.items()},
                  issues=issues, provenance=provenance)
    TARGET.write_bytes(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    return result


if __name__ == "__main__":
    result = build_residences()
    print(result["counts"])
