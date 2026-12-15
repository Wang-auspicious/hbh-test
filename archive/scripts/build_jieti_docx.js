// 结题文档生成脚本 —— 仿《2019MC2Solution》VAST 解决方案体例
const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  AlignmentType, HeadingLevel, BorderStyle, WidthType, ShadingType,
  ImageRun, VerticalAlign, PageNumber, Header, Footer
} = require("docx");

const BODY = "宋体";
const HEI = "黑体";
const CW = 9026; // A4 content width (DXA) with 1" margins

// ---------- helpers ----------
const P = (text, opt = {}) => new Paragraph({
  alignment: opt.align,
  spacing: { line: 360, before: opt.before ?? 0, after: opt.after ?? 120 },
  indent: opt.indent,
  children: (Array.isArray(text) ? text : [new TextRun({
    text, font: opt.font ?? BODY, size: opt.size ?? 21, bold: opt.bold, italics: opt.italics,
    color: opt.color
  })]),
});

// 缩进正文段（首行缩进 2 字符 ≈ 420 DXA）
const body = (text) => new Paragraph({
  spacing: { line: 360, after: 120 },
  indent: { firstLine: 420 },
  children: [new TextRun({ text, font: BODY, size: 21 })],
});

// 粗体小标题（如「设计思路」）开头的段
const lead = (label, rest) => new Paragraph({
  spacing: { line: 360, after: 120 },
  indent: { firstLine: 420 },
  children: [
    new TextRun({ text: label, font: BODY, size: 21, bold: true }),
    new TextRun({ text: rest, font: BODY, size: 21 }),
  ],
});

const h1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, spacing: { before: 280, after: 160 },
  children: [new TextRun({ text: t, font: HEI, size: 30, bold: true })] });
const h2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, spacing: { before: 220, after: 120 },
  children: [new TextRun({ text: t, font: HEI, size: 25, bold: true })] });

// 表头标签：粗体行内标签 + 值（仿 PDF「团队成员：…」）
const kv = (k, v) => new Paragraph({
  spacing: { line: 360, after: 60 },
  children: [
    new TextRun({ text: k, font: BODY, size: 21, bold: true }),
    new TextRun({ text: v, font: BODY, size: 21 }),
  ],
});

// 配图 + 图注
function figure(path, caption) {
  const w = 500, h = Math.round(500 / 1.68);
  return [
    new Paragraph({
      alignment: AlignmentType.CENTER, spacing: { before: 160, after: 40 },
      children: [new ImageRun({
        type: "png", data: fs.readFileSync(path),
        transformation: { width: w, height: h },
        altText: { title: caption, description: caption, name: caption.slice(0, 20) },
      })],
    }),
    new Paragraph({
      alignment: AlignmentType.CENTER, spacing: { after: 200 },
      children: [new TextRun({ text: caption, font: BODY, size: 19, bold: true })],
    }),
  ];
}

// 表格
function table(cols, rows, headFill = "E9E2D4") {
  const border = { style: BorderStyle.SINGLE, size: 4, color: "B8AC93" };
  const borders = { top: border, bottom: border, left: border, right: border };
  const mk = (txt, { head = false, w } = {}) => new TableCell({
    borders, width: { size: w, type: WidthType.DXA },
    shading: head ? { fill: headFill, type: ShadingType.CLEAR } : undefined,
    margins: { top: 60, bottom: 60, left: 110, right: 110 },
    verticalAlign: VerticalAlign.CENTER,
    children: [new Paragraph({ spacing: { line: 300 },
      children: [new TextRun({ text: txt, font: BODY, size: 19, bold: head })] })],
  });
  const trs = [];
  trs.push(new TableRow({ tableHeader: true, children: cols.labels.map((t, i) => mk(t, { head: true, w: cols.widths[i] })) }));
  for (const r of rows) trs.push(new TableRow({ children: r.map((t, i) => mk(t, { w: cols.widths[i] })) }));
  return new Table({ width: { size: CW, type: WidthType.DXA }, columnWidths: cols.widths, rows: trs });
}

