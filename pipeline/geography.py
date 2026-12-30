"""逐次判定简体事件中的地名；居所只使用另行核实的日界。"""

from bisect import bisect_right
from datetime import date as Date, timedelta
import json
from pathlib import Path
import re


SCENIC_ONLY = frozenset("黄山 泰山 峨眉山 青城山 九华山 南岳 武夷山 雁荡山 漓江 嘉陵江 富春江 天台山".split())
ALIASES = {
    "北平": "北京", "西湖": "杭州", "徽州": "歙县", "潭渡": "歙县",
    "金陵": "南京", "栖霞山": "南京", "汉口": "武汉", "武昌": "武汉",
    "广东": "广州", "泰安": "泰山", "福建": "福州",
    "沪": "上海", "杭": "杭州", "苏": "苏州", "穗": "广州",
}
# 词典中心点（纬度、经度），不作为到访证据。
CENTERS = {
    "金华": (29.08, 119.65), "歙县": (29.87, 118.42), "上海": (31.23, 121.47),
    "北京": (39.90, 116.41), "杭州": (30.27, 120.15), "苏州": (31.30, 120.59),
    "南京": (32.06, 118.80), "武汉": (30.59, 114.31), "广州": (23.13, 113.26),
    "福州": (26.08, 119.30), "扬州": (32.39, 119.41), "黄山": (30.13, 118.17),
    "泰山": (36.25, 117.10), "峨眉山": (29.52, 103.33), "青城山": (30.90, 103.57),
    "九华山": (30.48, 117.80), "南岳": (27.25, 112.66), "武夷山": (27.65, 117.96),
    "雁荡山": (28.37, 121.04), "漓江": (25.13, 110.44), "嘉陵江": (29.58, 106.56),
    "富春江": (29.79, 119.68), "天台山": (29.18, 121.04),
}
GAZETTEER = {name: dict(name=name, lat=lat, lng=lng) for name, (lat, lng) in CENTERS.items()}

_HOME = r"寓居|迁居|移居|定居|卜居|移家|入住|居住|寓(?!意|所)|(?<!祖)居(?!士|然)|住"
_MOVE = r"路经|道经|下榻|写生|任教(?!员)|逃亡|前往|抵达|赴|至(?!于|由|[唐宋元明清]初)|到|抵|往|游(?!迹)|登|访|过(?!氏)|返|回|离"
_ACTION = re.compile(
    rf"(?P<mail>转寄|寄信|致函|致电|发函|发电|函寄|电寄|寄|函电|去函|去信|致信|信寄|函致|电致)(?:给|至|往|到)?"
    rf"|(?P<home>{_HOME})|(?P<visit>{_MOVE}|展(?:览)?)"
)
_CLAUSE = re.compile(r"[^，,。！？!?；;：:\n]+")
_TITLE = re.compile(r"《[^》]*(?:》|$)")
_INDIRECT = re.compile(r"画论|论画|画理|画法|画派|来访|来友|来函|来信|来电|来书|未曾|未赴|拟赴|拟往|计划|闻讯|念头|祖居|的朋友")
_SELF = re.compile(r"黄宾虹|宾虹|谱主|黄先生|余|仆|鄙人|本人|吾|我")
_MODIFIERS = re.compile(
    r"\s|[“”「」]|[0-9一二三四五六七八九十廿卅年月日]+|是年|同日|当日|先后|曾经|继续|匆匆|星夜|随即|"
    r"上午|下午|早春|初夏|应邀|专程|独自|一度|随父|偕友|与友人|[又曾再随即乃遂暂旅现时始将已新旋后于在自从往到]"
)


def _index(gazetteer):
    rows = {}
    items = gazetteer.items() if isinstance(gazetteer, dict) else ((r["name"], r) for r in gazetteer)
    for key, row in items:
        if isinstance(row, str):
            row = GAZETTEER.get(row, {"name": row})
        name = row.get("name", key)
        name = ALIASES.get(name, name)
        record = {**GAZETTEER.get(name, {}), **row, "name": name}
        if not (18 <= record["lat"] <= 53 and 73 <= record["lng"] <= 135):
            raise ValueError(f"坐标越界: {name}")
        for alias in (key, name, *row.get("aliases", ())):
            if alias and (len(alias) > 1 or alias in ALIASES):
                if alias in rows and rows[alias]["name"] != name:
                    raise ValueError(f"地名冲突: {alias}")
                rows[alias] = record
    for alias, name in ALIASES.items():
        if name in rows:
            rows[alias] = rows[name]
    return rows, re.compile("|".join(map(re.escape, sorted(rows, key=len, reverse=True))) or "(?!)")


_DEFAULT = _index(GAZETTEER)


def _other_voice(event, base, clause):
    """引文与来信中的省略主语不能默认是谱主。"""
    if event.get("subject"):
        return not _SELF.fullmatch(event["subject"])
    if re.search("黄宾虹|宾虹|谱主", clause):
        return False
    text = event["text"]
    if event.get("source_type") in ("编者按语", "引用文献"):
        return True
    if event.get("source_type") != "HBH自撰" and re.match(
            r"^(?!与|黄宾虹|《自|《八十|《九十)[^，。]{0,60}(?:书|函|》)[：:]“", text):
        return True
    previous = re.search(r"([^，。；：！？]+)，$", text[max(0, base-40):base])
    if previous:
        lead = previous[1]
        if not _SELF.search(lead) and re.search(
                r"友人|来友|家眷|弟子|学生|先生|教授|师长|[皇帝王]蒙尘|^[张王陈李傅徐吴赵宋汪郑林刘谢孙周][一-鿿]{1,2}$", lead):
            return True
    return False


