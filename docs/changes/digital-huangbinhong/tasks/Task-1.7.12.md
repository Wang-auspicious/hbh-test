---
id: digital-huangbinhong-task-1.7.12
project: digital-huangbinhong
description: Task 1.7.12
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.12 实现城市节点和迁居往返双轨

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-13, REQ-17
目标文件：web/screens/map_routes.js, tests/map_routes.test.js
依赖：1.6.3, 1.7.2, 1.7.8
检查点：cp-1.7.12

## 具体任务内容

1. `drawCities` 依全史计数绘节点与标签。
2. `drawRoutes` 绘四段加权红线及三态青轨。
3. 验收：AC-17共29城含12重要城，轨迹留痕。

## 禁止事项
限制：静默年不推进红线。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/map_routes.test.js
~~~
