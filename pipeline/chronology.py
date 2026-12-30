"""Chronicle coordinates are half-open code-point ranges, excluding page anchors."""

import re

from zhconv import convert


def _simplified(text):
    # Regional localization (zh-cn) rewrites units such as 公尺 to 米.
    return convert(text, "zh-hans")


def simplify(paragraphs, converter=_simplified):
    """Keep Word coordinates intact; anchors belong only to the rendered copy."""
    rows, chunks, anchors = [], [], []
    cursor = page = 0
    for row in paragraphs:
        raw = row["raw_para"]
        text = converter(raw)
        # Only position-preserving t2s is supported. Never interpolate offsets.
        if (len(text) != len(raw) or row["raw_start"] != cursor
                or row["raw_end"] != cursor + len(raw)
                or not row["fragments"] or row["page"] != row["fragments"][0]["page"]):
            raise ValueError(f"Unaligned paragraph: {row['para_id']}")
        if re.search(r"\ufeff|\ufffd|\?{2}|\[P_\d+\]", text):
            raise ValueError(f"Invalid baseline text: {row['para_id']}")
        for f in row["fragments"]:
            if (f["start"] != cursor or not cursor < f["end"] <= row["raw_end"]
                    or f["page"] not in (page, page + 1) or not f["page"]):
                raise ValueError(f"Invalid page fragment: {f}")
            a, b = cursor - row["raw_start"], f["end"] - row["raw_start"]
            if a and len(converter(raw[:a])) != a:
                raise ValueError(f"Unaligned page boundary: {cursor}")
            if page != f["page"]:
                page = f["page"]
                anchors.append(dict(page=page, raw_start=cursor, simple_start=cursor))
                chunks.append(f"[P_{page}]")
            chunks.append(text[a:b])
            cursor = f["end"]
        if cursor != row["raw_end"]:
            raise ValueError(f"Incomplete paragraph: {row['para_id']}")
        rows.append(dict(row, text=text, simple_start=row["raw_start"], simple_end=cursor))
    return dict(outputs=dict(paragraphs=rows, anchors=anchors, text="".join(chunks)),
                counts=dict(paragraphs=len(rows), pages=page, characters=cursor),
                issues=[], provenance=dict(converter="zhconv:zh-hans" if converter is _simplified
                                           else type(converter).__name__, offsets="codepoints"))


_DIGITS = "一二三四五六七八九"
_NUMBERS = {str(i): i for i in range(1, 32)}
for _i in range(1, 32):
    _tens, _units = divmod(_i, 10)
    _unit = _DIGITS[_units - 1] if _units else ""
    _NUMBERS[("", "十", "二十", "三十")[_tens] + _unit] = _i
    if _tens >= 2:
        _NUMBERS[("廿" if _tens == 2 else "卅") + _unit] = _i
_NUMBERS.update(正=1, 冬=11, 腊=12)
_CYCLE = r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]"
_DATE = re.compile(
    rf"^(?:{_CYCLE})?\s*(?P<token>(?P<leap>[闰閏])?"
    r"(?P<month>正|冬|腊|\d+|[一二三四五六七八九十]+)月"
    r"(?:(?P<day>初?(?:\d+|[一二三四五六七八九十廿卅]+))(?:[日号]|(?=$|[，。、\s])))?)"
)
_FUZZY = re.compile(rf"^(?:{_CYCLE})?(是年|[初仲暮孟季]?[春夏秋冬]|[一二三四五六七八九十、]+月间)")
_DATED_SOURCE = re.compile(r"^《[^《》\r\n]+》\s*(\d{1,2}月\d{1,2}日)(?=[：:])")


