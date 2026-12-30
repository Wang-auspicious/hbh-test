"""Project one verified C2 batch into the six presentation data views.

The projection is deliberately read-only: ``build_views`` validates the batch
and the first-layer integrity result, then ``project_views`` derives the
journey, overview, custom labels, atlas, river and brush payloads.  Callers
receive serialized artifacts and write them at the candidate boundary.
"""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

from audit.integrity import check_integrity
from pipeline.environment import ROOT, read_text


PATHS = {
    "events": "data/hbh_events_raw.json",
    "topics": "data/hbh_topics.json",
    "sources": "data/hbh_source_layer.json",
    "graph": "data/hbh_knowledge_graph.json",
    "interactions": "data/hbh_interactions.json",
    "persons": "data/hbh_persons.json",
    "creations": "data/hbh_creations.json",
    "locations": "data/hbh_locations.json",
    "residences": "data/hbh_residences.json",
    "places": "data/places.json",
    "aliases": "data/alias_map.json",
    "artworks": "data/artworks.json",
    "circles": "config/circles.json",
    "density": "data/hbh_density.json",
}

_REQUIRED = (
    "events", "topics", "sources", "graph", "interactions", "persons",
    "creations", "locations", "residences", "places", "aliases",
    "artworks", "circles",
)
_PATH_TO_KEY = {value: key for key, value in PATHS.items()}
_ALIASES = {
    "hbh_events_raw": "events", "event_table": "events",
    "source_layer": "sources", "hbh_source_layer": "sources",
    "hbh_topics": "topics", "hbh_knowledge_graph": "graph", "graph_table": "graph",
    "hbh_interactions": "interactions", "people": "persons",
    "hbh_persons": "persons", "hbh_creations": "creations",
    "hbh_locations": "locations", "hbh_residences": "residences",
    "alias_map": "aliases", "hbh_density": "density",
}
_BATCH_KEYS = ("document_id", "layout_id", "source", "converter", "offsets")
_CIRCLE_ORDER = ("书画同道", "金石考古", "诗文师友", "出版传媒", "教育弟子", "政商护持")
_LABEL_CATEGORIES = (
    "topics", "circles", "screens", "places", "interactionTypes", "sources",
)
_FORBIDDEN_LABEL_KEYS = frozenset({
    "metrics", "counts", "stats", "statistics", "total", "totals", "numbers",
    "persons", "interactions", "locations", "creations", "topicsStats", "kgEdges",
})
_INTEGRITY_INPUTS = {
    "data/hbh_events_raw.json": "events",
    "data/hbh_topics.json": "topics",
    "data/hbh_source_layer.json": "sources",
    "data/hbh_knowledge_graph.json": "graph",
    "data/hbh_interactions.json": "interactions",
    "data/hbh_persons.json": "persons",
    "data/hbh_creations.json": "creations",
    "data/hbh_locations.json": "locations",
    "data/hbh_residences.json": "residences",
    "data/places.json": "places",
    "data/alias_map.json": "aliases",
}
_GRAPH_INPUTS = (
    "data/hbh_events_raw.json", "data/hbh_source_layer.json",
    "data/hbh_persons.json", "data/hbh_interactions.json",
    "data/places.json", "data/hbh_locations.json",
    "data/artworks.json", "data/hbh_creations.json",
)
_SOCIAL_INPUTS = (
    "data/hbh_events_raw.json", "data/alias_map.json",
    "data/hbh_source_layer.json", "config/circles.json",
)
_OUTPUT_FILES = {
    "journey": ("data/life_journey.json", "web/data/life_journey.js"),
    "overview": ("web/data/hbh_overview_data.js",),
    "labels": ("web/data/hbh_custom_labels.js",),
    "atlas": ("web/data/hbh_atlas_data.js",),
    "river": ("web/data/hbh_river_data.js",),
    "brush": ("web/data/hbh_brush_data.js",),
}
_JS_NAMES = {
    "journey": "LIFE_JOURNEY",
    "overview": "HBH_OVERVIEW",
    "labels": "HBH_CUSTOM_LABELS",
    "atlas": "HBH_ATLAS",
    "river": "HBH_RIVER",
    "brush": "HBH_BRUSH",
}
_QUOTE_RE = re.compile(r"[“「]([^”」]{4,80})[”」]")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _sha256(data):
    return sha256(data).hexdigest()


def load_tables(root=ROOT):
    """Read every required C2 table from one project root."""
    root = Path(root)
    loaded = {}
    for key in _REQUIRED:
        path = root / PATHS[key]
        _require(path.is_file(), f"missing table: {PATHS[key]}")
        loaded[key] = json.loads(read_text(path))
    return loaded


