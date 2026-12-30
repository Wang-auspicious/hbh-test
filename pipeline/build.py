"""Isolated archives and copy-on-write projections. Readers pin one returned root."""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from hashlib import file_digest
import json
import os
from pathlib import Path
from uuid import uuid4

from audit.gates import STAGES, gates, local, require
from pipeline.environment import ROOT, read_text, write_text


@dataclass(frozen=True)
class BuildManifest:
    store: str
    stage: str
    version: str
    candidate: str
    digest: str

    @property
    def root(self):
        require(len(self.candidate) == 32 and all(c in "0123456789abcdef" for c in self.candidate),
                "invalid candidate")
        return _store(self.store) / "candidates" / self.candidate


def _store(name):
    path = Path(name)
    require(path.parts and (path.parts[0] == "checkpoints" or
            path.parts[0].startswith(".checkpoint-test-")), "invalid checkpoint store")
    return local(path)


def _stage_store(stage, store):
    require(stage == "cp-1.1.3" or stage in STAGES, "unknown checkpoint")
    path = _store(store)
    require(path == ROOT / "checkpoints" / stage or
            (stage == "cp-1.1.3" and path.parent == ROOT
             and path.name.startswith(".checkpoint-test-")), "wrong stage store")
    return path


def _json(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False)


def _hash(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _file(root, name):
    return local(root.relative_to(ROOT) / name)


def _inventory(names):
    groups = set()
    paths = set()
    for name in names:
        p = Path(name)
        require(len(p.parts) >= 2 and p.as_posix() == name and p not in paths
                and ".." not in p.parts and not p.anchor, "invalid output path")
        paths.add(p)
        groups.add(p.parts[0] if p.parts[:2] != ("web", "data") else "web/data")
    require({"data", "web/data"} <= groups and groups.intersection({"index", "indexes", "retrieval"}),
            "data, presentation and index required")


def build(stage, inputs, config) -> BuildManifest:
    """Consume (relative output, text or bytes) pairs against a predeclared digest map."""
    version = config["version"]
    require(isinstance(version, str) and version.strip(), "missing version")
    if stage != "cp-1.1.3":
        gates(stage, config.get("records", ()), version, config.get("verify"))
    expected = dict(config["required"])
    _inventory(expected)
    store = config.get("store", f"checkpoints/{stage}")
    store = Path(store).as_posix()
    candidate = uuid4().hex
    require(config["provenance"], "missing provenance")
    root = _file(_stage_store(stage, store), f"candidates/{candidate}")
    root.mkdir(parents=True)
    outputs = {}
    for name, content in inputs:
        require(name in expected and name not in outputs, "unexpected or duplicate output")
        path = _file(root, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            if isinstance(content, bytes) and path.suffix.lower() not in {
                    ".js", ".json", ".txt", ".tsv", ".csv", ".html", ".css", ".md"}:
                stream.write(content)
            else:
                write_text(stream, content.decode() if isinstance(content, bytes) else content)
        outputs[name] = _hash(path)
        require(outputs[name] == expected[name], f"wrong version: {name}")
    require(outputs == expected, "incomplete candidate")
    manifest = root / "manifest.json"
    write_text(manifest, _json(dict(candidate=candidate, stage=stage, version=version,
                                    outputs=outputs, counts={"files": len(outputs)},
                                    issues=[], provenance=config["provenance"])))
    return BuildManifest(store, stage, version, candidate, _hash(manifest))


def _validate(ref, root):
    manifest = _file(root, "manifest.json")
    require(_hash(manifest) == ref.digest, "manifest mismatch")
    doc = json.loads(read_text(manifest))
    require((doc["candidate"], doc["stage"], doc["version"]) ==
            (ref.candidate, ref.stage, ref.version), "candidate mismatch")
    outputs = doc["outputs"]
    _inventory(outputs)
    actual = set()
    for path in root.rglob("*"):
        local(path.relative_to(ROOT))
        if not path.is_dir():
            actual.add(path.relative_to(root).as_posix())
    require(actual == set(outputs) | {"manifest.json"}, "file set mismatch")
    for name, digest in outputs.items():
        require(_hash(_file(root, name)) == digest, f"digest mismatch: {name}")
    return actual


@contextmanager
def _locked(store):
    # OS byte locks are released even on abrupt process exit.
    with _file(store, "publish.lock").open("a+b") as lock:
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def _publish(store, ref):
    names = _validate(ref, ref.root)
    generation = uuid4().hex
    projection = _file(store, f"projections/{generation}")
    projection.mkdir(parents=True)
    for name in sorted(names):
        target = _file(projection, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(_file(ref.root, name).read_bytes())
    _validate(ref, projection)
    temp = store / f"{generation}.tmp"
    with temp.open("xb") as stream:
        write_text(stream, _json(dict(active=asdict(ref), projection=generation)))
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, _file(store, "active.json"))
    return projection


def activate(candidate, *, records=(), verify=None):
    store = _stage_store(candidate.stage, candidate.store)
    with _locked(store):
        if candidate.stage != "cp-1.1.3":
            gates(candidate.stage, records, candidate.version, verify)
        return _publish(store, candidate)


def restore(active):
    """Pass a store path on restart or a pinned manifest for explicit rollback."""
    if isinstance(active, BuildManifest):
        return activate(active)
    store = _store(active)
    with _locked(store):
        pointer = json.loads(read_text(_file(store, "active.json")))
        ref = BuildManifest(**pointer["active"])
        require(_stage_store(ref.stage, ref.store) == store, "foreign archive")
        return _publish(store, ref)
