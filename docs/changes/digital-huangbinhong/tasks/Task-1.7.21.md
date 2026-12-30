---
id: digital-huangbinhong-task-1.7.21
project: digital-huangbinhong
description: Task 1.7.21
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.21 实现六栏笔墨大报和变法时间条

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-13, REQ-15, REQ-20
目标文件：web/screens/brush.js, tests/brush.test.js
依赖：1.6.3, 1.7.20, 1.7.9, 1.7.8
检查点：cp-1.7.21

## 具体任务内容

1. `renderBrush` 绘六栏双画、五笔七墨及热点。
2. `selectReform` 接五节点点击及Enter/Space。
3. 验收：AC-20默认1933，桌面高度≤900。

## 禁止事项
限制：禁隐藏裁切内容。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/brush.test.js
~~~
