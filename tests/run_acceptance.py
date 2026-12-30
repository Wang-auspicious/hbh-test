"""Task 1.10.1: the single registered acceptance batch entry point (AC-24)."""

import sys

sys.dont_write_bytecode = True

import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import batch
from audit import acceptance as acceptance_audit
from audit import delivery as delivery_audit

SELECTABLE = tuple(delivery_audit.SELECTABLE)
LAYERS = tuple(delivery_audit.LAYERS)
DEFAULT_CANDIDATE = "checkpoints/C5/current/manifest.json"
DEFAULT_REGISTRY = "tests/registry.json"
DEFAULT_SELECT = "failed,missing,stale"
SCRIPT_PATH = "tests/run_acceptance.py"
SAFE_RELATIVE = re.compile(r"^[^/\\:][^\\:]*$")

DeliveryValidationError = batch.DeliveryValidationError
AcceptanceValidationError = acceptance_audit.AcceptanceValidationError


def _require(condition, message, reason="INVALID_ARGUMENT"):
    if not condition:
        raise DeliveryValidationError(message, reason)


def validate_relative_path(value, label, root=ROOT):
    _require(isinstance(value, str) and value.strip(),
             f"invalid {label} path: {value!r}", "INVALID_PATH")
    pure = Path(value)
    _require(
        not pure.is_absolute()
        and ".." not in pure.parts
        and all(part not in ("", ".") for part in pure.parts)
        and SAFE_RELATIVE.match(value) is not None,
        f"{label} must be a project-relative path: {value!r}",
        "UNSAFE_PATH",
    )
    root_path = Path(root).resolve()
    target = (root_path / value).resolve()
    _require(target.is_relative_to(root_path),
             f"{label} escapes project root: {value!r}",
             "UNSAFE_PATH")
    return value


def normalize_selection(select):
    if isinstance(select, str):
        values = [item.strip() for item in select.split(",") if item.strip()]
    else:
        _require(isinstance(select, (list, tuple)),
                 f"invalid selection: {select!r}", "INVALID_SELECTION")
        values = [str(item).strip() for item in select if str(item).strip()]
    _require(
        bool(values) and all(value in SELECTABLE for value in values),
        f"selected statuses must be subset of {SELECTABLE}: {values!r}",
        "INVALID_SELECTION",
    )
    return ",".join(values)


def validate_arguments(candidate=DEFAULT_CANDIDATE, registry=DEFAULT_REGISTRY,
                       select=DEFAULT_SELECT, *, background=False, root=ROOT,
                       check_exists=True):
    candidate = validate_relative_path(candidate, "candidate", root)
    registry = validate_relative_path(registry, "registry", root)
    normalized_select = normalize_selection(select)
    _require(isinstance(background, bool),
             f"background must be boolean: {background!r}", "INVALID_ARGUMENT")
    root_path = Path(root).resolve()
    if check_exists:
        _require((root_path / candidate).is_file(),
                 f"missing candidate manifest: {candidate}", "MISSING_FILE")
        _require((root_path / registry).is_file(),
                 f"missing registry: {registry}", "MISSING_FILE")
    return {
        "candidate": candidate,
        "registry": registry,
        "select": normalized_select,
        "background": background,
    }


def build_batch_command(candidate, registry, select):
    return [
        sys.executable,
        SCRIPT_PATH,
        "--candidate", candidate,
        "--registry", registry,
        "--select", select,
    ]


def _create_process_flags():
    if sys.platform == "win32":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


def schedule_background(candidate, registry, select, *, root=ROOT, spawn=None):
    command = build_batch_command(candidate, registry, select)
    launcher = spawn if spawn is not None else subprocess.Popen
    root_path = Path(root).resolve()
    process = launcher(
        command,
        cwd=str(root_path),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=_create_process_flags(),
    )
    return {
        "background": True,
        "pid": process.pid,
        "candidate": candidate,
        "registry": registry,
        "select": select,
        "batch": "run_acceptance",
        "command": command,
    }


def run_batch(candidate, registry, select, *, root=ROOT, executor=None,
              write_results=True):
    normalized = normalize_selection(select)
    report = batch.run_candidate(
        candidate,
        selected=normalized,
        registry=registry,
        root=root,
        executor=executor if executor is not None else batch._default_executor,
        write_results=write_results,
    )
    return report


