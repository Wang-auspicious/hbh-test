"""AC-02 / REQ-23：独立核对画史卡、年谱事实及图边。"""

from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import unittest


DATA = Path("data")
CARDS = DATA / "art_history_cards.json"
DOC = Path("raw_data/黄賓虹年譜黄賓虹年譜1.doc")
LABEL = "画史一般认为"
QUOTES = {
    "art_history:linquan:distance": (
        "山有三远。自山下而仰山巅，谓之高远；自山前而窥山后，谓之深远；自近山而望远山，谓之平远。",
        "空间构图", ("高远", "深远", "平远"),
    ),
    "art_history:linquan:seasons": (
        "春山淡冶而如笑，夏山苍翠而如滴，秋山明净而如妆，冬山惨淡而如睡。",
        "四时景象", ("春山", "夏山", "秋山", "冬山"),
    ),
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_cards(cards):
    assert isinstance(cards, list) and len(cards) == len(QUOTES)
    fields = {"card_id", "source", "citation", "scope", "text", "review_status"}
    for card in cards:
        assert isinstance(card, dict) and set(card) == fields
        assert all(isinstance(s, str) and s.strip() and not re.search(r"\ufeff|\ufffd|\?{2}", s)
                   for s in card.values())
        assert card["card_id"] in QUOTES
        quote, scope, terms = QUOTES[card["card_id"]]
        assert card["source"] == "郭熙述、郭思编《林泉高致集·山水训》"
        assert card["citation"] == quote
        assert scope in card["scope"] and "不据此" in card["scope"]
        assert card["review_status"] == "unreviewed"
        text = card["text"]
        assert text.startswith(LABEL + "：") and text.count(LABEL) == 1
        assert all(term in text for term in terms)
        assert not re.search(r"黄宾虹|年谱|\d{4}|《", text)
    assert {c["card_id"] for c in cards} == QUOTES.keys()


def check_isolation(table, cards, name):
    # 解码后检查嵌套字段和键，避免转义或去掉标识后回填。
    content = json.dumps(table, ensure_ascii=False)
    forbidden = {LABEL, '"card_id"', "art_history:"}
    for card in cards:
        forbidden.update((card["source"], card["citation"], card["text"].split("：", 1)[1]))
    for token in forbidden:
        assert token not in content, (name, token)


def check_edges(edges, facts):
    assert isinstance(edges, list)
    for edge in edges:
        ids = edge.get("event_ids", [])
        assert isinstance(ids, list)
        if "event_id" in edge:
            ids = ids + [edge["event_id"]]
        assert ids and set(ids) <= facts.keys(), ids


class Cards(unittest.TestCase):
    def test_provenance(self):
        cards = read(CARDS)
        validate_cards(cards)
        alignment = read(DATA / "text_alignment.json")
        origin = alignment["provenance"]
        assert origin["source"] == DOC.as_posix()
        assert origin["document_id"] == sha256(DOC.read_bytes()).hexdigest()
        rows = {p["para_id"]: p for p in alignment["outputs"]["paragraphs"]}
        events = read(DATA / "hbh_events_raw.json")["outputs"]["events"]
        facts = {e["event_id"]: e for e in events}
        assert len(facts) == len(events)
        assert {e["year"] for e in events} == set(range(1865, 1956))
        assert facts.keys().isdisjoint(QUOTES)
        periods = defaultdict(set)
        for key, event in facts.items():
            para = rows[event["para_id"]]
            base = para["raw_start"]
            pieces = []
            assert event["kind"] == "content"
            assert event["page"] == event["fragments"][0]["page"]
            for span in event["fragments"]:
                a, b = span["start"], span["end"]
                assert any(f["start"] <= a < b <= f["end"] and f["page"] == span["page"]
                           for f in para["fragments"]), key
                pieces.append(slice(a - base, b - base))
            assert event["text"] == "".join(para["text"][s] for s in pieces)
            assert event["raw_text"] == "".join(para["raw_para"][s] for s in pieces)
            periods[event["year"], None].add(key)
            periods[event["year"], event["month"]].add(key)

        sources = read(DATA / "hbh_source_layer.json")["outputs"]["sources"]
        assert len(sources) == len(facts)
        assert {s["event_id"] for s in sources} == facts.keys()
        for s in sources:
            assert s["rule_id"] and s["source_type"] == facts[s["event_id"]]["source_type"]
            assert s["source_type"] in {"他人记述", "引用文献", "HBH自撰", "编者按语"}

        density = read(DATA / "hbh_density.json")["outputs"]["density"]
        for row in density:
            ids = row["event_ids"]
            assert set(ids) == periods[row["year"], row["month"]]
            assert len(set(ids)) == len(ids) == row["event_count"]
            assert all(s["rule_id"] and s["event_id"] in facts for s in row["evidence_spans"])
        assert len({(r["year"], r["month"]) for r in density}) == len(density) == 91 * 13

        graphs = []
        for path in sorted(DATA.rglob("*.json")):
            if path == CARDS:
                continue
            table = read(path)
            check_isolation(table, cards, path)
            if "provenance" in table:
                for field in ("source", "document_id", "layout_id"):
                    assert table["provenance"][field] == origin[field], path
            elif path.name.startswith("hbh_") and "graph" not in path.stem:
                self.fail(f"missing provenance: {path}")
            out = table.get("outputs", table) if isinstance(table, dict) else table
            if isinstance(out, dict) and "edges" in out:
                check_edges(out["edges"], facts)
                graphs.append(path.name)
            elif "edges" in path.stem:
                check_edges(out, facts)
                graphs.append(path.name)
        print(f"AC-02: primary=1 events={len(facts)} periods={len(density)} "
              f"cards={len(cards)} overlap=0 graph={graphs or 'absent'}")

    def test_reject_contamination(self):
        cards = read(CARDS)
        card = cards[0]
        for change in ({"text": card["text"].split("：")[1]}, {"source": DOC.as_posix()},
                       {"citation": "无据"}, {"scope": ""}, {"event_id": "para_1:0:1"}):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                validate_cards([dict(card, **change), *cards[1:]])
        event = read(DATA / "hbh_events_raw.json")["outputs"]["events"][0]
        with self.assertRaises(AssertionError):
            check_isolation(dict(event, text=event["text"] + card["citation"]), cards, "events")
        edge = {"event_id": event["event_id"], "evidence": [card["card_id"]]}
        with self.assertRaises(AssertionError):
            check_isolation({"edges": [edge]}, cards, "graph")
        with self.assertRaises(AssertionError):
            check_edges([dict(edge, event_id=card["card_id"])], {event["event_id"]: event})


if __name__ == "__main__":
    unittest.main()
