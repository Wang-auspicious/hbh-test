"""AC-06: compare all three files against a fresh read-only Word session."""

from bisect import bisect_right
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
FILES = tuple(Path("data") / name for name in (
    "page_boundaries.json", "paragraphs.json", "paras_with_pages.txt"))


def fingerprint():
    stat = SOURCE.stat()
    return stat.st_size, stat.st_mtime_ns, sha256(SOURCE.read_bytes()).hexdigest()


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return obj


class CheckPages(unittest.TestCase):
    def read_outputs(self, read=Path.read_bytes):
        texts = []
        for path in FILES:
            text = read(path).decode("utf-8")
            self.assertTrue(text, path)
            self.assertFalse(text.startswith("\ufeff"), path)
            self.assertNotRegex(text, r"\?\?|\ufffd", path)
            texts.append(text)
        index, rows = (json.loads(t, object_pairs_hook=unique_object) for t in texts[:2])
        self.assertTrue(texts[2].endswith("\n"))
        return index, rows, texts[2][:-1].split("\n")

    def test_missing_outputs(self):
        for missing in FILES:
            def read(path):
                if path == missing:
                    raise FileNotFoundError(path)
                return path.read_bytes()

            with self.subTest(missing=missing), self.assertRaises(FileNotFoundError):
                self.read_outputs(read)

    def check_row(self, row, expected, line):
        self.assertEqual(row, expected, expected["para_id"])
        number, escaped = line.split("\t")
        self.assertEqual(number, str(expected["page"]))
        self.assertNotRegex(escaped, r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")
        self.assertEqual(json.loads('"' + escaped + '"'), expected["raw_para"])

    def test_ac06_files(self):
        index, rows, lines = self.read_outputs()
        before = fingerprint()
        self.assertEqual(wp.SOURCE, SOURCE)
        layout = {}
        try:
            with wp.open_chronicle() as doc:
                self.assertTrue(doc.ReadOnly)
                self.assertFalse(doc.Application.Visible)
                pages = wp.repaginate(doc, layout)
                story = doc.Content
                full = story.Text
                word_end = story.End
                count = doc.Paragraphs.Count
                # The integrated iterator reads binary PAPX/CLX, independent of
                # the WordOpenXML extraction used by export_paragraphs.
                original = [p.Range for p in doc.Paragraphs]
        finally:
            self.assertEqual(fingerprint(), before)

        self.assertEqual(layout["document_id"], before[2])
        self.assertEqual(len(pages), layout["actual_pages"])
        records = index.pop("paragraphs")
        stored = index.pop("pages")
        self.assertEqual(index, layout)
        self.assertEqual(len(stored), len(pages))
        for page, measured in zip(stored, pages, strict=True):
            self.assertEqual(page, measured)
        for items in (records, rows, lines, original):
            self.assertEqual(len(items), count)

        ends = [p["raw_end"] for p in pages]
        by_page = [[] for _ in pages]
        raw = units = word = crossing = 0
        first_year = sample = None
        for r, record, row, line in zip(original, records, rows, lines, strict=True):
            self.assertEqual(r.Start, word)
            end = raw + len(r.Text)
            stop = units + len(r.Text.encode("utf-16-le")) // 2
            self.assertEqual(full[raw:end], r.Text)
            fragments = []
            for i in range(bisect_right(ends, raw), len(pages)):
                start = pages[i]["raw_start"]
                if start >= end:
                    break
                a, b = max(raw, start), min(end, ends[i])
                if a < b:
                    fragments.append(dict(page=i+1, start=a, end=b))
            expected = dict(para_id=f"para_{word}", page=fragments[0]["page"],
                            word_start=word, word_end=r.End, raw_start=raw, raw_end=end,
                            utf16_start=units, utf16_end=stop, fragments=fragments)
            self.assertEqual(record, expected)
            expected["raw_para"] = r.Text
            self.check_row(row, expected, line)
            pieces = []
            for f in row["fragments"]:
                piece = row["raw_para"][f["start"]-raw:f["end"]-raw]
                by_page[f["page"]-1].append(piece)
                pieces.append(full[f["start"]:f["end"]])
            self.assertEqual("".join(pieces), r.Text)
            if len(fragments) > 1:
                crossing += 1
                if sample is None:
                    sample = row, expected, line
            if first_year is None and re.match(r"^\s*公元\s*1865\s*年", r.Text):
                first_year = (row["page"], raw, end)
            word, raw, units = r.End, end, stop

        self.assertEqual((word, raw), (word_end, len(full)))
        for n, (parts, source) in enumerate(zip(by_page, pages.page_source, strict=True), 1):
            self.assertEqual("".join(parts), source.Text or "", f"page {n}")
        self.assertIsNotNone(first_year)
        self.assertGreater(crossing, 0)
        row, expected, line = sample
        for changed in (dict(row, page=row["page"]+1),
                        dict(row, fragments=row["fragments"][:-1]),
                        dict(row, raw_para=row["raw_para"][:-1])):
            with self.assertRaises(AssertionError):
                self.check_row(changed, expected, line)
        with self.assertRaises(AssertionError):
            self.check_row(row, expected, line + r"\t")
        n = len(pages)
        print(f"AC-06 bytes={before[0]} pages={n} saved={layout['saved_pages']} "
              f"delta(637,638,600)={n-637},{n-638},{n-600} paragraphs={count} "
              f"crossing={crossing} word={word} utf16={units} raw={raw} differences=0")
        print(f"first={stored[0]} 1865(page,start,end)={first_year} last={stored[-1]} "
              f"crossing={row['fragments']}; rejected wrong page, lost fragment/text, extra tab")


if __name__ == "__main__":
    unittest.main(verbosity=2)
