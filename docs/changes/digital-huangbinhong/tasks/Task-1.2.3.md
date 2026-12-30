---
id: digital-huangbinhong-task-1.2.3
project: digital-huangbinhong
description: Task 1.2.3
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.2.3 实现四层来源的五级短路判别

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-07
目标文件：pipeline/sources.py, tests/test_sources.py
依赖：1.2.1
检查点：cp-1.2.3

## 具体任务内容

1. `classify_source` 按S1.34–38返回来源及置信度。
2. `test_sources` 核署名及50/51/150/151字边界。
3. 验收：AC-07五级短路，逐条唯一。

## 禁止事项
限制：禁裸搜谱主。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_sources.py
~~~
