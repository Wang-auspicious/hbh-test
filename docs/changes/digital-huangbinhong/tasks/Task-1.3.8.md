---
id: digital-huangbinhong-task-1.3.8
project: digital-huangbinhong
description: Task 1.3.8
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.3.8 实现主题、创作绑定与密度算法

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-10
目标文件：pipeline/themes.py, tests/test_themes.py
依赖：1.2.5
检查点：cp-1.3.8

## 具体任务内容

1. `tag_topics` 核主语，`bind_creations` 绑定子句。
2. `measure_density` 计算年月密度及五年基线。
3. 验收：AC-10基线10时3条799字判沉默。

## 禁止事项
限制：未知月不摊分。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_themes.py
~~~
