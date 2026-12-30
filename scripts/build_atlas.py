"""构建实景首访序列与八类作品旁列。

实景只使用年谱正文中可回查的首次到访原证，不依据画题年份推断首访。
作品旁列按独立 artwork_id 去重，同一作品的多张图像只计一次。
"""

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DATA = ROOT / "data"

CATEGORIES = (
    "名胜斋馆",
    "实景山水",
    "意笔山水",
    "花鸟画",
    "人物画",
    "书法",
    "篆刻印谱",
    "文献/记事/书论",
)

# 18 处实景及其首次到访原证事件。别名仅用于在正文中定位原段。
SCENIC_SITES = (
    ("金华山", ("金华山",), "para_51418:0:71"),
    ("新安", ("新安江",), "para_59375:0:722"),
    ("黄山", ("黄山",), "para_66759:0:18"),
    ("九华山", ("九华山",), "para_87780:0:21"),
    ("泰山", ("泰山",), "para_207070:0:314"),
    ("惠山", ("无锡",), "para_254767:0:55"),
    ("池州青玉峡", ("贵池",), "para_287480:0:34"),
    ("桂林", ("桂林",), "para_341481:0:82"),
    ("漓江", ("漓江",), "para_343224:0:55"),
    ("八桂", ("八桂",), "para_349677:0:767"),
    ("雁山", ("雁荡山",), "para_452646:0:46"),
    ("蜀游", ("入川",), "para_472319:0:374"),
    ("嘉陵江", ("嘉陵江",), "para_517239:0:166"),
    ("青城山", ("青城山",), "para_509532:0:37"),
    ("临安", ("临安",), "para_619968:0:779"),
    ("横槎江", ("横槎江",), "para_644948:0:35"),
    ("武夷九曲", ("武夷九曲",), "para_801507:0:44"),
    ("南岳", ("南岳",), "para_894845:0:72"),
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


def _read(name):
    return json.loads((DATA / name).read_text(encoding="utf-8-sig"))


def _mask_titles(text):
    return _TITLE.sub(lambda match: " " * len(match.group(0)), text)


def _classify(work, actions):
    title = work["title"]
    genre = work["genre"]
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


def _first_visit(name, aliases, event_id, events):
    event = events.get(event_id)
    if event is None:
        raise ValueError(f"首访原证缺失: {name} {event_id}")
    if event.get("kind") != "content":
        raise ValueError(f"首访原证不是正文事件: {name}")
    text = event["text"]
    masked = _mask_titles(text)
    located = None
    for alias in aliases:
        start = masked.find(alias)
        if start >= 0 and text[start:start + len(alias)] == alias:
            located = (alias, start, start + len(alias))
            break
    if located is None:
        raise ValueError(f"首访原证未在正文显示地点: {name}")
    alias, start, end = located
    if masked[start:end] != alias:
        raise ValueError(f"首访原证只出现在画题中: {name}")
    return {
        "year": event["year"],
        "date": event["date"],
        "date_raw": event["date_raw"],
        "precision": event["precision"],
        "event_id": event_id,
        "para_id": event["para_id"],
        "page": event["page"],
        "source_type": event["source_type"],
        "term": alias,
        "span": [start, end],
        "text": text,
        "raw_text": event["raw_text"],
        "raw_span": event["raw_span"],
        "evidence": event["evidence_spans"],
    }


def build_atlas():
    events_table = _read("hbh_events_raw.json")
    artworks_table = _read("artworks.json")
    creations_table = _read("hbh_creations.json")
    for table in (artworks_table, creations_table):
        if table["provenance"] != events_table["provenance"]:
            raise ValueError("实景与作品来源批次不一致")
    events = {row["event_id"]: row for row in events_table["outputs"]["events"]}
    if len(events) != len(events_table["outputs"]["events"]):
        raise ValueError("事件主键重复")

    places = []
    for sequence, (name, aliases, event_id) in enumerate(SCENIC_SITES, 1):
        places.append({
            "place_id": f"scenic:{name}",
            "name": name,
            "aliases": list(aliases),
            "sequence": sequence,
            "firstVisit": _first_visit(name, aliases, event_id, events),
        })
    years = [row["firstVisit"]["year"] for row in places]
    if years != sorted(years):
        raise ValueError("实景首访序列未按年份升序")

    actions_by_artwork = defaultdict(set)
    for row in creations_table["outputs"]["creations"]:
        actions_by_artwork[row["artwork_id"]].add(row["action"])

    catalog = artworks_table["outputs"]["artworks"]
    if len({row["artwork_id"] for row in catalog}) != len(catalog):
        raise ValueError("作品目录存在重复 artwork_id")
    works = []
    grouped = {name: [] for name in CATEGORIES}
    for row in catalog:
        category = _classify(row, actions_by_artwork.get(row["artwork_id"], set()))
        if category not in grouped:
            raise ValueError(f"未知作品分类: {category}")
        work_id = row["artwork_id"]
        if work_id in grouped[category]:
            continue
        grouped[category].append(work_id)
        works.append({
            "artwork_id": work_id,
            "title": row["title"],
            "year": row["year"],
            "genre": row["genre"],
            "category": category,
            "creator_id": row["creator_id"],
            "place_ids": list(row["place_ids"]),
            "event_ids": list(row["event_ids"]),
            "asset_ids": list(row["asset_ids"]),
            "featured": bool(row["featured"]),
        })
    if not all(grouped.values()):
        raise ValueError("八类作品存在空类")
    categories = [
        {"name": name, "works": grouped[name]} for name in CATEGORIES
    ]
    counts = {
        "places": len(places),
        "categories": len(categories),
        "works": len(works),
        "byCategory": dict(Counter(row["category"] for row in works)),
    }
    result = {
        "outputs": {
            "places": places,
            "categories": categories,
            "works": works,
        },
        "counts": counts,
        "issues": [],
        "provenance": events_table["provenance"],
    }
    return result


def write_atlas(result):
    target = DATA / "atlas.json"
    target.write_text(
        json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return target


if __name__ == "__main__":
    table = build_atlas()
    write_atlas(table)
    print(json.dumps(table["counts"], ensure_ascii=False))
