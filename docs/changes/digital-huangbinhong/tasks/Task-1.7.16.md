---
id: digital-huangbinhong-task-1.7.16
project: digital-huangbinhong
description: Task 1.7.16
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.16 实现十八木牌与双层作品查看器

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-14, REQ-15, REQ-18
目标文件：web/screens/atlas.js, tests/atlas.test.js
依赖：1.6.3, 1.7.15, 1.7.8
检查点：cp-1.7.16

## 具体任务内容

1. `renderAtlas` 绘18竖牌及八类作品旁列。
2. `openViewer` 接黄山、分类、单作与立轴窗。
3. 验收：AC-18共212件，开窗暂停0.22，闭窗续播。

## 禁止事项
限制：多图不重复计件。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/atlas.test.js
~~~
