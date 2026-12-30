---
id: digital-huangbinhong-task-1.4.7
project: digital-huangbinhong
description: Task 1.4.7
type: tasks
version: 1.0.0
status: frozen
depends_on: [tasks@1.0.7]
updated_at: 2026-12-22T23:58:53.946Z
---

# Task 1.4.7 实现本地问答协议与逐句引证

实现：core-builder
独立验收：qa-visual-verifier
对应需求：REQ-02, REQ-21, REQ-22, REQ-23
目标文件：service/entry.py, service/api.py, tests/retrieval_cases.py, tests/test_api.py
依赖：1.4.6
检查点：cp-1.4.7

## 具体任务内容

1. `service/entry.py:serve_entry` 与 `service/api.py:serve` 分进程绑定127.0.0.1不同端口E/A；双端 `validate_request` 核Host端口、完整E来源及声明和分块累计长度。
2. `proxy_api` 仅转同源 `GET /api/health`、`POST /api/ask` 至固定A，重建Host；`Q.evidence` 断网无钥问傅雷核逐句引证及代理边界。
3. 验收：AC-21/23正常200，错Host400、非法来源403、65536受理/65537返回413、总限10秒超时取消504，仅停A返回503且E可用。

## 禁止事项
限制：禁通配、指定上游和模拟成功；无来源仅静态只读及健康检查。
仅修改目标文件，遵守已审规格及其 Non-Goals。禁止修改验收契约。

## 完成校验命令

~~~sh
python tests/test_api.py
~~~
