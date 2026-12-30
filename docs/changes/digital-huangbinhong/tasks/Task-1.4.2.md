---
id: digital-huangbinhong-task-1.4.2
project: digital-huangbinhong
description: Task 1.4.2
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.4.2 生成真实知识图谱与拒绝候选表

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-07, REQ-08, REQ-09, REQ-11
目标文件：scripts/build_graph.py, data/hbh_knowledge_graph.json, audit/results/rejected_edges.json, tests/check_graph.py
生成产物：data/hbh_knowledge_graph.json, audit/results/rejected_edges.json
依赖：1.4.1, 1.3.12
检查点：cp-1.4.2

## 具体任务内容

1. `build_graph` 写同批图谱及拒绝候选理由。
2. `check_graph` 按四元键复核端点、方向及来源。
3. 验收：AC-11悬空、重复及目标混型0。

## 禁止事项
限制：禁造边消除孤立。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_graph.py && python tests/check_graph.py
~~~
