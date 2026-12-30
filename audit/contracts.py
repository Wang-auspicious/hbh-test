"""REQ-27 / AC-27: independently conserve presentation data and local assets.

The auditor reads the serialized batch from disk (or from caller supplied
read-only overrides), recomputes yearly/circle, per-person mention and
interaction loads, checks journey references, quotes, six external JS files,
the two source text files and every registered local image.  It never imports
the builders that produced the views.
"""

from collections import Counter, defaultdict
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]

CIRCLES = ("书画同道", "金石考古", "诗文师友", "出版传媒", "教育弟子", "政商护持")
CIRCLE_SET = set(CIRCLES)
ACTION_TYPES = {
    "作画赠予", "合作", "通信", "题跋鉴赏", "见面会谈", "师生",
    "同游", "引荐", "来访", "收藏交易", "其他",
}
BATCH_FIELDS = ("document_id", "layout_id", "source", "converter", "offsets")
YEARS = list(range(1865, 1956))

JSON_FILES = {
    "journey": "data/life_journey.json",
    "overview": "data/overview.json",
    "labels": "data/custom_labels.json",
    "atlas": "data/atlas.json",
    "river": "data/river.json",
    "brush": "data/brush.json",
    "events": "data/hbh_events_raw.json",
    "sources": "data/hbh_source_layer.json",
    "interactions": "data/hbh_interactions.json",
    "persons": "data/hbh_persons.json",
    "aliases": "data/alias_map.json",
    "locations": "data/hbh_locations.json",
    "residences": "data/hbh_residences.json",
    "creations": "data/hbh_creations.json",
    "topics": "data/hbh_topics.json",
    "graph": "data/hbh_knowledge_graph.json",
    "places": "data/places.json",
    "artworks": "data/artworks.json",
    "circles": "config/circles.json",
}
JS_FILES = {
    "journey": ("LIFE_JOURNEY", "web/data/life_journey.js"),
    "overview": ("HBH_OVERVIEW", "web/data/hbh_overview_data.js"),
    "labels": ("HBH_CUSTOM_LABELS", "web/data/hbh_custom_labels.js"),
    "atlas": ("HBH_ATLAS", "web/data/hbh_atlas_data.js"),
    "river": ("HBH_RIVER", "web/data/hbh_river_data.js"),
    "brush": ("HBH_BRUSH", "web/data/hbh_brush_data.js"),
}
TWO_TXT = (
    "data/huangbinhong_simplified.txt",
    "data/paras_with_pages.txt",
)
VIEWS_PATH = "web/data/views.json"
MANIFEST_PATH = "assets/manifest.json"
ENTRY_PATH = "web/index.html"
CSS_PATH = "web/paper.css"
ASSET_ZONES = ("maps", "landscapes", "portraits", "thumbnails", "artworks", "avatar")
ASSET_FIELDS = {
    "asset_id", "kind", "path", "object_id", "source", "rights",
    "width", "height", "status",
}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
EXPECTED_FORMATS = {
    ".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP",
    ".gif": "GIF", ".bmp": "BMP", ".tif": "TIFF", ".tiff": "TIFF",
}
UNVERIFIED_RIGHTS = {
    "", "unknown", "unverified", "none", "n/a", "待定", "未定", "未授权",
}
QUOTE_RE = re.compile(r"[“「]([^”」]{4,80})[”」]")
URL_RE = re.compile(r"(?:https?|ftp)://[^\s<>\"']+")
JS_IMAGE_RE = re.compile(
    r"""["'`]([^"'`\r\n]+\.(?:png|jpe?g|webp|gif|svg|bmp|tiff?))["'`]""",
    re.I,
)
CSS_URL_RE = re.compile(r"url\(\s*['\"]?([^)'\"\s]+)['\"]?\s*\)", re.I)
HTML_ATTR_RE = re.compile(
    r"\b(?:src|href|poster)\s*=\s*([\"'])([^\"']+)\1", re.I,
)


class ContractDefect(Exception):
    def __init__(self, code, path, detail=""):
        self.code = code
        self.path = path
        self.detail = detail
        message = code
        if path:
            message += f": {path}"
        if detail:
            message += f": {detail}"
        super().__init__(message)


class _Audit:
    def __init__(self):
        self.issues = []
        self.counts = {
            "batch": 0, "metrics": 0, "river": 0, "persons": 0,
            "journey": 0, "quotes": 0, "resources": 0, "dead_data": 0,
        }

    def issue(self, category, code, path="", detail=""):
        self.issues.append({
            "category": category, "code": code,
            "path": str(path), "detail": str(detail),
        })
        self.counts[category] = self.counts.get(category, 0) + 1

    def failed(self, exc, category):
        if isinstance(exc, ContractDefect):
            self.issue(category, exc.code, exc.path, exc.detail)
        elif isinstance(exc, AssertionError):
            self.issue(category, "CONTRACT_ASSERTION", "", str(exc))
        else:
            self.issue(category, type(exc).__name__, "", str(exc))


def _require(condition, code, path="", detail=""):
    if not condition:
        raise ContractDefect(code, path, detail)


def _canonical(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, allow_nan=False,
        separators=(",", ":"),
    )


def _read_bytes(root, relative, overrides):
    if overrides is not None and relative in overrides:
        value = overrides[relative]
        if value is None:
            raise ContractDefect("MISSING_FILE", relative)
        if isinstance(value, bytes):
            return value
        if isinstance(value, str):
            return value.encode("utf-8")
        raise ContractDefect("INVALID_OVERRIDE", relative, type(value).__name__)
    path = Path(root) / relative
    if not path.is_file():
        raise ContractDefect("MISSING_FILE", relative)
    return path.read_bytes()


def _decode_text(raw, relative):
    _require(not raw.startswith(b"\xef\xbb\xbf"), "BOM_NOT_ALLOWED", relative)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ContractDefect("INVALID_UTF8", relative, str(exc)) from exc
    _require("\ufffd" not in text, "REPLACEMENT_CHARACTER", relative)
    _require("??" not in URL_RE.sub("", text), "NON_URL_DOUBLE_QUESTION", relative)
    return text


def _read_text(root, relative, overrides):
    return _decode_text(_read_bytes(root, relative, overrides), relative)


def _parse_json_text(text, relative):
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            _require(key not in result, "DUPLICATE_JSON_KEY", relative, key)
            result[key] = value
        return result

    try:
        return json.loads(text, object_pairs_hook=unique_keys)
    except json.JSONDecodeError as exc:
        raise ContractDefect("INVALID_JSON", relative, str(exc)) from exc


@lru_cache(maxsize=64)
def _read_json_cached(path_text, mtime_ns, size):
    raw = Path(path_text).read_bytes()
    text = _decode_text(raw, path_text)
    return _parse_json_text(text, path_text)


def _read_json(root, relative, overrides):
    if overrides is not None and relative in overrides:
        value = overrides[relative]
        if value is None:
            raise ContractDefect("MISSING_FILE", relative)
        if isinstance(value, (dict, list)):
            return value
        if isinstance(value, bytes):
            return _parse_json_text(_decode_text(value, relative), relative)
        if isinstance(value, str):
            return _parse_json_text(
                _decode_text(value.encode("utf-8"), relative), relative
            )
        raise ContractDefect("INVALID_OVERRIDE", relative, type(value).__name__)
    path = Path(root) / relative
    if not path.is_file():
        raise ContractDefect("MISSING_FILE", relative)
    stat = path.stat()
    try:
        return _read_json_cached(
            str(path.resolve()), stat.st_mtime_ns, stat.st_size
        )
    except ContractDefect as exc:
        if exc.path == str(path.resolve()):
            exc.path = relative
        raise


@lru_cache(maxsize=512)
def _decode_image_cached(path_text, mtime_ns, size):
    from PIL import Image
    path = Path(path_text)
    with Image.open(path) as image:
        image.verify()
    with Image.open(path) as image:
        image.load()
        width, height = image.size
        image_format = image.format
    return width, height, image_format


def _sha256_file(path):
    digest = sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _rows(table, list_name, relative):
    _require(isinstance(table, dict), "INVALID_TABLE", relative)
    outputs = table.get("outputs")
    _require(isinstance(outputs, dict), "MISSING_OUTPUTS", relative)
    rows = outputs.get(list_name)
    _require(isinstance(rows, list), "MISSING_ROWS", relative, list_name)
    return rows


def _unique_rows(rows, key, relative):
    result = {}
    for row in rows:
        _require(isinstance(row, dict), "INVALID_ROW", relative)
        value = row.get(key)
        _require(isinstance(value, str) and value, "MISSING_KEY", relative, key)
        _require(value not in result, "DUPLICATE_KEY", relative, f"{key}={value}")
        result[value] = row
    return result


def _local_raw_slice(event, raw_start, raw_end):
    frags = event.get("fragments")
    if not isinstance(frags, list) or not frags:
        frags = [{
            "start": event.get("raw_start", 0),
            "end": event.get("raw_end", 0),
            "page": event.get("page"),
        }]
    offset = 0
    start = None
    end = None
    for frag in frags:
        length = frag["end"] - frag["start"]
        if start is None and frag["start"] <= raw_start < frag["end"]:
            start = offset + raw_start - frag["start"]
        if end is None and frag["start"] < raw_end <= frag["end"]:
            end = offset + raw_end - frag["start"]
        offset += length
    if start is None or end is None or start >= end:
        return None
    return start, end


