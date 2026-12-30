"""AC-06: compare generated in-memory UTF-8 payloads with the DOC and page index."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from zhconv import convert
from pipeline import word_pages
from pipeline.chronology import parse_date, simplify, split_events


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8-sig"))


def roundtrip(value):
    payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
    return json.loads(payload.decode("utf-8"))


def examples(*lines):
    rows = []
    pos = 0
    for line in lines:
        end = pos + len(line)
        rows.append(dict(para_id=f"p{pos}", raw_para=line, raw_start=pos, raw_end=end,
                         page=1, fragments=[dict(page=1, start=pos, end=end)]))
        pos = end
    return split_events(simplify(rows))["outputs"]


class Chronology(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load("paragraphs.json")
        cls.boundaries = load("page_boundaries.json")
        cls.index = roundtrip(simplify(cls.rows))
        cls.result = roundtrip(split_events(cls.index))
        cls.outputs = cls.result["outputs"]
        cls.events = cls.outputs["events"]
        print("AC-06", cls.index["counts"], cls.result["counts"], cls.result["issues"])

    def test_doc_and_every_page(self):
        self.assertEqual(sha256(word_pages.SOURCE.read_bytes()).hexdigest(),
                         self.boundaries["document_id"])
        baseline = self.index["outputs"]["text"].encode("utf-8").decode("utf-8")
        self.assertNotRegex(baseline, r"\ufeff|\ufffd|\?{2}")
        simple = []
        for source, row, coords, aligned in zip(
                word_pages._binary_paragraphs(), self.rows, self.boundaries["paragraphs"],
                self.index["outputs"]["paragraphs"], strict=True):
            raw = source.Range.Text
            self.assertEqual(row, dict(coords, raw_para=raw))
            simple.append(convert(raw, "zh-hans"))
            self.assertEqual(aligned["text"], simple[-1])
        plain = "".join(simple)
        self.assertEqual(re.sub(r"\[P_\d+\]", "", baseline), plain)
        chunks = re.split(r"\[P_(\d+)\]", baseline)
        self.assertEqual(chunks[0], "")
        for page, label, chunk in zip(self.boundaries["pages"], chunks[1::2],
                                      chunks[2::2], strict=True):
            self.assertEqual(int(label), page["page"])
            self.assertEqual(chunk, plain[page["raw_start"]:page["raw_end"]])
        with self.assertRaises(ValueError):
            simplify(self.rows[:1], lambda text: text[:-1])

    def validate_order(self, events):
        years = [e["year"] for e in events]
        self.assertEqual(years, sorted(years))
        self.assertEqual((years[0], years[-1]), (1865, 1955))

    def test_source_ranges_and_order(self):
        self.validate_order(self.events)
        with self.assertRaises(AssertionError):
            self.validate_order([self.events[0], self.events[-1], self.events[1]])
        raw = "".join(r["raw_para"] for r in self.rows)
        plain = "".join(r["text"] for r in self.index["outputs"]["paragraphs"])
        self.assertEqual(len({e["event_id"] for e in self.events}), len(self.events))
        self.assertTrue(any(len({f["page"] for f in e["fragments"]}) > 1 for e in self.events))
        for e in self.events:
            for story, key in ((raw, "raw_text"), (plain, "text")):
                self.assertEqual("".join(story[f["start"]:f["end"]] for f in e["fragments"]),
                                 e[key])
        first = self.outputs["headings"][0]["raw_start"]
        self.assertTrue(all(e["raw_start"] > first for e in self.events))
        self.assertEqual({r["para_id"] for r in self.rows
                          if r["raw_start"] < first and r["raw_para"].strip()},
                         {r["para_id"] for r in self.outputs["excluded"]
                          if r["reason"] == "front_matter"})
        for h in self.outputs["headings"]:
            self.assertLessEqual(len(h["text"]), 60)
            self.assertRegex(h["text"], r"^公元\s*\d{4}\s*年")
            self.assertNotRegex(h["text"], "[：:]")

    def find(self, phrase):
        matches = [e for e in self.events if phrase in e["text"]]
        self.assertEqual(len(matches), 1, phrase)
        return matches[0]

    def test_real_headers(self):
        event = self.find("存考：陈去病离歙不数月")
        row = next(r for r in self.rows if r["para_id"] == event["para_id"])
        self.assertTrue(row["raw_para"].startswith("公元1907年"))
        self.assertEqual(event["raw_start"], row["raw_start"] + row["raw_para"].index("存考："))
        self.assertEqual(event["year"], 1907)
        self.assertEqual(self.find("奉手书，承赐画幅")["year"], 1927)
        self.assertEqual(self.find("公元1911年离粤返苏")["year"], 1912)
        self.assertIn("上海大光明剧院", self.find("去年曾在上海大光明剧院")["text"])

    def test_heading_limits(self):
        data = examples("序言", "世系表", "公元1912年", "公元1911年追述",
                        "公元1913年" + "甲"*54, "公元1914年：引文",
                        "引述公元1915年", "公元1916年" + "乙"*53, "正文")
        self.assertEqual([h["year"] for h in data["headings"]], [1912, 1916])
        self.assertEqual([e["year"] for e in data["events"]], [1912]*4 + [1916])

    def test_dates(self):
        for token, expected in (("闰二月廿日", "1912-02-20"), ("十二月卅一日", "1912-12-31"),
                                ("三月初一", "1912-03-01"), ("12月31日", "1912-12-31"),
                                ("一月三十一日", "1912-01-31"), ("十月", "1912-10")):
            parsed = parse_date(token + "，记事", 1912)
            self.assertEqual((parsed["date"], parsed["date_raw"]), (expected, token))
            self.assertEqual(parsed["leap_month"], token.startswith("闰"))
        for n, digit in enumerate("一二三四五六七八九", 21):
            self.assertEqual(parse_date(f"五月二十{digit}日", 1912)["day"], n)
        for token in ("春", "夏", "秋", "冬", "是年", "六七月间"):
            parsed = parse_date(token + "，书中称九月十五日", 1912)
            self.assertEqual((parsed["date_raw"], parsed["date"], parsed["month"], parsed["day"]),
                             (token, "1912", None, None))
        self.assertEqual(self.find("乙丑闰四月")["date"], "1925-04")
        self.assertEqual(self.find("己巳九月廿日返申")["date"], "1929-09-20")
        letter = self.find("十二月卅一日，朴字行")
        self.assertEqual(parse_date(letter["text"].split("计划。")[-1], letter["year"])["day"], 31)

    def test_death_and_appendix(self):
        death = self.find("3月25日，凌晨三时")
        self.assertTrue(death["trajectory_eligible"])
        letter = self.find("《傅雷家书》3月27日：")
        self.assertEqual(letter["date"], "1955-03-27")
        self.assertEqual(self.find("3月27日上午九时，杭州各界")["date"], "1955-03-27")
        for event in self.events[self.events.index(letter):]:
            self.assertTrue(event["posthumous_or_addendum"])
            self.assertFalse(event["trajectory_eligible"])
        ship = self.find("下午登永年轮")
        self.assertEqual(ship["date"], "1955-09-15")
        self.assertTrue(ship["posthumous_or_addendum"])
        uncertain, march, later, note = examples(
            "公元1955年", "是年", "3月", "3月26日", "9月15日补记1948年登永年轮")["events"]
        for event in (uncertain, march):
            self.assertTrue(event["death_boundary_unresolved"])
            self.assertFalse(event["trajectory_eligible"])
        self.assertTrue(later["posthumous_or_addendum"])
        self.assertEqual(note["date"], "1955-09-15")
        self.assertTrue(note["posthumous_or_addendum"])
        self.assertFalse(note["trajectory_eligible"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
