"""从同批原表生成概览统计与有据编辑标签。"""

import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.publish_data import build_views, load_tables


OUTPUTS = (
    ("data/overview.json", "overview"),
    ("data/custom_labels.json", "labels"),
)


def build_overview(root=ROOT):
    root = Path(root)
    tables = load_tables(root)
    result = build_views(tables, tables["graph"], None, root=root)
    return {
        "version": result["version"],
        "overview": result["views"]["overview"],
        "labels": result["views"]["labels"],
        "counts": {
            "overview_metrics": dict(result["views"]["overview"]["meta"]["metrics"]),
            "label_categories": len(result["views"]["labels"]["labels"]),
        },
    }


def write_outputs(result, root=ROOT):
    root = Path(root)
    written = []
    for relative, key in OUTPUTS:
        payload = result[key]
        target = root / relative
        text = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                          allow_nan=False, separators=(",", ":")) + "\n"
        target.write_text(text, encoding="utf-8", newline="\n")
        written.append(relative)
    return written


if __name__ == "__main__":
    built = build_overview(ROOT)
    files = write_outputs(built, ROOT)
    print(json.dumps({
        "files": files,
        "version": built["version"],
        "counts": built["counts"],
    }, ensure_ascii=False, sort_keys=True))
