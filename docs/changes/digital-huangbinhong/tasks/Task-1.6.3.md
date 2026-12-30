---
id: digital-huangbinhong-task-1.6.3
project: digital-huangbinhong
description: Task 1.6.3
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.6.3 核实主对话确认的原型版本

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-04, REQ-13, REQ-16, REQ-20
目标文件：pipeline/prototype_gate.py, tests/test_prototype_gate.py
依赖：1.6.2
检查点：cp-1.6.3

## 具体任务内容

1. `require_confirmation` 核C3及用户明确确认版本。
2. `test_prototype_gate` 注入沉默、旧版及未定反馈。
3. 验收：AC-04仅同版定稿放行15卡。

## 禁止事项
限制：禁代用户确认。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_prototype_gate.py
~~~
