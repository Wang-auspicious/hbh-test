---
id: digital-huangbinhong-task-1.9.10
project: digital-huangbinhong
description: Task 1.9.10
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.9.10 封存正式集成候选并验证回退

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-01, REQ-04, REQ-05, REQ-24, REQ-27
目标文件：scripts/build_candidate.py, checkpoints/C5/current/manifest.json, tests/check_candidate.py
生成产物：checkpoints/C5/current/manifest.json
依赖：1.9.9, 1.8.3, 1.8.2
检查点：cp-1.9.10

## 具体任务内容

1. `build_candidate` 锁确认版本、入口、索引及数据。
2. `check_candidate` 注入中断、错版和缺件核恢复。
3. 验收：AC-04故障回退后全量摘要一致。

## 禁止事项
限制：禁验齐前激活。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_candidate.py && python tests/check_candidate.py
~~~
