"""Task 1.7.7 / AC-27：独立回读六份 JS、views.json 与引文证据。"""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]

SOURCES = {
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
CIRCLES = ("书画同道", "金石考古", "诗文师友", "出版传媒", "教育弟子", "政商护持")
BATCH_FIELDS = ("document_id", "layout_id", "source", "converter", "offsets")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def read_json(path):
    path = Path(path)
    require(path.is_file(), f"missing file: {path}")
    raw = path.read_bytes()
    require(not raw.startswith(b"\xef\xbb\xbf"), f"BOM not allowed: {path}")
    text = raw.decode("utf-8")
    require("\ufffd" not in text and "??" not in text,
            f"invalid replacement or question marks: {path}")

    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(text, object_pairs_hook=unique_keys)


def read_text_file(path):
    path = Path(path)
    require(path.is_file(), f"missing file: {path}")
    raw = path.read_bytes()
    require(not raw.startswith(b"\xef\xbb\xbf"), f"BOM not allowed: {path}")
    text = raw.decode("utf-8")
    require("\ufffd" not in text, f"invalid replacement: {path}")
    return text


def dump(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    )


def load_sources(root=ROOT):
    root = Path(root)
    sources = {}
    for key, relative in SOURCES.items():
        sources[key] = read_json(root / relative)
    return sources


def expected_version(sources):
    versions = []
    for key in ("overview", "labels", "brush"):
        meta = sources[key].get("meta")
        require(isinstance(meta, dict), f"missing meta: {key}")
        version = meta.get("version")
        require(isinstance(version, str) and version, f"missing version: {key}")
        versions.append(version)
    require(len(set(versions)) == 1, "view versions disagree")
    return versions[0]


def validate_sources(sources, root=ROOT):
    root = Path(root)
    require(isinstance(sources, dict) and set(sources) == set(SOURCES),
            "source view set changed")
    version = expected_version(sources)
    atlas = sources["atlas"]
    provenance = atlas.get("provenance")
    require(isinstance(provenance, dict), "missing atlas provenance")
    for field in BATCH_FIELDS:
        value = provenance.get(field)
        require(isinstance(value, str) and value,
                f"missing atlas provenance field: {field}")
    events_path = root / "data/hbh_events_raw.json"
    require(events_path.is_file(), "missing event source table")
    events_table = read_json(events_path)
    require(events_table.get("provenance") == provenance,
            "atlas provenance disagrees with event batch")
    return version


def validate_bundle(bundle, sources, version):
    require(isinstance(bundle, dict), "views.json must be an object")
    require(set(bundle) == {"version", "views"}, "views.json keys changed")
    require(bundle.get("version") == version, "views.json version mismatch")
    views = bundle.get("views")
    require(isinstance(views, dict) and set(views) == set(SOURCES),
            "views.json must contain six views")
    for key in SOURCES:
        require(views[key] == sources[key], f"views.json payload mismatch: {key}")


def parse_js_text(content, symbol, path="<memory>"):
    prefix = f"globalThis.{symbol} = "
    suffix = ";\n"
    require(content.startswith(prefix), f"missing unique assignment prefix: {path}")
    require(content.endswith(suffix), f"missing assignment terminator: {path}")
    require(content.count("globalThis.") == 1, f"multiple global assignments: {path}")
    require(content.count(f"globalThis.{symbol}") == 1,
            f"multiple symbol assignments: {path}")
    expression = content[len(prefix):-len(suffix)]
    require("\n" not in expression, f"unexpected assignment break: {path}")

    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"duplicate JS JSON key: {key}")
            result[key] = value
        return result

    try:
        payload = json.loads(expression, object_pairs_hook=unique_keys)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"invalid JS payload JSON: {path}: {exc}") from exc
    require(content == f"globalThis.{symbol} = {dump(payload)};\n",
            f"JS assignment is not the single canonical assignment: {path}")
    return payload


def parse_js(path, symbol):
    return parse_js_text(read_text_file(path), symbol, path)


def load_outputs(root=ROOT):
    root = Path(root)
    bundle = read_json(root / VIEWS_PATH)
    js_values = {}
    for key, (symbol, relative) in JS_OUTPUTS.items():
        js_values[key] = parse_js(root / relative, symbol)
    return bundle, js_values


def validate_js_values(js_values, sources, version):
    require(set(js_values) == set(SOURCES), "JS view set changed")
    for key in SOURCES:
        require(js_values[key] == sources[key], f"JS payload mismatch: {key}")
        payload = js_values[key]
        if isinstance(payload, dict) and isinstance(payload.get("meta"), dict):
            declared = payload["meta"].get("version")
            if declared is not None:
                require(declared == version,
                        f"JS version mismatch: {key}")
    require(js_values["overview"]["meta"]["version"] == version,
            "overview JS version mismatch")
    require(js_values["labels"]["meta"]["version"] == version,
            "labels JS version mismatch")
    require(js_values["brush"]["meta"]["version"] == version,
            "brush JS version mismatch")


