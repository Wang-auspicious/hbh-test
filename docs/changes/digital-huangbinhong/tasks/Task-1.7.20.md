---
id: digital-huangbinhong-task-1.7.20
project: digital-huangbinhong
description: Task 1.7.20
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.20 实现积墨单次映射与墨阶联动

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-15, REQ-20
目标文件：web/screens/ink.js, tests/ink.test.js
依赖：1.6.3, 1.7.6
检查点：cp-1.7.20

## 具体任务内容

1. `paintInk` 按遍数从原图单次映射四滤镜。
2. `highlightTone` 联动双画墨阶及文案。
3. 验收：AC-20第7/8/12遍微点0/5/25。

## 禁止事项
限制：仅1.7.6通过仍阻断。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/ink.test.js
~~~
