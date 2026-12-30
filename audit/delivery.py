"""Delivery and selective-result validation for Task 1.9.8 (AC-01 / AC-24)."""

import sys

sys.dont_write_bytecode = True

from collections import OrderedDict
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]

ENTRY_PATH = "web/index.html"
EVENTS_PATH = "data/hbh_events_raw.json"
PARAGRAPHS_PATH = "data/paragraphs.json"
GRAPH_PATH = "data/hbh_knowledge_graph.json"
OVERVIEW_PATH = "data/overview.json"
BRUSH_PATH = "data/brush.json"
INDEX_MANIFEST_PATH = "indexes/manifest.json"
INDEX_PAYLOAD_PATH = "indexes/retrieval.json"
REGISTRY_PATH = "tests/registry.json"
CURRENT_MANIFEST = "checkpoints/C5/current/manifest.json"

REQUIRED_DELIVERY_OUTPUTS = (
    ENTRY_PATH,
    EVENTS_PATH,
    PARAGRAPHS_PATH,
    GRAPH_PATH,
    INDEX_MANIFEST_PATH,
    INDEX_PAYLOAD_PATH,
)
SCREENS = ("prologue", "map", "atlas", "river", "brush")
STATUSES = ("passed", "failed", "missing", "stale", "blocked",
            "physical_pending")
SELECTABLE = ("failed", "missing", "stale")
RESULT_FIELDS = (
    "check_id",
    "req_id",
    "prd_id",
    "ac_id",
    "owner",
    "function",
    "inputs",
    "expected",
    "dependencies",
    "viewport",
    "kind",
)
LAYERS = ("1", "2", "3", "4", "5")


class DeliveryValidationError(AssertionError):
    """Assertion failure carrying the frozen assertion code."""

    code = "ERR_ASSERTION"

    def __init__(self, message, reason=None):
        super().__init__(message)
        self.code = "ERR_ASSERTION"
        self.reason = reason or "DELIVERY_INVALID"


def require(condition, message, reason=None):
    if not condition:
        raise DeliveryValidationError(message, reason)


def canonical_json(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    )


def digest_value(value):
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}",
                "DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def load_json(path):
    path = Path(path)
    require(path.is_file(), f"missing file: {path}", "MISSING_FILE")
    raw = path.read_bytes()
    require(not raw.startswith(b"\xef\xbb\xbf"),
            f"BOM not allowed: {path}", "BOM_NOT_ALLOWED")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DeliveryValidationError(
            f"invalid UTF-8 in {path}: {exc}", "INVALID_ENCODING"
        ) from exc
    require("\ufffd" not in text and "??" not in text,
            f"invalid replacement or question marks: {path}",
            "INVALID_TEXT")
    try:
        return json.loads(text, object_pairs_hook=_unique_pairs)
    except json.JSONDecodeError as exc:
        raise DeliveryValidationError(
            f"invalid JSON in {path}: {exc}", "INVALID_JSON"
        ) from exc


def _safe_relative(relative, label="path"):
    require(isinstance(relative, str) and relative,
            f"invalid {label}: {relative!r}", "INVALID_PATH")
    pure = Path(relative)
    require(not pure.is_absolute() and ".." not in pure.parts
            and "\\" not in relative and ":" not in relative
            and all(part not in ("", ".") for part in pure.parts),
            f"unsafe {label}: {relative!r}", "UNSAFE_PATH")
    return pure


def _manifest_document(manifest, root):
    root = Path(root).resolve()
    if isinstance(manifest, dict):
        doc = deepcopy(manifest)
        manifest_path = None
        manifest_digest = digest_value(doc)
        candidate_root = root
        explicit_root = doc.get("root")
        if isinstance(explicit_root, str) and explicit_root:
            candidate_root = (root / _safe_relative(explicit_root, "root")).resolve()
    else:
        path = Path(manifest)
        if not path.is_absolute():
            path = root / path
        if path.is_dir():
            path = path / "manifest.json"
        path = path.resolve()
        require(path.is_file(), f"missing candidate manifest: {path}",
                "MISSING_MANIFEST")
        doc = load_json(path)
        manifest_path = path
        manifest_digest = sha256_file(path)
        parent = path.parent
        candidate = doc.get("candidate") if isinstance(doc, dict) else None
        candidate_root = parent
        if parent.name == "current" and isinstance(candidate, str) and candidate:
            archived = parent.parent / "candidates" / candidate
            if archived.is_dir() or (archived / "manifest.json").is_file():
                candidate_root = archived
    require(isinstance(doc, dict), "candidate manifest must be an object",
            "INVALID_MANIFEST")
    candidate = doc.get("candidate")
    require(isinstance(candidate, str) and candidate.strip(),
            "candidate manifest missing candidate id", "MISSING_CANDIDATE")
    stage = doc.get("stage")
    require(isinstance(stage, str) and stage.strip(),
            "candidate manifest missing stage", "MISSING_STAGE")
    version = doc.get("version")
    require(isinstance(version, str) and version.strip(),
            "candidate manifest missing version", "MISSING_VERSION")
    outputs = doc.get("outputs")
    require(isinstance(outputs, dict) and outputs,
            "candidate manifest outputs missing", "MISSING_OUTPUTS")
    if "issues" in doc:
        require(isinstance(doc["issues"], list) and not doc["issues"],
                "candidate manifest contains issues", "MANIFEST_HAS_ISSUES")
    provenance = doc.get("provenance")
    require(isinstance(provenance, dict) and provenance,
            "candidate manifest provenance missing",
            "MISSING_PROVENANCE")
    return doc, manifest_path, candidate_root.resolve(), manifest_digest


