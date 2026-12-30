---
id: digital-huangbinhong-task-1.7.9
project: digital-huangbinhong
description: Task 1.7.9
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.9 实现五屏单一状态与导航生命周期

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-12, REQ-14, REQ-15, REQ-22
目标文件：web/store.js, tests/store.test.js
依赖：1.6.3, 1.7.1
检查点：cp-1.7.9

## 具体任务内容

1. `reduce` 统一写状态，`navigate` 同步五屏hash。
2. `handleKey` 核Alt+Tab和 `]` 及三种编辑例外。
3. 验收：AC-14激活唯一，离屏停帧。

## 禁止事项
限制：禁隐藏层响应。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/store.test.js
~~~
