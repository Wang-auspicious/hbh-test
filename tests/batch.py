"""Candidate locking and selective acceptance scheduling for Task 1.9.8."""

import sys

sys.dont_write_bytecode = True

import argparse
from copy import deepcopy
import importlib.util
import inspect
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from audit import delivery as _delivery

DeliveryValidationError = _delivery.DeliveryValidationError
assert_results = _delivery.assert_results
entry_digest = _delivery.entry_digest
lock_candidate = _delivery.lock_candidate


def delivery(root=ROOT, manifest=None, registered=None, results_path=None):
    """A.delivery: verify the C5 candidate, five deliverables and traceability."""
    return _delivery.delivery(root, manifest, registered, results_path)


def results(registry=None, registered=None, *, root=ROOT, lock=None,
            candidate=None, stage="C5", version="1.0.0", lock_digest=None,
            selected=("failed", "missing", "stale")):
    """A.results: validate actual registered results and select reruns."""
    return _delivery.results(
        registry=registry,
        registered=registered,
        root=root,
        lock=lock,
        candidate=candidate,
        stage=stage,
        version=version,
        lock_digest=lock_digest,
        selected=selected,
    )


def _normalize_outcome(outcome, entry, lock):
    if isinstance(outcome, dict):
        status = outcome.get("status")
        if status is None:
            status = "passed" if outcome.get("passed") is True else "failed"
        record = deepcopy(outcome)
    elif isinstance(outcome, str):
        status = outcome
        record = {}
    elif outcome is True:
        status = "passed"
        record = {}
    else:
        status = "failed"
        record = {}
    if status not in _delivery.STATUSES:
        status = "failed"
    record["check_id"] = entry["check_id"]
    record["status"] = status
    record["candidate"] = lock["candidate"]
    record["version"] = lock["version"]
    record["owner"] = entry["owner"]
    record["function"] = entry["function"]
    record["entry_digest"] = entry_digest(entry)
    if "@" in entry["check_id"]:
        record["viewport"] = entry["check_id"].rsplit("@", 1)[1]
    if status == "passed":
        record["passed"] = True
        record.setdefault("issues", [])
    elif status == "failed":
        record["passed"] = False
        record.setdefault("issues", [{
            "code": "CHECK_FAILED",
            "detail": entry["check_id"],
        }])
    else:
        record["passed"] = False
        record.setdefault("issues", [{
            "code": f"CHECK_{status.upper()}",
            "detail": entry["check_id"],
        }])
    return record


def _write_registered(path, document):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(document, ensure_ascii=False, sort_keys=True,
                      allow_nan=False, separators=(",", ":"))
    path.write_bytes((text + "\n").encode("utf-8"))


def run_candidate(manifest, selected=("failed", "missing", "stale"), *,
                  registry=None, root=ROOT, registered=None,
                  results_path=None, executor=None, write_results=None):
    """Lock one concrete candidate and run only failed/missing/stale checks."""
    root = Path(root).resolve()
    lock = _delivery.lock_candidate(manifest, root)
    initial = _delivery.results(
        registry=registry,
        registered=registered,
        root=root,
        lock=lock,
        selected=selected,
    )
    root_result_path = Path(results_path) if results_path is not None else (
        root / "tests" / "results" / lock["candidate"] / "registered.json"
    )
    if not root_result_path.is_absolute():
        root_result_path = root / root_result_path
    records = deepcopy(initial["records"])
    executed = []
    if executor is not None:
        for check_id in initial["selected"]:
            entry = initial["entries"][check_id]
            outcome = executor(entry, lock)
            record = _normalize_outcome(outcome, entry, lock)
            records[check_id] = record
            executed.append({
                "check_id": check_id,
                "status": record["status"],
            })
    document = {
        "schema_version": 1,
        "candidate": lock["candidate"],
        "stage": lock["stage"],
        "version": lock["version"],
        "lock_digest": lock["lock_digest"],
        "registry_digest": initial["registry_digest"],
        "checks": records,
    }
    if records:
        document["layers"] = {
            layer: deepcopy(payload)
            for layer, payload in initial["layers"].items()
        }
    else:
        document["layers"] = {
            layer: {"checks": [], "passed": False}
            for layer in _delivery.LAYERS
        }
    if executor is not None:
        final = _delivery.results(
            registry=initial["registry"],
            registered=document,
            root=root,
            lock=lock,
            selected=selected,
        )
    else:
        final = initial
    should_write = (executor is not None) if write_results is None else write_results
    if should_write:
        layers = {
            layer: deepcopy(final["layers"][layer])
            for layer in _delivery.LAYERS
        }
        document["layers"] = layers
        document["checks"] = final["records"]
        _write_registered(root_result_path, document)
        final["result_path"] = str(root_result_path)
    final["lock"] = _delivery._public_lock(lock)
    final["executed"] = executed
    final["scheduled"] = list(initial["selected"])
    final["reused"] = list(initial["reused"])
    return final