const spacer = () => new Paragraph({ spacing: { after: 60 }, children: [new TextRun("")] });
const hr = () => new Paragraph({ spacing: { before: 80, after: 160 },
  border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: "9A4A2C", space: 1 } },
  children: [new TextRun("")] });

// ---------- content ----------
const kids = [];

// 标题块
kids.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 40 },
  children: [new TextRun({ text: "提交名称：何处山水中，见出一个黄宾虹", font: HEI, size: 36, bold: true })] }));
kids.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 40 },
  children: [new TextRun({ text: "一卷可交互的「数字人文长卷」", font: HEI, size: 26, bold: true })] }));
kids.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 },
  children: [new TextRun({ text: "黄宾虹年谱可视化 · 项目结题文档", font: HEI, size: 26, bold: true })] }));
kids.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 },
  children: [new TextRun({ text: "An interactive digital-humanities scroll of the painter Huang Binhong (1865–1955)", font: BODY, size: 18, italics: true, color: "555555" })] }));

// 表头信息块
kids.push(kv("团队成员：", "赵筠哲　周兴国　关文淇　吴天昊　王永慧"));
kids.push(new Paragraph({ spacing: { after: 60 }, indent: { left: 200 },
  children: [new TextRun({ text: "（专业班级 / 学号：________________________________  请按需补全）", font: BODY, size: 18, color: "777777" })] }));
kids.push(kv("学生团队：", "是"));
kids.push(kv("使用的工具：", "HTML / CSS / JavaScript（前端，纯手绘 SVG / Canvas，零图表库，不用 ECharts / D3）；"));
kids.push(new Paragraph({ spacing: { after: 60 }, indent: { left: 200 },
  children: [new TextRun({ text: "Python 3（数据流水线）；jieba（分词）；BERTopic（画学主题建模）；sentence-transformers · bge（稠密向量）；rank_bm25（BM25 词法检索）；bge-reranker（交叉编码精排）；GraphRAG（离线检索式问答）。", font: BODY, size: 21 })] }));
kids.push(kv("大约总共花了多少小时？", "50 小时"));
kids.push(kv("完成后是否同意将提交内容公开发布？", "是"));
kids.push(hr());

// 一、问题与挑战
kids.push(h1("一、问题与挑战"));
kids.push(body("黄宾虹（1865–1955）是二十世纪中国山水画的一座高峰，活跃九十年，留下一部几十万字的编年体《黄宾虹年谱》。这部年谱对「阅读」尚且艰深，对「计算」更处处设墙——四道墙挡在数据化之前："));
kids.push(lead("壹　载体是文字。", "事件、人物、地名、画作彼此缠绕散落于叙述，读者很难形成整体印象。"));
kids.push(lead("贰　一人多号。", "黄质、朴存、予向、虹叟、宾虹……古人一人多号，是结构化的第一道墙。"));
kids.push(lead("叁　关系隐性。", "「与傅雷往还」「为某人作画」散在叙述里，没有一张可计算的关系表。"));
kids.push(lead("肆　实景与画脱节。", "他登黄山、入青城、溯嘉陵，再以笔墨重构山川——这条「师造化」主线，文字读不出来。"));
kids.push(P([
  new TextRun({ text: "我们要回答的总问题：", font: BODY, size: 21, bold: true }),
  new TextRun({ text: "能否把这样一部年谱，变成一件让普通观众「一眼入境、逐层深读、还能追问」的交互作品？难点不在炫技，而在两端——数据端要从文本里诚实地抽出可计算的事实，呈现端要克制地用水墨语言讲人文故事。", font: BODY, size: 21 }),
], { indent: { firstLine: 420 } }));

