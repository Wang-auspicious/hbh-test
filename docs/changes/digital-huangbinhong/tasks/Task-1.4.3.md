---
id: digital-huangbinhong-task-1.4.3
project: digital-huangbinhong
description: Task 1.4.3
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.4.3 隔离外部画史综述和年谱事实

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-02, REQ-23
目标文件：scripts/build_cards.py, data/art_history_cards.json, tests/check_cards.py
生成产物：data/art_history_cards.json
依赖：1.2.6, 1.3.11
检查点：cp-1.4.3

## 具体任务内容

1. `build_cards` 单列综述出处、引文及适用范围。
2. `check_cards` 核画史标识与年谱事实差集。
3. 验收：AC-02主源唯一，综述混入0。

## 禁止事项
限制：禁综述回填图边。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_cards.py && python tests/check_cards.py
~~~
