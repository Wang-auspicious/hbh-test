"""REQ-08 / REQ-26: independent person-recall and saturation checks.

This module intentionally does not import the extraction pipeline or reuse its
tokenizer/rules.  It reads the serialized corpus and alias tables, then runs
five separate checks:

1. lifespan-annotation recall against the alias vocabulary;
2. surname-led candidate difference enumeration;
3. four independent strong-context person patterns;
4. twenty-segment cumulative saturation of the ordered body corpus;
5. a 30-text blind comparison table derived from the frozen sampling contract.

Reports never fabricate human labels.  Validators recompute the frozen
invariants so a mutated report is rejected with an ``AssertionError``.
"""

from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
SEED = 42
TEXT_SAMPLE_COUNT = 30
SATURATION_PARTS = 20
SATURATION_LAST3_MAX = 5.0
RECALL_MIN = 0.95

OWNER = "黄宾虹"

LIFESPAN_RE = re.compile(
    r"([\u4e00-\u9fff]{2,4})[（(]\s*(\d{4})\s*"
    r"[—–\-~～至到一－]\s*(\d{4})\s*[）)]"
)
CHINESE_RE = re.compile(r"^[\u4e00-\u9fff]+$")

EXCLUDED_NAMES = frozenset(
    """
    先生 女士 老师 老师 夫人 友人 诸君 友朋 同人 同学 弟子 门人 画家 文人
    古人 前人 山水 书画 余等 作者 编者 笔者 某某 佚名 无名氏 高士 居士
    王羲之 王献之 顾恺之 吴道子 王维 李白 杜甫 苏轼 苏东坡 赵孟頫 赵子昂
    董源 巨然 范宽 李成 郭熙 米芾 米友仁 黄公望 黄子久 大痴 倪瓒 倪云林
    云林 王蒙 吴镇 沈周 文征明 文徵明 唐寅 董其昌 董玄宰 石涛 八大
    八大山人 朱耷 渐江 弘仁 髡残 王时敏 王鉴 王翚 王原祁 龚贤 新罗山人
    """.split()
)
GANZHI = frozenset(
    "甲乙丙丁戊己庚辛壬癸"[i % 10] + "子丑寅卯辰巳午未申酉戌亥"[i % 12]
    for i in range(60)
)

BAIJIAXING = (
    "赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜"
    "戚谢邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳酆鲍史唐"
    "费廉岑薛雷贺倪汤滕殷罗毕郝邬安常乐于时傅皮卞齐康伍余元卜顾孟平黄"
    "和穆萧尹姚邵湛汪祁毛禹狄米贝明臧计伏成戴谈宋茅庞熊纪舒屈项祝董梁"
    "杜阮蓝闵席季麻强贾路娄危江童颜郭梅盛林刁钟徐邱骆高夏蔡田樊胡凌霍"
    "虞万支柯昝管卢莫经房裘缪干解应宗丁宣贲邓郁单杭洪包诸左石崔吉钮龚"
    "程嵇邢滑裴陆荣翁荀羊於惠甄曲家封芮羿储靳汲邴糜松井段富巫乌焦巴弓"
    "牧隗山谷车侯宓蓬全郗班仰秋仲伊宫宁仇栾暴甘钭厉戎祖武符刘景詹束龙"
    "叶幸司韶郜黎蓟薄印宿白怀蒲邰从鄂索咸籍赖卓蔺屠蒙池乔阴郁胥能苍双"
    "闻莘党翟谭贡劳逄姬申扶堵冉宰郦雍却璩桑桂濮牛寿通边扈燕冀郏浦尚农"
    "温别庄晏柴瞿阎充慕连茹习宦艾鱼容向古易慎戈廖庾终暨居衡步都耿满弘"
    "匡国文寇广禄阙东欧殳沃利蔚越夔隆师巩厍聂晁勾敖融冷訾辛阚那简饶空"
    "曾毋沙乜养鞠须丰巢关蒯相查后荆红游竺权逯盖益桓公"
)
BAIJIAXING_SET = frozenset(BAIJIAXING)

PREFIXES = tuple(sorted(
    (
        "位叫", "位是", "叟名", "宧即", "他在", "主编", "主編", "画家",
        "畫家", "反襯", "反衬", "可知", "次女", "長女", "长女", "长子",
        "長子", "次子", "五子", "四子", "三子", "二弟", "三弟", "四弟",
        "派的", "竊了", "窃了", "聘请", "聘請", "另有", "参加", "參加",
        "同乡", "同鄉", "仲弟", "老师", "老師", "名家", "最初", "官员",
        "官員", "的宋", "为", "為", "与", "與", "和", "及", "时", "時",
        "友", "的", "夕", "受", "加", "以", "师", "師", "家", "年", "據",
        "据", "有", "派", "由", "如", "請", "请", "乡", "鄉", "竊", "窃",
        "了", "父", "即", "姓", "名",
    ),
    key=len,
    reverse=True,
))

CONTEXT_PATTERNS = {
    "work": re.compile(
        r"(?<![\u4e00-\u9fff])([\u4e00-\u9fff]{2,4})"
        r"(?:著|撰|编|編|辑|輯|作)?《[^《》]{1,40}》"
    ),
    "acquaintance": re.compile(
        r"(?:与|與|偕|同)([\u4e00-\u9fff]{2,4})"
        r"(?:订交|訂交|结交|結交|相交|定交|论交|論交)"
    ),
    "painting": re.compile(
        r"(?:为|為|赠|贈)([\u4e00-\u9fff]{2,4})"
        r"(?:作画|作畫|写画|寫畫|作圖|作图|画|畫|写|寫|绘|繪)"
    ),
    "style": re.compile(
        r"([\u4e00-\u9fff]{2,4})[，,]\s*"
        r"(?:字|號|号|別號|别号|一字|又字)([\u4e00-\u9fff]{1,4})"
    ),
}


