---
id: digital-huangbinhong-task-1.2.5
project: digital-huangbinhong
description: Task 1.2.5
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.2.5 构建可反查的正文事件主表

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-02, REQ-05, REQ-06, REQ-07
目标文件：scripts/build_events.py, data/hbh_events_raw.json, tests/check_events.py
生成产物：data/hbh_events_raw.json
依赖：1.2.4, 1.2.3
检查点：cp-1.2.5

## 具体任务内容

1. `build_events` 按原段位置切正文并标来源、补遗。
2. `check_events` 由事件键反查页段及日期。
3. 验收：AC-06覆盖91年，年份回跳0。

## 禁止事项
限制：序言世系不入正文。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_events.py && python tests/check_events.py
~~~
