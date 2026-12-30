---
id: digital-huangbinhong-task-1.9.9
project: digital-huangbinhong
description: Task 1.9.9
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.9.9 建立五层验收判定与证据汇总

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-01, REQ-04, REQ-24, REQ-25, REQ-26, REQ-27, REQ-28, REQ-29
目标文件：audit/acceptance.py, tests/test_acceptance.py
依赖：1.9.8
检查点：cp-1.9.9

## 具体任务内容

1. `acceptance` 核五层注册结果及独立身份。
2. `summarize` 汇总指标、排除项和物理待验项。
3. 验收：AC-24红线、缺测及失效均不放行。

## 禁止事项
限制：禁自签及预检代真机。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_acceptance.py
~~~
