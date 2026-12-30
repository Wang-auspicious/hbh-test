"""REQ-25 / AC-25: ten-group zero-violation integrity audit.

All counts are computed from the serialized tables under a project root.  A
missing file, an unreadable file or an empty main table is reported as a
violation rather than silently contributing zero.  ``check_integrity`` returns
the full report; ``assert_integrity`` raises ``AssertionError`` when any single
item is non-zero.
"""

from collections import Counter, defaultdict
from functools import lru_cache
import json
from pathlib import Path
import re


SCHOLAR_SOURCES = frozenset(
    "王伯敏 黄警吾 汪世清 王中秀 卞孝萱 石谷风".split()
)
SCENIC_ONLY = frozenset(
    "黄山 泰山 峨眉山 青城山 九华山 南岳 武夷山 雁荡山 漓江 嘉陵江 富春江 天台山".split()
)
DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
HEADER_RE = re.compile(
    r"^公元\s*(\d{4})\s*年[^：:，。“”「」\r\n]{0,24}?"
    r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]\s*"
    r"[一二三四五六七八九十]+岁$"
)
URL_RE = re.compile(r"(?:https?|ftp)://[^\s<>\"']+")
QUESTION_RUN_RE = re.compile(r"\?\?+")
REVOLUTION_RE = re.compile(r"革命|政治|起义|同盟会|抗战|抗日|党派|维新|辛亥革命")
COMMUNICATION_RE = re.compile(
    r"[致寄复奉去来接]函(?!谷)|[致寄复奉去接收写]信|书信|通信|信札|书简|"
    r"与[^，。；]{1,8}书："
)
EDGE_TARGET_KIND = {
    "CREATED": "artworks",
    "MENTIONS_CONCEPT": "concepts",
    "WROTE_TO": "persons",
    "TRAVELED_TO": "places",
    "INVOLVES_ORG": "organizations",
    "EXHIBITED_AT": "organizations",
    "GIFTED_ARTWORK": "persons",
    "MOURNED": "persons",
    "TAUGHT": "persons",
}
SOCIAL_EDGES = frozenset(("WROTE_TO", "TAUGHT", "GIFTED_ARTWORK", "MOURNED"))
TEXT_SUFFIXES = frozenset((".json", ".js", ".txt", ".html"))

ITEMS = {
    "G01": [
        ("G01.bom", "BOM"),
        ("G01.replacement_char", "U+FFFD"),
        ("G01.non_url_double_question", "non-URL ?? runs"),
    ],
    "G02": [
        ("G02.year_regression", "year regression"),
        ("G02.heading_body_merged", "body swallowed as year header"),
        ("G02.year_out_of_range", "year outside 1865..1955"),
    ],
    "G03": [
        ("G03.event_set_mismatch", "event_id set symmetric difference"),
        ("G03.duplicate_event_id", "duplicate event_id"),
        ("G03.source_type_mismatch", "cross-file source_type mismatch"),
    ],
    "G04": [
        ("G04.locations_bad_event_fk", "locations bad event_id FK"),
        ("G04.interactions_bad_event_fk", "interactions bad event_id FK"),
        ("G04.creations_bad_event_fk", "creations bad event_id FK"),
        ("G04.graph_edges_bad_event_fk", "graph edges bad event_id FK"),
    ],
    "G05": [
        ("G05.alias_collision", "alias maps to multiple standard names"),
        ("G05.duplicate_standard_name", "duplicate person standard_name"),
        ("G05.first_after_last", "first_mention > last_mention"),
    ],
    "G06": [
        ("G06.scholar_interaction", "scholar source in interactions"),
        ("G06.scholar_social_edge", "scholar source in social graph edge"),
        ("G06.cross_generation_interaction", "interaction year < birth_year - 2"),
    ],
    "G07": [
        ("G07.lat_out_of_range", "latitude outside [18, 53]"),
        ("G07.lng_out_of_range", "longitude outside [73, 135]"),
        ("G07.scenic_residence", "scenic-only place marked residence"),
        ("G07.residence_overlap", "same-place interval overlap"),
        ("G07.invalid_date", "date format violation"),
    ],
    "G08": [
        ("G08.topic_other_coexist", "specific topic coexists with 其他"),
        ("G08.other_health_topic", "health topic for non-self/non-direct person"),
        ("G08.republic_mis_trigger", "revolution/politics triggered only by 民国"),
        ("G08.comm_baihan", "communication mis-triggered by 百函"),
        ("G08.comm_shihan", "communication mis-triggered by 石函"),
        ("G08.comm_hangu", "communication mis-triggered by 函谷"),
    ],
    "G09": [
        ("G09.emotion_non_hbh", "emotion edge on non-confirmed non-HBH event"),
        ("G09.single_char_emotion", "single-character high-noise emotion trigger"),
    ],
    "G10": [
        ("G10.duplicate_edge", "duplicate (source,target,type,event_id) edge"),
        ("G10.dangling_source", "dangling edge source"),
        ("G10.dangling_target", "dangling edge target"),
        ("G10.empty_endpoint", "empty string endpoint"),
        ("G10.mixed_target_type", "edge target node kind mismatch"),
        ("G10.unsupported_relation", "relation without valid evidence/support"),
    ],
}