def _identity_issues(identities, reviewer=None, implementer=None):
    issues = []
    for layer in LAYERS:
        pair = identities.get(layer) if isinstance(identities, dict) else None
        if not isinstance(pair, dict):
            issues.append({
                "code": "IDENTITY_INVALID",
                "detail": f"layer {layer}: missing identity record",
            })
            continue
        current = dict(pair)
        if isinstance(reviewer, str) and reviewer.strip():
            current["reviewer"] = reviewer.strip()
        if isinstance(implementer, str) and implementer.strip():
            current["implementer"] = implementer.strip()
        rev = current.get("reviewer")
        imp = current.get("implementer")
        reason = None
        if not isinstance(rev, str) or not rev.strip():
            reason = "missing reviewer identity"
        elif not isinstance(imp, str) or not imp.strip():
            reason = "missing implementer identity"
        elif rev.strip().casefold() == imp.strip().casefold():
            reason = "reviewer identity equals implementer identity"
        elif current.get("independent") is not True:
            reason = "identity is not independent"
        if reason is not None:
            issues.append({
                "code": "IDENTITY_INVALID",
                "detail": f"layer {layer}: {reason}",
            })
    return issues


def acceptance(registry=None, registered=None, *, root=ROOT, lock=None,
               candidate=None, stage="C5", version="1.0.0", lock_digest=None,
               reviewer=None, implementer=None):
    """Validate five-layer results, independent identities and final delivery."""
    report = acceptance_audit.acceptance(
        registry=registry,
        registered=registered,
        root=root,
        lock=lock,
        candidate=candidate,
        stage=stage,
        version=version,
        lock_digest=lock_digest,
        reviewer=reviewer,
        implementer=implementer,
    )
    summary = acceptance_audit.summarize(report)
    identities = deepcopy(report.get("identities") or {})
    issues = deepcopy(list(summary.get("issues") or []))
    known = {
        (issue.get("code"), issue.get("detail"))
        for issue in issues if isinstance(issue, dict)
    }
    for issue in _identity_issues(identities, reviewer, implementer):
        key = (issue.get("code"), issue.get("detail"))
        if key not in known:
            issues.append(issue)
            known.add(key)
    five_layers_passed = all(
        isinstance(summary.get("layers", {}).get(layer), dict)
        and summary["layers"][layer].get("passed") is True
        for layer in LAYERS
    )
    passed = (
        report.get("passed") is True
        and summary.get("passed") is True
        and five_layers_passed
        and not issues
        and not _identity_issues(identities, reviewer, implementer)
    )
    first_error = None
    if not passed:
        if issues:
            first_error = f"{issues[0].get('code')}: {issues[0].get('detail')}"
        else:
            first_error = summary.get("first_error") or "ACCEPTANCE_NOT_PASSED"
    return {
        "candidate": summary.get("candidate"),
        "passed": passed,
        "deliverable": passed,
        "status": "delivered" if passed else "rejected",
        "five_layers_passed": five_layers_passed,
        "layers": deepcopy(summary.get("layers") or {}),
        "identities": identities,
        "counts": deepcopy(summary.get("counts") or {}),
        "metrics": deepcopy(summary.get("metrics") or {}),
        "failed": list(summary.get("failed_checks") or []),
        "missing": list(summary.get("missing_checks") or []),
        "stale": list(summary.get("stale_checks") or []),
        "blocked": list(summary.get("blocked_checks") or []),
        "skipped": list(summary.get("skipped_checks") or []),
        "physical_pending": list(summary.get("physical_pending") or []),
        "zero_tolerance_failures": list(
            summary.get("zero_tolerance_failures") or []
        ),
        "exclusions": deepcopy(summary.get("exclusions") or {}),
        "issues": issues,
        "first_error": first_error,
        "lock": deepcopy(report.get("lock")),
        "result_path": report.get("result_path"),
        "summary": summary,
    }


def assert_deliverable(verdict):
    if not isinstance(verdict, dict) or verdict.get("passed") is not True:
        detail = (
            verdict.get("first_error")
            if isinstance(verdict, dict) else verdict
        )
        raise AcceptanceValidationError(
            f"delivery verdict failed: {detail}",
            "ACCEPTANCE_NOT_PASSED",
        )
    return verdict


