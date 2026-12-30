---
id: digital-huangbinhong-task-1.1.1
project: digital-huangbinhong
description: Task 1.1.1
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.1.1 实现最小自然分页与原段还原

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-02, REQ-03, REQ-04, REQ-05, REQ-06
目标文件：pipeline/word_pages.py, tests/test_word_pages.py
依赖：-
检查点：cp-1.1.1

## 具体任务内容

1. `repaginate` 只读重排 `raw_data/黄賓虹年譜黄賓虹年譜1.doc`。
2. `export_paragraphs` 求页段交集并还原原文。
3. 验收：AC-06页界稳定，往返差异0。

## 禁止事项
限制：禁宏、保存及估页。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_word_pages.py
~~~
