---
id: digital-huangbinhong-task-1.7.1
project: digital-huangbinhong
description: Task 1.7.1
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.1 实现同批展示数据投影

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-05, REQ-12, REQ-14, REQ-27
目标文件：pipeline/publish_data.py, tests/test_publish_data.py
依赖：1.4.9
检查点：cp-1.7.1

## 具体任务内容

1. `build_views` 只等1.4.9通过，读取同批C2原表、图谱、清单及第一层结果，核版本和完整性。
2. `project_views` 输出旅程、概览、标签、山水、交游、笔墨六份数据；`test_publish_data` 注入缺表、混版及标签改数。
3. 验收：AC-04/27仅凭合格C2数据即可投影，第一层未过或负例命中均失败。

## 禁止事项
限制：C3归档前仅做数据投影，不等待原型、批准或资产，不写正式界面。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_publish_data.py
~~~
