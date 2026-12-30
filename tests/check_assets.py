"""AC-03/27：独立校验六区本地素材清单、权利、对象关联与逐图真实解码。"""

from copy import deepcopy
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image

from scripts.build_assets import (
    ASSET_FIELDS,
    IMAGE_SUFFIXES,
    MANIFEST_PATH,
    UNVERIFIED_RIGHTS,
    ZONES,
    build_assets,
)

EXPECTED_FORMATS = {
    ".png": "PNG",
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".webp": "WEBP",
    ".gif": "GIF",
    ".bmp": "BMP",
    ".tif": "TIFF",
    ".tiff": "TIFF",
}
ZONE_OBJECT_KINDS = {
    "maps": ("place",),
    "landscapes": ("place", "artwork"),
    "portraits": ("person",),
    "thumbnails": ("artwork",),
    "artworks": ("artwork",),
    "avatar": ("person",),
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def read_json(path):
    path = Path(path)
    require(path.is_file(), f"缺少文件: {path}")
    raw = path.read_bytes()
    require(not raw.startswith(b"\xef\xbb\xbf"), f"禁止 BOM: {path}")
    text = raw.decode("utf-8")
    require("\ufffd" not in text, f"存在替换符: {path}")

    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"重复 JSON 键: {key}")
            result[key] = value
        return result

    return json.loads(text, object_pairs_hook=unique_keys)


def load_objects(root=ROOT):
    root = Path(root)

    def collect(relative, output_key, id_key):
        table = read_json(root / relative)
        outputs = table.get("outputs")
        require(isinstance(outputs, dict), f"上游表缺少 outputs: {relative}")
        rows = outputs.get(output_key)
        require(isinstance(rows, list), f"上游表缺少列表: {relative}/{output_key}")
        result = set()
        for row in rows:
            require(isinstance(row, dict), f"上游记录必须是对象: {relative}")
            value = row.get(id_key)
            require(isinstance(value, str) and value,
                    f"上游记录缺少主键 {id_key}: {relative}")
            result.add(value)
        return result

    places = collect("data/places.json", "places", "place_id")
    persons = collect("data/hbh_persons.json", "persons", "person_id")
    artworks = collect("data/artworks.json", "artworks", "artwork_id")
    atlas_path = root / "data/atlas.json"
    if atlas_path.is_file():
        atlas = read_json(atlas_path)
        rows = atlas.get("outputs", {}).get("places")
        if isinstance(rows, list):
            for row in rows:
                if isinstance(row, dict) and isinstance(row.get("place_id"), str):
                    places.add(row["place_id"])
    return {
        "place": places,
        "person": persons,
        "artwork": artworks,
    }


def validate_asset_path(relative, zone, root):
    root = Path(root)
    require(isinstance(relative, str) and relative, "素材路径必须是非空字符串")
    require("\\" not in relative, f"素材路径必须使用正斜杠: {relative}")
    require("://" not in relative, f"禁止外链素材: {relative}")
    require(not relative.startswith("/"), f"禁止绝对路径: {relative}")
    require(re.match(r"^[A-Za-z]:", relative) is None,
            f"禁止盘符绝对路径: {relative}")
    require("?" not in relative and "#" not in relative,
            f"素材路径禁止查询或片段: {relative}")
    raw_parts = relative.split("/")
    require(all(part and part not in (".", "..") for part in raw_parts),
            f"素材路径存在越界或空段: {relative}")
    pure = PurePosixPath(relative)
    require(len(pure.parts) >= 3 and pure.parts[0] == "assets"
            and pure.parts[1] == zone,
            f"素材路径不在 assets/{zone}/ 分区: {relative}")
    require(PurePosixPath(relative).suffix.lower() in IMAGE_SUFFIXES,
            f"素材扩展名不是本地图片: {relative}")
    full_path = root / relative
    require(full_path.is_file(), f"素材文件不存在: {relative}")
    resolved = full_path.resolve()
    zone_root = (root / "assets" / zone).resolve()
    require(zone_root in resolved.parents,
            f"素材真实路径越出分区目录: {relative}")
    return full_path