def validate_conservation(sources, root=ROOT):
    root = Path(root)
    overview = sources["overview"]
    metrics = overview["meta"]["metrics"]
    upstream = {
        "persons": len(read_json(root / "data/hbh_persons.json")["outputs"]["persons"]),
        "interactions": len(read_json(
            root / "data/hbh_interactions.json")["outputs"]["interactions"]),
        "locations": len(read_json(
            root / "data/hbh_locations.json")["outputs"]["locations"]),
        "creations": len(read_json(
            root / "data/hbh_creations.json")["outputs"]["creations"]),
        "topics": len(read_json(root / "data/hbh_topics.json")["outputs"]["topics"]),
        "kgEdges": len(read_json(
            root / "data/hbh_knowledge_graph.json")["outputs"]["edges"]),
    }
    require(metrics == upstream, "overview metrics disagree with upstream lengths")

    interaction_rows = read_json(
        root / "data/hbh_interactions.json")["outputs"]["interactions"]
    river = sources["river"]
    require(river["layerNames"] == list(CIRCLES), "river layer names changed")
    year_rows = river["years"]
    require(len(year_rows) == 91, "river must cover 91 years")
    require([row["year"] for row in year_rows] == list(range(1865, 1956)),
            "river years out of order")
    require(sum(row["total"] for row in year_rows) == len(interaction_rows),
            "river annual total disagrees with interactions")
    for row in year_rows:
        require(set(row["layers"]) == set(CIRCLES), "river year layers changed")
        require(row["total"] == sum(row["layers"].values()),
                "river year total disagrees with layer sum")
    river_person_ids = {row["person_id"] for row in river["persons"]}
    require(river_person_ids == {row["person_id"] for row in interaction_rows},
            "river person set disagrees with interactions")
    by_year = {}
    for row in interaction_rows:
        by_year.setdefault(row["year"], Counter())[row["circle"]] += 1
    for row in year_rows:
        for circle in CIRCLES:
            require(row["layers"][circle] == by_year.get(row["year"], Counter())[circle],
                    "river layer count disagrees with interactions")

    journey = sources["journey"]
    require(len(journey["years"]) == 91, "journey must cover 91 years")
    require([row["year"] for row in journey["years"]] == list(range(1865, 1956)),
            "journey years out of order")
    cities = journey["cities"]
    require(isinstance(cities, dict) and cities, "journey cities missing")
    for anchor in journey["anchors"]:
        require(anchor["place"] in cities, "journey anchor place not in cities")
    for move in journey["moves"]:
        require(move["from"] in cities, "journey move from not in cities")
        require(move["to"] in cities, "journey move to not in cities")
    for travel in journey["travels"]:
        require(travel["place"] in cities, "journey travel place not in cities")

    labels = sources["labels"]
    require(labels["meta"]["statsEditable"] is False,
            "labels must not be statistic-editable")
    require("metrics" not in labels["labels"], "labels cannot carry metrics")


def _evidence_map(root):
    events_table = read_json(Path(root) / "data/hbh_events_raw.json")
    return {row["event_id"]: row for row in events_table["outputs"]["events"]}


def validate_quotes(brush, root=ROOT):
    root = Path(root)
    simplified_lines = read_text_file(
        root / "data/huangbinhong_simplified.txt").splitlines()
    paras_lines = read_text_file(
        root / "data/paras_with_pages.txt").splitlines()
    paragraphs = read_json(root / "data/paragraphs.json")
    para_index = {row["para_id"]: index for index, row in enumerate(paragraphs)}
    events = _evidence_map(root)

    quotes = brush.get("quotes")
    require(isinstance(quotes, list) and quotes, "brush quotes missing")
    for quote in quotes:
        text_value = quote.get("quote")
        line_number = quote.get("line")
        require(isinstance(text_value, str) and text_value, "blank brush quote")
        require(type(line_number) is int and 1 <= line_number <= len(simplified_lines),
                "brush quote line out of range")
        require(quote.get("lineText") == simplified_lines[line_number - 1],
                "brush quote lineText disagrees with simplified text")
        require(text_value in simplified_lines[line_number - 1],
                f"brush quote not on cited line: {line_number}")
        event = events.get(quote.get("event_id"))
        require(event is not None, f"brush quote event missing: {quote.get('event_id')}")
        require(text_value in event.get("text", ""),
                "brush quote not in event text")
        require(quote.get("year") == event.get("year"),
                "brush quote year disagrees with event")
        require(quote.get("page") == event.get("page"),
                "brush quote page disagrees with event")

    evidence_items = []
    for panel in brush.get("panels", []):
        evidence_items.extend(panel.get("annotations", []))
        evidence_items.extend(panel.get("hotspots", []))
    evidence_items.extend(brush.get("hotspots", []))
    evidence_items.extend(brush.get("nodes", []))
    require(evidence_items, "brush evidence annotations missing")
    for item in evidence_items:
        excerpt = item.get("excerpt")
        line_number = item.get("line")
        require(isinstance(excerpt, str) and excerpt, "blank brush excerpt")
        require(type(line_number) is int and 1 <= line_number <= len(simplified_lines),
                "brush excerpt line out of range")
        require(item.get("lineText") == simplified_lines[line_number - 1],
                "brush excerpt lineText disagrees with simplified text")
        require(excerpt in simplified_lines[line_number - 1],
                f"brush excerpt not on cited line: {line_number}")
        event = events.get(item.get("event_id"))
        require(event is not None, f"brush excerpt event missing: {item.get('event_id')}")
        require(excerpt in event.get("text", ""),
                "brush excerpt not in event text")
        require(item.get("year") == event.get("year"),
                "brush excerpt year disagrees with event")
        require(item.get("page") == event.get("page"),
                "brush excerpt page disagrees with event")
        require(item.get("para_id") == event.get("para_id"),
                "brush excerpt para_id disagrees with event")

    cited_events = [events[q["event_id"]] for q in quotes]
    cited_events.extend(events[item["event_id"]] for item in evidence_items)
    for event in cited_events:
        para_id = event.get("para_id")
        require(para_id in para_index, f"cited paragraph missing: {para_id}")
        para_line = paras_lines[para_index[para_id]]
        require(para_line.startswith(f"{event['page']}\t"),
                f"paragraph page disagrees with paras_with_pages: {para_id}")
        require(event.get("raw_text", "") in para_line,
                f"event raw text not found in paras_with_pages: {para_id}")