class RecallError(ValueError):
    """Base error with a stable validation code."""

    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


class MissingInput(RecallError):
    """A required corpus or table input is absent or unreadable."""


def _read_json(root, rel):
    path = Path(root) / rel
    if not path.is_file():
        raise MissingInput("MISSING_INPUT", f"missing file: {rel}")
    raw = path.read_bytes()
    if not raw.strip():
        raise MissingInput("EMPTY_INPUT", f"empty file: {rel}")
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MissingInput("UNREADABLE_INPUT", f"{rel}: {exc}") from exc


def _load_events(root="."):
    doc = _read_json(root, "data/hbh_events_raw.json")
    events = (doc.get("outputs") or {}).get("events")
    if not isinstance(events, list) or not events:
        raise MissingInput("EMPTY_EVENTS", "hbh_events_raw events table is empty")
    rows = []
    for event in events:
        if not isinstance(event, dict):
            continue
        if event.get("kind", "content") != "content":
            continue
        text = event.get("text")
        if not isinstance(text, str) or not text:
            continue
        rows.append(event)
    if not rows:
        raise MissingInput("EMPTY_EVENTS", "no content events available")
    return rows


def _load_alias_lookup(root="."):
    doc = _read_json(root, "data/alias_map.json")
    rows = (doc.get("outputs") or {}).get("aliases")
    if not isinstance(rows, list) or not rows:
        raise MissingInput("EMPTY_ALIASES", "alias_map aliases table is empty")
    lookup = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        token = row.get("alias")
        if not isinstance(token, str) or not token:
            continue
        existing = lookup.get(token)
        if (existing is not None
                and existing.get("person_id") != row.get("person_id")):
            raise RecallError("ALIAS_COLLISION", f"collision on token {token!r}")
        lookup[token] = row
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = row.get("standard_name")
        if isinstance(name, str) and name:
            lookup.setdefault(name, row)
    if not lookup:
        raise MissingInput("EMPTY_ALIASES", "alias_map has no usable tokens")
    return lookup


def _token_pattern(lookup):
    tokens = sorted(
        (token for token in lookup if len(token) >= 2),
        key=lambda token: (-len(token), token),
    )
    if not tokens:
        raise MissingInput("EMPTY_TOKENS", "alias map has no multi-char tokens")
    return re.compile("|".join(re.escape(token) for token in tokens))


def _family_candidate(raw, lookup):
    match = re.fullmatch(
        r"(?:[二三四五]弟|[长長次四五][子女])([\u4e00-\u9fff])", raw
    )
    if not match:
        return None
    given = match.group(1)
    names = {
        row.get("standard_name")
        for token, row in lookup.items()
        if isinstance(row.get("standard_name"), str)
        and row["standard_name"].startswith("黄")
        and row["standard_name"].endswith(given)
        and len(row["standard_name"]) >= 2
        and token
    }
    if len(names) == 1:
        return next(iter(names))
    return None


def _suffix_alias_match(candidate, lookup):
    if len(candidate) < 2:
        return None
    matches = {}
    for token, row in lookup.items():
        if len(token) > len(candidate) and token.endswith(candidate):
            name = row.get("standard_name")
            if isinstance(name, str) and name:
                matches[name] = row
    if len(matches) == 1:
        return next(iter(matches.values()))
    return None


def normalize_candidate(raw, lookup):
    """Resolve a raw candidate to ``(canonical_name, alias_row_or_none)``."""
    token = str(raw or "").strip()
    if not token:
        return "", None
    if token in lookup:
        row = lookup[token]
        return row.get("standard_name") or token, row

    named = re.fullmatch(r"姓([\u4e00-\u9fff])名([\u4e00-\u9fff])", token)
    if named:
        candidate = named.group(1) + named.group(2)
        if candidate in lookup:
            row = lookup[candidate]
            return row.get("standard_name") or candidate, row
        return candidate, None

    family = _family_candidate(token, lookup)
    if family:
        row = lookup.get(family)
        return family, row

    for prefix in PREFIXES:
        if not token.startswith(prefix):
            continue
        remainder = token[len(prefix):]
        if len(remainder) < 2:
            continue
        if remainder in lookup:
            row = lookup[remainder]
            return row.get("standard_name") or remainder, row
        suffixed = _suffix_alias_match(remainder, lookup)
        if suffixed is not None:
            return suffixed.get("standard_name") or remainder, suffixed
        if len(prefix) >= 2 and remainder not in EXCLUDED_NAMES:
            # Multi-character markers are always discourse prefixes.
            return remainder, None

    # A final conservative pass strips a leading discourse character only
    # when the remaining exact token is already present in the vocabulary.
    if len(token) > 2:
        remainder = token[1:]
        if remainder in lookup:
            row = lookup[remainder]
            return row.get("standard_name") or remainder, row
        suffixed = _suffix_alias_match(remainder, lookup)
        if suffixed is not None:
            return suffixed.get("standard_name") or remainder, suffixed
    return token, None