def _normalize_counts(value):
    _require(isinstance(value, dict), "INVALID_COUNT_MAP", "", str(value))
    result = {}
    for key, count in value.items():
        _require(
            isinstance(key, (str, int)) and not isinstance(key, bool)
            and type(count) is int and count >= 0,
            "INVALID_COUNT_MAP", "", f"{key}={count}",
        )
        text_key = str(key)
        _require(text_key not in result, "DUPLICATE_COUNT_YEAR", "", text_key)
        result[text_key] = count
    return result


def _parse_js(root, relative, symbol, overrides):
    text = _read_text(root, relative, overrides)
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    prefix = f"globalThis.{symbol} = "
    suffix = ";\n"
    _require(normalized.startswith(prefix), "JS_ASSIGNMENT_PREFIX", relative)
    _require(normalized.endswith(suffix), "JS_ASSIGNMENT_TERMINATOR", relative)
    _require(normalized.count("globalThis.") == 1, "JS_MULTIPLE_ASSIGNMENTS", relative)
    expression = normalized[len(prefix):-len(suffix)]
    _require("\n" not in expression, "JS_ASSIGNMENT_BREAK", relative)
    payload = _parse_json_text(expression, relative)
    expected = f"globalThis.{symbol} = {_canonical(payload)};\n"
    _require(normalized == expected, "JS_NOT_CANONICAL", relative)
    return payload


def _common_git_root(root):
    marker = Path(root) / ".git"
    if not marker.is_file():
        return None
    try:
        text = marker.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not text.startswith("gitdir:"):
        return None
    gitdir = Path(text.split(":", 1)[1].strip())
    if not gitdir.is_absolute():
        gitdir = (Path(root) / gitdir).resolve()
    if gitdir.parent.name == "worktrees":
        return gitdir.parent.parent.parent
    return None


def _asset_base(root):
    root = Path(root)
    if any((root / "assets" / zone).is_dir() for zone in ASSET_ZONES):
        return root
    common = _common_git_root(root)
    if common is not None and any(
            (common / "assets" / zone).is_dir() for zone in ASSET_ZONES):
        return common
    return root


def _resolve_resource(root, asset_base, logical_relative):
    relative = str(logical_relative).replace("\\", "/")
    while relative.startswith("./"):
        relative = relative[2:]
    if not relative or relative.startswith("/") or ":" in relative:
        return None
    parts = relative.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    root = Path(root)
    candidate = root / relative
    if candidate.is_file():
        return candidate
    if relative.startswith("assets/") and Path(asset_base) != root:
        fallback = Path(asset_base) / relative
        if fallback.is_file():
            return fallback
    return None


def _check_batch_tables(root, tables, audit, overrides):
    events_table = tables.get("events")
    if not isinstance(events_table, dict):
        return
    base = events_table.get("provenance")
    if not isinstance(base, dict):
        audit.issue("batch", "MISSING_PROVENANCE", "data/hbh_events_raw.json")
        return
    for field in BATCH_FIELDS:
        if not isinstance(base.get(field), str) or not base.get(field):
            audit.issue("batch", "MISSING_BATCH_FIELD",
                        "data/hbh_events_raw.json", field)
    source_rel = base.get("source")
    if isinstance(source_rel, str) and source_rel:
        try:
            source_bytes = _read_bytes(root, source_rel, overrides)
            if sha256(source_bytes).hexdigest() != base.get("document_id"):
                audit.issue("batch", "SOURCE_DOCUMENT_DIGEST_MISMATCH", source_rel)
        except ContractDefect as exc:
            audit.issue("batch", exc.code, exc.path, exc.detail)

    expected_rows = {
        "events": "events", "sources": "sources", "interactions": "interactions",
        "persons": "persons", "locations": "locations", "creations": "creations",
        "topics": "topics", "places": "places", "artworks": "artworks",
    }
    for key, relative in JSON_FILES.items():
        table = tables.get(key)
        if not isinstance(table, dict) or key not in expected_rows:
            if isinstance(table, dict) and key in {
                    "events", "sources", "interactions", "persons", "locations",
                    "creations", "topics", "places", "artworks"}:
                audit.issue("batch", "MISSING_TABLE", relative)
            continue
        try:
            rows = _rows(table, expected_rows[key], relative)
            _require(len(rows) == table.get("counts", {}).get(expected_rows[key]),
                     "COUNT_MISMATCH", relative, expected_rows[key])
        except ContractDefect as exc:
            audit.issue("batch", exc.code, exc.path, exc.detail)
        provenance = table.get("provenance")
        if not isinstance(provenance, dict):
            audit.issue("batch", "MISSING_PROVENANCE", relative)
            continue
        for field in BATCH_FIELDS:
            if provenance.get(field) != base.get(field):
                audit.issue("batch", "MIXED_BATCH_PROVENANCE", relative,
                            f"{field}")
                break

    for key in ("residences", "graph", "aliases", "circles"):
        table = tables.get(key)
        if isinstance(table, dict):
            provenance = table.get("provenance")
            if not isinstance(provenance, dict):
                audit.issue("batch", "MISSING_PROVENANCE", JSON_FILES[key])
                continue
            for field in BATCH_FIELDS:
                if provenance.get(field) != base.get(field):
                    audit.issue("batch", "MIXED_BATCH_PROVENANCE",
                                JSON_FILES[key], field)
                    break


def _check_metrics(tables, audit):
    overview = tables.get("overview")
    if not isinstance(overview, dict):
        return
    try:
        metrics = overview["meta"]["metrics"]
        _require(isinstance(metrics, dict), "INVALID_OVERVIEW_METRICS",
                 "data/overview.json")
    except (KeyError, ContractDefect) as exc:
        if isinstance(exc, ContractDefect):
            audit.issue("metrics", exc.code, exc.path, exc.detail)
        else:
            audit.issue("metrics", "MISSING_OVERVIEW_METRICS", "data/overview.json")
        return
    upstream = {}
    definitions = (
        ("persons", "persons", "persons"),
        ("interactions", "interactions", "interactions"),
        ("locations", "locations", "locations"),
        ("creations", "creations", "creations"),
        ("topics", "topics", "topics"),
        ("kgEdges", "graph", "edges"),
    )
    for metric, table_key, list_name in definitions:
        table = tables.get(table_key)
        if not isinstance(table, dict):
            continue
        try:
            upstream[metric] = len(_rows(table, list_name, JSON_FILES[table_key]))
        except ContractDefect as exc:
            audit.issue("batch", exc.code, exc.path, exc.detail)
    if set(metrics) != set(upstream):
        audit.issue("metrics", "OVERVIEW_METRIC_KEYS_CHANGED",
                    "data/overview.json",
                    f"{sorted(metrics)} != {sorted(upstream)}")
    for metric, expected in upstream.items():
        actual = metrics.get(metric)
        if type(actual) is not int or actual != expected:
            audit.issue("metrics", "OVERVIEW_METRIC_MISMATCH",
                        "data/overview.json", f"{metric}: {actual} != {expected}")


