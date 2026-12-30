"""AC-19 / AC-27: independently replay the river from verified interactions."""

from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest import TestCase

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CIRCLES = ("书画同道", "金石考古", "诗文师友", "出版传媒", "教育弟子", "政商护持")
TYPES = (
    "作画赠予", "合作", "通信", "题跋鉴赏", "见面会谈", "师生",
    "同游", "引荐", "来访", "收藏交易", "其他",
)
STUDY_PATH = ROOT / "data/river.json"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def unique(rows, key, label):
    result = {row[key]: row for row in rows}
    assert len(result) == len(rows) > 0, f"duplicate or empty {label}"
    return result


def normalize_years(mapping):
    assert isinstance(mapping, dict), "year mapping must be an object"
    result = {}
    for year, count in mapping.items():
        assert type(count) is int and count >= 0, "invalid year count"
        key = str(year)
        assert key not in result, "duplicate year key"
        result[key] = count
    return result


def validate_inputs(interactions, persons, circles, events, aliases, sources):
    interaction_map = unique(
        interactions["outputs"]["interactions"], "interaction_id", "interaction")
    person_map = unique(persons["outputs"]["persons"], "person_id", "person")
    interaction_rows = list(interaction_map.values())
    person_rows = list(person_map.values())
    assert len(interaction_rows) == interactions["counts"]["interactions"]
    assert len(person_rows) == persons["counts"]["persons"]

    event_rows = unique(events["outputs"]["events"], "event_id", "event")
    source_rows = unique(sources["outputs"]["sources"], "event_id", "source")
    alias_rows = unique(aliases["outputs"]["aliases"], "alias", "alias")
    assert event_rows.keys() == source_rows.keys()
    assert len(event_rows) == events["counts"]["events"]
    assert len(alias_rows) == aliases["counts"]["aliases"]

    circle_records = circles["outputs"]["circles"]
    assert isinstance(circle_records, dict) and circle_records
    assert circles["counts"]["persons"] == len(circle_records)

    for pid, record in circle_records.items():
        votes = defaultdict(set)
        for role in record["roles"]:
            assert role["role"] in CIRCLES + ("社团",), ("role", pid, role["role"])
            assert role["event_id"] in event_rows, ("role event", pid)
            assert role["para_id"] and role["page"] >= 1, ("role span", pid)
            assert role["reviewer"] and role["basis"], ("role review", pid)
            votes[role["role"]].add(role["event_id"])
        primary = record["verified_primary"] or max(
            CIRCLES, key=lambda name: len(votes.get(name, ())))
        assert primary in CIRCLES and votes.get(primary), ("primary", pid)
        cross = bool(set(votes) & set(CIRCLES[:3]) and
                     set(votes) & {"政商护持", "社团"})
        assert record["primary_circle"] == primary, ("primary circle", pid)
        assert record["cross_circle"] is cross, ("cross circle", pid)

    seen_actions = set()
    for row in interaction_rows:
        eid, pid, aid = row["event_id"], row["person_id"], row["action_id"]
        assert (eid, pid, aid) not in seen_actions, ("duplicate action key", eid, pid, aid)
        seen_actions.add((eid, pid, aid))
        assert row["verified"] is True, ("unverified interaction", row["interaction_id"])
        assert row["type"] in TYPES, ("interaction type", row["interaction_id"])
        assert type(row["year"]) is int and 1865 <= row["year"] <= 1955
        event = event_rows[eid]
        assert event["trajectory_eligible"] is True, ("ineligible event", eid)
        assert row["year"] == event["year"], ("interaction year", eid)
        source = source_rows[eid]
        for field in ("source_type", "confidence"):
            assert row[field] == source[field], ("source mismatch", eid, field)
        person = person_map[pid]
        assert not person["is_scholar_source"], ("scholar in river", pid)
        assert person.get("category") != "研究源", ("scholar category", pid)
        record = circle_records[pid]
        assert row["circle"] == record["primary_circle"], ("row circle", pid)
        person_circle = person.get("primary_circle") or person.get("circle")
        assert person_circle == row["circle"], ("person circle", pid)
        alias = row.get("alias")
        if alias is not None:
            assert alias in alias_rows, ("unknown alias", row["interaction_id"])
            assert alias_rows[alias]["person_id"] == pid, ("alias owner", alias)
    return interaction_rows, person_rows, circle_records


