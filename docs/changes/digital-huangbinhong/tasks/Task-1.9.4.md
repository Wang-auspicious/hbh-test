---
id: digital-huangbinhong-task-1.9.4
project: digital-huangbinhong
description: Task 1.9.4
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.9.4 编写离线问答与跨屏续播断言

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-21, REQ-22, REQ-23, REQ-28
目标文件：tests/browser_assistant.py, tests/test_browser_assistant.py
依赖：1.8.3, 1.4.7
检查点：cp-1.9.4

## 具体任务内容

1. `W.offline` 用B09双服务问傅雷并核拒绝边界。
2. `W.assistant` 测拖点、徽标、查城续播及停A重发。
3. 验收：AC-21/22停A返回503，E仍可用。

## 禁止事项
限制：禁模拟成功。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_browser_assistant.py
~~~
