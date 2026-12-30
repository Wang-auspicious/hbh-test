"""REQ-04 / REQ-24 / REQ-25 / REQ-26 / REQ-27: independent gold audit.

This module is the non-extractor aggregation boundary for task 1.5.5.  It
reads the same serialized batch, recomputes G01-G10, the five orthogonal
person checks, the theme/interaction quality checks, the frozen blind
five-relation score and the display-contract precheck, and locks a gold
report only when the frozen sample, blind labels and adjudications agree.
It never imports an extractor, tokenizer or prediction rule.
"""

from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]

TWO_TXT = (
    "data/huangbinhong_simplified.txt",
    "data/paras_with_pages.txt",
)
SOURCE_JSON = {
    "journey": "data/life_journey.json",
    "overview": "data/overview.json",
    "labels": "data/custom_labels.json",
    "atlas": "data/atlas.json",
    "river": "data/river.json",
    "brush": "data/brush.json",
}
JS_OUTPUTS = {
    "journey": ("LIFE_JOURNEY", "web/data/life_journey.js"),
    "overview": ("HBH_OVERVIEW", "web/data/hbh_overview_data.js"),
    "labels": ("HBH_CUSTOM_LABELS", "web/data/hbh_custom_labels.js"),
    "atlas": ("HBH_ATLAS", "web/data/hbh_atlas_data.js"),
    "river": ("HBH_RIVER", "web/data/hbh_river_data.js"),
    "brush": ("HBH_BRUSH", "web/data/hbh_brush_data.js"),
}
VIEWS_PATH = "web/data/views.json"
INDEX_MANIFEST = "indexes/manifest.json"
INDEX_OUTPUT = "indexes/retrieval.json"

TABLES = (
    "data/hbh_events_raw.json",
    "data/hbh_source_layer.json",
    "data/hbh_topics.json",
    "data/hbh_interactions.json",
    "data/hbh_persons.json",
    "data/hbh_locations.json",
    "data/hbh_residences.json",
    "data/hbh_creations.json",
    "data/hbh_density.json",
    "data/places.json",
    "data/alias_map.json",
    "data/artworks.json",
    "data/art_history_cards.json",
    "data/paragraphs.json",
    "data/page_boundaries.json",
    "data/simplified_text.json",
    "data/text_alignment.json",
)
BATCH_FILES = (
    *TWO_TXT,
    *SOURCE_JSON.values(),
    *(relative for _, relative in JS_OUTPUTS.values()),
    VIEWS_PATH,
    *TABLES,
    "data/hbh_knowledge_graph.json",
    INDEX_MANIFEST,
    INDEX_OUTPUT,
)

CIRCLES = ("书画同道", "金石考古", "诗文师友", "出版传媒", "教育弟子", "政商护持")
BATCH_FIELDS = ("document_id", "layout_id", "source", "converter", "offsets")
FORBIDDEN_LABEL_KEYS = frozenset({
    "metrics", "counts", "stats", "statistics", "total", "totals", "numbers",
    "persons", "interactions", "locations", "creations", "topicsStats", "kgEdges",
})
URL_RE = re.compile(r"(?:https?|ftp)://[^\s<>\"']+")


def _canonical(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    )


def _digest_object(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _require(condition, code, detail=""):
    if not condition:
        message = code if not detail else f"{code}: {detail}"
        raise AssertionError(message)


def _decode_checked(raw, rel):
    _require(not raw.startswith(b"\xef\xbb\xbf"), "BOM_NOT_ALLOWED", rel)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AssertionError(f"INVALID_UTF8: {rel}: {exc}") from exc
    _require("\ufffd" not in text, "REPLACEMENT_CHARACTER", rel)
    without_urls = URL_RE.sub("", text)
    _require("??" not in without_urls, "NON_URL_DOUBLE_QUESTION", rel)
    return text


def _read_text_file(root, rel):
    path = Path(root) / rel
    _require(path.is_file(), "MISSING_FILE", rel)
    return _decode_checked(path.read_bytes(), rel)


def _read_json_file(root, rel):
    text = _read_text_file(root, rel)

    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            _require(key not in result, "DUPLICATE_JSON_KEY", f"{rel}:{key}")
            result[key] = value
        return result

    try:
        return json.loads(text, object_pairs_hook=unique_keys)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"INVALID_JSON: {rel}: {exc}") from exc