// 二、系统概况
kids.push(h1("二、系统概况"));
kids.push(body("作品是单文件可直接打开的 HBH.html：鼠标移到屏幕顶沿唤出菜单，五屏横向切换；右下角小人是离线 AI 书童「问问黄宾虹」。五屏各回答一个问题，配以一位可对话的谱主。"));
kids.push(table(
  { labels: ["屏", "名称", "回答的问题", "主可视化"], widths: [760, 1700, 3000, 3566] },
  [
    ["1", "卷首", "定调、入境", "卷轴开卷 + 谱主立像"],
    ["2", "生命舆图", "九十年去过哪里？", "2.5D 水墨地图 + 自动迁徙动画"],
    ["3", "实景山水", "走过的山 ↔ 画过的画", "山水底图 + 游迹墨线 + 作品分类陈列"],
    ["4", "交游长河 ⇄ 生命线", "一生与谁往来、各圈如何消长？", "主题河流 ⇄ 甘特生命线 + 桑基"],
    ["5", "五笔七墨", "笔墨语言与「白→黑」变法", "单屏信息大报 + 白/黑双联 + 积墨滑块"],
    ["—", "问问黄宾虹", "任意追问，且不许胡说", "GraphRAG 离线检索问答"],
  ]
));
kids.push(...figure("docs/screens/01_prologue.png", "图 1　卷首：以卷轴开卷，奠定「水墨长卷」的基调，而非一块仪表盘。"));

// 三、数据处理
kids.push(h1("三、数据处理：从年谱文献到结构化证据（重点）"));
kids.push(body("这是整件作品的地基。可视化好不好看是表，数据抽得全不全、对不对才是里。本章用四问交代全流程，重在「怎么分析、怎么自证」。"));

kids.push(h2("Q1　原始数据长什么样？第一道墙是什么？"));
kids.push(body("原始素材是半结构化的编年体年谱文本与作品著录，以「年—事」为序，人物、地点、画作隐含其中。第一道墙是指称混乱：一人多号、同名异人、简繁异写。若不先归一，后面所有「人物计数」「交游统计」都会是错的。"));
kids.push(lead("做法——别名归一（entity resolution）：", "建立 alias_map.json，把 315 组标准名 / 363 别号收敛到唯一规范实体（如 黄质 / 朴存 / 予向 / 虹叟 → 黄宾虹）。规则对齐为主、人工裁断为辅；同名异人、简繁异写不能纯靠字符串匹配，需结合年代与上下文人工核定。这一步是后续一切计数的「单位制」。"));

kids.push(h2("Q2　怎么从叙述文字里抽出「人 / 地 / 作品 / 社团 / 画学概念」和它们之间的事件？"));
kids.push(body("分三类抽取器与一次主题建模并用——规则与模型分工，准确与覆盖兼得，再汇成一张知识图谱："));
kids.push(lead("· extract_persons.py / extract_locations.py：", "抽人物与地名，并落到第一步的规范实体；以词典对齐保证准确率（专名靠规则，不容错）。"));
kids.push(lead("· extract_topics.py（BERTopic，GPU 离线跑）：", "把画学议题（如「积墨」「师造化」）聚成概念节点，保证抽象议题不漏（抽象概念靠模型，要覆盖）。"));
kids.push(lead("· build_knowledge_graph.py：", "组装 5 类节点（人物 / 地点 / 作品 / 社团 / 画学概念）＋ 4731 条带年份与谱主年龄的关系边，落为 hbh_knowledge_graph.json。每条边都锚定 event_id 回指年谱原文——图谱事实与文献证据一一对应。"));
kids.push(table(
  { labels: ["产物", "文件", "规模"], widths: [3000, 3200, 2826] },
  [
    ["标准名 / 别号表", "alias_map.json", "315 组标准名 / 363 别号"],
    ["可考人物", "hbh_persons.json", "302 人"],
    ["知识图谱", "hbh_knowledge_graph.json", "5 类节点 · 4731 边"],
    ["交游网络（有年份往来）", "hbh_river_data.js", "295 人 · 6587 次往来 · 6 圈"],
    ["时代背景轴", "era_timeline.json", "4 纪元（徽州→上海→北平→杭州）"],
  ]
));

