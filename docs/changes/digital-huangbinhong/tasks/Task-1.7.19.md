---
id: digital-huangbinhong-task-1.7.19
project: digital-huangbinhong
description: Task 1.7.19
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.19 联动长河双视图与三态深读栏

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-14, REQ-15, REQ-19, REQ-22
目标文件：web/screens/river.js, tests/river.test.js
依赖：1.6.3, 1.7.17, 1.7.18, 1.7.9
检查点：cp-1.7.19

## 具体任务内容

1. `selectScope` 联动双视图及全景、圈层、个人态。
2. `renderProfile` 从原交往生成档案及直方图。
3. 验收：AC-19筛圈余带0.24，余点0.12。

## 禁止事项
限制：禁编造逸闻。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/river.test.js
~~~
