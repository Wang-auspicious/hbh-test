"""从同版年谱派生表生成图谱和未通过关系核验的候选。"""
import hashlib
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.graph import build_graph


INPUTS = {
    "events": "hbh_events_raw", "sources": "hbh_source_layer",
    "persons": "hbh_persons", "interactions": "hbh_interactions",
    "places": "places", "locations": "hbh_locations",
    "artworks": "artworks", "creations": "hbh_creations",
}


def read_tables():
    tables = {}
    inputs = {}
    for key, name in INPUTS.items():
        path = f"data/{name}.json"
        raw = (ROOT / path).read_bytes()
        inputs[path] = hashlib.sha256(raw).hexdigest()
        data = json.loads(raw.decode("utf-8-sig"))
        if key == "events":
            batch = data["provenance"]
        provenance = data["provenance"]
        if key == "persons":
            social = provenance
            if any(social["inputs"][p] != inputs[p] for p in
                   ("data/hbh_events_raw.json", "data/hbh_source_layer.json")):
                raise ValueError("人物表与事件或来源版本不一致")
        if key == "interactions" and provenance != social:
            raise ValueError("人物与交游批次不一致")
        if not batch or any(provenance[k] != v for k, v in batch.items()):
            raise ValueError(f"{name}: 批次不一致")
        rows = data["outputs"][key]
        if not rows or len(rows) != data["counts"][key]:
            raise ValueError(f"{name}: 记录数不符")
        tables[key] = rows
    events = {r["event_id"]: r for r in tables["events"]}
    if len(tables["sources"]) != len(events) or {r["event_id"] for r in tables["sources"]} != events.keys():
        raise ValueError("来源与事件未一一对应")
    for key in ("interactions", "locations", "creations"):
        for row in tables[key]:
            event = events[row["event_id"]]
            if any(event[k] != row[k] for k in ("year", "source_type")):
                raise ValueError(f"{key}: 事件来源或年份不符 {row['event_id']}")
    return tables, dict(batch, inputs=inputs)


def rejection_detail(edge):
    kind = edge["type"]
    if kind == "GIFTED_ARTWORK":
        return "未识别受赠人" if not edge["target"] else "未核实对应作品"
    return {
        "MENTIONS_CONCEPT": "无情感语境确认记录",
        "TAUGHT": "未通过门生白名单与传记核验",
        "EXHIBITED_AT": "缺少同句本人参展动作",
        "TRAVELED_TO": "未通过生平来源与亲历动作核验",
        "CREATED": "未通过创作动作与作品核验",
    }.get(kind, "未通过关系证据核验")


def main():
    tables, batch = read_tables()
    result = build_graph(tables, {})
    graph = result["outputs"]
    for node in graph["nodes"]:
        if node["kind"] == "events":
            node.update(event_id=node["id"], source_type=node["properties"]["source_type"])

    actions = {(r["creator_id"], r["artwork_id"], r["event_id"]): r
               for r in tables["creations"]}
    rejected = result["issues"]
    for item in rejected:
        edge = item["edge"]
        item["detail"] = rejection_detail(edge)
        if edge["type"] == "CREATED":
            row = actions[edge["source"], edge["target"], edge["event_id"]]
            item.update(creation_id=row["creation_id"], action=row["action"], trigger=row["trigger"])
            if row["action"] == "出版":
                item["detail"] = "出版（发表）不能单独证明创作"

    audit = {"outputs": {"rejected_edges": rejected}, "counts": {"rejected_edges": len(rejected)}}
    for path, payload in (
        ("data/hbh_knowledge_graph.json", {"outputs": graph, "counts": result["counts"]}),
        ("audit/results/rejected_edges.json", audit),
    ):
        payload.update(provenance=batch, issues=[])
        (ROOT / path).write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False,
                                            separators=(",", ":")) + "\n",
                                 encoding="utf-8", newline="\n")
    print(result["counts"])


if __name__ == "__main__":
    main()
