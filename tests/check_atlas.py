"""AC-18：核验实景首访原证、八类作品旁列与作品目录键集合。"""

from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SCENIC_NAMES = (
    "蜀游", "嘉陵江", "青城山", "泰山", "池州青玉峡", "黄山", "九华山",
    "惠山", "临安", "新安", "横槎江", "金华山", "雁山", "武夷九曲",
    "南岳", "八桂", "桂林", "漓江",
)
CATEGORIES = (
    "名胜斋馆", "实景山水", "意笔山水", "花鸟画", "人物画", "书法",
    "篆刻印谱", "文献/记事/书论",
)
_TITLE = re.compile(r"《[^》]*》")
_SCENIC = re.compile(
    r"黄山|白岳|九华|泰山|泰岱|青城|嘉陵|漓江|雁荡|雁山|金华山|新安江|临安|"
    r"惠山|惠麓|武夷|武彝|南岳|衡岳|衡山|蜀|巴蜀|峨眉|峨嵋|桂林|八桂|池州|"
    r"青玉峡|横槎|富春|天台|长江|三峡|巫峡|江南|西湖|太湖|罗浮|庐山|庐阜"
)
_PLACE = re.compile(r"斋|馆|楼|阁|堂|轩|亭|园|庐|精舍|草堂|山房|书屋|别业|山庄|故里|旧居|新居")
_FLOWER = re.compile(r"花|鸟|梅|兰|竹|菊|荷|牡丹|松鹤|禽|鱼|虫|蔬果|桃|柳|莲|蔷薇|百合|海棠|芍药|茶花|水仙")
_FIGURE = re.compile(r"人物|肖像|仕女|高士|罗汉|美人|自画像|钟馗|佛像|观音")
_SEAL = re.compile(r"印谱|印章|玺印|古印|篆刻|自刻")
_CALLIGRAPHY = re.compile(r"书法|行书|篆书|隶书|楷书|草书|对联|联$")
_DOCUMENT = re.compile(r"诗|序|跋|记|论|书|稿|文|谱|考|说|谈|杂著|画学|画法|画理|题")


