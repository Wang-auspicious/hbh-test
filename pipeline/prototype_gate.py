"""AC-04: release the fifteen frontend cards only for the confirmed prototype.

The gate is read-only.  It verifies a user confirmation record against the
confirmed prototype bytes, the archived C3 data checkpoint and the current
same-batch workspace data.  It never creates, defaults or fills a user
confirmation.
"""

from hashlib import sha256
import json
from pathlib import Path

from audit import independent
from pipeline.environment import ROOT


CHANGE = Path("docs/changes/digital-huangbinhong")
PROTOTYPE_TARGET = CHANGE / "prototype/index.html"
PROTOTYPE = Path("prototype/index.html")
FRONTEND = tuple(f"1.7.{i}" for i in range(8, 23))
REQUIRED_BATCH = tuple(independent.BATCH_FILES)
C3_FLAGS = (
    "orthogonal5",
    "blind_review",
    "contracts",
    "original_evidence",
    "external_labels",
    "dirty_data_disclosed",
    "differences_resolved",
    "archive_verified",
)
RESOLVED_FEEDBACK = frozenset({"resolved", "final", "closed", "accepted"})


def require(condition, message):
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


def canonical_digest(value):
    return sha256(canonical_json(value).encode("utf-8")).hexdigest()


def manifest_digest(manifest):
    require(isinstance(manifest, dict), "C3 manifest required")
    return canonical_digest(manifest)


def batch_digest(outputs):
    require(isinstance(outputs, dict) and outputs, "C3 outputs missing")
    for relative, digest in outputs.items():
        require(
            isinstance(relative, str) and relative
            and isinstance(digest, str) and _valid_digest(digest),
            "invalid C3 output digest",
        )
    return canonical_digest(outputs)


def _valid_digest(value):
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(char in "0123456789abcdef" for char in value)
    )


def _safe_relative(root, relative, label):
    require(isinstance(relative, str) and relative, f"{label} path required")
    path = Path(relative)
    require(
        not path.anchor and ".." not in path.parts and path.as_posix() == relative,
        f"invalid {label} path",
    )
    target = Path(root) / path
    require(target.is_file(), f"{label} missing: {relative}")
    require(
        not target.is_symlink() and not target.is_junction(),
        f"{label} linked: {relative}",
    )
    require(
        target.resolve().is_relative_to(Path(root).resolve()),
        f"{label} escape: {relative}",
    )
    return target


def _read_json(path, label):
    raw = Path(path).read_bytes()
    require(not raw.startswith(b"\xef\xbb\xbf"), f"{label} BOM")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{label} encoding: {exc}") from exc
    require("\ufffd" not in text, f"{label} replacement character")

    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"{label} duplicate key: {key}")
            result[key] = value
        return result

    try:
        return json.loads(text, object_pairs_hook=unique_keys)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label} invalid JSON: {exc}") from exc


def _validate_feedback(confirmation):
    if "feedback" in confirmation:
        feedback = confirmation["feedback"]
        require(isinstance(feedback, (list, tuple)), "invalid feedback record")
        for item in feedback:
            require(isinstance(item, dict), "invalid feedback record")
            status = str(item.get("status") or "").strip().casefold()
            require(
                status in RESOLVED_FEEDBACK,
                f"unresolved feedback: {item.get('id', '?')}",
            )
    pending = confirmation.get("pending_feedback")
    require(not pending, "unresolved feedback")


def _validate_prototype(root, confirmation, prototype_path):
    relative = confirmation.get("path")
    allowed = {PROTOTYPE.as_posix(), PROTOTYPE_TARGET.as_posix()}
    if prototype_path is not None:
        requested = Path(prototype_path).as_posix()
        require(requested in allowed, "invalid prototype path")
        require(relative == requested, "prototype path mismatch")
    else:
        require(relative in allowed, "prototype path")
    target = _safe_relative(root, relative, "prototype")
    raw = target.read_bytes()
    require(bool(raw), "prototype empty")
    require(not raw.startswith(b"\xef\xbb\xbf"), "prototype BOM")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"prototype encoding: {exc}") from exc
    require("\ufffd" not in text, "prototype replacement character")
    digest = sha256(raw).hexdigest()
    require(
        confirmation.get("digest") == digest
        and confirmation.get("version") == digest,
        "prototype mismatch",
    )
    return digest, text


def _review_record(manifest):
    review = manifest.get("review", manifest)
    require(isinstance(review, dict), "C3 review missing")
    author = str(review.get("author") or "").strip().casefold()
    reviewer = str(review.get("reviewer") or "").strip().casefold()
    require(
        author and reviewer and author != reviewer,
        "independent reviewer required",
    )
    require(review.get("passed") is True, "C3 verification not passed")
    for flag in C3_FLAGS:
        require(review.get(flag) is True, f"C3 flag missing: {flag}")