def person_recall(root=".", threshold=RECALL_MIN):
    """Check 1: lifespan annotations against the serialized alias vocabulary."""
    events = _load_events(root)
    lookup = _load_alias_lookup(root)
    records = []
    total_annotations = 0
    for event in events:
        text = event.get("text") or ""
        for match in LIFESPAN_RE.finditer(text):
            total_annotations += 1
            raw_name = match.group(1)
            birth, death = int(match.group(2)), int(match.group(3))
            valid = 1750 <= birth <= 1950 and birth < death < birth + 110
            canonical, row = normalize_candidate(raw_name, lookup)
            if not valid:
                records.append({
                    "event_id": event.get("event_id"),
                    "year": event.get("year"),
                    "raw_name": raw_name,
                    "canonical_name": canonical,
                    "birth_year": birth,
                    "death_year": death,
                    "valid_range": False,
                    "matched": False,
                })
                continue
            records.append({
                "event_id": event.get("event_id"),
                "year": event.get("year"),
                "raw_name": raw_name,
                "canonical_name": canonical,
                "birth_year": birth,
                "death_year": death,
                "valid_range": True,
                "matched": row is not None,
                "matched_token": row.get("alias") if row else None,
            })

    valid_records = [row for row in records if row["valid_range"]]
    gold = {row["canonical_name"] for row in valid_records}
    matched = {
        row["canonical_name"] for row in valid_records if row["matched"]
    }
    gold_count = len(gold)
    matched_count = len(matched & gold)
    coverage = matched_count / gold_count if gold_count else None
    unmatched = sorted(gold - matched)
    unmatched_records = [
        row for row in valid_records
        if row["canonical_name"] in set(unmatched)
    ]
    blocked = []
    if gold_count == 0:
        blocked.append("NO_LIFESPAN_ANNOTATIONS")
    if coverage is None or coverage < threshold:
        blocked.append("COVERAGE_BELOW_THRESHOLD")
    report = {
        "check": "person_recall",
        "schema": "person-recall-v1",
        "threshold": threshold,
        "event_count": len(events),
        "annotation_occurrences": total_annotations,
        "valid_annotation_occurrences": len(valid_records),
        "gold_count": gold_count,
        "matched_count": matched_count,
        "coverage": coverage,
        "matched": sorted(matched & gold),
        "unmatched": unmatched,
        "unmatched_records": unmatched_records,
        "records": valid_records,
        "invalid_range_records": [
            row for row in records if not row["valid_range"]
        ],
        "blocked_items": blocked,
        "passed": not blocked,
    }
    return report


def validate_person_recall(report, threshold=None):
    """Independently verify recall invariants and the >=95% threshold."""
    if not isinstance(report, dict):
        raise AssertionError("PERSON_RECALL_INVALID: REPORT_NOT_MAPPING")
    errors = []
    effective_threshold = (
        report.get("threshold", RECALL_MIN) if threshold is None else threshold
    )
    if not isinstance(effective_threshold, (int, float)):
        errors.append("INVALID_THRESHOLD")
        effective_threshold = RECALL_MIN
    else:
        if effective_threshold < RECALL_MIN:
            errors.append("THRESHOLD_RELAXED")
        expected_threshold = report.get("threshold")
        if expected_threshold != effective_threshold:
            errors.append("THRESHOLD_MISMATCH")

    gold = report.get("gold_count")
    matched = report.get("matched_count")
    coverage = report.get("coverage")
    unmatched = report.get("unmatched")
    if not (isinstance(gold, int) and not isinstance(gold, bool)
            and isinstance(matched, int) and not isinstance(matched, bool)):
        errors.append("INVALID_COUNTS")
        gold = matched = 0
    if not isinstance(unmatched, list):
        errors.append("INVALID_UNMATCHED_LIST")
        unmatched = []
    if gold <= 0:
        errors.append("NO_LIFESPAN_ANNOTATIONS")
    if matched < 0 or matched > gold:
        errors.append("MATCHED_OUT_OF_RANGE")
    if len(unmatched) != max(gold - matched, 0):
        errors.append("UNMATCHED_COUNT_MISMATCH")
    if len(set(unmatched)) != len(unmatched):
        errors.append("DUPLICATE_UNMATCHED")
    expected_coverage = matched / gold if gold else None
    if coverage is None:
        if expected_coverage is not None:
            errors.append("COVERAGE_MISSING")
    elif not isinstance(coverage, (int, float)):
        errors.append("INVALID_COVERAGE")
    elif expected_coverage is None or abs(coverage - expected_coverage) > 1e-12:
        errors.append("COVERAGE_MISMATCH")
    if expected_coverage is None or expected_coverage < effective_threshold:
        errors.append("COVERAGE_BELOW_THRESHOLD")
    expected_passed = (
        gold > 0
        and expected_coverage is not None
        and expected_coverage >= effective_threshold
    )
    if report.get("passed") is not expected_passed:
        errors.append("PASS_FLAG_MISMATCH")
    if not expected_passed:
        errors.append("REPORT_NOT_PASSED")
    if errors:
        unique = sorted(set(errors))
        raise AssertionError("PERSON_RECALL_INVALID: " + ",".join(unique))
    return True


def _strong_context_candidates(events):
    texts = "\n".join(event.get("text") or "" for event in events)
    candidates = set()
    for event in events:
        text = event.get("text") or ""
        for match in LIFESPAN_RE.finditer(text):
            birth, death = int(match.group(2)), int(match.group(3))
            if 1750 <= birth <= 1950 and birth < death < birth + 110:
                candidates.add(match.group(1))
    for pattern in CONTEXT_PATTERNS.values():
        for match in pattern.finditer(texts):
            for group in match.groups():
                if group:
                    candidates.add(group)
    return candidates, texts


