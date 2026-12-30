---
id: digital-huangbinhong-task-1.7.8
project: digital-huangbinhong
description: Task 1.7.8
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.8 生成统一纸墨色板与宣纸肌理

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-12, REQ-13
目标文件：scripts/build_paper.py, web/paper.css, tests/check_paper.py
生成产物：web/paper.css
依赖：1.6.3
检查点：cp-1.7.8

## 具体任务内容

1. `build_paper` 按定稿生成§13色板及字体栈。
2. `check_paper` 核7°/95°帘纹和SVG纸纹。
3. 验收：AC-13色阶、字体、滤镜差异0。

## 禁止事项
限制：禁外纹理及看板样式。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python scripts/build_paper.py && python tests/check_paper.py
~~~
