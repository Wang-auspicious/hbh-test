"""按正文坐标归一人物。偏移均为原件码点的左闭右开区间。"""

from collections import Counter, defaultdict
from collections.abc import Mapping
import re

OWNER = "黄宾虹"
SCHOLARS = set("王伯敏 黄警吾 汪世清 王中秀 卞孝萱 石谷风".split())
EXCLUDED = set("""
先生 女士 老师 夫人 友人 诸君 友朋 同人 同学 弟子 门人 画家 文人 古人 前人
山水 书画 余等 作者 编者 笔者 某某 佚名 无名氏
王羲之 王献之 顾恺之 吴道子 王维 李白 杜甫 苏轼 苏东坡 赵孟頫 赵子昂
董源 巨然 范宽 李成 郭熙 米芾 米友仁 黄公望 黄子久 大痴 倪瓒 倪云林 云林
王蒙 吴镇 沈周 文征明 文徵明 唐寅 董其昌 董玄宰 石涛 八大 八大山人 朱耷
渐江 弘仁 髡残 王时敏 王鉴 王翚 王原祁 龚贤 新罗山人
""".split())
EXCLUDED.update("甲乙丙丁戊己庚辛壬癸"[i % 10] + "子丑寅卯辰巳午未申酉戌亥"[i % 12]
                for i in range(60))
KNOWN = {
    OWNER: "黄懋质 黄元吉 黄质 黄朴存 黄朴丞 黄朴人 黄滨虹 懋质 元吉 朴存 朴丞 朴人 滨虹 宾虹 矼叟 黄矼叟 虹叟 宾虹老人 宾虹学人 黄宾虹先生 黄滨虹先生",
    "曾熙": "曾农髯 农髯", "宣哲": "宣古愚 古愚 于克勲", "朱砚英": "朱砚因",
    "陈三立": "陈散原 散原 散原老人", "张善孖": "张泽", "张大千": "张爰",
    "蔡元培": "蔡孑民", "郑昶": "郑午昌", "朱祖谋": "朱古微",
    "傅雷": "傅怒庵 怒庵", "齐白石": "齐璜", "吴昌硕": "吴俊卿 吴缶庐",
}
LIFE = re.compile(r"([一-鿿]{2,4})（(\d{4})[—–\-~～至到](\d{4})）")
PREFIX = re.compile(r"^(?:位叫|位是|叟名|宧即|[为与向致赠寄访晤偕同会及和由据即有其名叫父母兄弟子女今])")


def _rows(reviewed):
    if isinstance(reviewed, Mapping):
        for name, value in reviewed.items():
            if isinstance(value, str):
                yield dict(standard_name=value, aliases=[name])
            elif isinstance(value, Mapping):
                yield {"standard_name": name, **value, "_token": name}
            else:
                yield dict(standard_name=name, aliases=value)
    else:
        yield from reviewed


def build_aliases(events, reviewed=()):
    """Return token -> person record. Merge reviewed rows before adding dated names."""
    aliases, people = {}, {}
    canonical = {a: n for n, tokens in KNOWN.items() for a in tokens.split()}

    def register(row):
        name = row["standard_name"]
        name = canonical.get(name, name)
        person = people.setdefault(name, dict(standard_name=name, person_id=name,
                                               birth_year=None, death_year=None,
                                               life_evidence=[], aliases=[]))
        for key in ("person_id", "birth_year", "death_year", "category"):
            value = row.get(key)
            if value is not None:
                if person.get(key) not in (None, value) and not (
                        key == "person_id" and person[key] == name):
                    raise ValueError((name, key, value))
                person[key] = value
        scholar = (name in SCHOLARS or person.get("is_scholar_source")
                   or row.get("is_scholar_source") or person.get("category") == "研究源")
        person["is_scholar_source"] = bool(scholar)
        if scholar:
            person["category"] = "研究源"
        tokens = row.get("aliases", [])
        if isinstance(tokens, str):
            tokens = [tokens]
        for token in [name, row["standard_name"], row.get("_token", name), *tokens]:
            if not token or aliases.setdefault(token, person) is not person:
                raise ValueError(f"alias collision: {token}")
            if token not in person["aliases"]:
                person["aliases"].append(token)
        return person

    for name, tokens in KNOWN.items():
        register(dict(standard_name=name, aliases=tokens.split()))
    for name in sorted(SCHOLARS):
        register(dict(standard_name=name))
    for row in _rows(reviewed):
        register(row)
    for e in events:
        if e.get("kind", "content") != "content":
            continue
        for m in LIFE.finditer(e["text"]):
            token, b, d = m[1], int(m[2]), int(m[3])
            if not (1750 <= b <= 1950 and b < d < b + 110):
                continue
            if len(token) > 2:
                token = PREFIX.sub("", token)
            if (len(token) < 2 or token in EXCLUDED or
                    re.search(r"[的了是在卒第省县市]|^[姓一二三四五六七八九十长次]", token)):
                continue
            name = aliases[token]["standard_name"] if token in aliases else token
            person = register(dict(standard_name=name, birth_year=b, death_year=d))
            person["life_evidence"].extend(_spans(e, m.end(1)-len(token), m.end(), "S1.42"))
    if len({p["person_id"] for p in people.values()}) != len(people):
        raise ValueError("duplicate person_id")
    return aliases