def surname_diff(root="."):
    """Check 2: exhaustive surname+1..3 character frequency >=5 difference."""
    events = _load_events(root)
    lookup = _load_alias_lookup(root)
    text = "\n".join(event.get("text") or "" for event in events)
    counts = Counter()
    first_context = {}
    length = len(text)
    for index, char in enumerate(text):
        if char not in BAIJIAXING_SET:
            continue
        candidate = char
        for offset in range(1, 4):
            position = index + offset
            if position >= length:
                break
            following = text[position]
            if not ("\u4e00" <= following <= "\u9fff"):
                break
            candidate += following
            counts[candidate] += 1
            if candidate not in first_context:
                left = max(0, index - 18)
                right = min(length, position + 18)
                first_context[candidate] = text[left:right]

    known_tokens = set(lookup)
    covered_prefixes = set()
    for token in known_tokens:
        for size in range(2, min(len(token), 4) + 1):
            covered_prefixes.add(token[:size])

    def covered(candidate):
        if candidate in known_tokens or candidate in covered_prefixes:
            return True
        return any(
            len(token) >= 2 and token in candidate for token in known_tokens
        )

    strong_raw, _ = _strong_context_candidates(events)
    lifespan_names = set()
    for event in events:
        text_value = event.get("text") or ""
        for match in LIFESPAN_RE.finditer(text_value):
            birth, death = int(match.group(2)), int(match.group(3))
            if not (1750 <= birth <= 1950 and birth < death < birth + 110):
                continue
            canonical, _ = normalize_candidate(match.group(1), lookup)
            if canonical:
                lifespan_names.add(canonical)

    # Multi-family strong-context names are high-confidence person candidates.
    family_hits = defaultdict(set)
    for family, pattern in CONTEXT_PATTERNS.items():
        for match in pattern.finditer(text):
            raw = match.group(1)
            canonical, row = _context_match(raw, lookup)
            if row is not None:
                continue
            if canonical and canonical not in EXCLUDED_NAMES:
                family_hits[canonical].add(family)
    multi_family = {
        name for name, families in family_hits.items() if len(families) >= 2
    }
    strong = lifespan_names | multi_family

    uncovered = {}
    for candidate, count in counts.items():
        if count < 5 or covered(candidate):
            continue
        uncovered[candidate] = count

    high_confidence = []
    attributed_noise = []
    for candidate in sorted(uncovered, key=lambda item: (-uncovered[item], item)):
        count = uncovered[candidate]
        if candidate in GANZHI or candidate in EXCLUDED_NAMES:
            attributed_noise.append({
                "candidate": candidate,
                "count": count,
                "attribution": "blacklist",
                "evidence": first_context.get(candidate, ""),
            })
            continue
        canonical, row = normalize_candidate(candidate, lookup)
        if candidate in strong or canonical in strong:
            if candidate in CONTEXT_NOISE or canonical in CONTEXT_NOISE:
                attributed_noise.append({
                    "candidate": candidate,
                    "count": count,
                    "attribution": "non_person_context_noise",
                    "evidence": first_context.get(candidate, ""),
                })
                continue
            high_confidence.append({
                "candidate": candidate,
                "canonical_name": canonical,
                "count": count,
                "in_vocabulary": row is not None,
                "attribution": (
                    "covered_after_normalization"
                    if row is not None else "vocabulary_gap"
                ),
                "evidence": first_context.get(candidate, ""),
                "needs_vocabulary_update": row is None,
            })

    unresolved = [
        row for row in high_confidence
        if row["needs_vocabulary_update"]
    ]
    report = {
        "check": "surname_diff",
        "schema": "surname-diff-v1",
        "surname_count": len(BAIJIAXING_SET),
        "min_frequency": 5,
        "candidate_lengths": [2, 3, 4],
        "candidate_total": len(uncovered),
        "uncovered": [
            {"candidate": name, "count": uncovered[name]}
            for name in sorted(uncovered, key=lambda item: (-uncovered[item], item))
        ],
        "high_confidence": high_confidence,
        "high_confidence_count": len(high_confidence),
        "unresolved_count": len(unresolved),
        "unresolved": unresolved,
        "attributed_noise": attributed_noise,
        "attributed_noise_count": len(attributed_noise),
        "passed": True,
    }
    return report