def run_acceptance(candidate=DEFAULT_CANDIDATE, registry=DEFAULT_REGISTRY,
                   select=DEFAULT_SELECT, *, background=False, root=ROOT,
                   executor=None, write_results=True, spawn=None,
                   reviewer=None, implementer=None):
    args = validate_arguments(
        candidate,
        registry,
        select,
        background=background,
        root=root,
    )
    if background:
        return schedule_background(
            args["candidate"],
            args["registry"],
            args["select"],
            root=root,
            spawn=spawn,
        )
    batch_report = run_batch(
        args["candidate"],
        args["registry"],
        args["select"],
        root=root,
        executor=executor,
        write_results=write_results,
    )
    result_path = batch_report.get("result_path")
    if result_path is None:
        result_path = (
            Path(root) / "tests" / "results" / batch_report["candidate"]
            / "registered.json"
        )
    verdict = acceptance(
        registry=args["registry"],
        registered=result_path,
        root=root,
        lock=batch_report.get("lock"),
        reviewer=reviewer,
        implementer=implementer,
    )
    verdict["batch_passed"] = batch_report.get("passed") is True
    verdict["batch"] = {
        "passed": batch_report.get("passed") is True,
        "candidate": batch_report.get("candidate"),
        "scheduled": list(batch_report.get("scheduled") or []),
        "executed": deepcopy(batch_report.get("executed") or []),
        "reused": list(batch_report.get("reused") or []),
        "failed": list(batch_report.get("failed") or []),
        "missing": list(batch_report.get("missing") or []),
        "stale": list(batch_report.get("stale") or []),
        "blocked": list(batch_report.get("blocked") or []),
        "physical_pending": list(
            batch_report.get("physical_pending") or []
        ),
        "first_error": batch_report.get("first_error"),
        "result_path": str(result_path),
        "lock": deepcopy(batch_report.get("lock")),
    }
    if not verdict["batch_passed"]:
        verdict["passed"] = False
        verdict["deliverable"] = False
        verdict["status"] = "rejected"
        if verdict.get("first_error") is None:
            verdict["first_error"] = batch_report.get("first_error")
    return verdict


def _print_json(payload, stream=None):
    target = stream if stream is not None else sys.stdout
    print(
        json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
            separators=(",", ":"),
        ),
        file=target,
    )


def _cli_payload(verdict):
    if verdict.get("background") is True:
        return verdict
    keys = (
        "candidate",
        "passed",
        "deliverable",
        "status",
        "five_layers_passed",
        "layers",
        "identities",
        "counts",
        "failed",
        "missing",
        "stale",
        "blocked",
        "skipped",
        "physical_pending",
        "zero_tolerance_failures",
        "exclusions",
        "issues",
        "first_error",
        "batch_passed",
        "batch",
    )
    return {key: verdict.get(key) for key in keys if key in verdict}


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run the single registered acceptance batch and verdict."
    )
    parser.add_argument("--candidate", default=DEFAULT_CANDIDATE)
    parser.add_argument("--registry", default=DEFAULT_REGISTRY)
    parser.add_argument("--select", default=DEFAULT_SELECT)
    parser.add_argument("--background", action="store_true")
    args = parser.parse_args(argv)
    try:
        verdict = run_acceptance(
            args.candidate,
            args.registry,
            args.select,
            background=args.background,
        )
    except (AssertionError, ValueError, OSError) as error:
        _print_json({
            "passed": False,
            "deliverable": False,
            "status": "rejected",
            "error": str(error),
            "code": getattr(error, "code", None),
            "reason": getattr(error, "reason", None),
        }, stream=sys.stderr)
        return 2
    _print_json(_cli_payload(verdict))
    if verdict.get("background") is True:
        return 0
    return 0 if verdict.get("passed") is True else 1


__all__ = [
    "AcceptanceValidationError",
    "DeliveryValidationError",
    "LAYERS",
    "SELECTABLE",
    "acceptance",
    "assert_deliverable",
    "build_batch_command",
    "main",
    "normalize_selection",
    "run_acceptance",
    "run_batch",
    "schedule_background",
    "validate_arguments",
    "validate_relative_path",
]


if __name__ == "__main__":
    raise SystemExit(main())
