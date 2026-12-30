"""Task 1.9.9: five-layer acceptance verdict and evidence summary (AC-24)."""

import sys

sys.dont_write_bytecode = True

from copy import deepcopy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from audit import delivery as _delivery

DeliveryValidationError = _delivery.DeliveryValidationError
LAYERS = _delivery.LAYERS
STATUSES = _delivery.STATUSES

REVIEWER_FIELDS = ("reviewer", "independent_reviewer", "verifier", "accepted_by")
IMPLEMENTER_FIELDS = ("implementer", "author", "builder", "producer")


class AcceptanceValidationError(AssertionError):
    """Assertion failure carrying the frozen assertion code."""

    code = "ERR_ASSERTION"

    def __init__(self, message, reason=None):
        super().__init__(message)
        self.code = "ERR_ASSERTION"
        self.reason = reason or "ACCEPTANCE_INVALID"


def _require(condition, message, reason=None):
    if not condition:
        raise AcceptanceValidationError(message, reason)


def _first_text(mapping, fields):
    if not isinstance(mapping, dict):
        return None
    for field in fields:
        value = mapping.get(field)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _identity_pair(mapping, fallback=None):
    fallback = fallback if isinstance(fallback, dict) else {}
    reviewer = _first_text(mapping, REVIEWER_FIELDS)
    if reviewer is None:
        reviewer = _first_text(fallback, REVIEWER_FIELDS)
    implementer = _first_text(mapping, IMPLEMENTER_FIELDS)
    if implementer is None:
        implementer = _first_text(fallback, IMPLEMENTER_FIELDS)
    independent = True
    if isinstance(mapping, dict) and "independent" in mapping:
        independent = mapping.get("independent") is True
    elif "independent" in fallback:
        independent = fallback.get("independent") is True
    return {
        "reviewer": reviewer,
        "implementer": implementer,
        "independent": independent,
    }


def _default_identity(document, reviewer=None, implementer=None):
    base = {}
    for key in ("identity", "acceptance"):
        value = document.get(key)
        if isinstance(value, dict):
            base = value
            break
    if not base:
        base = document
    pair = _identity_pair(base, base)
    if isinstance(reviewer, str) and reviewer.strip():
        pair["reviewer"] = reviewer.strip()
    if isinstance(implementer, str) and implementer.strip():
        pair["implementer"] = implementer.strip()
    return pair


def _valid_pair(pair):
    reviewer = pair.get("reviewer")
    implementer = pair.get("implementer")
    if not isinstance(reviewer, str) or not reviewer.strip():
        return False, "missing reviewer identity"
    if not isinstance(implementer, str) or not implementer.strip():
        return False, "missing implementer identity"
    if reviewer.strip().casefold() == implementer.strip().casefold():
        return False, "reviewer identity equals implementer identity"
    if pair.get("independent") is not True:
        return False, "identity is not independent"
    return True, None


def _layer_identity(document, layer, records, default_pair):
    identities = document.get("identities")
    if isinstance(identities, dict):
        candidate = None
        for key in (layer, str(layer), "all", "*"):
            if key in identities:
                candidate = identities[key]
                break
        if candidate is not None:
            _require(isinstance(candidate, dict),
                     f"invalid identity record for layer {layer}",
                     "INVALID_IDENTITY")
            pair = _identity_pair(candidate, default_pair)
            ok, reason = _valid_pair(pair)
            return pair, ok, reason
    record_pairs = []
    for check_id in records:
        record = records[check_id]
        if not isinstance(record, dict):
            continue
        if _first_text(record, REVIEWER_FIELDS) is not None:
            pair = _identity_pair(record, default_pair)
            if record.get("independent") is False:
                pair["independent"] = False
            record_pairs.append((check_id, pair))
    if record_pairs:
        for check_id, pair in record_pairs:
            ok, reason = _valid_pair(pair)
            if not ok:
                return pair, False, f"{check_id}: {reason}"
        reviewers = sorted({pair["reviewer"] for _, pair in record_pairs})
        implementer = record_pairs[0][1]["implementer"]
        for _, pair in record_pairs:
            if pair["implementer"] != implementer:
                return pair, False, "layer implementer identity is inconsistent"
        pair = {
            "reviewer": ",".join(reviewers),
            "implementer": implementer,
            "independent": True,
        }
        return pair, True, None
    pair = dict(default_pair)
    ok, reason = _valid_pair(pair)
    return pair, ok, reason


