"""AC-09: python tests/test_geography.py"""

from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.geography import anchor_at, build_residences, resolve_places


HOME, VISIT, MAIL, INDIRECT = "居住", "实际游历", "通信去向", "画题/间接提及"


def hits(text):
    return [(r["place"], r["category"]) for r in resolve_places(text)]


def validate_titles(rows):
    for row in rows:
        if any(m.start() < row["start"] < m.end() for m in re.finditer("《[^》]+》", row["text"])):
            if row["category"] != INDIRECT or row["action_span"] is not None:
                raise AssertionError("题名生成亲历或通信关系")


class Geography(unittest.TestCase):
    def test_ac09(self):
        self.assertEqual(hits("居沪，赴黄山，寄北平，在上海画《黄山图》。"), [
            ("上海", HOME), ("黄山", VISIT), ("北京", MAIL),
            ("上海", INDIRECT), ("黄山", INDIRECT)])
        rows = resolve_places("赴黄山写生，作《黄山图》《西湖册》《游泰山记》。")
        self.assertEqual([r["category"] for r in rows], [VISIT, INDIRECT, INDIRECT, INDIRECT])
        validate_titles(rows)
        rows[1]["category"] = VISIT
        with self.assertRaisesRegex(AssertionError, "题名"):
            validate_titles(rows)

    def test_context(self):
        for text in ("黄山派", "扬州八怪", "北京时期", "傅雷赴黄山", "友人自黄山来访",
                     "画论引述：黄山", "论画云游黄山", "未曾赴黄山", "来友游黄山"):
            with self.subTest(text=text):
                self.assertEqual([c for _, c in hits(text)], [INDIRECT])
        self.assertEqual(hits({"text": "登黄山", "subject": "张大千"}), [("黄山", INDIRECT)])
        self.assertEqual(hits("转寄至北平"), [("北京", MAIL)])
        self.assertEqual(hits("黄宾虹致函杭州"), [("杭州", MAIL)])
        self.assertEqual(hits("在南京任教"), [("南京", VISIT)])
        self.assertEqual(hits("赴上海作《黄山图》"), [("上海", VISIT), ("黄山", INDIRECT)])
        self.assertEqual(hits("迁居杭州"), [("杭州", HOME)])
        self.assertEqual(hits("唐明皇蒙尘，曾过嘉陵江"), [("嘉陵江", INDIRECT)])
        self.assertEqual(hits("傅雷，曾赴黄山"), [("黄山", INDIRECT)])
        self.assertEqual(hits("至于广东支社的活动"), [("广州", INDIRECT)])
        self.assertEqual(hits("移居上海的念头"), [("上海", INDIRECT)])
        for name in "黄山 泰山 峨眉山 青城山 九华山 南岳 武夷山 雁荡山 漓江 嘉陵江 富春江 天台山".split():
            self.assertEqual(hits("卜居" + name), [(name, VISIT)])
            self.assertEqual(hits("友人卜居" + name), [(name, INDIRECT)])

    def test_dictionary_and_bounds(self):
        for alias, name in zip("北平 西湖 徽州 潭渡 金陵 栖霞山 汉口 武昌 广东 泰安 福建".split(),
                               "北京 杭州 歙县 歙县 南京 南京 武汉 武汉 广州 泰山 福州".split(), strict=True):
            self.assertEqual(hits("赴" + alias), [(name, VISIT)])
        for alias, name in zip("沪杭苏穗", ["上海", "杭州", "苏州", "广州"], strict=True):
            self.assertEqual(hits("赴" + "甲"*5 + alias), [(name, VISIT)])
            self.assertEqual(hits("赴" + "甲"*6 + alias), [])
            self.assertEqual(hits("寄" + alias), [])
        self.assertEqual(hits("赴宁，赴闽"), [])
        self.assertEqual(hits("赴" + "甲"*34 + "黄山"), [("黄山", VISIT)])
        self.assertEqual(hits("赴" + "甲"*35 + "黄山"), [("黄山", INDIRECT)])
        custom = [{"place_id": "city", "name": "成都", "aliases": ["蓉城"], "lat": 30.66, "lng": 104.06}]
        self.assertEqual(resolve_places("至蓉城", custom)[0]["place_id"], "city")
        for key, value in (("lat", 17), ("lat", 54), ("lng", 72), ("lng", 136)):
            with self.assertRaises(ValueError):
                resolve_places("至成都", [{**custom[0], key: value}])

    def test_source_roundtrip(self):
        table = json.loads(Path("data/hbh_events_raw.json").read_text(encoding="utf-8-sig"))
        source = Path("raw_data/黄賓虹年譜黄賓虹年譜1.doc")
        self.assertEqual(sha256(source.read_bytes()).hexdigest(), table["provenance"]["document_id"])
        events = table["outputs"]["events"]
        titles = mentions = 0
        for event in events:
            rows = resolve_places(event)
            if not rows:
                continue
            payload = json.dumps(rows, ensure_ascii=False).encode("utf-8")
            restored = json.loads(payload.decode("utf-8"))
            self.assertEqual(rows, restored)
            validate_titles(restored)
            mentions += len(rows)
            for row in restored:
                self.assertTrue(event.items() <= row.items())
                self.assertEqual(event["text"][row["start"]:row["end"]], row["surface"])
                self.assertIn(row["category"], (HOME, VISIT, MAIL, INDIRECT))
                self.assertTrue(18 <= row["lat"] <= 53 and 73 <= row["lng"] <= 135)
                if row["action_span"]:
                    i, j = row["action_span"]
                    self.assertEqual(event["text"][i:j], row["action"])
            if "《黄山图》" in event["text"]:
                titles += event["text"].count("《黄山图》")
                self.assertNotIn(("黄山", VISIT), [(r["place"], r["category"]) for r in rows])
        self.assertGreater(titles, 0)
        self.assertEqual(titles, sum(e["text"].count("《黄山图》") for e in events))
        arrival = next(e for e in events if e["date"] == "1948-09-16" and "离沪赴杭" in e["text"])
        self.assertIn(("杭州", VISIT), hits(arrival))
        summer = next(e for e in events if e["year"] == 1907 and "星夜逃亡上海" in e["text"])
        with self.assertRaisesRegex(ValueError, "日证据"):
            build_residences([{**summer, "place": "上海"}])
        print(f"AC-09: {len(events)} events, {mentions} mentions, {titles} title occurrences, no Huangshan visits from titles")

    def test_boundary_contract_only(self):
        # 人工边界仅作算法输入，不将模拟日写入史料或当成核定日期。
        starts = ["1865-01-27", "1880-02-29", "1907-05-17", "1937-07-12", "1948-10-03"]
        evidence = [dict(event_id=f"fixture-{i}", date=d, place=p, date_precision="day")
                    for i, (d, p) in enumerate(zip(starts, ["金华", "歙县", "上海", "北平", "杭州"], strict=True))]
        index = build_residences(evidence)
        day = date.fromisoformat(starts[0])
        years = set()
        while day <= date(1955, 3, 25):
            expected = next(r for r in reversed(evidence) if r["date"] <= day.isoformat())
            self.assertEqual(anchor_at(day, index)["event_id"], expected["event_id"])
            years.add(day.year)
            day += timedelta(days=1)
        self.assertEqual(years, set(range(1865, 1956)))
        for invalid in ("1865-01-26", "1955-03-26", "1907", "1937-07"):
            with self.assertRaises(ValueError):
                anchor_at(invalid, index)
        for change in ({"date": "1907"}, {"date": "1907-01-01", "date_precision": "year"},
                       {"end_exclusive": "1937-07-13"}, {"end_exclusive": "1937-07-11"}):
            with self.assertRaises(ValueError):
                build_residences([*evidence[:2], {**evidence[2], **change}, *evidence[3:]])


if __name__ == "__main__":
    unittest.main(verbosity=2)
