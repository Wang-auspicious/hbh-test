"""REQ-26 / AC-26: blind five-relation scoring and whole-graph coverage audit.

``graph_quality`` merges TP/FP/FN over the five frozen core relations
(WROTE_TO, CREATED, EXHIBITED_AT, MOURNED, GIFTED_ARTWORK) on the fixed
150-event blind sample.  ``audit_coverage`` reports relation direction,
teacher/student biography consistency, missed mourning, self-authored
zero-edge rate, six-kind node isolation and low-valley years on the real
serialized graph.  Missing inputs, unresolved gold and zero denominators for
mandatory thresholds block instead of becoming fabricated scores.
"""

from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from audit.sampling import (
    CORE_MICRO_F1_MIN,
    CORE_RELATIONS,
    EVENT_COUNT,
    evaluate_gold,
    score_core_relations,
)


ROOT = Path(__file__).resolve().parents[1]
NODE_KINDS = (
    "events",
    "persons",
    "places",
    "artworks",
    "concepts",
    "organizations",
)
HBH_SOURCE = "HBH自撰"
OWNER = "黄宾虹"
HBH_ZERO_EDGE_MAX = 0.15
ORG_ISOLATED_MAX = 0
PLACE_ISOLATED_MAX = 0.05
VALLEY_MIN_EVENTS = 10
VALLEY_EDGE_RATIO_MAX = 0.5
DIRECTION_TYPES = ("WROTE_TO", "GIFTED_ARTWORK")
MOURNING_CUE_RE = re.compile(r"追悼|悼念|哀悼|公祭|吊唁|吊祭|祭奠")
TEACHER_RE = re.compile(r"[黄黃][宾賓]虹")
ALIAS_SPLIT_RE = re.compile(r"[\s、，,；;：:]+")


class GraphQualityError(ValueError):
    """Validation error carrying a stable machine-readable code."""

    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


