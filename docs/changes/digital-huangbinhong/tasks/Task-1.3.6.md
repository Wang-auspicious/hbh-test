---
id: digital-huangbinhong-task-1.3.6
project: digital-huangbinhong
description: Task 1.3.6
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.3.6 生成地理词典和四类地点记录

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-09
目标文件：scripts/build_locations.py, data/places.json, data/hbh_locations.json, tests/check_locations.py
生成产物：data/places.json, data/hbh_locations.json
依赖：1.3.5
检查点：cp-1.3.6

## 具体任务内容

1. `build_locations` 归并旧称并写坐标、语义及原证。
2. `check_locations` 核±6/35字及12名胜。
3. 验收：AC-09坐标越界、名胜居住均0。

## 禁止事项
限制：禁宁闽单字匹配。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_locations.py && python tests/check_locations.py
~~~