def expected_payload(interaction_rows, person_rows, circle_records):
    by_year_circle = {year: {name: 0 for name in CIRCLES}
                      for year in range(1865, 1956)}
    by_person = defaultdict(list)
    for row in interaction_rows:
        by_year_circle[row["year"]][row["circle"]] += 1
        by_person[row["person_id"]].append(row)

    years = []
    for year in range(1865, 1956):
        layers = by_year_circle[year]
        years.append({
            "year": year,
            "total": sum(layers.values()),
            "layers": {name: layers[name] for name in CIRCLES},
        })

    persons = []
    person_index = {row["person_id"]: row for row in person_rows}
    for pid in sorted(by_person):
        rows = by_person[pid]
        years_for_person = Counter(row["year"] for row in rows)
        types_for_person = Counter(row["type"] for row in rows)
        total = len(rows)
        peak_count = max(years_for_person.values())
        peak_year = min(year for year, count in years_for_person.items()
                        if count == peak_count)
        by_year = {str(year): years_for_person[year]
                   for year in sorted(years_for_person)}
        type_counts = {name: types_for_person[name]
                       for name in sorted(types_for_person)}
        upstream = person_index[pid]
        assert normalize_years(upstream["byYear"]) == by_year, ("upstream byYear", pid)
        assert normalize_years(upstream["typeCounts"]) == type_counts, ("upstream types", pid)
        assert upstream["firstInteraction"] == min(years_for_person), ("upstream first", pid)
        assert upstream["lastInteraction"] == max(years_for_person), ("upstream last", pid)
        assert upstream["peakYear"] == peak_year, ("upstream peak", pid)
        assert upstream["total"] == total, ("upstream total", pid)
        assert sum(by_year.values()) == sum(type_counts.values()) == total
        persons.append({
            "person_id": pid,
            "standard_name": upstream.get("standard_name", pid),
            "primary_circle": upstream.get("primary_circle") or upstream.get("circle"),
            "firstInteraction": min(years_for_person),
            "lastInteraction": max(years_for_person),
            "peakYear": peak_year,
            "byYear": by_year,
            "typeCounts": type_counts,
            "total": total,
        })

    circle_totals = Counter(row["circle"] for row in interaction_rows)
    type_totals = Counter(row["type"] for row in interaction_rows)
    type_rows = [
        {"type": name, "total": count}
        for name, count in type_totals.most_common()
    ]
    return {
        "meta": {
            "metrics": {
                "interactions": len(interaction_rows),
                "persons": len(persons),
                "years": 91,
            },
        },
        "layerNames": list(CIRCLES),
        "years": years,
        "persons": persons,
        "circleTotals": [
            {"circle": name, "total": circle_totals.get(name, 0)}
            for name in CIRCLES
        ],
        "interactionTypes": type_rows,
    }