def _spans(e, left, right, rule):
    base = e.get("raw_start", 0)
    parts = e.get("fragments") or [dict(start=base, end=base+len(e["text"]), page=e.get("page"))]
    spans = []
    offset = 0
    for part in parts:
        limit = offset + part["end"] - part["start"]
        a, b = max(left, offset), min(right, limit)
        if a < b:
            spans.append(dict(event_id=e["event_id"], para_id=e["para_id"], page=part["page"],
                              raw_start=part["start"] + a - offset,
                              raw_end=part["start"] + b - offset, rule_id=rule))
        offset = limit
    if offset != len(e["text"]) or not spans:
        raise ValueError(e["event_id"])
    return spans


def extract_mentions(events, aliases):
    """Resolve even crossing overlaps by length first, then by earlier start."""
    by_length = defaultdict(list)
    for token in aliases:
        if not token:
            raise ValueError("empty alias")
        by_length[len(token)].append(re.escape(token))
    patterns = [re.compile("(?=(" + "|".join(by_length[n]) + "))")
                for n in sorted(by_length, reverse=True)]
    rows, seen = [], set()
    for e in events:
        if e.get("kind", "content") != "content":
            continue
        text = e["text"]
        occupied = bytearray(len(text))
        hits = []
        for pattern in patterns:
            for m in pattern.finditer(text):
                a, b = m.span(1)
                if any(occupied[a:b]):
                    continue
                occupied[a:b] = b"\1" * (b-a)
                hits.append((a, b, m[1]))
        for a, b, token in sorted(hits):
            p = aliases[token]
            if isinstance(p, str):
                p = dict(standard_name=p)
            name = p["standard_name"]
            pid = p.get("person_id", name)
            spans = _spans(e, a, b, "S1.44")
            start, end = spans[0]["raw_start"], spans[-1]["raw_end"]
            key = e["event_id"], pid, start, end
            if key in seen:
                continue
            seen.add(key)
            scholar = (name in SCHOLARS or token in SCHOLARS or p.get("category") == "研究源"
                       or bool(p.get("is_scholar_source")))
            rows.append(dict(event_id=e["event_id"], para_id=e["para_id"], year=e["year"],
                             source_type=e.get("source_type"), confidence=e.get("confidence"),
                             page=spans[0]["page"], evidence_spans=spans, person_id=pid,
                             standard_name=name, alias=token, birth_year=p.get("birth_year"),
                             category="研究源" if scholar else p.get("category"),
                             is_scholar_source=scholar, start=a, end=b, raw_start=start,
                             raw_end=end, raw_text=e.get("raw_text", text)[a:b]))
    return rows


STYLE = re.compile("倣|仿|临|摹|师法|笔意|宗法")
CONTACT = re.compile("[致寄赠访晤偕同会]")
RULES = [
    ("作画赠予", r"题赠|画赠|绘赠|写赠|赠画|赠予|赠送|赠|为.{1,12}?(?:作画|绘图|写山水)"),
    ("合作", r"合作|合绘|合画|合写|联袂|联笔|合编|合著|共同创作"),
    ("通信", r"致函|致信|致书|致电|寄信|寄函|去函|去信|来信|来函|来书|复信|复函|回信|通信|通函|书信|函告|函复|[寄致](?=〇)|[书函笺](?=[：:])|与〇+书"),
    ("题跋鉴赏", r"题跋|题签|题字|题诗|题款|作跋|鉴赏|鉴定|鉴藏|赏画|观画|品评|题画"),
    ("见面会谈", r"会晤|会面|会谈|见面|拜访|拜会|相见|相晤|聚谈|畅谈|晤谈|会见|聚会|(?<![来造回专过])(?:晤|[访会](?=〇))"),
    ("师生", r"拜师|从师|师从|受业|授业|授课|授徒|执教|收徒|学画|请教|指教|指导|拜入|门下"),
    ("同游", r"同游|同往|同行|同赴|同去|同登|共游|偕同|偕游|偕"),
    ("引荐", r"引荐|介绍|推荐|举荐|荐举"),
    ("来访", r"来访|造访|来晤|来谒|来见|专访|回访|过访|登门"),
    ("收藏交易", r"收藏|收购|购藏|购得|购画|售画|出售|买画|求购|购入|转让|交易"),
    ("其他", r"邀约|邀请|应邀|赴宴|宴请|设宴|合影|交往|结识|祝寿|吊唁|探望|相聚|送行|共餐"),
]
ACTIONS = [re.compile(pattern) for _, pattern in RULES]
CLAUSE = re.compile(r"[^，,。；;！？!?\n]+")
NEXT = re.compile(r"(?:随后|继而|然后|并又|又|再|并|后)(?=.{0,6}(?:致|寄|赠|访|晤|偕|同游|来访|合作|题跋|复函))")


