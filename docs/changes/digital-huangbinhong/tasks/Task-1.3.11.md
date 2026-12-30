---
id: digital-huangbinhong-task-1.3.11
project: digital-huangbinhong
description: Task 1.3.11
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.3.11 构建创作动作和独立作品目录

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-02, REQ-10, REQ-18
目标文件：scripts/build_creations.py, data/hbh_creations.json, data/artworks.json, tests/check_creations.py
生成产物：data/hbh_creations.json, data/artworks.json
依赖：1.3.8, 1.3.2, 1.3.6
检查点：cp-1.3.11

## 具体任务内容

1. `build_creations` 就近绑定2–40字题名与本人动作。
2. `check_creations` 核六类动作、六题材及关联键。
3. 验收：AC-10非本人文献误收0。

## 禁止事项
限制：同作多图只计一次。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_creations.py && python tests/check_creations.py
~~~