def _derive_circle_records(circles_table, events_by_id, alias_map, audit):
    derived = {}
    if not isinstance(circles_table, dict):
        return derived
    source = JSON_FILES["circles"]
    try:
        outputs = circles_table.get("outputs")
        _require(isinstance(outputs, dict), "MISSING_OUTPUTS", source)
        raw = outputs.get("circles")
        _require(isinstance(raw, dict) and raw, "INVALID_CIRCLES_OUTPUT", source)
        counts = circles_table.get("counts")
        _require(isinstance(counts, dict)
                 and counts.get("persons") == len(raw),
                 "CIRCLE_COUNT_MISMATCH", source)
    except ContractDefect as exc:
        audit.issue("river", exc.code, exc.path, exc.detail)
        return derived
    version = circles_table.get("provenance", {}).get("version")
    for pid, record in raw.items():
        try:
            _require(isinstance(record, dict), "INVALID_CIRCLE_RECORD", source, pid)
            _require(record.get("person_id") == pid, "CIRCLE_PERSON_KEY_MISMATCH",
                     source, pid)
            _require(record.get("version") == version, "CIRCLE_VERSION_MISMATCH",
                     source, pid)
            roles = record.get("roles")
            _require(isinstance(roles, list) and roles, "MISSING_CIRCLE_ROLES",
                     source, pid)
            votes = defaultdict(set)
            for role in roles:
                _require(isinstance(role, dict), "INVALID_CIRCLE_ROLE", source, pid)
                name = role.get("role")
                _require(name in CIRCLE_SET or name == "社团",
                         "UNKNOWN_CIRCLE_ROLE", source, f"{pid}:{name}")
                event_id = role.get("event_id")
                event = events_by_id.get(event_id)
                _require(event is not None, "CIRCLE_EVENT_MISSING", source,
                         f"{pid}:{event_id}")
                _require(type(role.get("page")) is int and role["page"] >= 1,
                         "CIRCLE_PAGE_INVALID", source, pid)
                _require(isinstance(role.get("para_id"), str)
                         and role["para_id"], "CIRCLE_PARA_MISSING", source, pid)
                _require(isinstance(role.get("basis"), str) and role["basis"],
                         "CIRCLE_BASIS_MISSING", source, pid)
                _require(isinstance(role.get("reviewer"), str) and role["reviewer"],
                         "CIRCLE_REVIEWER_MISSING", source, pid)
                _require(isinstance(role.get("alias"), str) and role["alias"],
                         "CIRCLE_ALIAS_MISSING", source, pid)
                alias_record = alias_map.get(role["alias"])
                if alias_record is None:
                    audit.issue("river", "CIRCLE_ALIAS_UNKNOWN", source,
                                f"{pid}:{role['alias']}")
                elif alias_record.get("person_id") != pid:
                    audit.issue("river", "CIRCLE_ALIAS_OWNER_MISMATCH", source,
                                f"{pid}:{role['alias']}")
                raw_start, raw_end = role.get("raw_start"), role.get("raw_end")
                local = _local_raw_slice(event, raw_start, raw_end)
                if local is None:
                    audit.issue("river", "CIRCLE_RAW_SPAN_INVALID", source, pid)
                else:
                    a, b = local
                    text_value = event.get("text", "")[a:b]
                    if text_value != role["alias"]:
                        audit.issue("river", "CIRCLE_ALIAS_SPAN_MISMATCH",
                                    source, f"{pid}:{role['alias']}")
                cue = role.get("cue")
                if not isinstance(cue, str) or not cue:
                    audit.issue("river", "CIRCLE_CUE_MISSING", source, pid)
                votes[name].add(event_id)
            counts = {name: len(votes.get(name, ())) for name in CIRCLES}
            stored_votes = record.get("votes")
            if stored_votes != counts:
                audit.issue("river", "CIRCLE_VOTES_MISMATCH", source, pid)
            verified = record.get("verified_primary")
            if verified is not None:
                _require(verified in CIRCLE_SET and votes.get(verified),
                         "CIRCLE_VERIFIED_PRIMARY_INVALID", source, pid)
            main_circle = verified or max(
                CIRCLES, key=lambda name: len(votes.get(name, ()))
            )
            _require(votes.get(main_circle), "CIRCLE_PRIMARY_EVIDENCE_MISSING",
                     source, pid)
            cross = bool(
                (set(votes) & set(CIRCLES[:3]))
                and (set(votes) & {"政商护持", "社团"})
            )
            if record.get("primary_circle") != main_circle:
                audit.issue("river", "CIRCLE_PRIMARY_MISMATCH", source, pid)
            if record.get("cross_circle") is not cross:
                audit.issue("river", "CIRCLE_CROSS_MISMATCH", source, pid)
            derived[pid] = {
                "primary_circle": main_circle,
                "cross_circle": cross,
                "votes": counts,
            }
        except ContractDefect as exc:
            audit.issue("river", exc.code, exc.path, exc.detail)
    return derived


def _derive_mentions(events, alias_map):
    by_length = defaultdict(list)
    for token in alias_map:
        if isinstance(token, str) and token:
            by_length[len(token)].append(re.escape(token))
    patterns = [
        re.compile("(?=(" + "|".join(by_length[size]) + "))")
        for size in sorted(by_length, reverse=True)
    ]
    stats = defaultdict(lambda: {"byYear": Counter(), "total": 0})
    for event in events:
        if event.get("kind", "content") != "content":
            continue
        text = event.get("text", "")
        occupied = bytearray(len(text))
        hits = []
        for pattern in patterns:
            for match in pattern.finditer(text):
                a, b = match.span(1)
                if any(occupied[a:b]):
                    continue
                occupied[a:b] = b"\1" * (b - a)
                hits.append((a, b, match.group(1)))
        for _a, _b, token in sorted(hits):
            record = alias_map[token]
            pid = record.get("person_id") or record.get("standard_name")
            entry = stats[pid]
            entry["byYear"][event["year"]] += 1
            entry["total"] += 1
    return stats


@lru_cache(maxsize=8)
def _mentions_from_disk_cached(
        events_path, events_mtime, events_size,
        aliases_path, aliases_mtime, aliases_size):
    events_table = _read_json_cached(
        events_path, events_mtime, events_size
    )
    aliases_table = _read_json_cached(
        aliases_path, aliases_mtime, aliases_size
    )
    events = events_table["outputs"]["events"]
    alias_map = {
        row["alias"]: row for row in aliases_table["outputs"]["aliases"]
    }
    return _derive_mentions(events, alias_map)


