---
id: digital-huangbinhong-task-1.4.4
project: digital-huangbinhong
description: Task 1.4.4
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.4.4 实现离线切片和双路索引

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-05, REQ-23
目标文件：retrieval/index.py, tests/test_index.py
依赖：1.4.2, 1.4.3
检查点：cp-1.4.4

## 具体任务内容

1. `build_index` 按事件页段建BM25、BGE及邻接索引。
2. `test_index` 断网反查切片原证与向量维度。
3. 验收：AC-23切片关联及版本差异0。

## 禁止事项
限制：禁在线回退。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_index.py
~~~
