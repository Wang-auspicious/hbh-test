---
id: digital-huangbinhong-task-1.9.6
project: digital-huangbinhong
description: Task 1.9.6
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.9.6 汇合唯一无头浏览器注册套件

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-12, REQ-13, REQ-14, REQ-15, REQ-16, REQ-17, REQ-18, REQ-19, REQ-20, REQ-21, REQ-22, REQ-28, REQ-29
目标文件：tests/browser_suite.py, tests/test_browser_suite.py
依赖：1.9.5
检查点：cp-1.9.6

## 具体任务内容

1. `run_views` 复用单个隔离无头Chromium 145.0.7632.6，直载E的 `web/index.html`，先1440×900后1100×800各跑B01–09及V01–V10；独立重置，联动保留。
2. `assert_visual_coverage`、`assert_rendered` 逐键核20组合及独立轮播；B02按S3.1实按 `]` 五次核hash、激活项及三种编辑负例。
3. 验收：AC-28逐项通过，AC-29缺一失败；截键替代失效失败，物理未测待验。

## 禁止事项
限制：禁第二套件、前台窗口、抢焦点、个人配置、资源管理器重开及系统打印窗口。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_browser_suite.py
~~~
