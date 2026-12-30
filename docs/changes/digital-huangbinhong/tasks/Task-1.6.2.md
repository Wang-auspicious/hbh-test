---
id: digital-huangbinhong-task-1.6.2
project: digital-huangbinhong
description: Task 1.6.2
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.6.2 构建可直接打开的五屏交互原型

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-04, REQ-12, REQ-13, REQ-14, REQ-15, REQ-16, REQ-17, REQ-18, REQ-19, REQ-20, REQ-21, REQ-22
目标文件：scripts/build_prototype.py, prototype/index.html, tests/check_prototype.py
生成产物：prototype/index.html
依赖：1.5.5, 1.6.1
检查点：cp-1.6.2

## 具体任务内容

1. `build_prototype` 讨论后生成 `docs/changes/digital-huangbinhong/prototype/index.html`。
2. `check_prototype` 核交互，提交主对话迭代。
3. 验收：AC-04原型可直开，S2.4待定稿。

## 禁止事项
限制：禁写生产代码。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_prototype.py && python tests/check_prototype.py
~~~