def _canonical_tables(tables):
    _require(isinstance(tables, dict), "tables must be a mapping")
    result = {}
    for raw_key, value in tables.items():
        key = raw_key
        if isinstance(key, Path):
            key = key.as_posix()
        if key in PATHS:
            canonical = key
        elif key in _PATH_TO_KEY:
            canonical = _PATH_TO_KEY[key]
        elif key in _ALIASES:
            canonical = _ALIASES[key]
        else:
            normalized = str(key).replace("\\", "/")
            if normalized.startswith("./"):
                normalized = normalized[2:]
            if normalized in _PATH_TO_KEY:
                canonical = _PATH_TO_KEY[normalized]
            else:
                canonical = _ALIASES.get(Path(normalized).stem, normalized)
        if canonical not in PATHS:
            continue
        _require(canonical not in result, f"duplicate table: {canonical}")
        result[canonical] = value
    return result


def _normalize_inputs(tables, graph):
    normalized = _canonical_tables(tables)
    if graph is not None:
        normalized["graph"] = graph
    for key in _REQUIRED:
        _require(key in normalized, f"missing table: {key}")
    return normalized


def _rows(table, name):
    _require(isinstance(table, dict), f"invalid table: {name}")
    outputs = table.get("outputs")
    _require(isinstance(outputs, dict) and name in outputs, f"missing output: {name}")
    rows = outputs[name]
    _require(isinstance(rows, list), f"invalid output list: {name}")
    return rows


def _validate_envelope(key, table, root):
    _require(isinstance(table, dict), f"invalid table: {key}")
    _require(isinstance(table.get("outputs"), dict), f"missing outputs: {key}")
    _require(isinstance(table.get("counts"), dict), f"missing counts: {key}")
    _require(isinstance(table.get("provenance"), dict), f"missing provenance: {key}")
    _require(isinstance(table.get("issues", []), list), f"invalid issues: {key}")
    provenance = table["provenance"]
    for field in _BATCH_KEYS:
        _require(isinstance(provenance.get(field), str) and provenance[field],
                 f"missing provenance field {field}: {key}")

    expected_lists = {
        "events": "events", "topics": "topics", "sources": "sources",
        "interactions": "interactions", "persons": "persons",
        "creations": "creations", "locations": "locations",
        "places": "places", "aliases": "aliases", "artworks": "artworks",
    }
    if key in expected_lists:
        name = expected_lists[key]
        rows = _rows(table, name)
        _require(table["counts"].get(name) == len(rows),
                 f"count mismatch: {key}/{name}")

    if key == "graph":
        nodes = _rows(table, "nodes")
        edges = _rows(table, "edges")
        node_counts = table["counts"].get("nodes")
        edge_counts = table["counts"].get("edges")
        _require(isinstance(node_counts, dict) and isinstance(edge_counts, dict),
                 "missing graph counts")
        _require(sum(node_counts.values()) == len(nodes), "graph node count mismatch")
        _require(sum(edge_counts.values()) == len(edges), "graph edge count mismatch")
        actual_nodes = Counter(n.get("kind") for n in nodes)
        actual_edges = Counter(e.get("type") for e in edges)
        _require(dict(actual_nodes) == {k: v for k, v in node_counts.items() if v},
                 "graph node count mismatch by kind")
        _require(dict(actual_edges) == {k: v for k, v in edge_counts.items() if v},
                 "graph edge count mismatch by type")

    if key == "circles":
        circles = table["outputs"].get("circles")
        _require(isinstance(circles, dict), "missing circles output")
        _require(table["counts"].get("persons") == len(circles), "circle person count mismatch")
        roles = sum(len(v.get("roles", [])) for v in circles.values())
        _require(table["counts"].get("roles") == roles, "circle role count mismatch")

    if key == "residences":
        outputs = table["outputs"]
        for name in ("periods", "daily_anchors", "annual_anchors", "residences", "candidates"):
            _require(isinstance(outputs.get(name), list), f"missing residence list: {name}")
            _require(table["counts"].get(name) == len(outputs[name]),
                     f"residence count mismatch: {name}")

    inputs = table.get("provenance", {}).get("inputs")
    if isinstance(inputs, dict):
        for rel, digest in inputs.items():
            _require(isinstance(rel, str) and isinstance(digest, str) and digest,
                     f"invalid input digest: {key}")
            target = Path(root) / rel
            _require(target.is_file(), f"missing referenced input: {rel}")
            _require(_sha256(target.read_bytes()) == digest,
                     f"input version mismatch: {key} -> {rel}")


