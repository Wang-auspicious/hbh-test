"""AC-06: reverse event keys against source paragraphs, without importing the builder."""

from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.chronology import parse_date
from pipeline.sources import classify_source
from pipeline.word_pages import SOURCE


def load(name):
    text = (Path("data") / name).read_bytes().decode("utf-8")
    assert not re.search(r"\ufeff|\ufffd|\?{2}", text)
    return json.loads(text)


def check_position(key, event, rows):
    pid, left, right = key.split(":")
    line, row = rows[pid]
    assert event["para_id"] == pid and event["event_id"] == key
    assert event["line_start"] == event["line_end"] == line
    base = row["raw_start"]
    start, end = base + int(left), base + int(right)
    assert base <= start < end <= row["raw_end"]
    assert event["raw_span"] == [start, end] == [event["raw_start"], event["raw_end"]]
    raw, simple = [], []
    cursor = start
    for span, f in zip(event["evidence_spans"], event["fragments"], strict=True):
        a, b = span["raw_start"], span["raw_end"]
        assert span["para_id"] == pid and span["event_id"] == key and span["rule_id"]
        assert cursor <= a < b <= end
        assert f == dict(start=a, end=b, page=span["page"])
        assert any(p["start"] <= a < b <= p["end"] and p["page"] == span["page"]
                   for p in row["fragments"])
        raw.append(row["raw_para"][a-base:b-base])
        simple.append(row["text"][a-base:b-base])
        cursor = b
    assert cursor == end and event["fragments"][0]["start"] == start
    assert event["page_start"] == event["page"] == event["fragments"][0]["page"]
    assert event["page_end"] == event["fragments"][-1]["page"]
    assert event["raw_text"] == "".join(raw)
    assert event["text"] == "".join(simple)


