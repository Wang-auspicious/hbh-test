---
id: digital-huangbinhong-task-1.8.2
project: digital-huangbinhong
description: Task 1.8.2
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.8.2 生成唯一正式展厅入口

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-01, REQ-12, REQ-13, REQ-14, REQ-15, REQ-21
目标文件：scripts/build_entry.py, web/index.html, tests/check_entry.py
生成产物：web/index.html
依赖：1.8.1
检查点：cp-1.8.2

## 具体任务内容

1. `build_entry` 挂五固定层及同批六份JS。
2. `check_entry` 回读入口核本地引用和加载顺序。
3. 验收：AC-14各载一次，E与直开均可用。

## 禁止事项
限制：禁替身页及内联副本。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_entry.py && python tests/check_entry.py
~~~
