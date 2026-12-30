---
id: digital-huangbinhong-task-1.3.7
project: digital-huangbinhong
description: Task 1.3.7
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.3.7 构建四个定居期和逐日锚点

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-09
目标文件：scripts/build_residences.py, data/hbh_residences.json, tests/check_residences.py
生成产物：data/hbh_residences.json
依赖：1.3.6
检查点：cp-1.3.7

## 具体任务内容

1. `build_residences` 按迁居原证划四期区间。
2. `check_residences` 遍历91年逐日及年度锚点。
3. 验收：AC-09无重叠缺口，交界归新居。

## 禁止事项
限制：未决日界不得填补。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_residences.py && python tests/check_residences.py
~~~
