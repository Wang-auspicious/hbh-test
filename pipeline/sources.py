"""按 S1.34–38 判定单条简体正文事件的来源。"""

import re
from collections.abc import Mapping
from typing import TypedDict


class SourceRecord(TypedDict):
    source_type: str
    confidence: float


_EDITOR = re.compile(
    r"^(按[：:]|存考[：:]|附记[：:]|拙文|赘语|赘言|王谱|汪谱|赵谱|陈谱|黄警吾|笔者[：:曾随]|又[：:][「“])"
)
_CITATION = re.compile(
    r"^(录自|摘自|引自|据《|见《|参见《|又《|\[\d+\]|《[^》]{1,20}》[：:][「“])"
)
_SELF = re.compile(
    r"^(自题|《自撰年谱》|《九十杂述》|《八十自述》|《八十感言》|余[年月近曾…]|黄宾虹[书曰])"
)
_MODEST = re.compile(r"仆|鄙人|贱目|拙笔")
_FIRST_PERSON = re.compile(r"[余仆鄙吾]")
_LETTER = re.compile(r"^([一-鿿]{2,5})([书函笺])[：:]")


def _classify(text: str) -> SourceRecord:
    if _EDITOR.match(text):
        return SourceRecord(source_type="编者按语", confidence=0.95)
    if _CITATION.match(text):
        return SourceRecord(source_type="引用文献", confidence=0.90)
    if _SELF.match(text) or _MODEST.search(text[:8]):
        return SourceRecord(source_type="HBH自撰", confidence=0.90)

    letter = _LETTER.match(text)
    if letter:
        signer, form = letter.groups()
        # 两个窗口均从事件首字起算，包含信头和标点。
        outgoing = signer.startswith("与") and form == "书"
        if outgoing and _FIRST_PERSON.search(text[:50]):
            return SourceRecord(source_type="HBH自撰", confidence=0.90)
        if signer == "黄宾虹" or (outgoing and _FIRST_PERSON.search(text[:150])):
            return SourceRecord(source_type="HBH自撰", confidence=0.85)

    return SourceRecord(source_type="他人记述", confidence=0.60)


def classify_source(event: Mapping[str, object] | str) -> SourceRecord:
    """接受简体文本或含 text 的事件，返回新记录并保留事件键和原段定位。"""
    if isinstance(event, str):
        return _classify(event)
    text = event["text"]
    if not isinstance(text, str):
        raise TypeError("event.text must be a string")
    return {**event, **_classify(text)}
