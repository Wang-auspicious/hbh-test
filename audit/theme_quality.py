"""REQ-08 / REQ-10 / REQ-26: independent theme false-positive and interaction audit.

This module deliberately does not import the topic extraction pipeline.  It
reads the serialized project tables and applies independent cue rules to the
frozen event text, then reports numerator, denominator and verdict for each
required threshold.  The seven targeted themes use false positives divided by
predicted hits (at most 5%).  The interaction table uses the share of type
``其他`` (at most 15%).  ``scan_priors`` scans real event text for frequent
theme priors such as Buddhist/Chan, poetry, birthday and disaster relief and
checks that each high-frequency prior has an explicit registered topic label.
"""

from collections import Counter
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
FALSE_POSITIVE_RATE_MAX = 0.05
OTHER_INTERACTION_RATIO_MAX = 0.15
SEVEN_THEMES = (
    "革命政治",
    "教学育人",
    "通信往来",
    "展览社集",
    "出版编辑",
    "收藏鉴定",
    "画论笔墨",
)
ALL_TOPICS = (
    "创作",
    "画论笔墨",
    "通信往来",
    "展览社集",
    "出版编辑",
    "教学育人",
    "收藏鉴定",
    "金石篆刻",
    "革命政治",
    "旅行写生",
    "诗文唱和",
    "佛禅意境",
    "寿辰贺画",
    "赈灾义卖",
    "疾病健康",
    "其他",
)
INTERACTION_TYPES = (
    "作画赠予",
    "合作",
    "通信",
    "题跋鉴赏",
    "见面会谈",
    "师生",
    "同游",
    "引荐",
    "来访",
    "收藏交易",
    "其他",
)


class ThemeQualityError(ValueError):
    """Input table is absent, malformed or violates the read contract."""

    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


def _read_json(path, rel):
    path = Path(path)
    if not path.is_file():
        raise ThemeQualityError("MISSING_INPUT", f"missing file: {rel}")
    raw = path.read_bytes()
    if not raw.strip():
        raise ThemeQualityError("EMPTY_INPUT", f"empty file: {rel}")
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ThemeQualityError(
            "UNREADABLE_INPUT", f"{rel}: {exc}"
        ) from exc


def _topic_rows(source):
    if isinstance(source, list):
        rows = source
    elif isinstance(source, dict):
        outputs = source.get("outputs")
        if not isinstance(outputs, dict):
            raise ThemeQualityError(
                "INVALID_TOPICS", "topics table lacks outputs"
            )
        rows = outputs.get("topics")
    else:
        rows = None
    if not isinstance(rows, list) or not rows:
        raise ThemeQualityError("INVALID_TOPICS", "topics rows are missing")
    for row in rows:
        if not isinstance(row, dict):
            raise ThemeQualityError(
                "INVALID_TOPICS", "topic row must be an object"
            )
        if not isinstance(row.get("event_id"), str) or not row["event_id"]:
            raise ThemeQualityError(
                "INVALID_TOPICS", "topic row lacks event_id"
            )
        if not isinstance(row.get("text"), str):
            raise ThemeQualityError(
                "INVALID_TOPICS", f"{row['event_id']} lacks text"
            )
        topics = row.get("topics")
        if not isinstance(topics, list) or not topics or not all(
            isinstance(name, str) and name for name in topics
        ):
            raise ThemeQualityError(
                "INVALID_TOPICS", f"{row['event_id']} lacks topics"
            )
    return rows


def _interaction_rows(source):
    if isinstance(source, list):
        rows = source
    elif isinstance(source, dict):
        outputs = source.get("outputs")
        if not isinstance(outputs, dict):
            raise ThemeQualityError(
                "INVALID_INTERACTIONS", "interactions table lacks outputs"
            )
        rows = outputs.get("interactions")
    else:
        rows = None
    if not isinstance(rows, list) or not rows:
        raise ThemeQualityError(
            "INVALID_INTERACTIONS", "interactions rows are missing"
        )
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("type"), str):
            raise ThemeQualityError(
                "INVALID_INTERACTIONS", "interaction row lacks type"
            )
    return rows


def load_inputs(root="."):
    """Load serialized topic and interaction tables under ``root``."""
    base = Path(root)
    topics = _read_json(base / "data/hbh_topics.json", "data/hbh_topics.json")
    interactions = _read_json(
        base / "data/hbh_interactions.json", "data/hbh_interactions.json"
    )
    return _topic_rows(topics), _interaction_rows(interactions)


