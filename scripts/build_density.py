"""Export content density as one annual and twelve monthly rows per year."""

from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.themes import measure_density

DATA = ROOT / "data"
SOURCE = ROOT / "raw_data/黄賓虹年譜黄賓虹年譜1.doc"


def density_rows(events):
    evidence = {
        e["event_id"]: [dict(span, rule_id="S1.73") for span in e["evidence_spans"]]
        for e in events
    }
    if len(evidence) != len(events):
        raise ValueError("Duplicate content event")

    for year in measure_density(events):
        months = year.pop("months")
        unknown = year.pop("unknown_month")
        year.update(month=None, unknown_month_count=unknown["event_count"],
                    unknown_month_char_count=unknown["char_count"],
                    unknown_month_event_ids=unknown["event_ids"],
                    baseline5=year.pop("baseline"))
        for month in months:
            month.update(year=year["year"], unknown_month_count=0,
                         baseline5=None, baseline_years=[], silent=False)
        for row in [year, *months]:
            row["evidence_spans"] = [
                span for eid in row["event_ids"] for span in evidence[eid]
            ]
            yield row


def build_density():
    data = json.loads((DATA / "hbh_events_raw.json").read_text(encoding="utf-8-sig"))
    source = data["provenance"]
    if (source["source"] != SOURCE.relative_to(ROOT).as_posix()
            or source["document_id"] != sha256(SOURCE.read_bytes()).hexdigest()):
        raise ValueError("Event source does not match the original document")
    events = data["outputs"]["events"]
    if len(events) != data["counts"]["events"] or any(e["kind"] != "content" for e in events):
        raise ValueError("Incomplete or mixed content table")
    rows = list(density_rows(events))
    years = [r for r in rows if r["month"] is None]
    counts = dict(years=len(years), months=len(rows)-len(years), events=len(events),
                  chars=sum(r["char_count"] for r in years),
                  unknown_month_count=sum(r["unknown_month_count"] for r in years),
                  silent_years=sum(r["silent"] for r in years))
    return dict(provenance=source, issues=data["issues"], counts=counts,
                outputs=dict(density=rows))


if __name__ == "__main__":
    result = build_density()
    (DATA / "hbh_density.json").write_text(
        json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8", newline="\n")
    print(result["counts"])
