"""Task 1.7.7：合并六源展示 JSON 并落盘六份外置展示脚本。"""

import json
from pathlib import Path
import sys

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


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _load_json(path):
    raw = Path(path).read_bytes()
    _require(not raw.startswith(b"\xef\xbb\xbf"), f"BOM not allowed: {path}")
    text = raw.decode("utf-8")
    _require("\ufffd" not in text and "??" not in text,
             f"invalid replacement or question marks: {path}")

    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            _require(key not in result, f"duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(text, object_pairs_hook=unique_keys)


def _dump(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    )


def _view_version(sources):
    versions = []
    for key in ("overview", "labels", "brush"):
        meta = sources[key].get("meta")
        _require(isinstance(meta, dict), f"missing meta: {key}")
        version = meta.get("version")
        _require(isinstance(version, str) and version, f"missing version: {key}")
        versions.append(version)
    _require(len(set(versions)) == 1, "view versions disagree")
    atlas = sources["atlas"]
    provenance = atlas.get("provenance")
    _require(isinstance(provenance, dict), "missing atlas provenance")
    for field in ("document_id", "layout_id", "source", "converter", "offsets"):
        value = provenance.get(field)
        _require(isinstance(value, str) and value,
                 f"missing atlas provenance field: {field}")
    return versions[0]


def _render_js(symbol, payload):
    return f"globalThis.{symbol} = {_dump(payload)};\n"


def build_views(root=ROOT):
    """Read the six source JSON files and write web/data/views.json."""
    root = Path(root)
    sources = {}
    for key, relative in SOURCES.items():
        target = root / relative
        _require(target.is_file(), f"missing source view: {relative}")
        sources[key] = _load_json(target)
    version = _view_version(sources)
    bundle = {
        "version": version,
        "views": {key: sources[key] for key in SOURCES},
    }
    destination = root / VIEWS_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes((_dump(bundle) + "\n").encode("utf-8"))
    return {
        "path": VIEWS_PATH,
        "version": version,
        "views": list(SOURCES),
        "counts": {key: len(sources[key]) if isinstance(sources[key], dict) else 0
                   for key in SOURCES},
    }


def materialize_views(root=ROOT):
    """Read views.json and write the six external display scripts."""
    root = Path(root)
    views_file = root / VIEWS_PATH
    _require(views_file.is_file(), f"missing built views: {VIEWS_PATH}")
    bundle = _load_json(views_file)
    _require(isinstance(bundle, dict), "views bundle must be an object")
    _require(set(bundle) == {"version", "views"}, "views bundle keys changed")
    _require(isinstance(bundle["version"], str) and bundle["version"],
             "views bundle version missing")
    views = bundle["views"]
    _require(isinstance(views, dict) and set(views) == set(SOURCES),
             "views bundle must contain six views")
    written = []
    for key in SOURCES:
        symbol, relative = JS_OUTPUTS[key]
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        content = _render_js(symbol, views[key])
        target.write_bytes(content.encode("utf-8"))
        written.append(relative)
    return written


def main():
    built = build_views(ROOT)
    files = materialize_views(ROOT)
    print(json.dumps({
        "views": built["path"],
        "version": built["version"],
        "files": files,
    }, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
