---
id: digital-huangbinhong-task-1.5.1
project: digital-huangbinhong
description: Task 1.5.1
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.5.1 冻结独立盲样与裁定规则

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-04, REQ-26
目标文件：audit/sampling.py, tests/test_sampling.py
依赖：1.4.9
检查点：cp-1.5.1

## 具体任务内容

1. `freeze_sample` 各用seed=42抽30正文、150事件。
2. `blind_label` 先盲标再揭预测并独立裁异。
3. 验收：AC-26样本可复现，缺裁定阻断。

## 禁止事项
限制：禁换样补抽。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_sampling.py
~~~
