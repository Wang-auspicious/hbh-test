---
id: digital-huangbinhong-task-1.4.6
project: digital-huangbinhong
description: Task 1.4.6
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.4.6 实现混合召回与证据排序

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-23
目标文件：retrieval/search.py, tests/test_search.py
依赖：1.4.5
检查点：cp-1.4.6

## 具体任务内容

1. `link_entities` 跳谱主，`rank_chunks` 双路各40融30。
2. `rank_triples` 按焦点、关系和年份排序。
3. 验收：AC-23一跳8，三元组≤28，背景≤4。

## 禁止事项
限制：禁超上下文引证。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_search.py
~~~
