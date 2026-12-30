"""AC-07：从原段重取正文，按事件键独立复判来源和命中证据。"""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.word_pages import SOURCE


def load(name):
    text = (Path("data") / name).read_text(encoding="utf-8")
    assert not re.search(r"\ufeff|\ufffd|\?{2}", text)
    return json.loads(text)


def expected(text):
    """S1.34–38，独立于生产分类器及其正则。"""
    for pattern, category, score, rule in (
        (r"(?:按|存考|附记)[:：]|拙文|赘[语言]|[王汪赵陈]谱|黄警吾|笔者[:：曾随]|又[:：][“「]",
         "编者按语", .95, "S1.34"),
        (r"[录摘引]自|(?:据|参?见|又)《|\[\d+\]|《[^》]{1,20}》[:：][“「]",
         "引用文献", .90, "S1.35"),
        (r"自题|《(?:自撰年谱|九十杂述|八十自述|八十感言)》|余[年月近曾…]|黄宾虹[书曰]",
         "HBH自撰", .90, "S1.36.self"),
    ):
        if prefix := re.match(pattern, text):
            return category, score, rule, [0, prefix.end()]
    for i in range(min(8, len(text))):
        for word in ("仆", "鄙人", "贱目", "拙笔"):
            if text.startswith(word, i, 8):
                return "HBH自撰", .90, "S1.36.modest", [i, i + len(word)]
    header = re.split("[:：]", text, maxsplit=1)[0]
    if len(header) < len(text) and re.fullmatch(r"[\u4e00-\u9fff]{2,5}[书函笺]", header):
        end = len(header) + 1
        if header[:-1] == "黄宾虹":
            return "HBH自撰", .85, "S1.37.signed", [0, end]
        if header.startswith("与") and header.endswith("书"):
            for n, char in enumerate(text[:150], 1):
                if char in "余仆鄙吾":
                    if n <= 50:
                        return "HBH自撰", .90, "S1.36.outgoing", [0, max(end, n)]
                    return "HBH自撰", .85, "S1.37.outgoing", [0, n]
        return "他人记述", .60, "S1.37.other", [0, end]
    return "他人记述", .60, "S1.38", None


def validate(event, row, para):
    key = event["event_id"]
    assert key == row["event_id"] and event["kind"] == "content"
    base = para["raw_start"]
    parts = event["evidence_spans"]
    slices = [slice(p["raw_start"] - base, p["raw_end"] - base) for p in parts]
    text = "".join(para["text"][s] for s in slices)
    assert text == event["text"] and text, key
    assert "".join(para["raw_para"][s] for s in slices) == event["raw_text"], key
    category, score, rule, match = expected(text)
    assert row["source_type"] == category == event["source_type"], key
    assert row["confidence"] == score == event["confidence"], key
    assert row["rule_id"] == rule and row["confirmed"] is False, key
    assert row["matched_span"] == match, key
    assert row["match_reason"] == ("matched" if match else "no_signal"), key
    if match:
        assert all(type(n) is int for n in row["matched_span"]), key
    # 逐码点反查原文页段，跨页或年头断开处不得合并。
    positions = []
    for p in parts:
        a, b = p["raw_start"], p["raw_end"]
        assert any(f["start"] <= a < b <= f["end"] and f["page"] == p["page"]
                   for f in para["fragments"]), key
        positions.extend((p["page"], i) for i in range(a, b))
    spans = []
    for page, pos in positions[slice(*(match or [0, len(text)]))]:
        if spans and spans[-1]["page"] == page and spans[-1]["raw_end"] == pos:
            spans[-1]["raw_end"] += 1
        else:
            spans.append(dict(event_id=key, para_id=para["para_id"], page=page,
                              raw_start=pos, raw_end=pos + 1, rule_id=rule))
    assert row["evidence_spans"] == spans, key


class Sources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        table = load("hbh_events_raw.json")
        alignment = load("text_alignment.json")
        cls.layer = load("hbh_source_layer.json")
        provenance = cls.layer["provenance"]
        assert provenance == table["provenance"] == alignment["provenance"]
        assert provenance["document_id"] == sha256(SOURCE.read_bytes()).hexdigest()
        cls.paras = {p["para_id"]: p for p in alignment["outputs"]["paragraphs"]}
        cls.events = table["outputs"]["events"]
        cls.rows = cls.layer["outputs"]["sources"]
        cls.index = {r["event_id"]: r for r in cls.rows}
        assert len(cls.events) == table["counts"]["events"] > 0

    def test_one_per_content_event(self):
        keys = {e["event_id"] for e in self.events}
        self.assertEqual(len(keys), len(self.events))
        self.assertEqual(len(self.index), len(self.rows))
        self.assertEqual(keys, self.index.keys())
        for event in self.events:
            validate(event, self.index[event["event_id"]], self.paras[event["para_id"]])
        self.assertEqual(self.layer["counts"]["sources"], len(keys))
        self.assertEqual(self.layer["counts"]["by_type"], Counter(e["source_type"] for e in self.events))
        print(f"AC-07: events={len(keys)} sources={len(self.rows)} differences=0")

    def test_reject_mutations(self):
        event = next(e for e in self.events if e["text"].startswith("傅雷书："))
        row = self.index[event["event_id"]]
        para = self.paras[event["para_id"]]
        validate(event, row, para)
        for change in (dict(source_type="HBH自撰"), dict(confidence=.85),
                       dict(rule_id="S1.37.signed"), dict(matched_span=[0, 1]),
                       dict(evidence_spans=[]), dict(confirmed=True)):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                validate(event, dict(row, **change), para)

    def test_priority_and_letter_boundaries(self):
        from scripts.build_sources import source_record

        cases = ["按：自题", "录自仆", "自题", "黄宾虹函：", "傅雷书：余访黄宾虹",
                 "普通正文", "甲" * 7 + "仆", "甲" * 8 + "仆"]
        cases.extend("与傅雷书：".ljust(n - 1, "甲") + signal
                     for n in (50, 51, 150, 151) for signal in "余仆鄙吾")
        for text in cases:
            category, score, rule, span = expected(text)
            event = dict(event_id="case", para_id="p", text=text, source_type=category,
                         confidence=score, fragments=[dict(start=0, end=len(text), page=1)])
            with self.subTest(text=text):
                row = source_record(event)
                self.assertEqual((row["source_type"], row["confidence"], row["rule_id"],
                                  row["matched_span"]), (category, score, rule, span))


if __name__ == "__main__":
    unittest.main(verbosity=2)