def load_display_sources(root=ROOT):
    return {
        key: _read_json_file(root, relative)
        for key, relative in SOURCE_JSON.items()
    }


def parse_js_text(content, symbol, path="<memory>"):
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    prefix = f"globalThis.{symbol} = "
    suffix = ";\n"
    _require(normalized.startswith(prefix), "JS_ASSIGNMENT_PREFIX", path)
    _require(normalized.endswith(suffix), "JS_ASSIGNMENT_TERMINATOR", path)
    _require(normalized.count("globalThis.") == 1,
             "JS_MULTIPLE_GLOBAL_ASSIGNMENTS", path)
    _require(normalized.count(f"globalThis.{symbol}") == 1,
             "JS_MULTIPLE_SYMBOL_ASSIGNMENTS", path)
    expression = normalized[len(prefix):-len(suffix)]
    _require("\n" not in expression, "JS_ASSIGNMENT_BREAK", path)

    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            _require(key not in result, "DUPLICATE_JS_JSON_KEY", f"{path}:{key}")
            result[key] = value
        return result

    try:
        payload = json.loads(expression, object_pairs_hook=unique_keys)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"INVALID_JS_JSON: {path}: {exc}") from exc
    canonical = f"globalThis.{symbol} = {_canonical(payload)};\n"
    _require(normalized == canonical, "JS_NOT_CANONICAL", path)
    return payload


def load_display_outputs(root=ROOT):
    root = Path(root)
    bundle = _read_json_file(root, VIEWS_PATH)
    js_values = {}
    for key, (symbol, relative) in JS_OUTPUTS.items():
        js_values[key] = parse_js_text(
            _read_text_file(root, relative), symbol, relative
        )
    return bundle, js_values


def expected_display_version(sources):
    versions = []
    for key in ("overview", "labels", "brush"):
        _require(isinstance(sources, dict) and isinstance(sources.get(key), dict),
                 "DISPLAY_SOURCE_MISSING", key)
        meta = sources[key].get("meta")
        _require(isinstance(meta, dict), "DISPLAY_META_MISSING", key)
        version = meta.get("version")
        _require(isinstance(version, str) and version,
                 "DISPLAY_VERSION_MISSING", key)
        versions.append(version)
    _require(len(set(versions)) == 1, "DISPLAY_VERSION_MISMATCH", ",".join(versions))
    return versions[0]


def validate_display_sources(sources, root=ROOT):
    _require(isinstance(sources, dict) and set(sources) == set(SOURCE_JSON),
             "DISPLAY_SOURCE_SET_CHANGED")
    version = expected_display_version(sources)
    atlas = sources["atlas"]
    provenance = atlas.get("provenance") if isinstance(atlas, dict) else None
    _require(isinstance(provenance, dict), "ATLAS_PROVENANCE_MISSING")
    for field in BATCH_FIELDS:
        value = provenance.get(field)
        _require(isinstance(value, str) and value,
                 "ATLAS_PROVENANCE_FIELD_MISSING", field)
    events_table = _read_json_file(root, "data/hbh_events_raw.json")
    _require(events_table.get("provenance") == provenance,
             "ATLAS_BATCH_PROVENANCE_MISMATCH")
    return version


def validate_display_bundle(bundle, sources, version):
    _require(isinstance(bundle, dict) and set(bundle) == {"version", "views"},
             "VIEWS_BUNDLE_KEYS_CHANGED")
    _require(bundle.get("version") == version, "VIEWS_BUNDLE_VERSION_MISMATCH")
    views = bundle.get("views")
    _require(isinstance(views, dict) and set(views) == set(SOURCE_JSON),
             "VIEWS_BUNDLE_SIX_VIEWS_REQUIRED")
    for key in SOURCE_JSON:
        _require(views[key] == sources[key], "VIEWS_BUNDLE_PAYLOAD_MISMATCH", key)
    return True


def validate_display_js(js_values, sources, version):
    _require(isinstance(js_values, dict) and set(js_values) == set(SOURCE_JSON),
             "JS_VIEW_SET_CHANGED")
    for key in SOURCE_JSON:
        _require(js_values[key] == sources[key], "JS_PAYLOAD_MISMATCH", key)
        payload = js_values[key]
        if isinstance(payload, dict) and isinstance(payload.get("meta"), dict):
            declared = payload["meta"].get("version")
            if declared is not None:
                _require(declared == version, "JS_VERSION_MISMATCH", key)
    _require(js_values["overview"]["meta"]["version"] == version,
             "OVERVIEW_JS_VERSION_MISMATCH")
    _require(js_values["labels"]["meta"]["version"] == version,
             "LABELS_JS_VERSION_MISMATCH")
    _require(js_values["brush"]["meta"]["version"] == version,
             "BRUSH_JS_VERSION_MISMATCH")
    return True