kids.push(h2("Q3　怎么证明「抽全了、抽对了」？（最容易被跳过，也最关键）"));
kids.push(P([
  new TextRun({ text: "红线：", font: BODY, size: 21, bold: true }),
  new TextRun({ text: "我们不相信「工具说有 N 个就有 N 个」。用一个工具的输出去证明它自己，是循环论证。抽取用 jieba / 词典，验证就绝不用 jieba——用与抽取彼此独立的「五把尺子」交叉互证：", font: BODY, size: 21 }),
], { indent: { firstLine: 420 } }));
kids.push(lead("① 生卒年黄金标准：", "正则匹配「X（1865—1955）」式生卒年括注——凡带生卒年者必是真人，以此为金标准算覆盖率。"));
kids.push(lead("② 百家姓穷举：", "扩展姓氏集 ×（1–3 字）、频次≥5，与抽取集求差，捞「漏网之鱼」（带噪，需人核）。"));
kids.push(lead("③ 强上下文 NER：", "《》著作作者 / 与 X 订交 / 为 X 作画 / X 字号 四类模式，≥2 类命中即高置信漏人。"));
kids.push(lead("④ 饱和度曲线：", "按时序累积识别人数，末段增量＜5 即判为已饱和，检验「匹配」阶段是否到位。"));
kids.push(lead("⑤ 人工抽样：", "固定随机种子抽 30 条原文，三列（原文 / 已识别 / 候选漏）人工核对。"));
kids.push(P([
  new TextRun({ text: "结果：", font: BODY, size: 21, bold: true }),
  new TextRun({ text: "第一轮黄金标准覆盖率仅 61.6%——说明漏抽严重。据此补入 40 位被遗漏的交游者、修订别名与关系，再次复检升至 95.2%（剩余差额经人工核为同义合并 / 边界条目，实质≈100%）。这条「验证→补漏→再验证」的闭环，是数据可信的依据，也是整件作品敢于做交游统计的前提。", font: BODY, size: 21 }),
], { indent: { firstLine: 420 } }));

kids.push(h2("Q4　结构化数据如何驱动五屏可视化？"));
kids.push(body("一组 build_*.py 把同一份事实派生成各屏所需的视图数据，一处事实、多处呈现，互不矛盾：年谱文本 → 别名归一 → 抽取（人 / 地 / 题材）→ 知识图谱（KG）→ 正交验证（95.2%），再由 build_journey（生命舆图）、build_shanshui_atlas（实景山水）、build_river_data（交游长河 / 桑基）、build_viz_data（五笔七墨）与 graphrag/（问问黄宾虹）五条支线分别取数。"));

// 四、可视化设计：研究问题求解
kids.push(h1("四、可视化设计：研究问题求解"));
kids.push(body("把五屏当成一套分析工具，对每个研究问题走一段「取数据 → 读图 → 得结论」的推理链。每屏只问一个「设计上最该回答的问题」，先给设计思路，再走一段真实用例。"));

kids.push(h2("研究问题 1　地理轨迹——如何让人「一眼」看懂九十年迁徙，而不是读文字墙？"));
kids.push(lead("设计思路：", "第一屏拒绝图表与文字墙。用 2.5D 水墨地图＋自动迁徙动画：一支墨笔沿 徽州→上海→北平→杭州 自动游走，路过要地时浮出小字与可点击的画作缩影。把「时间」交给动画、把「空间」交给地图，观众无需阅读即可入境。"));
kids.push(lead("推理链：", "① 墨线在 1907 年后于上海长久盘桓、气泡最密 →「海上鬻画三十年」是其一生重心；② 切到实景山水点「青城山」→ 跳出《青城山图》《蜀游山水册》，与 1933 入蜀这一分水岭在时空上重合。"));
kids.push(...figure("docs/screens/02_map.png", "图 2　生命舆图：墨笔自动迁徙，要地浮注可点开画作；以动画与地图替代图表。"));
kids.push(...figure("docs/screens/03_atlas.png", "图 3　实景山水：90 件实景作品按地点 / 题材陈列，游迹墨线渐变铺陈一生行旅。"));

