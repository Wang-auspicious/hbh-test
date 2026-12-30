---
id: digital-huangbinhong-task-1.3.12
project: digital-huangbinhong
description: Task 1.3.12
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.3.12 计算年月叙事密度与沉默期

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-10
目标文件：scripts/build_density.py, data/hbh_density.json, tests/check_density.py
生成产物：data/hbh_density.json
依赖：1.3.8
检查点：cp-1.3.12

## 具体任务内容

1. `build_density` 按年月统计事件及去锚字数。
2. `check_density` 重算91年与前五年均值。
3. 验收：AC-10低于40%且不足800字才判沉默。

## 禁止事项
限制：禁预填沉默年。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_density.py && python tests/check_density.py
~~~