def _canonical(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else "N/A"


def graph_quality(sample, labeling, predictions=None, threshold=CORE_MICRO_F1_MIN):
    """Score the five core relations on a frozen 150-event blind sample.

    TP, FP and FN are registered per relation class first and then summed;
    the mandatory metric is micro-F1 over the merged five classes.  A class
    with no gold and no prediction keeps ``N/A`` plus its raw ``0/0/0``
    counts, while a merged zero denominator blocks the result.
    """
    if threshold < CORE_MICRO_F1_MIN:
        raise GraphQualityError(
            "FROZEN_THRESHOLD_MISMATCH",
            f"threshold cannot be below {CORE_MICRO_F1_MIN}",
        )
    if not isinstance(sample, dict):
        raise GraphQualityError(
            "INVALID_SAMPLE", "sample must be a mapping"
        )
    events = sample.get("events")
    if not isinstance(events, list) or len(events) != EVENT_COUNT:
        raise GraphQualityError(
            "EVENT_COUNT_MISMATCH",
            f"frozen sample must contain {EVENT_COUNT} events",
        )
    report = evaluate_gold(
        sample, labeling, predictions=predictions, threshold=threshold
    )
    core = report["core"]
    merged = {
        "tp": core["tp"],
        "fp": core["fp"],
        "fn": core["fn"],
        "denominator": core["denominator"],
        "micro_f1": core["micro_f1"],
        "threshold": threshold,
    }
    report.update({
        "events": len(events),
        "core_relations": list(CORE_RELATIONS),
        "per_type": core["per_type"],
        "merged": merged,
        "micro_f1": core["micro_f1"],
    })
    return report


def _validate_graph_report(report):
    errors = []
    if not isinstance(report, dict):
        return ["REPORT_NOT_MAPPING"]
    core = report.get("core")
    if not isinstance(core, dict):
        return ["MISSING_CORE"]
    tp, fp, fn = core.get("tp"), core.get("fp"), core.get("fn")
    denom = core.get("denominator")
    micro = core.get("micro_f1")
    for name, value in (("tp", tp), ("fp", fp), ("fn", fn),
                        ("denominator", denom)):
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            errors.append(f"INVALID_CORE_{name.upper()}")
    if errors:
        return errors
    if denom != 2 * tp + fp + fn:
        errors.append("DENOMINATOR_MISMATCH")
    expected_micro = (2 * tp) / denom if denom else None
    if expected_micro is None:
        if micro is not None:
            errors.append("ZERO_DENOMINATOR_MUST_BE_NA")
    elif not _number(micro) or abs(micro - expected_micro) > 1e-12:
        errors.append("MICRO_F1_MISMATCH")

    threshold = report.get("threshold", CORE_MICRO_F1_MIN)
    if not _number(threshold) or threshold < CORE_MICRO_F1_MIN:
        errors.append("FROZEN_THRESHOLD_MISMATCH")

    per_type = core.get("per_type")
    if not isinstance(per_type, dict) or set(per_type) != set(CORE_RELATIONS):
        errors.append("PER_TYPE_KEYS_MISMATCH")
    else:
        sums = {"tp": 0, "fp": 0, "fn": 0}
        for rel_type in CORE_RELATIONS:
            row = per_type.get(rel_type)
            if not isinstance(row, dict):
                errors.append(f"INVALID_CLASS_{rel_type}")
                continue
            c_tp, c_fp, c_fn = row.get("tp"), row.get("fp"), row.get("fn")
            if any(not isinstance(v, int) or isinstance(v, bool) or v < 0
                   for v in (c_tp, c_fp, c_fn)):
                errors.append(f"INVALID_CLASS_COUNTS_{rel_type}")
                continue
            sums["tp"] += c_tp
            sums["fp"] += c_fp
            sums["fn"] += c_fn
            expected_precision = _ratio(c_tp, c_tp + c_fp)
            expected_recall = _ratio(c_tp, c_tp + c_fn)
            expected_f1 = _ratio(2 * c_tp, 2 * c_tp + c_fp + c_fn)
            for field, expected in (
                ("precision", expected_precision),
                ("recall", expected_recall),
                ("f1", expected_f1),
            ):
                actual = row.get(field)
                if isinstance(expected, str):
                    if actual != expected:
                        errors.append(
                            f"CLASS_{rel_type}_{field.upper()}_MISMATCH"
                        )
                elif not _number(actual) or abs(actual - expected) > 1e-12:
                    errors.append(
                        f"CLASS_{rel_type}_{field.upper()}_MISMATCH"
                    )
        if sums != {"tp": tp, "fp": fp, "fn": fn}:
            errors.append("MERGED_COUNTS_MISMATCH")

    blocked = report.get("blocked_items")
    if not isinstance(blocked, list):
        errors.append("MISSING_BLOCKED_ITEMS")
    else:
        if denom == 0 and "CORE_MICRO_F1_ZERO_DENOMINATOR" not in blocked:
            errors.append("ZERO_DENOMINATOR_NOT_BLOCKED")
        if (denom > 0 and expected_micro < threshold
                and "CORE_MICRO_F1_BELOW_THRESHOLD" not in blocked):
            errors.append("BELOW_THRESHOLD_NOT_BLOCKED")
        if report.get("passed") is True and blocked:
            errors.append("PASSED_WITH_BLOCKED_ITEMS")
        if report.get("passed") is False and not blocked:
            errors.append("BLOCKED_WITHOUT_REASON")
        if denom > 0 and expected_micro >= threshold:
            unexpected = [
                code for code in blocked
                if code in (
                    "CORE_MICRO_F1_ZERO_DENOMINATOR",
                    "CORE_MICRO_F1_BELOW_THRESHOLD",
                )
            ]
            if unexpected:
                errors.append("THRESHOLD_BLOCK_MISMATCH")
    return errors


def assert_graph_quality(report):
    """Independently validate the report invariants and require AC-26 pass."""
    errors = _validate_graph_report(report)
    if errors:
        raise AssertionError("GRAPH_QUALITY_INVALID: " + ",".join(errors))
    if report.get("passed") is not True:
        codes = report.get("blocked_items") or ["UNKNOWN_BLOCK"]
        raise AssertionError("GRAPH_QUALITY_BLOCKED: " + ",".join(codes))
    return True


def _read_json(path, rel):
    path = Path(path)
    if not path.is_file():
        raise GraphQualityError("MISSING_INPUT", f"missing file: {rel}")
    raw = path.read_bytes()
    if not raw.strip():
        raise GraphQualityError("EMPTY_INPUT", f"empty file: {rel}")
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GraphQualityError(
            "UNREADABLE_INPUT", f"{rel}: {exc}"
        ) from exc


def _outputs(value, key):
    if isinstance(value, dict) and "outputs" in value:
        value = value["outputs"]
    if isinstance(value, dict):
        if key in value:
            rows = value[key]
        else:
            rows = value
    else:
        rows = value
    if not isinstance(rows, (list, dict)):
        raise GraphQualityError(
            "INVALID_TABLE", f"table {key} is not a list or mapping"
        )
    if isinstance(rows, dict):
        if key in rows:
            rows = rows[key]
        else:
            raise GraphQualityError(
                "INVALID_TABLE", f"table {key} is missing"
            )
    if not isinstance(rows, list):
        raise GraphQualityError(
            "INVALID_TABLE", f"table {key} is not a list"
        )
    return rows


def _load_coverage_tables(
        root, graph=None, events=None, persons=None,
        interactions=None, creations=None):
    base = Path(root) if isinstance(root, (str, Path)) else Path(ROOT)
    if graph is None:
        graph = _read_json(
            base / "data/hbh_knowledge_graph.json",
            "data/hbh_knowledge_graph.json",
        )
    if events is None:
        events = _read_json(
            base / "data/hbh_events_raw.json",
            "data/hbh_events_raw.json",
        )
    if persons is None:
        persons = _read_json(
            base / "data/hbh_persons.json", "data/hbh_persons.json"
        )
    if interactions is None:
        interactions = _read_json(
            base / "data/hbh_interactions.json",
            "data/hbh_interactions.json",
        )
    if creations is None:
        creations = _read_json(
            base / "data/hbh_creations.json", "data/hbh_creations.json"
        )
    return {
        "nodes": _outputs(graph, "nodes"),
        "edges": _outputs(graph, "edges"),
        "events": _outputs(events, "events"),
        "persons": _outputs(persons, "persons"),
        "interactions": _outputs(interactions, "interactions"),
        "creations": _outputs(creations, "creations"),
    }


def _person_names(rows, node):
    names = []
    if isinstance(node, dict):
        label = node.get("label")
        if isinstance(label, str) and label.strip():
            names.append(label.strip())
        for key in ("standard_name", "name", "aliases", "alias"):
            value = node.get(key)
            if isinstance(value, str):
                names.extend(ALIAS_SPLIT_RE.split(value))
            elif isinstance(value, list):
                names.extend(
                    str(item) for item in value if isinstance(item, str)
                )
        props = node.get("properties")
        if isinstance(props, dict):
            for key in ("aliases", "alias", "standard_name"):
                value = props.get(key)
                if isinstance(value, str):
                    names.extend(ALIAS_SPLIT_RE.split(value))
                elif isinstance(value, list):
                    names.extend(
                        str(item) for item in value if isinstance(item, str)
                    )
    if isinstance(rows, dict):
        row = rows.get(node.get("id")) if isinstance(node, dict) else None
        if row and row is not node:
            for key in ("standard_name", "name", "aliases", "alias"):
                value = row.get(key)
                if isinstance(value, str):
                    names.extend(ALIAS_SPLIT_RE.split(value))
                elif isinstance(value, list):
                    names.extend(
                        str(item) for item in value if isinstance(item, str)
                    )
    result = []
    seen = set()
    for name in names:
        name = name.strip()
        if len(name) >= 2 and name not in seen:
            seen.add(name)
            result.append(name)
    return result


def _direction_report(edges, persons_by_id, interactions, creations, events_by_id):
    interaction_rows = defaultdict(list)
    for row in interactions:
        if isinstance(row, dict) and row.get("type") == "通信":
            interaction_rows[row.get("event_id")].append(row)
    creation_rows = defaultdict(list)
    for row in creations:
        if isinstance(row, dict):
            creation_rows[row.get("event_id")].append(row)
    events_by_id = events_by_id or {}

    report = {}
    for rel_type in DIRECTION_TYPES:
        rel_edges = [e for e in edges if e.get("type") == rel_type]
        correct = []
        mismatches = []
        for edge in rel_edges:
            event_id = edge.get("event_id")
            source = edge.get("source")
            target = edge.get("target")
            ok = False
            detail = {}
            if rel_type == "WROTE_TO":
                rows = interaction_rows.get(event_id, [])
                forward = any(
                    row.get("actor_id") == source
                    and row.get("recipient_id") == target
                    for row in rows
                )
                reverse = any(
                    row.get("actor_id") == target
                    and row.get("recipient_id") == source
                    for row in rows
                )
                ok = forward and not reverse
                detail = {
                    "expected": sorted({
                        f"{row.get('actor_id')}->{row.get('recipient_id')}"
                        for row in rows
                    }),
                    "reverse_fact": reverse,
                }
            else:
                work_id = (edge.get("properties") or {}).get("artwork_id")
                rows = creation_rows.get(event_id, [])
                event = events_by_id.get(event_id) or {}
                text = event.get("text") or ""
                names = _person_names(
                    persons_by_id, persons_by_id.get(target, {})
                )
                forward = False
                for row in rows:
                    if work_id is not None and row.get("artwork_id") != work_id:
                        continue
                    if row.get("creator_id") != source:
                        continue
                    title = row.get("title")
                    if not isinstance(title, str) or not title:
                        continue
                    for name in names:
                        pattern = (
                            re.escape("《" + title + "》")
                            + r"[^。；]{0,30}?赠[^。；]{0,6}?"
                            + re.escape(name)
                        )
                        if re.search(pattern, text):
                            forward = True
                            break
                    if forward:
                        break
                ok = forward
                detail = {
                    "creator_facts": sorted({
                        f"{row.get('creator_id')}:{row.get('artwork_id')}"
                        for row in rows
                    }),
                    "target_names": names,
                }
            record = {
                "edge_id": edge.get("id"),
                "event_id": event_id,
                "source": source,
                "target": target,
                **detail,
            }
            if ok:
                correct.append(record)
            else:
                mismatches.append(record)
        report[rel_type] = {
            "total": len(rel_edges),
            "correct": len(correct),
            "accuracy": _ratio(len(correct), len(rel_edges)),
            "mismatches": mismatches,
        }
    return report


def _taught_report(edges, persons_by_id):
    taught = [e for e in edges if e.get("type") == "TAUGHT"]
    consistent = 0
    mismatches = []
    for edge in taught:
        target = edge.get("target")
        source = edge.get("source")
        person = persons_by_id.get(target) or {}
        props = person.get("properties") or {}
        snippets = props.get("bio_snippets")
        if snippets is None:
            snippets = person.get("bio_snippets")
        if isinstance(snippets, str):
            snippets = [snippets]
        if not isinstance(snippets, list):
            snippets = []
        bio = " ".join(str(item) for item in snippets if isinstance(item, str))
        names = _person_names(persons_by_id, person)
        teacher_names = _person_names(
            persons_by_id, persons_by_id.get(source, {})
        )
        student_named = any(name in bio for name in names)
        teacher_named = bool(TEACHER_RE.search(bio)) or any(
            name in bio for name in teacher_names
        )
        ok = student_named and teacher_named
        if ok:
            consistent += 1
        else:
            mismatches.append({
                "edge_id": edge.get("id"),
                "source": source,
                "target": target,
                "student_named": student_named,
                "teacher_named": teacher_named,
                "bio_length": len(bio),
            })
    return {
        "total": len(taught),
        "consistent": consistent,
        "rate": _ratio(consistent, len(taught)),
        "mismatches": mismatches,
    }


def _mourning_report(edges, events, person_nodes, persons_by_id):
    mourn_pairs = {
        (edge.get("event_id"), edge.get("target"))
        for edge in edges if edge.get("type") == "MOURNED"
    }
    candidates = set()
    for event in events:
        text = event.get("text")
        if not isinstance(text, str) or not MOURNING_CUE_RE.search(text):
            continue
        event_id = event.get("event_id")
        for node in person_nodes:
            person_id = node.get("id")
            if person_id == OWNER:
                continue
            names = _person_names(persons_by_id, node)
            matched = False
            for name in names:
                if name not in text:
                    continue
                escaped = re.escape(name)
                patterns = (
                    rf"(?:为|追悼|悼念|公祭|吊唁|祭奠){escaped}",
                    rf"{escaped}(?:先生|女士|烈士)?(?:追悼|悼念|公祭)",
                    rf"{escaped}[^。；]{{0,40}}(?:追悼大会|追悼会|举行追悼)",
                )
                if any(re.search(pattern, text) for pattern in patterns):
                    matched = True
                    break
            if matched:
                candidates.add((event_id, person_id))
    missed = sorted(
        (
            {"event_id": event_id, "target": target}
            for event_id, target in candidates - mourn_pairs
        ),
        key=_canonical,
    )
    missed_by_target = Counter(item["target"] for item in missed)
    return {
        "edges": len(mourn_pairs),
        "candidates": len(candidates),
        "missed": missed,
        "missed_count": len(missed),
        "missed_by_target": dict(sorted(missed_by_target.items())),
    }


def _self_authored_zero_edge(events, edges):
    edge_events = {edge.get("event_id") for edge in edges}
    hbh_events = [
        event for event in events
        if isinstance(event, dict)
        and event.get("source_type") == HBH_SOURCE
    ]
    zero_ids = [
        event.get("event_id") for event in hbh_events
        if event.get("event_id") not in edge_events
    ]
    total = len(hbh_events)
    zero = len(zero_ids)
    return {
        "total": total,
        "zero_edge": zero,
        "rate": _ratio(zero, total),
        "zero_edge_event_ids": zero_ids,
    }


def _isolation_report(nodes, edges):
    incident = set()
    for edge in edges:
        incident.add(edge.get("source"))
        incident.add(edge.get("target"))
    report = {}
    for kind in NODE_KINDS:
        kind_nodes = [node for node in nodes if node.get("kind") == kind]
        isolated = [
            node.get("id") for node in kind_nodes
            if node.get("id") not in incident
        ]
        total = len(kind_nodes)
        count = len(isolated)
        report[kind] = {
            "total": total,
            "isolated": count,
            "rate": _ratio(count, total),
            "isolated_ids": isolated,
        }
    return report


def _valley_report(events, edges, explanations):
    explanations = explanations or {}
    event_counts = Counter()
    for event in events:
        year = event.get("year")
        if isinstance(year, int) and not isinstance(year, bool):
            event_counts[year] += 1
    edge_counts = Counter()
    seen_edges = set()
    for edge in edges:
        edge_id = edge.get("id")
        if edge_id in seen_edges:
            continue
        seen_edges.add(edge_id)
        year = edge.get("year")
        if isinstance(year, int) and not isinstance(year, bool):
            edge_counts[year] += 1
    valleys = []
    for year in sorted(event_counts):
        count = event_counts[year]
        if count < VALLEY_MIN_EVENTS:
            continue
        edge_count = edge_counts.get(year, 0)
        ratio = edge_count / count
        if ratio >= VALLEY_EDGE_RATIO_MAX:
            continue
        explanation = explanations.get(year)
        if explanation is None:
            explanation = explanations.get(str(year))
        if isinstance(explanation, str):
            explanation = explanation.strip()
        else:
            explanation = ""
        valleys.append({
            "year": year,
            "events": count,
            "edges": edge_count,
            "edge_per_event": ratio,
            "explanation": explanation or None,
            "explained": bool(explanation),
        })
    return valleys


def _coverage_blocked(report):
    blocked = []
    hbh = report.get("hbh_zero_edge") or {}
    total = hbh.get("total", 0)
    rate = hbh.get("rate")
    if total == 0:
        blocked.append("HBH_ZERO_EDGE_ZERO_DENOMINATOR")
    elif _number(rate) and rate > HBH_ZERO_EDGE_MAX:
        blocked.append("HBH_ZERO_EDGE_ABOVE_15")
    iso = report.get("isolation") or {}
    org = iso.get("organizations") or {}
    if org.get("total", 0) == 0:
        blocked.append("ORGANIZATIONS_ISOLATED_ZERO_DENOMINATOR")
    elif org.get("isolated", 0) > ORG_ISOLATED_MAX:
        blocked.append("ORGANIZATIONS_ISOLATED_NONZERO")
    places = iso.get("places") or {}
    if places.get("total", 0) == 0:
        blocked.append("PLACES_ISOLATED_ZERO_DENOMINATOR")
    elif _number(places.get("rate")) and places["rate"] > PLACE_ISOLATED_MAX:
        blocked.append("PLACES_ISOLATED_ABOVE_5")
    unexplained = [
        row.get("year") for row in report.get("valleys", [])
        if not row.get("explained")
    ]
    if unexplained:
        blocked.append("VALLEY_EXPLANATION_MISSING")
    return sorted(blocked)


def audit_coverage(
        root=".", graph=None, events=None, persons=None,
        interactions=None, creations=None, explanations=None):
    """Audit direction, isolation, missed mourning and valley coverage.

    The result is derived only from the serialized graph and source tables;
    mandatory thresholds with a zero denominator and valleys lacking an
    explicit historical explanation are blocked rather than passed.
    """
    tables = _load_coverage_tables(
        root,
        graph=graph,
        events=events,
        persons=persons,
        interactions=interactions,
        creations=creations,
    )
    nodes = tables["nodes"]
    edges = tables["edges"]
    event_rows = tables["events"]
    person_rows = tables["persons"]
    events_by_id = {
        event.get("event_id"): event for event in event_rows
        if isinstance(event, dict)
    }
    persons_by_id = {
        row.get("person_id"): row for row in person_rows
        if isinstance(row, dict)
    }
    person_nodes = [node for node in nodes if node.get("kind") == "persons"]
    for node in person_nodes:
        person_id = node.get("id")
        if person_id not in persons_by_id and node.get("kind") == "persons":
            persons_by_id[person_id] = {
                "person_id": person_id,
                "standard_name": node.get("label"),
                "aliases": (node.get("properties") or {}).get("aliases", []),
            }

    direction = _direction_report(
        edges, persons_by_id, tables["interactions"],
        tables["creations"], events_by_id,
    )
    taught = _taught_report(edges, persons_by_id)
    mourning = _mourning_report(
        edges, event_rows, person_nodes, persons_by_id
    )
    hbh_zero = _self_authored_zero_edge(event_rows, edges)
    isolation = _isolation_report(nodes, edges)
    valleys = _valley_report(event_rows, edges, explanations)
    report = {
        "direction": direction,
        "taught": taught,
        "mourning": mourning,
        "hbh_zero_edge": hbh_zero,
        "isolation": isolation,
        "valleys": valleys,
        "unexplained_valleys": [
            row["year"] for row in valleys if not row["explained"]
        ],
        "counts": {
            "nodes": len(nodes),
            "edges": len(edges),
            "events": len(event_rows),
        },
        "thresholds": {
            "hbh_zero_edge_max": HBH_ZERO_EDGE_MAX,
            "organization_isolated_max": ORG_ISOLATED_MAX,
            "place_isolated_max": PLACE_ISOLATED_MAX,
            "valley_min_events": VALLEY_MIN_EVENTS,
            "valley_edge_ratio_max": VALLEY_EDGE_RATIO_MAX,
        },
    }
    blocked = _coverage_blocked(report)
    report["blocked_items"] = blocked
    report["issues"] = list(blocked)
    report["blocked"] = bool(blocked)
    report["passed"] = not blocked
    return report


def _validate_coverage_report(report):
    errors = []
    if not isinstance(report, dict):
        return ["REPORT_NOT_MAPPING"]
    for key in ("direction", "taught", "mourning", "hbh_zero_edge",
                "isolation", "valleys"):
        if key not in report:
            errors.append(f"MISSING_{key.upper()}")
    if errors:
        return errors
    hbh = report["hbh_zero_edge"]
    total = hbh.get("total")
    zero = hbh.get("zero_edge")
    if not isinstance(total, int) or not isinstance(zero, int):
        errors.append("INVALID_HBH_COUNTS")
    else:
        if zero < 0 or total < 0 or zero > total:
            errors.append("INVALID_HBH_COUNTS")
        elif hbh.get("rate") != _ratio(zero, total):
            errors.append("HBH_RATE_MISMATCH")
    isolation = report["isolation"]
    if not isinstance(isolation, dict):
        errors.append("INVALID_ISOLATION")
    else:
        for kind in NODE_KINDS:
            row = isolation.get(kind)
            if not isinstance(row, dict):
                errors.append(f"MISSING_ISOLATION_{kind.upper()}")
                continue
            kind_total = row.get("total")
            kind_iso = row.get("isolated")
            if (not isinstance(kind_total, int) or not isinstance(kind_iso, int)
                    or kind_total < 0 or kind_iso < 0 or kind_iso > kind_total):
                errors.append(f"INVALID_ISOLATION_COUNTS_{kind.upper()}")
            elif row.get("rate") != _ratio(kind_iso, kind_total):
                errors.append(f"ISOLATION_RATE_MISMATCH_{kind.upper()}")
    for rel_type in DIRECTION_TYPES:
        row = (report["direction"] or {}).get(rel_type)
        if not isinstance(row, dict):
            errors.append(f"MISSING_DIRECTION_{rel_type}")
            continue
        d_total = row.get("total")
        d_correct = row.get("correct")
        if (not isinstance(d_total, int) or not isinstance(d_correct, int)
                or d_total < 0 or d_correct < 0 or d_correct > d_total):
            errors.append(f"INVALID_DIRECTION_COUNTS_{rel_type}")
        elif row.get("accuracy") != _ratio(d_correct, d_total):
            errors.append(f"DIRECTION_ACCURACY_MISMATCH_{rel_type}")
    taught = report["taught"]
    if not isinstance(taught, dict):
        errors.append("INVALID_TAUGHT")
    else:
        t_total = taught.get("total")
        t_ok = taught.get("consistent")
        if (not isinstance(t_total, int) or not isinstance(t_ok, int)
                or t_total < 0 or t_ok < 0 or t_ok > t_total):
            errors.append("INVALID_TAUGHT_COUNTS")
        elif taught.get("rate") != _ratio(t_ok, t_total):
            errors.append("TAUGHT_RATE_MISMATCH")
    valleys = report["valleys"]
    if not isinstance(valleys, list):
        errors.append("INVALID_VALLEYS")
    else:
        for row in valleys:
            if not isinstance(row, dict):
                errors.append("INVALID_VALLEY_ROW")
                continue
            events_count = row.get("events")
            edges_count = row.get("edges")
            if (not isinstance(events_count, int) or not isinstance(edges_count, int)
                    or events_count < VALLEY_MIN_EVENTS or edges_count < 0):
                errors.append("INVALID_VALLEY_COUNTS")
                continue
            ratio = edges_count / events_count
            if not _number(row.get("edge_per_event")) or abs(
                    row["edge_per_event"] - ratio) > 1e-12:
                errors.append("VALLEY_RATIO_MISMATCH")
            if ratio >= VALLEY_EDGE_RATIO_MAX:
                errors.append("VALLEY_NOT_BELOW_THRESHOLD")
            explanation = row.get("explanation")
            explained = bool(isinstance(explanation, str) and explanation.strip())
            if row.get("explained") is not explained:
                errors.append("VALLEY_EXPLAINED_FLAG_MISMATCH")

    expected_blocked = _coverage_blocked(report)
    blocked = report.get("blocked_items")
    if not isinstance(blocked, list):
        errors.append("MISSING_BLOCKED_ITEMS")
    else:
        if sorted(blocked) != expected_blocked:
            errors.append("BLOCKED_ITEMS_MISMATCH")
        if report.get("passed") is True and expected_blocked:
            errors.append("PASSED_WITH_BLOCKED_ITEMS")
        if report.get("passed") is False and not expected_blocked:
            errors.append("BLOCKED_WITHOUT_REASON")
    return errors


def assert_coverage(report):
    """Independently validate a coverage report and require every gate pass."""
    errors = _validate_coverage_report(report)
    if errors:
        raise AssertionError("COVERAGE_INVALID: " + ",".join(errors))
    if report.get("passed") is not True:
        codes = report.get("blocked_items") or ["UNKNOWN_BLOCK"]
        raise AssertionError("COVERAGE_BLOCKED: " + ",".join(codes))
    return True


def score_graph_relations(gold_relations, predicted_relations):
    """Expose merged five-class scoring without a frozen-sample wrapper."""
    return score_core_relations(gold_relations, predicted_relations)


evaluate_graph_quality = graph_quality
assert_quality = assert_graph_quality
