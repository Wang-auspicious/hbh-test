---
id: digital-huangbinhong-task-1.10.1
project: digital-huangbinhong
description: Task 1.10.1
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.10.1 执行唯一注册批次并判定交付

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-01, REQ-04, REQ-24, REQ-25, REQ-26, REQ-27, REQ-28, REQ-29
目标文件：tests/run_acceptance.py, tests/test_run_acceptance.py
依赖：1.9.10
检查点：cp-1.10.1

## 具体任务内容

1. `run_acceptance` 校验参数并后台调度单批。
2. `acceptance` 由QA独立核注册结果、复验签署。
3. 验收：AC-24五层必检全过才交付。

## 禁止事项
限制：禁作者自签或另开批次。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/run_acceptance.py --candidate checkpoints/C5/current/manifest.json --registry tests/registry.json --select failed,missing,stale --background
~~~