def lock_candidate(manifest, root=ROOT):
    """Resolve current/C5 manifest to one immutable candidate lock."""
    root = Path(root).resolve()
    doc, manifest_path, candidate_root, manifest_digest = _manifest_document(
        manifest, root
    )
    outputs = doc["outputs"]
    verified = {}
    for relative, expected in outputs.items():
        _safe_relative(relative, "output path")
        require(isinstance(expected, str) and re.fullmatch(r"[0-9a-f]{64}\n?".strip(),
                                                           expected),
                f"invalid output digest for {relative}: {expected!r}",
                "INVALID_DIGEST")
        target = (candidate_root / relative).resolve()
        require(target.is_relative_to(candidate_root),
                f"output escapes candidate root: {relative}",
                "OUTPUT_ESCAPE")
        require(target.is_file(), f"missing candidate output: {relative}",
                "MISSING_OUTPUT")
        actual = sha256_file(target)
        require(actual == expected,
                f"candidate output digest mismatch: {relative}",
                "OUTPUT_DIGEST_MISMATCH")
        verified[relative] = actual
    core = {
        "candidate": doc["candidate"],
        "stage": doc["stage"],
        "version": doc["version"],
        "manifest_digest": manifest_digest,
        "outputs": {key: verified[key] for key in sorted(verified)},
    }
    lock_digest = digest_value(core)
    lock = dict(core)
    lock["lock_digest"] = lock_digest
    lock["candidate_root"] = str(candidate_root)
    lock["manifest_path"] = str(manifest_path) if manifest_path else None
    lock["manifest"] = doc
    return lock


def _public_lock(lock):
    return {
        "candidate": lock["candidate"],
        "stage": lock["stage"],
        "version": lock["version"],
        "manifest_digest": lock["manifest_digest"],
        "outputs": deepcopy(lock["outputs"]),
        "lock_digest": lock["lock_digest"],
    }


def _validate_entry_links(html, candidate_root):
    require(html.lstrip().startswith("<!DOCTYPE html>"),
            "entry must declare HTML5 doctype", "INVALID_ENTRY")
    require("\ufffd" not in html and "??" not in html,
            "entry contains invalid text markers", "INVALID_ENTRY")
    screens = re.findall(r'<section\b[^>]*\bid\s*=\s*["\']([^"\']+)["\']', html,
                         re.I)
    require(screens == list(SCREENS),
            f"entry must contain five ordered screens, got {screens}",
            "ENTRY_SCREENS_MISMATCH")
    web_root = (candidate_root / "web").resolve()
    refs = []
    for match in re.finditer(r'\b(?:src|href)\s*=\s*["\']([^"\']+)["\']', html,
                             re.I):
        value = match.group(1).strip()
        if not value:
            continue
        lower = value.lower()
        if lower.startswith(("data:", "#")):
            continue
        require(not lower.startswith(("http://", "https://", "//", "file:",
                                      "javascript:", "ftp://")),
                f"external reference forbidden: {value}",
                "EXTERNAL_REFERENCE")
        cleaned = value.split("#", 1)[0].split("?", 1)[0]
        require(cleaned and not cleaned.startswith("/"),
                f"invalid local reference: {value}", "INVALID_REFERENCE")
        target = (web_root / cleaned).resolve()
        require(target.is_relative_to(candidate_root),
                f"reference escapes candidate root: {value}",
                "REFERENCE_ESCAPE")
        require(target.is_file(), f"missing local reference: {value}",
                "BROKEN_LINK")
        refs.append(cleaned)
    require(any(ref.endswith(".js") for ref in refs),
            "entry must load a local script", "BROKEN_LINK")
    return refs


