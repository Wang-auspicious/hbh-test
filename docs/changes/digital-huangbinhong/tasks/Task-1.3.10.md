---
id: digital-huangbinhong-task-1.3.10
project: digital-huangbinhong
description: Task 1.3.10
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.3.10 生成逐事件多主题表

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-10
目标文件：scripts/build_topics.py, data/hbh_topics.json, tests/check_topics.py
生成产物：data/hbh_topics.json
依赖：1.3.9
检查点：cp-1.3.10

## 具体任务内容

1. `build_topics` 据正文与病历生成十五主题及兜底。
2. `check_topics` 核主键及S1.66–69正反例。
3. 验收：AC-10正文1:1，负例误触0。

## 禁止事项
限制：其他与具体主题互斥。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_topics.py && python tests/check_topics.py
~~~
