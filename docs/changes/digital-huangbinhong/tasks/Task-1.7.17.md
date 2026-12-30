---
id: digital-huangbinhong-task-1.7.17
project: digital-huangbinhong
description: Task 1.7.17
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.17 计算六圈河带、墨点和安全卡槽

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-13, REQ-19
目标文件：web/screens/river_layout.js, tests/river_layout.test.js
依赖：1.6.3, 1.7.5, 1.7.8
检查点：cp-1.7.17

## 具体任务内容

1. `stackRiver` 按六圈年次开方平滑堆叠。
2. `placeDots` 定位峰年，`assignSlots` 贪心占槽。
3. 验收：AC-19共295点，12卡66对交集0。

## 禁止事项
限制：禁提及峰年代交往。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/river_layout.test.js
~~~