def _validate_batch(tables, root):
    for key in _REQUIRED:
        _validate_envelope(key, tables[key], root)

    base = tables["events"]["provenance"]
    for key in _REQUIRED:
        provenance = tables[key]["provenance"]
        for field in _BATCH_KEYS:
            _require(provenance[field] == base[field],
                     f"mixed batch provenance: {key}/{field}")

    circle_version = tables["circles"]["provenance"].get("version")
    _require(isinstance(circle_version, str) and circle_version,
             "missing circle version")
    for key in ("persons", "interactions"):
        provenance = tables[key]["provenance"]
        _require(provenance.get("circle_version") == circle_version,
                 f"mixed circle version: {key}")
        inputs = provenance.get("inputs")
        _require(isinstance(inputs, dict) and set(_SOCIAL_INPUTS) <= set(inputs),
                 f"incomplete social inputs: {key}")

    persons_inputs = tables["persons"]["provenance"]["inputs"]
    interactions_inputs = tables["interactions"]["provenance"]["inputs"]
    _require(persons_inputs == interactions_inputs,
             "persons and interactions use different inputs")
    for key in ("persons", "interactions", "circles"):
        inputs = tables[key]["provenance"]["inputs"]
        required_inputs = (("data/hbh_events_raw.json", "data/alias_map.json")
                           if key == "circles" else _SOCIAL_INPUTS)
        for rel in required_inputs:
            target = Path(root) / rel
            _require(target.is_file(), f"missing social input: {rel}")
            _require(inputs.get(rel) == _sha256(target.read_bytes()),
                     f"social input version mismatch: {key} -> {rel}")
    graph_inputs = tables["graph"]["provenance"].get("inputs")
    _require(isinstance(graph_inputs, dict), "missing graph inputs")
    for rel in _GRAPH_INPUTS:
        target = Path(root) / rel
        _require(target.is_file(), f"missing graph input: {rel}")
        _require(graph_inputs.get(rel) == _sha256(target.read_bytes()),
                 f"graph input version mismatch: {rel}")

    event_rows = _rows(tables["events"], "events")
    events_ids = {r["event_id"] for r in event_rows}
    _require(len(events_ids) == len(event_rows), "duplicate event_id")
    source_ids = {r["event_id"] for r in _rows(tables["sources"], "sources")}
    _require(source_ids == events_ids, "source/event batch mismatch")
    topic_ids = {r["event_id"] for r in _rows(tables["topics"], "topics")}
    _require(topic_ids == events_ids, "topic/event batch mismatch")


def _verify_first_layer(root, tables, layer1):
    overrides = {
        rel: tables[key] for rel, key in _INTEGRITY_INPUTS.items()
    }
    result = check_integrity(root, overrides=overrides)
    _require(result.get("evaluated") is True and result.get("passed") is True,
             "first-layer integrity gate failed")
    _require(all(count == 0 for count in result.get("counts", {}).values()),
             "first-layer integrity violations present")
    _require(not result.get("issues"), "first-layer integrity issues present")
    if layer1 is not None:
        _require(isinstance(layer1, dict), "invalid first-layer result")
        _require(layer1.get("passed") is True and layer1.get("evaluated") is True,
                 "first-layer result not passed")
        counts = layer1.get("counts")
        _require(isinstance(counts, dict) and all(v == 0 for v in counts.values()),
                 "first-layer result contains violations")
        _require(not layer1.get("issues"), "first-layer result contains issues")
    return result