def decode_asset(path):
    path = Path(path)
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            image.load()
            width, height = image.size
            image_format = image.format
    except Exception as exc:
        raise AssertionError(f"图片解码失败: {path}: {exc}") from exc
    expected = EXPECTED_FORMATS[path.suffix.lower()]
    require(image_format == expected,
            f"图片解码格式与扩展名不符: {path}: {image_format}")
    require(width > 0 and height > 0, f"图片解码尺寸无效: {path}")
    return width, height


def validate_manifest(manifest, root=ROOT, objects=None):
    root = Path(root)
    if objects is None:
        objects = load_objects(root)
    require(isinstance(manifest, dict), "素材清单必须是对象")
    require(set(manifest) == set(ZONES),
            f"素材清单必须按六区组织: {sorted(ZONES)}")
    seen_assets = set()
    seen_paths = set()
    verified = 0
    for zone in ZONES:
        records = manifest[zone]
        require(isinstance(records, list), f"素材分区必须是列表: {zone}")
        allowed_objects = set()
        for kind in ZONE_OBJECT_KINDS[zone]:
            allowed_objects.update(objects[kind])
        for record in records:
            require(isinstance(record, dict), f"素材记录必须是对象: {zone}")
            require(set(record) == set(ASSET_FIELDS),
                    f"素材记录字段不完整: {zone}")
            require(record["kind"] == zone, f"素材 kind 与分区不符: {zone}")
            asset_id = record["asset_id"]
            require(isinstance(asset_id, str) and asset_id,
                    f"素材 asset_id 无效: {zone}")
            require(asset_id not in seen_assets, f"素材 asset_id 重复: {asset_id}")
            seen_assets.add(asset_id)
            relative = record["path"]
            require(isinstance(relative, str) and relative not in seen_paths,
                    f"素材路径重复: {relative}")
            seen_paths.add(relative)
            full_path = validate_asset_path(relative, zone, root)
            object_id = record["object_id"]
            require(isinstance(object_id, str) and object_id
                    and object_id in allowed_objects,
                    f"素材对象关联不存在: {asset_id} -> {object_id}")
            source = record["source"]
            require(isinstance(source, str) and source.strip(),
                    f"素材来源未登记: {asset_id}")
            rights = record["rights"]
            require(isinstance(rights, str) and rights.strip(),
                    f"素材权利未登记: {asset_id}")
            require(rights.strip().lower() not in UNVERIFIED_RIGHTS,
                    f"素材权利未明确: {asset_id}: {rights}")
            require(record["status"] == "ok",
                    f"素材登记状态未通过: {asset_id}: {record['status']}")
            width, height = decode_asset(full_path)
            require(record["width"] == width and record["height"] == height,
                    f"素材登记尺寸与解码不一致: {asset_id}")
            require(isinstance(record["width"], int)
                    and not isinstance(record["width"], bool)
                    and isinstance(record["height"], int)
                    and not isinstance(record["height"], bool),
                    f"素材尺寸必须是整数: {asset_id}")
            verified += 1

    disk_paths = set()
    assets_root = root / "assets"
    for zone in ZONES:
        zone_dir = assets_root / zone
        if not zone_dir.is_dir():
            continue
        for path in zone_dir.rglob("*"):
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                disk_paths.add(path.relative_to(root).as_posix())
    unregistered = sorted(disk_paths - seen_paths)
    missing = sorted(seen_paths - disk_paths)
    require(not unregistered, f"本地图片未纳入清单: {unregistered}")
    require(not missing, f"清单图片不在本地磁盘: {missing}")
    rate = 1.0 if verified == 0 else verified / float(verified)
    return {
        "total": len(seen_paths),
        "decoded": verified,
        "decode_rate": rate,
        "by_zone": {zone: len(manifest[zone]) for zone in ZONES},
    }


class AssetChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.objects = load_objects(ROOT)

    def test_real_manifest_paths_rights_objects_and_decode(self):
        manifest = read_json(ROOT / MANIFEST_PATH)
        summary = validate_manifest(manifest, ROOT, self.objects)
        self.assertEqual(summary["decode_rate"], 1.0)
        self.assertEqual(summary["decoded"], summary["total"])
        print("AC-03/27 assets:", summary["total"], "decode success:",
              summary["decode_rate"], "by_zone:", summary["by_zone"])

    def make_fixture(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        data_dir = root / "data"
        data_dir.mkdir(parents=True)
        fixtures = {
            "places.json": {
                "outputs": {"places": [{"place_id": "place:fixture"}]},
            },
            "hbh_persons.json": {
                "outputs": {"persons": [{"person_id": "person:fixture"}]},
            },
            "artworks.json": {
                "outputs": {"artworks": [{"artwork_id": "artwork:fixture"}]},
            },
        }
        for name, payload in fixtures.items():
            (data_dir / name).write_text(
                json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        object_by_zone = {
            "maps": "place:fixture",
            "landscapes": "artwork:fixture",
            "portraits": "person:fixture",
            "thumbnails": "artwork:fixture",
            "artworks": "artwork:fixture",
            "avatar": "person:fixture",
        }
        for zone in ZONES:
            zone_dir = root / "assets" / zone
            zone_dir.mkdir(parents=True)
            image_path = zone_dir / "sample.png"
            Image.new("RGB", (8, 6), (90, 70, 50)).save(image_path, format="PNG")
            sidecar = {
                "object_id": object_by_zone[zone],
                "source": "local-fixture",
                "rights": "project-original",
            }
            (zone_dir / "sample.png.json").write_text(
                json.dumps(sidecar, ensure_ascii=False), encoding="utf-8")
        manifest = build_assets(root)
        return root, manifest

    def test_build_and_validate_fixture_manifest(self):
        root, manifest = self.make_fixture()
        summary = validate_manifest(manifest, root)
        self.assertEqual(summary["total"], len(ZONES))
        self.assertEqual(summary["decoded"], len(ZONES))
        self.assertEqual(summary["decode_rate"], 1.0)
        reread = read_json(root / MANIFEST_PATH)
        self.assertEqual(reread, manifest)

    def test_mutated_external_path_is_rejected(self):
        root, manifest = self.make_fixture()
        bad = deepcopy(manifest)
        bad["maps"][0]["path"] = "https://example.invalid/map.png"
        with self.assertRaises(AssertionError):
            validate_manifest(bad, root)

    def test_mutated_object_association_is_rejected(self):
        root, manifest = self.make_fixture()
        bad = deepcopy(manifest)
        bad["portraits"][0]["object_id"] = "person:missing"
        with self.assertRaises(AssertionError):
            validate_manifest(bad, root)

    def test_mutated_rights_and_size_are_rejected(self):
        root, manifest = self.make_fixture()
        bad_rights = deepcopy(manifest)
        bad_rights["artworks"][0]["rights"] = "unverified"
        with self.assertRaises(AssertionError):
            validate_manifest(bad_rights, root)
        bad_size = deepcopy(manifest)
        bad_size["thumbnails"][0]["width"] += 1
        with self.assertRaises(AssertionError):
            validate_manifest(bad_size, root)

    def test_corrupt_image_decode_defect_is_rejected(self):
        root, manifest = self.make_fixture()
        target = root / manifest["avatar"][0]["path"]
        target.write_bytes(b"not-an-image")
        with self.assertRaises(AssertionError):
            validate_manifest(deepcopy(manifest), root)

    def test_unregistered_local_image_is_rejected(self):
        root, manifest = self.make_fixture()
        extra = root / "assets" / "maps" / "extra.png"
        Image.new("RGB", (4, 4), (1, 2, 3)).save(extra, format="PNG")
        with self.assertRaises(AssertionError):
            validate_manifest(manifest, root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
