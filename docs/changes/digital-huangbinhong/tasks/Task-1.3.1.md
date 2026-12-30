---
id: digital-huangbinhong-task-1.3.1
project: digital-huangbinhong
description: Task 1.3.1
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.3.1 实现人物归一和动作级交游抽取

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-08
目标文件：pipeline/people.py, tests/test_people.py
依赖：1.2.5, 1.2.6
检查点：cp-1.3.1

## 具体任务内容

1. `extract_mentions` 按最长别名匹配原文范围。
2. `extract_interactions` 三滤后按动作分十一类。
3. 验收：AC-08研究源、纯仿古交游0。

## 禁止事项
限制：禁自由分词造人。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_people.py
~~~
