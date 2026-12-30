---
id: digital-huangbinhong-task-1.2.1
project: digital-huangbinhong
description: Task 1.2.1
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.2.1 构建自然页界和可逆原段负载

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-02, REQ-03, REQ-05, REQ-06
目标文件：scripts/build_pages.py, data/page_boundaries.json, data/paragraphs.json, tests/check_pages.py
生成产物：data/page_boundaries.json, data/paragraphs.json
依赖：1.1.3
检查点：cp-1.2.1

## 具体任务内容

1. `build_pages` 只读重排 `raw_data/黄賓虹年譜黄賓虹年譜1.doc`，写 `data/page_boundaries.json`、`data/paragraphs.json`；`materialize_paragraphs` 落盘目标 `data/paras_with_pages.txt`，按起页写可逆TSV。
2. `check_pages` 独立重开原件，逐文件回读两JSON及 `data/paras_with_pages.txt`，核页界、起页、跨页拼合及原文。
3. 验收：AC-06三文件齐全，逐页逐段差异0，缺一失败。

## 禁止事项
限制：禁估页、重段及JSON替交TXT。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_pages.py && python tests/check_pages.py
~~~