def _validate_events(events_doc, paragraphs_doc, candidate_root):
    require(isinstance(events_doc, dict), "events table must be an object",
            "INVALID_EVENTS")
    provenance = events_doc.get("provenance")
    require(isinstance(provenance, dict), "events provenance missing",
            "MISSING_PROVENANCE")
    for field in ("document_id", "layout_id", "source"):
        require(isinstance(provenance.get(field), str)
                and provenance.get(field).strip(),
                f"events provenance missing {field}", "MISSING_PROVENANCE")
    require(provenance["source"] == "raw_data/黄賓虹年譜黄賓虹年譜1.doc",
            "events provenance source differs from authorized document",
            "SOURCE_MISMATCH")
    outputs = events_doc.get("outputs")
    require(isinstance(outputs, dict), "events outputs missing",
            "INVALID_EVENTS")
    events = outputs.get("events")
    require(isinstance(events, list) and events,
            "events list missing or empty", "MISSING_EVENTS")
    require(isinstance(paragraphs_doc, list) and paragraphs_doc,
            "paragraphs list missing or empty", "MISSING_PARAGRAPHS")
    paragraphs = {}
    for row in paragraphs_doc:
        require(isinstance(row, dict), "invalid paragraph row",
                "INVALID_PARAGRAPHS")
        para_id = row.get("para_id")
        require(isinstance(para_id, str) and para_id not in paragraphs,
                f"invalid or duplicate paragraph id: {para_id}",
                "INVALID_PARAGRAPHS")
        paragraphs[para_id] = row
    seen = set()
    traceable = 0
    for event in events:
        require(isinstance(event, dict), "invalid event row", "INVALID_EVENTS")
        event_id = event.get("event_id")
        require(isinstance(event_id, str) and event_id not in seen,
                f"invalid or duplicate event id: {event_id}", "INVALID_EVENTS")
        seen.add(event_id)
        para_id = event.get("para_id")
        paragraph = paragraphs.get(para_id)
        require(paragraph is not None,
                f"event paragraph missing: {event_id}:{para_id}",
                "BROKEN_TRACEABILITY")
        spans = event.get("evidence_spans")
        require(isinstance(spans, list) and spans,
                f"event evidence spans missing: {event_id}",
                "BROKEN_TRACEABILITY")
        pieces = []
        para_start = paragraph.get("raw_start")
        para_end = paragraph.get("raw_end")
        raw_para = paragraph.get("raw_para")
        require(type(para_start) is int and type(para_end) is int
                and isinstance(raw_para, str)
                and 0 <= para_start <= para_end
                and len(raw_para) == para_end - para_start,
                f"invalid paragraph span: {para_id}", "INVALID_PARAGRAPHS")
        for span in spans:
            require(isinstance(span, dict)
                    and span.get("event_id") == event_id
                    and span.get("para_id") == para_id,
                    f"event span identity mismatch: {event_id}",
                    "BROKEN_TRACEABILITY")
            start = span.get("raw_start")
            end = span.get("raw_end")
            require(type(start) is int and type(end) is int
                    and para_start <= start < end <= para_end,
                    f"event span out of paragraph range: {event_id}",
                    "BROKEN_TRACEABILITY")
            if "page" in span:
                require(span["page"] == paragraph.get("page")
                        and (event.get("page") == span["page"]),
                        f"event span page mismatch: {event_id}",
                        "BROKEN_TRACEABILITY")
            pieces.append(raw_para[start - para_start:end - para_start])
        require("".join(pieces) == event.get("raw_text"),
                f"event raw_text does not match cited paragraph span: {event_id}",
                "BROKEN_TRACEABILITY")
        traceable += 1
    return provenance, len(events), traceable


def _validate_graph(graph_doc, events_provenance):
    require(isinstance(graph_doc, dict), "knowledge graph must be an object",
            "INVALID_GRAPH")
    provenance = graph_doc.get("provenance")
    require(isinstance(provenance, dict), "graph provenance missing",
            "MISSING_PROVENANCE")
    for field in ("document_id", "layout_id", "source"):
        require(provenance.get(field) == events_provenance.get(field),
                f"graph provenance version mix: {field}",
                "VERSION_MIX")
    outputs = graph_doc.get("outputs")
    require(isinstance(outputs, dict), "graph outputs missing", "INVALID_GRAPH")
    nodes = outputs.get("nodes")
    edges = outputs.get("edges")
    require(isinstance(nodes, list) and nodes,
            "graph nodes missing or empty", "MISSING_GRAPH")
    require(isinstance(edges, list) and edges,
            "graph edges missing or empty", "MISSING_GRAPH")
    node_ids = set()
    for node in nodes:
        require(isinstance(node, dict)
                and isinstance(node.get("id"), str)
                and node["id"] not in node_ids,
                "invalid or duplicate graph node", "INVALID_GRAPH")
        node_ids.add(node["id"])
    edge_ids = set()
    for edge in edges:
        require(isinstance(edge, dict)
                and isinstance(edge.get("id"), str)
                and edge["id"] not in edge_ids,
                "invalid or duplicate graph edge", "INVALID_GRAPH")
        edge_ids.add(edge["id"])
        require(edge.get("source") in node_ids and edge.get("target") in node_ids,
                f"dangling graph edge: {edge['id']}", "BROKEN_LINK")
    return len(nodes), len(edges)


