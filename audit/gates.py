"""Validate ordered evidence supplied by the independent registry; never issue approvals."""
from hashlib import sha256
from pathlib import Path
import re

from pipeline.environment import ROOT, read_text


CHANGE = Path("docs/changes/digital-huangbinhong")
PROTOTYPE = CHANGE / "prototype/index.html"
STAGES = tuple(f"C{i}" for i in range(1, 7))
DATA = ("1.4.9", "layer1", "layer2", *(f"1.7.{i}" for i in range(1, 8)),
        "architecture", "1.5.5")
REVIEW = ("discussion", "open", "main-chat", "confirmation")
FRONTEND = tuple(f"1.7.{i}" for i in range(8, 23))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def local(path):
    path = Path(path)
    require(path.parts and not path.anchor and ".." not in path.parts and
            all(not p.endswith((" ", ".")) and ":" not in p and not Path(p).is_reserved()
                for p in path.parts), "invalid workspace path")
    target = ROOT
    for part in path.parts:
        target /= part
        require(not target.is_symlink() and not target.is_junction(), "linked workspace path")
    require(target.resolve().is_relative_to(ROOT), "workspace escape")
    return target


def check_spec():
    for name in ("proposal.md", "prd.md", "design.md", "tasks.md", "test.md",
                 "evidence.md", "specs/digital-huangbinhong/spec.md"):
        require(read_text(local(CHANGE / name)).strip(), name)
    cards = list(local(CHANGE / "tasks").glob("Task-*.md"))
    require(len(cards) == 74, "expected 74 task cards")
    tasks = read_text(local(CHANGE / "tasks.md"))
    for path in cards:
        card = read_text(local(path.relative_to(ROOT)))
        number = path.stem.removeprefix("Task-")
        require(re.search(rf"(?<![\d.]){re.escape(number)}(?!\d)", tasks)
                and re.search(r"目标文件：\s*\S+", card)
                and re.search(r"`[A-Za-z_]\w*", card.split("## 完成校验")[0])
                and re.search(r"(?m)^(python|node) .+", card)
                and "依赖：" in card, path.name)


def parallel(jobs, completed):
    occupied = set()
    for job in jobs:
        files = {local(p) for p in job["files"]}
        require(files and not job["compact"] and not occupied.intersection(files)
                and set(job["dependencies"]) <= set(completed), "unsafe parallel work")
        occupied.update(files)


def _independent(record):
    author = str(record.get("author") or "").strip().casefold()
    reviewer = str(record.get("reviewer") or "").strip().casefold()
    require(author and reviewer and author != reviewer, "independent reviewer required")


def _confirmation(record, digest):
    require(record.get("digest") == digest, "prototype mismatch")
    require(record.get("actor") == "user" and record.get("final") is True,
            "explicit user confirmation required")


def gates(stage, records, version, verify=None):
    """Check prerequisites for entering a stage/task, not completion of that task.

    verify(record) must authenticate the entire record against independent evidence.
    No trust provider is configured by default.
    """
    require(version and stage in (*STAGES, *FRONTEND, "1.6.1", "1.6.2", "1.6.3"),
            "unknown stage or missing version")
    order = ("C1", "C2", *DATA, "C3", *REVIEW, "C4", *FRONTEND, "C5", "C6")
    target = {"1.6.1": "discussion", "1.6.2": "discussion",
              "1.6.3": "confirmation"}.get(stage, stage)
    if target in FRONTEND:
        target = FRONTEND[0]  # Each frontend card depends directly on 1.6.3.
    needed = order[:order.index(target)]
    records = tuple(records)
    require(tuple(r["step"] for r in records) == needed, "missing or unordered prerequisites")
    for r in records:
        step = r["step"]
        require(r.get("status") == "passed" and r.get("version") == version
                and not r.get("skipped") and not r.get("fabricated"), step)
        if step in ("layer1", "layer2", "1.5.5", "C3", "C5"):
            _independent(r)
        if step in ("1.5.5", "C3"):
            for key in ("orthogonal5", "blind_review", "contracts", "original_evidence",
                        "external_labels", "dirty_data_disclosed", "differences_resolved",
                        "archive_verified"):
                require(r.get(key) is True, key)
        if step in REVIEW:
            require(r.get("path") == PROTOTYPE.as_posix(), "prototype path")
            digest = sha256(local(PROTOTYPE).read_bytes()).hexdigest()
            if step == "confirmation":
                _confirmation(r, digest)
            else:
                require(r.get("digest") == digest, "prototype mismatch")
        require(verify is not None and verify(r) is True, "unverified evidence")
    check_spec()
