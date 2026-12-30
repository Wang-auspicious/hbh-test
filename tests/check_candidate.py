"""Task 1.9.10 / AC-04: validate the C5 candidate and injected fault recovery."""

from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
BUILDER_PATH = ROOT / "scripts/build_candidate.py"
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
VIEW_SOURCES = {
    "journey": "data/life_journey.json",
    "overview": "data/overview.json",
    "labels": "data/custom_labels.json",
    "atlas": "data/atlas.json",
    "river": "data/river.json",
    "brush": "data/brush.json",
}
VIEW_SYMBOLS = {
    "journey": "LIFE_JOURNEY",
    "overview": "HBH_OVERVIEW",
    "labels": "HBH_CUSTOM_LABELS",
    "atlas": "HBH_ATLAS",
    "river": "HBH_RIVER",
    "brush": "HBH_BRUSH",
}
VIEW_SCRIPTS = {
    "journey": "web/data/life_journey.js",
    "overview": "web/data/hbh_overview_data.js",
    "labels": "web/data/hbh_custom_labels.js",
    "atlas": "web/data/hbh_atlas_data.js",
    "river": "web/data/hbh_river_data.js",
    "brush": "web/data/hbh_brush_data.js",
}
VIEWS_BUNDLE = "web/data/views.json"
SAFE_RELATIVE = re.compile(r"^[^/\\:][^\\:]*$")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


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
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(path):
    path = Path(path)
    require(path.is_file(), f"missing file: {path}")
    raw = path.read_bytes()
    require(not raw.startswith(b"\xef\xbb\xbf"),
            f"BOM not allowed: {path}")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AssertionError(f"invalid UTF-8 in {path}: {exc}") from exc
    require("\ufffd" not in text and "??" not in text,
            f"invalid replacement or question marks: {path}")
    try:
        return json.loads(text, object_pairs_hook=_unique_pairs)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"invalid JSON in {path}: {exc}") from exc


def read_text_file(path):
    path = Path(path)
    require(path.is_file(), f"missing file: {path}")
    raw = path.read_bytes()
    require(not raw.startswith(b"\xef\xbb\xbf"),
            f"BOM not allowed: {path}")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AssertionError(f"invalid UTF-8 in {path}: {exc}") from exc
    require("\ufffd" not in text and "??" not in text,
            f"invalid replacement or question marks: {path}")
    return text


def safe_relative(relative):
    require(isinstance(relative, str) and relative,
            f"invalid relative path: {relative!r}")
    pure = Path(relative)
    require(not pure.is_absolute()
            and ".." not in pure.parts
            and all(part not in ("", ".") for part in pure.parts)
            and SAFE_RELATIVE.match(relative) is not None,
            f"unsafe relative path: {relative!r}")
    return pure


def validate_entry(candidate_root):
    html = read_text_file(Path(candidate_root) / ENTRY_PATH)
    require(html.lstrip().startswith("<!DOCTYPE html>"),
            "entry must declare HTML5 doctype")
    screens = re.findall(
        r'<section\b[^>]*\bid\s*=\s*["\']([^"\']+)["\']',
        html,
        re.I,
    )
    require(screens == list(SCREENS),
            f"entry must contain five ordered screens, got {screens}")
    root = Path(candidate_root).resolve()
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
        require(not lower.startswith(("http://", "https://", "//", "file:",
                                       "javascript:", "ftp://")),
                f"external reference forbidden: {value}")
        cleaned = value.split("#", 1)[0].split("?", 1)[0]
        require(cleaned and not cleaned.startswith("/"),
                f"invalid local reference: {value}")
        target = (web_root / cleaned).resolve()
        require(target.is_relative_to(root),
                f"reference escapes candidate root: {value}")
        require(target.is_file(), f"missing local reference: {value}")
        references.append(cleaned)
    require(any(ref.endswith(".js") for ref in references),
            "entry must load a local script")
    return references