def _check_persons_and_river(tables, audit, root=None, overrides=None):
    events_table = tables.get("events")
    persons_table = tables.get("persons")
    aliases_table = tables.get("aliases")
    interactions_table = tables.get("interactions")
    circles_table = tables.get("circles")
    river = tables.get("river")
    if not all(isinstance(item, dict) for item in (
            events_table, persons_table, aliases_table, interactions_table,
            circles_table, river)):
        return
    try:
        events = _rows(events_table, "events", JSON_FILES["events"])
        event_map = _unique_rows(events, "event_id", JSON_FILES["events"])
        person_rows = _rows(persons_table, "persons", JSON_FILES["persons"])
        person_map = _unique_rows(person_rows, "person_id", JSON_FILES["persons"])
        alias_rows = _rows(aliases_table, "aliases", JSON_FILES["aliases"])
        alias_map = _unique_rows(alias_rows, "alias", JSON_FILES["aliases"])
        source_rows = _rows(tables["sources"], "sources", JSON_FILES["sources"])
        source_map = _unique_rows(source_rows, "event_id", JSON_FILES["sources"])
        interaction_rows = _rows(
            interactions_table, "interactions", JSON_FILES["interactions"]
        )
    except (ContractDefect, KeyError) as exc:
        audit.issue("river", getattr(exc, "code", "MISSING_TABLE"),
                    getattr(exc, "path", ""), str(exc))
        return

    alias_people = {row.get("person_id") or row.get("standard_name")
                    for row in alias_rows}
    if alias_people != set(person_map):
        audit.issue("persons", "PERSON_SET_MISMATCH", JSON_FILES["persons"],
                    f"{len(alias_people)} != {len(person_map)}")

    circle_records = _derive_circle_records(
        circles_table, event_map, alias_map, audit
    )

    # Independent mention recount from the original simplified event text.
    if (root is not None
            and not (overrides and (
                JSON_FILES["events"] in overrides
                or JSON_FILES["aliases"] in overrides))):
        events_path = (Path(root) / JSON_FILES["events"]).resolve()
        aliases_path = (Path(root) / JSON_FILES["aliases"]).resolve()
        if events_path.is_file() and aliases_path.is_file():
            events_stat = events_path.stat()
            aliases_stat = aliases_path.stat()
            mention_stats = _mentions_from_disk_cached(
                str(events_path), events_stat.st_mtime_ns, events_stat.st_size,
                str(aliases_path), aliases_stat.st_mtime_ns, aliases_stat.st_size,
            )
        else:
            mention_stats = _derive_mentions(events, alias_map)
    else:
        mention_stats = _derive_mentions(events, alias_map)
    for pid, person in person_map.items():
        expected = mention_stats.get(pid, {"byYear": Counter(), "total": 0})
        expected_years = {
            str(year): expected["byYear"][year]
            for year in sorted(expected["byYear"])
        }
        try:
            stored_years = _normalize_counts(person.get("mentionByYear"))
        except ContractDefect as exc:
            audit.issue("persons", exc.code, JSON_FILES["persons"],
                        f"{pid}: {exc.detail}")
            stored_years = None
        if stored_years != expected_years:
            audit.issue("persons", "PERSON_MENTION_YEAR_MISMATCH",
                        JSON_FILES["persons"], pid)
        if person.get("total_mentions") != expected["total"]:
            audit.issue("persons", "PERSON_MENTION_TOTAL_MISMATCH",
                        JSON_FILES["persons"], pid)
        years_present = expected["byYear"]
        expected_first = min(years_present) if years_present else None
        expected_last = max(years_present) if years_present else None
        if person.get("first_mention") != expected_first:
            audit.issue("persons", "PERSON_FIRST_MENTION_MISMATCH",
                        JSON_FILES["persons"], pid)
        if person.get("last_mention") != expected_last:
            audit.issue("persons", "PERSON_LAST_MENTION_MISMATCH",
                        JSON_FILES["persons"], pid)
        evidence = person.get("evidence")
        if not isinstance(evidence, list):
            audit.issue("persons", "PERSON_EVIDENCE_MISSING",
                        JSON_FILES["persons"], pid)
        else:
            for span in evidence:
                try:
                    _require(isinstance(span, dict), "INVALID_MENTION_SPAN",
                             JSON_FILES["persons"], pid)
                    event = event_map.get(span.get("event_id"))
                    _require(event is not None, "MENTION_EVENT_MISSING",
                             JSON_FILES["persons"], f"{pid}:{span.get('event_id')}")
                    _require(_local_raw_slice(
                        event, span.get("raw_start"), span.get("raw_end")
                    ) is not None, "MENTION_RAW_SPAN_INVALID",
                             JSON_FILES["persons"], pid)
                except ContractDefect as exc:
                    audit.issue("persons", exc.code, exc.path, exc.detail)
                    break

    validated = []
    seen_ids = set()
    seen_joint = set()
    by_year_circle = {
        year: Counter() for year in YEARS
    }
    by_person = defaultdict(list)
    circle_totals = Counter()
    type_totals = Counter()
    for row in interaction_rows:
        try:
            _require(isinstance(row, dict), "INVALID_INTERACTION_ROW",
                     JSON_FILES["interactions"])
            interaction_id = row.get("interaction_id")
            _require(isinstance(interaction_id, str) and interaction_id
                     and interaction_id not in seen_ids,
                     "INVALID_OR_DUPLICATE_INTERACTION_ID",
                     JSON_FILES["interactions"], str(interaction_id))
            seen_ids.add(interaction_id)
            event_id = row.get("event_id")
            person_id = row.get("person_id")
            action_id = row.get("action_id")
            _require(all(isinstance(value, str) and value for value in (
                event_id, person_id, action_id)), "INTERACTION_KEY_MISSING",
                JSON_FILES["interactions"], interaction_id)
            joint = (event_id, person_id, action_id)
            _require(joint not in seen_joint, "DUPLICATE_INTERACTION_KEY",
                     JSON_FILES["interactions"], str(joint))
            seen_joint.add(joint)
            expected_id = f"interaction:{event_id}:{person_id}:{action_id}"
            if interaction_id != expected_id:
                audit.issue("river", "INTERACTION_ID_MISMATCH",
                            JSON_FILES["interactions"], interaction_id)
            event = event_map.get(event_id)
            _require(event is not None, "INTERACTION_EVENT_MISSING",
                     JSON_FILES["interactions"], interaction_id)
            _require(event.get("trajectory_eligible") is True,
                     "INTERACTION_EVENT_INELIGIBLE",
                     JSON_FILES["interactions"], interaction_id)
            _require(row.get("verified") is True, "UNVERIFIED_INTERACTION",
                     JSON_FILES["interactions"], interaction_id)
            _require(row.get("type") in ACTION_TYPES,
                     "UNKNOWN_INTERACTION_TYPE",
                     JSON_FILES["interactions"], str(row.get("type")))
            event_year = event.get("year")
            _require(type(event_year) is int and 1865 <= event_year <= 1955,
                     "EVENT_YEAR_OUT_OF_RANGE",
                     JSON_FILES["interactions"], str(event_year))
            if row.get("year") != event_year:
                audit.issue("river", "INTERACTION_YEAR_MISMATCH",
                            JSON_FILES["interactions"],
                            f"{interaction_id}: {row.get('year')} != {event_year}")
            source = source_map.get(event_id)
            _require(source is not None, "INTERACTION_SOURCE_MISSING",
                     JSON_FILES["interactions"], interaction_id)
            for field in ("source_type", "confidence"):
                if row.get(field) != source.get(field):
                    audit.issue("river", "INTERACTION_SOURCE_MISMATCH",
                                JSON_FILES["interactions"],
                                f"{interaction_id}:{field}")
            alias = row.get("alias")
            _require(isinstance(alias, str) and alias, "INTERACTION_ALIAS_MISSING",
                     JSON_FILES["interactions"], interaction_id)
            alias_record = alias_map.get(alias)
            _require(alias_record is not None and (
                alias_record.get("person_id") or alias_record.get("standard_name")
            ) == person_id, "INTERACTION_ALIAS_OWNER_MISMATCH",
                     JSON_FILES["interactions"], f"{interaction_id}:{alias}")
            person = person_map.get(person_id)
            _require(person is not None, "INTERACTION_PERSON_MISSING",
                     JSON_FILES["interactions"], person_id)
            _require(not person.get("is_scholar_source")
                     and person.get("category") != "研究源",
                     "SCHOLAR_INTERACTION",
                     JSON_FILES["interactions"], person_id)

            raw_start, raw_end = row.get("raw_start"), row.get("raw_end")
            local_alias = _local_raw_slice(event, raw_start, raw_end)
            _require(local_alias is not None, "INTERACTION_ALIAS_SPAN_INVALID",
                     JSON_FILES["interactions"], interaction_id)
            a, b = local_alias
            raw_text_value = event.get("raw_text", event.get("text", ""))[a:b]
            _require(raw_text_value == row.get("raw_text"),
                     "INTERACTION_RAW_TEXT_MISMATCH",
                     JSON_FILES["interactions"], interaction_id)

            action_start = row.get("action_start")
            action_end = row.get("action_end")
            local_action = _local_raw_slice(event, action_start, action_end)
            _require(local_action is not None, "ACTION_RAW_SPAN_INVALID",
                     JSON_FILES["interactions"], interaction_id)
            aa, bb = local_action
            action_raw = event.get("raw_text", event.get("text", ""))[aa:bb]
            _require(action_raw == row.get("action_text"),
                     "ACTION_TEXT_MISMATCH",
                     JSON_FILES["interactions"], interaction_id)
            expected_action_id = f"{event.get('para_id')}:{action_start}:{action_end}"
            if action_id != expected_action_id:
                audit.issue("river", "ACTION_ID_MISMATCH",
                            JSON_FILES["interactions"],
                            f"{interaction_id}: {action_id} != {expected_action_id}")
            _require(isinstance(action_raw, str) and action_raw,
                     "ACTION_TEXT_BLANK", JSON_FILES["interactions"],
                     interaction_id)

            circle_record = circle_records.get(person_id)
            _require(circle_record is not None, "INTERACTION_CIRCLE_MISSING",
                     JSON_FILES["interactions"], person_id)
            derived_circle = circle_record["primary_circle"]
            if row.get("circle") != derived_circle:
                audit.issue("river", "INTERACTION_CIRCLE_MISMATCH",
                            JSON_FILES["interactions"],
                            f"{interaction_id}: {row.get('circle')} != {derived_circle}")
            if person.get("primary_circle") != derived_circle:
                audit.issue("river", "PERSON_CIRCLE_MISMATCH",
                            JSON_FILES["persons"], person_id)
            if person.get("cross_circle") is not circle_record["cross_circle"]:
                audit.issue("river", "PERSON_CROSS_CIRCLE_MISMATCH",
                            JSON_FILES["persons"], person_id)

            entry = {
                "event_id": event_id,
                "person_id": person_id,
                "action_id": action_id,
                "year": event_year,
                "type": row["type"],
                "circle": derived_circle,
            }
            validated.append(entry)
            by_year_circle[event_year][derived_circle] += 1
            by_person[person_id].append(entry)
            circle_totals[derived_circle] += 1
            type_totals[row["type"]] += 1
        except ContractDefect as exc:
            audit.issue("river", exc.code, exc.path, exc.detail)
            continue

    # Per-person interaction profile independently from composite keys.
    for pid, person in person_map.items():
        rows = by_person.get(pid, [])
        year_counts = Counter(row["year"] for row in rows)
        type_counts = Counter(row["type"] for row in rows)
        expected_by_year = {
            str(year): year_counts[year] for year in sorted(year_counts)
        }
        expected_types = {
            name: type_counts[name] for name in sorted(type_counts)
        }
        total = len(rows)
        expected_first = min(year_counts) if year_counts else None
        expected_last = max(year_counts) if year_counts else None
        if year_counts:
            peak = max(year_counts.values())
            expected_peak = min(
                year for year, count in year_counts.items() if count == peak
            )
        else:
            expected_peak = None
        try:
            stored_by_year = _normalize_counts(person.get("byYear"))
        except ContractDefect as exc:
            audit.issue("persons", exc.code, JSON_FILES["persons"],
                        f"{pid}: {exc.detail}")
            stored_by_year = None
        try:
            stored_types = _normalize_counts(person.get("typeCounts"))
        except ContractDefect as exc:
            audit.issue("persons", exc.code, JSON_FILES["persons"],
                        f"{pid}: {exc.detail}")
            stored_types = None
        if stored_by_year != expected_by_year:
            audit.issue("persons", "PERSON_INTERACTION_YEAR_MISMATCH",
                        JSON_FILES["persons"], pid)
        if stored_types != expected_types:
            audit.issue("persons", "PERSON_INTERACTION_TYPE_MISMATCH",
                        JSON_FILES["persons"], pid)
        field_checks = (
            ("firstInteraction", expected_first),
            ("lastInteraction", expected_last),
            ("peakYear", expected_peak),
            ("total", total),
        )
        for field, expected in field_checks:
            if person.get(field) != expected:
                audit.issue("persons", "PERSON_INTERACTION_FIELD_MISMATCH",
                            JSON_FILES["persons"], f"{pid}:{field}")
        if sum(expected_by_year.values()) != total:
            audit.issue("persons", "PERSON_BY_YEAR_SUM_MISMATCH",
                        JSON_FILES["persons"], pid)
        if sum(expected_types.values()) != total:
            audit.issue("persons", "PERSON_TYPE_SUM_MISMATCH",
                        JSON_FILES["persons"], pid)

    # River annual and person conservation.
    try:
        river_persons = river["persons"]
        river_years = river["years"]
        _require(isinstance(river_persons, list), "INVALID_RIVER_PERSONS",
                 JSON_FILES["river"])
        _require(isinstance(river_years, list), "INVALID_RIVER_YEARS",
                 JSON_FILES["river"])
        river_person_map = _unique_rows(
            river_persons, "person_id", JSON_FILES["river"]
        )
    except (ContractDefect, KeyError, TypeError) as exc:
        audit.issue("river", getattr(exc, "code", "INVALID_RIVER"),
                    getattr(exc, "path", JSON_FILES["river"]), str(exc))
        return

    active_people = set(by_person)
    if set(river_person_map) != active_people:
        audit.issue("river", "RIVER_PERSON_SET_MISMATCH", JSON_FILES["river"],
                    f"missing={sorted(active_people - set(river_person_map))[:5]}")
    person_active = {
        pid for pid, person in person_map.items()
        if isinstance(person.get("total"), int) and person.get("total", 0) > 0
    }
    if person_active != active_people:
        audit.issue("river", "PERSON_ACTIVE_SET_MISMATCH",
                    JSON_FILES["persons"],
                    f"river={len(active_people)} persons={len(person_active)}")
    for pid, river_person in river_person_map.items():
        person = person_map.get(pid)
        if person is None:
            audit.issue("river", "RIVER_PERSON_MISSING_UPSTREAM",
                        JSON_FILES["river"], pid)
            continue
        if pid not in by_person:
            audit.issue("river", "RIVER_MENTION_ONLY_PERSON",
                        JSON_FILES["river"], pid)
            continue
        rows = by_person[pid]
        year_counts = Counter(row["year"] for row in rows)
        type_counts = Counter(row["type"] for row in rows)
        expected_by_year = {
            str(year): year_counts[year] for year in sorted(year_counts)
        }
        expected_types = {
            name: type_counts[name] for name in sorted(type_counts)
        }
        peak_count = max(year_counts.values())
        expected_peak = min(
            year for year, count in year_counts.items() if count == peak_count
        )
        expected = {
            "person_id": pid,
            "standard_name": person.get("standard_name", pid),
            "primary_circle": circle_records[pid]["primary_circle"],
            "firstInteraction": min(year_counts),
            "lastInteraction": max(year_counts),
            "peakYear": expected_peak,
            "byYear": expected_by_year,
            "typeCounts": expected_types,
            "total": len(rows),
        }
        for field, value in expected.items():
            if river_person.get(field) != value:
                audit.issue("river", "RIVER_PERSON_LOAD_MISMATCH",
                            JSON_FILES["river"], f"{pid}:{field}")
        try:
            stored_years = _normalize_counts(river_person.get("byYear"))
            stored_types = _normalize_counts(river_person.get("typeCounts"))
        except ContractDefect as exc:
            audit.issue("river", exc.code, JSON_FILES["river"], pid)
            continue
        if sum(stored_years.values()) != river_person.get("total"):
            audit.issue("river", "RIVER_PERSON_YEAR_SUM_MISMATCH",
                        JSON_FILES["river"], pid)
        if sum(stored_types.values()) != river_person.get("total"):
            audit.issue("river", "RIVER_PERSON_TYPE_SUM_MISMATCH",
                        JSON_FILES["river"], pid)

    meta = river.get("meta")
    if not isinstance(meta, dict) or not isinstance(meta.get("metrics"), dict):
        audit.issue("river", "RIVER_META_MISSING", JSON_FILES["river"])
    else:
        metrics = meta["metrics"]
        expected_metrics = {
            "interactions": len(interaction_rows),
            "persons": len(active_people),
            "years": 91,
        }
        if metrics != expected_metrics:
            audit.issue("river", "RIVER_META_MISMATCH", JSON_FILES["river"],
                        f"{metrics} != {expected_metrics}")
    if river.get("layerNames") != list(CIRCLES):
        audit.issue("river", "RIVER_LAYER_NAMES_MISMATCH", JSON_FILES["river"])
    if [row.get("year") for row in river_years] != YEARS:
        audit.issue("river", "RIVER_YEARS_MISMATCH", JSON_FILES["river"])
    year_total = 0
    for row in river_years:
        year = row.get("year")
        expected = by_year_circle.get(year)
        if expected is None:
            audit.issue("river", "RIVER_UNKNOWN_YEAR", JSON_FILES["river"],
                        str(year))
            continue
        layers = row.get("layers")
        if not isinstance(layers, dict) or set(layers) != CIRCLE_SET:
            audit.issue("river", "RIVER_LAYERS_INVALID", JSON_FILES["river"],
                        str(year))
            continue
        if row.get("total") != sum(layers.values()):
            audit.issue("river", "RIVER_YEAR_LAYER_SUM_MISMATCH",
                        JSON_FILES["river"], str(year))
        expected_layers = {name: expected[name] for name in CIRCLES}
        if layers != expected_layers:
            audit.issue("river", "RIVER_YEAR_LAYERS_MISMATCH",
                        JSON_FILES["river"], str(year))
        if row.get("total") != sum(expected_layers.values()):
            audit.issue("river", "RIVER_YEAR_TOTAL_MISMATCH",
                        JSON_FILES["river"], str(year))
        if type(row.get("total")) is int:
            year_total += row["total"]
    if year_total != len(interaction_rows):
        audit.issue("river", "RIVER_YEAR_GRAND_TOTAL_MISMATCH",
                    JSON_FILES["river"], f"{year_total} != {len(interaction_rows)}")

    expected_circle_totals = [
        {"circle": name, "total": circle_totals.get(name, 0)}
        for name in CIRCLES
    ]
    if river.get("circleTotals") != expected_circle_totals:
        audit.issue("river", "RIVER_CIRCLE_TOTALS_MISMATCH",
                    JSON_FILES["river"])
    expected_type_totals = [
        {"type": name, "total": count}
        for name, count in type_totals.most_common()
    ]
    if river.get("interactionTypes") != expected_type_totals:
        actual = river.get("interactionTypes")
        actual_map = {
            row.get("type"): row.get("total")
            for row in actual if isinstance(row, dict)
        } if isinstance(actual, list) else {}
        if actual_map != dict(type_totals):
            audit.issue("river", "RIVER_TYPE_TOTALS_MISMATCH",
                        JSON_FILES["river"])


