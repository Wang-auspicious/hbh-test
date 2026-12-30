---
id: digital-huangbinhong-task-1.5.3
project: digital-huangbinhong
description: Task 1.5.3
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.5.3 独立复算交游比例与主题误报

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-08, REQ-10, REQ-26
目标文件：audit/theme_quality.py, tests/test_theme_quality.py
依赖：1.5.1
检查点：cp-1.5.3

## 具体任务内容

1. `theme_quality` 盲核七主题及其他交游占比。
2. `scan_priors` 查佛禅等高频遗漏。
3. 验收：AC-26各误报≤5%，其他≤15%。

## 禁止事项
限制：禁跨类平均抵消。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_theme_quality.py
~~~
