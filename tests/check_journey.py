"""Task 1.7.2：独立逐核九十一年旅程、城市引用与事件键。"""

from copy import deepcopy
import json
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
EXPECTED_YEARS = list(range(1865, 1956))
BATCH_FIELDS = ("document_id", "layout_id", "source", "converter", "offsets")
SCENIC_TYPES = {"画题/间接提及", "通信去向"}


def read_json(name):
    raw = (DATA / name).read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raise AssertionError(f"BOM not allowed: {name}")
    text = raw.decode("utf-8")
    if "\ufffd" in text or "??" in text:
        raise AssertionError(f"invalid replacement or question marks: {name}")

    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise AssertionError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(text, object_pairs_hook=unique_keys)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def validate_journey(journey, places_table, locations_table, residences_table, events_table):
    require(isinstance(journey, dict), "journey must be an object")
    required_keys = {
        "meta", "cities", "years", "anchors", "moves", "travels", "residences", "periods",
    }
    require(set(journey) == required_keys, "journey top-level keys changed")

    places = places_table["outputs"]["places"]
    locations = locations_table["outputs"]["locations"]
    residences = residences_table["outputs"]
    events = {row["event_id"]: row for row in events_table["outputs"]["events"]}
    require(len(events) == len(events_table["outputs"]["events"]), "duplicate upstream event_id")

    base = events_table["provenance"]
    for table in (places_table, locations_table, residences_table):
        provenance = table.get("provenance") or {}
        for field in BATCH_FIELDS:
            require(provenance.get(field) == base.get(field),
                    f"mixed batch provenance: {field}")

    place_by_id = {}
    expected_cities = {}
    for place in places:
        name = place["name"]
        require(name not in expected_cities, f"duplicate place name: {name}")
        place_by_id[place["place_id"]] = place
        expected_cities[name] = {
            "place_id": place["place_id"],
            "name": name,
            "aliases": list(place.get("aliases", [])),
            "lat": place["lat"],
            "lng": place["lng"],
            "scenic_only": bool(place.get("scenic_only")),
        }
        require(18 <= place["lat"] <= 53 and 73 <= place["lng"] <= 135,
                f"coordinate out of range: {name}")
    cities = journey["cities"]
    require(isinstance(cities, dict), "cities must be an object")
    require(cities == expected_cities, "cities disagree with places dictionary")
    city_ids = {city["place_id"] for city in cities.values()}
    require(len(city_ids) == len(cities), "duplicate city place_id")

    annual = residences["annual_anchors"]
    require([row["year"] for row in annual] == EXPECTED_YEARS,
            "annual anchors must cover 1865..1955 once")

    expected_years = []
    expected_anchors = []
    for anchor in annual:
        year = anchor["year"]
        place_id = anchor.get("place_id")
        if place_id is None:
            require(anchor.get("status") == "unresolved_transition",
                    f"resolved anchor missing place_id: {year}")
            expected_years.append({
                "year": year,
                "anchor": None,
                "place_id": None,
                "date": anchor.get("date"),
                "status": anchor.get("status"),
                "reason": anchor.get("reason"),
            })
            continue
        require(place_id in place_by_id, f"unknown residence place_id: {year}")
        place = place_by_id[place_id]
        row = {
            "year": year,
            "date": anchor.get("date"),
            "place": place["name"],
            "place_id": place_id,
            "residence_id": anchor.get("residence_id"),
            "status": anchor.get("status"),
        }
        expected_years.append(row)
        expected_anchors.append(row)

    years = journey["years"]
    require(isinstance(years, list) and len(years) == 91, "journey must have 91 years")
    require([row.get("year") for row in years] == EXPECTED_YEARS,
            "journey years must cover 1865..1955 in order")
    require(years == expected_years, "journey years disagree with annual anchors")
    require(journey["anchors"] == expected_anchors,
            "journey anchors disagree with resolved annual anchors")

    for row in journey["anchors"]:
        require(row["place"] in cities, f"anchor place not in cities: {row['place']}")
        require(row["place_id"] in city_ids, f"anchor place_id not in cities: {row['year']}")
        require(cities[row["place"]]["place_id"] == row["place_id"],
                f"anchor city mapping mismatch: {row['year']}")
        require(row["residence_id"] == next(
            (anchor.get("residence_id") for anchor in annual
             if anchor["year"] == row["year"] and anchor.get("place_id") == row["place_id"]),
            None), f"anchor residence_id mismatch: {row['year']}")

    expected_moves = []
    previous = None
    for anchor in expected_anchors:
        if previous is not None and anchor["place"] != previous["place"]:
            expected_moves.append({
                "year": anchor["year"],
                "date": anchor["date"],
                "from": previous["place"],
                "from_place_id": previous["place_id"],
                "to": anchor["place"],
                "to_place_id": anchor["place_id"],
            })
        previous = anchor
    require(journey["moves"] == expected_moves, "journey moves disagree with anchor transitions")
    last_move_year = None
    for move in journey["moves"]:
        require(move["from"] in cities, f"move from not in cities: {move['from']}")
        require(move["to"] in cities, f"move to not in cities: {move['to']}")
        require(cities[move["from"]]["place_id"] == move["from_place_id"],
                f"move from_place_id mismatch: {move['year']}")
        require(cities[move["to"]]["place_id"] == move["to_place_id"],
                f"move to_place_id mismatch: {move['year']}")
        require(move["from"] != move["to"], f"move must change city: {move['year']}")
        if last_move_year is not None:
            require(move["year"] > last_move_year, "move years must increase")
        last_move_year = move["year"]

    upstream_locations = {}
    expected_travels = []
    expected_explicit_residences = []
    for row in locations:
        location_id = row["location_id"]
        require(location_id not in upstream_locations,
                f"duplicate upstream location_id: {location_id}")
        upstream_locations[location_id] = row
        require(row["place"] in cities, f"location place not in cities: {location_id}")
        require(row["event_id"] in events, f"location event_id missing: {location_id}")
        event = events[row["event_id"]]
        require(row["year"] == event["year"], f"location/event year mismatch: {location_id}")
        require(row.get("date") == event.get("date"),
                f"location/event date mismatch: {location_id}")
        kind = row.get("semantic_type")
        if kind == "实际游历":
            expected_travels.append({
                "location_id": location_id,
                "event_id": row["event_id"],
                "year": row["year"],
                "date": row.get("date"),
                "date_raw": row.get("date_raw"),
                "place": row["place"],
                "place_id": row.get("place_id"),
                "evidence": list(row.get("evidence", [])),
            })
        elif kind == "居住":
            expected_explicit_residences.append({
                "location_id": location_id,
                "event_id": row["event_id"],
                "year": row["year"],
                "date": row.get("date"),
                "place": row["place"],
                "place_id": row.get("place_id"),
                "evidence": list(row.get("evidence", [])),
            })

    require(journey["travels"] == expected_travels,
            "journey travels disagree with upstream actual travels")
    require(journey["residences"] == expected_explicit_residences,
            "journey residences disagree with upstream explicit residences")

    journey_keys = set()
    for group, expected_kind in (("travels", "实际游历"), ("residences", "居住")):
        for row in journey[group]:
            location_id = row["location_id"]
            require(location_id not in journey_keys,
                    f"duplicate journey event key: {location_id}")
            journey_keys.add(location_id)
            require(location_id in upstream_locations,
                    f"journey key not in upstream locations: {location_id}")
            source = upstream_locations[location_id]
            require(source["semantic_type"] == expected_kind,
                    f"journey key semantic type mismatch: {location_id}")
            require(source["semantic_type"] not in SCENIC_TYPES,
                    f"indirect location entered trajectory: {location_id}")
            require(row["event_id"] == source["event_id"],
                    f"journey event_id mismatch: {location_id}")
            event = events[row["event_id"]]
            require(event["trajectory_eligible"] is True
                    and not event.get("posthumous_or_addendum"),
                    f"ineligible or addendum event entered trajectory: {row['event_id']}")
            require(row["place"] in cities and row["place_id"] in city_ids,
                    f"journey place ref not in cities: {location_id}")
            require(row["place_id"] == source["place_id"]
                    == cities[row["place"]]["place_id"],
                    f"journey place_id mismatch: {location_id}")
            require(row["year"] == source["year"] == event["year"],
                    f"journey year mismatch: {location_id}")
            require(row["year"] in EXPECTED_YEARS,
                    f"journey event year out of range: {location_id}")
            require(isinstance(row.get("evidence"), list) and row["evidence"],
                    f"journey evidence missing: {location_id}")
            for piece in row["evidence"]:
                require(piece.get("event_id") == row["event_id"],
                        f"evidence event_id mismatch: {location_id}")
                require(piece.get("rule_id"), f"evidence rule_id missing: {location_id}")
            if group == "residences":
                require(not cities[row["place"]]["scenic_only"],
                        f"scenic city used as residence: {row['place']}")
    require(journey_keys == {
        row["location_id"] for row in locations
        if row["semantic_type"] in ("实际游历", "居住")
    }, "journey event keys do not match upstream trajectory locations")

    by_year = {}
    for group in ("travels", "residences"):
        for row in journey[group]:
            by_year.setdefault(row["year"], set()).add(row["location_id"])
    upstream_by_year = {}
    for row in locations:
        if row["semantic_type"] in ("实际游历", "居住"):
            upstream_by_year.setdefault(row["year"], set()).add(row["location_id"])
    for year in EXPECTED_YEARS:
        require(by_year.get(year, set()) == upstream_by_year.get(year, set()),
                f"year {year} city/event references mismatch upstream")

    require(journey["periods"] == residences.get("periods", []),
            "journey periods disagree with residences table")
    expected_meta = {
        "years": 91,
        "start_year": 1865,
        "end_year": 1955,
        "anchors": len(expected_anchors),
        "moves": len(expected_moves),
        "travels": len(expected_travels),
    }
    require(journey["meta"] == expected_meta, "journey meta counts mismatch")
    return {
        "years": len(years),
        "cities": len(cities),
        "anchors": len(journey["anchors"]),
        "moves": len(journey["moves"]),
        "travels": len(journey["travels"]),
        "residences": len(journey["residences"]),
    }


