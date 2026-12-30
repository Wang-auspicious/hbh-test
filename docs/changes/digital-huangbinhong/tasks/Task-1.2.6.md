---
id: digital-huangbinhong-task-1.2.6
project: digital-huangbinhong
description: Task 1.2.6
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.2.6 生成逐事件来源证据表

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-07
目标文件：scripts/build_sources.py, data/hbh_source_layer.json, tests/check_sources.py
生成产物：data/hbh_source_layer.json
依赖：1.2.5
检查点：cp-1.2.6

## 具体任务内容

1. `build_sources` 逐事件写分类、置信度及命中范围。
2. `check_sources` 按键复核署名与规则。
3. 验收：AC-07正文来源1:1，差异0。

## 禁止事项
限制：禁回写事件掩差。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_sources.py && python tests/check_sources.py
~~~
