---
id: digital-huangbinhong-task-1.1.2
project: digital-huangbinhong
description: Task 1.1.2
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.1.2 核实运行环境与文本编码

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-03, REQ-05
目标文件：pipeline/environment.py, tests/test_environment.py
依赖：1.1.1
检查点：cp-1.1.2

## 具体任务内容

1. `probe_environment` 核 `raw_data/黄賓虹年譜黄賓虹年譜1.doc` 及S1.307依赖。
2. `read_text`、`write_text` 往返中文样本。
3. 验收：AC-05缺项阻断，输出无BOM。

## 禁止事项
限制：禁改共享环境。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_environment.py
~~~
