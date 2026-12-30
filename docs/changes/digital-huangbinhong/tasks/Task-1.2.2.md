---
id: digital-huangbinhong-task-1.2.2
project: digital-huangbinhong
description: Task 1.2.2
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.2.2 实现繁简对齐与编年日期解析

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-05, REQ-06
目标文件：pipeline/chronology.py, tests/test_chronology.py
依赖：1.2.1
检查点：cp-1.2.2

## 具体任务内容

1. `simplify` 对齐原段，`split_events` 拆粘连年头。
2. `parse_date` 解析闰月、廿卅及模糊日期。
3. 验收：AC-06无回跳，卒后补遗隔离。

## 禁止事项
限制：禁猜偏移及虚填日期。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_chronology.py
~~~
