---
id: digital-huangbinhong-task-1.7.7
project: digital-huangbinhong
description: Task 1.7.7
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.7 统一封装六份外置展示脚本

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-12, REQ-14, REQ-27
目标文件：scripts/build_views.py, web/data/views.json, tests/check_views.py
生成产物：web/data/views.json
依赖：1.7.2, 1.7.3, 1.7.4, 1.7.5, 1.7.6
检查点：cp-1.7.7

## 具体任务内容

1. `build_views` 合六源JSON写 `web/data/views.json`；`materialize_views` 逐一落盘目标 `web/data/life_journey.js`、`web/data/hbh_overview_data.js`、`web/data/hbh_custom_labels.js`、`web/data/hbh_atlas_data.js`、`web/data/hbh_river_data.js`、`web/data/hbh_brush_data.js`。
2. `check_views` 独立逐文件回读六JS及JSON，对照1.7.2–6源值、版本和唯一赋值；读 `data/paras_with_pages.txt`、`data/huangbinhong_simplified.txt` 核引文。
3. 验收：AC-27逐份深等，缺一阻断1.5.5。

## 禁止事项
限制：禁JSON替交JS及内联副本。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_views.py && python tests/check_views.py
~~~