class Events(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = load("hbh_events_raw.json")
        cls.data = cls.table["outputs"]
        cls.events = cls.data["events"]
        cls.by_key = {e["event_id"]: e for e in cls.events}
        alignment = load("text_alignment.json")
        bounds = load("page_boundaries.json")
        assert cls.table["provenance"] == alignment["provenance"]
        assert sha256(SOURCE.read_bytes()).hexdigest() == bounds["document_id"] == alignment["provenance"]["document_id"]
        assert bounds["layout_id"] == alignment["provenance"]["layout_id"]
        cls.rows = {}
        for n, (row, raw, coords) in enumerate(zip(alignment["outputs"]["paragraphs"],
                load("paragraphs.json"), bounds["paragraphs"], strict=True), 1):
            assert raw == dict(coords, raw_para=row["raw_para"])
            cls.rows[row["para_id"]] = n, row

    def test_keys_and_coverage(self):
        self.assertEqual(len(self.by_key), len(self.events))
        taken = defaultdict(list)
        headings = self.data["headings"]
        first = headings[0]["raw_start"]
        for h in headings:
            row = self.rows[h["para_id"]][1]
            title = h["text"]
            self.assertTrue(row["text"].lstrip().startswith(title))
            self.assertEqual(h["raw_end"] - h["raw_start"], len(title))
            self.assertLessEqual(len(title), 60)
            self.assertNotRegex(title, "[：:“”「」]")
            self.assertEqual(int(re.match(r"^公元\s*(\d{4})\s*年", title)[1]), h["year"])
            taken[h["para_id"]].append((h["raw_start"], h["raw_end"]))
        for x in self.data["excluded"]:
            row = self.rows[x["para_id"]][1]
            a, b = x["raw_start"], x["raw_end"]
            if x["reason"] == "front_matter":
                self.assertLessEqual(b, first)
            else:
                self.assertEqual(x["reason"], "running_header")
                self.assertRegex(row["text"][a-row["raw_start"]:b-row["raw_start"]], r"^公元\d{4}年.*岁$")
            taken[x["para_id"]].append((a, b))
        for key, e in self.by_key.items():
            check_position(key, e, self.rows)
            self.assertGreaterEqual(e["raw_start"], first)
            self.assertEqual(e["kind"], "content")
            taken[e["para_id"]].extend((f["start"], f["end"]) for f in e["fragments"])
        for pid, (_, row) in self.rows.items():
            cursor = base = row["raw_start"]
            for a, b in sorted(taken[pid]):
                assert cursor <= a < b <= row["raw_end"]
                assert not row["text"][cursor-base:a-base].strip()
                cursor = b
            assert not row["text"][cursor-base:].strip(), pid

    def test_corrupt_page(self):
        event = self.events[0]
        with self.assertRaises(AssertionError):
            check_position(event["event_id"], dict(event, page_start=0), self.rows)

    def test_chronology(self):
        headings = self.data["headings"]
        years = [h["year"] for h in headings]
        self.assertEqual(years, sorted(years))
        self.assertEqual(set(range(1865, 1956)) - set(years), {1903})
        gap, = self.table["issues"]
        self.assertEqual((gap["reason"], gap["after"], gap["before"], gap["year"]),
                         ("missing_heading", 1902, 1904, 1903))
        for s in gap["evidence_spans"]:
            e = self.by_key[s["event_id"]]
            row = self.rows[s["para_id"]][1]
            self.assertEqual((e["para_id"], e["year"], s["page"]), (row["para_id"], 1903, 70))
            a = s["raw_start"] - row["raw_start"]
            self.assertEqual(row["raw_para"][a:s["raw_end"]-row["raw_start"]], "癸卯")
        block = [e for e in self.events if e["year"] == 1903]
        self.assertTrue(block[0]["text"].startswith("仲春，辑成藏印二集"))
        self.assertIn("光绪癸卯仲春", block[1]["text"])
        self.assertIn("癸卯三月", block[-2]["text"])
        self.assertTrue(block[-1]["text"].startswith("按：此图"))
        self.assertEqual(gap["event_ids"], [e["event_id"] for e in block])
        self.assertEqual([s["event_id"] for s in gap["evidence_spans"]],
                         [e["event_id"] for e in block if "癸卯" in e["text"]])
        grouped = defaultdict(list)
        pos = -1
        previous = -1
        for e in self.events:
            self.assertGreater(e["raw_start"], previous)
            previous = e["raw_start"]
            while pos+1 < len(headings) and headings[pos+1]["raw_end"] <= previous:
                pos += 1
            if e["year"] == 1903:
                self.assertEqual(years[pos], 1902)
                self.assertEqual(e["year_basis"], "inferred_cycle")
                self.assertFalse(e["trajectory_eligible"])
            else:
                self.assertEqual(e["year"], years[pos])
            grouped[e["year"]].append(e["event_id"])
        self.assertEqual(list(grouped), list(range(1865, 1956)))
        self.assertEqual(self.data["years"], [dict(year=y, event_ids=v) for y,v in grouped.items()])
        jumps = sum(a["year"] > b["year"] for a,b in zip(self.events, self.events[1:]))
        self.assertEqual(jumps, 0)
        self.assertEqual(self.table["counts"]["year_regressions"], jumps)
        print("AC-06", len(self.events), "events", len(grouped), "years", jumps,
              "regressions; missing heading", gap["year"], "inferred", len(block))

    def test_dates_sources_and_addenda(self):
        appendix = False
        for e in self.events:
            date = parse_date(e["text"], e["year"])
            for k, v in {**date, **classify_source(e["text"])}.items():
                self.assertEqual(e[k], v)
            self.assertEqual(e["precision"], date["date_precision"])
            self.assertTrue(e["review_status"])
            self.assertTrue(e["calendar"] or e["calendar_reason"])
            appendix |= e["date"] > "1955-03-25"
            self.assertIs(e["posthumous_or_addendum"], appendix)
            unresolved = not appendix and e["date"] in ("1955", "1955-03")
            self.assertIs(e["death_boundary_unresolved"], unresolved)
            self.assertIs(e["trajectory_eligible"], not (appendix or unresolved or e["year"] == 1903))
        for phrase, expected in (("公元1911年离粤返苏", "1912"),
                                 ("乙丑闰四月", "1925-04"),
                                 ("己巳九月廿日返申", "1929-09-20"),
                                 ("3月25日，凌晨三时", "1955-03-25"),
                                 ("《傅雷家书》3月27日：", "1955-03-27"),
                                 ("下午登永年轮", "1955-09-15")):
            match, = [e for e in self.events if phrase in e["text"]]
            self.assertEqual(match["date"], expected)
        glued, = [e for e in self.events if e["text"].startswith("存考：陈去病离歙不数月")]
        row = self.rows[glued["para_id"]][1]
        self.assertTrue(row["raw_para"].startswith("公元1907年"))
        self.assertEqual(glued["raw_start"], row["raw_start"] + row["raw_para"].index("存考："))
        self.assertEqual((glued["year"], glued["source_type"]), (1907, "编者按语"))


if __name__ == "__main__":
    unittest.main()
