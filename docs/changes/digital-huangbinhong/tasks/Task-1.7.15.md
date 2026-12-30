---
id: digital-huangbinhong-task-1.7.15
project: digital-huangbinhong
description: Task 1.7.15
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.15 实现实景游踪曲线和六次停笔

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-15, REQ-18
目标文件：web/screens/atlas_trail.js, tests/atlas_trail.test.js
依赖：1.6.3, 1.7.4, 1.7.9
检查点：cp-1.7.15

## 具体任务内容

1. `buildTrail` 按首访序列采样700点生成曲线。
2. `advanceTrail` 推笔锋并在六处停笔浮注。
3. 验收：AC-18行进16.5秒，六停各1.6秒。

## 禁止事项
限制：隐显不重置进度。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/atlas_trail.test.js
~~~
