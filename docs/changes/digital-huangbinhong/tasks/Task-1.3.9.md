---
id: digital-huangbinhong-task-1.3.9
project: digital-huangbinhong
description: Task 1.3.9
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.3.9 全量导出并核定疾病候选

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-10
目标文件：scripts/build_health.py, audit/results/health_candidates.json, tests/check_health.py
生成产物：audit/results/health_candidates.json
依赖：1.3.8
检查点：cp-1.3.9

## 具体任务内容

1. `build_health` 导出全部病悼候选及页段。
2. `check_health` 逐条反查主语与裁定依据。
3. 验收：AC-10他人病逝误收及漏核均0。

## 禁止事项
限制：亲属单列，未决阻断。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_health.py && python tests/check_health.py
~~~
