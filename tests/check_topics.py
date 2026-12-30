"""AC-10：正文、来源、逐词病历与落盘主题独立对账。"""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.build_topics import classify


def read(path, encoding="utf-8-sig"):
    return json.loads((ROOT / path).read_text(encoding=encoding))


NAMES = set("创作 画论笔墨 通信往来 展览社集 出版编辑 教学育人 收藏鉴定 金石篆刻 "
            "革命政治 旅行写生 诗文唱和 佛禅意境 寿辰贺画 赈灾义卖 疾病健康".split())


class Topics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("data/hbh_events_raw.json")
        cls.layer = read("data/hbh_source_layer.json")
        cls.health = read("audit/results/health_candidates.json")
        cls.output = read("data/hbh_topics.json", "utf-8")
        cls.rows = cls.output["outputs"]["topics"]
        cls.events = {e["event_id"]: e for e in cls.data["outputs"]["events"]}
        cls.sources = {s["event_id"]: s for s in cls.layer["outputs"]["sources"]}
        cls.expected = defaultdict(list)
        for c in cls.health["outputs"]["health_candidates"]:
            if c["ruling"] in ("本", "亲"):
                cls.expected[c["event_id"]].append(
                    (c["offset"], c["trigger"], c["subject"], c["ruling"]))

    def check_keys(self, rows):
        self.assertCountEqual([r["event_id"] for r in rows], list(self.events))

    def check_row(self, row):
        eid = row["event_id"]
        event = self.events[eid]
        self.assertEqual(row["event"], event)
        self.assertEqual(row["source"], self.sources[eid])
        for field in event:
            self.assertEqual(row[field], event[field])
        topics = row["topics"]
        self.assertTrue(topics)
        self.assertEqual(len(topics), len(set(topics)))
        if "其他" in topics:
            self.assertEqual(topics, ["其他"])
        else:
            self.assertLessEqual(set(topics), NAMES)
        self.assertEqual({m["topic"] for m in row["matches"]}, set(topics) - {"其他"})
        indices = [(f["page"], i) for f in event["fragments"]
                   for i in range(f["start"], f["end"])]
        subjects, health = set(), []
        for hit in row["matches"]:
            a, b = hit["span"]
            self.assertTrue(0 <= a < b <= len(event["text"]))
            word = hit["trigger"]
            self.assertEqual(word, event["text"][a:b])
            actual = []
            for s in hit["evidence_spans"]:
                self.assertEqual((s["event_id"], s["para_id"], s["rule_id"]),
                                 (eid, event["para_id"], hit["rule_id"]))
                actual.extend((s["page"], i) for i in range(s["raw_start"], s["raw_end"]))
            self.assertEqual(actual, indices[a:b])
            name = hit["topic"]
            if hit["subject"]:
                subjects.add(hit["subject"])
            if name in ("展览社集", "疾病健康"):
                self.assertIn(hit["subject"], ("本人", "亲属"))
            if name == "疾病健康":
                health.append((a, word, hit["subject"], hit["ruling"]))
            elif name == "革命政治":
                self.assertNotEqual(word, "民国")
            elif name == "教学育人":
                self.assertRegex(word, r"执教|任教|授徒|收徒|受业|授课|讲授|讲学|教书|传授|任.*教授")
            elif name == "通信往来" and word.endswith("函"):
                self.assertRegex(word, r"^[致寄复奉去来接]函$")
                self.assertFalse(event["text"].startswith("谷", b))
        self.assertCountEqual(health, self.expected.get(eid, []))
        self.assertEqual(row["subject_id"], "黄宾虹" if subjects == {"本人"} else None)

    def test_ac10_content(self):
        provenance = self.data["provenance"]
        doc = ROOT / "raw_data/黄賓虹年譜黄賓虹年譜1.doc"
        self.assertEqual(ROOT / provenance["source"], doc)
        self.assertEqual(sha256(doc.read_bytes()).hexdigest(), provenance["document_id"])
        for table in (self.layer, self.health, self.output):
            self.assertEqual(table["provenance"], provenance)
        self.assertEqual(len(self.events), len(self.data["outputs"]["events"]))
        self.assertEqual(self.events.keys(), self.sources.keys())
        self.assertLessEqual(self.expected.keys(), self.events.keys())
        self.check_keys(self.rows)
        for row in self.rows:
            self.check_row(row)
        totals = Counter(t for row in self.rows for t in row["topics"])
        self.assertEqual(set(totals), NAMES | {"其他"})
        self.assertEqual(self.output["counts"], dict(events=len(self.events),
                         topics=len(self.rows), by_topic=totals))
        print(f"AC-10: {len(self.events)} events -> {len(self.rows)} rows; "
              f"{len(self.expected)} health events, {sum(map(len, self.expected.values()))} hits")

    def test_s166_to_s169(self):
        def topics(text):
            event = dict(text=text, event_id="sample", para_id="sample",
                         review_status="unreviewed")
            return classify(event, [])["topics"]

        for text in ("民国三年", "《民国史》", "学校", "学堂", "学院", "学生",
                     "石函", "百函", "函谷", "来函谷", "函", "张三举办画展",
                     "画展广告", "黄宾虹闻悉友人举办画展"):
            self.assertEqual(topics(text), ["其他"], text)
        for prefix in "致寄复奉去来接":
            self.assertIn("通信往来", topics(prefix + "函"))
        for action in ("执教", "授徒", "受业"):
            self.assertIn("教学育人", topics(action))
        self.assertIn("革命政治", topics("民国初年参加革命"))
        for actor in ("黄宾虹", "母亲"):
            self.assertIn("展览社集", topics(actor + "参加画展"))
        self.assertCountEqual(topics("执教，致函，作《黄山图》。"), ["教学育人", "通信往来", "创作"])
        for phrase, name, positive in (
                ("参加上海张园举行的南社第三次雅集", "展览社集", True),
                ("俞寄凡书画展览会揭幕，展出近作", "展览社集", False),
                ("苏曼殊病逝于上海瑞金医院", "疾病健康", False),
                ("洪夫人在潭渡村病逝", "疾病健康", True),
                ("悉宾翁胃病", "疾病健康", True)):
            samples = [r for r in self.rows if phrase in r["text"]]
            self.assertTrue(samples, phrase)
            for row in samples:
                self.assertEqual(name in row["topics"], positive, phrase)
        print("AC-10 S1.66-69: negative false hits=0")

    def test_reject_mutations(self):
        with self.assertRaises(AssertionError):
            self.check_keys(self.rows[:-1] + self.rows[:1])
        row = next(r for r in self.rows if "疾病健康" in r["topics"])
        with self.assertRaises(AssertionError):
            self.check_row(dict(row, topics=row["topics"] + ["其他"]))
        with self.assertRaises(AssertionError):
            self.check_row(dict(row, matches=[dict(m, subject="他人")
                           if m["topic"] == "疾病健康" else m for m in row["matches"]]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