def validate_display(candidate_root, version):
    root = Path(candidate_root)
    payloads = {}
    for key, relative in VIEW_SOURCES.items():
        payloads[key] = read_json(root / relative)
    overview_meta = payloads["overview"].get("meta")
    labels_meta = payloads["labels"].get("meta")
    brush_meta = payloads["brush"].get("meta")
    require(isinstance(overview_meta, dict)
            and overview_meta.get("version") == version,
            "overview version mismatch")
    require(isinstance(labels_meta, dict)
            and labels_meta.get("version") == version,
            "labels version mismatch")
    require(labels_meta.get("statsEditable") is False,
            "labels cannot edit statistics")
    require(isinstance(brush_meta, dict)
            and brush_meta.get("version") == version,
            "brush version mismatch")
    bundle = read_json(root / VIEWS_BUNDLE)
    require(isinstance(bundle, dict)
            and set(bundle) == {"version", "views"},
            "views bundle keys changed")
    require(bundle.get("version") == version,
            "views bundle version mismatch")
    views = bundle.get("views")
    require(isinstance(views, dict) and set(views) == set(VIEW_SOURCES),
            "views bundle must contain six views")
    for key in VIEW_SOURCES:
        require(views[key] == payloads[key],
                f"views bundle payload mismatch: {key}")
        text = read_text_file(root / VIEW_SCRIPTS[key]).replace("\r\n", "\n")
        expected = (
            f"globalThis.{VIEW_SYMBOLS[key]} = "
            f"{canonical_json(payloads[key])};\n"
        )
        require(text == expected,
                f"view script mismatch: {VIEW_SCRIPTS[key]}")
    return payloads


def validate_index(candidate_root, manifest):
    root = Path(candidate_root)
    index_manifest = read_json(root / INDEX_MANIFEST_PATH)
    require(isinstance(index_manifest, dict),
            "index manifest must be an object")
    require(index_manifest.get("schema") == 1,
            "index schema must be 1")
    require(index_manifest.get("issues") == [],
            "index manifest has issues")
    for field in ("inputs", "outputs", "provenance", "counts",
                  "index_version", "snapshot_version"):
        require(field in index_manifest,
                f"index manifest missing {field}")
    unsigned = dict(index_manifest)
    snapshot = unsigned.pop("snapshot_version")
    require(digest_value(unsigned) == snapshot,
            "index manifest snapshot checksum mismatch")
    outputs = index_manifest.get("outputs")
    require(isinstance(outputs, dict)
            and INDEX_PAYLOAD_PATH in outputs,
            "index manifest missing retrieval payload")
    payload_path = root / INDEX_PAYLOAD_PATH
    require(payload_path.is_file(), "missing retrieval index payload")
    require(sha256_file(payload_path) == outputs[INDEX_PAYLOAD_PATH],
            "retrieval payload digest mismatch")
    payload = read_json(payload_path)
    require(isinstance(payload, dict),
            "retrieval payload must be an object")
    require(payload.get("issues") == [],
            "retrieval payload has issues")
    require(payload.get("provenance") == index_manifest.get("provenance"),
            "index payload provenance mismatch")
    require(payload.get("counts") == index_manifest.get("counts"),
            "index payload counts mismatch")
    provenance = index_manifest.get("provenance")
    require(isinstance(provenance, dict), "index provenance missing")
    require(provenance.get("index_version")
            == index_manifest.get("index_version"),
            "index version mismatch")
    index_declared = manifest.get("index")
    require(isinstance(index_declared, dict),
            "candidate manifest index declaration missing")
    require(index_declared.get("manifest") == INDEX_MANIFEST_PATH,
            "candidate index manifest path mismatch")
    require(index_declared.get("payload") == INDEX_PAYLOAD_PATH,
            "candidate index payload path mismatch")
    require(index_declared.get("index_version")
            == index_manifest.get("index_version"),
            "candidate index version mismatch")
    require(index_declared.get("snapshot_version") == snapshot,
            "candidate index snapshot mismatch")

    events_doc = read_json(root / EVENTS_PATH)
    graph_doc = read_json(root / GRAPH_PATH)
    events_provenance = events_doc.get("provenance")
    require(isinstance(events_provenance, dict),
            "events provenance missing")
    for field in PROVENANCE_FIELDS:
        value = events_provenance.get(field)
        require(isinstance(value, str) and value,
                f"events provenance missing {field}")
        require(provenance.get(field) == value,
                f"index provenance differs from events: {field}")
    require(provenance.get("events_version") == digest_value(events_doc),
            "index events_version mismatch")
    require(provenance.get("graph_version") == digest_value(graph_doc),
            "index graph_version mismatch")
    graph_provenance = graph_doc.get("provenance")
    require(isinstance(graph_provenance, dict),
            "graph provenance missing")
    for field in PROVENANCE_FIELDS:
        require(graph_provenance.get(field) == events_provenance.get(field),
                f"graph provenance version mix: {field}")

    inputs = index_manifest.get("inputs")
    require(isinstance(inputs, dict) and inputs,
            "index manifest inputs missing")
    for relative, expected in inputs.items():
        safe_relative(relative)
        target = root / relative
        require(target.is_file(), f"missing index input: {relative}")
        require(sha256_file(target) == expected,
                f"index input digest mismatch: {relative}")
    return index_manifest, events_doc, events_provenance


