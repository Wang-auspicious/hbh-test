---
id: digital-huangbinhong-task-1.9.5
project: digital-huangbinhong
description: Task 1.9.5
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.9.5 建立十个画面的自动拒收断言

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-13, REQ-24, REQ-29
目标文件：audit/visual.py, tests/test_visual.py
依赖：1.9.1, 1.9.2, 1.9.3, 1.9.4
检查点：cp-1.9.5

## 具体任务内容

1. `assert_rendered` 实测十态几何、对比、端点及像素。
2. `assert_visual_coverage` 核候选和双视口画面键。
3. 验收：AC-29缺窄屏V08或任一禁项即失败。

## 禁止事项
限制：禁跨版补缺。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_visual.py
~~~