def _classify(clause, hit, name, actions, other):
    start, end = hit.span()
    short = len(hit[0]) == 1
    nearby = []
    for action in actions:
        distance = max(start - action.end() + 1, action.start() - end + 1)
        if 0 < distance <= (6 if short else 35):
            nearby.append((distance, action))
    if short and not any(a.lastgroup != "mail" and not a[0].startswith("展") for _, a in nearby):
        return None
    if (not nearby or _INDIRECT.search(clause)
            or re.match(r"派|八怪|时期|画派|学派|图|册|游记", clause[end:])
            or other):
        return "间接提及", None
    for _, action in sorted(nearby, key=lambda pair: pair[0]):
        before = action.end() <= start
        if not before:
            if action.lastgroup == "mail" or not re.match(r"写生|任教|下榻|展|居|住|寓|游", action[0]):
                continue
            if clause[end:action.start()].strip() not in ("", "举办", "举行", "举办画", "举行画"):
                continue
        prefix = clause[:min(start, action.start())]
        if _MODIFIERS.sub("", _SELF.sub("", prefix)) and not re.fullmatch(
                r"(?:黄宾虹|宾虹|谱主)?(?:离|居|自|从|由)[沪杭苏穗\u4e00-\u9fff]{1,3}", prefix):
            continue
        if action.lastgroup == "mail":
            return "通信去向", action
        if "转寄" in clause or (action[0].startswith("展") and "出品" in clause):
            continue
        if action.lastgroup == "home" and name not in SCENIC_ONLY:
            return "居住", action
        return "实际游历", action
    return "间接提及", None


def resolve_places(event, gazetteer=GAZETTEER):
    """按出现顺序返回独立记录。start/end 为事件内码点，原事件字段和证据保持不变。"""
    if isinstance(event, str):
        event = {"text": event}
    rows, pattern = _DEFAULT if gazetteer is GAZETTEER else _index(gazetteer)
    text = event["text"]
    masked = _TITLE.sub(lambda m: " " * len(m[0]), text)
    result = []
    for part in _CLAUSE.finditer(text):
        base = part.start()
        clause = masked[base:part.end()]
        actions = list(_ACTION.finditer(clause))
        excluded = event.get("posthumous_or_addendum") or event.get("trajectory_eligible") is False
        other = excluded or (actions and _other_voice(event, base, clause))
        for hit in pattern.finditer(part[0]):
            start, end = base + hit.start(), base + hit.end()
            place = rows[hit[0]]
            if masked[start] == " ":
                if len(hit[0]) == 1:
                    continue
                kind, action = "画题", None
            else:
                decision = _classify(clause, hit, place["name"], actions, other)
                if decision is None:
                    continue
                kind, action = decision
            result.append(dict(
                event, place=place["name"], place_id=place.get("place_id", place["name"]),
                lat=place["lat"], lng=place["lng"], surface=hit[0], start=start, end=end,
                category="画题/间接提及" if action is None else kind,
                rule_id=kind, action=action[0] if action else None,
                action_span=[base + action.start(), base + action.end()] if action else None,
            ))
    return result


def _day(value):
    if type(value) is Date:
        return value
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("需要核实到日的日期")
    return Date.fromisoformat(value)


class Residences:
    """按已核定的迁入事件构造左闭右开区间，不从游历或年份猜迁入日。"""

    def __init__(self, evidence):
        records = []
        for row in evidence:
            if (not row.get("event_id") or not row.get("place")
                    or row.get("date_precision", row.get("precision")) != "day"
                    or row.get("posthumous_or_addendum") or row.get("trajectory_eligible") is False):
                raise ValueError("缺少可用的迁居日证据")
            records.append((_day(row["date"]), row))
        records.sort(key=lambda item: item[0])
        self.starts = tuple(start for start, _ in records)
        ordered = [ALIASES.get(row["place"], row["place"]) for _, row in records]
        if (not records or self.starts[0] != Date(1865, 1, 27)
                or ordered[0] != "金华" or set(ordered[:-3]) != {"金华", "歙县"}
                or ordered[-3:] != ["上海", "北京", "杭州"]
                or [d.year for d in self.starts[-3:]] != [1907, 1937, 1948]):
            raise ValueError("缺少四期或首期分居证据")
        stop = Date(1955, 3, 25) + timedelta(days=1)
        self.periods = []
        for (start, row), end in zip(records, (*self.starts[1:], stop)):
            if start < Date(1865, 1, 27) or start >= end or (
                    "end_exclusive" in row and _day(row["end_exclusive"]) != end):
                raise ValueError("居所日界重叠、缺口或越界")
            self.periods.append(dict(row, start=start.isoformat(), end_exclusive=end.isoformat()))

    def anchor_at(self, date):
        day = _day(date)
        index = bisect_right(self.starts, day) - 1
        if index < 0 or day > Date(1955, 3, 25):
            raise ValueError("无已核实的居所日界")
        return self.periods[index].copy()


def build_residences(evidence):
    return Residences(evidence)


def anchor_at(date, residences=None):
    """可显式传入已构建的索引；默认只读下游核定表，居所证据缺失时回退逐日锚点。"""
    if residences is None:
        data = json.loads(Path("data/hbh_residences.json").read_text(encoding="utf-8-sig"))
        outputs = data.get("outputs", {})
        if outputs.get("residences"):
            return build_residences(outputs["residences"]).anchor_at(date)
        day = _day(date)
        if day < Date(1865, 1, 27) or day > Date(1955, 3, 25):
            raise ValueError("无已核实的居所日界")
        anchors = outputs.get("daily_anchors") or []
        key = day.isoformat()
        for row in anchors:
            if row.get("date") == key:
                return dict(row)
        raise ValueError("无已核实的居所日界")
    return residences.anchor_at(date)
