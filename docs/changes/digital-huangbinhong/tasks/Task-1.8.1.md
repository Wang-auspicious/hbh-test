---
id: digital-huangbinhong-task-1.8.1
project: digital-huangbinhong
description: Task 1.8.1
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.8.1 串行接通五屏与共享状态

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-01, REQ-12, REQ-14, REQ-15, REQ-21, REQ-22
目标文件：web/app.js, tests/app.test.js
依赖：1.7.10, 1.7.14, 1.7.16, 1.7.19, 1.7.21, 1.7.22, 1.7.7, 1.7.8
检查点：cp-1.8.1

## 具体任务内容

1. `mountApp` 串接五屏、导航、书童及resize。
2. `HBH.onMention` 按实体键直达档案或查城。
3. 验收：AC-12/14激活唯一，直达保留进度。

## 禁止事项
限制：禁重复挂载及热区遮挡。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/app.test.js
~~~