def check_views(root=ROOT):
    root = Path(root)
    sources = load_sources(root)
    version = validate_sources(sources, root)
    bundle, js_values = load_outputs(root)
    validate_bundle(bundle, sources, version)
    validate_js_values(js_values, sources, version)
    validate_conservation(sources, root)
    validate_quotes(js_values["brush"], root)
    return {
        "version": version,
        "views": len(sources),
        "files": len(js_values) + 1,
        "quotes": len(js_values["brush"]["quotes"]),
    }


class ViewsChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = load_sources(ROOT)
        cls.version = validate_sources(cls.sources, ROOT)
        cls.bundle, cls.js_values = load_outputs(ROOT)

    def test_real_outputs_match_six_sources_and_quotes(self):
        summary = check_views(ROOT)
        self.assertEqual(summary["views"], 6)
        self.assertEqual(summary["files"], 7)
        self.assertEqual(self.bundle["views"]["journey"], self.sources["journey"])
        self.assertEqual(self.js_values["overview"], self.sources["overview"])
        self.assertTrue(self.js_values["labels"]["meta"]["statsEditable"] is False)
        print("AC-27 views:", summary)

    def test_missing_view_or_js_is_rejected(self):
        missing_view = deepcopy(self.bundle)
        missing_view["views"].pop("journey")
        with self.assertRaisesRegex(AssertionError, "six views"):
            validate_bundle(missing_view, self.sources, self.version)
        missing_source = dict(self.sources)
        missing_source.pop("brush")
        with self.assertRaisesRegex(AssertionError, "source view set"):
            validate_sources(missing_source, ROOT)

    def test_mutated_output_is_rejected_by_independent_validator(self):
        mutated_overview = deepcopy(self.sources["overview"])
        mutated_overview["meta"]["metrics"]["persons"] += 1
        mutated_js = dict(self.js_values)
        mutated_js["overview"] = mutated_overview
        with self.assertRaisesRegex(AssertionError, "JS payload mismatch"):
            validate_js_values(mutated_js, self.sources, self.version)

        mutated_journey = deepcopy(self.sources["journey"])
        mutated_journey["years"].pop()
        mutated_bundle = deepcopy(self.bundle)
        mutated_bundle["views"]["journey"] = mutated_journey
        with self.assertRaisesRegex(AssertionError, "views.json payload mismatch"):
            validate_bundle(mutated_bundle, self.sources, self.version)

    def test_mutated_js_assignment_is_rejected(self):
        relative = ROOT / JS_OUTPUTS["journey"][1]
        text = read_text_file(relative)
        duplicated = text + text
        with self.assertRaisesRegex(AssertionError, "multiple global assignments"):
            parse_js_text(duplicated, "LIFE_JOURNEY", relative)

    def test_tampered_quote_and_missing_file_are_rejected(self):
        bad_brush = deepcopy(self.sources["brush"])
        bad_brush["quotes"][0]["quote"] = "伪造引文"
        with self.assertRaisesRegex(AssertionError, "not on cited line"):
            validate_quotes(bad_brush, ROOT)
        bad_line = deepcopy(self.sources["brush"])
        bad_line["quotes"][0]["line"] = 9999999
        with self.assertRaisesRegex(AssertionError, "line out of range"):
            validate_quotes(bad_line, ROOT)
        missing_root = ROOT / "tests/__missing_views_probe__"
        with self.assertRaisesRegex(AssertionError, "missing file"):
            load_outputs(missing_root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
