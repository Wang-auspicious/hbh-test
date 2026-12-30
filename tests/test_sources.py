"""AC-07：逐条检查五级短路、署名、字位与原段回查。"""

import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from zhconv import convert

from pipeline.sources import classify_source


EDITOR = ("编者按语", 0.95)
CITATION = ("引用文献", 0.90)
SELF = ("HBH自撰", 0.90)
LETTER = ("HBH自撰", 0.85)
OTHER = ("他人记述", 0.60)


class SourceTests(unittest.TestCase):
    def assert_source(self, record, expected):
        self.assertEqual((record["source_type"], record["confidence"]), expected)

    def check_cases(self, expected, texts):
        for text in texts:
            with self.subTest(text=text):
                self.assert_source(classify_source(text), expected)

    def test_editor_first(self):
        self.check_cases(EDITOR, [
            "按：自题", "按:录自", "存考：仆", "附记:鄙人", "拙文", "赘语", "赘言",
            "王谱", "汪谱", "赵谱", "陈谱", "黄警吾书：余曾", "笔者：", "笔者:",
            "笔者曾", "笔者随", "又：「仆", "又:“自题",
        ])

    def test_citation_before_self(self):
        self.check_cases(CITATION, [
            "录自自题", "摘自拙笔", "引自仆", "据《甲》", "见《乙》", "参见《丙》",
            "又《丁》", "[123]鄙人", "《自撰年谱》：“余年", "《甲》:「仆",
            "《" + "甲" * 20 + "》：“",
        ])
        self.check_cases(OTHER, ["《》：“", "《" + "甲" * 21 + "》：“", "《甲》：正文"])

    def test_self_signals(self):
        self.check_cases(SELF, [
            "自题", "《自撰年谱》载", "《九十杂述》", "《八十自述》", "《八十感言》",
            "余年", "余月", "余近", "余曾", "余…", "黄宾虹书：", "黄宾虹曰",
        ])
        for word in ("仆", "鄙人", "贱目", "拙笔"):
            self.check_cases(SELF, ["甲" * (8 - len(word)) + word])
            self.check_cases(OTHER, ["甲" * (9 - len(word)) + word])

    def test_signature_and_fallback(self):
        self.check_cases(LETTER, ["黄宾虹函：余近", "黄宾虹笺:敬启"])
        self.check_cases(OTHER, [
            "傅雷书：致黄宾虹先生", "傅雷函:余曾访黄宾虹", "傅雷笺：吾友黄宾虹书",
            "王黄宾虹函：余曾", "与傅雷函：吾", "与甲乙丙丁戊书：余", "与傅雷书：敬启",
            "黄宾虹作画", "他人记黄宾虹曰", "正文\n按：自题", "余杭", "吾", "鄙",
            "笔者认为", "又：正文", "普通正文",
        ])

    def test_letter_windows(self):
        for signal in "余仆鄙吾":
            for pos, expected in ((50, SELF), (51, LETTER), (150, LETTER), (151, OTHER)):
                with self.subTest(signal=signal, position=pos):
                    text = "与傅雷书：".ljust(pos - 1, "甲") + signal + "。"
                    self.assertEqual(text.index(signal) + 1, pos)
                    self.assert_source(classify_source(text), expected)

    def test_original_paragraphs(self):
        # 原段起点由 1.2.1 导出；独立核对页码、简体行首和预期来源。
        samples = {
            "para_49421": (37, "按：", EDITOR),
            "para_48881": (37, "《自撰年谱稿》：", CITATION),
            "para_319354": (218, "自题一：", SELF),
            "para_742602": (502, "傅雷书：", OTHER),
            "para_742895": (502, "与傅雷书：", LETTER),
        }
        rows = json.loads((ROOT / "data/paragraphs.json").read_text(encoding="utf-8-sig"))
        events = []
        for row in rows:
            if row["para_id"] in samples:
                page, prefix, _ = samples[row["para_id"]]
                text = convert(row["raw_para"], "zh-cn")
                self.assertEqual(row["page"], page)
                self.assertTrue(text.startswith(prefix), text[:20])
                events.append(dict(row, text=text))
        self.assertCountEqual([e["para_id"] for e in events], samples.keys())
        records = json.loads(json.dumps([classify_source(e) for e in events], ensure_ascii=False))
        for event, record in zip(events, records, strict=True):
            with self.subTest(para_id=event["para_id"]):
                self.assertEqual(event, {k: record[k] for k in event})
                self.assertNotIn("source_type", event)
                self.assert_source(record, samples[event["para_id"]][2])

    def test_reject_wrong_priority(self):
        record = classify_source("按：自题")
        self.assert_source(record, EDITOR)
        record["source_type"] = "HBH自撰"
        with self.assertRaises(AssertionError):
            self.assert_source(record, EDITOR)


if __name__ == "__main__":
    unittest.main(verbosity=2)