def validate_display_conservation(sources, root=ROOT):
    root = Path(root)
    upstream = {
        "persons": len(_read_json_file(root, "data/hbh_persons.json")["outputs"]["persons"]),
        "interactions": len(_read_json_file(
            root, "data/hbh_interactions.json")["outputs"]["interactions"]),
        "locations": len(_read_json_file(
            root, "data/hbh_locations.json")["outputs"]["locations"]),
        "creations": len(_read_json_file(
            root, "data/hbh_creations.json")["outputs"]["creations"]),
        "topics": len(_read_json_file(root, "data/hbh_topics.json")["outputs"]["topics"]),
        "kgEdges": len(_read_json_file(
            root, "data/hbh_knowledge_graph.json")["outputs"]["edges"]),
    }
    metrics = sources["overview"]["meta"]["metrics"]
    _require(metrics == upstream, "OVERVIEW_METRICS_MISMATCH",
             _canonical({"expected": upstream, "actual": metrics}))

    rows = _read_json_file(
        root, "data/hbh_interactions.json")["outputs"]["interactions"]
    river = sources["river"]
    _require(river["layerNames"] == list(CIRCLES), "RIVER_LAYER_NAMES_CHANGED")
    years = river["years"]
    _require(len(years) == 91, "RIVER_YEAR_COUNT_MISMATCH")
    _require([row["year"] for row in years] == list(range(1865, 1956)),
             "RIVER_YEARS_OUT_OF_ORDER")
    _require(sum(row["total"] for row in years) == len(rows),
             "RIVER_TOTAL_MISMATCH")
    for row in years:
        _require(set(row["layers"]) == set(CIRCLES), "RIVER_LAYER_SET_CHANGED")
        _require(row["total"] == sum(row["layers"].values()),
                 "RIVER_YEAR_LAYER_SUM_MISMATCH")
    river_people = {row["person_id"] for row in river["persons"]}
    _require(river_people == {row["person_id"] for row in rows},
             "RIVER_PERSON_SET_MISMATCH")
    by_year = {}
    for row in rows:
        by_year.setdefault(row["year"], Counter())[row["circle"]] += 1
    for row in years:
        for circle in CIRCLES:
            _require(row["layers"][circle] == by_year.get(
                row["year"], Counter())[circle], "RIVER_CIRCLE_COUNT_MISMATCH")

    journey = sources["journey"]
    _require(len(journey["years"]) == 91, "JOURNEY_YEAR_COUNT_MISMATCH")
    _require([row["year"] for row in journey["years"]] == list(range(1865, 1956)),
             "JOURNEY_YEARS_OUT_OF_ORDER")
    cities = journey["cities"]
    _require(isinstance(cities, dict) and cities, "JOURNEY_CITIES_MISSING")
    for anchor in journey["anchors"]:
        _require(anchor["place"] in cities, "JOURNEY_ANCHOR_CITY_MISSING")
    for move in journey["moves"]:
        _require(move["from"] in cities, "JOURNEY_MOVE_FROM_CITY_MISSING")
        _require(move["to"] in cities, "JOURNEY_MOVE_TO_CITY_MISSING")
    for travel in journey["travels"]:
        _require(travel["place"] in cities, "JOURNEY_TRAVEL_CITY_MISSING")

    labels = sources["labels"]
    _require(labels["meta"]["statsEditable"] is False,
             "LABELS_MUST_NOT_BE_STAT_EDITABLE")
    _require("metrics" not in labels["labels"],
             "LABELS_CANNOT_CARRY_METRICS")
    for category, mapping in labels["labels"].items():
        _require(isinstance(mapping, dict), "LABEL_CATEGORY_INVALID", category)
        for key, value in mapping.items():
            _require(key not in FORBIDDEN_LABEL_KEYS,
                     "FORBIDDEN_LABEL_KEY", f"{category}:{key}")
            _require(isinstance(value, str), "LABEL_VALUE_NOT_TEXT",
                     f"{category}:{key}")
    return True