def load_sources():
    return (
        read_json("places.json"),
        read_json("hbh_locations.json"),
        read_json("hbh_residences.json"),
        read_json("hbh_events_raw.json"),
    )


def check_rejections(valid):
    case = unittest.TestCase()
    sources = load_sources()

    def expect(message, mutate):
        broken = deepcopy(valid)
        mutate(broken)
        with case.assertRaisesRegex(AssertionError, message):
            validate_journey(broken, *sources)

    expect("91 years", lambda j: j["years"].pop())
    expect("1865..1955", lambda j: j["years"][0].update(year=1864))
    expect("annual anchors", lambda j: j["years"][0].update(place="不存在城"))
    expect("resolved annual anchors", lambda j: j["anchors"].pop())
    expect("journey moves", lambda j: j["moves"].pop())
    expect("journey moves", lambda j: j["moves"][0].update(to="不存在城"))
    expect("journey moves", lambda j: j["moves"][0].update(from_place_id="place:杭州"))
    expect("journey travels", lambda j: j["travels"].pop())
    expect("journey travels", lambda j: j["travels"][0].update(place="不存在城"))
    expect("journey travels", lambda j: j["travels"][0].update(event_id="para:0:0"))
    expect("journey travels", lambda j: j["travels"].append(deepcopy(j["travels"][0])))
    expect("journey residences", lambda j: j["residences"].pop())
    expect("cities disagree", lambda j: j["cities"]["金华"].update(lat=99))
    expect("journey meta", lambda j: j["meta"].update(years=90))
    expect("journey periods", lambda j: j["periods"].pop())

    broken_city = deepcopy(valid)
    broken_city["cities"]["上海"]["lat"] = 99
    with case.assertRaises(AssertionError):
        validate_journey(broken_city, *sources)


def check_journey():
    journey = read_json("life_journey.json")
    sources = load_sources()
    counts = validate_journey(journey, *sources)
    check_rejections(journey)
    print(
        "AC-17/27 journey: "
        f"{counts['years']} 年，{counts['cities']} 城，"
        f"{counts['anchors']} 定居锚点，{counts['moves']} 次迁居，"
        f"{counts['travels']} 条游历，{counts['residences']} 条居住，"
        "城市引用与事件键全命中，反例均被拒绝。"
    )
    return counts


if __name__ == "__main__":
    check_journey()
