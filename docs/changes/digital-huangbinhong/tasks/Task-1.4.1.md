---
id: digital-huangbinhong-task-1.4.1
project: digital-huangbinhong
description: Task 1.4.1
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.4.1 实现图谱方向与语义约束

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-11
目标文件：pipeline/graph.py, tests/test_graph.py
依赖：1.3.4, 1.3.6, 1.3.7, 1.3.10, 1.3.11, 1.2.6
检查点：cp-1.4.1

## 具体任务内容

1. `build_graph` 从原表建六类节点及九类有向边。
2. `validate_edge` 核方向、七字段及S1.79–83反例。
3. 验收：AC-11非法端点及误边0。

## 禁止事项
限制：情感仅限确认自撰。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_graph.py
~~~
