---
id: digital-huangbinhong-task-1.9.7
project: digital-huangbinhong
description: Task 1.9.7
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.9.7 登记二十九条需求与验收输入

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-01, REQ-02, REQ-03, REQ-04, REQ-05, REQ-06, REQ-07, REQ-08, REQ-09, REQ-10, REQ-11, REQ-12, REQ-13, REQ-14, REQ-15, REQ-16, REQ-17, REQ-18, REQ-19, REQ-20, REQ-21, REQ-22, REQ-23, REQ-24, REQ-25, REQ-26, REQ-27, REQ-28, REQ-29
目标文件：scripts/build_registry.py, tests/registry.json, tests/check_registry.py
生成产物：tests/registry.json
依赖：1.9.6, 1.4.8, 1.4.9, 1.5.5, 1.8.3, 1.4.7
检查点：cp-1.9.7

## 具体任务内容

1. `build_registry` 绑定同号REQ、P、AC及责任函数。
2. `check_registry` 核精确输入、依赖、视口和结果键。
3. 验收：29项无漏绑，浏览器套件唯一。

## 禁止事项
限制：禁局部构建对充当注册套件。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_registry.py && python tests/check_registry.py
~~~