def _eligible(m, text):
    if (m["standard_name"] == OWNER or m["standard_name"] in EXCLUDED or m["alias"] in EXCLUDED
            or m["is_scholar_source"] or
            (m["birth_year"] is not None and m["year"] < m["birth_year"] - 2)):
        return False
    window = text[max(0, m["start"]-50):m["end"]+50]
    return not STYLE.search(window) or CONTACT.search(window)


def extract_interactions(events, aliases):
    """Bind participants to the most specific action within each proposition."""
    events = list(events)
    grouped = defaultdict(list)
    for m in extract_mentions(events, aliases):
        grouped[m["event_id"]].append(m)
    result = {}
    for e in events:
        text = e["text"]
        hits = grouped.pop(e["event_id"], [])
        if not hits:
            continue
        masked = list(text)
        for m in hits:
            masked[m["start"]:m["end"]] = "〇" * len(m["alias"])
        masked = re.sub(r"《[^》]*》", lambda x: "□" * len(x[0]), "".join(masked))
        previous = []
        previous_end = 0
        for clause in CLAUSE.finditer(masked):
            cuts = [clause.start(), *(x.start() for x in NEXT.finditer(masked, *clause.span())),
                    clause.end()]
            for left, right in zip(cuts, cuts[1:]):
                named = [m for m in hits if left <= m["start"] < right]
                if (not named and masked[previous_end:left] in ("", "，", ",")
                        and re.match(r"又|再|并|随后|继而|然后|后|同游|合作|合影|赠画|作画赠", masked[left:right])):
                    named = previous
                previous, previous_end = named, right
                participants = [m for m in named if _eligible(m, text)]
                if not participants:
                    continue
                for m in participants:
                    for index, pattern in enumerate(ACTIONS):
                        action = pattern.search(masked, max(left, m["start"]-100),
                                                min(right, m["end"]+100))
                        if action:
                            break
                    else:
                        continue
                    a, b = action.span()
                    spans = _spans(e, a, b, "S1.50")
                    start, end = spans[0]["raw_start"], spans[-1]["raw_end"]
                    aid = f"{e['para_id']}:{start}:{end}"
                    key = e["event_id"], m["person_id"], aid
                    row = result.setdefault(key, dict(
                        **m, action_id=aid, action_start=start, action_end=end,
                        action_text=e.get("raw_text", text)[a:b], action_spans=spans,
                        type=RULES[index][0], mentions=[]))
                    row["mentions"].append([m["raw_start"], m["raw_end"]])
    return list(result.values())


CIRCLES = ("书画同道", "金石考古", "诗文师友", "出版传媒", "教育弟子", "政商护持")


def _circle(record):
    evidence = defaultdict(set)
    for role in record["roles"]:
        if not all(role.get(k) for k in ("event_id", "page", "para_id", "reviewer", "basis")):
            raise ValueError("missing circle evidence")
        evidence[role["role"]].add(role["event_id"])
    main = record.get("verified_primary") or max(CIRCLES, key=lambda c: len(evidence.get(c, ())))
    if main not in CIRCLES or not evidence.get(main):
        raise ValueError("unsupported primary circle")
    cross = bool(evidence.keys() & set(CIRCLES[:3]) and evidence.keys() & {"政商护持", "社团"})
    return main, cross


def profile_people(mentions, interactions, circles):
    """Aggregate the two independent keys. Require circle evidence for social rows."""
    persons = {}
    seen = set()
    for m in mentions:
        pid = m["person_id"]
        key = m["event_id"], pid, m["raw_start"], m["raw_end"]
        if key in seen:
            continue
        seen.add(key)
        if pid not in persons:
            persons[pid] = {k: m[k] for k in ("person_id", "standard_name", "category",
                                               "birth_year", "is_scholar_source")}
            persons[pid].update(mentionByYear=Counter(), byYear=Counter(), typeCounts=Counter(),
                                primary_circle=None, cross_circle=False)
        persons[pid]["mentionByYear"][m["year"]] += 1
    seen.clear()
    for row in interactions:
        pid = row["person_id"]
        key = row["event_id"], pid, row["action_id"]
        if key in seen:
            continue
        seen.add(key)
        p = persons[pid]
        if p["is_scholar_source"]:
            raise ValueError("scholar interaction")
        p["byYear"][row["year"]] += 1
        p["typeCounts"][row["type"]] += 1
    for pid, p in persons.items():
        mentions_by_year, years = p["mentionByYear"], p["byYear"]
        first, last = min(mentions_by_year), max(mentions_by_year)
        count = sum(mentions_by_year.values())
        peak = max(years.values(), default=0)
        ties = sorted(y for y in years if years[y] == peak)
        p.update(first_mention=first, last_mention=last, total_mentions=count,
                 long_companion=last-first >= 40 and count >= 5 and not p["is_scholar_source"],
                 firstInteraction=min(years, default=None), lastInteraction=max(years, default=None),
                 peakYear=ties[0] if ties else None, peakYears=ties, total=sum(years.values()))
        if years or pid in circles:
            if pid not in circles:
                raise ValueError(f"missing circle: {pid}")
            p["primary_circle"], p["cross_circle"] = _circle(circles[pid])
    return list(persons.values())
