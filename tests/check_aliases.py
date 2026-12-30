"""AC-08: independently audit the serialized table against the full chronology."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from unittest import TestCase

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline.word_pages import SOURCE
from pipeline.people import KNOWN, SCHOLARS

OWNER = "黄宾虹"
SELF = """黄懋质 黄元吉 黄质 黄朴存 黄朴丞 黄朴人 黄滨虹 懋质 元吉 朴存 朴丞 朴人
滨虹 宾虹 矼叟 黄矼叟 虹叟 宾虹老人 宾虹学人 黄宾虹先生 黄滨虹先生""".split()
GROUPS = (
    ("曾熙", "曾农髯 农髯"), ("宣哲", "宣古愚 古愚"), ("朱砚英", "朱砚因"),
    ("陈三立", "陈伯严 伯严 陈散原 散原 散原老人"),
    ("张虹", "张谷雏 谷雏"), ("汪孔祁", "采白 汪采白"),
    ("胡韫玉", "胡朴安"), ("黄懋赓", "黄仲方"), ("林山腴", "林思进"),
)
YEAR_PAIR = re.compile(r"[（(](\d{4})(?:[—–\-~～至到一－]+) *(\d{4})[）)]")
SPECIAL = {"二弟赓": "黄懋赓", "三弟贡": "黄懋贡", "四弟赞": "黄懋赞",
           "姓王名准": "王准", "名瑞麒": "蒋莲僧"}


def unique(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, key
        result[key] = value
    return result


def validate(rows):
    index = unique((r["alias"], r) for r in rows)
    groups = defaultdict(set)
    owners = {}
    for token, row in index.items():
        name, pid = row["standard_name"], row["person_id"]
        assert re.fullmatch("[㐀-鿿\U00020000-\U000323af]{2,}", token), token
        assert name and pid and owners.setdefault(pid, name) == name
        assert row["origin"] and row["review_status"] and row["evidence"]
        assert name in index and index[name]["person_id"] == pid
        assert index[name]["standard_name"] == name
        groups[name].add(token)
    for name, tokens in (*KNOWN.items(), *GROUPS):
        assert {name, *tokens.split()} <= groups[name], name
    assert len(SELF) == 21 and groups[OWNER] == {OWNER, *SELF}
    for name in SCHOLARS:
        assert index[name]["is_scholar_source"] and index[name]["category"] == "研究源"
    for r in rows:
        assert sorted(r["aliases"]) == sorted(groups[r["standard_name"]])
        for key in ("birth_year", "death_year", "life_evidence"):
            assert r[key] == index[r["standard_name"]][key]
    return index


def biographies(events, index):
    found = set()
    for event in events.values():
        text = event["text"]
        for pair in YEAR_PAIR.finditer(text):
            b, d = map(int, pair.groups())
            if not (1750 <= b <= 1950 and 0 < d-b < 110):
                continue
            before = text[:pair.start()]
            match = re.search(r"([㐀-鿿\U00020000-\U000323af]{2,4})$", before)
            if match:
                raw = match[0]
            else:
                # Explicitly account for every other valid pair, including Latin glosses.
                raw = next(n for n in ("白鲁斯", "福开森", "苏可拉", "侯士泰", "黄用明")
                           if (n == "黄用明" and before.endswith("三子映（火+勇）"))
                           or re.search(n + r"[A-Za-z.\s]+$", before))
            name = SPECIAL.get(raw, raw)
            if re.fullmatch("[次长四五][子女]映.", raw):
                name = "黄" + raw[-2:]
            if raw == name:
                name = re.sub("^(位叫|位是|宧即|叟名|为|父|即)", "", raw)
            assert name in index, (name, pair[0])
            if name != raw:
                assert raw not in index, raw
            person = index[name]
            assert (person["birth_year"], person["death_year"]) == (b, d)
            assert any(s["event_id"] == event["event_id"] and s["raw_end"] == event["raw_start"]+pair.end()
                       for s in person["life_evidence"]), name
            found.add(person["person_id"])
    assert found and found == {r["person_id"] for r in index.values() if r["birth_year"] is not None}
    assert "关天彭" not in index and "今关天彭" in index
    return len(found)


def check_attributions(events, index):
    """Check whole-person omissions too, even when every sibling row was deleted."""
    headings = re.compile(r"^(?:与|致|寄|答|复)?([一-鿿]{2,4}?)(?:来?[书信函]|自题|题跋|题|跋|序|记)：")
    catalog = re.compile(r"(?:^|[，、）：])([一-鿿]{2,4})(?=（《)")
    exceptions = {"南社入社", "征集资料", "二妹乃耐", "四弟", "与公", "合影", "戊子年", "不方不圆"}
    for event in events.values():
        text = event["text"]
        for token in headings.findall(text) + catalog.findall(text):
            token = token.removesuffix("等")
            if token in exceptions or token.startswith("其") or token.endswith("题"):
                continue
            assert token in index, (event["event_id"], token)
        for m in YEAR_PAIR.finditer(text):
            if not 1750 <= int(m[1]) <= 1950 or not 0 < int(m[2])-int(m[1]) < 110:
                continue
            for clause in re.split("[，。]+", text[m.end():].lstrip("，。")):
                style = re.fullmatch("(?:原名|又名|一名|改名|本名|谱名|别名|笔名|名|讳|字|又字|一字|号|晚号|别号|又号|别署|自署|一作)([一-鿿、]+)", clause)
                if not style:
                    break
                for token in style[1].removesuffix("等").split("、"):
                    if len(token) >= 2 and token not in {"万里", "自在"}:
                        assert token in index, (event["event_id"], token)


def check_aliases():
    data = Path("data")
    table = json.loads((data/"alias_map.json").read_text(encoding="utf8"), object_pairs_hook=unique)
    source = json.loads((data/"hbh_events_raw.json").read_text(encoding="utf-8-sig"))
    assert table["provenance"] == source["provenance"]
    assert sha256(SOURCE.read_bytes()).hexdigest() == table["provenance"]["document_id"]
    events = unique((e["event_id"], e) for e in source["outputs"]["events"])
    assert len(events) == source["counts"]["events"]
    assert {e["year"] for e in events.values()} == set(range(1865, 1956))
    paragraphs = {p["para_id"]: p for p in json.loads((data/"paragraphs.json").read_text(encoding="utf-8-sig"))}
    rows = table["outputs"]["aliases"]
    index = validate(rows)
    people = {r["person_id"] for r in rows}
    assert table["counts"] == dict(aliases=len(index), persons=len(people))
    dated = biographies(events, index)
    check_attributions(events, index)
    for row in rows:
        for span in row["evidence"] + row["life_evidence"]:
            e = events[span["event_id"]]
            assert e["kind"] == "content" and e["para_id"] == span["para_id"]
            p = paragraphs[e["para_id"]]
            a, b = span["raw_start"], span["raw_end"]
            assert span["rule_id"] and a < b
            assert any(f["page"] == span["page"] and f["start"] <= a < b <= f["end"]
                       for f in e["fragments"])
            left, right = a-e["raw_start"], b-e["raw_start"]
            assert e["raw_text"][left:right] == p["raw_para"][a-p["raw_start"]:b-p["raw_start"]]
            if span["rule_id"] in {"literal", "letter", "signature", "catalog"}:
                assert e["text"][left:right] == row["alias"]
            if span["rule_id"] == "identity_only":
                assert row["evidence_reason"]
        if row["birth_year"] is None:
            assert row["death_year"] is None and not row["life_evidence"] and row["years_reason"]
    case = TestCase()
    with case.assertRaises(AssertionError):
        validate(rows + [dict(index["傅雷"], alias="曾农髯")])
    with case.assertRaises(AssertionError):
        validate([r for r in rows if r["alias"] != "伯严"])
    with case.assertRaises(AssertionError):
        json.loads('{"alias":"甲","alias":"乙"}', object_pairs_hook=unique)
    print(f"AC-08 events={len(events)} dated={dated} persons={len(people)} aliases={len(index)} "
          f"owner_aliases={len(SELF)} collisions=0 lost=0")


if __name__ == "__main__":
    check_aliases()