def _validate_document_layers(document, computed_layers, issues):
    layers = document.get("layers") if isinstance(document, dict) else None
    if not isinstance(layers, dict):
        return
    for layer in LAYERS:
        summary = layers.get(layer)
        if not isinstance(summary, dict):
            issues.append({
                "code": "LAYER_SUMMARY_MISSING",
                "detail": f"layer {layer}",
            })
            continue
        computed = computed_layers[layer]
        claimed_passed = summary.get("passed")
        if not isinstance(claimed_passed, bool):
            issues.append({
                "code": "LAYER_SUMMARY_INVALID",
                "detail": f"layer {layer} passed flag is not boolean",
            })
        elif claimed_passed != computed["passed"]:
            issues.append({
                "code": "LAYER_SUMMARY_MISMATCH",
                "detail": (
                    f"layer {layer} claims passed={claimed_passed} "
                    f"but registered checks are passed={computed['passed']}"
                ),
            })
        claimed_checks = summary.get("checks")
        if isinstance(claimed_checks, list) and set(claimed_checks) != set(
                computed["checks"]):
            issues.append({
                "code": "LAYER_SUMMARY_MISMATCH",
                "detail": f"layer {layer} check membership differs from registry",
            })


def acceptance(registry=None, registered=None, *, root=ROOT, lock=None,
               candidate=None, stage="C5", version="1.0.0", lock_digest=None,
               reviewer=None, implementer=None):
    """Return the five-layer acceptance verdict for one locked candidate.

    All registered checks in layers 1..5 must be valid ``passed`` results with
    independent identity evidence.  Failed, missing, skipped, stale, blocked
    and physical-pending results never pass.  Structural mutations of the
    registered document raise ``AcceptanceValidationError`` (AssertionError).
    """
    report = _delivery.results(
        registry=registry,
        registered=registered,
        root=root,
        lock=lock,
        candidate=candidate,
        stage=stage,
        version=version,
        lock_digest=lock_digest,
    )
    document = report["document"]
    records = report["records"]
    issues = list(report["issues"])
    computed_layers = report["layers"]

    skipped = []
    for check_id, record in records.items():
        if not isinstance(record, dict):
            continue
        flag = record.get("skipped")
        if flag is None:
            flag = record.get("skip")
        if flag:
            skipped.append(check_id)
            issues.append({
                "code": "SKIPPED_RESULT",
                "detail": check_id,
            })
    if isinstance(document, dict) and document.get("skipped"):
        issues.append({
            "code": "SKIPPED_RESULT",
            "detail": "registered document marked skipped",
        })

    for layer in LAYERS:
        summary = computed_layers[layer]
        if not summary["checks"]:
            issues.append({
                "code": "LAYER_EMPTY",
                "detail": f"layer {layer} has no registered checks",
            })
        elif not summary["passed"]:
            issues.append({
                "code": "LAYER_NOT_PASSED",
                "detail": (
                    f"layer {layer}: failed={summary['failed']} "
                    f"missing={summary['missing']} stale={summary['stale']} "
                    f"blocked={summary['blocked']} "
                    f"physical_pending={summary['physical_pending']}"
                ),
            })

    default_pair = _default_identity(document, reviewer, implementer)
    identities = {}
    for layer in LAYERS:
        layer_ids = computed_layers[layer]["checks"]
        layer_records = {
            check_id: records[check_id]
            for check_id in layer_ids
            if check_id in records
        }
        pair, ok, reason = _layer_identity(
            document, layer, layer_records, default_pair
        )
        identities[layer] = pair
        if not ok:
            issues.append({
                "code": "IDENTITY_INVALID",
                "detail": f"layer {layer}: {reason}",
            })

    _validate_document_layers(document, computed_layers, issues)

    all_passed = bool(report["statuses"]) and all(
        status == "passed" for status in report["statuses"].values()
    )
    passed = (
        bool(report["passed"])
        and all_passed
        and not skipped
        and not issues
        and all(computed_layers[layer]["passed"] for layer in LAYERS)
    )
    result = dict(report)
    result["base_passed"] = bool(report["passed"])
    result["passed"] = passed
    result["issues"] = issues
    result["first_error"] = (
        f"{issues[0]['code']}: {issues[0]['detail']}" if issues else None
    )
    result["identities"] = identities
    result["skipped"] = skipped
    result["exclusions"] = deepcopy(
        document.get("exclusions")
        if isinstance(document, dict)
        and isinstance(document.get("exclusions"), dict)
        else {}
    )
    return result


