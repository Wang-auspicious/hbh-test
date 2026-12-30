"""Build the six-circle annual river and per-person interaction profiles.

Only rows from the verified interaction table are aggregated.  Every row is
keyed by ``(event_id, person_id, action_id)`` and counted once.  Mention-only
persons stay in ``hbh_persons.json`` and never enter the river.
"""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.people import CIRCLES as CIRCLE_ORDER, RULES as ACTION_RULES

CIRCLES = tuple(CIRCLE_ORDER)
TYPES = tuple(name for name, _ in ACTION_RULES)
BATCH_KEYS = ("document_id", "layout_id", "source", "converter", "offsets")
TARGET = Path("data/river.json")
INPUT_PATHS = (
    "data/hbh_events_raw.json",
    "data/alias_map.json",
    "data/hbh_source_layer.json",
    "config/circles.json",
    "data/hbh_interactions.json",
    "data/hbh_persons.json",
)
SOCIAL_INPUTS = (
    "data/hbh_events_raw.json",
    "data/alias_map.json",
    "data/hbh_source_layer.json",
    "config/circles.json",
)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def _rows(value, name):
    if isinstance(value, dict) and "outputs" in value:
        outputs = value.get("outputs")
        _require(isinstance(outputs, dict) and name in outputs,
                 f"missing output: {name}")
        rows = outputs[name]
    else:
        rows = value
    _require(isinstance(rows, list), f"invalid output list: {name}")
    return rows


def _circle_names(circles):
    if isinstance(circles, dict) and "outputs" in circles:
        defs = circles["outputs"].get("circles")
    elif isinstance(circles, dict):
        defs = circles
    else:
        defs = circles
    _require(isinstance(defs, (dict, list)) and defs, "missing circles")
    return list(CIRCLES)


def _normalize_year_map(value):
    _require(isinstance(value, dict), "invalid year map")
    result = {}
    for year, count in value.items():
        _require(isinstance(count, int) and not isinstance(count, bool) and count >= 0,
                 "invalid year count")
        if str(year) in result:
            raise ValueError("duplicate year key")
        result[str(year)] = count
    return result


