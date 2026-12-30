---
id: digital-huangbinhong-task-1.7.4
project: digital-huangbinhong
description: Task 1.7.4
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.4 构建实景首访序列和作品旁列

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-14, REQ-18, REQ-27
目标文件：scripts/build_atlas.py, data/atlas.json, tests/check_atlas.py
生成产物：data/atlas.json
依赖：1.7.1
检查点：cp-1.7.4

## 具体任务内容

1. `build_atlas` 据首访原证生成实景及八类作品。
2. `check_atlas` 比旁列与目录作品键集合。
3. 验收：AC-18共18处212件，多图计一次。

## 禁止事项
限制：禁画题推首访。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_atlas.py && python tests/check_atlas.py
~~~