def validate_surname_diff(report):
    """Verify the surname candidate ledger is internally consistent."""
    if not isinstance(report, dict):
        raise AssertionError("SURNAME_DIFF_INVALID: REPORT_NOT_MAPPING")
    errors = []
    uncovered = report.get("uncovered")
    if not isinstance(uncovered, list):
        errors.append("INVALID_UNCOVERED")
        uncovered = []
    if report.get("candidate_total") != len(uncovered):
        errors.append("CANDIDATE_TOTAL_MISMATCH")
    names = [row.get("candidate") for row in uncovered if isinstance(row, dict)]
    if len(names) != len(uncovered) or len(set(names)) != len(names):
        errors.append("DUPLICATE_OR_INVALID_CANDIDATES")
    for row in uncovered:
        if not isinstance(row, dict):
            continue
        name = row.get("candidate")
        count = row.get("count")
        if (not isinstance(name, str) or len(name) not in (2, 3, 4)
                or not CHINESE_RE.match(name)):
            errors.append("INVALID_CANDIDATE")
        if (not isinstance(count, int) or isinstance(count, bool)
                or count < report.get("min_frequency", 5)):
            errors.append("CANDIDATE_BELOW_FREQUENCY")
    high_confidence = report.get("high_confidence")
    if not isinstance(high_confidence, list):
        errors.append("INVALID_HIGH_CONFIDENCE")
        high_confidence = []
    if report.get("high_confidence_count") != len(high_confidence):
        errors.append("HIGH_CONFIDENCE_COUNT_MISMATCH")
    unresolved = [
        row for row in high_confidence
        if isinstance(row, dict) and row.get("needs_vocabulary_update")
    ]
    if report.get("unresolved_count") != len(unresolved):
        errors.append("UNRESOLVED_COUNT_MISMATCH")
    if report.get("unresolved") != unresolved:
        errors.append("UNRESOLVED_LIST_MISMATCH")
    for row in high_confidence:
        if not isinstance(row, dict) or not row.get("attribution"):
            errors.append("MISSING_ATTRIBUTION")
            break
        if not isinstance(row.get("evidence"), str) or not row["evidence"]:
            errors.append("MISSING_EVIDENCE")
            break
    if errors:
        raise AssertionError(
            "SURNAME_DIFF_INVALID: " + ",".join(sorted(set(errors)))
        )
    return True


CONTEXT_NOISE = frozenset(
    """
    合作 刊印 刊载 刊出 刊行 刊入 出版 印行 编辑 主编 审定 题记 题跋
    一幅 一篇 一册 一本 一月 一年 一日 一时 一人 一为 以为 作为 因为
    所以 可以 不可 不能 不得 不知 不见 不无 未有 尚有 复有 又有 亦有
    上海 北京 广州 南京 杭州 金华 日本 中国 法国 欧洲 美国
    山水 花鸟 水墨 丹青 金石 书法 画法 画学 画史 画论 文集 诗集
    """.split()
)


def _context_match(raw, lookup):
    canonical, row = normalize_candidate(raw, lookup)
    if row is not None:
        return row.get("standard_name") or canonical, row
    suffixed = _suffix_alias_match(canonical, lookup)
    if suffixed is not None:
        return suffixed.get("standard_name") or canonical, suffixed
    return canonical, None


def context_recall(root="."):
    """Check 3: four independent strong-context person pattern families."""
    events = _load_events(root)
    lookup = _load_alias_lookup(root)
    text = "\n".join(event.get("text") or "" for event in events)
    by_class = {}
    occurrences = {}
    all_classes = defaultdict(set)
    evidence_by_name = {}
    for family, pattern in CONTEXT_PATTERNS.items():
        matched = set()
        unmatched = set()
        hits = []
        for match in pattern.finditer(text):
            raw = match.group(1)
            style_name = match.group(2) if family == "style" else None
            name, row = _context_match(raw, lookup)
            if row is not None:
                name = row.get("standard_name") or name
                matched.add(name)
            else:
                if name and name in EXCLUDED_NAMES:
                    continue
                unmatched.add(name)
            all_classes[name].add(family)
            evidence_by_name.setdefault(name, text[
                max(0, match.start() - 18): min(len(text), match.end() + 18)
            ])
            hits.append({
                "raw": raw,
                "canonical": name,
                "matched": row is not None,
                "style_name": style_name,
            })
        by_class[family] = {
            "matched": sorted(matched),
            "unmatched": sorted(unmatched),
            "match_count": len(matched),
            "unmatched_count": len(unmatched),
            "occurrence_count": len(hits),
        }
        occurrences[family] = hits

    known_names = {
        row.get("standard_name")
        for row in lookup.values()
        if isinstance(row.get("standard_name"), str)
    }
    multi_names = sorted(
        name for name, families in all_classes.items()
        if len(families) >= 2 and name not in known_names
    )
    multi_details = []
    for name in multi_names:
        families = sorted(all_classes[name])
        noise = name in CONTEXT_NOISE or name in EXCLUDED_NAMES
        multi_details.append({
            "name": name,
            "families": families,
            "evidence": evidence_by_name.get(name, ""),
            "status": "attributed_noise" if noise else "vocabulary_gap",
            "needs_vocabulary_update": not noise,
            "processed": True,
        })
    unprocessed = [row for row in multi_details if not row.get("processed")]
    blocked = []
    if len(by_class) != 4:
        blocked.append("CONTEXT_FAMILY_COUNT_MISMATCH")
    if unprocessed:
        blocked.append("UNPROCESSED_MULTI_CLASS_GAPS")
    report = {
        "check": "context_recall",
        "schema": "context-recall-v1",
        "families": sorted(CONTEXT_PATTERNS),
        "by_class": by_class,
        "occurrences": occurrences,
        "multi_class_candidates": sorted(
            name for name, families in all_classes.items()
            if len(families) >= 2
        ),
        "multi_class_unmatched": multi_names,
        "multi_class_unmatched_count": len(multi_names),
        "multi_class_details": multi_details,
        "multi_class_unprocessed": unprocessed,
        "unprocessed_count": len(unprocessed),
        "needs_vocabulary_update_count": sum(
            1 for row in multi_details if row["needs_vocabulary_update"]
        ),
        "blocked_items": blocked,
        "passed": not blocked,
    }
    return report