def _expected_journey(tables):
    places = _rows(tables["places"], "places", JSON_FILES["places"])
    locations = _rows(tables["locations"], "locations", JSON_FILES["locations"])
    residences = tables["residences"]["outputs"]
    cities = {}
    place_id_to_name = {}
    for place in places:
        name = place["name"]
        place_id_to_name[place["place_id"]] = name
        cities[name] = {
            "place_id": place["place_id"],
            "name": name,
            "aliases": list(place.get("aliases", [])),
            "lat": place["lat"],
            "lng": place["lng"],
            "scenic_only": bool(place.get("scenic_only")),
        }
    year_rows = {}
    anchors = []
    for anchor in residences["annual_anchors"]:
        year = anchor["year"]
        place_id = anchor.get("place_id")
        if place_id is None:
            year_rows[year] = {
                "year": year, "anchor": None, "place_id": None,
                "date": anchor.get("date"), "status": anchor.get("status"),
                "reason": anchor.get("reason"),
            }
            continue
        place = place_id_to_name[place_id]
        row = {
            "year": year, "date": anchor.get("date"), "place": place,
            "place_id": place_id, "residence_id": anchor.get("residence_id"),
            "status": anchor.get("status"),
        }
        year_rows[year] = row
        anchors.append(row)
    years = [year_rows[year] for year in YEARS]
    moves = []
    previous = None
    for anchor in anchors:
        if previous is not None and anchor["place"] != previous["place"]:
            moves.append({
                "year": anchor["year"], "date": anchor["date"],
                "from": previous["place"],
                "from_place_id": previous["place_id"],
                "to": anchor["place"], "to_place_id": anchor["place_id"],
            })
        previous = anchor
    travels = []
    explicit_residences = []
    for row in locations:
        if row.get("semantic_type") == "实际游历":
            travels.append({
                "location_id": row["location_id"], "event_id": row["event_id"],
                "year": row["year"], "date": row.get("date"),
                "date_raw": row.get("date_raw"), "place": row["place"],
                "place_id": row.get("place_id"),
                "evidence": list(row.get("evidence", [])),
            })
        elif row.get("semantic_type") == "居住":
            explicit_residences.append({
                "location_id": row["location_id"], "event_id": row["event_id"],
                "year": row["year"], "date": row.get("date"),
                "place": row["place"], "place_id": row.get("place_id"),
                "evidence": list(row.get("evidence", [])),
            })
    return {
        "meta": {
            "years": 91, "start_year": 1865, "end_year": 1955,
            "anchors": len(anchors), "moves": len(moves),
            "travels": len(travels),
        },
        "cities": cities, "years": years, "anchors": anchors,
        "moves": moves, "travels": travels,
        "residences": explicit_residences,
        "periods": residences.get("periods", []),
    }


