---
id: digital-huangbinhong-task-1.4.5
project: digital-huangbinhong
description: Task 1.4.5
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.4.5 封装可重建的离线索引快照

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-01, REQ-05, REQ-23
目标文件：scripts/build_indexes.py, indexes/manifest.json, indexes/retrieval.json, tests/check_indexes.py
生成产物：indexes/manifest.json, indexes/retrieval.json
依赖：1.4.4
检查点：cp-1.4.5

## 具体任务内容

1. `build_indexes` 锁定模型、词表及索引快照。
2. `check_indexes` 断网回读清单及实体切片。
3. 验收：AC-23可复现，损坏缺件错版均拒绝。

## 禁止事项
限制：禁旧批补缺。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_indexes.py && python tests/check_indexes.py
~~~
