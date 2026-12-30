---
id: digital-huangbinhong-task-1.4.8
project: digital-huangbinhong
description: Task 1.4.8
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.4.8 绑定原件与结构化数据验收断言

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-02, REQ-03, REQ-05, REQ-06, REQ-07, REQ-08, REQ-09, REQ-10, REQ-11
目标文件：tests/data_cases.py, tests/test_data_cases.py
依赖：1.4.7, 1.4.2, 1.3.12, 1.3.7
检查点：cp-1.4.8

## 具体任务内容

1. `D.inputs` 只读核 `raw_data/黄賓虹年譜黄賓虹年譜1.doc`。
2. `D.pages_dates` 联查两TXT及§05–11原证。
3. 验收：AC-02、03、05–11逐项定位差异。

## 禁止事项
限制：资源就绪后另核。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_data_cases.py
~~~
