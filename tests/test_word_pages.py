"""AC-06 (1.1.1): real Word natural pages and reversible original paragraphs."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import word_pages as wp


SOURCE = Path("raw_data/黄賓虹年譜黄賓虹年譜1.doc")


def fingerprint():
    stat = SOURCE.stat()
    return stat.st_size, stat.st_mtime_ns, sha256(SOURCE.read_bytes()).hexdigest()


class WordPages(unittest.TestCase):
    def check_partition(self, rows, raw, word_end):
        word = offset = units = 0
        for row in rows:
            self.assertEqual((row["word_start"], row["raw_start"], row["utf16_start"]),
                             (word, offset, units))
            word = row["word_end"]
            end = row["raw_end"]
            self.assertGreaterEqual(end, offset)
            units += sum(1 + (ord(c) > 65535) for c in raw[offset:end])
            self.assertEqual(row["utf16_end"], units)
            offset = end
        self.assertEqual((word, offset), (word_end, len(raw)))

    def check_fragments(self, row, pages, raw):
        start, end = row["raw_start"], row["raw_end"]
        expected = []
        for page in pages:
            if page["raw_end"] <= start or page["raw_start"] >= end:
                continue
            if page["raw_end"] > page["raw_start"]:
                expected.append((page["page"], max(start, page["raw_start"]),
                                 min(end, page["raw_end"])))
        actual = [(f["page"], f["start"], f["end"]) for f in row["fragments"]]
        self.assertEqual(actual, expected)
        self.assertEqual(row["page"], expected[0][0])
        self.assertEqual("".join(raw[a:b] for _, a, b in actual), row["raw_para"])

    def test_ac06_chronicle(self):
        before = fingerprint()
        self.assertEqual(wp.SOURCE, SOURCE)
        layout = {}
        try:
            with wp.open_chronicle() as doc:
                self.assertTrue(doc.ReadOnly)
                self.assertFalse(doc.Application.Visible)
                self.assertFalse(doc.Application.Options.UpdateLinksAtOpen)
                self.assertEqual(doc.Application.AutomationSecurity, 3)
                pages = wp.repaginate(doc, layout)
                count = len(pages)
                self.assertGreater(count, 1)
                self.assertEqual(layout["document_id"], before[2])
                self.assertEqual(layout["actual_pages"], count)
                self.assertTrue(layout["layout"]["font_substitution_gdi"])
                self.assertEqual(len(layout["layout"]["sections_pt"]), doc.Sections.Count)
                print(f"AC-06: {before[0]} bytes, pages={count}, saved={layout['saved_pages']}, "
                      f"delta(637,638,600)={count-637},{count-638},{count-600}", flush=True)
                doc.Repaginate()
                story = doc.Content
                self.assertEqual(story.StoryType, 1)
                raw = story.Text
                self.assertTrue(raw)
                self.assertEqual(story.Information(4), count)  # wdNumberOfPagesInDocument
                self.check_partition(pages, raw, story.End)
                for n, page in enumerate(pages, 1):
                    point = story.GoTo(1, 1, n)
                    a, b = page["word_start"], page["word_end"]
                    self.assertEqual((page["page"], a, page["display_page"]),
                                     (n, point.Start, point.Information(1)))
                    self.assertEqual(doc.Range(a, b).Text or "",
                                     raw[page["raw_start"]:page["raw_end"]])
                    if n > 1:
                        cut = page["raw_start"]
                        self.assertEqual(doc.Range(a-1, a+1).Text, raw[cut-1:cut+1])
                print("All page boundaries stable; exporting Word paragraphs", flush=True)
                rows = wp.export_paragraphs(doc, pages)
                self.assertEqual(len(rows), doc.Paragraphs.Count)
                self.assertEqual(len({r["para_id"] for r in rows}), len(rows))
                self.check_partition(rows, raw, story.End)
                self.assertEqual("".join(r["raw_para"] for r in rows), raw)
                lines = wp.paragraph_tsv(rows).encode("utf-8").decode("utf-8").splitlines()
                self.assertEqual(len(lines), len(rows))
                print(f"Checking {len(rows)} paragraph ranges and TSV rows", flush=True)
                for p, row, line in zip(doc.Paragraphs, rows, lines, strict=True):
                    r = p.Range
                    self.assertEqual((r.Start, r.End, r.Text),
                                     (row["word_start"], row["word_end"], row["raw_para"]))
                    self.check_fragments(row, pages, raw)
                    number, escaped = line.split("\t")
                    self.assertEqual(int(number), row["page"])
                    self.assertEqual(json.loads('"' + escaped + '"'), r.Text)
                crossing = [r for r in rows if len(r["fragments"]) > 1]
                self.assertTrue(crossing)
                year = next(r for r in rows if re.match(r"^\s*公元\s*1865\s*年", r["raw_para"]))
                self.assertIn("1865", doc.Range(year["word_start"], year["word_end"]).Text)
                altered = dict(crossing[0], fragments=crossing[0]["fragments"][:-1])
                with self.assertRaises(AssertionError):
                    self.check_fragments(altered, pages, raw)
                print(f"fields={story.Fields.Count}, characters={len(raw)}, "
                      f"paragraphs={len(rows)}, crossing={len(crossing)}, "
                      f"1865 page={year['page']}, differences=0", flush=True)
        finally:
            self.assertEqual(fingerprint(), before)
        print("Source size, modification time and SHA-256 unchanged", flush=True)

    def test_ac06_empty_page_controls_and_surrogate(self):
        class Story:
            Start, End, Text = 0, 5, "𠀀\f甲\r"

        class First:
            Start, End, Text = 0, 3, "𠀀\f"

        class Empty:
            Start, End, Text = 3, 3, ""

        class Last:
            Start, End, Text = 3, 5, "甲\r"

        pages = [dict(span, page=n) for n, (span, _) in
                 enumerate(wp._spans([First, Empty, Last], Story), 1)]
        self.check_partition(pages, Story.Text, Story.End)
        self.assertEqual([p["raw_end"] for p in pages], [2, 2, 4])
        span = dict(raw_start=0, raw_end=4)
        fragments, _ = wp._intersections(span, pages, 0)
        self.check_fragments(dict(span, page=1, fragments=fragments, raw_para=Story.Text),
                             pages, Story.Text)
        text = "\\\t\n\r\f\x07\u2028"
        line = wp.paragraph_tsv([dict(page=1, raw_para=text)])
        self.assertEqual(len(line.splitlines()), 1)
        self.assertEqual(json.loads('"' + line.split("\t")[1][:-1] + '"'), text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
