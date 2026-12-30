"""Build content events in source order, keeping non-content coordinates separately."""

from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.chronology import parse_date, simplify, split_events
from pipeline.sources import classify_source
from pipeline.word_pages import SOURCE

DATA = Path("data")
TARGET = DATA / "hbh_events_raw.json"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8-sig"))


def read_index():
    index = load("text_alignment.json")
    copy = load("simplified_text.json")
    bounds = load("page_boundaries.json")
    provenance = index["provenance"]
    if (sha256(SOURCE.read_bytes()).hexdigest() != bounds["document_id"]
            or any(provenance[k] != bounds[k] for k in ("document_id", "layout_id"))
            or provenance != copy["provenance"]):
        raise ValueError("Mixed source or layout")
    # Recover the anchored TXT in memory; only the event table belongs to this step.
    rebuilt = simplify(load("paragraphs.json"))["outputs"]
    if (rebuilt != {**index["outputs"], **copy["outputs"]}
            or len(bounds["pages"]) != bounds["actual_pages"]):
        raise ValueError("Inconsistent text alignment")
    for page, anchor in zip(bounds["pages"], rebuilt["anchors"], strict=True):
        if any(page[k] != anchor[k] for k in ("page", "raw_start")):
            raise ValueError("Inconsistent page anchor")
    return index


def resolve_gap(events, issue):
    """Require both the dated preface and painting inscription, not just a gap."""
    after, before = issue["after"], issue["before"]
    year = after + 1
    cycle = "甲乙丙丁戊己庚辛壬癸"[(year - 4) % 10] + "子丑寅卯辰巳午未申酉戌亥"[(year - 4) % 12]
    if before != year + 1 or cycle != "癸卯" or not 1875 <= year <= 1908:
        raise ValueError(issue)
    block = [e for e in events if e["year"] == after]
    start = next(i for i, e in enumerate(block)
                 if "款署“光绪癸卯仲春" in e["text"])
    tail = block[start:]
    if not (len(tail) == 5 and tail[1]["text"].startswith("《滨虹集印存序》")
            and "光绪癸卯仲春" in tail[1]["text"]
            and tail[2]["text"].startswith("暮春，作山水画")
            and tail[3]["text"].startswith("自题：") and "癸卯三月" in tail[3]["text"]
            and tail[4]["text"].startswith("按：此图")):
        raise ValueError("Unresolved inscription context")
    evidence = []
    for event in tail:
        if cycle in event["text"]:
            pos = event["raw_start"] + event["text"].index(cycle)
            evidence.append(dict(event_id=event["event_id"], para_id=event["para_id"],
                                 page=event["page"], raw_start=pos, raw_end=pos + len(cycle),
                                 rule_id="guangxu_cycle"))
        event.update(parse_date(event["text"], year), year_basis="inferred_cycle",
                     trajectory_eligible=False)
    issue.update(year=year, cycle=cycle, evidence_spans=evidence,
                 event_ids=[e["event_id"] for e in tail])


def build_events():
    index = read_index()
    lines = {row["para_id"]: n for n, row in enumerate(index["outputs"]["paragraphs"], 1)}
    result = split_events(index)
    outputs = result["outputs"]
    events = outputs["events"]
    for issue in result["issues"]:
        resolve_gap(events, issue)

    years = {}
    for event in events:
        parts = event["fragments"]
        line = lines[event["para_id"]]
        inferred = event.setdefault("year_basis", "heading") == "inferred_cycle"
        pending = inferred or event["death_boundary_unresolved"]
        spans = [dict(event_id=event["event_id"], para_id=event["para_id"], page=f["page"],
                      raw_start=f["start"], raw_end=f["end"], rule_id="paragraph_content")
                 for f in parts]
        event.update(classify_source(event["text"]))
        event.update(kind="content", precision=event["date_precision"],
                     calendar="lunar" if event["leap_month"] else None,
                     calendar_reason="explicit_leap_month" if event["leap_month"] else "unspecified",
                     raw_span=[event["raw_start"], event["raw_end"]],
                     page_start=parts[0]["page"], page_end=parts[-1]["page"],
                     line_start=line, line_end=line, evidence_spans=spans,
                     review_status="pending" if pending else "unreviewed")
        years.setdefault(event["year"], []).append(event["event_id"])

    jumps = sum(a["year"] > b["year"] for a, b in zip(events, events[1:]))
    if jumps or set(years) != set(range(1865, 1956)):
        raise ValueError("Non-monotone or incomplete chronology")
    outputs["years"] = [dict(year=y, event_ids=ids) for y, ids in years.items()]
    result["counts"].update(years=len(years), year_regressions=jumps,
                            addenda=sum(e["posthumous_or_addendum"] for e in events))
    TARGET.write_bytes(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    return dict(result, outputs=[TARGET.as_posix()])


if __name__ == "__main__":
    print(json.dumps(build_events()))