def _check_journey(tables, audit):
    journey = tables.get("journey")
    if not isinstance(journey, dict):
        return
    if not all(isinstance(tables.get(key), dict) for key in (
            "places", "locations", "residences", "events")):
        return
    source = JSON_FILES["journey"]
    required_keys = {
        "meta", "cities", "years", "anchors", "moves", "travels",
        "residences", "periods",
    }
    if set(journey) != required_keys:
        audit.issue("journey", "JOURNEY_KEYS_CHANGED", source)
    try:
        expected = _expected_journey(tables)
    except Exception as exc:
        audit.issue("journey", "JOURNEY_UPSTREAM_INVALID", source, str(exc))
        return
    for key in sorted(required_keys):
        if journey.get(key) != expected.get(key):
            audit.issue("journey", "JOURNEY_FIELD_MISMATCH", source, key)
    cities = journey.get("cities")
    if not isinstance(cities, dict) or not cities:
        audit.issue("journey", "JOURNEY_CITIES_MISSING", source)
        return
    city_ids = {
        city.get("place_id") for city in cities.values()
        if isinstance(city, dict)
    }
    if None in city_ids or len(city_ids) != len(cities):
        audit.issue("journey", "JOURNEY_CITY_ID_DUPLICATE", source)
    years = journey.get("years")
    if not isinstance(years, list) or len(years) != 91:
        audit.issue("journey", "JOURNEY_YEARS_NOT_91", source)
    anchors = journey.get("anchors")
    moves = journey.get("moves")
    travels = journey.get("travels")
    if not isinstance(anchors, list):
        audit.issue("journey", "JOURNEY_ANCHORS_INVALID", source)
        anchors = []
    if not isinstance(moves, list):
        audit.issue("journey", "JOURNEY_MOVES_INVALID", source)
        moves = []
    if not isinstance(travels, list):
        audit.issue("journey", "JOURNEY_TRAVELS_INVALID", source)
        travels = []
    for anchor in anchors:
        if not isinstance(anchor, dict) or anchor.get("place") not in cities:
            audit.issue("journey", "JOURNEY_ANCHOR_CITY_MISSING", source,
                        str(anchor.get("year") if isinstance(anchor, dict) else ""))
    for move in moves:
        if not isinstance(move, dict):
            audit.issue("journey", "JOURNEY_MOVE_INVALID", source)
            continue
        if move.get("from") not in cities:
            audit.issue("journey", "JOURNEY_MOVE_FROM_MISSING", source,
                        str(move.get("year")))
        if move.get("to") not in cities:
            audit.issue("journey", "JOURNEY_MOVE_TO_MISSING", source,
                        str(move.get("year")))
        if move.get("from") == move.get("to"):
            audit.issue("journey", "JOURNEY_MOVE_NO_CHANGE", source,
                        str(move.get("year")))
    for travel in travels:
        if not isinstance(travel, dict) or travel.get("place") not in cities:
            audit.issue("journey", "JOURNEY_TRAVEL_CITY_MISSING", source,
                        str(travel.get("location_id") if isinstance(travel, dict)
                            else ""))


def _validate_evidence_item(item, events, lines, para_lines, para_index, owner):
    _require(isinstance(item, dict), "BRUSH_EVIDENCE_INVALID", owner)
    event_id = item.get("event_id")
    event = events.get(event_id)
    _require(event is not None, "BRUSH_EVIDENCE_EVENT_MISSING", owner,
             str(event_id))
    excerpt = item.get("excerpt")
    _require(isinstance(excerpt, str) and excerpt,
             "BRUSH_EXCERPT_BLANK", owner)
    _require(excerpt in event.get("text", ""),
             "BRUSH_EXCERPT_NOT_IN_EVENT", owner, str(event_id))
    line_number = item.get("line")
    _require(type(line_number) is int and 1 <= line_number <= len(lines),
             "BRUSH_EXCERPT_LINE_OUT_OF_RANGE", owner)
    _require(item.get("lineText") == lines[line_number - 1],
             "BRUSH_EXCERPT_LINE_TEXT_MISMATCH", owner, str(line_number))
    _require(excerpt in lines[line_number - 1],
             "BRUSH_EXCERPT_NOT_ON_LINE", owner, str(line_number))
    for field in ("year", "page", "para_id"):
        _require(item.get(field) == event.get(field),
                 "BRUSH_EXCERPT_FIELD_MISMATCH", owner, f"{field}:{event_id}")
    para_id = event.get("para_id")
    _require(para_id in para_index, "BRUSH_PARAGRAPH_MISSING", owner, str(para_id))
    line = para_lines[para_index[para_id]]
    _require(line.startswith(f"{event.get('page')}\t"),
             "BRUSH_PARAGRAPH_PAGE_MISMATCH", owner, str(para_id))
    _require(event.get("raw_text", "") in line,
             "BRUSH_PARAGRAPH_RAW_TEXT_MISMATCH", owner, str(para_id))


def _check_quotes(tables, text_values, audit):
    brush = tables.get("brush")
    events_table = tables.get("events")
    topics_table = tables.get("topics")
    paragraphs = tables.get("paragraphs")
    if not isinstance(brush, dict) or not isinstance(events_table, dict):
        return
    try:
        simplified_lines = text_values[
            "data/huangbinhong_simplified.txt"
        ].splitlines()
        para_lines = text_values["data/paras_with_pages.txt"].splitlines()
    except KeyError:
        return
    if not simplified_lines:
        audit.issue("quotes", "SIMPLIFIED_TEXT_EMPTY",
                    "data/huangbinhong_simplified.txt")
        return
    if not para_lines:
        audit.issue("quotes", "PARAGRAPHS_TEXT_EMPTY",
                    "data/paras_with_pages.txt")
        return
    if isinstance(paragraphs, list):
        if len(para_lines) != len(paragraphs):
            audit.issue("quotes", "PARAGRAPHS_TEXT_LINE_COUNT_MISMATCH",
                        "data/paras_with_pages.txt",
                        f"{len(para_lines)} != {len(paragraphs)}")
        para_index = {
            row.get("para_id"): index for index, row in enumerate(paragraphs)
            if isinstance(row, dict)
        }
        for index, row in enumerate(paragraphs):
            if not isinstance(row, dict):
                continue
            line = para_lines[index]
            if not line.startswith(f"{row.get('page')}\t"):
                audit.issue("quotes", "PARAGRAPHS_PAGE_PREFIX_MISMATCH",
                            "data/paras_with_pages.txt",
                            f"{row.get('para_id')}:{index + 1}")
            if not line.startswith(f"{row.get('page')}\t") or \
                    line.split("\t", 1)[1] != row.get("raw_para"):
                pass
    else:
        para_index = {}
    try:
        events = _unique_rows(
            _rows(events_table, "events", JSON_FILES["events"]),
            "event_id", JSON_FILES["events"],
        )
    except ContractDefect as exc:
        audit.issue("quotes", exc.code, exc.path, exc.detail)
        return

    quotes = brush.get("quotes")
    if not isinstance(quotes, list) or not quotes:
        audit.issue("quotes", "BRUSH_QUOTES_MISSING", JSON_FILES["brush"])
        quotes = []
    for quote in quotes:
        try:
            _require(isinstance(quote, dict), "BRUSH_QUOTE_INVALID",
                     JSON_FILES["brush"])
            value = quote.get("quote")
            _require(isinstance(value, str) and value, "BRUSH_QUOTE_BLANK",
                     JSON_FILES["brush"])
            line_number = quote.get("line")
            _require(type(line_number) is int
                     and 1 <= line_number <= len(simplified_lines),
                     "BRUSH_QUOTE_LINE_OUT_OF_RANGE", JSON_FILES["brush"],
                     str(line_number))
            _require(quote.get("lineText") == simplified_lines[line_number - 1],
                     "BRUSH_QUOTE_LINE_TEXT_MISMATCH", JSON_FILES["brush"],
                     str(line_number))
            _require(value in simplified_lines[line_number - 1],
                     "BRUSH_QUOTE_NOT_ON_LINE", JSON_FILES["brush"],
                     str(line_number))
            event = events.get(quote.get("event_id"))
            _require(event is not None, "BRUSH_QUOTE_EVENT_MISSING",
                     JSON_FILES["brush"], str(quote.get("event_id")))
            _require(value in event.get("text", ""),
                     "BRUSH_QUOTE_NOT_IN_EVENT", JSON_FILES["brush"],
                     str(quote.get("event_id")))
            _require(quote.get("year") == event.get("year"),
                     "BRUSH_QUOTE_YEAR_MISMATCH", JSON_FILES["brush"],
                     str(quote.get("event_id")))
            _require(quote.get("page") == event.get("page"),
                     "BRUSH_QUOTE_PAGE_MISMATCH", JSON_FILES["brush"],
                     str(quote.get("event_id")))
            _require(quote.get("topic") == "画论笔墨",
                     "BRUSH_QUOTE_TOPIC_MISMATCH", JSON_FILES["brush"],
                     str(quote.get("event_id")))
            para_id = event.get("para_id")
            _require(para_id in para_index, "BRUSH_QUOTE_PARAGRAPH_MISSING",
                     JSON_FILES["brush"], str(para_id))
            paragraph_line = para_lines[para_index[para_id]]
            _require(paragraph_line.startswith(f"{event.get('page')}\t"),
                     "BRUSH_QUOTE_PARAGRAPH_PAGE_MISMATCH",
                     JSON_FILES["brush"], str(para_id))
            _require(event.get("raw_text", "") in paragraph_line,
                     "BRUSH_QUOTE_PARAGRAPH_RAW_TEXT_MISMATCH",
                     JSON_FILES["brush"], str(para_id))
        except ContractDefect as exc:
            audit.issue("quotes", exc.code, exc.path, exc.detail)

    if isinstance(topics_table, dict):
        try:
            topics = _rows(topics_table, "topics", JSON_FILES["topics"])
        except ContractDefect as exc:
            audit.issue("quotes", exc.code, exc.path, exc.detail)
            topics = []
        expected_quotes = []
        seen = set()
        for topic_row in topics:
            if not isinstance(topic_row, dict):
                continue
            if "画论笔墨" not in topic_row.get("topics", []):
                continue
            event = events.get(topic_row.get("event_id"))
            if event is None:
                audit.issue("quotes", "TOPIC_QUOTE_EVENT_MISSING",
                            JSON_FILES["topics"], str(topic_row.get("event_id")))
                continue
            for value in QUOTE_RE.findall(event.get("text", "")):
                matches = [
                    number for number, line in enumerate(simplified_lines, 1)
                    if value in line
                ]
                if not matches:
                    continue
                line_number = matches[0]
                key = (line_number, value)
                if key in seen:
                    continue
                seen.add(key)
                expected_quotes.append({
                    "quote": value,
                    "line": line_number,
                    "lineText": simplified_lines[line_number - 1],
                    "event_id": event["event_id"],
                    "year": event.get("year"),
                    "page": event.get("page"),
                    "topic": "画论笔墨",
                })
        if quotes != expected_quotes:
            audit.issue("quotes", "BRUSH_QUOTES_RECOMPUTE_MISMATCH",
                        JSON_FILES["brush"],
                        f"{len(quotes)} != {len(expected_quotes)}")

    items = []
    panels = brush.get("panels")
    if isinstance(panels, list):
        for panel in panels:
            if isinstance(panel, dict):
                items.extend(panel.get("annotations", []) or [])
                items.extend(panel.get("hotspots", []) or [])
    items.extend(brush.get("hotspots", []) or [])
    items.extend(brush.get("nodes", []) or [])
    for index, item in enumerate(items):
        try:
            _validate_evidence_item(
                item, events, simplified_lines, para_lines, para_index,
                f"brush-evidence:{index}",
            )
        except ContractDefect as exc:
            audit.issue("quotes", exc.code, exc.path, exc.detail)


