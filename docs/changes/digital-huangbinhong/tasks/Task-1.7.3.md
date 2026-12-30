---
id: digital-huangbinhong-task-1.7.3
project: digital-huangbinhong
description: Task 1.7.3
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.3 生成概览统计和有据编辑标签

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-02, REQ-14, REQ-16, REQ-27
目标文件：scripts/build_overview.py, data/overview.json, data/custom_labels.json, tests/check_overview.py
生成产物：data/overview.json, data/custom_labels.json
依赖：1.7.1
检查点：cp-1.7.3

## 具体任务内容

1. `build_overview` 从原表生成统计与编辑标签。
2. `check_overview` 独立复算六指标并反查引文。
3. 验收：AC-27各指标与源数组长度差0。

## 禁止事项
限制：禁标签改数。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_overview.py && python tests/check_overview.py
~~~
