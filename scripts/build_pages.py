"""Build the natural-page index and reversible main-story payload."""

import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import word_pages


DATA = Path("data")


def materialize_paragraphs(paragraphs):
    target = DATA / "paras_with_pages.txt"
    target.write_bytes(word_pages.paragraph_tsv(paragraphs).encode("utf-8"))
    return target


def build_pages():
    layout = {}
    with word_pages.open_chronicle() as doc:
        pages = word_pages.repaginate(doc, layout)
        rows = word_pages.export_paragraphs(doc, pages)

    # Keep all coordinates in the index, but store the text only in the payload.
    index = [{k: v for k, v in row.items() if k != "raw_para"} for row in rows]
    boundaries = dict(layout, pages=pages, paragraphs=index)
    DATA.mkdir(exist_ok=True)
    outputs = []
    for name, value in (("page_boundaries.json", boundaries), ("paragraphs.json", rows)):
        path = DATA / name
        path.write_bytes(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        outputs.append(path.as_posix())
    outputs.append(materialize_paragraphs(rows).as_posix())
    return dict(outputs=outputs, counts=dict(pages=len(pages), paragraphs=len(rows)),
                issues=[], provenance=word_pages.SOURCE.as_posix())


if __name__ == "__main__":
    print(json.dumps(build_pages()))