def check_candidate(root=ROOT, manifest_path=None):
    """Independently validate one C5 candidate manifest and its same-batch data."""
    root = Path(root).resolve()
    current = (root / CURRENT_PATH if manifest_path is None
               else Path(manifest_path))
    if not current.is_absolute():
        current = root / current
    require(current.is_file(), f"missing candidate manifest: {current}")
    raw = current.read_bytes()
    require(not raw.startswith(b"\xef\xbb\xbf"),
            "candidate manifest contains BOM")
    manifest = read_json(current)
    require(isinstance(manifest, dict),
            "candidate manifest must be an object")
    checksum = manifest.get("manifest_sha256")
    require(isinstance(checksum, str)
            and re.fullmatch(r"[0-9a-f]{64}", checksum) is not None,
            "candidate manifest checksum missing or invalid")
    unsigned = dict(manifest)
    unsigned.pop("manifest_sha256", None)
    require(digest_value(unsigned) == checksum,
            "candidate manifest checksum mismatch")
    candidate = manifest.get("candidate")
    require(isinstance(candidate, str)
            and re.fullmatch(r"[0-9a-f]{32}", candidate) is not None,
            "invalid candidate id")
    require(manifest.get("stage") == "C5",
            "candidate stage must be C5")
    version = manifest.get("version")
    require(isinstance(version, str) and version,
            "candidate version missing")
    require(manifest.get("issues") == [],
            "candidate manifest has issues")
    require(manifest.get("entry") == ENTRY_PATH,
            "candidate entry declaration mismatch")
    outputs = manifest.get("outputs")
    require(isinstance(outputs, dict) and outputs,
            "candidate outputs missing")
    for required in (ENTRY_PATH, INDEX_MANIFEST_PATH, INDEX_PAYLOAD_PATH,
                     EVENTS_PATH, GRAPH_PATH, VIEWS_BUNDLE,
                     *VIEW_SOURCES.values(), *VIEW_SCRIPTS.values()):
        require(required in outputs,
                f"candidate missing required output: {required}")

    archive = root / CANDIDATES_PATH / candidate
    require(archive.is_dir(), f"missing candidate archive: {candidate}")
    archive_manifest_path = archive / "manifest.json"
    require(archive_manifest_path.is_file(),
            "missing archived candidate manifest")
    require(archive_manifest_path.read_bytes() == raw,
            "archive manifest mismatch")
    actual = set()
    for path in archive.rglob("*"):
        if path.is_file():
            actual.add(path.relative_to(archive).as_posix())
    expected_files = set(outputs) | {"manifest.json"}
    require(actual == expected_files,
            f"candidate archive file set mismatch: "
            f"missing={sorted(expected_files - actual)} "
            f"extra={sorted(actual - expected_files)}")
    for relative, expected in outputs.items():
        safe_relative(relative)
        require(isinstance(expected, str)
                and re.fullmatch(r"[0-9a-f]{64}", expected) is not None,
                f"invalid candidate digest: {relative}")
        target = (archive / relative).resolve()
        require(target.is_relative_to(archive.resolve()),
                f"candidate output escapes archive: {relative}")
        require(target.is_file(),
                f"missing candidate output: {relative}")
        require(sha256_file(target) == expected,
                f"candidate output digest mismatch: {relative}")

    references = validate_entry(archive)
    payloads = validate_display(archive, version)
    index_manifest, events_doc, events_provenance = validate_index(
        archive, manifest
    )
    provenance = manifest.get("provenance")
    require(isinstance(provenance, dict),
            "candidate provenance missing")
    for field in PROVENANCE_FIELDS:
        require(provenance.get(field) == events_provenance.get(field),
                f"candidate provenance mismatch: {field}")
    for field in BATCH_FIELDS:
        if field in provenance:
            require(provenance[field] == events_provenance.get(field),
                    f"candidate batch provenance mismatch: {field}")

    data_root = archive / "data"
    for path in sorted(data_root.glob("*.json")):
        document = read_json(path)
        if not isinstance(document, dict):
            continue
        table_provenance = document.get("provenance")
        if not isinstance(table_provenance, dict):
            continue
        for field in PROVENANCE_FIELDS:
            if field in table_provenance:
                require(table_provenance[field]
                        == events_provenance.get(field),
                        f"mixed batch provenance: {path.name}/{field}")
    views = manifest.get("views")
    require(isinstance(views, dict), "candidate views declaration missing")
    require(views.get("version") == version,
            "candidate views version mismatch")
    require(views.get("sources") == VIEW_SOURCES,
            "candidate view sources mismatch")
    require(views.get("scripts")
            == {key: VIEW_SCRIPTS[key] for key in VIEW_SCRIPTS},
            "candidate view scripts mismatch")
    return {
        "passed": True,
        "candidate": candidate,
        "stage": manifest["stage"],
        "version": version,
        "manifest_sha256": checksum,
        "files": len(outputs),
        "entry_references": len(references),
        "views": len(payloads),
        "index_version": index_manifest["index_version"],
        "events": len(events_doc.get("outputs", {}).get("events", [])),
        "provenance": dict(provenance),
    }


