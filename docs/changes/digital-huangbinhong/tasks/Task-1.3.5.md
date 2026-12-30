---
id: digital-huangbinhong-task-1.3.5
project: digital-huangbinhong
description: Task 1.3.5
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.3.5 实现地名消歧和居所日界

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-09
目标文件：pipeline/geography.py, tests/test_geography.py
依赖：1.2.5
检查点：cp-1.3.5

## 具体任务内容

1. `resolve_places` 据主语与动作四分地名。
2. `anchor_at` 按迁居实日查询交界居所。
3. 验收：AC-09《黄山图》无游历边。

## 禁止事项
限制：禁假元旦及画题推游历。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_geography.py
~~~