def validate_display_quotes(brush, root=ROOT):
    root = Path(root)
    simplified_lines = _read_text_file(
        root, "data/huangbinhong_simplified.txt").splitlines()
    para_lines = _read_text_file(root, "data/paras_with_pages.txt").splitlines()
    paragraphs = _read_json_file(root, "data/paragraphs.json")
    para_index = {row["para_id"]: index for index, row in enumerate(paragraphs)}
    events = {
        row["event_id"]: row
        for row in _read_json_file(
            root, "data/hbh_events_raw.json")["outputs"]["events"]
    }
    quotes = brush.get("quotes") if isinstance(brush, dict) else None
    _require(isinstance(quotes, list) and quotes, "BRUSH_QUOTES_MISSING")
    for quote in quotes:
        text_value = quote.get("quote")
        line_number = quote.get("line")
        _require(isinstance(text_value, str) and text_value,
                 "BRUSH_QUOTE_BLANK")
        _require(type(line_number) is int and 1 <= line_number <= len(simplified_lines),
                 "BRUSH_QUOTE_LINE_OUT_OF_RANGE")
        _require(quote.get("lineText") == simplified_lines[line_number - 1],
                 "BRUSH_QUOTE_LINE_TEXT_MISMATCH", str(line_number))
        _require(text_value in simplified_lines[line_number - 1],
                 "BRUSH_QUOTE_NOT_ON_LINE", str(line_number))
        event = events.get(quote.get("event_id"))
        _require(event is not None, "BRUSH_QUOTE_EVENT_MISSING",
                 str(quote.get("event_id")))
        _require(text_value in event.get("text", ""),
                 "BRUSH_QUOTE_NOT_IN_EVENT", str(quote.get("event_id")))
        _require(quote.get("year") == event.get("year"),
                 "BRUSH_QUOTE_YEAR_MISMATCH", str(quote.get("event_id")))
        _require(quote.get("page") == event.get("page"),
                 "BRUSH_QUOTE_PAGE_MISMATCH", str(quote.get("event_id")))

    items = []
    for panel in brush.get("panels", []):
        items.extend(panel.get("annotations", []))
        items.extend(panel.get("hotspots", []))
    items.extend(brush.get("hotspots", []))
    items.extend(brush.get("nodes", []))
    _require(items, "BRUSH_EVIDENCE_ITEMS_MISSING")
    for item in items:
        excerpt = item.get("excerpt")
        line_number = item.get("line")
        _require(isinstance(excerpt, str) and excerpt, "BRUSH_EXCERPT_BLANK")
        _require(type(line_number) is int and 1 <= line_number <= len(simplified_lines),
                 "BRUSH_EXCERPT_LINE_OUT_OF_RANGE")
        _require(item.get("lineText") == simplified_lines[line_number - 1],
                 "BRUSH_EXCERPT_LINE_TEXT_MISMATCH", str(line_number))
        _require(excerpt in simplified_lines[line_number - 1],
                 "BRUSH_EXCERPT_NOT_ON_LINE", str(line_number))
        event = events.get(item.get("event_id"))
        _require(event is not None, "BRUSH_EXCERPT_EVENT_MISSING",
                 str(item.get("event_id")))
        _require(excerpt in event.get("text", ""),
                 "BRUSH_EXCERPT_NOT_IN_EVENT", str(item.get("event_id")))
        _require(item.get("year") == event.get("year"),
                 "BRUSH_EXCERPT_YEAR_MISMATCH", str(item.get("event_id")))
        _require(item.get("page") == event.get("page"),
                 "BRUSH_EXCERPT_PAGE_MISMATCH", str(item.get("event_id")))
        _require(item.get("para_id") == event.get("para_id"),
                 "BRUSH_EXCERPT_PARA_ID_MISMATCH", str(item.get("event_id")))

    cited = [events[quote["event_id"]] for quote in quotes]
    cited.extend(events[item["event_id"]] for item in items)
    for event in cited:
        para_id = event.get("para_id")
        _require(para_id in para_index, "CITED_PARAGRAPH_MISSING", str(para_id))
        line = para_lines[para_index[para_id]]
        _require(line.startswith(f"{event['page']}\t"),
                 "PARAGRAPH_PAGE_MISMATCH", str(para_id))
        _require(event.get("raw_text", "") in line,
                 "PARAGRAPH_RAW_TEXT_MISMATCH", str(para_id))
    return {"quotes": len(quotes), "evidence_items": len(items)}