def _default_executor(entry, lock):
    """Invoke one registered function with optional root/lock context."""
    module_name, _, symbol = entry["function"].partition(":")
    if not symbol:
        return {"status": "blocked", "reason": "missing function symbol"}
    module_path = ROOT / module_name
    if not module_path.is_file():
        return {"status": "blocked", "reason": f"missing module {module_name}"}
    unique = f"_hbh_batch_{abs(hash(str(module_path)))}"
    spec = importlib.util.spec_from_file_location(unique, module_path)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
        target = module
        for part in symbol.split("."):
            target = getattr(target, part)
        signature = inspect.signature(target)
        kwargs = {}
        for name, parameter in signature.parameters.items():
            if parameter.kind in (parameter.VAR_POSITIONAL,
                                  parameter.VAR_KEYWORD):
                continue
            if name == "root":
                kwargs[name] = Path(lock["candidate_root"])
            elif name in ("manifest", "candidate_manifest"):
                kwargs[name] = lock["manifest_path"]
        outcome = target(**kwargs)
        if isinstance(outcome, dict) and "passed" in outcome:
            return {
                "status": "passed" if outcome["passed"] is True else "failed",
                "evidence": outcome,
            }
        return {"status": "passed", "evidence": outcome}
    except AssertionError as error:
        return {
            "status": "failed",
            "issues": [{
                "code": getattr(error, "code", "ASSERTION"),
                "detail": str(error),
            }],
        }
    except Exception as error:
        return {
            "status": "blocked",
            "issues": [{
                "code": type(error).__name__,
                "detail": str(error),
            }],
        }


def _create_process_flags():
    if sys.platform == "win32":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", default="checkpoints/C5/current/manifest.json")
    parser.add_argument("--registry", default="tests/registry.json")
    parser.add_argument("--select", default="failed,missing,stale")
    parser.add_argument("--background", action="store_true")
    args = parser.parse_args(argv)
    if args.background:
        command = [
            sys.executable, "-m", "tests.batch",
            "--candidate", args.candidate,
            "--registry", args.registry,
            "--select", args.select,
        ]
        process = subprocess.Popen(
            command,
            cwd=str(ROOT),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_create_process_flags(),
        )
        print(json.dumps({
            "background": True,
            "pid": process.pid,
            "candidate": args.candidate,
            "select": args.select,
        }, ensure_ascii=False, sort_keys=True))
        return 0
    report = run_candidate(
        args.candidate,
        selected=args.select,
        registry=args.registry,
        root=ROOT,
        executor=_default_executor,
        write_results=True,
    )
    print(json.dumps({
        "candidate": report["candidate"],
        "passed": report["passed"],
        "selected": report["scheduled"],
        "executed": report["executed"],
        "reused": report["reused"],
        "failed": report["failed"],
        "missing": report["missing"],
        "stale": report["stale"],
        "blocked": report["blocked"],
        "physical_pending": report["physical_pending"],
        "first_error": report["first_error"],
        "result": report.get("result_path"),
    }, ensure_ascii=False, sort_keys=True))
    return 0 if report["passed"] else 1


__all__ = [
    "DeliveryValidationError",
    "assert_results",
    "delivery",
    "entry_digest",
    "lock_candidate",
    "results",
    "run_candidate",
]


if __name__ == "__main__":
    raise SystemExit(main())