def load_builder():
    spec = importlib.util.spec_from_file_location("hbh_candidate_builder",
                                                  BUILDER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_clean(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, str):
        content = content.encode("utf-8")
    path.write_bytes(content)


def write_project(root, version="v1", marker="A"):
    root = Path(root)
    document_id = sha256(f"doc:{version}:{marker}".encode("utf-8")).hexdigest()
    layout_id = sha256(f"layout:{version}:{marker}".encode("utf-8")).hexdigest()
    provenance = {
        "document_id": document_id,
        "layout_id": layout_id,
        "source": "raw_data/source.doc",
        "converter": "utf-8",
        "offsets": "codepoints",
    }
    script_tags = []
    for key in VIEW_SCRIPTS:
        relative = VIEW_SCRIPTS[key]
        if relative.startswith("web/"):
            relative = relative[4:]
        script_tags.append(f'<script src="{relative}"></script>')
    scripts = "".join(script_tags)
    html = (
        "<!DOCTYPE html>\n<html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<link rel=\"stylesheet\" href=\"paper.css\"></head><body>"
        "<section id=\"prologue\" class=\"screen active\"></section>"
        "<section id=\"map\" class=\"screen\"></section>"
        "<section id=\"atlas\" class=\"screen\"></section>"
        "<section id=\"river\" class=\"screen\"></section>"
        "<section id=\"brush\" class=\"screen\"></section>"
        f"{scripts}</body></html>\n"
    )
    write_clean(root / ENTRY_PATH, html)
    write_clean(root / "web/paper.css", ":root{--paper:#E9DFC9}\n")
    views = {
        "journey": {"meta": {"version": version, "marker": marker}},
        "overview": {"meta": {"version": version, "metrics": {}}},
        "labels": {
            "meta": {"version": version, "statsEditable": False},
            "labels": {},
        },
        "atlas": {"meta": {"version": version}, "outputs": {}},
        "river": {"meta": {"version": version}, "years": []},
        "brush": {"meta": {"version": version}, "quotes": []},
    }
    for key, relative in VIEW_SOURCES.items():
        write_clean(root / relative, canonical_json(views[key]) + "\n")
    write_clean(root / VIEWS_BUNDLE,
                canonical_json({"version": version, "views": views}) + "\n")
    for key, relative in VIEW_SCRIPTS.items():
        symbol = VIEW_SYMBOLS[key]
        write_clean(
            root / relative,
            f"globalThis.{symbol} = {canonical_json(views[key])};\n",
        )
    events_doc = {
        "outputs": {"events": []},
        "counts": {"events": 0},
        "provenance": dict(provenance),
    }
    graph_doc = {
        "outputs": {"nodes": [], "edges": []},
        "counts": {"nodes": 0, "edges": 0},
        "provenance": dict(provenance),
    }
    write_clean(root / EVENTS_PATH, canonical_json(events_doc))
    write_clean(root / GRAPH_PATH, canonical_json(graph_doc))
    write_clean(root / "config/circles.json", canonical_json({"circles": []}))
    index_version = sha256(
        f"index:{version}:{marker}".encode("utf-8")
    ).hexdigest()
    payload_provenance = dict(provenance)
    payload_provenance.update({
        "index_version": index_version,
        "events_version": digest_value(events_doc),
        "graph_version": digest_value(graph_doc),
    })
    payload = {
        "outputs": {},
        "counts": {"chunks": 0},
        "provenance": payload_provenance,
        "issues": [],
    }
    payload_bytes = canonical_json(payload).encode("utf-8")
    write_clean(root / INDEX_PAYLOAD_PATH, payload_bytes)
    inputs = {
        EVENTS_PATH: sha256_file(root / EVENTS_PATH),
        GRAPH_PATH: sha256_file(root / GRAPH_PATH),
        "config/circles.json": sha256_file(root / "config/circles.json"),
    }
    index_manifest = {
        "schema": 1,
        "inputs": inputs,
        "outputs": {INDEX_PAYLOAD_PATH: sha256(payload_bytes).hexdigest()},
        "provenance": payload_provenance,
        "counts": payload["counts"],
        "index_version": index_version,
        "issues": [],
    }
    index_manifest["snapshot_version"] = digest_value(index_manifest)
    write_clean(root / INDEX_MANIFEST_PATH, canonical_json(index_manifest))


def rewrite_candidate(root, relative, content):
    root = Path(root)
    current = root / CURRENT_PATH
    manifest = read_json(current)
    archive = root / CANDIDATES_PATH / manifest["candidate"]
    if isinstance(content, str):
        content = content.encode("utf-8")
    target = archive / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    manifest["outputs"][relative] = sha256(content).hexdigest()
    unsigned = dict(manifest)
    unsigned.pop("manifest_sha256", None)
    manifest["manifest_sha256"] = digest_value(unsigned)
    payload = canonical_json(manifest).encode("utf-8")
    (archive / "manifest.json").write_bytes(payload)
    current.write_bytes(payload)
    return archive


def archive_hashes(root, candidate):
    archive = Path(root) / CANDIDATES_PATH / candidate
    return {
        path.relative_to(archive).as_posix(): sha256_file(path)
        for path in sorted(archive.rglob("*"))
        if path.is_file()
    }


class RealCandidateChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = check_candidate(ROOT)

    def test_real_c5_candidate_is_complete_and_same_batch(self):
        self.assertTrue(self.summary["passed"])
        self.assertEqual(self.summary["stage"], "C5")
        self.assertEqual(len(self.summary["candidate"]), 32)
        self.assertEqual(self.summary["views"], 6)
        self.assertGreaterEqual(self.summary["files"], 50)
        self.assertGreaterEqual(self.summary["entry_references"], 7)
        self.assertTrue(self.summary["index_version"])
        print(
            "[AC-04 candidate] candidate=%s version=%s files=%d views=%d "
            "entry_refs=%d index=%s" % (
                self.summary["candidate"],
                self.summary["version"],
                self.summary["files"],
                self.summary["views"],
                self.summary["entry_references"],
                self.summary["index_version"],
            ),
            flush=True,
        )

    def test_mutated_manifest_checksum_is_rejected(self):
        manifest_path = ROOT / CURRENT_PATH
        manifest = read_json(manifest_path)
        mutated = dict(manifest)
        mutated["manifest_sha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as directory:
            probe = Path(directory) / "manifest.json"
            probe.write_bytes(canonical_json(mutated).encode("utf-8"))
            with self.assertRaisesRegex(AssertionError,
                                        "manifest checksum mismatch"):
                check_candidate(ROOT, probe)


class InjectedFaultChecks(unittest.TestCase):
    def test_tampered_missing_wrong_version_and_mixed_batch_are_rejected(self):
        builder = load_builder()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_project(root, version="v1", marker="A")
            result = builder.build_candidate(root)
            candidate = result["candidate"]
            archive = root / CANDIDATES_PATH / candidate
            baseline = archive_hashes(root, candidate)
            self.assertTrue(check_candidate(root)["passed"])

            overview_path = archive / VIEW_SOURCES["overview"]
            original_overview = overview_path.read_bytes()
            overview_path.write_bytes(original_overview + b" ")
            with self.assertRaisesRegex(AssertionError,
                                        "candidate output digest mismatch"):
                check_candidate(root)
            overview_path.write_bytes(original_overview)
            self.assertTrue(check_candidate(root)["passed"])

            overview_path.unlink()
            with self.assertRaisesRegex(AssertionError,
                                        "candidate archive file set mismatch"):
                check_candidate(root)
            overview_path.write_bytes(original_overview)
            self.assertTrue(check_candidate(root)["passed"])

            wrong = read_json(overview_path)
            wrong["meta"]["version"] = "wrong-version"
            rewrite_candidate(root, VIEW_SOURCES["overview"],
                              canonical_json(wrong) + "\n")
            with self.assertRaisesRegex(AssertionError,
                                        "overview version mismatch"):
                check_candidate(root)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_project(root, version="v2", marker="B")
            result = builder.build_candidate(root)
            candidate = result["candidate"]
            archive = root / CANDIDATES_PATH / candidate
            manifest_path = archive / "manifest.json"
            manifest = read_json(manifest_path)
            manifest["outputs"][VIEW_SOURCES["overview"]] = "0" * 64
            unsigned = dict(manifest)
            unsigned.pop("manifest_sha256", None)
            manifest["manifest_sha256"] = digest_value(unsigned)
            payload = canonical_json(manifest).encode("utf-8")
            manifest_path.write_bytes(payload)
            (root / CURRENT_PATH).write_bytes(payload)
            with self.assertRaisesRegex(AssertionError,
                                        "candidate output digest mismatch"):
                check_candidate(root)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_project(root, version="v3", marker="C")
            builder.build_candidate(root)
            events_path = root / CURRENT_PATH
            manifest = read_json(events_path)
            archive = root / CANDIDATES_PATH / manifest["candidate"]
            events = read_json(archive / EVENTS_PATH)
            events["provenance"]["document_id"] = "f" * 64
            rewrite_candidate(root, EVENTS_PATH, canonical_json(events))
            with self.assertRaisesRegex(AssertionError,
                                        "index provenance differs from events"):
                check_candidate(root)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_project(root, version="v4", marker="D")
            builder.build_candidate(root)
            manifest = read_json(root / CURRENT_PATH)
            archive = root / CANDIDATES_PATH / manifest["candidate"]
            extra = archive / "data/dead_duplicate.json"
            extra.write_bytes(b"{}\n")
            with self.assertRaisesRegex(AssertionError,
                                        "candidate archive file set mismatch"):
                check_candidate(root)
        self.assertNotEqual(baseline, {})

    def test_interrupted_build_and_rollback_restore_full_digest(self):
        builder = load_builder()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_project(root, version="v1", marker="A")
            first = builder.build_candidate(root)
            candidate_a = first["candidate"]
            baseline_a = archive_hashes(root, candidate_a)
            current_a = (root / CURRENT_PATH).read_bytes()
            self.assertTrue(check_candidate(root)["passed"])

            write_project(root, version="v2", marker="B")
            child_code = (
                "import importlib.util, os\n"
                "from pathlib import Path\n"
                "spec = importlib.util.spec_from_file_location("
                "'builder_probe', %r)\n"
                "module = importlib.util.module_from_spec(spec)\n"
                "spec.loader.exec_module(module)\n"
                "def interrupted(source, target):\n"
                "    target = Path(target)\n"
                "    target.parent.mkdir(parents=True, exist_ok=True)\n"
                "    target.write_bytes(b'partial')\n"
                "    os._exit(73)\n"
                "module._copy_file = interrupted\n"
                "module.build_candidate(%r)\n"
            ) % (str(BUILDER_PATH), str(root))
            crashed = subprocess.run(
                [sys.executable, "-B", "-c", child_code],
                cwd=str(ROOT),
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(crashed.returncode, 73,
                             crashed.stderr.decode("utf-8", "replace"))
            self.assertEqual((root / CURRENT_PATH).read_bytes(), current_a)
            self.assertEqual(archive_hashes(root, candidate_a), baseline_a)
            self.assertTrue(check_candidate(root)["passed"])

            second = builder.build_candidate(root)
            candidate_b = second["candidate"]
            self.assertNotEqual(candidate_a, candidate_b)
            self.assertTrue(check_candidate(root)["passed"])

            (root / CURRENT_PATH).write_bytes(b"{broken current manifest\n")
            with self.assertRaisesRegex(AssertionError,
                                        "invalid JSON"):
                check_candidate(root)
            restored = builder.restore_candidate(root, candidate_a)
            self.assertEqual(restored["candidate"], candidate_a)
            self.assertEqual((root / CURRENT_PATH).read_bytes(), current_a)
            self.assertEqual(archive_hashes(root, candidate_a), baseline_a)
            self.assertTrue(check_candidate(root)["passed"])
            self.assertNotEqual(archive_hashes(root, candidate_b), {})
            print(
                "[AC-04 rollback] interrupted exit=73 candidate_a=%s "
                "candidate_b=%s files=%d restored_a=%s" % (
                    candidate_a,
                    candidate_b,
                    len(baseline_a),
                    restored["digest"],
                ),
                flush=True,
            )


class SourceFilesChecks(unittest.TestCase):
    def test_target_sources_are_clean_and_manifest_has_no_bom(self):
        for relative in ("scripts/build_candidate.py",
                         "tests/check_candidate.py"):
            raw = (ROOT / relative).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"),
                             f"BOM: {relative}")
            text = raw.decode("utf-8")
            self.assertIn("sys.dont_write_bytecode = True", text)
            self.assertNotIn("# " + "noqa", text, relative)
            self.assertNotIn("type: " + "ignore", text, relative)
        manifest_raw = (ROOT / CURRENT_PATH).read_bytes()
        self.assertFalse(manifest_raw.startswith(b"\xef\xbb\xbf"))
        manifest_text = manifest_raw.decode("utf-8")
        self.assertNotIn("??", manifest_text)
        self.assertNotIn("\ufffd", manifest_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