def validate_index_manifest(root=ROOT):
    root = Path(root)
    manifest = _read_json_file(root, INDEX_MANIFEST)
    _require(isinstance(manifest, dict), "INDEX_MANIFEST_NOT_MAPPING")
    inputs = manifest.get("inputs")
    outputs = manifest.get("outputs")
    _require(isinstance(inputs, dict) and inputs, "INDEX_INPUTS_MISSING")
    _require(isinstance(outputs, dict) and outputs, "INDEX_OUTPUTS_MISSING")
    for rel, expected in sorted(inputs.items()):
        path = root / rel
        _require(path.is_file(), "INDEX_INPUT_MISSING", rel)
        _require(_sha256_file(path) == expected, "INDEX_INPUT_DIGEST_MISMATCH", rel)
    for rel, expected in sorted(outputs.items()):
        path = root / rel
        _require(path.is_file(), "INDEX_OUTPUT_MISSING", rel)
        _require(_sha256_file(path) == expected, "INDEX_OUTPUT_DIGEST_MISMATCH", rel)
    _require(INDEX_OUTPUT in outputs, "RETRIEVAL_INDEX_NOT_IN_MANIFEST")
    _require(not manifest.get("issues"), "INDEX_MANIFEST_HAS_ISSUES")
    return {
        "index_version": manifest.get("index_version"),
        "snapshot_version": manifest.get("snapshot_version"),
        "input_count": len(inputs),
        "output_count": len(outputs),
    }


def batch_file_digests(root=ROOT):
    root = Path(root)
    digests = {}
    for rel in BATCH_FILES:
        path = root / rel
        _require(path.is_file(), "MISSING_BATCH_FILE", rel)
        digests[rel] = _sha256_file(path)
    return digests


def precheck_display(
        root=ROOT, *, sources=None, bundle=None, js_values=None):
    root = Path(root)
    if sources is None:
        sources = load_display_sources(root)
    version = validate_display_sources(sources, root)
    if bundle is None or js_values is None:
        loaded_bundle, loaded_js = load_display_outputs(root)
        if bundle is None:
            bundle = loaded_bundle
        if js_values is None:
            js_values = loaded_js
    validate_display_bundle(bundle, sources, version)
    validate_display_js(js_values, sources, version)
    validate_display_conservation(sources, root)
    quote_summary = validate_display_quotes(sources["brush"], root)
    index_summary = validate_index_manifest(root)
    files = batch_file_digests(root)
    for rel in TWO_TXT:
        _require(files.get(rel), "MISSING_TXT", rel)
    return {
        "passed": True,
        "version": version,
        "views": len(SOURCE_JSON),
        "scripts": len(JS_OUTPUTS),
        "txt": len(TWO_TXT),
        "quotes": quote_summary["quotes"],
        "evidence_items": quote_summary["evidence_items"],
        "index": index_summary,
        "files": files,
    }


