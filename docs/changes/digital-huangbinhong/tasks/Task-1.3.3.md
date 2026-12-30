---
id: digital-huangbinhong-task-1.3.3
project: digital-huangbinhong
description: Task 1.3.3
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.3.3 锁定六圈角色及跨圈证据

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-08
目标文件：scripts/build_circles.py, config/circles.json, tests/check_circles.py
生成产物：config/circles.json
依赖：1.3.2
检查点：cp-1.3.3

## 具体任务内容

1. `build_circles` 按人物锁定角色、页段及版本。
2. `check_circles` 从原证复算主圈和跨圈。
3. 验收：AC-08主圈唯一，同票按§08裁定。

## 禁止事项
限制：同事件不重复计票。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_circles.py && python tests/check_circles.py
~~~
