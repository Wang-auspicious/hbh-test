"""AC-27：逐句据行号反查笔墨原话，核对双画图注、热点与五个变法节点。"""

from copy import deepcopy
import json
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PASSES = ["平", "圆", "留", "重", "变"]
INKS = ["浓", "淡", "破", "泼", "积", "焦", "宿"]
HOTSPOT_LABELS = [
    "淡·远峰云烟", "破·明暗渗化", "浓·山体阴凹", "泼·坡脚淋漓",
    "积·主峰最深", "焦·干笔点睛", "宿·前景苍涩",
]
NODE_LABELS = [
    "1880s–1910s 师古", "1920s 贵池之游", "1933 青城坐雨",
    "瞿塘夜游", "1948–55 晚年眼疾",
]
QUOTE_RE = re.compile(r"[“「]([^”」]{4,80})[”」]")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def find_line(lines, excerpt):
    for number, line in enumerate(lines, 1):
        if excerpt in line:
            return number, line
    raise AssertionError(f"证据不在全文原段: {excerpt}")


def validate_evidence(evidence, events, lines, owner):
    require(isinstance(evidence, dict), f"{owner} 缺证")
    event_id = evidence.get("event_id")
    event = events.get(event_id)
    require(event is not None, f"{owner} 事件不存在: {event_id}")
    excerpt = evidence.get("excerpt")
    require(isinstance(excerpt, str) and excerpt, f"{owner} 缺证据原话")
    require(excerpt in event["text"], f"{owner} 原段未含证据: {event_id}")
    require(evidence.get("year") == event.get("year"), f"{owner} 年份与事件不一致")
    require(evidence.get("page") == event.get("page"), f"{owner} 页码与事件不一致")
    require(evidence.get("para_id") == event.get("para_id"), f"{owner} 段号与事件不一致")
    line = evidence.get("line")
    require(type(line) is int and 1 <= line <= len(lines), f"{owner} 行号越界")
    require(lines[line - 1] == evidence.get("lineText"), f"{owner} 行文本与全文不一致")
    require(excerpt in lines[line - 1], f"{owner} 行号未命中证据原话")


def expected_quotes(topics_table, events_table, lines):
    events = {row["event_id"]: row for row in events_table["outputs"]["events"]}
    quotes = []
    seen = set()
    for topic_row in topics_table["outputs"]["topics"]:
        if "画论笔墨" not in topic_row.get("topics", []):
            continue
        event = events[topic_row["event_id"]]
        for quote in QUOTE_RE.findall(event.get("text", "")):
            matches = [number for number, line in enumerate(lines, 1) if quote in line]
            if not matches:
                continue
            line_number = matches[0]
            key = (line_number, quote)
            if key in seen:
                continue
            seen.add(key)
            quotes.append({
                "quote": quote,
                "line": line_number,
                "lineText": lines[line_number - 1],
                "event_id": event["event_id"],
                "year": event.get("year"),
                "page": event.get("page"),
                "topic": "画论笔墨",
            })
    return quotes


def validate_brush(brush, events_table, topics_table, text):
    require(isinstance(brush, dict), "笔墨表必须为对象")
    for key in ("meta", "passes", "inks", "quotes", "panels",
                "hotspots", "nodes", "default_node"):
        require(key in brush, f"笔墨表缺字段: {key}")
    lines = text.splitlines()
    events = {row["event_id"]: row for row in events_table["outputs"]["events"]}
    require(PASSES == brush["passes"], "五笔顺序不符")
    require(INKS == brush["inks"], "七墨顺序不符")

    quotes = brush["quotes"]
    require(isinstance(quotes, list) and quotes, "画论原话为空")
    hits = 0
    for quote in quotes:
        text_value = quote.get("quote")
        line_number = quote.get("line")
        require(isinstance(text_value, str) and text_value, "引文为空")
        require(type(line_number) is int and 1 <= line_number <= len(lines),
                "引文行号越界")
        require(quote.get("lineText") == lines[line_number - 1],
                "引文行文本与全文不一致")
        require(text_value in lines[line_number - 1],
                f"引文未命中行号原段: {line_number} {text_value}")
        event = events.get(quote.get("event_id"))
        require(event is not None, f"引文事件不存在: {quote.get('event_id')}")
        require(text_value in event.get("text", ""), "引文未见于事件原段")
        require(quote.get("year") == event.get("year"), "引文年份不一致")
        require(quote.get("page") == event.get("page"), "引文页码不一致")
        require(quote.get("topic") == "画论笔墨", "引文主题不符")
        hits += 1
    require(hits == len(quotes), "引文未全部命中")
    expected = expected_quotes(topics_table, events_table, lines)
    require(quotes == expected, "画论原话与同批原段独立重算不一致")

    panels = brush["panels"]
    require(isinstance(panels, list) and len(panels) == 2, "双画必须为两幅")
    panel_index = {panel.get("panel_id"): panel for panel in panels}
    require(set(panel_index) == {"white", "black"}, "双画标识不符")
    white = panel_index["white"]
    black = panel_index["black"]
    require(white.get("tone") == "白宾虹", "白宾虹标识不符")
    require(black.get("tone") == "黑宾虹", "黑宾虹标识不符")
    annotations = white.get("annotations")
    require(isinstance(annotations, list) and len(annotations) == 3,
            "白宾虹图注必须为三处")
    for index, annotation in enumerate(annotations, 1):
        require(annotation.get("annotation_id") == f"white:{index}",
                "白宾虹图注序号不符")
        require(isinstance(annotation.get("label"), str) and annotation["label"],
                "白宾虹图注缺标题")
        require(annotation.get("text") == annotation.get("excerpt"),
                "图注文字与证据不一致")
        validate_evidence(annotation, events, lines, f"白宾虹图注{index}")
    require(white.get("hotspots") == [], "白宾虹不应含七墨热点")

    hotspots = black.get("hotspots")
    require(isinstance(hotspots, list) and len(hotspots) == 7, "热点必须为七枚")
    require(brush["hotspots"] == hotspots, "顶层热点与黑宾虹面板不一致")
    for index, (hotspot, label) in enumerate(zip(hotspots, HOTSPOT_LABELS), 1):
        require(hotspot.get("order") == index, "热点序号不符")
        require(hotspot.get("label") == label, f"热点标签不符: {label}")
        require(hotspot.get("ink") == label[0], f"热点墨阶不符: {label}")
        require(hotspot.get("hotspot_id") == f"black:{label[0]}", "热点主键不符")
        validate_evidence(hotspot, events, lines, f"热点{label}")

    nodes = brush["nodes"]
    require(isinstance(nodes, list) and len(nodes) == 5, "变法节点必须为五个")
    require([node.get("label") for node in nodes] == NODE_LABELS, "变法节点标签不符")
    require(brush["default_node"] == "qingcheng", "默认变法节点必须为青城坐雨")
    defaults = [node for node in nodes if node.get("default") is True]
    require(len(defaults) == 1 and defaults[0].get("node_id") == "qingcheng",
            "默认变法节点不唯一或年份不符")
    for index, node in enumerate(nodes, 1):
        require(node.get("order") == index, "变法节点序号不符")
        validate_evidence(node, events, lines, f"变法节点{index}")
    require(nodes[2].get("year") == 1933, "青城坐雨节点年份不符")

    metrics = brush["meta"]["metrics"]
    require(metrics.get("quotes") == len(quotes), "引文计数不符")
    require(metrics.get("passes") == len(PASSES), "五笔计数不符")
    require(metrics.get("inks") == len(INKS), "七墨计数不符")
    require(metrics.get("panels") == len(panels), "双画计数不符")
    require(metrics.get("annotations") == len(annotations), "图注计数不符")
    require(metrics.get("hotspots") == len(hotspots), "热点计数不符")
    require(metrics.get("nodes") == len(nodes), "节点计数不符")


class BrushChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.brush = read(ROOT / "data/brush.json")
        cls.events = read(ROOT / "data/hbh_events_raw.json")
        cls.topics = read(ROOT / "data/hbh_topics.json")
        cls.text = (ROOT / "data/huangbinhong_simplified.txt").read_text(
            encoding="utf-8-sig")

    def test_real_brush_quotes_hit_100_percent(self):
        validate_brush(self.brush, self.events, self.topics, self.text)
        lines = self.text.splitlines()
        for quote in self.brush["quotes"]:
            self.assertIn(quote["quote"], lines[quote["line"] - 1])
        self.assertEqual(len(self.brush["panels"]), 2)
        self.assertEqual(len(self.brush["hotspots"]), 7)
        self.assertEqual(len(self.brush["nodes"]), 5)
        print("AC-27", len(self.brush["quotes"]), "条画论原话命中100%",
              len(self.brush["hotspots"]), "枚热点", len(self.brush["nodes"]), "个变法节点")

    def test_missing_or_tampered_quote_is_rejected(self):
        bad_line = deepcopy(self.brush)
        bad_line["quotes"][0]["line"] = 999999
        with self.assertRaisesRegex(AssertionError, "行号越界"):
            validate_brush(bad_line, self.events, self.topics, self.text)

        bad_text = deepcopy(self.brush)
        bad_text["quotes"][0]["quote"] = "伪造引文"
        with self.assertRaisesRegex(AssertionError, "引文未命中行号原段"):
            validate_brush(bad_text, self.events, self.topics, self.text)

        missing_event = deepcopy(self.brush)
        missing_event["quotes"][0]["event_id"] = "para_missing"
        with self.assertRaisesRegex(AssertionError, "引文事件不存在"):
            validate_brush(missing_event, self.events, self.topics, self.text)

        missing_quotes = deepcopy(self.brush)
        missing_quotes["quotes"] = []
        with self.assertRaisesRegex(AssertionError, "画论原话为空"):
            validate_brush(missing_quotes, self.events, self.topics, self.text)

    def test_evidence_and_node_tampering_is_rejected(self):
        bad_annotation = deepcopy(self.brush)
        bad_annotation["panels"][0]["annotations"][0]["line"] = 999999
        with self.assertRaisesRegex(AssertionError, "行号越界"):
            validate_brush(bad_annotation, self.events, self.topics, self.text)

        bad_hotspot = deepcopy(self.brush)
        bad_hotspot["panels"][1]["hotspots"][0]["label"] = "淡·伪造热点"
        bad_hotspot["hotspots"][0]["label"] = "淡·伪造热点"
        with self.assertRaisesRegex(AssertionError, "热点标签不符"):
            validate_brush(bad_hotspot, self.events, self.topics, self.text)

        bad_node = deepcopy(self.brush)
        bad_node["nodes"][4]["excerpt"] = "伪造晚年证据"
        with self.assertRaisesRegex(AssertionError, "原段未含证据"):
            validate_brush(bad_node, self.events, self.topics, self.text)

        bad_default = deepcopy(self.brush)
        bad_default["default_node"] = "shigu"
        with self.assertRaisesRegex(AssertionError, "默认变法节点"):
            validate_brush(bad_default, self.events, self.topics, self.text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