def validate_gold_lock(lock):
    _require(isinstance(lock, dict), "GOLD_LOCK_INVALID", "NOT_MAPPING")
    required = {
        "schema", "sample_digest", "source_version", "seed",
        "sealed_blind_digest", "predictions_digest", "disagreements",
        "gold", "evaluation", "passed", "blocked_items", "lock_digest",
    }
    _require(required <= set(lock), "GOLD_LOCK_INVALID", "MISSING_FIELDS")
    _require(lock.get("schema") == "gold-lock-v1",
             "GOLD_LOCK_INVALID", "SCHEMA_MISMATCH")
    body = {key: deepcopy(value) for key, value in lock.items()
            if key != "lock_digest"}
    _require(_digest_object(body) == lock.get("lock_digest"),
             "GOLD_LOCK_INVALID", "LOCK_DIGEST_MISMATCH")
    disagreements = lock.get("disagreements")
    gold = lock.get("gold")
    _require(isinstance(disagreements, list)
             and all(isinstance(key, str) and key for key in disagreements)
             and len(set(disagreements)) == len(disagreements),
             "GOLD_LOCK_INVALID", "INVALID_DISAGREEMENTS")
    _require(isinstance(gold, dict) and gold,
             "GOLD_LOCK_INVALID", "MISSING_GOLD")
    for key in disagreements:
        row = gold.get(key)
        _require(isinstance(row, dict), "GOLD_LOCK_INVALID",
                 f"DISAGREEMENT_MISSING_GOLD:{key}")
        _require(row.get("status") == "adjudicated"
                 and row.get("adjudicated") is True,
                 "GOLD_LOCK_INVALID", f"DISAGREEMENT_NOT_ADJUDICATED:{key}")
        reviewer = str(row.get("reviewer") or "").strip()
        adjudicator = str(row.get("adjudicator") or "").strip()
        _require(reviewer and adjudicator, "GOLD_LOCK_INVALID",
                 f"MISSING_REVIEWER:{key}")
        _require(reviewer.casefold() != adjudicator.casefold(),
                 "GOLD_LOCK_INVALID", f"ADJUDICATOR_NOT_INDEPENDENT:{key}")
        _require(str(row.get("adjudication_reason") or "").strip(),
                 "GOLD_LOCK_INVALID", f"MISSING_ADJUDICATION_REASON:{key}")
    disagreement_set = set(disagreements)
    for key, row in gold.items():
        _require(isinstance(row, dict), "GOLD_LOCK_INVALID",
                 f"INVALID_GOLD_ROW:{key}")
        _require(str(row.get("reviewer") or "").strip(),
                 "GOLD_LOCK_INVALID", f"MISSING_REVIEWER:{key}")
        _require(str(row.get("reason") or "").strip(),
                 "GOLD_LOCK_INVALID", f"MISSING_REASON:{key}")
        if key in disagreement_set:
            continue
        _require(row.get("status") == "agreed"
                 and row.get("adjudicated") is False,
                 "GOLD_LOCK_INVALID", f"UNDECLARED_DISAGREEMENT:{key}")
    evaluation = lock.get("evaluation")
    _require(isinstance(evaluation, dict), "GOLD_LOCK_INVALID",
             "MISSING_EVALUATION")
    blocked = evaluation.get("blocked_items")
    _require(isinstance(blocked, list), "GOLD_LOCK_INVALID",
             "MISSING_EVALUATION_BLOCKED")
    _require(lock.get("blocked_items") == blocked, "GOLD_LOCK_INVALID",
             "BLOCKED_ITEMS_MISMATCH")
    _require(lock.get("passed") is evaluation.get("passed"),
             "GOLD_LOCK_INVALID", "PASS_FLAG_MISMATCH")
    _require(lock.get("passed") is (not blocked), "GOLD_LOCK_INVALID",
             "PASS_BLOCKED_MISMATCH")
    core = evaluation.get("core")
    _require(isinstance(core, dict), "GOLD_LOCK_INVALID", "MISSING_CORE")
    threshold = evaluation.get("threshold")
    _require(isinstance(threshold, (int, float)) and threshold >= 0.90,
             "GOLD_LOCK_INVALID", "THRESHOLD_RELAXED")
    denominator = core.get("denominator")
    micro = core.get("micro_f1")
    if denominator == 0:
        _require(micro is None, "GOLD_LOCK_INVALID", "ZERO_DENOMINATOR_NOT_NA")
        _require("CORE_MICRO_F1_ZERO_DENOMINATOR" in blocked,
                 "GOLD_LOCK_INVALID", "ZERO_DENOMINATOR_NOT_BLOCKED")
    else:
        expected = (2 * core.get("tp", 0)) / denominator
        _require(isinstance(micro, (int, float))
                 and abs(micro - expected) <= 1e-12,
                 "GOLD_LOCK_INVALID", "MICRO_F1_MISMATCH")
    if lock.get("passed") is True:
        _require(not blocked, "GOLD_LOCK_INVALID", "PASSED_WITH_BLOCKS")
    return True


def _make_lock(sample, labeling, predictions, gold_report):
    if not gold_report.get("passed"):
        codes = ",".join(gold_report.get("blocked_items") or ["UNKNOWN_BLOCK"])
        raise AssertionError(f"GOLD_LOCK_BLOCKED: {codes}")
    lock = {
        "schema": "gold-lock-v1",
        "sample_digest": sample.get("digest"),
        "source_version": sample.get("source_version"),
        "seed": sample.get("seed"),
        "sealed_blind_digest": labeling.get("sealed_blind_digest"),
        "predictions_digest": labeling.get("predictions_digest"),
        "disagreements": sorted(labeling.get("disagreements") or []),
        "gold": deepcopy(labeling.get("gold") or {}),
        "evaluation": deepcopy(gold_report),
        "passed": gold_report.get("passed"),
        "blocked_items": list(gold_report.get("blocked_items") or []),
    }
    lock["lock_digest"] = _digest_object(lock)
    validate_gold_lock(lock)
    return lock


