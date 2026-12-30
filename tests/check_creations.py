"""AC-10：从落盘表反查事件；抽取器仅用于独立构造的边界输入。"""

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

VERBS = {
    "作画": "作 作画 创作 画 画成 绘 绘制 绘成 写 临摹",
    "著述": "撰 著 编 撰写 写作 著述 编著 撰著 编写 作",
    "题跋": "题 跋 题跋 自题 题写 题词 题诗",
    "出版": "刊印 刊行 编印 付梓 出版 发表",
    "书法": "书 书写 挥毫 书法 篆书 隶书 行书 楷书 草书",
    "篆刻": "刻 篆刻 刻印 治印",
}
GENRES = set("山水 花鸟 人物 书法 篆刻 其他".split())
REFERENCES = "年谱 传记 日记 全集 选集 文集 词典 杂志 报 刊 丛书 汇编 地方志 县志".split()


def load(name):
    return json.loads((ROOT / "data" / f"{name}.json").read_text(encoding="utf-8"))


def index(rows, key):
    result = {r[key]: r for r in rows}
    assert result and len(result) == len(rows) and all(result), key
    return result


def check_binding(row, event, names):
    text = event["text"]
    i, j = row["clause_span"]
    a, b = row["action_span"]
    l, r = row["title_span"]
    assert 0 <= i <= a < b < l < r < j <= len(text)
    assert 2 <= r-l <= 40 and text[l:r] == row["title"]
    assert not any(word in row["title"] for word in REFERENCES), row["title"]
    assert text[i:j] == row["clause"]
    delimiters = "，,；;。！？!?\n：:"
    assert (not i or text[i-1] in delimiters) and (j == len(text) or text[j] in delimiters)
    assert not set(re.sub("《[^》]*》", "", text[i:j])).intersection(delimiters)
    assert text[a:b] == row["trigger"] and row["trigger"] in VERBS[row["action"]].split()
    if text[l-1] == "《":
        assert text[r] == "》"
    else:
        assert row["action"] == "篆刻" and text[a-1:l] == "自刻“"
        assert re.match("[”“](白文印|朱文印|闲章|印章)", text[r:j])
    # 从题名前回溯只允许并列书名和量词，不能跳过另一个动作。
    gap = re.sub(r"《[^《》]{2,40}》", "", text[b:l-1])
    assert re.fullmatch(r"[\s及与和并了一幅篇册卷有成、]*", gap)
    lead = text[i:a].strip(" “「")
    if "》" in lead:
        assert not lead.rsplit("》", 1)[1].strip(" 、并且又及和与再")
        lead = lead.split("《", 1)[0]
    explicit = lead.startswith(names + ("谱主", "黄先生", "宾老"))
    if not explicit:
        assert event["source_type"] not in {"引用文献", "编者按语"}
        assert not event.get("subject") or event["subject"] in names
        assert not lead or lead.startswith(("为", "应", "在", "以", "与", "自", "并", "重",
                                            "余", "因", "又", "曾", "吾", "我")), lead
    assert not re.search(r"委托|请人|所$|未曾|来信|转述|题|跋", lead)
    assert not re.match(r"(卷)?题(诗|耑|跋)", text[r+1:j])
    if not explicit:
        assert not re.search(r"(?:惦念情殷|举办[^，。]*|主持[^，。]*)，$", text[:i])


