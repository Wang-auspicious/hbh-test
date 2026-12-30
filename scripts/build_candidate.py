"""Task 1.9.10: seal the confirmed C5 integration candidate and its full digest."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from uuid import uuid4

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
STAGE = "C5"
TASK = "1.9.10"
STORE_PATH = "checkpoints/C5"
CURRENT_PATH = "checkpoints/C5/current/manifest.json"
CANDIDATES_PATH = "checkpoints/C5/candidates"
ENTRY_PATH = "web/index.html"
INDEX_MANIFEST_PATH = "indexes/manifest.json"
INDEX_PAYLOAD_PATH = "indexes/retrieval.json"
EVENTS_PATH = "data/hbh_events_raw.json"
GRAPH_PATH = "data/hbh_knowledge_graph.json"
PROVENANCE_FIELDS = ("document_id", "layout_id", "source")
BATCH_FIELDS = ("document_id", "layout_id", "source", "converter", "offsets")
SCREENS = ("prologue", "map", "atlas", "river", "brush")
SNAPSHOT_DIRS = (
    "data",
    "web",
    "indexes",
    "config",
    "raw_data",
    "retrieval",
    "assets",
)
VIEW_SOURCES = {
    "journey": "data/life_journey.json",
    "overview": "data/overview.json",
    "labels": "data/custom_labels.json",
    "atlas": "data/atlas.json",
    "river": "data/river.json",
    "brush": "data/brush.json",
}
VIEW_SYMBOLS = {
    "journey": ("LIFE_JOURNEY", "web/data/life_journey.js"),
    "overview": ("HBH_OVERVIEW", "web/data/hbh_overview_data.js"),
    "labels": ("HBH_CUSTOM_LABELS", "web/data/hbh_custom_labels.js"),
    "atlas": ("HBH_ATLAS", "web/data/hbh_atlas_data.js"),
    "river": ("HBH_RIVER", "web/data/hbh_river_data.js"),
    "brush": ("HBH_BRUSH", "web/data/hbh_brush_data.js"),
}
VIEWS_BUNDLE = "web/data/views.json"
SAFE_RELATIVE = re.compile(r"^[^/\\:][^\\:]*$")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical_json(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    )


def digest_value(value):
    return sha256(canonical_json(value).encode("utf-8")).hexdigest()


def sha256_file(path):
    digest = sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json(path):
    path = Path(path)
    _require(path.is_file(), f"missing file: {path}")
    raw = path.read_bytes()
    _require(not raw.startswith(b"\xef\xbb\xbf"),
             f"BOM not allowed: {path}")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"invalid UTF-8 in {path}: {exc}") from exc
    _require("\ufffd" not in text and "??" not in text,
             f"invalid replacement or question marks: {path}")
    try:
        return json.loads(text, object_pairs_hook=_unique_pairs)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON in {path}: {exc}") from exc


def safe_relative(relative):
    _require(isinstance(relative, str) and relative,
             f"invalid relative path: {relative!r}")
    pure = Path(relative)
    _require(not pure.is_absolute()
             and ".." not in pure.parts
             and all(part not in ("", ".") for part in pure.parts)
             and SAFE_RELATIVE.match(relative) is not None,
             f"unsafe relative path: {relative!r}")
    return pure


def _validate_entry(root):
    entry = Path(root) / ENTRY_PATH
    _require(entry.is_file(), f"missing entry: {ENTRY_PATH}")
    raw = entry.read_bytes()
    _require(not raw.startswith(b"\xef\xbb\xbf"),
             "entry must not contain a BOM")
    try:
        html = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"invalid UTF-8 entry: {exc}") from exc
    _require("\ufffd" not in html and "??" not in html,
             "entry contains invalid text markers")
    _require(html.lstrip().startswith("<!DOCTYPE html>"),
             "entry must declare HTML5 doctype")
    screens = re.findall(
        r'<section\b[^>]*\bid\s*=\s*["\']([^"\']+)["\']',
        html,
        re.I,
    )
    _require(screens == list(SCREENS),
             "entry must contain five ordered screens")
    root = Path(root).resolve()
    web_root = (root / "web").resolve()
    references = []
    for match in re.finditer(r'\b(?:src|href)\s*=\s*["\']([^"\']+)["\']',
                             html, re.I):
        value = match.group(1).strip()
        if not value:
            continue
        lower = value.lower()
        if lower.startswith(("data:", "#")):
            continue
        _require(not lower.startswith(("http://", "https://", "//", "file:",
                                       "javascript:", "ftp://")),
                 f"external reference forbidden: {value}")
        cleaned = value.split("#", 1)[0].split("?", 1)[0]
        _require(cleaned and not cleaned.startswith("/"),
                 f"invalid local reference: {value}")
        target = (web_root / cleaned).resolve()
        _require(target.is_relative_to(root),
                 f"reference escapes project root: {value}")
        _require(target.is_file(), f"missing local reference: {value}")
        references.append(cleaned)
    _require(any(ref.endswith(".js") for ref in references),
             "entry must load a local script")
    return references


def _validate_display(root):
    root = Path(root)
    payloads = {}
    for key, relative in VIEW_SOURCES.items():
        payloads[key] = load_json(root / relative)
    overview_version = payloads["overview"].get("meta", {}).get("version")
    labels_meta = payloads["labels"].get("meta")
    brush_meta = payloads["brush"].get("meta")
    _require(isinstance(overview_version, str) and overview_version,
             "missing overview version")
    _require(isinstance(labels_meta, dict)
             and labels_meta.get("version") == overview_version,
             "labels version disagrees with overview")
    _require(labels_meta.get("statsEditable") is False,
             "labels cannot edit statistics")
    _require(isinstance(brush_meta, dict)
             and brush_meta.get("version") == overview_version,
             "brush version disagrees with overview")
    bundle = load_json(root / VIEWS_BUNDLE)
    _require(isinstance(bundle, dict)
             and set(bundle) == {"version", "views"},
             "views bundle keys changed")
    _require(bundle.get("version") == overview_version,
             "views bundle version mismatch")
    views = bundle.get("views")
    _require(isinstance(views, dict) and set(views) == set(VIEW_SOURCES),
             "views bundle must contain six views")
    for key in VIEW_SOURCES:
        _require(views[key] == payloads[key],
                 f"views bundle payload mismatch: {key}")
    for key, (symbol, relative) in VIEW_SYMBOLS.items():
        path = root / relative
        _require(path.is_file(), f"missing view script: {relative}")
        text = path.read_bytes().decode("utf-8")
        normalized = text.replace("\r\n", "\n")
        expected = f"globalThis.{symbol} = {canonical_json(payloads[key])};\n"
        _require(normalized == expected, f"view script drift: {relative}")
    return overview_version, payloads


def _validate_index(root):
    root = Path(root)
    manifest = load_json(root / INDEX_MANIFEST_PATH)
    _require(isinstance(manifest, dict), "index manifest must be an object")
    _require(manifest.get("schema") == 1, "index schema must be 1")
    _require(manifest.get("issues") == [], "index manifest has issues")
    for field in ("inputs", "outputs", "provenance", "counts",
                  "index_version", "snapshot_version"):
        _require(field in manifest, f"index manifest missing {field}")
    unsigned = dict(manifest)
    snapshot = unsigned.pop("snapshot_version")
    _require(digest_value(unsigned) == snapshot,
             "index manifest snapshot checksum mismatch")
    outputs = manifest.get("outputs")
    _require(isinstance(outputs, dict)
             and INDEX_PAYLOAD_PATH in outputs,
             "index manifest missing retrieval payload")
    payload_path = root / INDEX_PAYLOAD_PATH
    _require(payload_path.is_file(), "missing retrieval index payload")
    _require(sha256_file(payload_path) == outputs[INDEX_PAYLOAD_PATH],
             "retrieval payload digest mismatch")
    payload = load_json(payload_path)
    _require(isinstance(payload, dict), "retrieval payload must be an object")
    _require(payload.get("issues") == [], "retrieval payload has issues")
    _require(payload.get("provenance") == manifest.get("provenance"),
             "index payload provenance mismatch")
    _require(payload.get("counts") == manifest.get("counts"),
             "index payload counts mismatch")
    provenance = manifest.get("provenance")
    _require(isinstance(provenance, dict), "index provenance missing")
    _require(provenance.get("index_version") == manifest.get("index_version"),
             "index version mismatch")
    events_doc = load_json(root / EVENTS_PATH)
    graph_doc = load_json(root / GRAPH_PATH)
    events_provenance = events_doc.get("provenance")
    _require(isinstance(events_provenance, dict),
             "events provenance missing")
    for field in PROVENANCE_FIELDS:
        value = events_provenance.get(field)
        _require(isinstance(value, str) and value,
                 f"events provenance missing {field}")
        _require(provenance.get(field) == value,
                 f"index provenance differs from events: {field}")
    _require(provenance.get("events_version") == digest_value(events_doc),
             "index events_version mismatch")
    _require(provenance.get("graph_version") == digest_value(graph_doc),
             "index graph_version mismatch")
    inputs = manifest.get("inputs")
    _require(isinstance(inputs, dict) and inputs,
             "index manifest inputs missing")
    for relative, expected in inputs.items():
        safe_relative(relative)
        target = root / relative
        _require(target.is_file(), f"missing index input: {relative}")
        _require(sha256_file(target) == expected,
                 f"index input digest mismatch: {relative}")
    return {
        "index_version": manifest["index_version"],
        "snapshot_version": manifest["snapshot_version"],
        "events_version": provenance["events_version"],
        "graph_version": provenance["graph_version"],
        "provenance": events_provenance,
        "inputs": len(inputs),
        "counts": manifest["counts"],
    }


def validate_sources(root=ROOT):
    root = Path(root)
    for name in ("data", "web", "indexes"):
        _require((root / name).is_dir(), f"missing required directory: {name}")
    version, payloads = _validate_display(root)
    references = _validate_entry(root)
    index = _validate_index(root)
    events_provenance = index["provenance"]
    for key, payload in payloads.items():
        provenance = payload.get("provenance") if isinstance(payload, dict) else None
        if not isinstance(provenance, dict):
            continue
        for field in PROVENANCE_FIELDS:
            if field in provenance:
                _require(provenance[field] == events_provenance[field],
                         f"mixed batch provenance: {key}/{field}")
    graph_doc = load_json(root / GRAPH_PATH)
    graph_provenance = graph_doc.get("provenance")
    _require(isinstance(graph_provenance, dict),
             "graph provenance missing")
    for field in PROVENANCE_FIELDS:
        _require(graph_provenance.get(field) == events_provenance[field],
                 f"graph provenance differs from events: {field}")
    return {
        "version": version,
        "entry_references": len(references),
        "index": index,
        "provenance": events_provenance,
    }


def _snapshot_files(source_root):
    source_root = Path(source_root)
    for name in SNAPSHOT_DIRS:
        base = source_root / name
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(source_root).as_posix()
            parts = Path(relative).parts
            if "__pycache__" in parts or relative.endswith((".pyc", ".pyo")):
                continue
            safe_relative(relative)
            yield relative, path


def _copy_file(source, target):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(source), target)


def _build_manifest(candidate, version, outputs, validation):
    index = validation["index"]
    provenance = {
        field: validation["provenance"].get(field)
        for field in BATCH_FIELDS
    }
    provenance.update({
        "confirmed_version": version,
        "batch_version": version,
        "index_version": index["index_version"],
        "index_snapshot_version": index["snapshot_version"],
        "events_version": index["events_version"],
        "graph_version": index["graph_version"],
    })
    manifest = {
        "schema": 1,
        "candidate": candidate,
        "stage": STAGE,
        "task": TASK,
        "version": version,
        "entry": ENTRY_PATH,
        "index": {
            "manifest": INDEX_MANIFEST_PATH,
            "payload": INDEX_PAYLOAD_PATH,
            "index_version": index["index_version"],
            "snapshot_version": index["snapshot_version"],
        },
        "views": {
            "bundle": VIEWS_BUNDLE,
            "version": version,
            "sources": dict(VIEW_SOURCES),
            "scripts": {
                key: relative
                for key, (_, relative) in VIEW_SYMBOLS.items()
            },
        },
        "outputs": outputs,
        "counts": {
            "files": len(outputs),
            "entry": 1,
            "indexes": sum(1 for path in outputs
                           if path.startswith("indexes/")),
            "data": sum(1 for path in outputs if path.startswith("data/")),
            "web": sum(1 for path in outputs if path.startswith("web/")),
            "views": len(VIEW_SOURCES),
            "screens": len(SCREENS),
            "index_inputs": index["inputs"],
        },
        "issues": [],
        "provenance": provenance,
    }
    manifest["manifest_sha256"] = digest_value(manifest)
    return manifest


def _atomic_write(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.parent / f".{path.name}.{uuid4().hex}.tmp"
    try:
        with temp.open("xb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def build_candidate(root=ROOT):
    """Seal the confirmed entry, offline index and display data into one candidate."""
    root = Path(root)
    validation = validate_sources(root)
    version = validation["version"]
    store = root / STORE_PATH
    candidates = root / CANDIDATES_PATH
    store.mkdir(parents=True, exist_ok=True)
    candidates.mkdir(parents=True, exist_ok=True)
    candidate = uuid4().hex
    staging = Path(tempfile.mkdtemp(dir=store, prefix=".staging-"))
    try:
        outputs = {}
        for relative, source in _snapshot_files(root):
            target = staging / relative
            _copy_file(source, target)
            outputs[relative] = sha256_file(target)
        manifest = _build_manifest(candidate, version, outputs, validation)
        payload = canonical_json(manifest).encode("utf-8")
        (staging / "manifest.json").write_bytes(payload)
        final = candidates / candidate
        os.replace(staging, final)
        _atomic_write(root / CURRENT_PATH, payload)
        return {
            "candidate": candidate,
            "stage": STAGE,
            "version": version,
            "path": CURRENT_PATH,
            "manifest": (final / "manifest.json").relative_to(root).as_posix(),
            "outputs": len(outputs),
            "digest": manifest["manifest_sha256"],
            "counts": manifest["counts"],
            "issues": [],
        }
    except BaseException:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        raise


def _verify_archive(root, archive):
    root = Path(root)
    archive = Path(archive)
    manifest_path = archive / "manifest.json"
    _require(manifest_path.is_file(), "missing candidate manifest")
    raw = manifest_path.read_bytes()
    _require(not raw.startswith(b"\xef\xbb\xbf"),
             "candidate manifest contains BOM")
    manifest = load_json(manifest_path)
    _require(isinstance(manifest, dict), "candidate manifest must be an object")
    checksum = manifest.get("manifest_sha256")
    _require(isinstance(checksum, str), "candidate manifest checksum missing")
    unsigned = dict(manifest)
    unsigned.pop("manifest_sha256", None)
    _require(digest_value(unsigned) == checksum,
             "candidate manifest checksum mismatch")
    candidate = manifest.get("candidate")
    _require(isinstance(candidate, str)
             and re.fullmatch(r"[0-9a-f]{32}", candidate) is not None,
             "invalid candidate id")
    _require(archive.name == candidate,
             "candidate archive path mismatch")
    _require(manifest.get("stage") == STAGE,
             "candidate stage must be C5")
    version = manifest.get("version")
    _require(isinstance(version, str) and version,
             "candidate version missing")
    _require(manifest.get("issues") == [], "candidate manifest has issues")
    outputs = manifest.get("outputs")
    _require(isinstance(outputs, dict) and outputs,
             "candidate outputs missing")
    actual = set()
    for path in archive.rglob("*"):
        if path.is_file():
            actual.add(path.relative_to(archive).as_posix())
    expected_files = set(outputs) | {"manifest.json"}
    _require(actual == expected_files,
             "candidate archive file set mismatch")
    for relative, expected in outputs.items():
        safe_relative(relative)
        _require(isinstance(expected, str)
                 and re.fullmatch(r"[0-9a-f]{64}", expected) is not None,
                 f"invalid candidate digest: {relative}")
        target = (archive / relative).resolve()
        _require(target.is_relative_to(archive.resolve()),
                 f"candidate output escapes archive: {relative}")
        _require(target.is_file(), f"missing candidate output: {relative}")
        _require(sha256_file(target) == expected,
                 f"candidate output digest mismatch: {relative}")
    validation = validate_sources(archive)
    _require(validation["version"] == version,
             "candidate version differs from display batch")
    provenance = manifest.get("provenance")
    _require(isinstance(provenance, dict), "candidate provenance missing")
    for field in PROVENANCE_FIELDS:
        _require(provenance.get(field) == validation["provenance"].get(field),
                 f"candidate provenance mismatch: {field}")
    return manifest, raw


def restore_candidate(root=ROOT, candidate_id=None):
    """Verify an archived candidate and atomically point current at it."""
    root = Path(root)
    _require(isinstance(candidate_id, str)
             and re.fullmatch(r"[0-9a-f]{32}", candidate_id) is not None,
             "candidate id required")
    archive = root / CANDIDATES_PATH / candidate_id
    _require(archive.is_dir(), f"missing candidate archive: {candidate_id}")
    manifest, raw = _verify_archive(root, archive)
    _atomic_write(root / CURRENT_PATH, raw)
    return {
        "candidate": manifest["candidate"],
        "stage": manifest["stage"],
        "version": manifest["version"],
        "path": CURRENT_PATH,
        "digest": manifest["manifest_sha256"],
        "outputs": len(manifest["outputs"]),
    }


activate_candidate = restore_candidate


def main():
    print(json.dumps(build_candidate(ROOT), ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