def _check_web_resources(root, asset_base, audit, overrides=None):
    references = []
    web_root = Path(root) / "web"
    if not web_root.is_dir():
        audit.issue("resources", "WEB_ROOT_MISSING", "web")
        return references
    for path in sorted(web_root.rglob("*")):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        relative = path.relative_to(root).as_posix()
        if suffix not in {".html", ".css", ".js"}:
            continue
        try:
            text = _read_text(root, relative, overrides)
        except ContractDefect as exc:
            audit.issue("resources", exc.code, exc.path, exc.detail)
            continue
        found = []
        if suffix == ".html":
            for match in HTML_ATTR_RE.finditer(text):
                value = match.group(2).strip()
                if value:
                    found.append(("html", value))
        if suffix in {".html", ".css"}:
            for match in CSS_URL_RE.finditer(text):
                value = match.group(1).strip()
                if value:
                    found.append(("css", value))
        if suffix == ".js":
            for match in JS_IMAGE_RE.finditer(text):
                value = match.group(1).strip()
                if "/" in value:
                    found.append(("js-image", value))
        for kind, value in found:
            lower = value.lower()
            if lower.startswith(("data:", "blob:", "#", "%23")):
                continue
            if lower.startswith(("http://", "https://", "//", "file:",
                                 "javascript:", "ftp://")):
                audit.issue("resources", "EXTERNAL_REFERENCE", relative, value)
                continue
            cleaned = value.split("#", 1)[0].split("?", 1)[0]
            if not cleaned:
                continue
            # HTML and JS image strings are resolved against the document base
            # web/index.html; CSS in this project is also rooted at web/.
            target_rel = "web/" + cleaned if not cleaned.startswith("web/") else cleaned
            parts = []
            for part in target_rel.split("/"):
                if part in ("", "."):
                    continue
                if part == "..":
                    if not parts:
                        parts = None
                        break
                    parts.pop()
                else:
                    parts.append(part)
            normalized = "/".join(parts) if parts is not None else ""
            if not normalized:
                audit.issue("resources", "REFERENCE_ESCAPES_ROOT",
                            relative, value)
                continue
            if _resolve_resource(root, asset_base, normalized) is None:
                code = "WEB_IMAGE_MISSING" if (
                    kind == "js-image"
                    or normalized.lower().endswith(tuple(IMAGE_SUFFIXES))
                ) else "WEB_REFERENCE_MISSING"
                audit.issue("resources", code, relative,
                            f"{value} -> {normalized}")
            if kind in ("html", "js-image") and normalized.lower().endswith(
                    tuple(IMAGE_SUFFIXES)):
                references.append(normalized)
    entry = Path(root) / ENTRY_PATH
    if not entry.is_file():
        audit.issue("resources", "ENTRY_MISSING", ENTRY_PATH)
    css = Path(root) / CSS_PATH
    if not css.is_file():
        audit.issue("resources", "PAPER_CSS_MISSING", CSS_PATH)
    return references


