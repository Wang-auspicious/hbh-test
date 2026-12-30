"""AC-06: independently verify the on-disk TSV, alignment and anchored text."""

from hashlib import sha256
import json
from pathlib import Path
import re
import unittest

from zhconv import convert


SOURCE = Path("raw_data/黄賓虹年譜黄賓虹年譜1.doc")
FILES = tuple(Path("data") / name for name in (
    "paras_with_pages.txt", "huangbinhong_simplified.txt", "page_boundaries.json",
    "paragraphs.json", "text_alignment.json", "simplified_text.json"))
ANCHOR = re.compile(r"\[P_([0-9]+)\]")


def unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return obj


class CheckText(unittest.TestCase):
    def read_files(self, read=Path.read_bytes):
        values = []
        for path in FILES:
            text = read(path).decode("utf-8")
            self.assertTrue(text, path)
            self.assertNotRegex(text, r"\ufeff|\ufffd|\?{2}", path)
            values.append(json.loads(text, object_pairs_hook=unique_keys)
                          if path.suffix == ".json" else text)
        return values

    def test_missing_files(self):
        for missing in FILES:
            def read(path):
                if path == missing:
                    raise FileNotFoundError(path)
                return path.read_bytes()

            with self.subTest(path=missing), self.assertRaises(FileNotFoundError):
                self.read_files(read)

    def check_fulltext(self, text, pages, baseline):
        removed = 0
        matches = list(ANCHOR.finditer(text))
        self.assertEqual(len(matches), len(pages))
        for match, page in zip(matches, pages, strict=True):
            self.assertEqual(match[1], str(page["page"]))
            self.assertEqual(match.start() - removed, page["raw_start"], match[0])
            removed += len(match[0])
        self.assertTrue(ANCHOR.sub("", text) == baseline, "Unanchored text differs")

    def test_ac06(self):
        tsv, full, bounds, rows, index, payload = self.read_files()
        pages = bounds["pages"]
        self.assertTrue(pages)
        self.assertEqual(len(pages), bounds["actual_pages"])
        self.assertEqual(bounds["document_id"], sha256(SOURCE.read_bytes()).hexdigest())
        anchors = []
        end = 0
        for number, page in enumerate(pages, 1):
            self.assertEqual(page["page"], number)
            self.assertEqual(page["raw_start"], end)
            self.assertGreater(page["raw_end"], end)
            anchors.append(dict(page=number, raw_start=end, simple_start=end))
            end = page["raw_end"]
        self.assertEqual(index["outputs"]["anchors"], anchors)

        lines = tsv.split("\n")
        self.assertEqual(lines.pop(), "")
        parts = []
        offset = units = word = page_idx = crossing = 0
        for line, row, record, aligned in zip(lines, rows, bounds["paragraphs"],
                                               index["outputs"]["paragraphs"], strict=True):
            number, escaped = line.split("\t")
            self.assertNotRegex(escaped, r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")
            raw = json.loads('"' + escaped + '"')
            self.assertTrue(raw)
            self.assertEqual(row, dict(record, raw_para=raw))
            self.assertEqual(row["para_id"], f"para_{word}")
            self.assertEqual(row["word_start"], word)
            self.assertGreater(row["word_end"], word)
            word = row["word_end"]
            stop = offset + len(raw)
            self.assertEqual((row["raw_start"], row["raw_end"]), (offset, stop))
            self.assertEqual(row["utf16_start"], units)
            units += len(raw.encode("utf-16-le")) // 2
            self.assertEqual(row["utf16_end"], units)

            # Intersect each TSV range with measured pages, not stored fragments.
            fragments = []
            start = offset
            while start < stop:
                page = pages[page_idx]
                limit = min(stop, page["raw_end"])
                fragments.append(dict(page=page_idx + 1, start=start, end=limit))
                if limit == page["raw_end"]:
                    page_idx += 1
                start = limit
            self.assertEqual(row["fragments"], fragments)
            self.assertEqual(row["page"], fragments[0]["page"])
            self.assertEqual(number, str(row["page"]))
            crossing += len(fragments) > 1
            simple = convert(raw, "zh-hans")
            self.assertEqual(len(simple), len(raw))
            self.assertEqual(aligned, dict(row, text=simple, simple_start=offset, simple_end=stop))
            parts.append(simple)
            offset = stop

        self.assertEqual(offset, end)
        self.assertEqual(word, pages[-1]["word_end"])
        self.assertGreater(crossing, 0)
        counts = dict(pages=len(pages), paragraphs=len(rows), characters=end)
        for result in (index, payload):
            self.assertEqual(result["counts"], counts)
            self.assertEqual(result["issues"], [])
            self.assertEqual(result["provenance"], dict(
                source=SOURCE.as_posix(), document_id=bounds["document_id"],
                layout_id=bounds["layout_id"], converter="zhconv:zh-hans", offsets="codepoints"))
        baseline = "".join(parts)
        self.check_fulltext(full, pages, baseline)
        self.assertTrue(payload["outputs"]["text"] == full, "JSON and TXT differ")

        # Move a real internal anchor without changing the unanchored text.
        match = next(m for m in ANCHOR.finditer(full) if m.start())
        a, b = match.span()
        shifted = full[:a-1] + match[0] + full[a-1] + full[b:]
        with self.assertRaises(AssertionError):
            self.check_fulltext(shifted, pages, baseline)
        with self.assertRaises(AssertionError):
            self.check_fulltext(full[:-1], pages, baseline)
        print(f"AC-06 {counts} crossing={crossing} differences=0; rejected shift and truncation")


if __name__ == "__main__":
    unittest.main(verbosity=2)
