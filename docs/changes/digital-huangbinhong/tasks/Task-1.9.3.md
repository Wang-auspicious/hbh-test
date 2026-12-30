---
id: digital-huangbinhong-task-1.9.3
project: digital-huangbinhong
description: Task 1.9.3
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.9.3 编写山水、长河和笔墨交互断言

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-15, REQ-18, REQ-19, REQ-20, REQ-28
目标文件：tests/browser_art.py, tests/test_browser_art.py
依赖：1.8.3
检查点：cp-1.9.3

## 具体任务内容

1. `W.atlas`、`W.river` 核B05–07作品、卡槽及聚光。
2. `W.brush` 测像素，`W.screens` 逐屏采帧。
3. 验收：AC-15十组齐，AC-18–20分判。

## 禁止事项
限制：禁AC-28代逐屏断言。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_browser_art.py
~~~