def _validate_index(candidate_root, events_doc, graph_doc):
    manifest = load_json(candidate_root / INDEX_MANIFEST_PATH)
    require(isinstance(manifest, dict), "index manifest must be an object",
            "INVALID_INDEX")
    require(manifest.get("schema") == 1, "index schema must be 1",
            "INVALID_INDEX")
    require(manifest.get("issues") == [], "index manifest has issues",
            "INVALID_INDEX")
    for field in ("inputs", "outputs", "provenance", "counts",
                  "index_version", "snapshot_version"):
        require(field in manifest, f"index manifest missing {field}",
                "MISSING_INDEX")
    unsigned = deepcopy(manifest)
    snapshot = unsigned.pop("snapshot_version")
    require(digest_value(unsigned) == snapshot,
            "index manifest snapshot checksum mismatch", "INVALID_INDEX")
    outputs = manifest.get("outputs")
    require(isinstance(outputs, dict) and INDEX_PAYLOAD_PATH in outputs,
            "index manifest missing retrieval payload output", "MISSING_INDEX")
    payload_path = candidate_root / INDEX_PAYLOAD_PATH
    require(payload_path.is_file(),
            "offline retrieval index payload missing", "MISSING_INDEX")
    require(sha256_file(payload_path) == outputs[INDEX_PAYLOAD_PATH],
            "offline retrieval index digest mismatch", "INDEX_DIGEST_MISMATCH")
    payload = load_json(payload_path)
    require(isinstance(payload, dict), "retrieval payload must be an object",
            "INVALID_INDEX")
    require(payload.get("issues") == [], "retrieval payload has issues",
            "INVALID_INDEX")
    require(payload.get("provenance") == manifest.get("provenance"),
            "index provenance version mix", "VERSION_MIX")
    require(payload.get("counts") == manifest.get("counts"),
            "index counts disagree with manifest", "VERSION_MIX")
    require(payload.get("provenance", {}).get("index_version")
            == manifest.get("index_version"),
            "index version mismatch", "VERSION_MIX")
    events_version = manifest.get("provenance", {}).get("events_version")
    graph_version = manifest.get("provenance", {}).get("graph_version")
    require(events_version is None or events_version == digest_value(events_doc),
            "index events_version disagrees with chronicle", "VERSION_MIX")
    require(graph_version is None or graph_version == digest_value(graph_doc),
            "index graph_version disagrees with knowledge graph", "VERSION_MIX")
    inputs = manifest.get("inputs")
    require(isinstance(inputs, dict) and inputs,
            "index manifest inputs missing", "MISSING_INDEX")
    for relative, expected in inputs.items():
        _safe_relative(relative, "index input")
        target = candidate_root / relative
        require(target.is_file(), f"missing index input: {relative}",
                "MISSING_INDEX")
        require(sha256_file(target) == expected,
                f"index input digest mismatch: {relative}",
                "INDEX_INPUT_MISMATCH")
    return manifest


def _validate_views(candidate_root, events_provenance):
    versions = []
    if (candidate_root / OVERVIEW_PATH).is_file():
        overview = load_json(candidate_root / OVERVIEW_PATH)
        version = (overview.get("meta") or {}).get("version") if isinstance(
            overview, dict) else None
        if version is not None:
            versions.append(("overview", version))
        if isinstance(overview, dict) and isinstance(overview.get("provenance"), dict):
            for field in ("document_id", "layout_id", "source"):
                require(overview["provenance"].get(field)
                        == events_provenance.get(field),
                        f"overview provenance version mix: {field}",
                        "VERSION_MIX")
    if (candidate_root / BRUSH_PATH).is_file():
        brush = load_json(candidate_root / BRUSH_PATH)
        version = (brush.get("meta") or {}).get("version") if isinstance(
            brush, dict) else None
        if version is not None:
            versions.append(("brush", version))
    if versions:
        require(len({value for _, value in versions}) == 1,
                f"display view versions disagree: {versions}", "VERSION_MIX")
    return versions


def _registered_result_path(root, candidate, results):
    if isinstance(results, (dict, list)):
        return None, results
    if results is not None:
        path = Path(results)
        return (path if path.is_absolute() else root / path), None
    return root / "tests" / "results" / candidate / "registered.json", None


def _normalize_registered(doc):
    require(isinstance(doc, dict), "registered results must be an object",
            "INVALID_RESULTS")
    if "checks" in doc:
        raw = doc["checks"]
    elif "results" in doc:
        raw = doc["results"]
    elif "entries" in doc:
        raw = doc["entries"]
    else:
        require(False, "registered results missing checks", "INVALID_RESULTS")
    records = OrderedDict()
    if isinstance(raw, dict):
        for key, value in raw.items():
            require(isinstance(value, dict),
                    f"invalid result record for {key}", "INVALID_RESULTS")
            check_id = value.get("check_id", key)
            require(check_id == key,
                    f"result key mismatch: {key} != {check_id}",
                    "RESULT_KEY_MISMATCH")
            require(key not in records, f"duplicate result key: {key}",
                    "DUPLICATE_RESULT_KEY")
            records[key] = deepcopy(value)
    elif isinstance(raw, list):
        for value in raw:
            require(isinstance(value, dict), "result record must be an object",
                    "INVALID_RESULTS")
            key = value.get("check_id")
            require(isinstance(key, str) and key,
                    "result record missing check_id", "INVALID_RESULTS")
            require(key not in records, f"duplicate result key: {key}",
                    "DUPLICATE_RESULT_KEY")
            records[key] = deepcopy(value)
    else:
        require(False, "registered checks must be an object or list",
                "INVALID_RESULTS")
    doc = dict(doc)
    doc["checks"] = records
    return doc


