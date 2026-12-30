"""AC-08: python tests/test_people.py"""

from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.people import build_aliases, extract_mentions, extract_interactions, profile_people
from pipeline.word_pages import SOURCE


SCHOLARS = {"王伯敏", "黄警吾", "汪世清", "王中秀", "卞孝萱", "石谷风"}
TYPES = "作画赠予 合作 通信 题跋鉴赏 见面会谈 师生 同游 引荐 来访 收藏交易 其他".split()


def event(text, year=1940, key="e"):
    return dict(event_id=key, year=year, para_id="p"+key, text=text, raw_start=20, page=2)


def read(name):
    return json.loads((Path("data") / name).read_text(encoding="utf-8-sig"))


def original(paragraph, spans):
    return "".join(paragraph["raw_para"][s["raw_start"]-paragraph["raw_start"]:
                                         s["raw_end"]-paragraph["raw_start"]] for s in spans)


def validate(rows, events):
    keys = set()
    for row in rows:
        e = events[row["event_id"]]
        assert row["standard_name"] not in SCHOLARS and not row["is_scholar_source"]
        assert row["birth_year"] is None or e["year"] >= row["birth_year"]-2
        a, b = row["start"], row["end"]
        window = e["text"][max(0, a-50):b+50]
        assert not (re.search("倣|仿|临|摹|师法|笔意|宗法", window)
                    and not re.search("[致寄赠访晤偕同会]", window))
        assert e["text"][a:b] == row["alias"]
        start, end = row["action_start"], row["action_end"]
        assert start < end and row["action_id"] == f"{e['para_id']}:{start}:{end}"
        assert row["type"] in TYPES
        key = row["event_id"], row["person_id"], row["action_id"]
        assert key not in keys
        keys.add(key)


def circle(*roles):
    return dict(roles=[dict(role=r, event_id=str(i), page=1, para_id="p", reviewer="test",
                            basis="fixture") for i, r in enumerate(roles)])