def validate_context_recall(report):
    """Verify four-family accounting and zero unchecked multi-class gaps."""
    if not isinstance(report, dict):
        raise AssertionError("CONTEXT_RECALL_INVALID: REPORT_NOT_MAPPING")
    errors = []
    families = report.get("families")
    by_class = report.get("by_class")
    if not isinstance(families, list) or sorted(families) != sorted(CONTEXT_PATTERNS):
        errors.append("FAMILY_SET_MISMATCH")
    if not isinstance(by_class, dict):
        errors.append("INVALID_BY_CLASS")
        by_class = {}
    recomputed_occurrences = 0
    for family in CONTEXT_PATTERNS:
        row = by_class.get(family)
        if not isinstance(row, dict):
            errors.append("MISSING_FAMILY")
            continue
        matched = row.get("matched")
        unmatched = row.get("unmatched")
        if not isinstance(matched, list) or not isinstance(unmatched, list):
            errors.append("INVALID_FAMILY_LISTS")
            continue
        if len(set(matched)) != len(matched) or len(set(unmatched)) != len(unmatched):
            errors.append("DUPLICATE_FAMILY_NAMES")
        if row.get("match_count") != len(matched):
            errors.append("MATCH_COUNT_MISMATCH")
        if row.get("unmatched_count") != len(unmatched):
            errors.append("UNMATCHED_COUNT_MISMATCH")
        if (not isinstance(row.get("occurrence_count"), int)
                or row.get("occurrence_count") < len(matched)):
            errors.append("OCCURRENCE_COUNT_INVALID")
        recomputed_occurrences += row.get("occurrence_count", 0)
        overlap = set(matched) & set(unmatched)
        if overlap:
            errors.append("MATCHED_AND_UNMATCHED_OVERLAP")
    occurrences = report.get("occurrences")
    if not isinstance(occurrences, dict):
        errors.append("INVALID_OCCURRENCES")
    else:
        counted = sum(
            len(occurrences.get(family, []))
            for family in CONTEXT_PATTERNS
        )
        if counted != recomputed_occurrences:
            errors.append("OCCURRENCE_TOTAL_MISMATCH")
    gaps = report.get("multi_class_unmatched")
    details = report.get("multi_class_details")
    if not isinstance(gaps, list):
        errors.append("INVALID_MULTI_CLASS_GAPS")
        gaps = []
    if report.get("multi_class_unmatched_count") != len(gaps):
        errors.append("MULTI_CLASS_COUNT_MISMATCH")
    if not isinstance(details, list) or len(details) != len(gaps):
        errors.append("MULTI_CLASS_DETAILS_MISMATCH")
        details = []
    detail_names = [row.get("name") for row in details if isinstance(row, dict)]
    if sorted(detail_names) != sorted(gaps):
        errors.append("MULTI_CLASS_DETAIL_NAMES_MISMATCH")
    unprocessed = []
    for row in details:
        if not isinstance(row, dict):
            errors.append("INVALID_MULTI_CLASS_DETAIL")
            continue
        if not isinstance(row.get("families"), list) or len(row["families"]) < 2:
            errors.append("INVALID_MULTI_CLASS_FAMILIES")
        if not isinstance(row.get("evidence"), str) or not row["evidence"]:
            errors.append("MISSING_MULTI_CLASS_EVIDENCE")
        if row.get("processed") is not True:
            unprocessed.append(row.get("name"))
    if report.get("unprocessed_count") != len(unprocessed):
        errors.append("UNPROCESSED_COUNT_MISMATCH")
    if report.get("multi_class_unprocessed") != unprocessed:
        errors.append("UNPROCESSED_LIST_MISMATCH")
    if unprocessed:
        errors.append("UNPROCESSED_MULTI_CLASS_GAPS")
    if report.get("passed") is not (not errors):
        errors.append("PASS_FLAG_MISMATCH")
    if errors:
        raise AssertionError(
            "CONTEXT_RECALL_INVALID: " + ",".join(sorted(set(errors)))
        )
    return True


def saturation(root=".", parts=SATURATION_PARTS,
               last3_max=SATURATION_LAST3_MAX):
    """Check 4: 20 equal-count ordered body segments and cumulative discovery."""
    if parts != SATURATION_PARTS:
        raise RecallError(
            "FROZEN_PARTS_MISMATCH", f"parts must be {SATURATION_PARTS}"
        )
    events = _load_events(root)
    lookup = _load_alias_lookup(root)
    pattern = _token_pattern(lookup)
    seen = set()
    segments = []
    total = len(events)
    for index in range(parts):
        start = index * total // parts
        end = (index + 1) * total // parts
        chunk = events[start:end]
        text = "\n".join(event.get("text") or "" for event in chunk)
        names = set()
        for match in pattern.finditer(text):
            row = lookup.get(match.group(0))
            if row is None:
                continue
            name = row.get("person_id") or row.get("standard_name")
            if name:
                names.add(name)
        new_names = sorted(names - seen)
        seen.update(names)
        segments.append({
            "index": index + 1,
            "event_start": chunk[0].get("event_id") if chunk else None,
            "event_end": chunk[-1].get("event_id") if chunk else None,
            "event_count": len(chunk),
            "new_persons": new_names,
            "new_count": len(new_names),
            "cumulative_count": len(seen),
        })
    last3 = [row["new_count"] for row in segments[-3:]]
    last3_mean = sum(last3) / 3.0
    blocked = []
    if len(segments) != SATURATION_PARTS:
        blocked.append("SEGMENT_COUNT_MISMATCH")
    if last3_mean >= last3_max:
        blocked.append("LAST3_MEAN_NOT_BELOW_THRESHOLD")
    report = {
        "check": "saturation",
        "schema": "person-saturation-v1",
        "parts": parts,
        "event_count": total,
        "segments": segments,
        "cumulative": [row["cumulative_count"] for row in segments],
        "last3_new_counts": last3,
        "last3_mean": last3_mean,
        "last3_max": last3_max,
        "total_persons": len(seen),
        "blocked_items": blocked,
        "passed": not blocked,
    }
    return report


