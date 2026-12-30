"""逐事件生成来源证据；matched_span 是事件简体文本内的半开码点区间。"""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import sources
from pipeline.word_pages import SOURCE

DATA = Path("data")
TARGET = DATA / "hbh_source_layer.json"


def trace(text):
    """复用分类器的表达式，致信命中范围从信头覆盖到首个信号。"""
    for rule, pattern in (("S1.34", sources._EDITOR), ("S1.35", sources._CITATION),
                          ("S1.36.self", sources._SELF)):
        if hit := pattern.match(text):
            return rule, list(hit.span())
    if hit := sources._MODEST.search(text[:8]):
        return "S1.36.modest", list(hit.span())
    if letter := sources._LETTER.match(text):
        signer, form = letter.groups()
        if signer.startswith("与") and form == "书":
            if hit := sources._FIRST_PERSON.search(text[:150]):
                rule = "S1.36.outgoing" if hit.end() <= 50 else "S1.37.outgoing"
                return rule, [0, max(letter.end(), hit.end())]
        rule = "S1.37.signed" if signer == "黄宾虹" else "S1.37.other"
        return rule, list(letter.span())
    return "S1.38", None


def evidence(event, rule, match):
    # 无信号时保留完整判读上下文，不虚构命中词。片段之间可能隔着年头。
    left, right = match or (0, len(event["text"]))
    offset = 0
    spans = []
    for part in event["fragments"]:
        start = part["start"]
        limit = offset + part["end"] - start
        a, b = max(left, offset), min(right, limit)
        if a < b:
            spans.append(dict(event_id=event["event_id"], para_id=event["para_id"],
                              page=part["page"], raw_start=start + a - offset,
                              raw_end=start + b - offset, rule_id=rule))
        offset = limit
    if offset != len(event["text"]) or not spans:
        raise ValueError(f"Invalid fragments: {event['event_id']}")
    return spans


def source_record(event):
    decision = sources.classify_source(event["text"])
    if any(event[k] != v for k, v in decision.items()):
        raise ValueError(f"Source mismatch: {event['event_id']}")
    rule, match = trace(event["text"])
    return dict(event_id=event["event_id"], **decision, rule_id=rule,
                matched_span=match, match_reason="no_signal" if match is None else "matched",
                confirmed=False, evidence_spans=evidence(event, rule, match))


def build_sources():
    table = json.loads((DATA / "hbh_events_raw.json").read_text(encoding="utf-8-sig"))
    provenance = table["provenance"]
    if sha256(SOURCE.read_bytes()).hexdigest() != provenance["document_id"]:
        raise ValueError("Wrong source document")
    events = table["outputs"]["events"]
    if (not events or len(events) != table["counts"]["events"]
            or len({e["event_id"] for e in events}) != len(events)
            or any(e["kind"] != "content" or not e["event_id"] for e in events)):
        raise ValueError("Invalid content event keys")
    rows = [source_record(e) for e in events]
    counts = dict(sources=len(rows), by_type=Counter(r["source_type"] for r in rows))
    result = dict(outputs=dict(sources=rows), counts=counts, issues=[], provenance=provenance)
    TARGET.write_bytes(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    return dict(result, outputs=[TARGET.as_posix()])


if __name__ == "__main__":
    print(json.dumps(build_sources()))