def _check_assets(root, tables, audit, overrides=None):
    asset_base = _asset_base(root)
    try:
        manifest = _read_json(root, MANIFEST_PATH, overrides)
    except ContractDefect as exc:
        audit.issue("resources", exc.code, exc.path, exc.detail)
        return
    if not isinstance(manifest, dict) or set(manifest) != set(ASSET_ZONES):
        audit.issue("resources", "ASSET_ZONES_CHANGED", MANIFEST_PATH)
        return
    places = set()
    persons = set()
    artworks = set()
    try:
        if isinstance(tables.get("places"), dict):
            places = {
                row["place_id"]
                for row in _rows(tables["places"], "places", JSON_FILES["places"])
            }
        if isinstance(tables.get("atlas"), dict):
            places.update(
                row["place_id"]
                for row in tables["atlas"].get("outputs", {}).get("places", [])
                if isinstance(row, dict) and "place_id" in row
            )
        if isinstance(tables.get("persons"), dict):
            persons = {
                row["person_id"]
                for row in _rows(tables["persons"], "persons", JSON_FILES["persons"])
            }
        if isinstance(tables.get("artworks"), dict):
            artworks = {
                row["artwork_id"]
                for row in _rows(tables["artworks"], "artworks", JSON_FILES["artworks"])
            }
    except (KeyError, ContractDefect):
        pass
    allowed_objects = {
        "maps": places,
        "landscapes": places | artworks,
        "portraits": persons,
        "thumbnails": artworks,
        "artworks": artworks,
        "avatar": persons,
    }
    try:
        import PIL.Image
        image_available = True
    except ImportError:
        image_available = False
        audit.issue("resources", "PIL_UNAVAILABLE", MANIFEST_PATH)

    seen_ids = set()
    seen_paths = set()
    for zone in ASSET_ZONES:
        records = manifest.get(zone)
        if not isinstance(records, list):
            audit.issue("resources", "ASSET_ZONE_NOT_LIST", MANIFEST_PATH, zone)
            continue
        for record in records:
            if not isinstance(record, dict):
                audit.issue("resources", "ASSET_RECORD_INVALID",
                            MANIFEST_PATH, zone)
                continue
            if set(record) != ASSET_FIELDS:
                audit.issue("resources", "ASSET_FIELDS_INVALID",
                            MANIFEST_PATH, f"{zone}:{record.get('asset_id')}")
            asset_id = record.get("asset_id")
            if not isinstance(asset_id, str) or not asset_id:
                audit.issue("resources", "ASSET_ID_INVALID", MANIFEST_PATH, zone)
            elif asset_id in seen_ids:
                audit.issue("dead_data", "DUPLICATE_ASSET_ID",
                            MANIFEST_PATH, asset_id)
            else:
                seen_ids.add(asset_id)
            relative = record.get("path")
            valid_path = isinstance(relative, str) and bool(relative)
            if valid_path:
                pure_parts = relative.split("/")
                valid_path = (
                    "\\" not in relative
                    and not relative.startswith("/")
                    and ":" not in relative
                    and "?" not in relative and "#" not in relative
                    and all(part and part not in (".", "..")
                            for part in pure_parts)
                    and len(pure_parts) >= 3
                    and pure_parts[0] == "assets"
                    and pure_parts[1] == zone
                    and Path(relative).suffix.lower() in IMAGE_SUFFIXES
                )
            if not valid_path:
                audit.issue("resources", "ASSET_PATH_INVALID",
                            MANIFEST_PATH, str(relative))
                continue
            if relative in seen_paths:
                audit.issue("dead_data", "DUPLICATE_ASSET_PATH",
                            MANIFEST_PATH, relative)
            seen_paths.add(relative)
            if record.get("kind") != zone:
                audit.issue("resources", "ASSET_KIND_MISMATCH",
                            MANIFEST_PATH, asset_id)
            object_id = record.get("object_id")
            if not isinstance(object_id, str) or not object_id \
                    or object_id not in allowed_objects[zone]:
                audit.issue("resources", "ASSET_OBJECT_MISSING",
                            MANIFEST_PATH, f"{asset_id}:{object_id}")
            if not isinstance(record.get("source"), str) \
                    or not record.get("source", "").strip():
                audit.issue("resources", "ASSET_SOURCE_MISSING",
                            MANIFEST_PATH, str(asset_id))
            rights = record.get("rights")
            if not isinstance(rights, str) or not rights.strip() \
                    or rights.strip().lower() in UNVERIFIED_RIGHTS:
                audit.issue("resources", "ASSET_RIGHTS_UNVERIFIED",
                            MANIFEST_PATH, f"{asset_id}:{rights}")
            if record.get("status") != "ok":
                audit.issue("resources", "ASSET_STATUS_NOT_OK",
                            MANIFEST_PATH, f"{asset_id}:{record.get('status')}")
            resolved = _resolve_resource(root, asset_base, relative)
            if resolved is None:
                audit.issue("resources", "ASSET_FILE_MISSING",
                            MANIFEST_PATH, relative)
                continue
            if image_available:
                try:
                    suffix = Path(relative).suffix.lower()
                    expected_format = EXPECTED_FORMATS[suffix]
                    stat = resolved.stat()
                    width, height, image_format = _decode_image_cached(
                        str(resolved.resolve()), stat.st_mtime_ns, stat.st_size
                    )
                    if image_format != expected_format:
                        audit.issue("resources", "ASSET_FORMAT_MISMATCH",
                                    relative, f"{image_format} != {expected_format}")
                    if width <= 0 or height <= 0:
                        audit.issue("resources", "ASSET_SIZE_INVALID",
                                    relative, f"{width}x{height}")
                    if record.get("width") != width                             or record.get("height") != height:
                        audit.issue("resources", "ASSET_SIZE_MISMATCH",
                                    relative,
                                    f"{(record.get('width'), record.get('height'))}"
                                    f" != {(width, height)}")
                except Exception as exc:
                    audit.issue("resources", "ASSET_DECODE_FAILED",
                                relative, str(exc))

    # Every local image under a zone directory must be registered.
    base = Path(asset_base)
    disk_images = set()
    for zone in ASSET_ZONES:
        zone_dir = base / "assets" / zone
        if not zone_dir.is_dir():
            continue
        for path in zone_dir.rglob("*"):
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                disk_images.add(
                    f"assets/{zone}/{path.relative_to(zone_dir).as_posix()}"
                )
    missing_registration = sorted(disk_images - seen_paths)
    missing_disk = sorted(seen_paths - disk_images)
    if missing_registration:
        audit.issue("dead_data", "UNREGISTERED_LOCAL_IMAGE",
                    MANIFEST_PATH, str(missing_registration[:5]))
    if missing_disk:
        audit.issue("dead_data", "REGISTERED_IMAGE_NOT_ON_DISK",
                    MANIFEST_PATH, str(missing_disk[:5]))

    # Artwork and atlas work asset references, when present, must resolve.
    for key, list_name, field in (
            ("artworks", "artworks", "asset_ids"),
            ("atlas", "works", "asset_ids")):
        table = tables.get(key)
        if not isinstance(table, dict):
            continue
        rows = (
            table.get("outputs", {}).get(list_name)
            if key == "atlas" else
            table.get("outputs", {}).get(list_name)
        )
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            ids = row.get(field, [])
            if not isinstance(ids, list):
                audit.issue("resources", "WORK_ASSET_LIST_INVALID",
                            JSON_FILES[key], str(row.get("artwork_id")))
                continue
            for asset_id in ids:
                if asset_id not in seen_ids:
                    audit.issue("resources", "WORK_ASSET_MISSING",
                                JSON_FILES[key],
                                f"{row.get('artwork_id')}:{asset_id}")


def _check_js_and_views(tables, audit, overrides, root):
    for key, (symbol, relative) in JS_FILES.items():
        source = tables.get(key)
        try:
            payload = _parse_js(root, relative, symbol, overrides)
            _require(payload == source, "JS_PAYLOAD_MISMATCH",
                     relative, JSON_FILES[key])
        except ContractDefect as exc:
            audit.issue("batch", exc.code, exc.path, exc.detail)
    try:
        views = _read_json(root, VIEWS_PATH, overrides)
        _require(isinstance(views, dict) and set(views) == {"version", "views"},
                 "VIEWS_KEYS_CHANGED", VIEWS_PATH)
        views_body = views["views"]
        _require(isinstance(views_body, dict)
                 and set(views_body) == set(JS_FILES), "VIEWS_SIX_VIEWS_REQUIRED",
                 VIEWS_PATH)
        for key in JS_FILES:
            _require(views_body[key] == tables.get(key),
                     "VIEWS_PAYLOAD_MISMATCH", VIEWS_PATH, key)
        versions = []
        for key in ("overview", "labels", "brush"):
            table = tables.get(key)
            if isinstance(table, dict):
                version = table.get("meta", {}).get("version")
                if isinstance(version, str) and version:
                    versions.append(version)
        if versions:
            _require(len(set(versions)) == 1, "DISPLAY_VERSION_MISMATCH",
                     VIEWS_PATH, ",".join(versions))
            _require(views.get("version") == versions[0],
                     "VIEWS_VERSION_MISMATCH", VIEWS_PATH)
        atlas = tables.get("atlas")
        events = tables.get("events")
        if isinstance(atlas, dict) and isinstance(events, dict):
            _require(atlas.get("provenance") == events.get("provenance"),
                     "ATLAS_PROVENANCE_MISMATCH", JSON_FILES["atlas"])
    except (ContractDefect, KeyError, TypeError) as exc:
        audit.issue("batch", getattr(exc, "code", "VIEWS_INVALID"),
                    getattr(exc, "path", VIEWS_PATH), str(exc))


def check_contracts(root=ROOT, overrides=None):
    """Audit AC-27 and return a report with zero-deviation counts and issues."""
    root = Path(root)
    audit = _Audit()
    tables = {}
    for key, relative in JSON_FILES.items():
        try:
            tables[key] = _read_json(root, relative, overrides)
        except ContractDefect as exc:
            audit.issue("batch", exc.code, exc.path, exc.detail)
    text_values = {}
    for relative in TWO_TXT:
        try:
            text_values[relative] = _read_text(root, relative, overrides)
        except ContractDefect as exc:
            audit.issue("quotes", exc.code, exc.path, exc.detail)
    try:
        tables["paragraphs"] = _read_json(
            root, "data/paragraphs.json", overrides
        )
    except ContractDefect as exc:
        audit.issue("quotes", exc.code, exc.path, exc.detail)

    _check_batch_tables(root, tables, audit, overrides)
    _check_metrics(tables, audit)
    _check_persons_and_river(tables, audit, root, overrides)
    _check_journey(tables, audit)
    _check_quotes(tables, text_values, audit)
    asset_base = _asset_base(root)
    _check_web_resources(root, asset_base, audit, overrides)
    _check_assets(root, tables, audit, overrides)
    _check_js_and_views(tables, audit, overrides, root)

    issues = audit.issues
    first_error = None
    if issues:
        first = issues[0]
        first_error = (
            f"{first['code']}: {first['path']}"
            + (f": {first['detail']}" if first["detail"] else "")
        )
    counts = dict(audit.counts)
    counts["total"] = len(issues)
    report = {
        "schema": "contracts-v1",
        "root": str(root),
        "evaluated": True,
        "passed": not issues,
        "counts": counts,
        "issues": issues,
        "first_error": first_error,
        "summary": {
            "json_files": len(JSON_FILES),
            "js_files": sum(
                1 for _ in JS_FILES
            ),
            "txt_files": len(TWO_TXT),
            "years": 91,
            "interactions": len(
                tables.get("interactions", {}).get("outputs", {}).get(
                    "interactions", []
                )
            ) if isinstance(tables.get("interactions"), dict) else 0,
            "river_persons": len(
                tables.get("river", {}).get("persons", [])
            ) if isinstance(tables.get("river"), dict) else 0,
            "quotes": len(
                tables.get("brush", {}).get("quotes", [])
            ) if isinstance(tables.get("brush"), dict) else 0,
            "assets": 0,
        },
    }
    try:
        manifest = _read_json(root, MANIFEST_PATH, overrides)
        report["summary"]["assets"] = sum(
            len(manifest.get(zone, [])) for zone in ASSET_ZONES
            if isinstance(manifest, dict) and isinstance(
                manifest.get(zone), list
            )
        )
    except ContractDefect:
        report["summary"]["assets"] = 0
    return report


def assert_contracts(root=ROOT, overrides=None):
    """Raise AssertionError with the first defect unless AC-27 is clean."""
    report = check_contracts(root, overrides=overrides)
    if not report["passed"]:
        raise AssertionError(report["first_error"] or "CONTRACTS_FAILED")
    return report


__all__ = [
    "ASSET_ZONES",
    "CIRCLES",
    "JS_FILES",
    "JSON_FILES",
    "TWO_TXT",
    "assert_contracts",
    "check_contracts",
]
