"""AC-09：独立回读原段、事件、地点与居所，逐日核对唯一归属。"""
from datetime import date, timedelta
import json
from pathlib import Path
from functools import cache
from unittest import TestCase

DAY = timedelta(days=1)
BIRTH = date(1865, 1, 27)
DEATH = date(1955, 3, 25)


def strict_loads(serialized):
    def unique_keys(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise AssertionError(f"JSON 重复键：{key}")
            obj[key] = value
        return obj

    return json.loads(serialized, object_pairs_hook=unique_keys)


@cache
def read(name):
    return strict_loads(Path("data", name + ".json").read_text(encoding="utf-8"))


def validate(rows):
    events = {e["event_id"]: e for e in read("hbh_events_raw")["outputs"]["events"]}
    places = {p["place_id"]: p for p in read("places")["outputs"]["places"]}
    locations = {l["location_id"]: l for l in read("hbh_locations")["outputs"]["locations"]}
    paragraphs = {p["para_id"]: p for p in read("paragraphs")}
    assert len({r["residence_id"] for r in rows}) == len(rows)
    assert [r["period"] for r in rows] == ["歙县/金华", "歙县/金华", "上海", "北平", "杭州"]
    assert [r["place"] for r in rows] == ["金华", "歙县", "上海", "北京", "杭州"]
    assert rows[0]["start"] == BIRTH.isoformat()
    assert rows[-1]["end_exclusive"] == (DEATH + DAY).isoformat(), "末期须含卒日"
    for i, row in enumerate(rows):
        place = places[row["place_id"]]
        assert place["name"] == row["place"] and not place["scenic_only"]
        expected_id = f"residence:{place['place_id']}:{row['event_id']}"
        assert row["residence_id"] == expected_id, "居所编号"
        bounds = row["boundary_evidence"]
        if i + 1 < len(rows):
            assert row["end_exclusive"] == rows[i + 1]["start"]
            assert bounds["end_exclusive"] == rows[i + 1]["boundary_evidence"]["start"]
        else:
            assert len(bounds["end_exclusive"]) == 1
            last = bounds["end_exclusive"][0]
            assert last["rule_id"] == "卒日" and last["page"] == 622
            assert last["location_ids"] == last["location_evidence"] == []
            death = events[bounds["end_exclusive"][0]["event_id"]]
            assert death["date"] == DEATH.isoformat() and "长辞人间" in death["text"]
        assert row["event_ids"] == [s["event_id"] for s in bounds["start"] + bounds["end_exclusive"]]
        for source in bounds["start"] + bounds["end_exclusive"]:
            event = events[source["event_id"]]
            assert event["kind"] == "content" and event["trajectory_eligible"]
            assert not event["posthumous_or_addendum"] and source["rule_id"]
            for key in ("para_id", "page", "page_end", "year", "calendar", "leap_month", "raw_start", "raw_end", "date", "date_raw",
                        "precision", "raw_text", "source_type", "review_status"):
                assert source[key] == event[key], f"原证字段 {key}"
            p = paragraphs[event["para_id"]]
            assert event["raw_span"] == [source["raw_start"], source["raw_end"]]
            pages = [part["page"] for part in p["fragments"]
                     if part["end"] > source["raw_start"] and part["start"] < source["raw_end"]]
            assert [pages[0], pages[-1]] == [source["page"], source["page_end"]], "原证页码"
            a, b = (x - p["raw_start"] for x in event["raw_span"])
            assert p["raw_para"][a:b] == event["raw_text"]
        hits = [locations[k] for s in bounds["start"] for k in s["location_ids"]]
        assert hits and all(l["place_id"] == row["place_id"] and
                            l["event_id"] in {s["event_id"] for s in bounds["start"]} for l in hits)
        assert row["event_id"] == bounds["start"][0]["event_id"]
        primary = events[row["event_id"]]
        assert primary["year"] == (1865, 1878, 1907, 1937, 1948)[i]
        assert row["precision"] == primary["precision"]
        assert row["date"] == row["start"]
        if row["start"] is not None:
            assert primary["precision"] == "day" and primary["date"] == row["start"]
            assert any(word in primary["text"] for word in ("生于", "入住", "迁居", "定居", "移家"))
        complete = row["start"] and row["end_exclusive"]
        assert row["status"] == ("resolved" if complete else "unresolved")


def expected_issue(row):
    details = []
    for source in row["boundary_evidence"]["start"]:
        first, last = source["page"], source["page_end"]
        page = str(first) if first == last else f"{first}–{last}"
        when = source["date"]
        if source["precision"] == "year":
            when += "年" + (source["date_raw"] or "")
        tags = {hit["semantic_type"] + ("" if hit["verified"] else "未核实")
                for hit in source["location_evidence"]}
        label = "，".join([source["rule_id"], *sorted(tags)])
        details.append(f"第{page}页{when}（{label}）")
    return row["place"] + "缺核实迁入日：" + "；".join(details)


def validate_annual(actual, expected):
    years = [a["year"] for a in actual]
    assert len(set(years)) == len(years), "年度锚点重复年"
    assert years == list(range(BIRTH.year, DEATH.year + 1)), "年度锚点漏年或乱序"
    assert actual == expected, "年度锚点与逐日推导不符"


def validate_calendar(table):
    out = table["outputs"]
    assert set(out) == {"periods", "residences", "candidates", "daily_anchors", "annual_anchors"}
    assert table["counts"] == {k: len(v) for k, v in out.items()}, "输出计数"
    assert out["residences"] == [] and out["candidates"], "未决链不得作精确索引"
    rows = out["candidates"]
    assert [r["start"] for r in rows] == [
        BIRTH.isoformat(), None, None, "1937-06-22", None], "未决迁入日不得填补"
    validate(rows)
    raw = read("hbh_events_raw")
    assert table["provenance"] == raw["provenance"]
    events = {e["event_id"]: e for e in raw["outputs"]["events"]}
    locations = read("hbh_locations")["outputs"]["locations"]
    expected = [
        [(37, "生于浙江金华"), (43, "居金华")],
        [(46, "在歙县住二伯父家"), (45, "住潭渡"), (46, "返金华"),
         (55, "举家迁回"), (56, "全家返歙")],
        [(78, "逃亡上海"), (81, "无从推知黄宾虹来沪的准确日期"),
         (82, "离沪返里"), (91, "重游沪江")],
        [(452, "入住石驸马后宅七号"), (451, "看石驸马后宅7号屋")],
        [(561, "入住艺专宿舍"), (560, "离沪赴杭"), (563, "闻讯迁居杭州")],
    ]
    roles = [
        ["出生", "居住旁证"],
        ["居住旁证", "应试期间住址旁证", "返金华，不能据前次暂住推定连续定居",
         "举家迁回", "来信异年记载"],
        ["逃往上海", "存考：七月下旬仅为推测，来沪与后来移居有别", "返乡旁证", "次年重游，非定居日"],
        ["入住", "同址看房"],
        ["入住", "出发，非入住记录", "闻讯致信，非入住记录"],
    ]
    evidence = []
    for row, samples, rules in zip(rows, expected, roles):
        group = row["boundary_evidence"]["start"]
        assert [s["rule_id"] for s in group] == rules
        actual = []
        for source, (page, phrase) in zip(group, samples):
            event = events[source["event_id"]]
            assert event["page"] == page and phrase in event["text"]
            hits = [loc for loc in locations if loc["event_id"] == event["event_id"]
                    and loc["place_id"] == row["place_id"] and loc["trajectory_eligible"]
                    and not loc["posthumous_or_addendum"] and loc["date"] == event["date"]]
            if page not in (452, 46) or phrase == "在歙县住二伯父家":
                assert hits
            assert source["location_ids"] == [loc["location_id"] for loc in hits]
            assert source["location_evidence"] == [
                {k: loc[k] for k in ("location_id", "place_id", "raw_name",
                                     "semantic_type", "verified")} for loc in hits]
            actual.append(event)
        evidence.append(actual)

    assert table["issues"] == [expected_issue(rows[i]) for i in (1, 2, 4)], "非法或缺失的过渡说明"
    beijing = evidence[3][0]["date"]
    assert beijing == "1937-06-22"
    assert [e["date"] for e in evidence[4]] == ["1948", "1948-09-16", "1948-10-10"]
    assert [e["year"] for e in evidence[1][3:]] == [1889, 1890]
    periods = out["periods"]
    assert [(p["period"], p["start_year"], p["end_year"]) for p in periods] == [
        ("歙县/金华", 1865, 1907), ("上海", 1907, 1937),
        ("北平", 1937, 1948), ("杭州", 1948, 1955)]
    for p in periods:
        members = [r for r in rows if r["period"] == p["period"]]
        assert p["residence_ids"] == [r["residence_id"] for r in members]
        assert p["start"] == members[0]["start"]
        assert p["end_exclusive"] == members[-1]["end_exclusive"]

    def expected_day(day):
        key = day.isoformat()
        year = day.year
        if 1877 <= year <= 1879:
            pending = 1, evidence[1][:3], ["1877", "1879"]
        elif 1889 <= year <= 1890:
            pending = 1, evidence[1][3:], ["1889", "1890"]
        elif 1907 <= year <= 1908:
            pending = 2, evidence[2], ["1907", "1908"]
        elif "1948-09-16" <= key <= "1948-10-10":
            pending = 4, evidence[4], ["1948-09-16", "1948-10-10"]
        else:
            i = (0 if year < 1889 else 1 if year < 1907 else 2 if key < beijing
                 else 3 if key < "1948-09-16" else 4)
            return dict(date=key, residence_id=rows[i]["residence_id"],
                        place_id=rows[i]["place_id"],
                        status="boundary" if day == BIRTH or key == beijing else "inferred")
        i, sources, span = pending
        reason = {
            "1877": "暂住歙县及返金华均无确日",
            "1889": "举家迁回歙县记载异年，迁入日未明",
            "1907": "来沪日期存考，逃往上海及次年重游均不能确定移居日",
            "1948-09-16": "赴杭与闻讯致信仅限定区间，入住杭州无确日",
        }[span[0]]
        return dict(date=key, status="unresolved_transition", residence_id=None,
                    place_id=None, reason=reason, evidence_range=span,
                    candidates=[rows[j]["residence_id"] for j in (i-1, i)],
                    event_ids=[e["event_id"] for e in sources],
                    pages=[[e["page"], e["page_end"]] for e in sources])

    daily = out["daily_anchors"]
    assert len(daily) == (DEATH - BIRTH).days + 1, "逐日长度"
    annual = []
    unresolved = 0
    for offset, record in enumerate(daily):
        day = BIRTH + offset * DAY
        expected_record = expected_day(day)
        assert record["date"] == day.isoformat(), f"{day} 重叠或缺口"
        assert record == expected_record, f"{day} 锚点不符"
        unresolved += record["status"] == "unresolved_transition"
        if day == DEATH or day.year != (day + DAY).year:
            annual.append(dict(year=day.year, **expected_record))
    validate_annual(out["annual_anchors"], annual)
    assert [a["year"] for a in annual] == list(range(1865, 1956))
    boundary = (date.fromisoformat(beijing) - BIRTH).days
    assert daily[boundary - 1]["place_id"] == rows[2]["place_id"]
    assert daily[boundary]["place_id"] == rows[3]["place_id"]
    return len(daily), len(annual), unresolved


def check_rejections(serialized):
    case = TestCase()

    # 在解析前插入伪造日期，保留后一个 null，复现默认解析器的静默覆盖。
    place = serialized.index('"place":"歙县"')
    start = serialized.index('"start":null', place)
    forged = serialized[:start] + '"start":"1907-01-01",' + serialized[start:]
    with case.assertRaisesRegex(AssertionError, "JSON 重复键：start"):
        strict_loads(forged)

    def reject(message, mutate):
        table = strict_loads(serialized)
        out = table["outputs"]
        mutate(table, out["candidates"], out["daily_anchors"])
        table["counts"] = {key: len(value) for key, value in out.items()}
        with case.assertRaisesRegex(AssertionError, message):
            validate_calendar(table)

    july = (date(1907, 7, 15) - BIRTH).days
    move = (date(1937, 6, 22) - BIRTH).days
    reject("1907-07-15 锚点不符", lambda t, r, d: d[july].pop("reason"))
    reject("1907-07-15 锚点不符", lambda t, r, d: d[july].update(reason="已核实"))
    reject("1907-07-15 锚点不符", lambda t, r, d: d[july]["candidates"].pop())
    reject("1907-07-15 锚点不符", lambda t, r, d: d[july]["pages"][0].append(79))
    reject("逐日长度", lambda t, r, d: d.pop(july))
    reject("重叠或缺口", lambda t, r, d: d[july].update(d[july - 1]))
    reject("1937-06-22 锚点不符", lambda t, r, d: d[move].update(
        residence_id=r[2]["residence_id"], place_id=r[2]["place_id"]))
    reject("末期须含卒日", lambda t, r, d: r[-1].update(end_exclusive=DEATH.isoformat()))
    reject("原证字段 page", lambda t, r, d: r[0]["boundary_evidence"]["start"][0].update(page=38))
    reject("非法或缺失", lambda t, r, d: t["issues"].append("来源错误"))

    transition = 1907 - BIRTH.year
    reject("年度锚点漏年", lambda t, r, d: t["outputs"]["annual_anchors"].pop(transition))
    reject("年度锚点重复年", lambda t, r, d:
           t["outputs"]["annual_anchors"][transition].update(year=1908))

    def fake_annual(table, rows, daily):
        table["outputs"]["annual_anchors"][transition] = dict(
            year=1907, date="1907-12-31", status="inferred",
            residence_id=rows[2]["residence_id"], place_id=rows[2]["place_id"])

    reject("年度锚点与逐日推导不符", fake_annual)

    def fake_start(table, rows, daily):
        rows[1]["end_exclusive"] = "1907-01-01"
        rows[2].update(start="1907-01-01", date="1907-01-01")

    reject("未决迁入日不得填补", fake_start)
    changed = strict_loads(serialized.replace("residence:", "invalid:"))
    with case.assertRaisesRegex(AssertionError, "居所编号"):
        validate_calendar(changed)


def check_calendar():
    serialized = Path("data/hbh_residences.json").read_text(encoding="utf-8")
    days, years, unresolved = validate_calendar(strict_loads(serialized))
    check_rejections(serialized)
    print(f"AC-09：{days} 日，{years} 年，重复和遗漏均为 0，"
          f"未决 {unresolved} 日，1937-06-22 归北平；反例均被拒绝。")


if __name__ == "__main__":
    check_calendar()