kids.push(h2("研究问题 2　交游网络——如何刻画 92 年里 6587 次往来的庞大交游？"));
kids.push(lead("设计思路：", "交游是多维的（谁、何时、何种关系、密疏），单图讲不清，故做可切换的双主视图。交游长河（主题河流 ThemeRiver）把六圈交情（书画 / 金石 / 诗文 / 出版 / 教育 / 护持）画成六股河水，河宽 ∝ 当年往来疏密；交游生命线（甘特＋桑基）一人一线，自相识画到永诀，按相识之年排成瀑布，下方桑基把全部 6587 次往来按形态（作画赠予 / 题跋 / 通信…）归流。"));
kids.push(lead("推理链：", "① 在长河点开「书画同道」圈，见其在 1920s 海上期涨成洪峰，直观读出各圈此消彼长的「洪流感」；② 切到生命线，齐白石那条自 1869 横贯到 1955 一眼夺目（相伴最久），张善孖在海上期明显变粗（往来最密）；③ 点开任一人 → 右栏深读其肖像、往来形态柱状、年表、人文「交游小评」与「交游一束」配图——让「数据」回到「人」。"));
kids.push(...figure("docs/screens/04_river.png", "图 4　交游长河（主题河流）：六圈交情如六股河水，河宽 ∝ 往来疏密；墨点一人，引线卡片贴岸。"));
kids.push(...figure("docs/screens/06_gantt.png", "图 5　切换为「交游生命线」：甘特式一人一线排成瀑布 ＋ 下方桑基（六圈 ⟶ 往来之形态，全 6587 次）。"));
kids.push(...figure("docs/screens/07_person.png", "图 6　点开任一交游者 → 右栏深读：肖像、往来形态柱状、年表、人文「交游小评」与「交游一束」配图。"));

kids.push(h2("研究问题 3　笔墨变法——如何讲清抽象的笔墨语言与「白→黑」变法？"));
kids.push(lead("设计思路：", "用单屏信息大报承载密集知识：竖排刊名、五笔（平圆留重变）图解、七墨释义、白宾虹 / 黑宾虹双联横向对照、可拖动的「积墨」滑块（看「黑」如何一遍遍积成），底部一条变法时间轴（师古→贵池→青城坐雨→瞿塘夜游→晚年眼疾）。把「看不见的笔墨」变成可读、可玩的图示。"));
kids.push(lead("典型用例：", "拖动积墨滑块从 1 遍到 12 遍，亲眼见画面由疏淡入浑厚；再看时间轴，明白「黑密」三四十年代即定、眼疾只是加速器而非起因。"));
kids.push(...figure("docs/screens/05_brush.png", "图 7　五笔七墨：单屏密集大报，白 / 黑双联水平对照 ＋ 积墨滑块 ＋ 变法时间轴。"));

kids.push(h2("研究问题 4　可追问性——如何让观众与谱主「对话」，又不让模型胡说？"));
kids.push(body("右下角 AI 书童基于离线 GraphRAG，让结构化关系链与非结构化文献相互印证："));
kids.push(lead("· 结构化关系链（KG）：", "把谱主与人物 / 地点 / 作品的清洗三元组，按「是否涉所问实体 → 关系类型 → 年份接近度」分层召回。"));
kids.push(lead("· 非结构化文献（RAG）：", "bge 稠密向量 ＋ BM25 词法混合召回 → bge-reranker 交叉编码精排。"));
kids.push(lead("· 图→文锚定：", "KG 命中边的 event_id 强制并入对应年谱原文——事实与证据相互印证（GraphRAG 的关键一跳）。"));
kids.push(lead("· 诚实 · 可持续：", "System Prompt 要求「只依据上下文作答、冲突需指出、无据则拒答」，关键实体用 [[人物:傅雷]] 标签包裹供前端高亮联动；知识库可持续扩充——新增年谱条目 / 文献，重跑抽取与索引即并入，无需重训模型。检索全程离线，仅最终润色可选调用大模型。"));
kids.push(lead("典型用例：", "问「黄宾虹晚年与傅雷的交往？」→ 系统取出 KG 中傅雷相关边（含 1943 八秩画展）＋ 年谱原文证据，组装提示词后作答，并高亮 [[人物:傅雷]]，可一键跳回交游长河中傅雷其人。"));

