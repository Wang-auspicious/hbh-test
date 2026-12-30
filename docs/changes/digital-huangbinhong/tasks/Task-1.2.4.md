---
id: digital-huangbinhong-task-1.2.4
project: digital-huangbinhong
description: Task 1.2.4
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.2.4 构建简体全文与页段对齐负载

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-05, REQ-06
目标文件：scripts/build_text.py, data/text_alignment.json, data/simplified_text.json, tests/check_text.py
生成产物：data/text_alignment.json, data/simplified_text.json
依赖：1.2.2
检查点：cp-1.2.4

## 具体任务内容

1. `build_text` 读 `data/paras_with_pages.txt` 及页段表，逐段繁转简，写 `data/text_alignment.json`、`data/simplified_text.json`；`materialize_simplified` 按真实页界加锚并落盘目标 `data/huangbinhong_simplified.txt`。
2. `check_text` 独立回读两JSON、页界、`data/paras_with_pages.txt` 和 `data/huangbinhong_simplified.txt`，逐锚核位置，去锚比原段转换值。
3. 验收：AC-06映射与全文零差，缺件错锚失败。

## 禁止事项
限制：禁比例估锚及JSON替交全文。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_text.py && python tests/check_text.py
~~~
