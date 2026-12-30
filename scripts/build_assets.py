"""按六区登记本地图片及权利信息并生成 assets/manifest.json。

只登记磁盘上真实存在的本地图片，不生成素材、不补写来源或权利。
权利、来源和对象关联由图片同目录的 `<图片文件名>.json` 元数据提供。
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image

ZONES = ("maps", "landscapes", "portraits", "thumbnails", "artworks", "avatar")
IMAGE_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff",
}
ASSET_FIELDS = (
    "asset_id", "kind", "path", "object_id", "source", "rights",
    "width", "height", "status",
)
MANIFEST_PATH = "assets/manifest.json"
UNVERIFIED_RIGHTS = {
    "", "unknown", "unverified", "none", "n/a", "待定", "未定", "未授权",
}


def _read_sidecar(path):
    meta_path = path.with_name(path.name + ".json")
    if not meta_path.is_file():
        return {}
    raw = meta_path.read_bytes()
    text = raw.decode("utf-8-sig")
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError(f"素材元数据必须是对象: {meta_path}")
    return data


def _text_field(meta, key):
    value = meta.get(key, "")
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"素材元数据字段必须是字符串: {key}")
    return value.strip()


def decode_image(path):
    """真实完整解码图片并返回宽高和格式。"""
    path = Path(path)
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            image.load()
            width, height = image.size
            image_format = image.format
    except Exception as exc:
        raise ValueError(f"图片解码失败: {path}: {exc}") from exc
    if width <= 0 or height <= 0:
        raise ValueError(f"图片尺寸无效: {path}: {width}x{height}")
    return {"width": width, "height": height, "format": image_format}


def _sync_worktree_assets(root):
    """在 git worktree 中把主仓库素材同步到当前工作树（只读主仓库）。"""
    root = Path(root)
    git_marker = root / ".git"
    if not git_marker.is_file():
        return
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=str(root),
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return
    common_dir_text = completed.stdout.strip()
    if not common_dir_text:
        return
    common_dir = Path(common_dir_text)
    if not common_dir.is_absolute():
        common_dir = root / common_dir
    common_root = common_dir.resolve().parent
    for zone in ZONES:
        source_dir = common_root / "assets" / zone
        target_dir = root / "assets" / zone
        if not source_dir.is_dir():
            continue
        if source_dir.resolve() == target_dir.resolve():
            continue
        for source_path in sorted(source_dir.rglob("*")):
            if not source_path.is_file():
                continue
            suffix = source_path.suffix.lower()
            if suffix not in IMAGE_SUFFIXES and suffix != ".json":
                continue
            relative = source_path.relative_to(source_dir)
            target_path = target_dir / relative
            if target_path.is_file() and target_path.stat().st_size == source_path.stat().st_size:
                continue
            target_path.parent.mkdir(parents=True, exist_ok=True)
            if target_path.exists():
                target_path.unlink()
            try:
                os.link(source_path, target_path)
            except OSError:
                shutil.copy2(source_path, target_path)


def build_assets(root=ROOT):
    """扫描 assets/<六区>/ 下本地图片并生成清单。"""
    root = Path(root)
    _sync_worktree_assets(root)
    manifest = {zone: [] for zone in ZONES}
    assets_root = root / "assets"
    for zone in ZONES:
        zone_dir = assets_root / zone
        if not zone_dir.is_dir():
            continue
        image_paths = sorted(
            path for path in zone_dir.rglob("*")
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        )
        for image_path in image_paths:
            relative = image_path.relative_to(root).as_posix()
            meta = _read_sidecar(image_path)
            asset_id = f"{zone}:{image_path.relative_to(zone_dir).as_posix()}"
            object_id = _text_field(meta, "object_id")
            source = _text_field(meta, "source")
            rights = _text_field(meta, "rights")
            width = 0
            height = 0
            decode_failed = False
            try:
                decoded = decode_image(image_path)
                width = decoded["width"]
                height = decoded["height"]
            except ValueError:
                decode_failed = True
            if decode_failed:
                status = "decode_failed"
            elif not object_id:
                status = "object_missing"
            elif not source:
                status = "source_missing"
            elif rights.lower() in UNVERIFIED_RIGHTS:
                status = "rights_unverified"
            else:
                status = "ok"
            manifest[zone].append({
                "asset_id": asset_id,
                "kind": zone,
                "path": relative,
                "object_id": object_id,
                "source": source,
                "rights": rights,
                "width": width,
                "height": height,
                "status": status,
            })
    target = root / MANIFEST_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(
        manifest,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    ) + "\n"
    target.write_bytes(text.encode("utf-8"))
    return manifest


def main():
    manifest = build_assets(ROOT)
    counts = {zone: len(manifest[zone]) for zone in ZONES}
    print(json.dumps({
        "path": MANIFEST_PATH,
        "counts": counts,
        "total": sum(counts.values()),
    }, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
