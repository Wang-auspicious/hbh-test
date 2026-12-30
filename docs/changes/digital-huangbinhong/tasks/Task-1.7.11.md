---
id: digital-huangbinhong-task-1.7.11
project: digital-huangbinhong
description: Task 1.7.11
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.11 实现舆图变速时钟和跟随镜头

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-15, REQ-17, REQ-22
目标文件：web/screens/map_clock.js, tests/map_clock.test.js
依赖：1.6.3, 1.7.9, 1.7.2
检查点：cp-1.7.11

## 具体任务内容

1. `buildScenes` 按路程和记录数生成OFFS。
2. `cameraAt` 依分期及距离计算跟随变换。
3. 验收：AC-17定帧3000ms，时长符合§17。

## 禁止事项
限制：禁等时跳年、在途缓动。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/map_clock.test.js
~~~