def _validate_results_document(doc, registry, lock):
    doc = _normalize_registered(doc)
    candidate = lock["candidate"]
    version = lock.get("version")
    if "candidate" in doc:
        require(doc["candidate"] == candidate,
                f"result candidate mismatch: {doc['candidate']} != {candidate}",
                "CANDIDATE_MISMATCH")
    if "lock_digest" in doc and lock.get("lock_digest"):
        require(doc["lock_digest"] == lock["lock_digest"],
                "result lock digest mismatch", "LOCK_MISMATCH")
    if "version" in doc and version is not None:
        require(doc["version"] == version,
                f"result version mismatch: {doc['version']} != {version}",
                "VERSION_MISMATCH")
    if "layers" in doc:
        layers = doc["layers"]
        require(isinstance(layers, dict) and set(layers) == set(LAYERS),
                "five-layer result summary must cover layers 1..5",
                "LAYERS_MISMATCH")
    entries = registry["entries"]
    by_id = {entry["check_id"]: entry for entry in entries}
    records = doc["checks"]
    for check_id, record in records.items():
        require(check_id in by_id,
                f"unexpected result key not in registry: {check_id}",
                "UNEXPECTED_RESULT_KEY")
        entry = by_id[check_id]
        status = record.get("status")
        require(status in STATUSES,
                f"invalid result status for {check_id}: {status!r}",
                "INVALID_STATUS")
        if "candidate" in record:
            require(record["candidate"] == candidate,
                    f"result candidate mismatch for {check_id}",
                    "CANDIDATE_MISMATCH")
        if "version" in record and version is not None:
            require(record["version"] == version,
                    f"result version mismatch for {check_id}",
                    "VERSION_MISMATCH")
        if "owner" in record:
            require(record["owner"] == entry["owner"],
                    f"result owner mismatch for {check_id}",
                    "OWNER_MISMATCH")
        if "function" in record:
            require(record["function"] == entry["function"],
                    f"result function mismatch for {check_id}",
                    "FUNCTION_MISMATCH")
        if "viewport" in record:
            expected_viewports = list(entry.get("viewport") or [])
            actual = record["viewport"]
            actual_list = actual if isinstance(actual, list) else [actual]
            require(all(item in expected_viewports for item in actual_list),
                    f"result viewport mismatch for {check_id}: {actual!r}",
                    "VIEWPORT_MISMATCH")
            if "@" in check_id:
                suffix = check_id.rsplit("@", 1)[1]
                require(actual == suffix,
                        f"result viewport mismatch for {check_id}: {actual!r}",
                        "VIEWPORT_MISMATCH")
        if status == "passed":
            require(record.get("issues", []) == [],
                    f"passed result has issues for {check_id}",
                    "INVALID_RESULTS")
            if "passed" in record:
                require(record["passed"] is True,
                        f"passed status disagrees with passed flag: {check_id}",
                        "INVALID_RESULTS")
        elif status in ("failed", "stale", "blocked", "physical_pending"):
            if "passed" in record:
                require(record["passed"] is False,
                        f"{status} status disagrees with passed flag: {check_id}",
                        "INVALID_RESULTS")
        measurement = record.get("physical_measurement")
        if measurement is not None or record.get("physical") is True:
            require(isinstance(measurement, dict),
                    f"invalid physical measurement for {check_id}",
                    "INVALID_PHYSICAL")
            require(measurement.get("candidate") == candidate,
                    f"physical measurement candidate mismatch for {check_id}",
                    "INVALID_PHYSICAL")
            require(measurement.get("viewport") in (entry.get("viewport") or []),
                    f"physical measurement viewport mismatch for {check_id}",
                    "INVALID_PHYSICAL")
            require(measurement.get("independent") is True
                    and measurement.get("measured") is True,
                    f"physical measurement is not independent and measured: {check_id}",
                    "INVALID_PHYSICAL")
            measured_status = measurement.get("status")
            require(measured_status in ("passed", "failed"),
                    f"physical measurement status invalid for {check_id}",
                    "INVALID_PHYSICAL")
            if status != "physical_pending":
                require(status == measured_status,
                        f"physical measurement status mismatch for {check_id}",
                        "INVALID_PHYSICAL")
            if status == "physical_pending":
                record["status"] = measured_status
    return doc


