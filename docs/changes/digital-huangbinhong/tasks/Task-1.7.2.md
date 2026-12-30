---
id: digital-huangbinhong-task-1.7.2
project: digital-huangbinhong
description: Task 1.7.2
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.2 构建九十一年旅程和城市全史

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-09, REQ-14, REQ-17, REQ-27
目标文件：scripts/build_journey.py, data/life_journey.json, tests/check_journey.py
生成产物：data/life_journey.json
依赖：1.7.1
检查点：cp-1.7.2

## 具体任务内容

1. `build_journey` 聚合居所、往返、迁居及城市全史。
2. `check_journey` 逐年核城市引用和事件键。
3. 验收：AC-17/27共91年29城，引用全命中。

## 禁止事项
限制：禁画题补遗入轨迹。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_journey.py && python tests/check_journey.py
~~~
