"""Task 1.7.6：绑定双画图注、七墨热点、五个变法节点与画论原话。"""

import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.publish_data import load_tables, project_views

TARGET = ROOT / "data/brush.json"
BATCH_FIELDS = ("document_id", "layout_id", "source", "converter", "offsets")
USED_TABLES = ("events", "topics")

INK_ORDER = ("浓", "淡", "破", "泼", "积", "焦", "宿")

WHITE_ANNOTATIONS = (
    ("启蒙画训", "当如作字法，笔笔宜分明", "para_51418:0:71"),
    ("临古摹写", "假录题咏诗数十种", "para_64133:0:45"),
    ("仿倪云林", "作《仿倪云林图册》", "para_692127:0:19"),
)
HOTSPOTS = (
    ("淡", "淡·远峰云烟"),
    ("破", "破·明暗渗化"),
    ("浓", "浓·山体阴凹"),
    ("泼", "泼·坡脚淋漓"),
    ("积", "积·主峰最深"),
    ("焦", "焦·干笔点睛"),
    ("宿", "宿·前景苍涩"),
)
HOTSPOT_SOURCE = ("para_860104:0:152", "元人用墨有七种")
NODES = (
    ("shigu", "1880s–1910s 师古", "para_64133:0:45", "假录题咏诗数十种"),
    ("guichi", "1920s 贵池之游", "para_287480:0:34", "数度去贵池"),
    ("qingcheng", "1933 青城坐雨", "para_509132:0:32", "在青城山，于朝夕烟雨之际"),
    ("qutang", "瞿塘夜游", "para_479666:0:1637", "宏伟雄壮的瞿塘峡"),
    ("eyes", "1948–55 晚年眼疾", "para_879924:0:101", "一直受白内障眼疾困扰"),
)
DEFAULT_NODE = "qingcheng"


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _find_line(lines, excerpt):
    for number, line in enumerate(lines, 1):
        if excerpt in line:
            return number, line
    raise ValueError(f"证据不在全文原段: {excerpt}")


def _evidence(event_index, lines, event_id, excerpt):
    event = event_index.get(event_id)
    _require(event is not None, f"缺证事件不存在: {event_id}")
    _require(isinstance(event.get("text"), str) and excerpt in event["text"],
             f"缺证原段未含证据: {event_id} {excerpt}")
    line_number, line_text = _find_line(lines, excerpt)
    return {
        "event_id": event_id,
        "year": event.get("year"),
        "page": event.get("page"),
        "para_id": event.get("para_id"),
        "line": line_number,
        "lineText": line_text,
        "excerpt": excerpt,
    }


def _verify_batch(root):
    tables = load_tables(root)
    base = tables["events"]["provenance"]
    for key in USED_TABLES:
        provenance = tables[key].get("provenance")
        _require(isinstance(provenance, dict), f"missing provenance: {key}")
        for field in BATCH_FIELDS:
            _require(provenance.get(field) == base.get(field),
                     f"mixed batch provenance: {key}/{field}")
    return tables


def build_brush(root=ROOT):
    root = Path(root)
    tables = _verify_batch(root)
    brush = dict(project_views(tables, tables["graph"], None, root=root)["brush"])
    events = {row["event_id"]: row for row in tables["events"]["outputs"]["events"]}
    lines = (root / "data/huangbinhong_simplified.txt").read_text(
        encoding="utf-8-sig").splitlines()

    white_annotations = []
    for order, (label, excerpt, event_id) in enumerate(WHITE_ANNOTATIONS, 1):
        evidence = _evidence(events, lines, event_id, excerpt)
        white_annotations.append({
            "annotation_id": f"white:{order}",
            "label": label,
            "text": excerpt,
            **evidence,
        })
    _require(len(white_annotations) == 3, "白宾虹图注必须为三处")

    hotspot_event_id, hotspot_excerpt = HOTSPOT_SOURCE
    hotspots = []
    for order, (ink, label) in enumerate(HOTSPOTS, 1):
        evidence = _evidence(events, lines, hotspot_event_id, hotspot_excerpt)
        hotspots.append({
            "hotspot_id": f"black:{ink}",
            "order": order,
            "ink": ink,
            "label": label,
            **evidence,
        })
    _require(len(hotspots) == 7, "黄山汤口热点必须为七枚")

    panels = [
        {
            "panel_id": "white",
            "tone": "白宾虹",
            "title": "白宾虹 · 早年山水",
            "work": "仿倪云林图册",
            "annotations": white_annotations,
            "hotspots": [],
        },
        {
            "panel_id": "black",
            "tone": "黑宾虹",
            "title": "黑宾虹 · 1955 年绝笔《黄山汤口》",
            "work": "黄山汤口",
            "annotations": [],
            "hotspots": hotspots,
        },
    ]

    nodes = []
    for order, (node_id, label, event_id, excerpt) in enumerate(NODES, 1):
        evidence = _evidence(events, lines, event_id, excerpt)
        nodes.append({
            "node_id": node_id,
            "order": order,
            "label": label,
            "default": node_id == DEFAULT_NODE,
            **evidence,
        })
    _require(len(nodes) == 5, "变法节点必须为五个")
    _require(sum(1 for node in nodes if node["default"]) == 1, "变法默认节点不唯一")

    brush["passes"] = ["平", "圆", "留", "重", "变"]
    brush["inks"] = list(INK_ORDER)
    brush["panels"] = panels
    brush["hotspots"] = hotspots
    brush["nodes"] = nodes
    brush["default_node"] = DEFAULT_NODE
    metrics = brush.setdefault("meta", {}).setdefault("metrics", {})
    metrics.update({
        "panels": len(panels),
        "annotations": len(white_annotations),
        "hotspots": len(hotspots),
        "nodes": len(nodes),
    })
    return brush


def main():
    payload = build_brush(ROOT)
    content = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                         allow_nan=False, separators=(",", ":")) + "\n"
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_bytes(content.encode("utf-8"))
    print(json.dumps(payload["meta"], ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
