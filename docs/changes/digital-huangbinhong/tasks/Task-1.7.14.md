---
id: digital-huangbinhong-task-1.7.14
project: digital-huangbinhong
description: Task 1.7.14
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.14 整合通幅舆图与暂停探索

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-14, REQ-15, REQ-17, REQ-22
目标文件：web/screens/map.js, tests/map.test.js
依赖：1.6.3, 1.7.11, 1.7.12, 1.7.13, 1.7.8
检查点：cp-1.7.14

## 具体任务内容

1. `mountMap` 通幅铺底，`seek` 同步跳年。
2. `selectCity` 暂停查全史，缩放平移重绘引线。
3. 验收：AC-17四年同步，缩放0.72–2.45。

## 禁止事项
限制：禁白条、滚轮穿透。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/map.test.js
~~~
