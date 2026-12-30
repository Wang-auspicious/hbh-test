---
id: digital-huangbinhong-task-1.7.6
project: digital-huangbinhong
description: Task 1.7.6
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.6 生成笔墨图注、引文与变法节点

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-02, REQ-14, REQ-20, REQ-27
目标文件：scripts/build_brush.py, data/brush.json, tests/check_brush.py
生成产物：data/brush.json
依赖：1.7.1
检查点：cp-1.7.6

## 具体任务内容

1. `build_brush` 绑定双画图注、热点及五个节点。
2. `check_brush` 逐句据行号反查全文原段。
3. 验收：AC-27原话命中100%，缺证阻断。

## 禁止事项
限制：禁示意比例冒充实测。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_brush.py && python tests/check_brush.py
~~~
