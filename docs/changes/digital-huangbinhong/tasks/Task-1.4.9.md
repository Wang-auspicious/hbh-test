---
id: digital-huangbinhong-task-1.4.9
project: digital-huangbinhong
description: Task 1.4.9
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.4.9 执行十组完整性逐项零违约检查

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-04, REQ-24, REQ-25
目标文件：audit/integrity.py, tests/test_integrity.py
依赖：1.4.8
检查点：cp-1.4.9

## 具体任务内容

1. `check_integrity` 全量扫描G01–10各细项。
2. `A.integrity` 注入一条悬空目标核G10为1。
3. 验收：AC-25逐项count=0才放行。

## 禁止事项
限制：缺件空表未测不计零。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_integrity.py
~~~
