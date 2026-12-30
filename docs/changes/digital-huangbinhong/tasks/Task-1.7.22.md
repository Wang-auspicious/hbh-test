---
id: digital-huangbinhong-task-1.7.22
project: digital-huangbinhong
description: Task 1.7.22
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.7.22 实现全站书童、会话与实体直达

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-21, REQ-22, REQ-23
目标文件：web/assistant.js, tests/assistant.test.js
依赖：1.6.3, 1.7.9, 1.4.7, 1.7.2, 1.7.5, 1.7.8
检查点：cp-1.7.22

## 具体任务内容

1. `moveAvatar` 判拖点，`placeDialog` 向内避让。
2. `sendQuestion` 同源问答，`renderAnswer` 发有据徽标。
3. 验收：AC-22位移＞4只拖，七轮留六。

## 禁止事项
限制：禁直连A及旧响应覆盖。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
node --test tests/assistant.test.js
~~~
