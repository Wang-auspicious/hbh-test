---
id: digital-huangbinhong-task-1.7.10
project: digital-huangbinhong
description: Task 1.7.10
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.10 实现卷首展陈与两种启卷操作

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-13, REQ-15, REQ-16
目标文件：web/screens/prologue.js, tests/prologue.test.js
依赖：1.6.3, 1.7.9, 1.7.3, 1.7.8
检查点：cp-1.7.10

## 具体任务内容

1. `renderPrologue` 据概览绘肖像、双印及八层文字。
2. `openMap` 接按钮和Enter，核四宽布局。
3. 验收：AC-16列数2/2/2/1，均进#map。

## 禁止事项
限制：禁裁切启卷入口。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/prologue.test.js
~~~