def build_river(interactions, people, circles):
    """Derive the six-circle annual river and active per-person profiles."""
    interaction_rows = _rows(interactions, "interactions")
    person_rows = _rows(people, "persons")
    circle_names = _circle_names(circles)

    person_index = {}
    for row in person_rows:
        _require(isinstance(row, dict), "invalid person row")
        person_id = row.get("person_id")
        _require(isinstance(person_id, str) and person_id and person_id not in person_index,
                 f"duplicate or missing person key: {person_id}")
        person_index[person_id] = row

    seen_ids = set()
    seen_keys = set()
    by_year_circle = {year: {name: 0 for name in circle_names}
                      for year in range(1865, 1956)}
    by_person = defaultdict(list)
    for row in interaction_rows:
        _require(isinstance(row, dict), "invalid interaction row")
        key = row.get("interaction_id")
        _require(isinstance(key, str) and key and key not in seen_ids,
                 f"duplicate or missing interaction key: {key}")
        seen_ids.add(key)
        event_id = row.get("event_id")
        person_id = row.get("person_id")
        action_id = row.get("action_id")
        _require(isinstance(event_id, str) and event_id
                 and isinstance(person_id, str) and person_id
                 and isinstance(action_id, str) and action_id,
                 "interaction missing composite key")
        composite = event_id, person_id, action_id
        _require(composite not in seen_keys,
                 f"duplicate verified action key: {composite}")
        seen_keys.add(composite)
        if "verified" in row:
            _require(row.get("verified") is True, "unverified interaction")
        circle = row.get("circle")
        _require(circle in circle_names, f"unknown circle in interaction: {circle}")
        year = row.get("year")
        _require(isinstance(year, int) and not isinstance(year, bool)
                 and 1865 <= year <= 1955,
                 f"interaction year out of range: {year}")
        kind = row.get("type")
        _require(kind in TYPES, f"unknown interaction type: {kind}")
        _require(person_id in person_index,
                 f"interaction person missing from table: {person_id}")
        upstream = person_index[person_id]
        _require(not upstream.get("is_scholar_source")
                 and upstream.get("category") != "研究源",
                 f"scholar source cannot enter river: {person_id}")
        assigned = upstream.get("primary_circle") or upstream.get("circle")
        if assigned is not None:
            _require(assigned == circle,
                     f"interaction circle disagrees with person circle: {person_id}")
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
        upstream_by_year = _normalize_year_map(upstream.get("byYear") or {})
        _require(upstream_by_year == by_year,
                 f"person byYear disagrees with interactions: {person_id}")
        upstream_types = upstream.get("typeCounts")
        _require(isinstance(upstream_types, dict), "missing upstream typeCounts")
        _require(_normalize_year_map(upstream_types) == type_counts_sorted,
                 f"person typeCounts disagrees with interactions: {person_id}")
        _require(upstream.get("firstInteraction") == first_year,
                 f"person firstInteraction disagrees with interactions: {person_id}")
        _require(upstream.get("lastInteraction") == last_year,
                 f"person lastInteraction disagrees with interactions: {person_id}")
        _require(upstream.get("peakYear") == peak_year,
                 f"person peakYear disagrees with interactions: {person_id}")
        _require(upstream.get("total") == total,
                 f"person total disagrees with interactions: {person_id}")
        _require(sum(by_year.values()) == total
                 and sum(type_counts_sorted.values()) == total,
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


def verify_batch(root):
    root = Path(root)
    loaded = {path: _read_json(root / path) for path in INPUT_PATHS}
    events = loaded["data/hbh_events_raw.json"]
    aliases = loaded["data/alias_map.json"]
    sources = loaded["data/hbh_source_layer.json"]
    circles = loaded["config/circles.json"]
    interactions = loaded["data/hbh_interactions.json"]
    persons = loaded["data/hbh_persons.json"]

    base = events.get("provenance")
    _require(isinstance(base, dict), "missing event provenance")
    for table in (aliases, sources, circles, interactions, persons):
        provenance = table.get("provenance")
        _require(isinstance(provenance, dict), "missing provenance")
        for field in BATCH_KEYS:
            _require(provenance.get(field) == base.get(field),
                     f"mixed batch provenance field: {field}")

    source_path = root / base.get("source", "")
    _require(source_path.is_file(), "missing source document")
    _require(_digest(source_path) == base.get("document_id"),
             "source document digest mismatch")

    digests = {path: _digest(root / path) for path in INPUT_PATHS}
    for name, table in (("events", events), ("aliases", aliases),
                        ("sources", sources), ("circles", circles),
                        ("interactions", interactions), ("persons", persons)):
        inputs = table["provenance"].get("inputs")
        if inputs is None:
            continue
        _require(isinstance(inputs, dict), f"missing provenance inputs: {name}")
        for rel, expected in inputs.items():
            target = root / rel
            _require(target.is_file() and _digest(target) == expected,
                     f"input version mismatch: {name} -> {rel}")
    for rel in ("data/hbh_events_raw.json", "data/alias_map.json"):
        _require(circles["provenance"]["inputs"].get(rel) == digests[rel],
                 f"circle input mismatch: {rel}")
    for rel in SOCIAL_INPUTS:
        for name, table in (("interactions", interactions), ("persons", persons)):
            _require(table["provenance"]["inputs"].get(rel) == digests[rel],
                     f"social input mismatch: {name} -> {rel}")

    circle_version = circles["provenance"].get("version")
    _require(isinstance(circle_version, str) and circle_version,
             "missing circle version")
    for table in (interactions, persons):
        _require(table["provenance"].get("circle_version") == circle_version,
                 "mixed circle version")

    event_rows = _rows(events, "events")
    alias_rows = _rows(aliases, "aliases")
    source_rows = _rows(sources, "sources")
    interaction_rows = _rows(interactions, "interactions")
    person_rows = _rows(persons, "persons")
    _require(len(event_rows) == events['counts']['events'], "event count mismatch")
    _require(len(alias_rows) == aliases['counts']['aliases'], "alias count mismatch")
    _require(len(source_rows) == sources['counts']['sources'], "source count mismatch")
    _require(len(interaction_rows) == interactions['counts']['interactions'],
             "interaction count mismatch")
    _require(len(person_rows) == persons['counts']['persons'], "person count mismatch")
    _require(len({row["event_id"] for row in event_rows}) == len(event_rows),
             "duplicate event id")
    _require(len({row["alias"] for row in alias_rows}) == len(alias_rows),
             "duplicate alias")
    _require(len({row["event_id"] for row in source_rows}) == len(source_rows),
             "duplicate source event")
    source_index = {row["event_id"]: row for row in source_rows}
    for row in interaction_rows:
        event = next((e for e in event_rows if e["event_id"] == row["event_id"]), None)
        _require(event is not None and event.get("trajectory_eligible") is True,
                 f"interaction event not eligible: {row.get('interaction_id')}")
        source = source_index.get(row["event_id"])
        _require(source is not None, "interaction source missing")
        for field in ("source_type", "confidence"):
            _require(row.get(field) == source.get(field),
                     f"interaction source mismatch: {row.get('interaction_id')}")
    return interactions, persons, circles


def main():
    interactions, persons, circles = verify_batch(ROOT)
    payload = build_river(interactions, persons, circles)
    target = ROOT / TARGET
    target.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")) + "\n"
    target.write_bytes(content.encode("utf-8"))
    print(json.dumps(payload["meta"]["metrics"], ensure_ascii=False))


if __name__ == "__main__":
    main()
