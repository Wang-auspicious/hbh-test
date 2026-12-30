"""Build the paragraph index and its anchored, lossless reading copy."""

from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.chronology import simplify
from pipeline.word_pages import SOURCE
from scripts.build_pages import materialize_paragraphs


DATA = Path("data")


def read_paragraphs(rows, records):
    tsv = materialize_paragraphs(rows).read_bytes().decode("utf-8")
    lines = tsv.split("\n")
    if lines.pop() != "":
        raise ValueError("Incomplete paragraph TSV")
    for line, row, record in zip(lines, rows, records, strict=True):
        page, escaped = line.split("\t")
        raw = json.loads('"' + escaped + '"')
        restored = dict(record, raw_para=raw)
        if page != str(record["page"]) or restored != row:
            raise ValueError(f"Paragraph mismatch: {record['para_id']}")
        yield restored


def materialize_simplified(outputs):
    # Each anchor addresses the unanchored stream, including Word paragraph marks.
    baseline = "".join(row["text"] for row in outputs["paragraphs"])
    parts = []
    start = 0
    for anchor in outputs["anchors"]:
        end = anchor["simple_start"]
        parts.extend((baseline[start:end], f"[P_{anchor['page']}]"))
        start = end
    parts.append(baseline[start:])
    text = "".join(parts)
    if text != outputs["text"]:
        raise ValueError("Page and paragraph renderings differ")
    path = DATA / "huangbinhong_simplified.txt"
    path.write_bytes(text.encode("utf-8"))
    return path


def build_text():
    bounds = json.loads((DATA / "page_boundaries.json").read_text(encoding="utf-8"))
    rows = json.loads((DATA / "paragraphs.json").read_text(encoding="utf-8"))
    if not rows or bounds["document_id"] != sha256(SOURCE.read_bytes()).hexdigest():
        raise ValueError("Empty or foreign paragraph batch")
    result = simplify(read_paragraphs(rows, bounds["paragraphs"]))
    outputs = result["outputs"]
    pages = bounds["pages"]
    if len(pages) != bounds["actual_pages"]:
        raise ValueError("Incomplete page table")
    cursor = 0
    for page, anchor in zip(pages, outputs["anchors"], strict=True):
        if (page["raw_start"] != cursor or page["raw_end"] <= cursor
                or anchor != dict(page=page["page"], raw_start=cursor, simple_start=cursor)):
            raise ValueError(f"Page boundary mismatch at {cursor}")
        cursor = page["raw_end"]
    if cursor != result["counts"]["characters"]:
        raise ValueError("Page coverage differs from the original text")

    result["provenance"].update(source=SOURCE.as_posix(), document_id=bounds["document_id"],
                                layout_id=bounds["layout_id"])
    paths = ["data/paras_with_pages.txt", materialize_simplified(outputs).as_posix()]
    for name, keys in (("text_alignment.json", ("paragraphs", "anchors")),
                       ("simplified_text.json", ("text",))):
        path = DATA / name
        payload = dict(result, outputs={key: outputs[key] for key in keys})
        path.write_bytes(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        paths.append(path.as_posix())
    return dict(result, outputs=paths)


if __name__ == "__main__":
    print(json.dumps(build_text()))
