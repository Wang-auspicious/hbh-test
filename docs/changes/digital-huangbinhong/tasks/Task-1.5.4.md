---
id: digital-huangbinhong-task-1.5.4
project: digital-huangbinhong
description: Task 1.5.4
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.5.4 盲评五类关系和全图覆盖质量

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-11, REQ-26
目标文件：audit/graph_quality.py, tests/test_graph_quality.py
依赖：1.5.1
检查点：cp-1.5.4

## 具体任务内容

1. `graph_quality` 合并150事件五类TP/FP/FN。
2. `audit_coverage` 核方向、孤立、漏悼和低谷。
3. 验收：AC-26综合F1≥90%，其余按§26。

## 禁止事项
限制：空类N/A，合并零分母阻断。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_graph_quality.py
~~~