class People(unittest.TestCase):
    def test_registry(self):
        text = ("为周肇祥（1870—1954）于右任（1879–1964）"
                "吕甲（1750至1859）吕乙（1950到1951）吕丙（1749-1800）"
                "吕丁（1951～2000）吕戊（1800~1910）吕己（1800—1800）")
        aliases = build_aliases([event(text)], [{"standard_name": "陈三立", "aliases": ["伯严"]}])
        self.assertTrue({"周肇祥", "于右任", "吕甲", "吕乙"} <= aliases.keys())
        self.assertFalse({"为周肇祥", "吕丙", "吕丁", "吕戊", "吕己"} & aliases.keys())
        for token, name in (("陈散原", "陈三立"), ("伯严", "陈三立"), ("曾农髯", "曾熙"),
                            ("宣古愚", "宣哲"), ("朱砚因", "朱砚英")):
            self.assertEqual(aliases[token]["standard_name"], name)
        with self.assertRaises(ValueError):
            build_aliases([], {"曾熙": ["同名"], "傅雷": ["同名"]})

    def test_ranges(self):
        e = event("某甲乙丙甲乙丙无名路人")
        e.update(raw_text="某甲乙丙甲乙丙無名路人",
                 fragments=[dict(start=20, end=23, page=2), dict(start=30, end=38, page=3)])
        rows = extract_mentions([e, e, dict(e, kind="index", event_id="index")],
                                {"某甲": "短", "甲乙": "短", "甲乙丙": "长"})
        self.assertEqual([(m["standard_name"], m["raw_start"], m["raw_end"]) for m in rows],
                         [("长", 21, 31), ("长", 31, 34)])
        self.assertEqual([s["page"] for s in rows[0]["evidence_spans"]], [2, 3])

    def test_filters(self):
        aliases = build_aliases([], [dict(standard_name="测试甲", birth_year=1943)])
        self.assertFalse(extract_interactions([event("访测试甲")], aliases))
        self.assertEqual(len(extract_interactions([event("访测试甲", 1941)], aliases)), 1)
        for name in SCHOLARS | {"甲子", "癸亥", "先生", "石涛", "黄公望", "黄宾虹"}:
            self.assertFalse(extract_interactions([event("赠画"+name)], {name: name}))
        for style in ("倣", "仿", "临", "摹", "师法", "笔意", "宗法"):
            self.assertFalse(extract_interactions([event(style+"傅雷题跋")], aliases))
        self.assertTrue(extract_interactions([event("仿古后访傅雷")], aliases))
        for n in (49, 50):
            rows = extract_interactions([event("仿"+"文"*n+"傅雷题跋")], aliases)
            self.assertEqual(bool(rows), n == 50)
        for n in (98, 99):
            rows = extract_interactions([event("傅雷"+"文"*n+"来访")], aliases)
            self.assertEqual(bool(rows), n == 98)

    def test_actions(self):
        aliases = build_aliases([])
        verbs = "画赠 合作 来函 题跋 会晤 拜师 同游 引荐 来访 购藏 合影".split()
        rows = extract_interactions([event("。".join("傅雷"+v for v in verbs))], aliases)
        self.assertEqual([r["type"] for r in rows], TYPES)
        e = event("曾熙（曾农髯）与傅雷同游，致曾农髯书又寄曾熙一函。")
        rows = extract_interactions([e, e], aliases)
        self.assertEqual([r["type"] for r in rows], ["同游", "同游", "通信", "通信"])
        self.assertEqual(len(rows[0]["mentions"]), 2)
        self.assertEqual(rows[0]["action_id"], rows[1]["action_id"])
        validate(rows, {"e": e})
        for bad in (dict(rows[0], standard_name="王伯敏"), dict(rows[0], action_end=0)):
            with self.assertRaises(AssertionError):
                validate([bad], {"e": e})
        with self.assertRaises(AssertionError):
            validate(rows + rows[:1], {"e": e})
        with self.assertRaises(AssertionError):
            validate([rows[0]], {"e": event("曾熙笔意")})

    def test_counts(self):
        aliases = build_aliases([])
        es = [event("傅雷"*10+"王伯敏"*4, 1930, "a"), event("致傅雷书。寄傅雷函。"),
              event("王伯敏", 1970, "b")]
        ms = extract_mentions(es, aliases)
        actions = extract_interactions(es, aliases)
        circles = {"傅雷": circle("金石考古", "书画同道", "金石考古", "书画同道", "社团")}
        with self.assertRaises(ValueError):
            profile_people(ms, actions, {})
        p, s = profile_people(ms+ms, actions+actions, circles)
        self.assertEqual(p["mentionByYear"], {1930: 10, 1940: 2})
        self.assertEqual((p["firstInteraction"], p["lastInteraction"], p["peakYear"]), (1940,)*3)
        self.assertEqual((p["byYear"], p["typeCounts"], p["total"]), ({1940: 2}, {"通信": 2}, 2))
        self.assertEqual((p["primary_circle"], p["cross_circle"]), ("书画同道", True))
        self.assertFalse(s["long_companion"])
        self.assertEqual((s["total_mentions"], s["total"], s["byYear"], s["typeCounts"]), (5, 0, {}, {}))
        self.assertIsNone(s["peakYear"])
        es = [event("傅雷来函。", 1910, "first"), event("傅雷"*3, 1930), event("傅雷来函。", 1950, "last")]
        p, = profile_people(extract_mentions(es, aliases), extract_interactions(es, aliases), circles)
        self.assertTrue(p["long_companion"])
        self.assertEqual((p["peakYear"], p["peakYears"]), (1910, [1910, 1950]))

    def test_original(self):
        table, layer = read("hbh_events_raw.json"), read("hbh_source_layer.json")
        self.assertEqual(table["provenance"], layer["provenance"])
        self.assertEqual(sha256(SOURCE.read_bytes()).hexdigest(), table["provenance"]["document_id"])
        es = table["outputs"]["events"]
        events = {e["event_id"]: e for e in es}
        sources = {s["event_id"]: s for s in layer["outputs"]["sources"]}
        self.assertEqual(len(events), len(es))
        self.assertEqual(events.keys(), sources.keys())
        paragraphs = {p["para_id"]: p for p in read("paragraphs.json")}
        aliases = build_aliases(es)
        output = dict(mentions=extract_mentions(es, aliases), interactions=extract_interactions(es, aliases))
        # Round-trip without publishing the downstream tables.
        stream = BytesIO(json.dumps(output, ensure_ascii=False).encode("utf-8"))
        loaded = json.load(stream)
        self.assertEqual(output, loaded)
        ms, rows = loaded["mentions"], loaded["interactions"]
        self.assertTrue(any(len(m["evidence_spans"]) > 1 for m in ms))
        self.assertEqual({m["standard_name"] for m in ms if m["is_scholar_source"]}, SCHOLARS)
        self.assertEqual(len(ms), len({(m["event_id"], m["person_id"], m["raw_start"], m["raw_end"])
                                       for m in ms}))
        for m in ms:
            s = sources[m["event_id"]]
            self.assertEqual((m["source_type"], m["confidence"]), (s["source_type"], s["confidence"]))
            self.assertEqual(original(paragraphs[m["para_id"]], m["evidence_spans"]), m["raw_text"])
            self.assertEqual(aliases[m["alias"]]["standard_name"], m["standard_name"])
        validate(rows, events)
        for r in rows:
            self.assertEqual(original(paragraphs[r["para_id"]], r["action_spans"]), r["action_text"])
        counts = Counter(r["type"] for r in rows)
        pure_style = set()
        for m in ms:
            text = events[m["event_id"]]["text"]
            context = text[max(0, m["start"]-50):m["end"]+50]
            if (re.search("倣|仿|临|摹|师法|笔意|宗法", context)
                    and not re.search("[致寄赠访晤偕同会]", context)):
                pure_style.add((m["event_id"], m["raw_start"]))
        self.assertTrue(pure_style)
        leaked = pure_style.intersection((r["event_id"], a) for r in rows for a, _ in r["mentions"])
        self.assertFalse(leaked)
        self.assertEqual(set(counts), set(TYPES))
        self.assertLessEqual(counts["其他"], .15 * len(rows))
        self.assertTrue(any(r["type"] == "通信" and r["standard_name"] == "傅雷"
                            and events[r["event_id"]]["text"].startswith("与傅雷书：") for r in rows))
        print(f"AC-08 events={len(es)} aliases={len(aliases)} mentions={len(ms)} "
              f"actions/person={len(rows)} other={counts['其他']} "
              f"scholars={sum(r['is_scholar_source'] for r in rows)} "
              f"style_leaks={len(leaked)}/{len(pure_style)}")


if __name__ == "__main__":
    unittest.main()
