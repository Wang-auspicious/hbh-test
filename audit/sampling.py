"""REQ-04 / REQ-26: frozen independent sampling and blind adjudication.

The sampling contract is intentionally fixed: text samples use ``seed=42``
over paragraphs of at least 50 characters, event samples independently use
``seed=42`` over all parsed body events, predictions are never embedded in a
frozen sample, and a disagreement without an independent adjudication blocks
gold creation.  All counts and relation scores are derived from the serialized
project tables; no sample or human label is fabricated here.
"""

from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import random


ROOT = Path(__file__).resolve().parents[1]
SEED = 42
TEXT_COUNT = 30
EVENT_COUNT = 150
MIN_TEXT_CHARS = 50
CORE_RELATIONS = (
    "WROTE_TO",
    "CREATED",
    "EXHIBITED_AT",
    "MOURNED",
    "GIFTED_ARTWORK",
)
CORE_MICRO_F1_MIN = 0.90
LABEL_FIELDS = ("entities", "topics", "relations")


class SamplingError(ValueError):
    """Base error carrying a stable validation code."""

    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


class MissingInputError(SamplingError):
    """A required project input is absent or unreadable."""


class SampleIntegrityError(SamplingError):
    """A frozen sample or its inputs violate the frozen contract."""


class AdjudicationError(SamplingError):
    """Blind labeling or independent adjudication is incomplete or invalid."""


class MissingAdjudication(AdjudicationError):
    """A blind label disagrees with prediction and lacks valid adjudication."""


