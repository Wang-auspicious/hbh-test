---
id: digital-huangbinhong-task-1.7.18
project: digital-huangbinhong
description: Task 1.7.18
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.18 实现四十八人生命线和桑基流量

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-15, REQ-19
目标文件：web/screens/lifelines.js, tests/lifelines.test.js
依赖：1.6.3, 1.7.5
检查点：cp-1.7.18

## 具体任务内容

1. `buildLifelines` 按交往总次选48人绘甘特。
2. `buildFlows` 按原始形态次数绘桑基流带。
3. 验收：AC-19选张善孖余47行透明度0.16。

## 禁止事项
限制：仅1.7.5通过仍阻断。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/lifelines.test.js
~~~