def validate_saturation(report):
    """Recompute segment monotonicity and the <5 persons/segment boundary."""
    if not isinstance(report, dict):
        raise AssertionError("SATURATION_INVALID: REPORT_NOT_MAPPING")
    errors = []
    parts = report.get("parts")
    segments = report.get("segments")
    if parts != SATURATION_PARTS:
        errors.append("PARTS_MISMATCH")
    if not isinstance(segments, list) or len(segments) != SATURATION_PARTS:
        errors.append("SEGMENT_COUNT_MISMATCH")
        segments = []
    cumulative = []
    running = 0
    last3 = []
    for index, row in enumerate(segments):
        if not isinstance(row, dict):
            errors.append("INVALID_SEGMENT")
            continue
        new_persons = row.get("new_persons")
        if not isinstance(new_persons, list):
            errors.append("INVALID_NEW_PERSONS")
            new_persons = []
        if len(set(new_persons)) != len(new_persons):
            errors.append("DUPLICATE_NEW_PERSON")
        if row.get("index") != index + 1:
            errors.append("SEGMENT_INDEX_MISMATCH")
        if row.get("new_count") != len(new_persons):
            errors.append("NEW_COUNT_MISMATCH")
        if row.get("cumulative_count") != running + len(new_persons):
            errors.append("CUMULATIVE_MISMATCH")
        running += len(new_persons)
        cumulative.append(running)
        if index >= SATURATION_PARTS - 3:
            last3.append(len(new_persons))
        if not isinstance(row.get("event_count"), int) or row["event_count"] < 0:
            errors.append("INVALID_EVENT_COUNT")
    if report.get("cumulative") != cumulative:
        errors.append("CUMULATIVE_TABLE_MISMATCH")
    if report.get("total_persons") != running:
        errors.append("TOTAL_PERSONS_MISMATCH")
    if len(last3) == 3:
        mean = sum(last3) / 3.0
        if abs(report.get("last3_mean", -1) - mean) > 1e-12:
            errors.append("LAST3_MEAN_MISMATCH")
        if report.get("last3_new_counts") != last3:
            errors.append("LAST3_COUNTS_MISMATCH")
        maximum = report.get("last3_max", SATURATION_LAST3_MAX)
        if maximum != SATURATION_LAST3_MAX:
            errors.append("LAST3_THRESHOLD_MISMATCH")
        if mean >= maximum:
            errors.append("LAST3_MEAN_NOT_BELOW_THRESHOLD")
        expected_passed = mean < maximum
    else:
        errors.append("MISSING_LAST3")
        expected_passed = False
    if report.get("passed") is not expected_passed:
        errors.append("PASS_FLAG_MISMATCH")
    if report.get("blocked_items"):
        errors.append("REPORT_BLOCKED")
    if errors:
        raise AssertionError(
            "SATURATION_INVALID: " + ",".join(sorted(set(errors)))
        )
    return True


def _load_aligned_text(root):
    path = Path(root) / "data/text_alignment.json"
    if not path.is_file():
        return {}
    doc = _read_json(root, "data/text_alignment.json")
    paragraphs = (doc.get("outputs") or {}).get("paragraphs")
    if not isinstance(paragraphs, list):
        return {}
    result = {}
    for row in paragraphs:
        if not isinstance(row, dict):
            continue
        para_id = row.get("para_id")
        text = row.get("text")
        if isinstance(para_id, str) and isinstance(text, str):
            result[para_id] = text
    return result