def _canonical(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _read_json(path, rel):
    path = Path(path)
    if not path.is_file():
        raise MissingInputError("MISSING_INPUT", f"missing file: {rel}")
    raw = path.read_bytes()
    if not raw.strip():
        raise MissingInputError("EMPTY_INPUT", f"empty file: {rel}")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MissingInputError("UNREADABLE_INPUT", f"{rel}: {exc}") from exc
    return data, hashlib.sha256(raw).hexdigest()


def default_criteria():
    """Return the frozen criteria without caller-controlled relaxation."""
    return {
        "seed": SEED,
        "text_count": TEXT_COUNT,
        "event_count": EVENT_COUNT,
        "min_text_chars": MIN_TEXT_CHARS,
        "sampling": "ordered_by_raw_start_then_random_without_replacement",
        "blind_before_prediction": True,
        "no_resampling": True,
        "missing_adjudication_blocks": True,
        "core_relations": list(CORE_RELATIONS),
        "core_micro_f1_min": CORE_MICRO_F1_MIN,
    }


def _frozen_criteria(criteria):
    base = default_criteria()
    if criteria is None:
        return base
    if not isinstance(criteria, dict):
        raise SampleIntegrityError(
            "INVALID_CRITERIA", "criteria must be a mapping or None"
        )
    for key, value in criteria.items():
        if key in base and base[key] != value:
            raise SampleIntegrityError(
                "FROZEN_CRITERIA_MISMATCH",
                f"{key}={value!r} conflicts with frozen value {base[key]!r}",
            )
    merged = dict(base)
    for key, value in criteria.items():
        if key not in merged:
            merged[key] = deepcopy(value)
    return merged


def _position_key(item):
    return (
        int(item.get("raw_start", -1)),
        int(item.get("raw_end", -1)),
        str(item.get("sample_key", "")),
    )


def _page_range(fragments, page):
    if fragments:
        pages = [f.get("page") for f in fragments if f.get("page") is not None]
        if pages:
            return min(pages), max(pages)
    return page, page


def load_corpus(root="."):
    """Read the real project tables and build ordered sampling universes."""
    root = Path(root)
    paragraphs, paragraphs_digest = _read_json(
        root / "data/paragraphs.json", "data/paragraphs.json"
    )
    events_doc, events_digest = _read_json(
        root / "data/hbh_events_raw.json", "data/hbh_events_raw.json"
    )
    graph, graph_digest = _read_json(
        root / "data/hbh_knowledge_graph.json", "data/hbh_knowledge_graph.json"
    )
    if not isinstance(paragraphs, list) or not paragraphs:
        raise MissingInputError("EMPTY_PARAGRAPHS", "paragraphs.json has no rows")
    events = (events_doc.get("outputs") or {}).get("events")
    if not isinstance(events, list) or not events:
        raise MissingInputError("EMPTY_EVENTS", "events table has no rows")
    edges = (graph.get("outputs") or {}).get("edges")
    if not isinstance(edges, list):
        raise MissingInputError("EMPTY_GRAPH", "graph edges are missing")

    texts = []
    for row in paragraphs:
        raw = row.get("raw_para")
        if not isinstance(raw, str):
            continue
        text = raw.strip()
        if len(text) < MIN_TEXT_CHARS:
            continue
        fragments = deepcopy(row.get("fragments") or [])
        page_start, page_end = _page_range(fragments, row.get("page"))
        texts.append({
            "sample_key": f"text:{row['para_id']}",
            "kind": "text",
            "para_id": row["para_id"],
            "raw_start": row.get("raw_start"),
            "raw_end": row.get("raw_end"),
            "page": row.get("page"),
            "page_start": page_start,
            "page_end": page_end,
            "fragments": fragments,
            "text": raw,
            "raw_text": raw,
            "length": len(text),
        })
    texts.sort(key=_position_key)

    event_universe = []
    events_by_id = {}
    for event in events:
        fragments = deepcopy(event.get("fragments") or [])
        page_start, page_end = _page_range(fragments, event.get("page"))
        item = {
            "sample_key": f"event:{event['event_id']}",
            "kind": "event",
            "event_id": event["event_id"],
            "para_id": event.get("para_id"),
            "raw_start": event.get("raw_start"),
            "raw_end": event.get("raw_end"),
            "simple_start": event.get("simple_start"),
            "simple_end": event.get("simple_end"),
            "page": event.get("page"),
            "page_start": page_start,
            "page_end": page_end,
            "fragments": fragments,
            "year": event.get("year"),
            "month": event.get("month"),
            "day": event.get("day"),
            "date": event.get("date"),
            "date_precision": event.get("date_precision"),
            "text": event.get("text"),
            "raw_text": event.get("raw_text"),
            "source_type": event.get("source_type"),
            "confidence": event.get("confidence"),
            "posthumous_or_addendum": event.get("posthumous_or_addendum"),
            "trajectory_eligible": event.get("trajectory_eligible"),
        }
        event_universe.append(item)
        events_by_id[item["event_id"]] = item
    event_universe.sort(key=_position_key)

    predictions = {}
    for edge in edges:
        event_id = edge.get("event_id")
        if event_id not in events_by_id:
            continue
        source = edge.get("source")
        target = edge.get("target")
        props = edge.get("properties") or {}
        direction = props.get("direction")
        if not (isinstance(direction, list) and len(direction) == 2):
            direction = [source, target]
        predictions.setdefault(event_id, []).append({
            "event_id": event_id,
            "type": edge.get("type"),
            "source": source,
            "target": target,
            "direction": direction,
            "edge_id": edge.get("id"),
        })
    for event_id in predictions:
        predictions[event_id].sort(key=_canonical)

    extras = {
        "events_by_id": events_by_id,
        "events_by_para": {},
        "interactions_by_event": {},
        "topics_by_event": {},
    }
    for item in event_universe:
        extras["events_by_para"].setdefault(item["para_id"], []).append(item["event_id"])

    hashes = {
        "data/paragraphs.json": paragraphs_digest,
        "data/hbh_events_raw.json": events_digest,
        "data/hbh_knowledge_graph.json": graph_digest,
    }
    for rel, key, target in (
            ("data/hbh_interactions.json", "interactions",
             "interactions_by_event"),
            ("data/hbh_topics.json", "topics", "topics_by_event")):
        path = root / rel
        if not path.is_file():
            continue
        doc, digest = _read_json(path, rel)
        hashes[rel] = digest
        rows = (doc.get("outputs") or {}).get(key)
        if not isinstance(rows, list):
            continue
        for row in rows:
            event_id = row.get("event_id")
            if event_id:
                extras[target].setdefault(event_id, []).append(row)

    version = _digest({"schema": "sampling-corpus-v1", "files": hashes})
    result = {
        "root": str(root),
        "version": version,
        "source_files": hashes,
        "texts": texts,
        "events": event_universe,
        "predictions": predictions,
    }
    result.update(extras)
    return result


def _normalize_input_corpus(corpus):
    if corpus is None:
        return load_corpus(ROOT)
    if isinstance(corpus, (str, Path)):
        return load_corpus(corpus)
    if isinstance(corpus, dict) and (
            isinstance(corpus.get("texts"), list)
            or isinstance(corpus.get("events"), list)):
        if "version" not in corpus:
            corpus = dict(corpus)
            corpus["version"] = _digest({
                "schema": "sampling-corpus-v1",
                "texts": corpus.get("texts", []),
                "events": corpus.get("events", []),
            })
        return corpus
    raise MissingInputError(
        "INVALID_CORPUS",
        "corpus must be a project root or a mapping with texts/events",
    )


def _sample_digest(version, seed, criteria, texts, events):
    return _digest({
        "schema": "frozen-sample-v1",
        "source_version": version,
        "seed": seed,
        "criteria": criteria,
        "texts": texts,
        "events": events,
    })


def _draw(universe, count, seed, label):
    if count > len(universe):
        raise SampleIntegrityError(
            "INSUFFICIENT_UNIVERSE",
            f"{label} universe has {len(universe)} rows, need {count}",
        )
    rng = random.Random(seed)
    chosen = rng.sample(universe, count)
    chosen.sort(key=_position_key)
    return [deepcopy(item) for item in chosen]


def freeze_sample(corpus=None, seed=SEED, n=None, criteria=None):
    """Freeze reproducible samples from the original corpus.

    ``n=None`` draws both required samples: 30 texts and 150 events.  A
    mapping ``{"texts": 30, "events": 150}`` is accepted, and an integer ``n``
    is accepted only when ``criteria["kind"]`` names ``text`` or ``event`` and
    the requested size equals the frozen contract.  Predictions are withheld
    from the frozen output so blind labeling happens before prediction reveal.
    """
    if seed != SEED:
        raise SampleIntegrityError(
            "SEED_FIXED", f"seed must be {SEED}, got {seed!r}"
        )
    corpus = _normalize_input_corpus(corpus)
    criteria = _frozen_criteria(criteria)
    texts = corpus.get("texts") or []
    events = corpus.get("events") or []

    text_count = TEXT_COUNT
    event_count = EVENT_COUNT
    if n is None:
        pass
    elif isinstance(n, dict):
        if set(n) != {"texts", "events"}:
            raise SampleIntegrityError(
                "INVALID_SAMPLE_COUNTS",
                "mapping n must contain exactly texts and events",
            )
        text_count, event_count = n["texts"], n["events"]
    elif isinstance(n, int):
        kind = criteria.get("kind")
        if kind in ("text", "texts"):
            text_count, event_count = n, 0
        elif kind in ("event", "events"):
            text_count, event_count = 0, n
        elif texts and not events:
            text_count, event_count = n, 0
        elif events and not texts:
            text_count, event_count = 0, n
        else:
            raise SampleIntegrityError(
                "SAMPLE_KIND_REQUIRED",
                "integer n needs criteria['kind'] when corpus has both kinds",
            )
    else:
        raise SampleIntegrityError(
            "INVALID_SAMPLE_COUNTS", "n must be None, int or texts/events mapping"
        )

    if text_count != TEXT_COUNT or event_count != EVENT_COUNT:
        raise SampleIntegrityError(
            "FROZEN_COUNTS_MISMATCH",
            f"counts must be texts={TEXT_COUNT}, events={EVENT_COUNT}",
        )

    frozen_texts = _draw(texts, text_count, seed, "text")
    frozen_events = _draw(events, event_count, seed, "event")
    for item in frozen_texts:
        text = item.get("text")
        if not isinstance(text, str) or len(text.strip()) < MIN_TEXT_CHARS:
            raise SampleIntegrityError(
                "TEXT_TOO_SHORT",
                f"{item.get('sample_key')} is shorter than {MIN_TEXT_CHARS}",
            )

    version = corpus["version"]
    digest = _sample_digest(
        version, seed, criteria, frozen_texts, frozen_events
    )
    return {
        "schema": "frozen-sample-v1",
        "frozen": True,
        "source_version": version,
        "seed": seed,
        "criteria": criteria,
        "texts": frozen_texts,
        "events": frozen_events,
        "counts": {
            "texts": len(frozen_texts),
            "events": len(frozen_events),
        },
        "digest": digest,
    }


def validate_sample(frozen, corpus=None, check_reproducible=True):
    """Return stable error codes for a frozen sample; empty means valid."""
    errors = []
    if not isinstance(frozen, dict):
        return ["SAMPLE_NOT_MAPPING"]
    if frozen.get("seed") != SEED:
        errors.append("SEED_MISMATCH")
    if frozen.get("frozen") is not True:
        errors.append("NOT_MARKED_FROZEN")
    criteria = frozen.get("criteria")
    try:
        expected_criteria = _frozen_criteria(criteria)
    except SamplingError:
        errors.append("INVALID_CRITERIA")
        expected_criteria = None
    if expected_criteria is not None and criteria != expected_criteria:
        errors.append("CRITERIA_MISMATCH")

    texts = frozen.get("texts")
    events = frozen.get("events")
    if not isinstance(texts, list):
        texts = []
        errors.append("TEXTS_NOT_LIST")
    if not isinstance(events, list):
        events = []
        errors.append("EVENTS_NOT_LIST")
    if len(texts) != TEXT_COUNT:
        errors.append("TEXT_COUNT_MISMATCH")
    if len(events) != EVENT_COUNT:
        errors.append("EVENT_COUNT_MISMATCH")
    if frozen.get("counts") != {"texts": len(texts), "events": len(events)}:
        errors.append("COUNTS_MISMATCH")

    all_items = [*texts, *events]
    keys = [item.get("sample_key") for item in all_items if isinstance(item, dict)]
    if len(keys) != len(all_items) or len(set(keys)) != len(keys):
        errors.append("DUPLICATE_OR_MISSING_SAMPLE_KEY")
    if any(not isinstance(key, str) or not key for key in keys):
        errors.append("INVALID_SAMPLE_KEY")
    for item in texts:
        if not isinstance(item, dict) or item.get("kind") != "text":
            errors.append("INVALID_TEXT_ITEM")
            continue
        text = item.get("text")
        if not isinstance(text, str) or len(text.strip()) < MIN_TEXT_CHARS:
            errors.append("TEXT_TOO_SHORT")
        if item.get("sample_key") != f"text:{item.get('para_id')}":
            errors.append("TEXT_KEY_MISMATCH")
        if any(key in item for key in (
                "predictions", "predicted_relations", "predicted_zero_edge")):
            errors.append("PREDICTION_LEAKED_INTO_FREEZE")
    for item in events:
        if not isinstance(item, dict) or item.get("kind") != "event":
            errors.append("INVALID_EVENT_ITEM")
            continue
        if item.get("sample_key") != f"event:{item.get('event_id')}":
            errors.append("EVENT_KEY_MISMATCH")
        if any(key in item for key in (
                "predictions", "predicted_relations", "predicted_zero_edge")):
            errors.append("PREDICTION_LEAKED_INTO_FREEZE")

    if [item.get("sample_key") for item in texts] != [
            item.get("sample_key") for item in sorted(
                texts, key=_position_key
            )
    ]:
        errors.append("TEXT_ORDER_CHANGED")
    if [item.get("sample_key") for item in events] != [
            item.get("sample_key") for item in sorted(
                events, key=_position_key
            )
    ]:
        errors.append("EVENT_ORDER_CHANGED")

    recomputed = _sample_digest(
        frozen.get("source_version"),
        frozen.get("seed"),
        frozen.get("criteria"),
        texts,
        events,
    )
    if frozen.get("digest") != recomputed:
        errors.append("DIGEST_MISMATCH")

    if check_reproducible:
        try:
            expected = freeze_sample(
                corpus if corpus is not None else ROOT,
                seed=SEED,
                n={"texts": TEXT_COUNT, "events": EVENT_COUNT},
            )
        except SamplingError as exc:
            errors.append(f"REPRODUCE_FAILED_{exc.code}")
        else:
            if frozen.get("source_version") != expected["source_version"]:
                errors.append("SOURCE_VERSION_MISMATCH")
            if frozen.get("digest") != expected["digest"]:
                errors.append("SAMPLE_NOT_REPRODUCIBLE")
            if [i.get("sample_key") for i in texts] != [
                    i["sample_key"] for i in expected["texts"]]:
                errors.append("TEXT_KEYS_NOT_REPRODUCIBLE")
            if [i.get("sample_key") for i in events] != [
                    i["sample_key"] for i in expected["events"]]:
                errors.append("EVENT_KEYS_NOT_REPRODUCIBLE")
    return errors


def assert_reproducible(frozen, corpus=None):
    """Assert a frozen sample is intact and reproduces exactly from inputs."""
    errors = validate_sample(frozen, corpus=corpus, check_reproducible=True)
    if errors:
        raise AssertionError("SAMPLE_INTEGRITY: " + ",".join(errors))
    return True


def _prediction_for_text(corpus, para_id):
    event_ids = (corpus.get("events_by_para") or {}).get(para_id, [])
    entities = []
    topics = []
    relations = []
    seen_entities = set()
    seen_topics = set()
    for event_id in event_ids:
        for row in (corpus.get("interactions_by_event") or {}).get(event_id, []):
            name = row.get("standard_name")
            if name and name not in seen_entities:
                seen_entities.add(name)
                entities.append(name)
        for row in (corpus.get("topics_by_event") or {}).get(event_id, []):
            for topic in row.get("topics") or []:
                if topic and topic not in seen_topics:
                    seen_topics.add(topic)
                    topics.append(topic)
        relations.extend((corpus.get("predictions") or {}).get(event_id, []))
    return {
        "entities": sorted(entities),
        "topics": sorted(topics),
        "relations": sorted(deepcopy(relations), key=_canonical),
    }


def predictions_from_corpus(corpus, sample):
    """Build reveal-stage predictions keyed by frozen sample key."""
    corpus = _normalize_input_corpus(corpus)
    result = {}
    for item in [*sample.get("texts", []), *sample.get("events", [])]:
        key = item["sample_key"]
        if item.get("kind") == "text":
            result[key] = _prediction_for_text(corpus, item.get("para_id"))
        else:
            event_id = item.get("event_id")
            result[key] = {
                "entities": [],
                "topics": [],
                "relations": sorted(
                    deepcopy((corpus.get("predictions") or {}).get(event_id, [])),
                    key=_canonical,
                ),
            }
    return result


def _normalize_relations(value):
    if value is None:
        return []
    if not isinstance(value, list):
        raise AdjudicationError(
            "INVALID_RELATION_LIST", "relations must be a list"
        )
    normalized = []
    for raw in value:
        if not isinstance(raw, dict):
            raise AdjudicationError(
                "INVALID_RELATION", "relation entries must be mappings"
            )
        rel = deepcopy(raw)
        direction = rel.get("direction")
        source = rel.get("source")
        target = rel.get("target")
        if direction is not None:
            if not (isinstance(direction, list) and len(direction) == 2):
                raise AdjudicationError(
                    "INVALID_DIRECTION", "direction must be a two-item list"
                )
            if source is None:
                rel["source"] = direction[0]
            if target is None:
                rel["target"] = direction[1]
            if rel.get("source") != direction[0] or rel.get("target") != direction[1]:
                raise AdjudicationError(
                    "DIRECTION_ENDPOINT_MISMATCH",
                    "direction must equal [source, target]",
                )
        elif isinstance(source, str) and isinstance(target, str):
            rel["direction"] = [source, target]
        normalized.append(rel)
    normalized.sort(key=_canonical)
    return normalized


def _normalize_label_payload(value, where, record=False):
    if not isinstance(value, dict):
        raise AdjudicationError(
            "INVALID_LABEL", f"{where} must be a mapping"
        )
    payload = value.get("labels") if "labels" in value and not any(
        field in value for field in LABEL_FIELDS
    ) else value
    if not isinstance(payload, dict):
        raise AdjudicationError(
            "INVALID_LABEL", f"{where} labels must be a mapping"
        )
    for field in LABEL_FIELDS:
        if field in payload and payload[field] is not None:
            if not isinstance(payload[field], list):
                raise AdjudicationError(
                    "INVALID_LABEL_FIELD", f"{where}.{field} must be a list"
                )
    entities = sorted(deepcopy(payload.get("entities") or []), key=_canonical)
    topics = sorted(deepcopy(payload.get("topics") or []), key=_canonical)
    relations = _normalize_relations(payload.get("relations"))
    normalized = {
        "entities": entities,
        "topics": topics,
        "relations": relations,
    }
    if record:
        for key in value:
            lowered = key.lower()
            if ("prediction" in lowered or lowered.startswith("predicted")
                    or lowered in LABEL_FIELDS or lowered == "labels"):
                if key in LABEL_FIELDS or key == "labels":
                    continue
                raise AdjudicationError(
                    "BLIND_LABEL_LEAK",
                    f"{where} contains prediction field {key!r}",
                )
    return normalized


def _require_independent_text(record, field, where):
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise AdjudicationError(
            "MISSING_LABEL_AUTHOR", f"{where}.{field} is required"
        )
    return value.strip()


def blind_label(sample, blind_labels, predictions, adjudications=None):
    """Seal blind labels, reveal predictions and adjudicate differences.

    Blind labels must cover the frozen sample exactly and may not contain any
    prediction field.  After sealing, predictions are revealed and compared
    per sample key.  Every differing key needs an adjudication by a reviewer
    other than the blind labeler, with a reason and final decision; otherwise
    ``MissingAdjudication`` blocks the result.
    """
    sample_errors = validate_sample(sample, check_reproducible=False)
    if sample_errors:
        raise SampleIntegrityError(
            "INVALID_SAMPLE", ",".join(sample_errors)
        )
    if not isinstance(blind_labels, dict):
        raise AdjudicationError(
            "INVALID_BLIND_LABELS", "blind_labels must be a mapping"
        )
    if not isinstance(predictions, dict):
        raise AdjudicationError(
            "INVALID_PREDICTIONS", "predictions must be a mapping"
        )
    if adjudications is None:
        adjudications = {}
    if not isinstance(adjudications, dict):
        raise AdjudicationError(
            "INVALID_ADJUDICATIONS", "adjudications must be a mapping"
        )

    items = {}
    for item in [*sample.get("texts", []), *sample.get("events", [])]:
        items[item["sample_key"]] = item
    expected_keys = set(items)
    supplied_keys = set(blind_labels)
    missing = sorted(expected_keys - supplied_keys)
    extra = sorted(supplied_keys - expected_keys)
    if missing or extra:
        raise AdjudicationError(
            "BLIND_COVERAGE_MISMATCH",
            f"missing={missing}, extra={extra}",
        )

    # Phase 1: validate and seal blind labels before inspecting predictions.
    sealed = {}
    for key in sorted(expected_keys):
        record = blind_labels[key]
        if not isinstance(record, dict):
            raise AdjudicationError(
                "INVALID_BLIND_RECORD", f"{key} must be a mapping"
            )
        reviewer = _require_independent_text(record, "reviewer", key)
        reason = _require_independent_text(record, "reason", key)
        labels = _normalize_label_payload(record, key, record=True)
        sealed[key] = {
            "reviewer": reviewer,
            "reason": reason,
            "labels": labels,
        }
    sealed_blind_digest = _digest(sealed)

    # Phase 2: reveal predictions only after the blind digest is frozen.
    missing_pred = sorted(expected_keys - set(predictions))
    extra_pred = sorted(set(predictions) - expected_keys)
    if missing_pred or extra_pred:
        raise AdjudicationError(
            "PREDICTION_COVERAGE_MISMATCH",
            f"missing={missing_pred}, extra={extra_pred}",
        )
    revealed = {}
    for key in sorted(expected_keys):
        revealed[key] = _normalize_label_payload(
            predictions[key], f"prediction:{key}"
        )
    predictions_digest = _digest(revealed)

    disagreements = sorted(
        key for key in expected_keys
        if _canonical(sealed[key]["labels"])
        != _canonical(revealed[key])
    )
    extra_adj = sorted(set(adjudications) - set(disagreements))
    if extra_adj:
        raise AdjudicationError(
            "UNEXPECTED_ADJUDICATION",
            f"adjudication supplied for non-disagreement keys: {extra_adj}",
        )

    # Phase 3: independent adjudication for every disagreement.
    gold = {}
    for key in sorted(expected_keys):
        item = items[key]
        record = sealed[key]
        final = record["labels"]
        adjudicated = False
        adjudicator = None
        adjudication_reason = None
        status = "agreed"
        if key in disagreements:
            adjudication = adjudications.get(key)
            if not isinstance(adjudication, dict):
                raise MissingAdjudication(
                    "MISSING_ADJUDICATION",
                    f"no adjudication for differing sample {key}",
                )
            adjudicator = _require_independent_text(
                adjudication, "adjudicator", f"adjudication:{key}"
            )
            if adjudicator.casefold() == record["reviewer"].casefold():
                raise MissingAdjudication(
                    "ADJUDICATOR_NOT_INDEPENDENT",
                    f"{key} adjudicator equals blind reviewer",
                )
            adjudication_reason = _require_independent_text(
                adjudication, "reason", f"adjudication:{key}"
            )
            if "decision" in adjudication:
                decision_payload = adjudication["decision"]
            elif "labels" in adjudication:
                decision_payload = adjudication["labels"]
            elif any(field in adjudication for field in LABEL_FIELDS):
                decision_payload = adjudication
            else:
                raise MissingAdjudication(
                    "MISSING_ADJUDICATION_DECISION",
                    f"{key} adjudication has no final decision",
                )
            final = _normalize_label_payload(
                decision_payload, f"adjudication:{key}"
            )
            adjudicated = True
            status = "adjudicated"
        page_start, page_end = _page_range(
            item.get("fragments"), item.get("page")
        )
        gold[key] = {
            "sample_key": key,
            "kind": item["kind"],
            "page_range": {"start": page_start, "end": page_end},
            "raw_span": [item.get("raw_start"), item.get("raw_end")],
            "entities": final["entities"],
            "topics": final["topics"],
            "relations": final["relations"],
            "reviewer": record["reviewer"],
            "reason": record["reason"],
            "status": status,
            "adjudicated": adjudicated,
            "adjudicator": adjudicator,
            "adjudication_reason": adjudication_reason,
        }

    return {
        "sample_digest": sample["digest"],
        "source_version": sample["source_version"],
        "seed": sample["seed"],
        "criteria": sample["criteria"],
        "sealed_blind_digest": sealed_blind_digest,
        "predictions_digest": predictions_digest,
        "disagreements": disagreements,
        "gold": gold,
        "predictions": revealed,
        "counts": {
            "texts": len(sample.get("texts", [])),
            "events": len(sample.get("events", [])),
            "disagreements": len(disagreements),
            "adjudicated": sum(
                1 for row in gold.values() if row["adjudicated"]
            ),
        },
        "blocked": False,
        "passed": True,
    }


def _relation_key(event_id, relation):
    if not isinstance(relation, dict):
        raise AdjudicationError(
            "INVALID_RELATION", f"{event_id} relation is not a mapping"
        )
    rel_type = relation.get("type")
    source = relation.get("source")
    target = relation.get("target")
    direction = relation.get("direction")
    if direction is not None:
        if not (isinstance(direction, list) and len(direction) == 2):
            raise AdjudicationError(
                "INVALID_DIRECTION", f"{event_id} has invalid direction"
            )
        if source is not None and source != direction[0]:
            raise AdjudicationError(
                "DIRECTION_ENDPOINT_MISMATCH",
                f"{event_id} source does not match direction",
            )
        if target is not None and target != direction[1]:
            raise AdjudicationError(
                "DIRECTION_ENDPOINT_MISMATCH",
                f"{event_id} target does not match direction",
            )
        source, target = direction[0], direction[1]
    if not isinstance(rel_type, str) or not rel_type:
        raise AdjudicationError(
            "INVALID_RELATION_TYPE", f"{event_id} has no relation type"
        )
    if not isinstance(source, str) or not source:
        raise AdjudicationError(
            "INVALID_ENDPOINT", f"{event_id} has no source endpoint"
        )
    if not isinstance(target, str) or not target:
        raise AdjudicationError(
            "INVALID_ENDPOINT", f"{event_id} has no target endpoint"
        )
    return (event_id, rel_type, source, target)


def _class_metrics(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else "N/A"
    recall = tp / (tp + fn) if tp + fn else "N/A"
    denominator = 2 * tp + fp + fn
    f1 = (2 * tp) / denominator if denominator else "N/A"
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def score_core_relations(gold_relations, predicted_relations):
    """Score core relations by exact (event, direction, type, endpoint) key."""
    gold_counter = Counter()
    pred_counter = Counter()
    for event_id, relations in gold_relations.items():
        for relation in relations:
            key = _relation_key(event_id, relation)
            if key[1] in CORE_RELATIONS:
                gold_counter[key] += 1
    for event_id, relations in predicted_relations.items():
        for relation in relations:
            key = _relation_key(event_id, relation)
            if key[1] in CORE_RELATIONS:
                pred_counter[key] += 1

    per_type = {}
    total_tp = total_fp = total_fn = 0
    for rel_type in CORE_RELATIONS:
        gold_c = Counter({
            key: count for key, count in gold_counter.items()
            if key[1] == rel_type
        })
        pred_c = Counter({
            key: count for key, count in pred_counter.items()
            if key[1] == rel_type
        })
        tp = sum((gold_c & pred_c).values())
        fp = sum(pred_c.values()) - tp
        fn = sum(gold_c.values()) - tp
        per_type[rel_type] = _class_metrics(tp, fp, fn)
        total_tp += tp
        total_fp += fp
        total_fn += fn
    denominator = 2 * total_tp + total_fp + total_fn
    micro_f1 = (2 * total_tp) / denominator if denominator else None
    return {
        "per_type": per_type,
        "tp": total_tp,
        "fp": total_fp,
        "fn": total_fn,
        "denominator": denominator,
        "micro_f1": micro_f1,
    }


def evaluate_gold(sample, labeling, predictions=None, threshold=CORE_MICRO_F1_MIN):
    """Evaluate frozen blind sample gold against revealed predictions.

    Missing gold/adjudication, missing predictions, malformed relations and a
    zero denominator for the mandatory merged core relation metric are
    recorded as blocking issues rather than converted into zero or perfect
    scores.  Per-class precision/recall/F1 without a denominator stay ``N/A``.
    """
    if threshold < CORE_MICRO_F1_MIN:
        raise SampleIntegrityError(
            "FROZEN_THRESHOLD_MISMATCH",
            f"threshold cannot be below {CORE_MICRO_F1_MIN}",
        )
    blocked = []
    issues = []
    sample_errors = validate_sample(sample, check_reproducible=False)
    if sample_errors:
        blocked.append("INVALID_SAMPLE")
        issues.extend(sample_errors)
    if not isinstance(labeling, dict):
        blocked.append("MISSING_GOLD")
        issues.append("labeling is not a mapping")
        gold = {}
        revealed = {}
    else:
        if labeling.get("sample_digest") != sample.get("digest"):
            blocked.append("SAMPLE_DIGEST_MISMATCH")
        gold = labeling.get("gold")
        if not isinstance(gold, dict):
            blocked.append("MISSING_GOLD")
            gold = {}
        revealed = predictions
        if revealed is None:
            revealed = labeling.get("predictions")
        if not isinstance(revealed, dict):
            blocked.append("MISSING_PREDICTIONS")
            revealed = {}
        if labeling.get("disagreements"):
            missing_adj = [
                key for key in labeling.get("disagreements", [])
                if not isinstance(gold.get(key), dict)
                or gold[key].get("adjudicated") is not True
                or not str(gold[key].get("adjudicator") or "").strip()
                or not str(gold[key].get("adjudication_reason") or "").strip()
                or str(gold[key].get("adjudicator") or "").strip().casefold()
                == str(gold[key].get("reviewer") or "").strip().casefold()
            ]
            if missing_adj:
                blocked.append("MISSING_ADJUDICATION")
                issues.append(f"unadjudicated={missing_adj}")

    required_keys = [
        item["sample_key"]
        for item in [*sample.get("texts", []), *sample.get("events", [])]
    ]
    missing_gold = sorted(set(required_keys) - set(gold))
    missing_pred = sorted(set(required_keys) - set(revealed))
    if missing_gold:
        blocked.append("MISSING_GOLD")
        issues.append(f"missing_gold={missing_gold}")
    if missing_pred:
        blocked.append("MISSING_PREDICTION")
        issues.append(f"missing_prediction={missing_pred}")
    for key in required_keys:
        row = gold.get(key)
        if not isinstance(row, dict):
            continue
        if not str(row.get("reviewer") or "").strip():
            blocked.append("MISSING_REVIEWER")
            issues.append(f"{key}:missing reviewer")
        if not str(row.get("reason") or "").strip():
            blocked.append("MISSING_REASON")
            issues.append(f"{key}:missing reason")
        if row.get("status") not in ("agreed", "adjudicated"):
            blocked.append("GOLD_NOT_RESOLVED")
            issues.append(f"{key}:invalid status {row.get('status')!r}")
        if row.get("status") == "adjudicated":
            if row.get("adjudicated") is not True:
                blocked.append("MISSING_ADJUDICATION")
                issues.append(f"{key}:adjudicated status without flag")
            if not str(row.get("adjudicator") or "").strip():
                blocked.append("MISSING_ADJUDICATION")
                issues.append(f"{key}:missing adjudicator")
            if not str(row.get("adjudication_reason") or "").strip():
                blocked.append("MISSING_ADJUDICATION")
                issues.append(f"{key}:missing adjudication reason")
        page_range = row.get("page_range")
        if not isinstance(page_range, dict):
            blocked.append("MISSING_PAGE_RANGE")
            issues.append(f"{key}:missing page range")
        for field in LABEL_FIELDS:
            if field in row and not isinstance(row[field], list):
                blocked.append("INVALID_GOLD_LABEL")
                issues.append(f"{key}:{field} is not a list")

    gold_relations = {}
    predicted_relations = {}
    try:
        for item in sample.get("events", []):
            key = item["sample_key"]
            event_id = item.get("event_id")
            gold_row = gold.get(key)
            pred_row = revealed.get(key)
            gold_relations[event_id] = (
                _normalize_relations(gold_row.get("relations"))
                if isinstance(gold_row, dict) else []
            )
            if isinstance(pred_row, dict):
                pred_relations = pred_row.get("relations")
            elif isinstance(pred_row, list):
                pred_relations = pred_row
            else:
                pred_relations = []
            predicted_relations[event_id] = _normalize_relations(pred_relations)
        core = score_core_relations(gold_relations, predicted_relations)
    except AdjudicationError as exc:
        blocked.append(exc.code)
        issues.append(str(exc))
        core = score_core_relations({}, {})

    core_blocked = []
    if core["denominator"] == 0:
        core_blocked.append("CORE_MICRO_F1_ZERO_DENOMINATOR")
    elif core["micro_f1"] < threshold:
        core_blocked.append("CORE_MICRO_F1_BELOW_THRESHOLD")
    blocked.extend(core_blocked)
    blocked = sorted(set(blocked))
    report = {
        "sample_digest": sample.get("digest"),
        "counts": {
            "texts": len(sample.get("texts", [])),
            "events": len(sample.get("events", [])),
            "gold": len(gold),
        },
        "core": core,
        "threshold": threshold,
        "blocked_items": blocked,
        "issues": issues,
        "blocked": bool(blocked),
        "passed": not blocked,
    }
    return report


def assert_gold(report):
    """Raise AssertionError when the AC-26 gold evaluation is blocked."""
    if not isinstance(report, dict) or report.get("passed") is not True:
        codes = (report or {}).get("blocked_items", ["UNKNOWN_BLOCK"])
        raise AssertionError("GOLD_BLOCKED: " + ",".join(codes))
    return True
