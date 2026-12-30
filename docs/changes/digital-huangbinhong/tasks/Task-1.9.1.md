---
id: digital-huangbinhong-task-1.9.1
project: digital-huangbinhong
description: Task 1.9.1
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.9.1 编写运行健康与导航卷首断言

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-12, REQ-13, REQ-14, REQ-15, REQ-16, REQ-28
目标文件：tests/browser_shell.py, tests/test_browser_shell.py
依赖：1.8.3
检查点：cp-1.9.1

## 具体任务内容

1. `W.shell`、`W.tokens` 核B01五屏健康及纸墨。
2. `W.navigation`、`W.prologue` 核B02四宽与按键。
3. 验收：AC-12/13/14/16分判，错误0。

## 禁止事项
限制：合成键不证明系统放行。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_browser_shell.py
~~~