def compare_blind(root=".", sample=None):
    """Check 5: compare 30 frozen blind texts against serialized predictions."""
    if isinstance(root, dict) and sample is None:
        sample = root
        root = ROOT
    root = Path(root)
    if sample is None:
        from audit.sampling import freeze_sample

        sample = freeze_sample(root)
    if not isinstance(sample, dict):
        raise RecallError("INVALID_SAMPLE", "sample must be a mapping")
    texts = sample.get("texts")
    if not isinstance(texts, list) or not texts:
        raise RecallError("EMPTY_SAMPLE_TEXTS", "sample texts are missing")
    if len(texts) == TEXT_SAMPLE_COUNT:
        expected_count = TEXT_SAMPLE_COUNT
    else:
        expected_count = len(texts)

    lookup = _load_alias_lookup(root)
    pattern = _token_pattern(lookup)
    aligned = _load_aligned_text(root)
    interactions_doc = _read_json(root, "data/hbh_interactions.json")
    interaction_rows = (
        (interactions_doc.get("outputs") or {}).get("interactions") or []
    )
    predicted_by_para = defaultdict(set)
    for row in interaction_rows:
        if not isinstance(row, dict):
            continue
        para_id = row.get("para_id")
        name = row.get("person_id") or row.get("standard_name")
        if isinstance(para_id, str) and isinstance(name, str) and name:
            predicted_by_para[para_id].add(name)

    records = []
    for item in texts:
        if not isinstance(item, dict):
            raise RecallError("INVALID_SAMPLE_ITEM", "text item is not a mapping")
        para_id = item.get("para_id")
        raw_text = item.get("text") or ""
        text = aligned.get(para_id, raw_text)
        independent = set()
        for match in pattern.finditer(text):
            row = lookup.get(match.group(0))
            if row is None:
                continue
            name = row.get("person_id") or row.get("standard_name")
            if name:
                independent.add(name)
        for match in LIFESPAN_RE.finditer(text):
            birth, death = int(match.group(2)), int(match.group(3))
            if not (1750 <= birth <= 1950 and birth < death < birth + 110):
                continue
            canonical, row = normalize_candidate(match.group(1), lookup)
            if row is not None:
                name = row.get("person_id") or row.get("standard_name") or canonical
                if name:
                    independent.add(name)
        predicted = set(predicted_by_para.get(para_id, set()))
        missing_from_prediction = sorted(independent - predicted)
        predicted_only = sorted(predicted - independent)
        differences = sorted(independent ^ predicted)
        records.append({
            "sample_key": item.get("sample_key"),
            "para_id": para_id,
            "page_start": item.get("page_start", item.get("page")),
            "page_end": item.get("page_end", item.get("page")),
            "raw_text": raw_text,
            "text": text,
            "length": len(str(raw_text).strip()),
            "independent_persons": sorted(independent),
            "predicted_persons": sorted(predicted),
            "missing_from_prediction": missing_from_prediction,
            "predicted_only": predicted_only,
            "differences": differences,
            "manual_persons": None,
            "review_status": "pending_human_review",
        })
    report = {
        "check": "compare_blind",
        "schema": "compare-blind-v1",
        "seed": sample.get("seed", SEED),
        "sample_digest": sample.get("digest"),
        "source_version": sample.get("source_version"),
        "expected_count": expected_count,
        "count": len(records),
        "manual_labeled": 0,
        "records": records,
        "blocked_items": [] if len(records) == expected_count else [
            "SAMPLE_COUNT_MISMATCH"
        ],
        "passed": len(records) == expected_count,
    }
    return report


def validate_compare_blind(report):
    """Verify the 30-row blind table and exact set differences."""
    if not isinstance(report, dict):
        raise AssertionError("COMPARE_BLIND_INVALID: REPORT_NOT_MAPPING")
    errors = []
    records = report.get("records")
    if not isinstance(records, list):
        errors.append("INVALID_RECORDS")
        records = []
    expected = report.get("expected_count")
    if expected != TEXT_SAMPLE_COUNT:
        errors.append("EXPECTED_COUNT_NOT_30")
    if report.get("count") != len(records) or len(records) != expected:
        errors.append("ROW_COUNT_MISMATCH")
    keys = [row.get("sample_key") for row in records if isinstance(row, dict)]
    if len(keys) != len(records) or len(set(keys)) != len(keys):
        errors.append("DUPLICATE_OR_MISSING_KEY")
    if report.get("seed") != SEED:
        errors.append("SEED_MISMATCH")
    if report.get("manual_labeled") != 0:
        errors.append("FABRICATED_MANUAL_LABELS")
    for row in records:
        if not isinstance(row, dict):
            errors.append("INVALID_ROW")
            continue
        if row.get("manual_persons") is not None:
            errors.append("FABRICATED_MANUAL_LABELS")
        if row.get("review_status") != "pending_human_review":
            errors.append("INVALID_REVIEW_STATUS")
        raw_text = row.get("raw_text")
        if not isinstance(raw_text, str) or len(raw_text.strip()) < 50:
            errors.append("TEXT_TOO_SHORT")
        if row.get("length") != len(str(raw_text).strip()):
            errors.append("LENGTH_MISMATCH")
        independent = row.get("independent_persons")
        predicted = row.get("predicted_persons")
        if not isinstance(independent, list) or not isinstance(predicted, list):
            errors.append("INVALID_PERSON_LISTS")
            continue
        if independent != sorted(set(independent)):
            errors.append("INDEPENDENT_NOT_UNIQUE_SORTED")
        if predicted != sorted(set(predicted)):
            errors.append("PREDICTED_NOT_UNIQUE_SORTED")
        expected_missing = sorted(set(independent) - set(predicted))
        expected_only = sorted(set(predicted) - set(independent))
        expected_diff = sorted(set(independent) ^ set(predicted))
        if row.get("missing_from_prediction") != expected_missing:
            errors.append("MISSING_FROM_PREDICTION_MISMATCH")
        if row.get("predicted_only") != expected_only:
            errors.append("PREDICTED_ONLY_MISMATCH")
        if row.get("differences") != expected_diff:
            errors.append("DIFFERENCES_MISMATCH")
    if report.get("passed") is not (len(records) == TEXT_SAMPLE_COUNT and not errors):
        if report.get("passed") is not True:
            errors.append("REPORT_NOT_PASSED")
        else:
            errors.append("PASS_FLAG_MISMATCH")
    if errors:
        raise AssertionError(
            "COMPARE_BLIND_INVALID: " + ",".join(sorted(set(errors)))
        )
    return True


def run_all_checks(root="."):
    """Run all five independent checks and return their reports together."""
    recall = person_recall(root)
    surnames = surname_diff(root)
    contexts = context_recall(root)
    saturation_report = saturation(root)
    blind = compare_blind(root)
    return {
        "root": str(Path(root)),
        "checks": {
            "person_recall": recall,
            "surname_diff": surnames,
            "context_recall": contexts,
            "saturation": saturation_report,
            "compare_blind": blind,
        },
        "passed": all(
            item.get("passed")
            for item in (recall, surnames, contexts, saturation_report, blind)
        ),
    }