def _batch_version(tables):
    base = tables["events"]["provenance"]
    material = {field: base[field] for field in _BATCH_KEYS}
    material["inputs"] = {
        key: tables[key]["provenance"].get("inputs", {})
        for key in sorted(_REQUIRED) if key not in {"events", "places", "aliases"}
    }
    raw = json.dumps(material, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return _sha256(raw.encode("utf-8"))


def _circle_names(circles):
    defs = circles["outputs"]["circles"] if isinstance(circles, dict) and "outputs" in circles else circles
    _require(isinstance(defs, dict) and defs, "missing circles")
    if set(_CIRCLE_ORDER) <= set(defs):
        return list(_CIRCLE_ORDER)
    votes = set()
    for entry in defs.values():
        if isinstance(entry, dict) and isinstance(entry.get("votes"), dict):
            votes.update(entry["votes"])
    _require(set(_CIRCLE_ORDER) <= votes, "circle definitions missing six circles")
    return list(_CIRCLE_ORDER)


def build_journey(tables):
    places = _rows(tables["places"], "places")
    cities = {}
    place_id_to_name = {}
    for place in places:
        name = place.get("name")
        _require(isinstance(name, str) and name and name not in cities,
                 "invalid or duplicate place name")
        place_id_to_name[place.get("place_id")] = name
        cities[name] = {
            "place_id": place["place_id"],
            "name": name,
            "aliases": list(place.get("aliases", [])),
            "lat": place["lat"],
            "lng": place["lng"],
            "scenic_only": bool(place.get("scenic_only")),
        }
    locations = _rows(tables["locations"], "locations")
    for row in locations:
        place = row.get("place")
        if place not in cities:
            raise ValueError(f"location place not in cities: {place}")

    residences = tables["residences"]["outputs"]
    annual_anchors = residences["annual_anchors"]
    anchors = []
    year_rows = {}
    for anchor in annual_anchors:
        year = anchor["year"]
        _require(isinstance(year, int) and not isinstance(year, bool),
                 f"invalid annual anchor year: {year}")
        _require(year not in year_rows, "duplicate annual anchor")
        place_id = anchor.get("place_id")
        if place_id is None:
            _require(anchor.get("status") == "unresolved_transition",
                     f"resolved anchor missing place_id: {year}")
            year_rows[year] = {
                "year": year,
                "anchor": None,
                "place_id": None,
                "date": anchor.get("date"),
                "status": anchor.get("status"),
                "reason": anchor.get("reason"),
            }
            continue
        _require(place_id in place_id_to_name, f"unknown residence place_id: {place_id}")
        place = place_id_to_name[place_id]
        _require(place in cities, f"residence place not in cities: {place}")
        row = {
            "year": year,
            "date": anchor.get("date"),
            "place": place,
            "place_id": place_id,
            "residence_id": anchor.get("residence_id"),
            "status": anchor.get("status"),
        }
        year_rows[year] = row
        anchors.append(row)

    expected_years = list(range(1865, 1956))
    _require(len(expected_years) == 91, "journey year range changed")
    _require(set(year_rows) == set(expected_years),
             "annual anchors do not cover 1865..1955")
    years = [year_rows[year] for year in expected_years]
    _require(anchors, "journey has no resolved anchors")

    moves = []
    previous = None
    for anchor in anchors:
        if previous is not None and anchor["place"] != previous["place"]:
            _require(previous["place"] in cities and anchor["place"] in cities,
                     "move endpoint not in cities")
            moves.append({
                "year": anchor["year"],
                "date": anchor["date"],
                "from": previous["place"],
                "from_place_id": previous["place_id"],
                "to": anchor["place"],
                "to_place_id": anchor["place_id"],
            })
        previous = anchor

    travels = []
    for row in locations:
        if row.get("semantic_type") != "实际游历":
            continue
        place = row.get("place")
        _require(place in cities, f"travel place not in cities: {place}")
        travels.append({
            "location_id": row["location_id"],
            "event_id": row["event_id"],
            "year": row["year"],
            "date": row.get("date"),
            "date_raw": row.get("date_raw"),
            "place": place,
            "place_id": row.get("place_id"),
            "evidence": list(row.get("evidence", [])),
        })

    explicit_residences = []
    for row in locations:
        if row.get("semantic_type") != "居住":
            continue
        place = row.get("place")
        _require(place in cities, f"residence place not in cities: {place}")
        explicit_residences.append({
            "location_id": row["location_id"],
            "event_id": row["event_id"],
            "year": row["year"],
            "date": row.get("date"),
            "place": place,
            "place_id": row.get("place_id"),
            "evidence": list(row.get("evidence", [])),
        })

    return {
        "meta": {
            "years": 91,
            "start_year": 1865,
            "end_year": 1955,
            "anchors": len(anchors),
            "moves": len(moves),
            "travels": len(travels),
        },
        "cities": cities,
        "years": years,
        "anchors": anchors,
        "moves": moves,
        "travels": travels,
        "residences": explicit_residences,
        "periods": residences.get("periods", []),
    }


def _topic_names(topics):
    result = []
    for row in topics:
        for name in row.get("topics", []):
            if name not in result:
                result.append(name)
    return result


def _source_names(sources):
    result = []
    for row in sources:
        name = row.get("source_type")
        if name and name not in result:
            result.append(name)
    return result


def _validate_label_payload(payload):
    _require(isinstance(payload, dict), "invalid labels payload")
    _require(set(payload) == {"meta", "labels"}, "labels payload has unexpected sections")
    meta = payload["meta"]
    _require(isinstance(meta, dict), "invalid labels meta")
    _require(meta.get("kind") == "display_labels", "invalid labels kind")
    _require(meta.get("statsEditable") is False, "labels cannot edit statistics")
    _require(isinstance(meta.get("version"), str) and meta["version"], "missing labels version")
    labels = payload["labels"]
    _require(isinstance(labels, dict), "invalid labels mapping")
    _require(set(labels) == set(_LABEL_CATEGORIES), "label categories changed")
    for category, mapping in labels.items():
        _require(isinstance(mapping, dict) and mapping, f"invalid label category: {category}")
        for key, value in mapping.items():
            _require(key not in _FORBIDDEN_LABEL_KEYS, f"statistical label key: {key}")
            _require(isinstance(key, str) and key, f"invalid label key: {category}")
            _require(isinstance(value, str) and value.strip(),
                     f"label value must be a string: {category}/{key}")
            _require(not isinstance(value, (int, float, bool)),
                     f"label value cannot be numeric: {category}/{key}")


def build_labels(tables, version, overrides=None):
    topics = _rows(tables["topics"], "topics")
    interactions = _rows(tables["interactions"], "interactions")
    sources = _rows(tables["sources"], "sources")
    places = _rows(tables["places"], "places")

    labels = {
        "topics": {name: name for name in _topic_names(topics)},
        "circles": {name: name for name in _CIRCLE_ORDER},
        "screens": {
            "prologue": "卷首序幕",
            "map": "第一卷 生命舆图",
            "atlas": "第二卷 实景山水",
            "river": "第三卷 交游长河",
            "brush": "第四卷 五笔七墨",
        },
        "places": {row["name"]: row["name"] for row in places},
        "interactionTypes": {
            name: name for name in sorted({r["type"] for r in interactions})
        },
        "sources": {name: name for name in _source_names(sources)},
    }
    if overrides is not None:
        _require(isinstance(overrides, dict), "invalid label overrides")
        for category, values in overrides.items():
            _require(category in _LABEL_CATEGORIES and category in labels,
                     f"unknown label category: {category}")
            _require(isinstance(values, dict), f"invalid label overrides: {category}")
            for key, value in values.items():
                _require(key in labels[category], f"unknown label key: {category}/{key}")
                _require(isinstance(value, str) and value.strip(),
                         f"label values must be display strings: {category}/{key}")
                _require(not isinstance(value, (int, float, bool)),
                         f"label value cannot change a number: {category}/{key}")
                labels[category][key] = value
    payload = {
        "meta": {
            "version": version,
            "kind": "display_labels",
            "statsEditable": False,
        },
        "labels": labels,
    }
    _validate_label_payload(payload)
    return payload


def build_overview(tables, version):
    persons = _rows(tables["persons"], "persons")
    interactions = _rows(tables["interactions"], "interactions")
    locations = _rows(tables["locations"], "locations")
    creations = _rows(tables["creations"], "creations")
    topics = _rows(tables["topics"], "topics")
    graph_edges = _rows(tables["graph"], "edges")
    events = _rows(tables["events"], "events")

    metrics = {
        "persons": len(persons),
        "interactions": len(interactions),
        "locations": len(locations),
        "creations": len(creations),
        "topics": len(topics),
        "kgEdges": len(graph_edges),
    }
    year_counts = Counter(row["year"] for row in events)
    topic_counts = Counter()
    for row in topics:
        for name in row.get("topics", []):
            topic_counts[name] += 1
    circle_counts = Counter(row.get("circle") for row in interactions)
    source_counts = Counter(row.get("source_type") for row in _rows(tables["sources"], "sources"))
    return {
        "meta": {
            "version": version,
            "metrics": metrics,
        },
        "timeline": [
            {"year": year, "events": year_counts.get(year, 0)}
            for year in range(1865, 1956)
        ],
        "topics": [
            {"topic": name, "count": count}
            for name, count in topic_counts.most_common()
        ],
        "circles": [
            {"circle": name, "interactions": circle_counts.get(name, 0)}
            for name in _CIRCLE_ORDER
        ],
        "sources": [
            {"source_type": name, "events": count}
            for name, count in source_counts.most_common()
        ],
    }


def build_river(interactions, people, circles):
    """Derive the six-circle annual river and per-person interaction loads."""
    if isinstance(interactions, dict) and "outputs" in interactions:
        interaction_rows = _rows(interactions, "interactions")
    else:
        interaction_rows = list(interactions)
    if isinstance(people, dict) and "outputs" in people:
        person_rows = _rows(people, "persons")
    else:
        person_rows = list(people)
    circle_names = _circle_names(circles)

    seen_ids = set()
    by_year_circle = {year: {name: 0 for name in circle_names}
                      for year in range(1865, 1956)}
    by_person = defaultdict(list)
    for row in interaction_rows:
        key = row.get("interaction_id")
        _require(isinstance(key, str) and key and key not in seen_ids,
                 f"duplicate or missing interaction key: {key}")
        seen_ids.add(key)
        circle = row.get("circle")
        _require(circle in circle_names, f"unknown circle in interaction: {circle}")
        year = row.get("year")
        _require(isinstance(year, int) and not isinstance(year, bool)
                 and 1865 <= year <= 1955,
                 f"interaction year out of range: {year}")
        person_id = row.get("person_id")
        _require(isinstance(person_id, str) and person_id,
                 "interaction missing person_id")
        by_year_circle[year][circle] += 1
        by_person[person_id].append(row)

    years = []
    for year in range(1865, 1956):
        layers = by_year_circle[year]
        total = sum(layers.values())
        years.append({
            "year": year,
            "total": total,
            "layers": {name: layers[name] for name in circle_names},
        })

    person_index = {}
    for row in person_rows:
        person_id = row.get("person_id")
        _require(isinstance(person_id, str) and person_id not in person_index,
                 f"duplicate or missing person key: {person_id}")
        person_index[person_id] = row

    missing = set(by_person) - set(person_index)
    _require(not missing, f"interaction persons missing from table: {sorted(missing)}")

    river_persons = []
    for person_id in sorted(by_person):
        rows = by_person[person_id]
        year_counts = Counter(row["year"] for row in rows)
        type_counts = Counter(row["type"] for row in rows)
        total = len(rows)
        first_year = min(year_counts)
        last_year = max(year_counts)
        peak_count = max(year_counts.values())
        peak_year = min(year for year, count in year_counts.items()
                        if count == peak_count)
        by_year = {str(year): year_counts[year] for year in sorted(year_counts)}
        type_counts_sorted = {name: type_counts[name] for name in sorted(type_counts)}
        upstream = person_index[person_id]
        upstream_by_year = {str(k): v for k, v in (upstream.get("byYear") or {}).items()}
        _require(upstream_by_year == by_year,
                 f"person byYear disagrees with interactions: {person_id}")
        _require({k: v for k, v in (upstream.get("typeCounts") or {}).items()} ==
                 type_counts_sorted,
                 f"person typeCounts disagrees with interactions: {person_id}")
        _require(upstream.get("firstInteraction") == first_year,
                 f"person firstInteraction disagrees with interactions: {person_id}")
        _require(upstream.get("lastInteraction") == last_year,
                 f"person lastInteraction disagrees with interactions: {person_id}")
        _require(upstream.get("peakYear") == peak_year,
                 f"person peakYear disagrees with interactions: {person_id}")
        _require(upstream.get("total") == total,
                 f"person total disagrees with interactions: {person_id}")
        _require(sum(by_year.values()) == total and sum(type_counts_sorted.values()) == total,
                 f"person count conservation failed: {person_id}")
        river_persons.append({
            "person_id": person_id,
            "standard_name": upstream.get("standard_name", person_id),
            "primary_circle": upstream.get("primary_circle") or upstream.get("circle"),
            "firstInteraction": first_year,
            "lastInteraction": last_year,
            "peakYear": peak_year,
            "byYear": by_year,
            "typeCounts": type_counts_sorted,
            "total": total,
        })

    totals_by_circle = Counter()
    for row in interaction_rows:
        totals_by_circle[row["circle"]] += 1
    return {
        "meta": {
            "metrics": {
                "interactions": len(interaction_rows),
                "persons": len(river_persons),
                "years": 91,
            },
        },
        "layerNames": list(circle_names),
        "years": years,
        "persons": river_persons,
        "circleTotals": [
            {"circle": name, "total": totals_by_circle.get(name, 0)}
            for name in circle_names
        ],
        "interactionTypes": [
            {"type": name, "total": count}
            for name, count in Counter(r["type"] for r in interaction_rows).most_common()
        ],
    }


def build_atlas(tables, assets, version):
    places = _rows(tables["places"], "places")
    locations = _rows(tables["locations"], "locations")
    artworks = _rows(tables["artworks"], "artworks")
    asset_rows = []
    if assets is not None:
        if isinstance(assets, dict) and "outputs" in assets:
            asset_rows = assets.get("outputs", {}).get("assets", [])
        elif isinstance(assets, dict) and "assets" in assets:
            asset_rows = assets["assets"]
        elif isinstance(assets, list):
            asset_rows = assets
        else:
            raise ValueError("invalid asset inventory")
    scenic = [p for p in places if p.get("scenic_only")]
    travels = [row for row in locations if row.get("semantic_type") == "实际游历"]
    return {
        "meta": {
            "version": version,
            "metrics": {
                "places": len(places),
                "scenicPlaces": len(scenic),
                "travels": len(travels),
                "artworks": len(artworks),
                "assets": len(asset_rows),
            },
        },
        "places": places,
        "travels": travels,
        "artworks": artworks,
        "assets": asset_rows,
    }


def build_brush(tables, root, version):
    topics = _rows(tables["topics"], "topics")
    events_table = _rows(tables["events"], "events")
    events = {row["event_id"]: row for row in events_table}
    _require(len(events) == len(events_table), "duplicate event ids for brush")
    text_path = Path(root) / "data/huangbinhong_simplified.txt"
    _require(text_path.is_file(), "missing simplified text for brush lookup")
    lines = read_text(text_path).splitlines()

    quotes = []
    seen = set()
    for topic_row in topics:
        if "画论笔墨" not in topic_row.get("topics", []):
            continue
        event = events.get(topic_row["event_id"])
        _require(event is not None, "brush topic references missing event")
        for quote in _QUOTE_RE.findall(event.get("text", "")):
            matches = [number for number, line in enumerate(lines, 1) if quote in line]
            if not matches:
                continue
            line_number = matches[0]
            key = (line_number, quote)
            if key in seen:
                continue
            seen.add(key)
            quotes.append({
                "quote": quote,
                "line": line_number,
                "lineText": lines[line_number - 1],
                "event_id": event["event_id"],
                "year": event.get("year"),
                "page": event.get("page"),
                "topic": "画论笔墨",
            })
    _require(quotes, "no verified brush quotes")
    return {
        "meta": {
            "version": version,
            "metrics": {
                "quotes": len(quotes),
                "passes": 5,
                "inks": 7,
            },
        },
        "passes": ["平", "圆", "留", "重", "变"],
        "inks": ["浓", "淡", "破", "泼", "焦", "积", "宿"],
        "quotes": quotes,
    }


def project_views(tables, graph=None, assets=None, *, root=ROOT, labels=None, version=None):
    """Derive all six presentation payloads from one verified batch."""
    root = Path(root)
    normalized = _normalize_inputs(tables, graph)
    _validate_batch(normalized, root)
    if version is None:
        version = _batch_version(normalized)
    _require(isinstance(version, str) and version, "missing view version")
    return {
        "journey": build_journey(normalized),
        "overview": build_overview(normalized, version),
        "labels": build_labels(normalized, version, labels),
        "atlas": build_atlas(normalized, assets, version),
        "river": build_river(
            normalized["interactions"], normalized["persons"], normalized["circles"]
        ),
        "brush": build_brush(normalized, root, version),
    }


def _dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      allow_nan=False, separators=(",", ":"))