def read(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def classify(work, actions):
    title, genre = work["title"], work["genre"]
    if genre == "书法" or _CALLIGRAPHY.search(title):
        return "书法"
    if genre == "篆刻" or _SEAL.search(title):
        return "篆刻印谱"
    if genre == "人物" or _FIGURE.search(title):
        return "人物画"
    if genre == "花鸟" or _FLOWER.search(title):
        return "花鸟画"
    if _PLACE.search(title):
        return "名胜斋馆"
    if _SCENIC.search(title):
        return "实景山水"
    if genre == "山水":
        return "意笔山水"
    if actions & {"著述", "出版"}:
        return "文献/记事/书论"
    if _DOCUMENT.search(title):
        return "文献/记事/书论"
    return "意笔山水"


def validate_atlas(atlas, artworks_table, creations_table, events_table):
    require(isinstance(atlas, dict) and set(atlas) == {"outputs", "counts", "issues", "provenance"},
            "实景表顶层字段缺失")
    require(atlas["provenance"] == events_table["provenance"], "来源批次不一致")
    require(atlas["provenance"] == artworks_table["provenance"], "作品来源批次不一致")
    require(atlas["issues"] == [], "实景表存在未解决事项")
    outputs = atlas["outputs"]
    require(set(outputs) == {"places", "categories", "works"}, "实景输出键不完整")

    events = {row["event_id"]: row for row in events_table["outputs"]["events"]}
    places = outputs["places"]
    require(len(places) == 18, "实景地点必须恰为18处")
    require({row["name"] for row in places} == set(SCENIC_NAMES), "实景地点集合与规定不符")
    require(len({row["place_id"] for row in places}) == len(places), "实景地点主键重复")
    previous_year = -1
    for index, row in enumerate(places, 1):
        require(row["sequence"] == index, "实景序号不连续")
        visit = row["firstVisit"]
        event = events.get(visit["event_id"])
        require(event is not None, f"首访原证事件不存在: {row['name']}")
        require(event["kind"] == "content", f"首访原证不是正文: {row['name']}")
        for key in ("year", "date", "para_id", "page", "source_type", "text", "raw_text"):
            require(visit[key] == event[key], f"首访原证与事件不一致: {row['name']} {key}")
        require(visit["raw_span"] == event["raw_span"], f"首访原证原始区间不一致: {row['name']}")
        require(visit["evidence"] == event["evidence_spans"], f"首访原证证据链不一致: {row['name']}")
        start, end = visit["span"]
        require(0 <= start < end <= len(event["text"]), f"首访原证区间越界: {row['name']}")
        require(event["text"][start:end] == visit["term"], f"首访原证命中文字不符: {row['name']}")
        masked = _TITLE.sub(lambda match: " " * len(match.group(0)), event["text"])
        require(masked[start:end] == visit["term"], f"首访原证来自画题: {row['name']}")
        require(visit["year"] >= previous_year, f"实景未按首访年份升序: {row['name']}")
        previous_year = visit["year"]

    catalog = artworks_table["outputs"]["artworks"]
    catalog_by_id = {row["artwork_id"]: row for row in catalog}
    require(len(catalog_by_id) == len(catalog), "作品目录主键重复")
    catalog_keys = set(catalog_by_id)
    actions = defaultdict(set)
    for row in creations_table["outputs"]["creations"]:
        actions[row["artwork_id"]].add(row["action"])

    categories = outputs["categories"]
    require([row["name"] for row in categories] == list(CATEGORIES), "作品分类必须为规定八类")
    side_keys = []
    grouped = {}
    for row in categories:
        ids = row["works"]
        require(isinstance(ids, list) and ids, f"分类为空: {row['name']}")
        require(len(ids) == len(set(ids)), f"分类内作品重复: {row['name']}")
        for work_id in ids:
            require(work_id in catalog_by_id, f"旁列引用目录外作品: {work_id}")
            require(work_id not in side_keys, f"同一作品跨类重复计入: {work_id}")
            expected = classify(catalog_by_id[work_id], actions[work_id])
            require(expected == row["name"], f"作品分类错误: {work_id}")
        side_keys.extend(ids)
        grouped[row["name"]] = list(ids)
    require(len(side_keys) == len(set(side_keys)), "旁列作品ID重复")
    require(set(side_keys) == catalog_keys, "旁列与目录作品键集合不相等")
    require(len(side_keys) == len(catalog), "旁列与目录作品数量不相等")

    works = outputs["works"]
    work_ids = [row["artwork_id"] for row in works]
    require(len(work_ids) == len(set(work_ids)), "作品旁列存在重复作品ID")
    require(set(work_ids) == catalog_keys, "作品旁列与目录作品键集合不相等")
    for row in works:
        source = catalog_by_id[row["artwork_id"]]
        for key in ("title", "year", "genre", "creator_id", "place_ids", "event_ids", "featured"):
            require(row[key] == source[key], f"作品旁列字段与目录不符: {row['artwork_id']} {key}")
        require(row["asset_ids"] == source["asset_ids"], f"作品图像键不符: {row['artwork_id']}")
        require(row["category"] in grouped, f"作品分类未知: {row['artwork_id']}")
        require(row["artwork_id"] in grouped[row["category"]], f"作品未列于所属分类: {row['artwork_id']}")
    require(sum(len(ids) for ids in grouped.values()) == len(catalog), "多图作品被重复计数")

    counts = atlas["counts"]
    require(counts["places"] == len(places), "实景地点计数不符")
    require(counts["categories"] == len(categories), "作品分类计数不符")
    require(counts["works"] == len(works), "作品总数计数不符")
    require(counts["byCategory"] == dict(Counter(row["category"] for row in works)),
            "分类计数不符")


class AtlasChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.atlas = read("atlas.json")
        cls.artworks = read("artworks.json")
        cls.creations = read("hbh_creations.json")
        cls.events = read("hbh_events_raw.json")

    def test_real_atlas(self):
        validate_atlas(self.atlas, self.artworks, self.creations, self.events)
        catalog_keys = {row["artwork_id"] for row in self.artworks["outputs"]["artworks"]}
        side_keys = {
            work_id
            for category in self.atlas["outputs"]["categories"]
            for work_id in category["works"]
        }
        self.assertEqual(side_keys, catalog_keys)
        self.assertEqual(len(side_keys), len(catalog_keys))
        self.assertEqual(len(self.atlas["outputs"]["places"]), 18)
        self.assertEqual(len(self.atlas["outputs"]["categories"]), 8)
        self.assertEqual(self.atlas["counts"]["works"], len(catalog_keys))
        print("AC-18", len(self.atlas["outputs"]["places"]), "处实景",
              len(side_keys), "件作品", self.atlas["counts"]["byCategory"])

    def test_mutated_side_list_duplicate_is_rejected(self):
        bad = deepcopy(self.atlas)
        first = bad["outputs"]["categories"][0]["works"][0]
        bad["outputs"]["categories"][1]["works"].append(first)
        with self.assertRaisesRegex(AssertionError, "跨类重复"):
            validate_atlas(bad, self.artworks, self.creations, self.events)

    def test_mutated_missing_and_unknown_work_are_rejected(self):
        missing = deepcopy(self.atlas)
        removed = missing["outputs"]["categories"][2]["works"].pop()
        missing["outputs"]["works"] = [
            row for row in missing["outputs"]["works"] if row["artwork_id"] != removed
        ]
        missing["counts"]["works"] = len(missing["outputs"]["works"])
        missing["counts"]["byCategory"] = dict(Counter(
            row["category"] for row in missing["outputs"]["works"]
        ))
        with self.assertRaisesRegex(AssertionError, "键集合不相等"):
            validate_atlas(missing, self.artworks, self.creations, self.events)

        unknown = deepcopy(self.atlas)
        unknown["outputs"]["categories"][0]["works"].append("artwork:伪造:1900:伪作")
        with self.assertRaisesRegex(AssertionError, "目录外作品"):
            validate_atlas(unknown, self.artworks, self.creations, self.events)

    def test_mutated_first_visit_is_rejected(self):
        bad = deepcopy(self.atlas)
        bad["outputs"]["places"][0]["firstVisit"]["year"] = 1955
        with self.assertRaisesRegex(AssertionError, "事件不一致"):
            validate_atlas(bad, self.artworks, self.creations, self.events)

        fake = deepcopy(self.atlas)
        fake["outputs"]["places"][2]["firstVisit"]["event_id"] = "para_missing"
        with self.assertRaisesRegex(AssertionError, "事件不存在"):
            validate_atlas(fake, self.artworks, self.creations, self.events)

        bad_term = deepcopy(self.atlas)
        bad_term["outputs"]["places"][2]["firstVisit"]["term"] = "黄白山黄山诗意图"
        with self.assertRaisesRegex(AssertionError, "命中文字不符"):
            validate_atlas(bad_term, self.artworks, self.creations, self.events)


if __name__ == "__main__":
    unittest.main(verbosity=2)