def validate(rows, works, events, names, creator, locations, places, assets):
    index(rows, "creation_id")
    catalog = index(works, "artwork_id")
    keys, occurrences = set(), set()
    links = defaultdict(set)
    evidence = defaultdict(list)
    geography = defaultdict(set)
    for row in rows:
        eid, aid = row["event_id"], row["artwork_id"]
        assert eid in events and aid in catalog
        event, work = events[eid], catalog[aid]
        assert event["kind"] == "content" and event["source_type"] == row["source_type"]
        assert row["creator_id"] == creator == work["creator_id"]
        assert row["year"] == event["year"] == work["year"]
        assert row["genre"] == work["genre"]
        title = row["title"]
        if row["action"] == "题跋":
            assert work["title"] == f"黄宾虹题跋《{title}》", "题跋误署为原作"
        else:
            assert work["title"] == title
        assert aid == f"artwork:{creator}:{event['year']}:{work['title']}", "目录键错署"
        occurrence = eid, tuple(row["title_span"])
        assert occurrence not in occurrences
        occurrences.add(occurrence)
        check_binding(row, event, names)
        links[aid].add(eid)
        l, r = row["title_span"]
        for loc in locations[eid]:
            x, y = loc["span"]
            if l <= x < y <= r:
                assert event["text"][x:y] == loc["raw_name"]
                geography[aid].add(loc["place_id"])
        # 展开跨页片段，按事件内字符位置逐点复核。
        original = [(f["page"], k) for f in event["fragments"]
                    for k in range(f["start"], f["end"])]
        actual = []
        for span in row["evidence"]:
            assert span["event_id"] == eid and span["para_id"] == event["para_id"]
            assert span["rule_id"] == "S1.72" and span["raw_start"] < span["raw_end"]
            actual.extend((span["page"], k) for k in range(span["raw_start"], span["raw_end"]))
        assert actual and actual == original[slice(*row["clause_span"])]
        evidence[aid].extend(row["evidence"])
    assert links.keys() == catalog.keys()
    for aid, work in catalog.items():
        identity = creator, work["year"], work["title"]
        assert identity not in keys
        keys.add(identity)
        assert work["event_ids"] == sorted(links[aid])
        assert work["place_ids"] == sorted(geography[aid]) and geography[aid] <= places
        assert work["provenance"] == evidence[aid] and type(work["featured"]) is bool
        images = work["asset_ids"]
        assert isinstance(images, list) and len(images) == len(set(images))
        assert all(image in assets and assets[image] == aid for image in images)
    assert set(VERBS) == {r["action"] for r in rows}
    assert GENRES == {r["genre"] for r in rows}