def lock_gold(sample, labeling, predictions=None, threshold=None):
    from audit import sampling

    effective = sampling.CORE_MICRO_F1_MIN if threshold is None else threshold
    report = sampling.evaluate_gold(
        sample, labeling, predictions, threshold=effective
    )
    return _make_lock(sample, labeling, predictions, report)


def verify_file_digests(root, expected):
    root = Path(root)
    _require(root.is_dir(), "RESTORE_DIRECTORY_MISSING", str(root))
    actual = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            actual[path.relative_to(root).as_posix()] = _sha256_file(path)
    expected_names = set(expected)
    actual_names = set(actual)
    _require(actual_names == expected_names, "FILE_SET_MISMATCH",
             f"missing={sorted(expected_names - actual_names)},"
             f"extra={sorted(actual_names - expected_names)}")
    for rel in sorted(expected_names):
        _require(actual[rel] == expected[rel], "DIGEST_MISMATCH", rel)
    return actual


def restore_and_verify(active):
    from pipeline.build import BuildManifest, restore

    try:
        if isinstance(active, BuildManifest):
            ref = active
            restored = restore(active)
        else:
            restored = restore(active)
            store_path = Path(active)
            if not store_path.is_absolute():
                store_path = ROOT / store_path
            pointer = json.loads(
                (store_path / "active.json").read_text(encoding="utf-8")
            )
            ref = BuildManifest(**pointer["active"])
        manifest_path = ref.root / "manifest.json"
        _require(manifest_path.is_file(), "RESTORE_MANIFEST_MISSING",
                 str(ref.root))
        _require(_sha256_file(manifest_path) == ref.digest,
                 "RESTORE_MANIFEST_DIGEST_MISMATCH", str(ref.root))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected = dict(manifest.get("outputs") or {})
        expected["manifest.json"] = ref.digest
        files = verify_file_digests(restored, expected)
    except AssertionError:
        raise
    except Exception as exc:
        raise AssertionError(
            f"RESTORE_FAILED: {type(exc).__name__}: {exc}"
        ) from exc
    return {
        "manifest": ref,
        "restored": Path(restored),
        "files": files,
        "passed": True,
    }


def run_orthogonal_checks(root=ROOT):
    from audit import person_recall, theme_quality

    recall = person_recall.person_recall(root)
    person_recall.validate_person_recall(recall)
    surnames = person_recall.surname_diff(root)
    person_recall.validate_surname_diff(surnames)
    contexts = person_recall.context_recall(root)
    person_recall.validate_context_recall(contexts)
    saturation = person_recall.saturation(root)
    person_recall.validate_saturation(saturation)
    blind = person_recall.compare_blind(root)
    person_recall.validate_compare_blind(blind)
    themes = theme_quality.theme_quality(root)
    priors = theme_quality.scan_priors(root)
    blocked = []
    if not recall["passed"]:
        blocked.extend(recall["blocked_items"] or ["PERSON_RECALL_FAILED"])
    if surnames["unresolved_count"] > 0:
        blocked.append("SURNAME_UNRESOLVED")
    if not contexts["passed"]:
        blocked.extend(contexts["blocked_items"] or ["CONTEXT_RECALL_FAILED"])
    if contexts.get("needs_vocabulary_update_count", 0) > 0:
        blocked.append("CONTEXT_VOCABULARY_GAP")
    if not saturation["passed"]:
        blocked.extend(saturation["blocked_items"] or ["SATURATION_FAILED"])
    if not blind["passed"]:
        blocked.extend(blind["blocked_items"] or ["COMPARE_BLIND_FAILED"])
    if not themes["passed"]:
        blocked.extend(themes["issues"] or ["THEME_QUALITY_FAILED"])
    if not priors["passed"]:
        blocked.extend(priors["issues"] or ["PRIOR_SCAN_FAILED"])
    return {
        "person_recall": recall,
        "surname_diff": surnames,
        "context_recall": contexts,
        "saturation": saturation,
        "compare_blind": blind,
        "themes": themes,
        "priors": priors,
        "blocked_items": sorted(set(blocked)),
        "passed": not blocked,
    }


