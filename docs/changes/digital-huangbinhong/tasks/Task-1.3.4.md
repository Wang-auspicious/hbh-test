---
id: digital-huangbinhong-task-1.3.4
project: digital-huangbinhong
description: Task 1.3.4
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.3.4 构建人物画像和十一类交游表

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-08
目标文件：scripts/build_social.py, data/hbh_persons.json, data/hbh_interactions.json, tests/check_social.py
生成产物：data/hbh_persons.json, data/hbh_interactions.json
依赖：1.3.3, 1.2.6
检查点：cp-1.3.4

## 具体任务内容

1. `build_social` 分计原文提及与核验动作画像。
2. `check_social` 复算1930提及10次、1940通信2次。
3. 验收：AC-08峰年1940，其他≤15%。

## 禁止事项
限制：禁提及代交往。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_social.py && python tests/check_social.py
~~~
