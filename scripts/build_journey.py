"""Task 1.7.2：由同批真实数据生成九十一年旅程与城市全史。"""

from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.publish_data import build_journey as project_journey, load_tables

TARGET = ROOT / "data/life_journey.json"
BATCH_FIELDS = ("document_id", "layout_id", "source", "converter", "offsets")
USED_TABLES = ("events", "places", "locations", "residences")


def build_journey():
    tables = load_tables(ROOT)
    base = tables["events"]["provenance"]
    for key in USED_TABLES:
        provenance = tables[key].get("provenance")
        if not isinstance(provenance, dict):
            raise ValueError(f"missing provenance: {key}")
        for field in BATCH_FIELDS:
            if provenance.get(field) != base.get(field):
                raise ValueError(f"mixed batch provenance: {key}/{field}")
    source = ROOT / base["source"]
    if not source.is_file():
        raise ValueError(f"missing source document: {base['source']}")
    if sha256(source.read_bytes()).hexdigest() != base["document_id"]:
        raise ValueError("年谱原件不匹配")

    journey = project_journey(tables)
    serialized = json.dumps(
        journey, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")
    ) + "\n"
    TARGET.write_bytes(serialized.encode("utf-8"))
    return {
        "outputs": [TARGET.relative_to(ROOT).as_posix()],
        "counts": {
            "years": len(journey["years"]),
            "cities": len(journey["cities"]),
            "anchors": len(journey["anchors"]),
            "moves": len(journey["moves"]),
            "travels": len(journey["travels"]),
            "residences": len(journey["residences"]),
        },
        "issues": [],
        "provenance": base,
    }


if __name__ == "__main__":
    print(json.dumps(build_journey(), ensure_ascii=False))
