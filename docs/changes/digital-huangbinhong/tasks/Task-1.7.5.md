---
id: digital-huangbinhong-task-1.7.5
project: digital-huangbinhong
description: Task 1.7.5
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.5 构建六圈逐年交游和人物档案

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-08, REQ-14, REQ-19, REQ-27
目标文件：scripts/build_river.py, data/river.json, tests/check_river.py
生成产物：data/river.json
依赖：1.7.1
检查点：cp-1.7.5

## 具体任务内容

1. `build_river` 依核验动作聚合六圈及个人档案。
2. `check_river` 复算逐年形态、峰年和前48排序。
3. 验收：AC-19/27共295人，年总守恒。

## 禁止事项
限制：仅提及者不入河。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_river.py && python tests/check_river.py
~~~