def _validate_registry(registry):
    require(isinstance(registry, dict), "registry must be an object",
            "INVALID_REGISTRY")
    entries = registry.get("entries")
    require(isinstance(entries, list) and entries,
            "registry entries missing", "INVALID_REGISTRY")
    by_id = OrderedDict()
    for entry in entries:
        require(isinstance(entry, dict), "registry entry must be an object",
                "INVALID_REGISTRY")
        for field in ("check_id", "owner", "function", "inputs", "expected",
                      "dependencies", "viewport"):
            require(field in entry, f"registry entry missing {field}",
                    "INVALID_REGISTRY")
        check_id = entry["check_id"]
        require(isinstance(check_id, str) and check_id.strip(),
                "invalid check_id", "INVALID_REGISTRY")
        require(check_id not in by_id, f"duplicate registry key: {check_id}",
                "DUPLICATE_REGISTRY_KEY")
        require(isinstance(entry["owner"], str) and entry["owner"].strip(),
                f"{check_id}: missing owner", "INVALID_REGISTRY")
        require(isinstance(entry["function"], str) and entry["function"].strip(),
                f"{check_id}: missing function", "INVALID_REGISTRY")
        require(isinstance(entry["expected"], str) and entry["expected"].strip(),
                f"{check_id}: missing expected", "INVALID_REGISTRY")
        inputs = entry["inputs"]
        require(isinstance(inputs, list) and inputs
                and all(isinstance(item, str) and item.strip() for item in inputs)
                and len(inputs) == len(set(inputs)),
                f"{check_id}: invalid inputs", "INVALID_REGISTRY")
        dependencies = entry["dependencies"]
        require(isinstance(dependencies, list)
                and all(isinstance(item, str) and item for item in dependencies)
                and len(dependencies) == len(set(dependencies)),
                f"{check_id}: invalid dependencies", "INVALID_REGISTRY")
        viewport = entry["viewport"]
        require(isinstance(viewport, list)
                and all(isinstance(item, str) for item in viewport)
                and len(viewport) == len(set(viewport)),
                f"{check_id}: invalid viewport", "INVALID_REGISTRY")
        if "@" in check_id:
            suffix = check_id.rsplit("@", 1)[1]
            require(viewport == [suffix],
                    f"{check_id}: result viewport binding mismatch",
                    "INVALID_REGISTRY")
        by_id[check_id] = entry
    for check_id, entry in by_id.items():
        for dependency in entry["dependencies"]:
            require(dependency in by_id,
                    f"{check_id}: unknown dependency {dependency}",
                    "INVALID_REGISTRY")
            require(dependency != check_id,
                    f"{check_id}: self dependency", "INVALID_REGISTRY")
    visiting = set()
    visited = set()

    def visit(check_id):
        if check_id in visiting:
            raise DeliveryValidationError(
                f"dependency cycle at {check_id}", "DEPENDENCY_CYCLE"
            )
        if check_id in visited:
            return
        visiting.add(check_id)
        for dependency in by_id[check_id]["dependencies"]:
            visit(dependency)
        visiting.remove(check_id)
        visited.add(check_id)

    for check_id in by_id:
        visit(check_id)
    return by_id


def load_registry(registry=None, root=ROOT):
    if registry is None:
        registry = Path(root) / REGISTRY_PATH
    if isinstance(registry, dict):
        return deepcopy(registry)
    path = Path(registry)
    if not path.is_absolute():
        path = Path(root) / path
    return load_json(path)


def entry_digest(entry):
    payload = {
        key: entry.get(key)
        for key in ("check_id", "owner", "function", "inputs", "expected",
                    "dependencies", "viewport", "kind")
    }
    return digest_value(payload)


def _layer_for(check_id):
    if check_id.startswith("G") or check_id == "AC-25":
        return "1"
    if check_id == "AC-26":
        return "2"
    if check_id.startswith(("B", "SCREEN")) or check_id == "AC-28":
        return "4"
    if check_id.startswith("V") or check_id == "AC-29":
        return "5"
    return "3"


def _selected_set(selected):
    if selected is None:
        return set(SELECTABLE)
    if isinstance(selected, str):
        values = [item.strip() for item in selected.split(",") if item.strip()]
    else:
        values = list(selected)
    require(values and all(value in SELECTABLE for value in values),
            f"selected statuses must be subset of {SELECTABLE}: {values!r}",
            "INVALID_SELECTION")
    return set(values)


def _topological_entries(by_id):
    ordered = []
    seen = set()

    def visit(check_id):
        if check_id in seen:
            return
        for dependency in by_id[check_id]["dependencies"]:
            visit(dependency)
        seen.add(check_id)
        ordered.append(check_id)

    for check_id in by_id:
        visit(check_id)
    return ordered