class MissingInput(Exception):
    """Required input file/table is absent or empty."""


@lru_cache(maxsize=32)
def _read_json_path(path_text, mtime_ns, size):
    path = Path(path_text)
    raw = path.read_bytes()
    if not raw.strip():
        raise ValueError("empty file")
    return json.loads(raw.decode("utf-8"))


def _load(root, rel, overrides=None):
    if overrides is not None and rel in overrides:
        data = overrides[rel]
        if data is None:
            raise MissingInput(f"override marks missing: {rel}")
        return data
    path = Path(root) / rel
    if not path.is_file():
        raise MissingInput(f"missing file: {rel}")
    try:
        stat = path.stat()
        data = _read_json_path(str(path.resolve()), stat.st_mtime_ns, stat.st_size)
    except Exception as exc:
        raise MissingInput(f"unreadable file {rel}: {exc}") from exc
    if data is None:
        raise MissingInput(f"null JSON: {rel}")
    return data


def _outputs(data, rel):
    if not isinstance(data, dict) or not isinstance(data.get("outputs"), dict):
        raise MissingInput(f"missing outputs object: {rel}")
    return data["outputs"]


def _rows(data, rel, key):
    rows = _outputs(data, rel).get(key)
    if not isinstance(rows, list) or not rows:
        raise MissingInput(f"empty or missing table {key}: {rel}")
    return rows


def _text(value, limit=240):
    if isinstance(value, str):
        return value[:limit]
    try:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))[:limit]
    except (TypeError, ValueError):
        return str(value)[:limit]


def _question_runs(text):
    """Return (offset, run) for ?? runs outside URL query strings."""
    if "??" not in text:
        return []
    chars = list(text)
    for match in URL_RE.finditer(text):
        query = match.group().find("?")
        if query >= 0:
            start = match.start() + query
            for index in range(start, match.end()):
                chars[index] = " "
    masked = "".join(chars)
    return [(m.start(), m.group()) for m in QUESTION_RUN_RE.finditer(masked)]


def _valid_year(value):
    return type(value) is int and 1865 <= value <= 1955