// 五、典型用例走查
kids.push(h1("五、典型用例走查：「白宾虹」何以变成「黑宾虹」"));
kids.push(body("把五屏当成一套分析工具联用，回答一个真实的画史问题——这正是 VAST 解决方案式的「分析过程走查」。"));
kids.push(table(
  { labels: ["步骤", "用哪一屏", "看到什么", "推进的结论"], widths: [1700, 1700, 2900, 2726] },
  [
    ["① 何时、何地发生转折", "生命舆图", "1932–33 墨线西入巴蜀", "转折与「入蜀」在时空上重合"],
    ["② 实景如何触发", "实景山水", "点青城山 → 《蜀游册》《青城山图》", "青城坐雨是亲历的视觉契机"],
    ["③ 笔墨如何改变", "五笔七墨", "积墨滑块 + 变法时间轴", "由「白·疏淡」转「黑·浑厚」，积墨为核"],
    ["④ 谁最早读懂", "交游长河", "傅雷条：1943 八秩画展、知音最坚", "变法的「同代知音」是傅雷"],
    ["⑤ 求证与追问", "问问黄宾虹", "KG＋原文证据作答并高亮", "结论可回溯到年谱页码"],
  ]
));
kids.push(P([
  new TextRun({ text: "一句话：", font: BODY, size: 21, bold: true }),
  new TextRun({ text: "观众无需通读年谱，靠「看动画 → 点实景 → 玩积墨 → 读交游 → 问书童」五步，就能自己把「白→黑变法」的来龙去脉讲清楚——这就是这件作品想达到的「可被使用的人文」。", font: BODY, size: 21 }),
], { indent: { firstLine: 420 } }));

// 六、设计红线与技术选择
kids.push(h1("六、设计红线与技术选择"));
kids.push(lead("· 零图表库：", "五屏所有图形（主题河流、甘特、桑基、地图、积墨、时间轴）全部手绘 SVG / Canvas，不用 ECharts / D3，以求与水墨语言完全统一、像素级可控。"));
kids.push(lead("· 统一美学：", "矿物国画色 + 宣纸纹理 + 衬线字体 + 人文笔触，无英文界面。"));
kids.push(lead("· 诚实：", "可视化只呈现数据所见；AI 书童无据拒答；人物配图取自维基共享资源（多为公有领域），仅学习 / 非商用。"));
kids.push(lead("· 可独立运行：", "HBH.html 双击即看；AI 书童的检索索引离线自包含。"));

// 七、数据与版权
kids.push(h1("七、数据与版权"));
kids.push(lead("· 文本依据：", "《黄宾虹年谱》及相关画学文献；时代背景见 era_timeline.json。"));
kids.push(lead("· 作品 / 底图：", "故宫博物院、上海博物馆、浙江省博物馆等公藏，及维基共享资源 / Google Arts & Culture。"));
kids.push(lead("· 人物肖像与「交游一束」配图：", "抓自维基共享资源（多为公有领域），统一压至 ≤820px，仅用于学习 / 非商用。"));
kids.push(lead("· 五笔示意线与积墨过程：", "为教学图示，非原作逐笔分层。"));
kids.push(spacer());
kids.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 200 },
  children: [new TextRun({ text: "布局借信息图编排，释文为教学比附；可视化数据由年谱经上述流水线生成，非杜撰。", font: BODY, size: 17, color: "777777" })] }));

// ---------- assemble ----------
const doc = new Document({
  styles: {
    default: { document: { run: { font: BODY, size: 21 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: HEI, size: 30, bold: true, color: "9A4A2C" }, paragraph: { outlineLevel: 0, spacing: { before: 280, after: 160 } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: HEI, size: 25, bold: true, color: "3F5E6E" }, paragraph: { outlineLevel: 1, spacing: { before: 220, after: 120 } } },
    ],
  },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: "黄宾虹数字人文长卷 · 结题文档　—　", font: BODY, size: 16, color: "888888" }),
        new TextRun({ children: [PageNumber.CURRENT], font: BODY, size: 16, color: "888888" })] })] }) },
    children: kids,
  }],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync("黄宾虹数字人文长卷_结题文档.docx", buf);
  console.log("written:", buf.length, "bytes");
});