def results(registry=None, registered=None, *, root=ROOT, lock=None,
            candidate=None, stage="C5", version="1.0.0", lock_digest=None,
            selected=("failed", "missing", "stale")):
    """Validate actual results and compute selective rerun scheduling."""
    root = Path(root).resolve()
    registry_doc = load_registry(registry, root)
    by_id = _validate_registry(registry_doc)
    if lock is None:
        require(isinstance(candidate, str) and candidate,
                "candidate lock or candidate id required", "MISSING_CANDIDATE")
        lock_digest = lock_digest or digest_value({
            "candidate": candidate, "stage": stage, "version": version,
        })
        lock = {
            "candidate": candidate,
            "stage": stage,
            "version": version,
            "lock_digest": lock_digest,
            "outputs": {},
            "manifest_digest": lock_digest,
        }
    else:
        require(isinstance(lock, dict) and "candidate" in lock,
                "invalid candidate lock", "INVALID_LOCK")
    selected_statuses = _selected_set(selected)
    registry_digest = digest_value(registry_doc)
    if registered is None:
        result_path = root / "tests" / "results" / lock["candidate"] / "registered.json"
        if result_path.is_file():
            document = load_json(result_path)
        else:
            document = None
    elif isinstance(registered, (dict, list)):
        result_path = None
        document = registered
    else:
        result_path = Path(registered)
        if not result_path.is_absolute():
            result_path = root / result_path
        document = load_json(result_path) if result_path.is_file() else None
    if document is None:
        doc = {
            "candidate": lock["candidate"],
            "checks": OrderedDict(),
            "layers": {layer: {"passed": False, "checks": []} for layer in LAYERS},
        }
    else:
        doc = _validate_results_document(document, registry_doc, lock)
    records = doc["checks"]
    if "registry_digest" in doc and doc["registry_digest"] != registry_digest:
        registry_stale = True
    else:
        registry_stale = False

    topo = _topological_entries(by_id)
    statuses = OrderedDict()
    for check_id in topo:
        entry = by_id[check_id]
        record = records.get(check_id)
        dependencies_passed = all(
            statuses.get(dep) == "passed"
            for dep in entry["dependencies"]
        )
        if record is None:
            status = "missing"
        else:
            raw_status = record.get("status")
            digest_mismatch = (
                registry_stale
                or ("entry_digest" in record
                    and record["entry_digest"] != entry_digest(entry))
            )
            if raw_status == "passed":
                if digest_mismatch or not dependencies_passed:
                    status = "stale"
                else:
                    status = "passed"
            elif raw_status == "failed":
                status = "failed"
            elif raw_status == "stale":
                status = "stale"
            elif raw_status == "blocked":
                if not dependencies_passed:
                    status = "blocked"
                elif (record.get("previous_status") in ("failed", "stale")
                      or record.get("invalidated") is True
                      or digest_mismatch):
                    status = "stale"
                else:
                    status = "missing"
            elif raw_status == "physical_pending":
                if not dependencies_passed:
                    status = "stale"
                else:
                    status = "physical_pending"
            else:
                status = "missing"
        statuses[check_id] = status

    grouped = {key: [] for key in STATUSES}
    for check_id, status in statuses.items():
        grouped[status].append(check_id)
    selected_ids = [
        check_id for check_id in topo
        if statuses[check_id] in selected_statuses
    ]
    reused_ids = [
        check_id for check_id in topo if statuses[check_id] == "passed"
    ]
    layers = {}
    for layer in LAYERS:
        ids = [check_id for check_id in topo
               if _layer_for(check_id) == layer]
        layers[layer] = {
            "checks": ids,
            "passed": bool(ids) and all(statuses[item] == "passed"
                                        for item in ids),
            "failed": [item for item in ids if statuses[item] == "failed"],
            "missing": [item for item in ids if statuses[item] == "missing"],
            "stale": [item for item in ids if statuses[item] == "stale"],
            "blocked": [item for item in ids if statuses[item] == "blocked"],
            "physical_pending": [item for item in ids
                                 if statuses[item] == "physical_pending"],
        }
    failures = grouped["failed"]
    issues = []
    if failures:
        issues.append({
            "code": "ZERO_TOLERANCE_FAILED",
            "detail": ",".join(failures),
        })
    for check_id in topo:
        status = statuses[check_id]
        if status != "passed":
            issues.append({
                "code": f"RESULT_{status.upper()}",
                "detail": check_id,
            })
    report = {
        "passed": all(status == "passed" for status in statuses.values()),
        "candidate": lock["candidate"],
        "lock": _public_lock(lock) if "manifest_digest" in lock
                and "outputs" in lock else dict(lock),
        "registry_digest": registry_digest,
        "registry": registry_doc,
        "entries": by_id,
        "records": records,
        "document": doc,
        "result_path": str(result_path) if result_path is not None else None,
        "statuses": statuses,
        "selected": selected_ids,
        "reused": reused_ids,
        "failed": grouped["failed"],
        "missing": grouped["missing"],
        "stale": grouped["stale"],
        "blocked": grouped["blocked"],
        "physical_pending": grouped["physical_pending"],
        "zero_tolerance_failures": list(failures),
        "layers": layers,
        "issues": issues,
        "first_error": (f"{issues[0]['code']}: {issues[0]['detail']}"
                        if issues else None),
    }
    return report