def _load_manifest(checkpoint_root, checkpoint_manifest):
    if checkpoint_manifest is not None:
        require(isinstance(checkpoint_manifest, dict), "C3 manifest required")
        require(checkpoint_root is not None, "C3 checkpoint required")
        return checkpoint_manifest
    require(checkpoint_root is not None, "C3 checkpoint required")
    root = Path(checkpoint_root)
    require(root.is_dir(), "C3 checkpoint missing")
    manifest_path = root / "manifest.json"
    require(manifest_path.is_file(), "C3 checkpoint manifest missing")
    manifest = _read_json(manifest_path, "C3 manifest")
    require(isinstance(manifest, dict), "C3 manifest required")
    return manifest


def validate_c3_checkpoint(checkpoint_root, manifest, workspace_root):
    """Verify an archived C3 checkpoint is complete and matches the workspace batch."""
    require(isinstance(manifest, dict), "C3 manifest required")
    require(manifest.get("stage") == "C3", "C3 checkpoint required")
    require(
        isinstance(manifest.get("version"), str) and manifest["version"],
        "C3 version missing",
    )
    require(not manifest.get("issues"), "C3 checkpoint has issues")
    _review_record(manifest)
    outputs = manifest.get("outputs")
    require(isinstance(outputs, dict) and outputs, "C3 outputs missing")
    batch_digest(outputs)
    for relative in outputs:
        path = Path(relative)
        require(
            not path.anchor and ".." not in path.parts
            and path.as_posix() == relative,
            "invalid C3 output path",
        )
    missing = [relative for relative in REQUIRED_BATCH if relative not in outputs]
    if missing:
        raise ValueError(f"C3 batch incomplete: {missing[0]}")

    checkpoint = Path(checkpoint_root)
    workspace = Path(workspace_root)
    require(checkpoint.is_dir(), "C3 checkpoint missing")
    require(workspace.is_dir(), "workspace missing")
    overview = _read_json(
        _safe_relative(checkpoint, "data/overview.json", "C3 batch file"),
        "C3 data overview",
    )
    meta = overview.get("meta") if isinstance(overview, dict) else None
    version = meta.get("version") if isinstance(meta, dict) else None
    require(isinstance(version, str) and version, "C3 batch version missing")
    require(manifest["version"] == version, "C3 version mismatch")

    same_root = checkpoint.resolve() == workspace.resolve()
    if same_root:
        for relative, expected in outputs.items():
            target = _safe_relative(workspace, relative, "batch file")
            actual = sha256(target.read_bytes()).hexdigest()
            require(actual == expected, f"digest mismatch: {relative}")
    else:
        for relative, expected in outputs.items():
            target = _safe_relative(checkpoint, relative, "C3 batch file")
            actual = sha256(target.read_bytes()).hexdigest()
            require(actual == expected, f"digest mismatch: {relative}")
        for relative in REQUIRED_BATCH:
            target = _safe_relative(workspace, relative, "workspace batch file")
            actual = sha256(target.read_bytes()).hexdigest()
            require(actual == outputs[relative], f"same-batch mismatch: {relative}")
    return manifest_digest(manifest), batch_digest(outputs), outputs


def require_confirmation(
    card,
    confirmation,
    *,
    root=ROOT,
    checkpoint_root=None,
    checkpoint_manifest=None,
    prototype_path=None,
):
    """Return True only when ``card`` is released by a same-version confirmation.

    ``card`` must be one of the fifteen frontend cards 1.7.8 through 1.7.22.
    The confirmation record must name the user, be final, resolve all feedback,
    bind the current prototype digest/version and bind the archived C3
    checkpoint's manifest and same-batch data digest.
    """
    require(isinstance(card, str) and card in FRONTEND,
            f"not a frontend card: {card}")
    require(isinstance(confirmation, dict),
            "explicit user confirmation required")
    require(
        confirmation.get("actor") == "user"
        and confirmation.get("final") is True,
        "explicit user confirmation required",
    )
    _validate_feedback(confirmation)
    binding = confirmation.get("c3")
    require(isinstance(binding, dict), "C3 checkpoint required")
    require(binding.get("stage") == "C3", "C3 checkpoint required")

    workspace = Path(root)
    _, prototype_text = _validate_prototype(
        workspace, confirmation, prototype_path
    )
    if checkpoint_root is None and checkpoint_manifest is None:
        checkpoint_root = workspace / "checkpoints" / "C3"
    manifest = _load_manifest(checkpoint_root, checkpoint_manifest)
    manifest_digest_value, batch_digest_value, outputs = (
        validate_c3_checkpoint(checkpoint_root, manifest, workspace)
    )
    require(binding.get("version") == manifest["version"],
            "C3 version mismatch")
    require(binding.get("manifest_digest") == manifest_digest_value,
            "C3 manifest mismatch")
    require(binding.get("batch_digest") == batch_digest_value,
            "C3 batch mismatch")
    for _, relative in independent.JS_OUTPUTS.values():
        require(relative in outputs, f"C3 batch missing display script: {relative}")
        require(Path(relative).name in prototype_text,
                f"prototype missing script: {relative}")
    return True


__all__ = [
    "C3_FLAGS",
    "FRONTEND",
    "PROTOTYPE",
    "PROTOTYPE_TARGET",
    "REQUIRED_BATCH",
    "batch_digest",
    "canonical_digest",
    "manifest_digest",
    "require_confirmation",
    "validate_c3_checkpoint",
]