def check_integrity(root=".", overrides=None):
    """Scan G01-G10 and return per-item counts, issues and pass state.

    ``overrides`` maps a project-relative path to an already loaded JSON
    object (or ``None`` to simulate a missing file).  It is intended for
    independent mutation/negative checks and never writes to disk.
    """
    root = Path(root)
    counts = {item: 0 for items in ITEMS.values() for item, _ in items}
    issues = defaultdict(list)
    scanned_files = 0

    def record(item, n, file, key, text, reason=None):
        if not n:
            return
        counts[item] += n
        detail = {"file": str(file), "key": str(key), "text": _text(text)}
        if reason:
            detail["reason"] = reason
        issues[item].append(detail)

    def fail_group(group, file, key, text, reason="missing_or_empty_input"):
        for item, _ in ITEMS[group]:
            record(item, 1, file, key, text, reason)

    # G01: project-wide JSON/JS/TXT/HTML encoding scan.
    for path in sorted(root.rglob("*")):
        if ".git" in path.parts or not path.is_file():
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        scanned_files += 1
        rel = path.relative_to(root).as_posix()
        raw = path.read_bytes()
        # Fast path: all three defects have distinct UTF-8 byte signatures.
        if (b"\xef\xbb\xbf" not in raw and b"\xef\xbf\xbd" not in raw
                and b"??" not in raw):
            continue
        text = raw.decode("utf-8", errors="replace")
        bom_count = text.count("\ufeff")
        if bom_count:
            record("G01.bom", bom_count, rel, "bom", text[:80])
        replacement = text.count("\ufffd")
        if replacement:
            record("G01.replacement_char", replacement, rel, "U+FFFD",
                   text[max(0, text.find("\ufffd") - 20): text.find("\ufffd") + 40])
        for offset, run in _question_runs(text):
            record("G01.non_url_double_question", 1, rel, f"offset:{offset}",
                   text[max(0, offset - 30): offset + len(run) + 30])
    if scanned_files == 0:
        fail_group("G01", root, "files", "no JSON/JS/TXT/HTML files found")

    # G02: chronology years and heading extraction.
    rel = "data/hbh_events_raw.json"
    try:
        raw = _load(root, rel, overrides)
        outputs = _outputs(raw, rel)
        events = outputs.get("events")
        if not isinstance(events, list) or not events:
            raise MissingInput("empty events table")
        headings = outputs.get("headings")
        if not isinstance(headings, list) or not headings:
            raise MissingInput("empty headings table")
    except MissingInput as exc:
        fail_group("G02", rel, "events/headings", str(exc))
    else:
        event_years = [e.get("year") for e in events if isinstance(e, dict)]
        heading_years = [h.get("year") for h in headings if isinstance(h, dict)]
        regressions = 0
        for seq in (event_years, heading_years):
            regressions += sum(
                1 for a, b in zip(seq, seq[1:])
                if type(a) is int and type(b) is int and b < a
            )
        if regressions:
            bad = next(
                (i for seq in (event_years, heading_years)
                 for i, (a, b) in enumerate(zip(seq, seq[1:]))
                 if type(a) is int and type(b) is int and b < a), 0
            )
            record("G02.year_regression", regressions, rel,
                   f"year transition index:{bad}",
                   f"{event_years[max(0,bad-1):bad+2]} / {heading_years[:3]}")
        for heading in headings:
            if not isinstance(heading, dict):
                record("G02.heading_body_merged", 1, rel, "heading", heading,
                       "heading is not an object")
                continue
            text = heading.get("text", "")
            bad = (
                not isinstance(text, str)
                or len(text) > 60
                or bool(re.search(r"[：:，。；！？“”「」]", text))
                or not HEADER_RE.match(text)
            )
            if not bad:
                parsed = int(HEADER_RE.match(text).group(1))
                bad = parsed != heading.get("year")
            if bad:
                record("G02.heading_body_merged", 1, rel,
                       heading.get("para_id", "heading"), text,
                       "heading does not match year-header shape")
        invalid_years = 0
        sample = []
        for kind, rows in (("event", events), ("heading", headings)):
            for row in rows:
                year = row.get("year") if isinstance(row, dict) else None
                if not _valid_year(year):
                    invalid_years += 1
                    if len(sample) < 3:
                        sample.append((kind, row.get("event_id") or row.get("para_id") if isinstance(row, dict) else row,
                                       year, row.get("text", "") if isinstance(row, dict) else row))
        for row in outputs.get("years", []) or []:
            year = row.get("year") if isinstance(row, dict) else None
            if not _valid_year(year):
                invalid_years += 1
                if len(sample) < 3:
                    sample.append(("years", row.get("year") if isinstance(row, dict) else row, year, row))
        if invalid_years:
            record("G02.year_out_of_range", invalid_years, rel,
                   f"invalid-year-count:{invalid_years}", sample)

    # G03: event key-set equality, duplicate keys and cross-file source types.
    rels = {
        "events": "data/hbh_events_raw.json",
        "topics": "data/hbh_topics.json",
        "sources": "data/hbh_source_layer.json",
        "graph": "data/hbh_knowledge_graph.json",
    }
    try:
        events_tbl = _load(root, rels["events"], overrides)
        topics_tbl = _load(root, rels["topics"], overrides)
        sources_tbl = _load(root, rels["sources"], overrides)
        graph_tbl = _load(root, rels["graph"], overrides)
        event_rows = _rows(events_tbl, rels["events"], "events")
        topic_rows = _rows(topics_tbl, rels["topics"], "topics")
        source_rows = _rows(sources_tbl, rels["sources"], "sources")
        graph_nodes = _rows(graph_tbl, rels["graph"], "nodes")
        graph_events = [n for n in graph_nodes if isinstance(n, dict) and n.get("kind") == "events"]
        if not graph_events:
            raise MissingInput("empty graph event nodes")
    except MissingInput as exc:
        fail_group("G03", "data/hbh_events_raw.json|hbh_topics|hbh_source_layer|hbh_knowledge_graph",
                   "event_id", str(exc))
    else:
        event_ids = [r.get("event_id") for r in event_rows]
        topic_ids = [r.get("event_id") for r in topic_rows]
        source_ids = [r.get("event_id") for r in source_rows]
        graph_ids = [r.get("id") for r in graph_events]
        sets = [set(ids) for ids in (event_ids, topic_ids, source_ids, graph_ids)]
        difference = set.union(*sets) - set.intersection(*sets)
        if difference:
            record("G03.event_set_mismatch", len(difference), rels["events"],
                   sorted(difference)[:5], sorted(difference))
        duplicates = sum(len(ids) - len(set(ids))
                         for ids in (event_ids, topic_ids, source_ids, graph_ids))
        if duplicates:
            file_for = next(
                rels[name] for name, ids in
                (("events", event_ids), ("topics", topic_ids),
                 ("sources", source_ids), ("graph", graph_ids))
                if len(ids) != len(set(ids))
            )
            dup = next((x for x in set(event_ids + topic_ids + source_ids + graph_ids)
                        if max(event_ids.count(x), topic_ids.count(x),
                               source_ids.count(x), graph_ids.count(x)) > 1), None)
            record("G03.duplicate_event_id", duplicates, file_for, dup, dup)
        event_types = {r.get("event_id"): r.get("source_type") for r in event_rows}
        topic_types = {r.get("event_id"): r.get("source_type") for r in topic_rows}
        source_types = {r.get("event_id"): r.get("source_type") for r in source_rows}
        graph_types = {
            n.get("id"): (n.get("source_type")
                          if n.get("source_type") is not None
                          else n.get("properties", {}).get("source_type"))
            for n in graph_events
        }
        common = set(event_types) & set(topic_types) & set(source_types) & set(graph_types)
        mismatches = []
        for eid in common:
            values = {event_types[eid], topic_types[eid], source_types[eid], graph_types[eid]}
            if len(values) > 1:
                mismatches.append((eid, sorted(map(str, values))))
        if mismatches:
            record("G03.source_type_mismatch", len(mismatches), rels["events"],
                   mismatches[0][0], mismatches[:5])

    # G04: event foreign keys from locations, interactions, creations and graph.
    rels = {
        "events": "data/hbh_events_raw.json",
        "locations": "data/hbh_locations.json",
        "interactions": "data/hbh_interactions.json",
        "creations": "data/hbh_creations.json",
        "graph": "data/hbh_knowledge_graph.json",
    }
    try:
        event_rows = _rows(_load(root, rels["events"], overrides), rels["events"], "events")
        location_rows = _rows(_load(root, rels["locations"], overrides), rels["locations"], "locations")
        interaction_rows = _rows(_load(root, rels["interactions"], overrides), rels["interactions"], "interactions")
        creation_rows = _rows(_load(root, rels["creations"], overrides), rels["creations"], "creations")
        edge_rows = _rows(_load(root, rels["graph"], overrides), rels["graph"], "edges")
        event_index = {r.get("event_id"): r for r in event_rows}
    except MissingInput as exc:
        fail_group("G04", "data/*.json", "event_id", str(exc))
    else:
        for item, file, rows in (
            ("G04.locations_bad_event_fk", rels["locations"], location_rows),
            ("G04.interactions_bad_event_fk", rels["interactions"], interaction_rows),
            ("G04.creations_bad_event_fk", rels["creations"], creation_rows),
            ("G04.graph_edges_bad_event_fk", rels["graph"], edge_rows),
        ):
            bad = [r for r in rows if r.get("event_id") not in event_index]
            if bad:
                first = bad[0]
                text = event_index.get(first.get("event_id"), {}).get("text", _text(first))
                record(item, len(bad), file, first.get("event_id"), text,
                       "event_id missing from hbh_events_raw")

    # G05: alias collisions, person standard_name duplicates, mention order.
    rels = {"aliases": "data/alias_map.json", "persons": "data/hbh_persons.json"}
    try:
        alias_rows = _rows(_load(root, rels["aliases"], overrides), rels["aliases"], "aliases")
        person_rows = _rows(_load(root, rels["persons"], overrides), rels["persons"], "persons")
    except MissingInput as exc:
        fail_group("G05", "data/alias_map.json|hbh_persons.json", "row", str(exc))
    else:
        alias_targets = defaultdict(set)
        for row in alias_rows:
            alias_targets[row.get("alias")].add(row.get("standard_name"))
        collisions = {token: sorted(map(str, names))
                      for token, names in alias_targets.items() if len(names) > 1}
        if collisions:
            record("G05.alias_collision", len(collisions), rels["aliases"],
                   next(iter(collisions)), collisions)
        name_counts = Counter(row.get("standard_name") for row in person_rows)
        duplicate_names = sum(c - 1 for c in name_counts.values() if c > 1)
        if duplicate_names:
            duplicate = next(name for name, c in name_counts.items() if c > 1)
            record("G05.duplicate_standard_name", duplicate_names, rels["persons"],
                   duplicate, duplicate)
        inverted = []
        for row in person_rows:
            first, last = row.get("first_mention"), row.get("last_mention")
            if first is not None and last is not None and first > last:
                inverted.append((row.get("person_id"), first, last))
        if inverted:
            record("G05.first_after_last", len(inverted), rels["persons"],
                   inverted[0][0], inverted[:5])

    # G06: scholar sources and cross-generation interaction years.
    rels = {
        "interactions": "data/hbh_interactions.json",
        "persons": "data/hbh_persons.json",
        "graph": "data/hbh_knowledge_graph.json",
        "aliases": "data/alias_map.json",
    }
    try:
        interaction_rows = _rows(_load(root, rels["interactions"], overrides), rels["interactions"], "interactions")
        person_rows = _rows(_load(root, rels["persons"], overrides), rels["persons"], "persons")
        graph_tbl = _load(root, rels["graph"], overrides)
        graph_nodes = _rows(graph_tbl, rels["graph"], "nodes")
        graph_edges = _rows(graph_tbl, rels["graph"], "edges")
        alias_rows = _rows(_load(root, rels["aliases"], overrides), rels["aliases"], "aliases")
    except MissingInput as exc:
        fail_group("G06", "data/hbh_interactions.json|hbh_persons|graph|aliases", "row", str(exc))
    else:
        scholar_tokens = set(SCHOLAR_SOURCES)
        for row in alias_rows:
            if row.get("standard_name") in SCHOLAR_SOURCES:
                scholar_tokens.add(row.get("alias"))
        bad_interactions = [
            row for row in interaction_rows
            if row.get("is_scholar_source") is True
            or row.get("person_id") in scholar_tokens
            or row.get("standard_name") in scholar_tokens
            or row.get("alias") in scholar_tokens
        ]
        if bad_interactions:
            first = bad_interactions[0]
            record("G06.scholar_interaction", len(bad_interactions), rels["interactions"],
                   first.get("person_id"), _text(first))
        node_by_id = {n.get("id"): n for n in graph_nodes if isinstance(n, dict)}

        def is_scholar_endpoint(identifier):
            if identifier in scholar_tokens:
                return True
            node = node_by_id.get(identifier)
            if not node:
                return False
            props = node.get("properties") or {}
            return (props.get("is_scholar_source") is True
                    or props.get("standard_name") in SCHOLAR_SOURCES
                    or node.get("label") in SCHOLAR_SOURCES)

        bad_edges = [
            edge for edge in graph_edges
            if edge.get("type") in SOCIAL_EDGES
            and (is_scholar_endpoint(edge.get("source"))
                 or is_scholar_endpoint(edge.get("target")))
        ]
        if bad_edges:
            first = bad_edges[0]
            record("G06.scholar_social_edge", len(bad_edges), rels["graph"],
                   first.get("id"), _text(first))
        birth_by_id = {}
        for row in person_rows:
            if type(row.get("birth_year")) is int:
                birth_by_id[row.get("person_id")] = row["birth_year"]
                birth_by_id[row.get("standard_name")] = row["birth_year"]
        cross = []
        for row in interaction_rows:
            birth = row.get("birth_year")
            if type(birth) is not int:
                birth = birth_by_id.get(row.get("person_id"))
            year = row.get("year")
            if type(birth) is int and type(year) is int and year < birth - 2:
                cross.append(("interaction", row.get("interaction_id") or row.get("event_id"),
                              row.get("person_id"), year, birth))
        for edge in graph_edges:
            if edge.get("type") not in SOCIAL_EDGES:
                continue
            year = edge.get("year")
            if type(year) is not int:
                continue
            for endpoint in (edge.get("source"), edge.get("target")):
                node = node_by_id.get(endpoint)
                if not node or node.get("kind") != "persons":
                    continue
                props = node.get("properties") or {}
                birth = props.get("birth_year")
                if type(birth) is int and year < birth - 2:
                    cross.append(("edge", edge.get("id"), endpoint, year, birth))
                    break
        if cross:
            record("G06.cross_generation_interaction", len(cross), rels["interactions"],
                   cross[0][1], cross[:5])

    # G07: coordinates, scenic residences, residence overlap and date grammar.
    rels = {
        "places": "data/places.json",
        "locations": "data/hbh_locations.json",
        "residences": "data/hbh_residences.json",
        "events": "data/hbh_events_raw.json",
        "graph": "data/hbh_knowledge_graph.json",
    }
    try:
        place_rows = _rows(_load(root, rels["places"], overrides), rels["places"], "places")
        location_rows = _rows(_load(root, rels["locations"], overrides), rels["locations"], "locations")
        residence_tbl = _load(root, rels["residences"], overrides)
        residence_out = _outputs(residence_tbl, rels["residences"])
        daily = residence_out.get("daily_anchors")
        if not isinstance(daily, list) or not daily:
            raise MissingInput("empty daily_anchors")
        if not isinstance(residence_out.get("candidates"), list):
            raise MissingInput("missing candidates list")
        event_rows = _rows(_load(root, rels["events"], overrides), rels["events"], "events")
    except MissingInput as exc:
        fail_group("G07", "data/places|hbh_locations|hbh_residences|hbh_events_raw",
                   "row", str(exc))
    else:
        lat_bad, lng_bad = [], []
        for row in place_rows:
            lat, lng = row.get("lat"), row.get("lng")
            if not isinstance(lat, (int, float)) or isinstance(lat, bool) or not 18 <= lat <= 53:
                lat_bad.append((row.get("place_id"), lat))
            if not isinstance(lng, (int, float)) or isinstance(lng, bool) or not 73 <= lng <= 135:
                lng_bad.append((row.get("place_id"), lng))
        try:
            graph_tbl = _load(root, rels["graph"], overrides)
            place_nodes = [n for n in _rows(graph_tbl, rels["graph"], "nodes")
                           if isinstance(n, dict) and n.get("kind") == "places"]
        except MissingInput:
            place_nodes = []
        for node in place_nodes:
            props = node.get("properties") or {}
            lat, lng = props.get("lat"), props.get("lng")
            if lat is not None and (
                    not isinstance(lat, (int, float)) or isinstance(lat, bool) or not 18 <= lat <= 53):
                lat_bad.append((node.get("id"), lat))
            if lng is not None and (
                    not isinstance(lng, (int, float)) or isinstance(lng, bool) or not 73 <= lng <= 135):
                lng_bad.append((node.get("id"), lng))
        if lat_bad:
            record("G07.lat_out_of_range", len(lat_bad), rels["places"],
                   lat_bad[0][0], lat_bad[:5])
        if lng_bad:
            record("G07.lng_out_of_range", len(lng_bad), rels["places"],
                   lng_bad[0][0], lng_bad[:5])
        scenic_places = set(SCENIC_ONLY)
        scenic_ids = set()
        for row in place_rows:
            if row.get("scenic_only") is True:
                scenic_places.add(row.get("name"))
                scenic_ids.add(row.get("place_id"))
        bad_residences = [
            row for row in location_rows
            if row.get("semantic_type") == "居住"
            and (row.get("place") in scenic_places or row.get("place_id") in scenic_ids)
        ]
        if bad_residences:
            record("G07.scenic_residence", len(bad_residences), rels["locations"],
                   bad_residences[0].get("location_id"), _text(bad_residences[:3]))
        interval_map = defaultdict(list)
        for kind in ("residences", "candidates"):
            rows = residence_out.get(kind, [])
            if not isinstance(rows, list):
                continue
            for row in rows:
                if not isinstance(row, dict):
                    continue
                start = row.get("start")
                end = row.get("end_exclusive", row.get("end"))
                place = row.get("place_id")
                if (isinstance(start, str) and isinstance(end, str)
                        and DATE_RE.fullmatch(start) and DATE_RE.fullmatch(end)
                        and start < end):
                    interval_map[place].append((start, end, row.get("residence_id")))
        overlaps = []
        for place, intervals in interval_map.items():
            ordered = sorted(intervals)
            active = []
            for start, end, rid in ordered:
                active = [(e, r) for e, r in active if e > start]
                for other_end, other_id in active:
                    overlaps.append((place, other_id, rid, start, other_end))
                active.append((end, rid))
        if overlaps:
            first = overlaps[0]
            record("G07.residence_overlap", len(overlaps), rels["residences"],
                   first[0], first)
        bad_dates = []

        def check_date(file, key, value):
            if value is None:
                return
            if not isinstance(value, str) or not DATE_RE.fullmatch(value):
                bad_dates.append((file, key, value))

        for row in event_rows:
            check_date(rels["events"], row.get("event_id"), row.get("date"))
        for row in location_rows:
            check_date(rels["locations"], row.get("location_id"), row.get("date"))
        for key, rows in (
            ("daily_anchors", residence_out.get("daily_anchors", [])),
            ("annual_anchors", residence_out.get("annual_anchors", [])),
            ("residences", residence_out.get("residences", [])),
            ("candidates", residence_out.get("candidates", [])),
        ):
            if not isinstance(rows, list):
                continue
            for row in rows:
                if not isinstance(row, dict):
                    continue
                ident = row.get("date") or row.get("residence_id") or row.get("year")
                for field in ("date", "start", "end_exclusive"):
                    if field in row:
                        check_date(rels["residences"], f"{key}:{ident}:{field}", row.get(field))
        if bad_dates:
            record("G07.invalid_date", len(bad_dates), bad_dates[0][0],
                   bad_dates[0][1], bad_dates[:5])

    # G08: topic exclusions, health subject, republic false trigger, homographs.
    rel = "data/hbh_topics.json"
    try:
        topic_rows = _rows(_load(root, rel, overrides), rel, "topics")
    except MissingInput as exc:
        fail_group("G08", rel, "topics", str(exc))
    else:
        other_coexist = []
        for row in topic_rows:
            topics = row.get("topics") or []
            if not isinstance(topics, list):
                other_coexist.append((row.get("event_id"), "topics-not-list"))
            elif "其他" in topics and len(topics) > 1:
                other_coexist.append((row.get("event_id"), topics))
        if other_coexist:
            record("G08.topic_other_coexist", len(other_coexist), rel,
                   other_coexist[0][0], other_coexist[:5])

        health_bad = []
        for row in topic_rows:
            matches = row.get("matches") or []
            if not isinstance(matches, list):
                matches = []
            health_matches = [
                m for m in matches
                if isinstance(m, dict) and m.get("topic") == "疾病健康"
            ]
            bad = [
                m for m in health_matches
                if m.get("subject") not in ("本人", "亲属")
                or m.get("ruling") not in ("本", "亲")
            ]
            if bad:
                health_bad.extend((row.get("event_id"), m) for m in bad)
            elif "疾病健康" in (row.get("topics") or []) and not health_matches:
                health_bad.append((row.get("event_id"), "health topic without match"))
        if health_bad:
            record("G08.other_health_topic", len(health_bad), rel,
                   health_bad[0][0], health_bad[:5])

        republic_bad = []
        comm_bad = {"百函": [], "石函": [], "函谷": []}
        for row in topic_rows:
            eid = row.get("event_id")
            text = row.get("text")
            if not isinstance(text, str):
                text = ""
            topics = row.get("topics") or []
            matches = row.get("matches") or []
            if not isinstance(matches, list):
                matches = []
            if "革命政治" in topics:
                republic_spans = [m.span() for m in re.finditer("民国", text)]
                overlap = False
                for match in matches:
                    if not isinstance(match, dict) or match.get("topic") != "革命政治":
                        continue
                    span = match.get("span")
                    if match.get("trigger") == "民国":
                        overlap = True
                    if (isinstance(span, list) and len(span) == 2
                            and isinstance(span[0], int) and isinstance(span[1], int)):
                        if any(span[0] < b and a < span[1] for a, b in republic_spans):
                            overlap = True
                chars = list(text)
                for a, b in republic_spans:
                    for i in range(a, b):
                        chars[i] = " "
                if overlap or not REVOLUTION_RE.search("".join(chars)):
                    republic_bad.append((eid, text[:120]))
            if "通信往来" not in topics:
                continue
            for token in comm_bad:
                if token not in text:
                    continue
                token_spans = [m.span() for m in re.finditer(token, text)]
                overlap = False
                for match in matches:
                    if not isinstance(match, dict) or match.get("topic") != "通信往来":
                        continue
                    span = match.get("span")
                    if (isinstance(span, list) and len(span) == 2
                            and isinstance(span[0], int) and isinstance(span[1], int)):
                        if any(span[0] < b and a < span[1] for a, b in token_spans):
                            overlap = True
                chars = list(text)
                for a, b in token_spans:
                    for i in range(a, b):
                        chars[i] = " "
                if overlap or not COMMUNICATION_RE.search("".join(chars)):
                    comm_bad[token].append((eid, text[:120]))
        if republic_bad:
            record("G08.republic_mis_trigger", len(republic_bad), rel,
                   republic_bad[0][0], republic_bad[:5])
        for token, item in (("百函", "G08.comm_baihan"),
                            ("石函", "G08.comm_shihan"),
                            ("函谷", "G08.comm_hangu")):
            if comm_bad[token]:
                record(item, len(comm_bad[token]), rel,
                       comm_bad[token][0][0], comm_bad[token][:5])

    # G09: emotion concept edges must be confirmed self-authored and multi-char.
    rels = {
        "graph": "data/hbh_knowledge_graph.json",
        "events": "data/hbh_events_raw.json",
        "sources": "data/hbh_source_layer.json",
    }
    try:
        graph_tbl = _load(root, rels["graph"], overrides)
        nodes = _rows(graph_tbl, rels["graph"], "nodes")
        edges = _rows(graph_tbl, rels["graph"], "edges")
        event_rows = _rows(_load(root, rels["events"], overrides), rels["events"], "events")
        source_rows = _rows(_load(root, rels["sources"], overrides), rels["sources"], "sources")
    except MissingInput as exc:
        fail_group("G09", "data/hbh_knowledge_graph|hbh_events_raw|hbh_source_layer",
                   "row", str(exc))
    else:
        concept_categories = {
            n.get("id"): (n.get("properties") or {}).get("category")
            for n in nodes if isinstance(n, dict) and n.get("kind") == "concepts"
        }
        event_index = {r.get("event_id"): r for r in event_rows}
        confirmed_index = {r.get("event_id"): r.get("confirmed") is True for r in source_rows}
        emotion_bad = []
        single_bad = []
        for edge in edges:
            if edge.get("type") != "MENTIONS_CONCEPT":
                continue
            if concept_categories.get(edge.get("target")) != "情感":
                continue
            props = edge.get("properties") or {}
            eid = edge.get("event_id")
            event = event_index.get(eid)
            if (not event or event.get("source_type") != "HBH自撰"
                    or confirmed_index.get(eid) is not True
                    or props.get("context_confirmed") is not True):
                emotion_bad.append((edge.get("id"), eid, (event or {}).get("source_type")))
            match = props.get("match", "")
            if not isinstance(match, str) or len(match) < 2:
                single_bad.append((edge.get("id"), match))
        if emotion_bad:
            record("G09.emotion_non_hbh", len(emotion_bad), rels["graph"],
                   emotion_bad[0][0], emotion_bad[:5])
        if single_bad:
            record("G09.single_char_emotion", len(single_bad), rels["graph"],
                   single_bad[0][0], single_bad[:5])

    # G10: edge key uniqueness, endpoints, target kinds and evidence support.
    rels = {"graph": "data/hbh_knowledge_graph.json", "events": "data/hbh_events_raw.json"}
    try:
        graph_tbl = _load(root, rels["graph"], overrides)
        nodes = _rows(graph_tbl, rels["graph"], "nodes")
        edges = _rows(graph_tbl, rels["graph"], "edges")
        event_rows = _rows(_load(root, rels["events"], overrides), rels["events"], "events")
    except MissingInput as exc:
        fail_group("G10", "data/hbh_knowledge_graph.json|hbh_events_raw.json", "edge", str(exc))
    else:
        node_by_id = {n.get("id"): n for n in nodes if isinstance(n, dict)}
        event_index = {r.get("event_id"): r for r in event_rows}

        def edge_text(edge):
            event = event_index.get(edge.get("event_id"), {})
            return event.get("text") or _text(edge)

        edge_keys = [
            (edge.get("source"), edge.get("target"), edge.get("type"), edge.get("event_id"))
            for edge in edges
        ]
        key_counts = Counter(edge_keys)
        duplicate_edges = sum(c - 1 for c in key_counts.values() if c > 1)
        if duplicate_edges:
            duplicate_key = next(k for k, c in key_counts.items() if c > 1)
            record("G10.duplicate_edge", duplicate_edges, rels["graph"],
                   duplicate_key, duplicate_key)

        dangling_source, dangling_target, empty_endpoints = [], [], []
        for edge in edges:
            source, target = edge.get("source"), edge.get("target")
            if source == "":
                empty_endpoints.append((edge.get("id"), "source"))
            if target == "":
                empty_endpoints.append((edge.get("id"), "target"))
            if not isinstance(source, str) or (source != "" and source not in node_by_id):
                dangling_source.append((edge.get("id"), source))
            if not isinstance(target, str) or (target != "" and target not in node_by_id):
                dangling_target.append((edge.get("id"), target))
        if dangling_source:
            record("G10.dangling_source", len(dangling_source), rels["graph"],
                   dangling_source[0][0], dangling_source[:5])
        if dangling_target:
            record("G10.dangling_target", len(dangling_target), rels["graph"],
                   dangling_target[0][0], dangling_target[:5])
        if empty_endpoints:
            record("G10.empty_endpoint", len(empty_endpoints), rels["graph"],
                   empty_endpoints[0][0], empty_endpoints[:5])

        mixed = []
        unsupported = []
        for edge in edges:
            et = edge.get("type")
            source, target, eid = edge.get("source"), edge.get("target"), edge.get("event_id")
            src_node, tgt_node = node_by_id.get(source), node_by_id.get(target)
            expected = EDGE_TARGET_KIND.get(et)
            endpoints_exist = (
                source in node_by_id and target in node_by_id and eid in node_by_id
                and source != "" and target != ""
            )
            if endpoints_exist and expected is not None and tgt_node.get("kind") != expected:
                mixed.append((edge.get("id"), et, tgt_node.get("kind"), expected))
            if not endpoints_exist:
                # Dangling endpoints and bad event FKs are counted by G04/G10 above.
                continue
            event_node = node_by_id[eid]
            props = edge.get("properties")
            reason = None
            if expected is None:
                reason = "unknown edge type"
            elif event_node.get("kind") != "events":
                reason = "event_id is not an event node"
            elif not isinstance(props, dict):
                reason = "missing properties"
            elif props.get("verified") is not True or not props.get("rule_id"):
                reason = "unverified or missing rule"
            elif props.get("direction") != [source, target]:
                reason = "direction mismatch"
            elif not isinstance(props.get("evidence"), list) or not props["evidence"]:
                reason = "missing evidence"
            else:
                event_props = event_node.get("properties") or {}
                if type(edge.get("year")) is not int or edge.get("year") != event_props.get("year"):
                    reason = "edge year/event year mismatch"
                else:
                    for span in props["evidence"]:
                        if (not isinstance(span, dict)
                                or span.get("event_id") != eid
                                or span.get("para_id") != event_props.get("para_id")
                                or not span.get("rule_id")
                                or not span.get("page")
                                or not isinstance(span.get("raw_start"), int)
                                or not isinstance(span.get("raw_end"), int)
                                or not (event_props.get("raw_start", -1)
                                        <= span["raw_start"] < span["raw_end"]
                                        <= event_props.get("raw_end", -1))):
                            reason = "invalid evidence span"
                            break
                if reason is None and et == "MENTIONS_CONCEPT":
                    match = props.get("match")
                    text = event_props.get("text", "")
                    if not isinstance(match, str) or not match or match not in text:
                        reason = "concept match not in event text"
                if reason is None and et == "TRAVELED_TO":
                    if props.get("place_id") != target:
                        reason = "place_id does not match target"
                if reason is None and et == "CREATED":
                    work = tgt_node.get("properties") or {}
                    if (props.get("artwork_id") != target
                            or eid not in (work.get("event_ids") or [])):
                        reason = "creation target not supported by artwork"
            if reason is not None:
                unsupported.append((edge.get("id"), reason))
        if mixed:
            record("G10.mixed_target_type", len(mixed), rels["graph"],
                   mixed[0][0], mixed[:5])
        if unsupported:
            record("G10.unsupported_relation", len(unsupported), rels["graph"],
                   unsupported[0][0], unsupported[:5])

    passed = all(value == 0 for value in counts.values())
    groups = {}
    for group, items in ITEMS.items():
        groups[group] = {
            "items": {item: counts[item] for item, _ in items},
            "total": sum(counts[item] for item, _ in items),
            "passed": all(counts[item] == 0 for item, _ in items),
        }
    return {
        "counts": counts,
        "groups": groups,
        "issues": {item: rows for item, rows in issues.items() if rows},
        "passed": passed,
        "evaluated": True,
        "scanned_files": scanned_files,
    }


def assert_integrity(root=".", overrides=None):
    """Raise AssertionError when any single integrity item is non-zero."""
    result = check_integrity(root, overrides=overrides)
    if result["passed"]:
        return result
    bad = [f"{item}={count}" for item, count in result["counts"].items() if count]
    details = []
    for item, count in result["counts"].items():
        if not count:
            continue
        first = (result["issues"].get(item) or [{}])[0]
        details.append(
            f"{item}: file={first.get('file')} key={first.get('key')} "
            f"text={first.get('text')} reason={first.get('reason', '')}"
        )
    raise AssertionError(
        "integrity violations [" + ", ".join(bad) + "] :: " + " | ".join(details[:8])
    )