class CreationChecks(unittest.TestCase):
    def test_roundtrip(self):
        raw = load("hbh_events_raw")
        events = index(raw["outputs"]["events"], "event_id")
        aliases = load("alias_map")["outputs"]["aliases"]
        owner = index(aliases, "alias")["黄宾虹"]["person_id"]
        names = tuple(a["alias"] for a in aliases if a["person_id"] == owner)
        places = set(index(load("places")["outputs"]["places"], "place_id"))
        locations = defaultdict(list)
        for loc in load("hbh_locations")["outputs"]["locations"]:
            locations[loc["event_id"]].append(loc)
        c, w = load("hbh_creations"), load("artworks")
        rows, works = c["outputs"]["creations"], w["outputs"]["artworks"]
        for table, key, items in ((c, "creations", rows), (w, "artworks", works)):
            assert table["provenance"] == raw["provenance"]
            assert table["counts"][key] == len(items)
            assert table["counts"]["by_genre"] == Counter(x["genre"] for x in items)
        assert c["counts"]["by_action"] == Counter(x["action"] for x in rows)
        args = events, names, owner, locations, places
        validate(rows, works, *args, {})
        catalog = index(works, "artwork_id")
        for eid, title, proof in (
            ("para_470509:0:114", "王石谷画〈南巡图〉粉本", "漂零粉本王翚笔"),
            ("para_677305:0:408", "碧峰禅师山水图", "此碧峰禅师所画山水"),
            ("para_812853:0:63", "杭堇浦画珠江景物册", "此杭堇浦游羊城所作画"),
        ):
            event = events[eid]
            self.assertIn(proof, event["text"])
            if event["para_id"] == "para_470509":
                self.assertEqual(event["page"], 318)
                self.assertIn("黄山黄宾虹题", event["text"])
            inscription, = [r for r in rows if r["event_id"] == eid]
            self.assertEqual((inscription["action"], inscription["title"]), ("题跋", title))
            aid = inscription["artwork_id"]
            self.assertFalse(any(w["title"] == title for w in works))
            # 同步篡改两表的关联键，排除仅因断链而拒绝的假阳性。
            bad_id = f"artwork:{owner}:{event['year']}:{title}"
            altered = [dict(r, artwork_id=bad_id) if r["artwork_id"] == aid else r for r in rows]
            for wrong_title, reason in ((title, "题跋误署为原作"), (catalog[aid]["title"], "目录键错署")):
                wrong = [dict(w, artwork_id=bad_id, title=wrong_title)
                         if w["artwork_id"] == aid else w for w in works]
                with self.assertRaisesRegex(AssertionError, reason):
                    validate(altered, wrong, *args, {})

        painting, = [r for r in rows if r["event_id"] == "para_231339:0:388"
                     and r["title"] == "后山诗意图册"]
        self.assertIn("黄宾虹绘《后山诗意图册》凡十六开", painting["clause"])
        self.assertEqual(painting["action"], "作画")
        self.assertEqual(catalog[painting["artwork_id"]]["title"], "后山诗意图册")
        first, work = rows[0], works[0]
        for patch in (dict(event_id="missing"), dict(artwork_id="missing"),
                      dict(creator_id="他人"), dict(evidence=[])):
            with self.assertRaises(AssertionError):
                validate([dict(first, **patch)] + rows[1:], works, *args, {})
        with self.assertRaises(AssertionError):
            validate(rows + [dict(first, creation_id="duplicate")], works, *args, {})
        for patch in (dict(place_ids=["missing"]), dict(asset_ids=["missing"]),
                      dict(event_ids=["missing"])):
            with self.assertRaises(AssertionError):
                validate(rows, [dict(work, **patch)] + works[1:], *args, {})
        images = {"front": work["artwork_id"], "detail": work["artwork_id"]}
        multi = [dict(work, asset_ids=list(images))] + works[1:]
        validate(rows, multi, *args, images)
        with self.assertRaises(AssertionError):
            validate(rows, multi + [dict(work, artwork_id="copy")], *args, images)
        print(f"AC-10: {len(rows)} 条动作，{len(works)} 件作品，六动作、六题材，文献误收 0")

    def test_clauses(self):
        from scripts.build_creations import candidates
        names = re.compile("黄宾虹|黄质|宾虹")

        def extract(text):
            return [(r["action"], r["title"]) for r in candidates(dict(text=text), names)]

        for n in (1, 2, 40, 41):
            title = "山"*n
            self.assertEqual(extract(f"作《{title}》"), [("作画", title)] if 2 <= n <= 40 else [])
        self.assertEqual(extract("黄质作《山水》、《桃花》；撰《画论》，题《山居图》。"),
                         [("作画", "山水"), ("作画", "桃花"), ("著述", "画论"), ("题跋", "山居图")])
        self.assertEqual(extract("黄宾虹作《黄山图》并题《春晓》"),
                         [("作画", "黄山图"), ("题跋", "春晓")])
        self.assertEqual(extract("黄宾虹作《黄山图》与傅雷撰《画论》"), [("作画", "黄山图")])
        for text in ("傅雷作《黄山图》", "黄宾虹来访，张三撰《画论》", "作画，见《黄山图》",
                     "许承尧惦念情殷，撰《忆宾虹》", "为朱大可、朱其石著《古籀蒙求》题耑",
                     "并为经亨颐夫人题张大千所作《仕女图》"):
            self.assertEqual(extract(text), [])
        for word in REFERENCES:
            self.assertEqual(extract(f"出版《某{word}》"), [])
        row, = candidates(dict(text="黄宾虹作《黄山图》"), names)
        changed = "张大千作《黄山图》"
        with self.assertRaises(AssertionError):
            check_binding(dict(row, clause=changed), dict(text=changed, source_type="他人记述"), ("黄宾虹",))


if __name__ == "__main__":
    unittest.main()
