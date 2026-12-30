"""按正文事件提取主题、作品及叙事密度。子句偏移为事件内左闭右开区间。"""

import re


_TOPICS = {
    "创作": r"作画|绘画|画成|创作|著述|题跋|书法|篆刻|挥毫|临摹",
    "画论笔墨": r"画论|论画|画理|画法|笔墨|用笔|用墨|积墨|五笔七墨",
    "通信往来": r"[致寄复奉去来接]函(?!谷)|[致寄复奉去来接回收写]信|书信|通信|信札|书简|与[^，。；]{1,8}书：",
    "展览社集": r"展览|画展|个展|联展|参展|展出|展会|社集|雅集|画会|陈列会",
    "出版编辑": r"出版|编辑|主编|刊行|刊印|刊登|发表|发行|付梓|编印",
    "教学育人": r"执教|任教|授徒|收徒|受业|授课|讲授|讲学|教书|传授|任.{0,6}教授",
    "收藏鉴定": r"收藏|鉴定|鉴赏|鉴藏|鉴别|藏品|珍藏",
    "金石篆刻": r"金石|篆刻|刻印|治印|印谱|古印|摹印",
    "革命政治": r"革命|政治|起义|同盟会|抗战|抗日|党派|维新|辛亥革命",
    "旅行写生": r"旅行|旅游|游历|游览|远游|出游|写生|游山|登山",
    "诗文唱和": r"唱和|酬唱|赋诗|作诗|题诗|诗文|赠诗|和诗|诗词",
    "佛禅意境": r"佛教|佛法|佛学|参禅|禅宗|佛禅|禅意|禅境|意境",
    "寿辰贺画": r"寿辰|祝寿|贺寿|寿诞|大寿|贺画|寿屏",
    "赈灾义卖": r"赈灾|义卖|赈济|救灾|义展|募赈|助赈",
    "疾病健康": r"(?<!去)病(?!榻慰亲图)|疾|白内障|失明|住院|入院|手术|就医|治疗|康复|不适(?!合|宜|应)|感冒|发烧|痊愈|健康",
}
_RULES = {name: re.compile(pattern) for name, pattern in _TOPICS.items()}
_TITLE = re.compile(r"《([^》]{2,40})》")
_REFERENCE = re.compile(r"年谱|传记|日记|全集|选集|文集|词典|杂志|报|刊|丛书|汇编|地方志|县志")
_ACTIONS = re.compile(
    r"(?P<题跋>自题|题跋|题写|题词|题诗|题|跋)"
    r"|(?P<篆刻>篆刻|治印|刻印|刻)"
    r"|(?P<出版>出版|刊行|刊印|编印|付梓)"
    r"|(?P<书法>书写|挥毫|书法|篆书|隶书|行书|楷书|草书|书)"
    r"|(?P<著述>撰写|写作|著述|编著|撰著|撰|著|编写|编)"
    r"|(?P<作画>作画|画成|绘制|绘成|创作|临摹|画|绘|作|写)"
)
_GENRES = {
    "花鸟": r"花鸟|梅|兰|竹|菊|荷|牡丹|松鹤|禽|鸟|鱼|虫",
    "人物": r"人物|肖像|仕女|高士|罗汉|美人|自画像",
    "山水": r"山|水|溪|江|湖|峰|岭|瀑|峡|松林|烟雨|秋景",
    "书法": r"书法|行书|隶书|楷书|篆书|草书|对联",
    "篆刻": r"印谱|印章|篆刻",
}
_SELF = re.compile(r"黄宾虹|黄賓虹|宾虹|宾老|谱主|黄先生|本人|鄙人|余|仆|吾|我")
_FAMILY = re.compile(r"父亲|母亲|父母|家父|家母|妻子|夫人|儿子|女儿|长子|次子|长女|次女|定华公|宋若婴")
_LEADING = re.compile(
    r"^(?:[\s“”「」]|[0-9一二三四五六七八九十廿卅年月日]+|是年|是日|当日|近来|"
    r"先后|应邀|继续|一直|不幸|因|曾|又|遂|并|再|时|于|已|患|突|重|生|染|卧|得|抱|患有|身患|左目|右目|眼|旧|卧床)*"
)


def _clauses(text):
    # 书名内的标点不是子句边界，书名里的“画”“题”等也不是动作。
    masked = re.sub(r"《[^》]*》", lambda m: " " * len(m[0]), text)
    for match in re.finditer(r"[^，,；;。！？!?\n：:]+", masked):
        yield match.start(), match[0], text[match.start():match.end()]


