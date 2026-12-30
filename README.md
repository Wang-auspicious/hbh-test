# 数字黄宾虹（Digital Huang Binhong）

《数字黄宾虹》是《软件工程与项目实践》课程团队平台 [Harnessless](https://github.com/Wang-auspicious/Harnessless) 的复杂长程端到端交付案例。项目仅以一部 637 页繁体中文《黄宾虹年谱》Word 原件与本地画作地图素材作为初始输入，在 Harnessless 规格驱动与多工作树隔离调度下，从零完成史料可逆分页、编年事件抽取、知识图谱构建、五屏宣纸水墨交互展厅以及离线证据问答服务。

全流程由平台拆分为 10 个阶段、74 张冻结任务卡（`Task 1.1.1` 至 `Task 1.10.1`），人工仅在交互原型确认、少量史料边界裁定与终版视觉微调 3 个节点介入，其余编码、跨模型审校与五层验收均自动推进完成。

---

## 核心产出与核验指标

| 维度 | 实测指标 | 工程含义 |
| --- | --- | --- |
| 原件可逆分页 | 637 页 / 6,523 个检索切片 | 全部切片保留年谱自然页码与字符级起止偏移，任一展陈结论均可回查原文页码 |
| 编年事件与人物 | 5,192 条事件 / 364 位历史人物 | 完成繁简归一与古人字号别名合并（如许承尧、汪达川、张善孖等一人多称消歧） |
| 交游与地理轨迹 | 538 次社会往来 / 18 处实景写生地 | 覆盖 1865 至 1955 年九十年间迁居、游历、书信、雅集、师承与画作赠予脉络 |
| 艺术与画学体系 | 204 件收录画作 / 237 项校验图产 | 串联早年“白宾虹”疏淡清逸、1933 年青城坐雨变法至晚年“黑宾虹”浑厚华滋的五笔七墨演进 |
| 规格与任务粒度 | 6 份核心规格 + 74 张任务卡 | 每张任务卡锁定输入契约、授权修改文件白名单与独立验收脚本，杜绝越界改写 |
| 五层交付校验 | 531 项 SHA-256 封板资产 | `checkpoints/C5/current/manifest.json` 对前端、结构化数据、图片与检索索引做字节级一致性锁定 |

---

## 五屏水墨展厅与离线证据问答预览

### 1. 卷首与生命舆图（1865–1955 时空行迹）

| 卷首导览 | 生命舆图（逐年迁居与交游联动） |
| --- | --- |
| ![卷首](./docs/showcase/01-prologue.png) | ![生命舆图](./docs/showcase/02-life-map.png) |

### 2. 实景山水与交游长河（写生地理与九十年人际网络）

| 实景山水（名胜画迹与写生路线） | 交游长河（六类圈层与往来时间流） |
| --- | --- |
| ![实景山水](./docs/showcase/03-landscape-atlas.png) | ![交游长河](./docs/showcase/04-social-river.png) |

### 3. 五笔七墨与离线证据问答（笔墨变法拆解与零幻觉原句检索）

| 五笔七墨（白宾虹至黑宾虹笔墨对照） | 离线问答（仅引用本地年谱原文与页码） |
| --- | --- |
| ![五笔七墨](./docs/showcase/05-five-brushes-seven-inks.png) | ![离线问答](./docs/showcase/06-offline-qa-evidence.png) |

---

## 快速启动

环境要求为 Python 3.11 及以上版本（如需运行前端单元测试，另需 Node.js 20+）。

```bash
# 1. 安装运行依赖
pip install -r requirements.txt

# 2. 一键启动离线检索问答 API (127.0.0.1:8001) 与展厅入口服务 (127.0.0.1:8000)
python start.py
```

终端提示 `Digital Huang Binhong is live at: http://127.0.0.1:8000` 后，在浏览器打开 `http://127.0.0.1:8000` 即可浏览完整五屏展厅并使用右下角“问问黄宾虹”离线证据问答。

若只需查看静态五屏交互展厅（不启动离线问答进程），可执行：

```bash
python start.py --web-only
```

也可以分别在两个终端单独拉起底层双监听服务：

```bash
python -m service.api --entry-origin http://127.0.0.1:8000 --api-origin http://127.0.0.1:8001
python -m service.entry --entry-origin http://127.0.0.1:8000 --api-origin http://127.0.0.1:8001
```

---

## Harnessless 规格工程文档导航

本项目由 Harnessless 平台按 OpenSpec 流程生成并冻结规格，完整过程文档均保存在 [`./docs/`](./docs/) 下：

- 项目基线上下文与工程红线：[`./docs/CONTEXT.md`](./docs/CONTEXT.md)、[`./docs/CONSTRAINTS.md`](./docs/CONSTRAINTS.md)、[`./docs/DECISIONS.md`](./docs/DECISIONS.md)
- 立项提案（Proposal）：[`./docs/changes/digital-huangbinhong/proposal.md`](./docs/changes/digital-huangbinhong/proposal.md)
- 产品需求文档（PRD）：[`./docs/changes/digital-huangbinhong/prd.md`](./docs/changes/digital-huangbinhong/prd.md)
- 系统架构与交互设计（Design）：[`./docs/changes/digital-huangbinhong/design.md`](./docs/changes/digital-huangbinhong/design.md)
- 形式化数据与接口规格（Spec）：[`./docs/changes/digital-huangbinhong/specs/digital-huangbinhong/spec.md`](./docs/changes/digital-huangbinhong/specs/digital-huangbinhong/spec.md)
- 10 阶段 74 项任务拓扑（Tasks）：[`./docs/changes/digital-huangbinhong/tasks.md`](./docs/changes/digital-huangbinhong/tasks.md) 及逐卡细则 [`./docs/changes/digital-huangbinhong/tasks/`](./docs/changes/digital-huangbinhong/tasks/)
- 五层验收测试规格（Test Plan）：[`./docs/changes/digital-huangbinhong/test.md`](./docs/changes/digital-huangbinhong/test.md)
- 跨模型独立审校与冻结证据账本（Evidence）：[`./docs/changes/digital-huangbinhong/evidence.md`](./docs/changes/digital-huangbinhong/evidence.md)

---

## 仓库目录结构

```text
.
├── start.py                     # 一键启动脚本（串联离线问答后端与展厅入口服务）
├── requirements.txt             # Python 运行与校验依赖
├── raw_data/                    # 637 页繁体《黄宾虹年谱》原始 Word 文献
├── pipeline/                    # 年谱分页、繁简对齐、人物消歧、地理映射与图谱构建流水线
├── scripts/                     # 28 个确定性数据构建与快照发布脚本（build_pages .. build_entry）
├── data/                        # 26 份带版本溯源的编年事件、人物、地点、画作与知识图谱数据
├── config/                      # 交游圈层分类配置（circles.json）
├── assets/                      # 237 组校验通过的画作、缩略图、历史人物肖像与古地图资源
├── indexes/                     # 离线词法 + 向量混合检索快照与 SHA-256 清单
├── retrieval/                   # 离线快照加载器与零生成纯原文证据检索引擎
├── service/                     # 双端口回环 HTTP 服务（entry.py 静态白名单网关 + api.py 问答接口）
├── prototype/                   # C5 阶段人工审批通过的前置交互原型（prototype/index.html）
├── web/                         # 正式五屏宣纸水墨前端（卷首 / 生命舆图 / 实景山水 / 交游长河 / 五笔七墨 + 问答抽屉）
├── audit/                       # 11 个独立数据质量、契约一致性、召回率抽样与交付门禁审计模块
├── checkpoints/                 # C5 封板交付清单（锁定 531 项交付文件的 SHA-256 摘要）
├── tests/                       # 84 个前端组件测试、数据契约检查、无头浏览器验收与统一入口 run_acceptance.py
└── docs/                        # Harnessless 全套 OpenSpec 规格文档、74 张任务卡与展厅实机截图
```

---

## 自动化验证命令

在仓库根目录可直接运行各层真实校验：

```bash
# 校验前端五屏交互组件与状态存储单元测试（15 个测试文件 / 109 项断言）
node --test "tests/*.test.js"

# 校验画作地图静态资产解码与关联完整性
python tests/check_assets.py

# 校验离线检索快照签名与问答健康度
python -c "import service.api as a; print(a.health())"

# 校验数据契约、视图脚本与统计口径一致性
python tests/test_contracts.py
python tests/test_api.py
```

---

## 说明

本仓库早期（2026-12-15）上传的静态归档版本已完整保留在独立分支 `legacy/pre-harnessless-20261215` 中，`main` 分支为通过 Harnessless 平台端到端重新构建并完成五层验收的完整工程版本。
