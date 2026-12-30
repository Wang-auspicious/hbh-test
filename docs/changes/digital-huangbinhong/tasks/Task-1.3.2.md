---
id: digital-huangbinhong-task-1.3.2
project: digital-huangbinhong
description: Task 1.3.2
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.3.2 构建规范身份和唯一别名映射

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-08
目标文件：scripts/build_aliases.py, data/alias_map.json, tests/check_aliases.py
生成产物：data/alias_map.json
依赖：1.3.1
检查点：cp-1.3.2

## 具体任务内容

1. `build_aliases` 合并生卒括注、字号及21本人别名。
2. `check_aliases` 核三组异名与陈三立字号。
3. 验收：AC-08别名碰撞、丢失均0。

## 禁止事项
限制：禁重键覆盖。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_aliases.py && python tests/check_aliases.py
~~~
