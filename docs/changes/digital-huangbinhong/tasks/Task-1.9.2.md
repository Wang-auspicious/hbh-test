---
id: digital-huangbinhong-task-1.9.2
project: digital-huangbinhong
description: Task 1.9.2
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.9.2 编写舆图播放与接管断言

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-17, REQ-22, REQ-28
目标文件：tests/browser_map.py, tests/test_browser_map.py
依赖：1.8.3
检查点：cp-1.9.2

## 具体任务内容

1. `W.map` 实测B03铺底、城市及2999/3000ms帧。
2. `assert_takeover` 核B04四年跳转、查城及引线。
3. 验收：AC-17端点锁定，28城失败。

## 禁止事项
限制：禁页面自报代测。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_browser_map.py
~~~
