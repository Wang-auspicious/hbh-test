---
id: digital-huangbinhong-task-1.1.3
project: digital-huangbinhong
description: Task 1.1.3
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.1.3 实现候选隔离、激活与完整回退

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-01, REQ-04, REQ-05, REQ-24
目标文件：pipeline/build.py, audit/gates.py, tests/test_checkpoint.py
依赖：1.1.2
检查点：cp-1.1.3

## 具体任务内容

1. `build` 隔离候选，`activate` 验齐原子切换。
2. `restore` 重启恢复A，`gates` 核阶段顺序。
3. 验收：AC-04中断B后A全量摘要不变。

## 禁止事项
限制：禁混读、代签。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_checkpoint.py
~~~