def validate_river(river, interaction_rows, person_rows, circle_records):
    expected = expected_payload(interaction_rows, person_rows, circle_records)
    assert isinstance(river, dict), "river payload must be an object"
    assert set(river) == set(expected), "river top-level keys changed"
    assert river["meta"] == expected["meta"], "river meta metrics mismatch"
    assert river["layerNames"] == list(CIRCLES), "river layer names mismatch"

    years = river["years"]
    assert isinstance(years, list) and len(years) == 91, "river must have 91 years"
    assert [row["year"] for row in years] == list(range(1865, 1956)), "river year order"
    for actual, exp in zip(years, expected["years"]):
        assert set(actual["layers"]) == set(CIRCLES), "river year layers"
        assert actual["total"] == sum(actual["layers"].values()), (
            "river year total != layer sum", actual["year"])
        assert actual == exp, ("river year mismatch", actual["year"])
    year_total = sum(row["total"] for row in years)
    assert year_total == len(interaction_rows), "river annual total != interactions"
    assert year_total == river["meta"]["metrics"]["interactions"]

    river_persons = river["persons"]
    assert isinstance(river_persons, list), "river persons must be a list"
    river_index = unique(river_persons, "person_id", "river person")
    expected_index = {row["person_id"]: row for row in expected["persons"]}
    assert set(river_index) == set(expected_index), "river person set mismatch"
    assert set(river_index) == {row["person_id"] for row in interaction_rows}
    assert len(river_persons) == river["meta"]["metrics"]["persons"]
    upstream_active = {row["person_id"] for row in person_rows if row["total"] > 0}
    assert set(river_index) == upstream_active, "mention-only person entered river"
    for pid, actual in river_index.items():
        exp = expected_index[pid]
        assert actual == exp, ("river person mismatch", pid)
        assert actual["total"] > 0, ("empty person in river", pid)
        assert sum(actual["byYear"].values()) == actual["total"], ("byYear sum", pid)
        assert sum(actual["typeCounts"].values()) == actual["total"], ("typeCounts sum", pid)
        assert actual["firstInteraction"] == min(map(int, actual["byYear"])), ("first", pid)
        assert actual["lastInteraction"] == max(map(int, actual["byYear"])), ("last", pid)
        peak = max(actual["byYear"].values())
        earliest = min(int(year) for year, count in actual["byYear"].items()
                       if count == peak)
        assert actual["peakYear"] == earliest, ("peakYear", pid)

    assert river["circleTotals"] == expected["circleTotals"], "circle totals mismatch"
    assert sum(row["total"] for row in river["circleTotals"]) == len(interaction_rows)
    actual_types = river["interactionTypes"]
    assert actual_types == expected["interactionTypes"], "interaction types mismatch"
    assert sum(row["total"] for row in actual_types) == len(interaction_rows)
    return expected


def lifeline_order(profiles, limit=48):
    chosen = sorted(profiles, key=lambda row: (-row["total"], row["person_id"]))[:limit]
    ordered = sorted(chosen, key=lambda row: (
        row["firstInteraction"], -row["lastInteraction"],
        -row["total"], row["person_id"]))
    return ordered


def check_lifelines(river, expected):
    actual = lifeline_order(river["persons"])
    wanted = lifeline_order(expected["persons"])
    assert len(actual) == min(48, len(expected["persons"]))
    assert [row["person_id"] for row in actual] == [row["person_id"] for row in wanted], (
        "top-48 lifeline selection mismatch")
    keys = [(row["firstInteraction"], -row["lastInteraction"], -row["total"])
            for row in actual]
    assert keys == sorted(keys), "top-48 lifeline sort mismatch"
    if len(expected["persons"]) > 48:
        cutoff = actual[-1]["total"]
        chosen_ids = {row["person_id"] for row in actual}
        for row in expected["persons"]:
            if row["person_id"] not in chosen_ids:
                assert row["total"] <= cutoff, "higher-total person omitted from top 48"
    return actual


