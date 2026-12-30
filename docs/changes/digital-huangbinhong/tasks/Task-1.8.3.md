---
id: digital-huangbinhong-task-1.8.3
project: digital-huangbinhong
description: Task 1.8.3
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.8.3 独立核验展示数据和本地资源守恒

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-03, REQ-14, REQ-24, REQ-27
目标文件：audit/contracts.py, tests/test_contracts.py
依赖：1.8.2, 1.6.1, 1.4.5
检查点：cp-1.8.3

## 具体任务内容

1. `check_contracts` 回读JSON、六JS及两TXT复算统计。
2. `A.contracts` 核旅程、原话、逐人交游及资源。
3. 验收：AC-27偏差、断链及死数据0。

## 禁止事项
限制：禁总量掩盖错圈。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_contracts.py
~~~