def render_views(views):
    """Serialize the six views into the declared JSON/JS artifact contents."""
    _require(set(views) == set(_OUTPUT_FILES), "expected six presentation views")
    files = {}
    journey_json = _dump(views["journey"]) + "\n"
    files["data/life_journey.json"] = journey_json
    for key in ("journey", "overview", "labels", "atlas", "river", "brush"):
        name = _JS_NAMES[key]
        content = f"globalThis.{name} = {_dump(views[key])};\n"
        for path in _OUTPUT_FILES[key]:
            if path.endswith(".js"):
                files[path] = content
    return files


def validate_views(views, tables=None, graph=None, *, root=ROOT):
    """Independently check frozen projection invariants against sources."""
    root = Path(root)
    _require(isinstance(views, dict) and set(views) == set(_OUTPUT_FILES),
             "expected exactly six views")
    journey = views["journey"]
    overview = views["overview"]
    labels = views["labels"]
    atlas = views["atlas"]
    river = views["river"]
    brush = views["brush"]

    _validate_label_payload(labels)

    metrics = overview.get("meta", {}).get("metrics")
    _require(isinstance(metrics, dict), "missing overview metrics")
    _require(set(metrics) == {"persons", "interactions", "locations",
                              "creations", "topics", "kgEdges"},
             "overview metric keys changed")
    _require(all(isinstance(v, int) and not isinstance(v, bool) and v >= 0
                 for v in metrics.values()), "overview metrics must be integers")

    cities = journey.get("cities")
    _require(isinstance(cities, dict) and cities, "journey cities missing")
    years = journey.get("years")
    _require(isinstance(years, list), "journey years missing")
    year_values = []
    for row in years:
        if isinstance(row, dict):
            year_values.append(row.get("year"))
        else:
            year_values.append(row)
    _require(len(years) == 91 and sorted(year_values) == list(range(1865, 1956)),
             "journey must cover 1865..1955 exactly once")
    anchors = journey.get("anchors")
    _require(isinstance(anchors, list) and anchors, "journey anchors missing")
    city_ids = {c.get("place_id") for c in cities.values()}
    for anchor in anchors:
        _require(anchor.get("place") in cities, "journey anchor place not in cities")
        _require(anchor.get("place_id") in city_ids,
                 "journey anchor place_id not in cities")
    moves = journey.get("moves")
    _require(isinstance(moves, list), "journey moves missing")
    for move in moves:
        _require(move.get("from") in cities, "journey move from not in cities")
        _require(move.get("to") in cities, "journey move to not in cities")
    travels = journey.get("travels")
    _require(isinstance(travels, list), "journey travels missing")
    for travel in travels:
        _require(travel.get("place") in cities, "journey travel place not in cities")

    layer_names = river.get("layerNames")
    _require(isinstance(layer_names, list) and len(layer_names) == 6
             and len(set(layer_names)) == 6, "river must declare six layers")
    river_years = river.get("years")
    _require(isinstance(river_years, list) and river_years, "river years missing")
    total = 0
    for row in river_years:
        layers = row.get("layers")
        _require(isinstance(layers, dict) and set(layers) == set(layer_names),
                 "river year layers mismatch")
        _require(all(isinstance(v, int) and not isinstance(v, bool) and v >= 0
                     for v in layers.values()), "river layer counts invalid")
        _require(isinstance(row.get("total"), int) and not isinstance(row["total"], bool)
                 and row["total"] == sum(layers.values()),
                 "river year total does not equal layer sum")
        total += row["total"]
    river_metrics = river.get("meta", {}).get("metrics", {})
    if "interactions" in river_metrics:
        _require(total == river_metrics["interactions"],
                 "river total does not equal interaction metric")
    river_persons = river.get("persons")
    _require(isinstance(river_persons, list), "river persons missing")
    person_ids = set()
    for person in river_persons:
        pid = person.get("person_id")
        _require(isinstance(pid, str) and pid and pid not in person_ids,
                 "duplicate river person")
        person_ids.add(pid)
        by_year = person.get("byYear")
        type_counts = person.get("typeCounts")
        _require(isinstance(by_year, dict) and isinstance(type_counts, dict),
                 "river person counts missing")
        _require(all(isinstance(v, int) and not isinstance(v, bool) and v >= 0
                     for v in by_year.values()), "river person byYear invalid")
        _require(all(isinstance(v, int) and not isinstance(v, bool) and v >= 0
                     for v in type_counts.values()), "river person typeCounts invalid")
        _require(sum(by_year.values()) == person.get("total"),
                 "river person byYear sum mismatch")
        _require(sum(type_counts.values()) == person.get("total"),
                 "river person typeCounts sum mismatch")
        if by_year:
            numeric_years = [int(y) for y in by_year]
            _require(person.get("firstInteraction") == min(numeric_years),
                     "river person firstInteraction mismatch")
            _require(person.get("lastInteraction") == max(numeric_years),
                     "river person lastInteraction mismatch")
            peak = max(by_year.values())
            _require(person.get("peakYear") == min(
                int(y) for y, count in by_year.items() if count == peak),
                "river person peakYear mismatch")

    text_path = root / "data/huangbinhong_simplified.txt"
    if text_path.is_file():
        lines = read_text(text_path).splitlines()
        quotes = brush.get("quotes")
        _require(isinstance(quotes, list) and quotes, "brush quotes missing")
        for quote in quotes:
            line_number = quote.get("line")
            text = quote.get("quote")
            _require(isinstance(line_number, int) and not isinstance(line_number, bool)
                     and 1 <= line_number <= len(lines),
                     "brush quote line out of range")
            _require(isinstance(text, str) and text and text in lines[line_number - 1],
                     "brush quote does not match cited source line")

    atlas_metrics = atlas.get("meta", {}).get("metrics", {})
    _require(isinstance(atlas_metrics, dict), "atlas metrics missing")
    if "artworks" in atlas_metrics:
        _require(atlas_metrics["artworks"] == len(atlas.get("artworks", [])),
                 "atlas artwork metric mismatch")

    if tables is not None:
        normalized = _normalize_inputs(tables, graph)
        _validate_batch(normalized, root)
        expected_metrics = {
            "persons": len(_rows(normalized["persons"], "persons")),
            "interactions": len(_rows(normalized["interactions"], "interactions")),
            "locations": len(_rows(normalized["locations"], "locations")),
            "creations": len(_rows(normalized["creations"], "creations")),
            "topics": len(_rows(normalized["topics"], "topics")),
            "kgEdges": len(_rows(normalized["graph"], "edges")),
        }
        _require(metrics == expected_metrics,
                 "overview metrics disagree with upstream array lengths")
        interaction_rows = _rows(normalized["interactions"], "interactions")
        expected_total = len(interaction_rows)
        _require(total == expected_total,
                 "river total disagrees with upstream interactions")
        expected_person_ids = {row["person_id"] for row in interaction_rows}
        _require(person_ids == expected_person_ids,
                 "river persons disagree with upstream interaction persons")
        expected_layers = {name: Counter() for name in _CIRCLE_ORDER}
        for row in interaction_rows:
            expected_layers[row["circle"]][row["year"]] += 1
        for row in river_years:
            year = row.get("year")
            for name in _CIRCLE_ORDER:
                _require(row["layers"][name] == expected_layers[name][year],
                         "river yearly layer count disagrees with interactions")
        expected_by_year = defaultdict(Counter)
        expected_types = defaultdict(Counter)
        for row in interaction_rows:
            expected_by_year[row["person_id"]][str(row["year"])] += 1
            expected_types[row["person_id"]][row["type"]] += 1
        for person in river_persons:
            pid = person["person_id"]
            _require(person["byYear"] == dict(expected_by_year[pid]),
                     "river person byYear disagrees with interactions")
            _require(person["typeCounts"] == dict(expected_types[pid]),
                     "river person typeCounts disagrees with interactions")

        places = _rows(normalized["places"], "places")
        expected_city_names = {row["name"] for row in places}
        _require(set(cities) == expected_city_names,
                 "journey cities disagree with places")
        events = _rows(normalized["events"], "events")
        topics = _rows(normalized["topics"], "topics")
        _require(len(topics) == len(events), "topic event coverage mismatch")
    return True