# Independent cue validators operate on frozen event text, never on the
# extractor's internal match spans or trigger metadata.
INDEPENDENT_SUPPORT = {
    "革命政治": re.compile(
        r"革命|政治|起义|同盟会|抗战|抗日|党派|维新|辛亥革命"
    ),
    "教学育人": re.compile(
        r"执教|任教|授徒|收徒|受业|授课|讲授|讲学|教书|传授|任.{0,6}教授"
    ),
    "通信往来": re.compile(
        r"(?:[致寄复奉去来接]函(?!谷)|[致寄复奉去接回收写来]信|"
        r"书信|通信|信札|书简|与[^，。；]{1,8}书[：:])"
    ),
    "展览社集": re.compile(
        r"展览|画展|个展|联展|参展|展出|展会|社集|雅集|画会|陈列会"
    ),
    "出版编辑": re.compile(
        r"出版|编辑|主编|刊行|刊印|刊登|发表|发行|付梓|编印"
    ),
    "收藏鉴定": re.compile(
        r"收藏|鉴定|鉴赏|鉴藏|鉴别|藏品|珍藏"
    ),
    "画论笔墨": re.compile(
        r"画论|论画|画理|画法|笔墨|用笔|用墨|积墨|五笔七墨"
    ),
}

# Directed negative distractors: an event containing only these cues and no
# independent support must never carry the corresponding theme.
DIRECTED_NEGATIVES = {
    "革命政治": re.compile(r"民国|《民国史》"),
    "教学育人": re.compile(r"学校|学堂|学院|学生"),
    "通信往来": re.compile(r"石函|百函|函谷"),
    "展览社集": re.compile(
        r"(?:他人|友人|张三|某人|闻悉|听说).{0,16}"
        r"(?:举办|举行|主办|参加).{0,10}(?:画展|展览|雅集)"
    ),
    "出版编辑": re.compile(r"杂志|报纸|刊物|丛书"),
    "收藏鉴定": re.compile(r"收藏家|西藏|宝藏"),
    "画论笔墨": re.compile(r"意境|笔墨纸砚|笔意"),
}

PRIOR_PATTERNS = {
    "佛禅意境": re.compile(
        r"佛教|佛法|佛学|佛画|礼佛|供佛|参禅|禅宗|禅意|禅境|禅定|"
        r"禅林|禅寺|禅师|居士|般若|菩提|涅槃|释迦|寺庙|寺院|僧人|高僧"
    ),
    "诗文唱和": re.compile(
        r"唱和|酬唱|赋诗|作诗|题诗|赠诗|和诗|诗文|诗词|题咏|联句|"
        r"诗稿|诗册|诗集|诗社|诗话|题词"
    ),
    "寿辰贺画": re.compile(
        r"寿辰|祝寿|贺寿|寿诞|大寿|寿屏|寿图|介寿|称觞|寿礼|寿联"
    ),
    "赈灾义卖": re.compile(
        r"赈灾|义卖|赈济|救灾|义展|募赈|助赈|赈款|赈捐|水灾|旱灾|灾民"
    ),
}


def _rate_passes(rate, maximum):
    return rate is not None and rate <= maximum + 1e-12


def theme_quality(root=".", topics=None, interactions=None):
    """Recompute seven theme false positives and the interaction other share.

    ``topics`` and ``interactions`` may supply already loaded output tables
    (a full document or its rows list); they are used for independent
    mutation checks without writing to disk.
    """
    if topics is None or interactions is None:
        loaded_topics, loaded_interactions = load_inputs(root)
        if topics is None:
            topics = loaded_topics
        if interactions is None:
            interactions = loaded_interactions
    rows = _topic_rows(topics)
    interactions_rows = _interaction_rows(interactions)

    issues = []
    contract_issues = []
    seen_events = set()
    for row in rows:
        event_id = row["event_id"]
        if event_id in seen_events:
            contract_issues.append(f"DUPLICATE_EVENT:{event_id}")
        seen_events.add(event_id)
        topics_list = row["topics"]
        if len(set(topics_list)) != len(topics_list):
            contract_issues.append(f"DUPLICATE_TOPIC:{event_id}")
        if "其他" in topics_list and len(topics_list) > 1:
            contract_issues.append(f"TOPIC_OTHER_COEXISTS:{event_id}")
        unknown = [name for name in topics_list if name not in ALL_TOPICS]
        if unknown:
            contract_issues.append(
                f"UNKNOWN_TOPIC:{event_id}:{'/'.join(unknown)}"
            )
    if contract_issues:
        issues.extend(contract_issues[:20])

    themes = {}
    for name in SEVEN_THEMES:
        support = INDEPENDENT_SUPPORT[name]
        negative = DIRECTED_NEGATIVES[name]
        predicted = [row for row in rows if name in row["topics"]]
        false_rows = [
            row for row in predicted if not support.search(row["text"])
        ]
        hit_count = len(predicted)
        fp_count = len(false_rows)
        rate = fp_count / hit_count if hit_count else None
        threshold_ok = hit_count > 0 and _rate_passes(
            rate, FALSE_POSITIVE_RATE_MAX
        )
        if hit_count == 0:
            issues.append(f"ZERO_DENOMINATOR:{name}")
        elif not threshold_ok:
            issues.append(f"FALSE_POSITIVE_RATE_EXCEEDED:{name}")
        directed_rows = [
            row for row in rows
            if negative.search(row["text"]) and not support.search(row["text"])
        ]
        directed_fp = [
            row for row in directed_rows if name in row["topics"]
        ]
        themes[name] = {
            "hits": hit_count,
            "false_positives": fp_count,
            "fp_rate": rate,
            "threshold": FALSE_POSITIVE_RATE_MAX,
            "passed": threshold_ok,
            "false_positive_events": [
                row["event_id"] for row in false_rows[:20]
            ],
            "directed_negatives": len(directed_rows),
            "directed_negative_false_positives": len(directed_fp),
            "directed_negative_events": [
                row["event_id"] for row in directed_fp[:20]
            ],
        }

    type_counts = Counter(row["type"] for row in interactions_rows)
    total_interactions = len(interactions_rows)
    other_count = type_counts.get("其他", 0)
    other_ratio = (
        other_count / total_interactions if total_interactions else None
    )
    other_passed = total_interactions > 0 and _rate_passes(
        other_ratio, OTHER_INTERACTION_RATIO_MAX
    )
    if total_interactions == 0:
        issues.append("ZERO_DENOMINATOR:interactions")
    elif not other_passed:
        issues.append("OTHER_INTERACTION_RATIO_EXCEEDED")
    unknown_types = sorted(
        name for name in type_counts if name not in INTERACTION_TYPES
    )
    if unknown_types:
        issues.append("UNKNOWN_INTERACTION_TYPE:" + "/".join(unknown_types))
    other = {
        "total": total_interactions,
        "other": other_count,
        "other_ratio": other_ratio,
        "threshold": OTHER_INTERACTION_RATIO_MAX,
        "passed": other_passed and not unknown_types,
        "by_type": dict(sorted(type_counts.items())),
    }
    passed = (
        not issues
        and all(item["passed"] for item in themes.values())
        and other["passed"]
    )
    return {
        "passed": passed,
        "ok": passed,
        "themes": themes,
        "other_interactions": other,
        "issues": issues,
        "event_count": len(rows),
        "interaction_count": total_interactions,
        "thresholds": {
            "false_positive_rate_max": FALSE_POSITIVE_RATE_MAX,
            "other_interaction_ratio_max": OTHER_INTERACTION_RATIO_MAX,
        },
    }


