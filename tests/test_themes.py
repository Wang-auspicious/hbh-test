"""AC-10：主语、动作子句、正文守恒与沉默期的独立复算。"""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.themes import bind_creations, measure_density, review_health, tag_topics


def roundtrip(value):
    return json.loads(json.dumps(value, ensure_ascii=False).encode("utf-8"))


def topics(text):
    return tag_topics(dict(event_id="sample", text=text))["topics"]


class Themes(unittest.TestCase):
    def test_topic_rules(self):
        samples = {
            "创作": "作《黄山图》", "画论笔墨": "论画谈笔墨", "通信往来": "致函",
            "展览社集": "黄宾虹参加画展", "出版编辑": "出版", "教学育人": "执教",
            "收藏鉴定": "鉴定", "金石篆刻": "治印", "革命政治": "参加革命",
            "旅行写生": "写生", "诗文唱和": "赋诗", "佛禅意境": "参禅",
            "寿辰贺画": "祝寿", "赈灾义卖": "义卖", "疾病健康": "宾虹患病",
        }
        for name, text in samples.items():
            self.assertIn(name, topics(text))
        for prefix in "致寄复奉去来接":
            self.assertIn("通信往来", topics(prefix + "函"))
        self.assertEqual(topics("民国三年，《民国史》，学校学堂学院学生，石函百函函谷。"), ["其他"])
        self.assertEqual(topics("执教，致函，作《黄山图》。"), ["创作", "通信往来", "教学育人"])

    def test_subject_and_review(self):
        for text in ("友人病逝，黄宾虹悼念。", "黄宾虹探望患病的朋友", "张三举办画展",
                     "黄宾虹闻友人病逝", "友人来信：“我生病了。”", "傅雷患病，宾虹致函。"):
            self.assertTrue(set(topics(text)).isdisjoint({"展览社集", "疾病健康"}), text)
        event = dict(event_id="case", text="母亲患病，傅雷生病，黄宾虹住院。")
        rows = tag_topics(event)["health_candidates"]
        expected = ["亲属", "他人", "本人"]
        self.assertEqual([r["subject"] for r in rows], expected)
        decisions = {("case", r["offset"]): subject for r, subject in zip(rows, expected)}
        self.assertEqual([r["subject"] for r in review_health(rows, decisions)], expected)
        with self.assertRaises(ValueError):
            review_health(rows, {})

    def test_nearest_action(self):
        text = "黄宾虹作《黄山图》、《花鸟图》；撰《画法要旨》，题《人物图》，篆刻《古印》，出版《谈艺》，书《对联》。"
        rows = bind_creations(dict(text=text))
        self.assertEqual([(r["title"], r["creation_type"], r["genre"]) for r in rows], [
            ("黄山图", "作画", "山水"), ("花鸟图", "作画", "花鸟"), ("画法要旨", "著述", "其他"),
            ("人物图", "题跋", "人物"), ("古印", "篆刻", "篆刻"), ("谈艺", "出版", "其他"),
            ("对联", "书法", "书法")])
        for suffix in "年谱 传记 日记 全集 选集 文集 词典 杂志 报 刊 丛书 汇编 地方志 县志".split():
            self.assertFalse(bind_creations(dict(text=f"出版《某{suffix}》")))
        self.assertFalse(bind_creations(dict(text="作画，见《黄山图》。张三作《水墨图》。")))
        for n in (1, 2, 40, 41):
            self.assertEqual(len(bind_creations(dict(text="作《" + "山"*n + "》"))), int(2 <= n <= 40))

    def test_silence_thresholds(self):
        for y, count, size, silent in [(1907, 3, 799, False), (1908, 3, 799, True),
                                       (1938, 4, 799, False), (1939, 3, 800, False)]:
            events = [dict(year=p, event_id=f"{p}:{i}", text="甲")
                      for p, n in zip(range(y-5, y), [6, 8, 10, 12, 14]) for i in range(n)]
            events.extend(dict(year=y, event_id=str(i), month=None if i else 2,
                               text="[P_37]" + "乙" * (1 if i else size-count+1)) for i in range(count))
            row = measure_density(events)[y-1865]
            self.assertEqual(row["baseline"], None if y == 1907 else 10)
            self.assertEqual((row["event_count"], row["char_count"], row["silent"]), (count, size, silent))
            self.assertEqual(row["unknown_month"]["char_count"], count-1)
            self.assertEqual(sum(m["event_count"] for m in row["months"]), 1)

    def check_density(self, events, years):
        self.assertEqual([r["year"] for r in years], list(range(1865, 1956)))
        counts = Counter(e["year"] for e in events)
        for row in years:
            y = row["year"]
            group = [e for e in events if e["year"] == y]
            self.assertEqual([m["month"] for m in row["months"]], list(range(1, 13)))
            for bucket in [row, *row["months"], row["unknown_month"]]:
                subset = group if bucket is row else [e for e in group if e["month"] == bucket.get("month")]
                self.assertEqual(bucket["event_ids"], [e["event_id"] for e in subset])
                self.assertEqual(bucket["event_count"], len(subset))
                # 粘连年头可能落在事件首尾之间，只有片段属于正文。
                self.assertEqual(bucket["char_count"], sum(
                    f["end"] - f["start"] for e in subset for f in e["fragments"]))
            if y > 1907:
                mean = sum(counts[y-i] for i in range(1, 6))/5
                self.assertEqual(row["baseline"], mean)
                self.assertEqual(row["silent"], len(group) < mean*0.4 and row["char_count"] < 800)

    def test_integrated_events(self):
        data = json.loads(Path("data/hbh_events_raw.json").read_text(encoding="utf-8-sig"))
        source = data["provenance"]
        self.assertEqual(sha256(Path(source["source"]).read_bytes()).hexdigest(), source["document_id"])
        events = data["outputs"]["events"]
        self.assertEqual(len({e["event_id"] for e in events}), data["counts"]["events"])
        tagged = roundtrip([tag_topics(e) for e in events])
        works = roundtrip([w for e in events for w in bind_creations(e)])
        years = roundtrip(measure_density(events))
        for event, row in zip(events, tagged, strict=True):
            self.assertEqual({k: row[k] for k in event}, event)
            self.assertTrue(row["topics"])
            if "其他" in row["topics"]:
                self.assertEqual(row["topics"], ["其他"])
        for phrase in ("与陈去病、庞檗子入校任教", "不适合反映新生活", "左目患白内障"):
            row = next(r for r in tagged if phrase in r["text"])
            self.assertEqual("疾病健康" in row["topics"], phrase == "左目患白内障")
        self.assertIn("韬庐图", {w["title"] for w in works})
        for work in works:
            for field in ("action", "clause", "title"):
                self.assertEqual(work["text"][slice(*work[field+"_span"])], work[field])
            self.assertLessEqual(work["clause_span"][0], work["action_span"][0])
            self.assertLess(work["action_span"][1], work["title_span"][0])
            self.assertLess(work["title_span"][1], work["clause_span"][1])
        self.check_density(events, years)
        years[0]["months"][0]["event_count"] += 1
        with self.assertRaises(AssertionError):
            self.check_density(events, years)
        print(f"AC-10: {len(tagged)} events, {len(works)} bindings, {len(years)} years")


if __name__ == "__main__":
    unittest.main(verbosity=2)