def assert_results(report):
    require(isinstance(report, dict) and report.get("passed") is True,
            f"acceptance batch failed: {report.get('first_error') if isinstance(report, dict) else report}",
            "BATCH_NOT_PASSED")
    return report


def check_delivery(root=ROOT, manifest=None, registered=None, results_path=None):
    """Return a delivery report; raise on the first frozen invariant defect."""
    root = Path(root).resolve()
    if manifest is None:
        manifest = root / CURRENT_MANIFEST
    lock = lock_candidate(manifest, root)
    require(lock["stage"] == "C5",
            f"C5 candidate required, got {lock['stage']}", "STAGE_MISMATCH")
    candidate_root = Path(lock["candidate_root"])
    outputs = lock["outputs"]
    for relative in REQUIRED_DELIVERY_OUTPUTS:
        require(relative in outputs,
                f"C5 manifest missing required output: {relative}",
                "MISSING_OUTPUT")
    html_path = candidate_root / ENTRY_PATH
    require(html_path.is_file(), "entry file missing", "MISSING_ENTRY")
    html = html_path.read_bytes().decode("utf-8")
    references = _validate_entry_links(html, candidate_root)
    events_doc = load_json(candidate_root / EVENTS_PATH)
    paragraphs_doc = load_json(candidate_root / PARAGRAPHS_PATH)
    events_provenance, event_count, traceable = _validate_events(
        events_doc, paragraphs_doc, candidate_root
    )
    graph_doc = load_json(candidate_root / GRAPH_PATH)
    graph_nodes, graph_edges = _validate_graph(graph_doc, events_provenance)
    view_versions = _validate_views(candidate_root, events_provenance)
    index_manifest = _validate_index(candidate_root, events_doc, graph_doc)

    result_doc_arg = registered if registered is not None else results_path
    result_path, inline = _registered_result_path(
        root, lock["candidate"], result_doc_arg
    )
    if inline is not None:
        results_document = inline
    else:
        require(result_path.is_file(),
                f"missing registered results: {result_path}",
                "MISSING_RESULTS")
        results_document = load_json(result_path)
    results_document = _normalize_registered(results_document)
    require(results_document.get("candidate") == lock["candidate"],
            "registered results candidate mismatch", "CANDIDATE_MISMATCH")
    if "lock_digest" in results_document:
        require(results_document["lock_digest"] == lock["lock_digest"],
                "registered results lock mismatch", "LOCK_MISMATCH")
    if "version" in results_document:
        require(results_document["version"] == lock["version"],
                "registered results version mismatch", "VERSION_MISMATCH")
    require(results_document["checks"],
            "registered results contain no checks", "MISSING_RESULTS")
    require(isinstance(results_document.get("layers"), dict)
            and set(results_document["layers"]) == set(LAYERS),
            "registered results missing five-layer summary",
            "MISSING_LAYERS")
    for check_id, record in results_document["checks"].items():
        require(isinstance(record, dict)
                and record.get("status") in STATUSES,
                f"invalid registered result record: {check_id}",
                "INVALID_RESULTS")
        if "candidate" in record:
            require(record["candidate"] == lock["candidate"],
                    f"registered result candidate mismatch: {check_id}",
                    "CANDIDATE_MISMATCH")

    return {
        "passed": True,
        "candidate": lock["candidate"],
        "stage": lock["stage"],
        "version": lock["version"],
        "lock_digest": lock["lock_digest"],
        "candidate_root": str(candidate_root),
        "outputs_verified": len(outputs),
        "entry": ENTRY_PATH,
        "entry_references": len(references),
        "events": event_count,
        "traceable_events": traceable,
        "graph_nodes": graph_nodes,
        "graph_edges": graph_edges,
        "index_version": index_manifest["index_version"],
        "index_events_version": index_manifest["provenance"].get("events_version"),
        "view_versions": view_versions,
        "results_path": str(result_path) if result_path is not None else None,
        "results_checks": len(results_document["checks"]),
        "layers": sorted(results_document["layers"]),
        "issues": [],
        "first_error": None,
    }


def delivery(root=ROOT, manifest=None, registered=None, results_path=None):
    """Validate same-batch C5 delivery; raise AssertionError on any defect."""
    return check_delivery(root, manifest, registered, results_path)


__all__ = [
    "CURRENT_MANIFEST",
    "DeliveryValidationError",
    "SELECTABLE",
    "STATUSES",
    "assert_results",
    "check_delivery",
    "delivery",
    "digest_value",
    "entry_digest",
    "load_json",
    "lock_candidate",
    "results",
    "sha256_file",
]
