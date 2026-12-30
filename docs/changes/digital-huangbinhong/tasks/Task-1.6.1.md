---
id: digital-huangbinhong-task-1.6.1
project: digital-huangbinhong
description: Task 1.6.1
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.6.1 核定本地图片来源与使用权

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-03, REQ-13, REQ-18, REQ-19, REQ-20, REQ-22, REQ-27
目标文件：scripts/build_assets.py, assets/manifest.json, tests/check_assets.py
生成产物：assets/manifest.json
依赖：1.5.5
检查点：cp-1.6.1

## 具体任务内容

1. `build_assets` 按六区登记本地图片及权利。
2. `check_assets` 逐图解码并核对象关联。
3. 验收：AC-03/27路径与解码成功率100%。

## 禁止事项
限制：禁外链及未授权图片。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_assets.py && python tests/check_assets.py
~~~