def evaluate_gold(
        corpus=ROOT, gold=None, outputs=None, *,
        sample=None, labeling=None, predictions=None, threshold=None):
    """Evaluate AC-26 independently and return the full gate report.

    A mapping passed as ``corpus`` is treated as a frozen sample for direct
    compatibility with ``audit.sampling.evaluate_gold``.  A project root (or
    path) runs G01-G10, the five orthogonal checks, theme/interaction checks,
    the frozen 150-event relation blind review, graph coverage, display
    contract precheck and gold lock in one report.
    """
    from audit import graph_quality, integrity, sampling

    effective = sampling.CORE_MICRO_F1_MIN if threshold is None else threshold
    if isinstance(corpus, dict):
        frozen = sample if sample is not None else corpus
        lab = labeling if labeling is not None else gold
        pred = predictions if predictions is not None else outputs
        return sampling.evaluate_gold(
            frozen, lab, pred, threshold=effective
        )

    root = Path(corpus)
    frozen = sample if sample is not None else sampling.freeze_sample(root)
    if labeling is None:
        labeling = gold
    if predictions is None:
        predictions = outputs
    if predictions is None:
        loaded_corpus = sampling.load_corpus(root)
        predictions = sampling.predictions_from_corpus(loaded_corpus, frozen)

    gold_report = sampling.evaluate_gold(
        frozen, labeling, predictions, threshold=effective
    )
    blocked = list(gold_report.get("blocked_items") or [])
    issues = list(gold_report.get("issues") or [])

    integrity_report = integrity.check_integrity(root)
    if not integrity_report["passed"]:
        for item, count in integrity_report["counts"].items():
            if count:
                blocked.append(f"INTEGRITY:{item}")
                issues.append(f"{item}={count}")

    try:
        orthogonal = run_orthogonal_checks(root)
        blocked.extend(orthogonal["blocked_items"])
    except AssertionError as exc:
        orthogonal = {"passed": False, "blocked_items": [str(exc)]}
        blocked.append("ORTHOGONAL_INVALID")
        issues.append(str(exc))

    relation_report = graph_quality.graph_quality(
        frozen, labeling, predictions, threshold=effective
    )
    blocked.extend(relation_report.get("blocked_items") or [])
    issues.extend(relation_report.get("issues") or [])

    coverage_report = graph_quality.audit_coverage(root)
    blocked.extend(coverage_report.get("blocked_items") or [])
    issues.extend(coverage_report.get("issues") or [])

    try:
        display_report = precheck_display(root)
    except AssertionError as exc:
        display_report = {"passed": False, "issues": [str(exc)]}
        blocked.append("DISPLAY_CONTRACT_INVALID")
        issues.append(str(exc))

    lock = None
    if gold_report.get("passed"):
        try:
            lock = _make_lock(frozen, labeling, predictions, gold_report)
        except AssertionError as exc:
            blocked.append("GOLD_LOCK_INVALID")
            issues.append(str(exc))

    blocked = sorted(set(item for item in blocked if item))
    passed = not blocked
    return {
        "schema": "independent-gold-v1",
        "root": str(root),
        "seed": frozen.get("seed"),
        "sample_digest": frozen.get("digest"),
        "gold": gold_report,
        "integrity": integrity_report,
        "orthogonal": orthogonal,
        "relations": relation_report,
        "coverage": coverage_report,
        "display": display_report,
        "lock": lock,
        "blocked_items": blocked,
        "issues": issues,
        "blocked": not passed,
        "passed": passed,
        "c3_ready": passed,
    }


def assert_gold(report):
    if not isinstance(report, dict) or report.get("passed") is not True:
        codes = (report or {}).get("blocked_items") or ["UNKNOWN_BLOCK"]
        raise AssertionError("GOLD_BLOCKED: " + ",".join(codes))
    return True


assert_independent = assert_gold

__all__ = [
    "BATCH_FILES",
    "JS_OUTPUTS",
    "ROOT",
    "SOURCE_JSON",
    "TABLES",
    "TWO_TXT",
    "assert_gold",
    "assert_independent",
    "batch_file_digests",
    "evaluate_gold",
    "load_display_outputs",
    "load_display_sources",
    "lock_gold",
    "parse_js_text",
    "precheck_display",
    "restore_and_verify",
    "run_orthogonal_checks",
    "validate_display_bundle",
    "validate_display_conservation",
    "validate_display_js",
    "validate_display_quotes",
    "validate_display_sources",
    "validate_gold_lock",
    "validate_index_manifest",
    "verify_file_digests",
]