def _merge_exclusions(target, source, issues):
    if source is None:
        return
    if not isinstance(source, dict):
        issues.append({
            "code": "INVALID_EXCLUSIONS",
            "detail": type(source).__name__,
        })
        return
    for key, value in source.items():
        if key in target and target[key] != value:
            existing = target[key]
            left = existing if isinstance(existing, list) else [existing]
            right = value if isinstance(value, list) else [value]
            merged = []
            for item in [*left, *right]:
                if item not in merged:
                    merged.append(item)
            target[key] = merged
        else:
            target[key] = deepcopy(value)


def _record_metrics(record):
    if not isinstance(record, dict):
        return None
    metrics = record.get("metrics")
    if isinstance(metrics, dict):
        return deepcopy(metrics)
    evidence = record.get("evidence")
    if isinstance(evidence, dict):
        metrics = evidence.get("metrics")
        if isinstance(metrics, dict):
            return deepcopy(metrics)
        summary = evidence.get("summary")
        if isinstance(summary, dict):
            return deepcopy(summary)
    return None


def summarize(report=None, *, registry=None, registered=None, root=ROOT,
              lock=None, candidate=None, stage="C5", version="1.0.0",
              lock_digest=None, reviewer=None, implementer=None):
    """Summarize metrics, exclusions and physical-pending items.

    Physical-pending items are listed separately and never counted as passed;
    any pending item keeps the aggregate verdict from passing.
    """
    if report is None:
        report = acceptance(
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
    _require(isinstance(report, dict) and isinstance(
        report.get("statuses"), dict),
        "acceptance report with statuses required", "INVALID_REPORT")
    statuses = dict(report["statuses"])
    layers = report.get("layers")
    _require(isinstance(layers, dict) and set(layers) == set(LAYERS),
             "acceptance report must cover layers 1..5", "INVALID_REPORT")
    records = report.get("records")
    if not isinstance(records, dict):
        records = {}
    document = report.get("document")
    if not isinstance(document, dict):
        document = {}

    issues = deepcopy(list(report.get("issues") or []))
    excluded = {}
    _merge_exclusions(excluded, report.get("exclusions"), issues)
    _merge_exclusions(excluded, document.get("exclusions"), issues)
    for record in records.values():
        if isinstance(record, dict):
            _merge_exclusions(excluded, record.get("exclusions"), issues)

    pending = set()
    for item in report.get("physical_pending") or []:
        pending.add(item)
    for item in document.get("physical_pending") or []:
        pending.add(item)
    for layer in LAYERS:
        summary = layers.get(layer)
        if isinstance(summary, dict):
            for item in summary.get("physical_pending") or []:
                pending.add(item)
    for check_id, status in statuses.items():
        record = records.get(check_id)
        if status == "physical_pending":
            pending.add(check_id)
        if isinstance(record, dict):
            nested = record.get("physical_pending")
            if isinstance(nested, list):
                pending.update(nested)
            if record.get("physical") is True and status != "passed":
                pending.add(check_id)
    pending_list = sorted(
        item for item in pending
        if isinstance(item, str) and item and not item.isspace()
    )

    layer_summaries = {}
    total = {"total": 0}
    for status in STATUSES:
        total[status] = 0
    by_status = {status: [] for status in STATUSES}
    for check_id, status in statuses.items():
        if status not in by_status:
            status = "failed"
            statuses[check_id] = status
        by_status[status].append(check_id)
        total["total"] += 1
        total[status] += 1

    for layer in LAYERS:
        source = layers.get(layer)
        ids = list(source.get("checks") or []) if isinstance(source, dict) else []
        layer_counts = {"total": len(ids)}
        for status in STATUSES:
            layer_counts[status] = 0
        layer_status = {}
        for check_id in ids:
            status = statuses.get(check_id, "missing")
            layer_status[check_id] = status
            if status in layer_counts:
                layer_counts[status] += 1
        layer_pending = sorted(
            check_id for check_id, status in layer_status.items()
            if status == "physical_pending"
        )
        layer_passed = bool(ids) and all(
            status == "passed" for status in layer_status.values()
        ) and not layer_pending
        layer_summaries[layer] = {
            "checks": ids,
            "statuses": layer_status,
            "counts": layer_counts,
            "passed": layer_passed,
            "physical_pending": layer_pending,
        }

    metric_rows = []
    for check_id in statuses:
        record = records.get(check_id)
        metrics = _record_metrics(record)
        if metrics is not None:
            metric_rows.append({
                "check_id": check_id,
                "status": statuses[check_id],
                "metrics": metrics,
            })

    skipped = [
        check_id for check_id in statuses
        if isinstance(records.get(check_id), dict)
        and (records[check_id].get("skipped")
             or records[check_id].get("skip"))
    ]
    zero_tolerance = list(report.get("zero_tolerance_failures") or [])
    non_passed = [
        check_id for check_id in statuses
        if statuses[check_id] != "passed"
    ]
    passed = (
        bool(report.get("passed"))
        and total["total"] > 0
        and not non_passed
        and not pending_list
        and not skipped
    )
    metrics = dict(total)
    metrics["zero_tolerance_failures"] = list(zero_tolerance)
    metrics["layers_passed"] = {
        layer: layer_summaries[layer]["passed"] for layer in LAYERS
    }
    metrics["physical_pending"] = len(pending_list)

    first_error = report.get("first_error")
    if first_error is None and issues:
        first_error = f"{issues[0].get('code')}: {issues[0].get('detail')}"
    if first_error is None and pending_list:
        first_error = "PHYSICAL_PENDING: " + ",".join(pending_list)
    if first_error is None and non_passed:
        first_error = "RESULT_NOT_PASSED: " + ",".join(non_passed)

    return {
        "candidate": report.get("candidate"),
        "passed": passed,
        "status": "passed" if passed else "failed",
        "counts": dict(total),
        "metrics": metrics,
        "layers": layer_summaries,
        "statuses": statuses,
        "passed_checks": by_status["passed"],
        "failed_checks": by_status["failed"],
        "missing_checks": by_status["missing"],
        "stale_checks": by_status["stale"],
        "blocked_checks": by_status["blocked"],
        "physical_pending": pending_list,
        "physical_pending_checks": by_status["physical_pending"],
        "skipped_checks": skipped,
        "zero_tolerance_failures": zero_tolerance,
        "exclusions": excluded,
        "metric_rows": metric_rows,
        "issues": issues,
        "first_error": first_error,
        "source_passed": bool(report.get("passed")),
        "base_passed": report.get("base_passed"),
    }


def assert_acceptance(report):
    """Raise AssertionError unless the acceptance verdict is passed."""
    if not isinstance(report, dict) or report.get("passed") is not True:
        detail = report.get("first_error") if isinstance(report, dict) else report
        raise AcceptanceValidationError(
            f"acceptance failed: {detail}", "ACCEPTANCE_NOT_PASSED"
        )
    return report


__all__ = [
    "AcceptanceValidationError",
    "LAYERS",
    "STATUSES",
    "acceptance",
    "assert_acceptance",
    "summarize",
]
