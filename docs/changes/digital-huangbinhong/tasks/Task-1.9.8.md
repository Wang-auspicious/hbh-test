---
id: digital-huangbinhong-task-1.9.8
project: digital-huangbinhong
description: Task 1.9.8
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.9.8 实现候选锁定与选择性后台调度

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-01, REQ-04, REQ-24, REQ-28, REQ-29
目标文件：tests/batch.py, audit/delivery.py, tests/test_batch.py
依赖：1.9.7
检查点：cp-1.9.8

## 具体任务内容

1. `run_candidate` 锁候选，`A.delivery` 核同批交付。
2. `A.results` 注入依赖恢复、缺测及结果失效。
3. 验收：AC-01/24仅选failed、missing、stale。

## 禁止事项
限制：禁重跑有效通过项。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_batch.py
~~~
