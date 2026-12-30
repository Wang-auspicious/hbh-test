"""AC-10: recount the persisted density table from source fragments."""

from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def chars(events):
    return sum(f["end"] - f["start"] for e in events for f in e["fragments"])


class Density(unittest.TestCase):
    def check_rows(self, events, rows):
        groups = defaultdict(list)
        for event in events:
            self.assertEqual(event["kind"], "content")
            key = event["year"], event["month"]
            groups[key[0], None].append(event)
            if key[1] is not None:
                self.assertIn(key[1], range(1, 13))
                groups[key].append(event)

        years = range(1865, 1956)
        keys = {(y, m) for y in years for m in [None, *range(1, 13)]}
        index = {(r["year"], r["month"]): r for r in rows}
        self.assertEqual(len(index), len(rows))
        self.assertEqual(index.keys(), keys)
        self.assertTrue(groups.keys() <= keys)
        silent = []
        for (y, m), row in index.items():
            group = groups[y, m]
            size = chars(group)
            ids = [e["event_id"] for e in group]
            self.assertEqual(row["event_ids"], ids)
            self.assertEqual(row["event_count"], len(ids))
            self.assertEqual(row["char_count"], size)
            self.assertEqual(row["evidence_spans"], [
                dict(event_id=e["event_id"], para_id=e["para_id"], page=f["page"],
                     raw_start=f["start"], raw_end=f["end"], rule_id="S1.73")
                for e in group for f in e["fragments"]
            ])
            unknown = [e for e in group if e["month"] is None]
            self.assertEqual(row["unknown_month_count"], len(unknown))
            if m is None:
                self.assertEqual(row["unknown_month_event_ids"], [e["event_id"] for e in unknown])
                self.assertEqual(row["unknown_month_char_count"], chars(unknown))
                months = [index[y, i] for i in range(1, 13)]
                self.assertEqual(sum(r["event_count"] for r in months) + len(unknown), len(ids))
                self.assertEqual(sum(r["char_count"] for r in months) + chars(unknown), size)

            window = list(range(y-5, y)) if m is None and y > 1907 else []
            self.assertEqual(row["baseline_years"], window)
            expected = False
            if window:
                mean = Fraction(sum(len(groups[p, None]) for p in window), 5)
                self.assertEqual(row["baseline5"], float(mean))
                expected = len(ids) < mean * Fraction(2, 5) and size < 800
            else:
                self.assertIsNone(row["baseline5"])
            self.assertIs(row["silent"], expected, (y, m))
            if expected:
                silent.append(y)
        return sorted(silent)

    def test_persisted_content(self):
        raw = json.loads((ROOT / "data/hbh_events_raw.json").read_text(encoding="utf-8-sig"))
        data = json.loads((ROOT / "data/hbh_density.json").read_text(encoding="utf-8"))
        self.assertEqual(data["provenance"], raw["provenance"])
        self.assertEqual(data["issues"], raw["issues"])
        doc = ROOT / "raw_data/黄賓虹年譜黄賓虹年譜1.doc"
        self.assertEqual(data["provenance"]["source"], doc.relative_to(ROOT).as_posix())
        self.assertEqual(data["provenance"]["document_id"], sha256(doc.read_bytes()).hexdigest())
        events = raw["outputs"]["events"]
        self.assertEqual(len(events), raw["counts"]["events"])
        self.assertEqual(len({e["event_id"] for e in events}), len(events))
        rows = data["outputs"]["density"]
        silent = self.check_rows(events, rows)
        self.assertEqual(data["counts"], dict(
            years=91, months=91*12, events=len(events), chars=chars(events),
            unknown_month_count=sum(e["month"] is None for e in events),
            silent_years=len(silent)))
        print("AC-10:", data["counts"], "silent:", silent)

        annual = next(r for r in rows if r["month"] is None and r["year"] > 1907)
        annual["silent"] = not annual["silent"]
        with self.assertRaises(AssertionError):
            self.check_rows(events, rows)

    def test_strict_boundaries(self):
        from scripts.build_density import density_rows

        for year, count, size, expected in (
            (1907, 3, 799, False), (1908, 3, 799, True),
            (1908, 4, 799, False), (1908, 3, 800, False),
        ):
            with self.subTest(year=year, count=count, size=size):
                events = []
                for y, n in zip(range(year-5, year+1), [0, 8, 10, 12, 20, count]):
                    for i in range(n):
                        length = size-count+1 if y == year and i == 0 else 1
                        events.append(dict(year=y, month=2 if i == 0 else None,
                                           event_id=f"{y}:{i}", evidence_spans=[],
                                           text="[P_37]" + "字"*length))
                row = next(r for r in density_rows(events)
                           if r["year"] == year and r["month"] is None)
                self.assertEqual(row["baseline5"], 10 if year > 1907 else None)
                self.assertEqual(row["char_count"], size)
                self.assertIs(row["silent"], expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
