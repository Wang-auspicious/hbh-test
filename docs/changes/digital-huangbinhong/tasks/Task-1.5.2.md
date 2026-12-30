---
id: digital-huangbinhong-task-1.5.2
project: digital-huangbinhong
description: Task 1.5.2
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.5.2 执行五套独立人物召回检验

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-08, REQ-26
目标文件：audit/person_recall.py, tests/test_person_recall.py
依赖：1.5.1
检查点：cp-1.5.2

## 具体任务内容

1. `person_recall` 核括注、姓氏差集及四类上下文。
2. `saturation` 算20段，`compare_blind` 比30条。
3. 验收：AC-26覆盖≥95%，末三均值＜5。

## 禁止事项
限制：禁复用抽取算法。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_person_recall.py
~~~