def parse_date(text, year):
    """Read the opening expression only, never dates inside quoted evidence."""
    text = text.lstrip()
    citation = _DATED_SOURCE.match(text)
    if citation:
        text = citation[1]
    match = _DATE.match(text)
    month = day = None
    leap = False
    fuzzy = _FUZZY.match(text)
    token = fuzzy[1] if fuzzy else ""
    if match and not token.endswith("月间"):
        token = match["token"]
        leap = bool(match["leap"])
        month = _NUMBERS.get(match["month"].lstrip("0"))
        if not month or month > 12:
            month = None
        elif match["day"]:
            day = _NUMBERS.get(match["day"].removeprefix("初").lstrip("0"))
    date = str(year)
    if month:
        date += f"-{month:02d}"
    if day:
        date += f"-{day:02d}"
    return dict(year=year, month=month, day=day, date=date, date_raw=token,
                date_precision="day" if day else "month" if month else "year",
                leap_month=leap)


_YEAR = re.compile(r"^公元\s*(\d{4})\s*年")
_HEADER = re.compile(
    rf"公元\s*\d{{4}}\s*年[^：:，。“”「」\r\n]{{0,24}}?{_CYCLE}\s*[一二三四五六七八九十]+岁"
)
_DEATH = "1955-03-25"


def _span(row, start, end):
    a, b = row["raw_start"] + start, row["raw_start"] + end
    parts = [dict(page=f["page"], start=max(a, f["start"]), end=min(b, f["end"]))
             for f in row["fragments"] if f["start"] < b and f["end"] > a]
    return dict(para_id=row["para_id"], raw_start=a, raw_end=b,
                simple_start=a, simple_end=b, page=parts[0]["page"], fragments=parts)


def split_events(index):
    """One source paragraph per record; preserve exact disjoint runs around headers."""
    events, excluded, headings, issues = [], [], [], []
    year = None
    appendix = False
    for row in index["outputs"]["paragraphs"]:
        text = row["text"]
        start, end = len(text) - len(text.lstrip()), len(text.rstrip())
        if start >= end:
            continue
        line = text[start:end]
        match = _YEAR.match(line)
        if match:
            header = _HEADER.match(line)
            cut = header.end() if header else len(line)
            glued = re.search(r"存考[：:]", line)
            if not header and glued and glued.start() <= 60:
                cut = glued.start()
            candidate = int(match[1])
            if (cut <= 60 and not re.search(r"[:：“”「」『』\"]", line[:cut])
                    and 1865 <= candidate <= 1955 and (year is None or candidate >= year)):
                if year and candidate > year + 1:
                    issues.append(dict(reason="missing_heading", after=year, before=candidate))
                year = candidate
                headings.append(dict(_span(row, start, start + cut), year=year, text=line[:cut]))
                start += cut
                while start < end and text[start].isspace():
                    start += 1
                if start == end:
                    continue
        if year is None:
            excluded.append(dict(_span(row, start, end), reason="front_matter"))
            continue
        runs = []
        pos = start
        for header in _HEADER.finditer(text, start, end):
            if header.start() == start:
                continue
            runs.append((pos, header.start()))
            excluded.append(dict(_span(row, *header.span()), reason="running_header"))
            pos = header.end()
        if pos < end:
            runs.append((pos, end))
        body = "".join(text[a:b] for a, b in runs)
        timing = parse_date(body, year)
        date = timing["date"]
        if year == 1955 and (date > _DEATH or body.startswith(("初版后记", "后记", "附录："))):
            appendix = True
        unresolved = not appendix and _DEATH.startswith(date) and date != _DEATH
        source = _span(row, start, end)
        source["fragments"] = [f for a, b in runs for f in _span(row, a, b)["fragments"]]
        events.append(dict(source, **timing, event_id=f"{row['para_id']}:{start}:{end}",
                           text=body, raw_text="".join(row["raw_para"][a:b] for a, b in runs),
                           posthumous_or_addendum=appendix, death_boundary_unresolved=unresolved,
                           trajectory_eligible=not (appendix or unresolved)))
    return dict(outputs=dict(events=events, excluded=excluded, headings=headings),
                counts=dict(events=len(events), excluded=len(excluded), headings=len(headings)),
                issues=issues, provenance=index["provenance"])