def _subject(event, start, prefix, health=False):
    """只允许年谱叙事省略谱主；来信、引文、悼念和探病不推定本人。"""
    lead = _LEADING.sub("", prefix)
    if re.search(r"悼|吊唁|探望|探视|闻悉|听闻|获悉|据说|慰问|否认|未曾|并未", lead):
        return "他人"
    before = event["text"][:start + len(prefix)]
    quoted = before.count("“") > before.count("”") or before.count("「") > before.count("」")
    external = event.get("source_type") in ("编者按语", "引用文献") or (
        quoted and event.get("source_type") != "HBH自撰")
    person = _SELF.match(lead)
    if person:
        if external and person[0] in ("余", "仆", "吾", "我", "鄙人", "本人"):
            return "他人"
        lead = _LEADING.sub("", lead[person.end():])
    lead = lead.removeprefix("的") if person else lead
    if _FAMILY.match(lead) and (person or not external):
        return "亲属"
    if not person:
        if external:
            return "他人"
        explicit = event.get("subject")
        if explicit and not _SELF.fullmatch(explicit):
            return "亲属" if _FAMILY.fullmatch(explicit) else "他人"
    if health:
        return "本人" if re.fullmatch(
            r"(?:在|因|以|受|去|曾|罹|染|突发|突患|罹患|身患|患有|患上|卧床|重|久|生|旧|"
            r"身体|眼|目|肺|心脏|左眼|右眼|白内障|入.{1,12}医院割治)*", lead
        ) else "他人"
    if not lead or re.fullmatch(
        r"(?:在|赴|到|入|应|为|替|给|与|同|受|参加|参与|举办|举行|出席|组织|发起|"
        r"参观|筹办|筹备|以|受邀|主持|出品|展出|作|绘|自|新|割治|因患).{0,24}", lead
    ):
        return "本人"
    return "他人"


def _genre(kind, title):
    if kind in ("书法", "篆刻"):
        return kind
    return next((name for name, pattern in _GENRES.items() if re.search(pattern, title)), "其他")


def bind_creations(event):
    """标题只接同子句前方最近的动作，允许顿号并列的作品共用动作。"""
    rows = []
    for start, masked, clause in _clauses(event["text"]):
        action = None
        cursor = 0
        for title in _TITLE.finditer(clause):
            for verb in _ACTIONS.finditer(masked, cursor, title.start()):
                action = verb
            cursor = title.end()
            if not action or _REFERENCE.search(title[1]):
                continue
            gap = masked[action.end():title.start()]
            if not re.fullmatch(r"[\s、及与和并了成有一幅篇册卷]*", gap):
                continue
            if _subject(event, start, masked[:action.start()]) != "本人":
                continue
            kind = action.lastgroup
            rows.append(dict(event, title=title[1], creation_type=kind, genre=_genre(kind, title[1]),
                             clause=clause, clause_span=[start, start + len(clause)],
                             action=action[0], action_span=[start + action.start(), start + action.end()],
                             title_span=[start + title.start(1), start + title.end(1)]))
    return rows


def tag_topics(event):
    """保留每个疾病候选及初判，亲属候选不计入本人病历。"""
    hits = set()
    candidates = []
    for start, masked, clause in _clauses(event["text"]):
        for name, rule in _RULES.items():
            if name not in ("展览社集", "疾病健康"):
                if rule.search(masked):
                    hits.add(name)
                continue
            for match in rule.finditer(masked):
                subject = _subject(event, start, masked[:match.start()], name == "疾病健康")
                if name == "疾病健康":
                    candidates.append(dict(event_id=event.get("event_id"), clause=clause,
                                           clause_span=[start, start + len(clause)],
                                           offset=start + match.start(), trigger=match[0],
                                           subject=subject, review_status="pending"))
                if subject != "他人":
                    hits.add(name)
    if bind_creations(event):
        hits.add("创作")
    return dict(event, topics=[name for name in _RULES if name in hits] or ["其他"],
                health_candidates=candidates)


def review_health(candidates, decisions):
    """裁定按 (event_id, offset) 对应，拒绝漏核、重复或跨批多余裁定。"""
    pending = {(c["event_id"], c["offset"]): c for c in candidates}
    if len(pending) != len(candidates) or pending.keys() != decisions.keys():
        raise ValueError("疾病候选与裁定不一一对应")
    if any(value not in ("本人", "亲属", "他人") for value in decisions.values()):
        raise ValueError("未核定疾病主语")
    return [dict(row, subject=decisions[key], review_status="reviewed")
            for key, row in pending.items()]


def _bucket():
    return dict(event_count=0, char_count=0, event_ids=[])


def measure_density(events):
    """返回按年排序的记录；月份 1–12 外另列未知月。前五年含零事件年。"""
    years = {y: dict(_bucket(), year=y, months=[dict(_bucket(), month=m) for m in range(1, 13)],
                     unknown_month=_bucket()) for y in range(1865, 1956)}
    for event in events:
        year = years[event["year"]]
        month = event.get("month")
        if month is not None and (type(month) is not int or not 1 <= month <= 12):
            raise ValueError("月份越界")
        size = len(re.sub(r"\[P_\d+\]", "", event["text"]))
        for bucket in (year, year["unknown_month"] if month is None else year["months"][month - 1]):
            bucket["event_count"] += 1
            bucket["char_count"] += size
            bucket["event_ids"].append(event["event_id"])
    for y, row in years.items():
        previous = list(range(y - 5, y)) if y > 1907 else []
        total = sum(years[p]["event_count"] for p in previous)
        row.update(baseline_years=previous, baseline=total / 5 if previous else None,
                   silent=row["event_count"] * 25 < total * 2 and row["char_count"] < 800)
    return list(years.values())
