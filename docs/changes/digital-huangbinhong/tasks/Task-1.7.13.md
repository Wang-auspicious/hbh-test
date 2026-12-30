---
id: digital-huangbinhong-task-1.7.13
project: digital-huangbinhong
description: Task 1.7.13
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.13 实现流式年表和跨栏引线

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-15, REQ-17
目标文件：web/screens/map_notes.js, tests/map_notes.test.js
依赖：1.6.3, 1.7.2, 1.7.9
检查点：cp-1.7.13

## 具体任务内容

1. `renderNotes` 按地友作世逐显至多五条。
2. `drawLeaders` 投影城市圆心至标签中线。
3. 验收：AC-17步长76px，一条一线。

## 禁止事项
限制：查城清线，禁残留旧年。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/map_notes.test.js
~~~