def assert_views(views, tables=None, graph=None, *, root=ROOT):
    try:
        validate_views(views, tables=tables, graph=graph, root=root)
    except ValueError as exc:
        raise AssertionError(str(exc)) from exc
    return True


def build_views(tables, graph=None, assets=None, *, root=ROOT, layer1=None,
                labels=None, version=None):
    """Gate on layer 1, project six views, validate and serialize artifacts."""
    root = Path(root)
    normalized = _normalize_inputs(tables, graph)
    _validate_batch(normalized, root)
    first_layer = _verify_first_layer(root, normalized, layer1)
    views = project_views(normalized, normalized["graph"], assets,
                          root=root, labels=labels, version=version)
    validate_views(views, normalized, normalized["graph"], root=root)
    files = render_views(views)
    resolved_version = version or _batch_version(normalized)
    return {
        "version": resolved_version,
        "views": views,
        "outputs": files,
        "counts": {
            "views": len(views),
            "files": len(files),
            "journey_years": len(views["journey"]["years"]),
            "overview_metrics": dict(views["overview"]["meta"]["metrics"]),
            "river_interactions": views["river"]["meta"]["metrics"]["interactions"],
            "brush_quotes": views["brush"]["meta"]["metrics"]["quotes"],
        },
        "issues": [],
        "provenance": {
            "document_id": normalized["events"]["provenance"]["document_id"],
            "layout_id": normalized["events"]["provenance"]["layout_id"],
            "circle_version": normalized["circles"]["provenance"]["version"],
            "first_layer_passed": first_layer["passed"],
            "source_tables": {key: PATHS[key] for key in _REQUIRED},
        },
    }
