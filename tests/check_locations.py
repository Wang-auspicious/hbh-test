"""AC-09：回读词典、逐次地点，与正文、分页原段和 DOC 身份交叉核验。"""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.build_locations import records

SCENIC = set("黄山 泰山 峨眉山 青城山 九华山 南岳 武夷山 雁荡山 漓江 嘉陵江 富春江 天台山".split())
HOME, TRIP, MAIL, INDIRECT = "居住", "实际游历", "通信去向", "画题/间接提及"
STAY = set("寓 居 迁居 移居 定居 卜居 移家 住 入住 居住 寓居".split())
MOVE = set("赴 至 到 抵 往 游 登 访 过 路经 道经 下榻 写生 任教 逃亡 前往 抵达 返 回 离".split())
ALIASES = dict(zip("北平 西湖 徽州 潭渡 金陵 栖霞山 汉口 武昌 广东 泰安 福建 沪 杭 苏 穗".split(),
                   "北京 杭州 歙县 歙县 南京 南京 武汉 武汉 广州 泰山 福州 上海 杭州 苏州 广州".split(),
                   strict=True))


def read(filename):
    return json.loads((Path("data") / filename).read_text(encoding="utf-8"))


class Locations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = read("hbh_events_raw.json")
        cls.events = {e["event_id"]: e for e in cls.source["outputs"]["events"]}
        cls.dictionary = read("places.json")
        cls.table = read("hbh_locations.json")
        cls.places = cls.dictionary["outputs"]["places"]
        cls.rows = cls.table["outputs"]["locations"]
        cls.index = {p["place_id"]: p for p in cls.places}

    def check_point(self, p):
        self.assertTrue(18 <= p["lat"] <= 53 and 73 <= p["lng"] <= 135, p["name"])

    def test_dictionary(self):
        self.assertEqual(len(self.index), len(self.places))
        self.assertEqual(self.dictionary["counts"]["places"], len(self.places))
        self.assertEqual({p["name"] for p in self.places if p["scenic_only"]}, SCENIC)
        names = {}
        for p in self.places:
            self.check_point(p)
            self.assertTrue(p["coordinate_source"] and p["place_id"])
            for name in [p["name"], *p["aliases"]]:
                self.assertNotIn(name, names)
                self.assertIn(name, p["display_names"])
                self.assertTrue(len(name) > 1 or name in "沪杭苏穗")
                names[name] = p["name"]
        for alias, target in ALIASES.items():
            self.assertEqual(names[alias], target)
        with self.assertRaises(AssertionError):
            self.check_point(dict(self.places[0], lng=136))

    def test_boundaries(self):
        def parse(text):
            event = dict(next(iter(self.events.values())), text=text,
                         fragments=[dict(start=0, end=len(text), page=1)])
            return [(r["place"], r["semantic_type"]) for r in records(event, self.places)]

        self.assertEqual(parse("居沪，赴黄山，寄北平，在上海画《黄山图》"), [
            ("上海", HOME), ("黄山", TRIP), ("北京", MAIL), ("上海", INDIRECT), ("黄山", INDIRECT)])
        self.assertEqual(parse("赴宁，居闽"), [])
        for short in "沪杭苏穗":
            self.assertEqual(parse("赴" + "甲"*5 + short), [(ALIASES[short], TRIP)])
            self.assertEqual(parse("赴" + "甲"*6 + short), [])
            self.assertEqual(parse("寄" + short), [])
        self.assertEqual(parse("赴" + "甲"*34 + "黄山"), [("黄山", TRIP)])
        self.assertEqual(parse("赴" + "甲"*35 + "黄山"), [("黄山", INDIRECT)])
        for name in SCENIC:
            self.assertEqual(parse("卜居" + name), [(name, TRIP)])
            self.assertEqual(parse("友人卜居" + name), [(name, INDIRECT)])
        for text in ("赴黄山派", "访扬州八怪", "在北京时期", "傅雷赴黄山", "来友游黄山",
                     "论画云游黄山", "北京住屋难觅", "寄存金华山寺中"):
            self.assertEqual([kind for _, kind in parse(text)], [INDIRECT])
        self.assertEqual(parse("转寄至北平"), [("北京", MAIL)])

    def check_semantics(self, row, text):
        i, j = row["span"]
        kind, action = row["semantic_type"], row["action"]
        name = self.index[row["place_id"]]["name"]
        if name in SCENIC:
            self.assertNotEqual(kind, HOME)
        if text.rfind("《", 0, i) > text.rfind("》", 0, i):
            self.assertEqual(kind, INDIRECT)
        if j-i == 1:
            self.assertIn(text[i], "沪杭苏穗")
            self.assertTrue(any(word in text[max(0, i-6-len(word)+1):i]
                                or word in text[j:j+6+len(word)-1] for word in MOVE | STAY))
        self.assertIs(row["verified"], kind != INDIRECT)
        if kind == INDIRECT:
            self.assertIsNone(action)
            self.assertIsNone(row["action_span"])
            self.assertTrue(row["reason"])
            return i, j
        a, b = row["action_span"]
        self.assertEqual(text[a:b], action)
        self.assertTrue(0 <= max(i-b, a-j) < (6 if j-i == 1 else 35))
        if kind == MAIL:
            self.assertRegex(action, "寄|函|电|信")
        else:
            self.assertEqual(row["subject"], "黄宾虹")
            self.assertTrue(row["trajectory_eligible"] and not row["posthumous_or_addendum"])
            allowed = STAY if kind == HOME else MOVE | {"展", "展览"}
            self.assertIn(action, allowed | (STAY if name in SCENIC else set()))
        return min(a, i), max(b, j)

    def test_roundtrip(self):
        doc = Path("raw_data/黄賓虹年譜黄賓虹年譜1.doc")
        provenance = self.source["provenance"]
        self.assertEqual(sha256(doc.read_bytes()).hexdigest(), provenance["document_id"])
        for table in (self.dictionary, self.table):
            self.assertEqual(table["provenance"], provenance)
        paragraphs = {p["para_id"]: p for p in read("paragraphs.json")}
        counts = Counter(r["semantic_type"] for r in self.rows)
        self.assertEqual(set(counts), {HOME, TRIP, MAIL, INDIRECT})
        self.assertEqual(self.table["counts"]["by_type"], counts)
        self.assertEqual(self.table["counts"]["locations"], len(self.rows))
        self.assertEqual(len({r["location_id"] for r in self.rows}), len(self.rows))
        seen = set()
        for row in self.rows:
            event = self.events[row["event_id"]]
            for key in ("year", "date", "precision", "source_type", "trajectory_eligible",
                        "posthumous_or_addendum"):
                self.assertEqual(row[key], event[key])
            i, j = row["span"]
            key = (row["event_id"], i, j)
            self.assertNotIn(key, seen)
            seen.add(key)
            raw = event["text"][i:j]
            self.assertEqual(raw, row["raw_name"])
            self.assertEqual(ALIASES.get(raw, raw), self.index[row["place_id"]]["name"])
            left, right = self.check_semantics(row, event["text"])
            para = paragraphs[event["para_id"]]
            recovered = ""
            for piece in row["evidence"]:
                self.assertEqual(piece["event_id"], row["event_id"])
                self.assertEqual(piece["para_id"], event["para_id"])
                self.assertEqual(piece["rule_id"], row["rule_id"])
                a, b = piece["raw_start"], piece["raw_end"]
                self.assertTrue(any(f["page"] == piece["page"] and f["start"] <= a < b <= f["end"]
                                    for f in para["fragments"]))
                recovered += para["raw_para"][a-para["raw_start"]:b-para["raw_start"]]
            self.assertEqual(recovered, event["raw_text"][left:right])
        terms = {s for p in self.places for s in [p["name"], *p["aliases"]] if len(s)>1}
        pattern = re.compile("|".join(map(re.escape, sorted(terms, key=len, reverse=True))))
        for event in self.events.values():
            for match in pattern.finditer(event["text"]):
                self.assertIn((event["event_id"], *match.span()), seen)
        scenic = next(r for r in self.rows if r["place"] in SCENIC and r["semantic_type"] == TRIP)
        with self.assertRaises(AssertionError):
            self.check_semantics(dict(scenic, semantic_type=HOME), self.events[scenic["event_id"]]["text"])
        print("AC-09", len(self.events), "events", len(seen), "locations", dict(counts))


if __name__ == "__main__":
    unittest.main(verbosity=2)
