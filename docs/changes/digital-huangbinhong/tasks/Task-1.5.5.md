---
id: digital-huangbinhong-task-1.5.5
project: digital-huangbinhong
description: Task 1.5.5
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.5.5 汇总独立质量并锁定数据检查点

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-01, REQ-04, REQ-24, REQ-25, REQ-26, REQ-27
目标文件：audit/independent.py, tests/test_independent.py
依赖：1.5.2, 1.5.3, 1.5.4, 1.7.7
检查点：cp-1.5.5

## 具体任务内容

1. `evaluate_gold` 等1.5.2、1.5.3、1.5.4及1.7.7通过，由非抽取作者独立复算G01–10、五套正交、主题交游及关系盲评。
2. `A.gold` 回读同批两TXT、六JS、原表、图谱和索引，预检展示契约，锁定金标与差异处理，恢复后逐文件核摘要。
3. 验收：AC-25/26及契约预检全过才归档C3；缺件、未决或恢复失败阻断原型。

## 禁止事项
限制：禁跳过1.7.7、混版、代签及等待后续界面。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_independent.py
~~~