def assert_theme_quality(root=".", topics=None, interactions=None):
    """Raise ``AssertionError`` with stable codes when an AC-26 check fails."""
    report = theme_quality(
        root=root, topics=topics, interactions=interactions
    )
    if not report["passed"]:
        codes = ",".join(report["issues"]) or "UNKNOWN"
        raise AssertionError(f"THEME_QUALITY: {codes}")
    return report


def scan_priors(root=".", topics=None, min_frequency=1):
    """Scan real event text for frequent priors missed by the label system."""
    if topics is None:
        topics = _read_json(
            Path(root) / "data/hbh_topics.json", "data/hbh_topics.json"
        )
    rows = _topic_rows(topics)
    if type(min_frequency) is not int or min_frequency < 1:
        raise ThemeQualityError(
            "INVALID_MIN_FREQUENCY", "min_frequency must be a positive int"
        )
    vocabulary = {name for row in rows for name in row["topics"]}
    priors = {}
    issues = []
    for name, pattern in PRIOR_PATTERNS.items():
        candidates = [
            row for row in rows if pattern.search(row["text"])
        ]
        predicted = [
            row for row in rows if name in row["topics"]
        ]
        missed = [
            row for row in candidates if name not in row["topics"]
        ]
        registered = name in vocabulary
        high_frequency = len(candidates) >= min_frequency
        missing_label = high_frequency and not registered
        if missing_label:
            issues.append(f"PRIOR_TOPIC_UNREGISTERED:{name}")
        priors[name] = {
            "pattern": pattern.pattern,
            "candidates": len(candidates),
            "candidate_predicted": len(candidates) - len(missed),
            "predicted": len(predicted),
            "missed": len(missed),
            "missed_rate": (
                len(missed) / len(candidates) if candidates else None
            ),
            "registered": registered,
            "high_frequency": high_frequency,
            "min_frequency": min_frequency,
            "passed": not missing_label,
            "missed_events": [row["event_id"] for row in missed[:20]],
            "predicted_events": [row["event_id"] for row in predicted[:20]],
        }
    passed = not issues
    return {
        "passed": passed,
        "ok": passed,
        "min_frequency": min_frequency,
        "priors": priors,
        "issues": issues,
        "event_count": len(rows),
        "registered_topics": sorted(vocabulary),
    }


def assert_priors(root=".", topics=None, min_frequency=1):
    """Raise ``AssertionError`` when a high-frequency prior lacks a label."""
    report = scan_priors(
        root=root, topics=topics, min_frequency=min_frequency
    )
    if not report["passed"]:
        codes = ",".join(report["issues"]) or "UNKNOWN"
        raise AssertionError(f"PRIOR_SCAN: {codes}")
    return report