def example_builder():
    from scripts.build_river import build_river

    def action(eid, pid, aid, year, kind):
        return {
            "interaction_id": f"interaction:{eid}:{pid}:{aid}",
            "event_id": eid, "para_id": eid, "person_id": pid,
            "standard_name": pid, "action_id": aid, "year": year,
            "circle": CIRCLES[0], "type": kind, "verified": True,
        }

    rows = [
        action("e1", "乙某", "a1", 1940, "通信"),
        action("e1", "乙某", "a2", 1940, "通信"),
        action("e2", "甲某", "a3", 1938, "通信"),
        action("e3", "甲某", "a4", 1940, "同游"),
    ]

    def person(pid, rows_for_person, total=None):
        if total is None:
            total = len(rows_for_person)
        years = Counter(row["year"] for row in rows_for_person)
        kinds = Counter(row["type"] for row in rows_for_person)
        peak = max(years.values()) if years else None
        return {
            "person_id": pid, "standard_name": pid, "primary_circle": CIRCLES[0],
            "is_scholar_source": False, "category": "年谱人物",
            "byYear": {str(year): years[year] for year in sorted(years)},
            "typeCounts": {name: kinds[name] for name in sorted(kinds)},
            "firstInteraction": min(years) if years else None,
            "lastInteraction": max(years) if years else None,
            "peakYear": min(year for year, count in years.items() if count == peak)
                        if years else None,
            "total": total,
        }

    persons = {
        "outputs": {"persons": [
            person("乙某", rows[:2]),
            person("甲某", rows[2:]),
            person("丙某", []),
        ]},
    }
    river = build_river(rows, persons, {"outputs": {"circles": {
        "乙某": {"roles": []}, "甲某": {"roles": []}}}})
    index = unique(river["persons"], "person_id", "example person")
    assert set(index) == {"甲某", "乙某"}, "mention-only example person entered river"
    assert index["乙某"]["peakYear"] == 1940 and index["乙某"]["total"] == 2
    assert index["甲某"]["peakYear"] == 1938 and index["甲某"]["total"] == 2
    assert sum(row["total"] for row in river["years"]) == 4
    duplicate = deepcopy(rows)
    duplicate.append(dict(rows[0], interaction_id="interaction:duplicate"))
    with TestCase().assertRaises(ValueError):
        build_river(duplicate, persons, {"outputs": {"circles": {"乙某": {}}}})


def main():
    raw = STUDY_PATH.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "river.json must not contain BOM"
    river = json.loads(raw.decode("utf-8"))
    assert "\ufffd" not in raw.decode("utf-8")
    assert "??" not in raw.decode("utf-8")

    interactions = read(ROOT / "data/hbh_interactions.json")
    persons = read(ROOT / "data/hbh_persons.json")
    circles = read(ROOT / "config/circles.json")
    events = read(ROOT / "data/hbh_events_raw.json")
    aliases = read(ROOT / "data/alias_map.json")
    sources = read(ROOT / "data/hbh_source_layer.json")

    paths = [
        "data/hbh_events_raw.json", "data/alias_map.json",
        "data/hbh_source_layer.json", "config/circles.json",
        "data/hbh_interactions.json", "data/hbh_persons.json",
    ]
    input_hashes = {path: digest(ROOT / path) for path in paths}
    for table in (interactions, persons, circles):
        for rel, expected_hash in table["provenance"]["inputs"].items():
            assert input_hashes.get(rel) == expected_hash, ("input version", rel)
    assert interactions["provenance"] == persons["provenance"]
    circle_version = circles["provenance"]["version"]
    assert interactions["provenance"]["circle_version"] == circle_version

    interaction_rows, person_rows, circle_records = validate_inputs(
        interactions, persons, circles, events, aliases, sources)
    expected = validate_river(river, interaction_rows, person_rows, circle_records)
    lifelines = check_lifelines(river, expected)
    example_builder()

    mutations = []
    bad_year = deepcopy(river)
    bad_year["years"][30]["total"] += 1
    mutations.append(("year total", bad_year))
    bad_layer = deepcopy(river)
    bad_layer["years"][30]["layers"][CIRCLES[0]] += 1
    mutations.append(("year layer", bad_layer))
    bad_peak = deepcopy(river)
    bad_peak["persons"][0]["peakYear"] += 1
    mutations.append(("peakYear", bad_peak))
    bad_missing = deepcopy(river)
    bad_missing["persons"].pop()
    mutations.append(("missing person", bad_missing))
    bad_person_total = deepcopy(river)
    bad_person_total["persons"][0]["total"] += 1
    mutations.append(("person total", bad_person_total))
    for label, mutated in mutations:
        with TestCase().subTest(label=label):
            with TestCase().assertRaises(AssertionError):
                validate_river(mutated, interaction_rows, person_rows, circle_records)

    print(
        "AC-19/27 river OK: "
        f"persons={len(river['persons'])}, "
        f"interactions={river['meta']['metrics']['interactions']}, "
        f"years={len(river['years'])}, "
        f"top48={len(lifelines)}, "
        f"other={dict((row['type'], row['total']) for row in river['interactionTypes']).get('其他', 0)}"
    )


if __name__ == "__main__":
    main()
