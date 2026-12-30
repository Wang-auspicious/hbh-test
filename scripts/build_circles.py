"""Resolve the role concordance against the current chronology, never prior output."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import people
from pipeline.word_pages import SOURCE

TARGET = Path("config/circles.json")
VERSION = "1.3.3-r1"
# 原证索引：规范人物、命中别名的原件起点、证词相对别名的事件内偏移、证词。
# 角色描述交游语境，不推断职业。社团只供跨圈判断，不参与六圈排名。
CONCORDANCE = {
    "书画同道": """
汪律本 74815 11 画
汪福熙 79161 4 山水
沈曾植 113130 69 书法
余绍宋 137688 10 画
王一亭 141788 -3 山水
俞剑华 169455 3 画
陈师曾 172733 82 画
朱少屏 174049 7 画
吴昌硕 174136 12 挥毫
宣哲 178489 30 画
高剑父 184348 -11 美术
徐悲鸿 191696 -4 艺专
吴秉钧 196190 55 画
张虹 203471 5 画
王一亭 208262 4 绘
黄懋赓 233093 8 画
汤临泽 241562 34 山水
李尹桑 247304 53 书法
王韡 256077 2 写赠
汪亚尘 263077 36 画
朱祖谋 274874 8 题跋
宋若婴 281790 15 写生
张翰飞 282695 3 山水
李健 287904 39 画
黄居素 288440 6 画
潘达微 291805 41 画
童大年 293431 7 画
吴湖帆 298461 5 画
邓椿澍 299313 27 画
贺天健 300714 11 山水
张聿光 303949 9 山水
黄树滋 304790 37 画
白鲁斯 308706 9 画
吴载和 310945 19 扇页
谈月色 314374 8 山水
齐白石 326049 -10 画
张大千 331576 6 山水
张善孖 331585 -3 山水
郑昶 333236 28 美术
王云僧 334954 58 画
张善孖 336093 3 画
谢公展 339677 7 画
马万里 340302 -7 书法
温其球 350854 15 画
许家栻 357192 4 山水
萧厔泉 358310 -3 山水
曾熙 360051 -3 山水
于右任 371423 -3 画
李祖韩 372940 10 山水
卢子枢 398966 4 山水
孙濌 400141 31 美术
林散之 402148 38 山水
马企周 418609 35 画
汪克劭 440997 52 艺专
蔡元培 442686 -10 绘
赵少昂 444077 28 美术
邓尔雅 445571 -10 山水
朱屺瞻 451295 -5 山水
黄羲 451642 14 山水
蒋叔南 456984 80 题跋
吴一峰 463162 81 山水
何香凝 465278 -5 挥毫
李芳园 467418 5 画
冯建吴 472086 27 艺专
刘既明 472349 35 艺专
向楚 487239 41 书法
林山腴 490496 37 书法
经亨颐 493833 8 山水
罗伯希 511725 27 书法
梁叔子 512011 3 书“
蒲伯英 516031 47 画
刘作筹 519035 99 画
谢无量 546043 52 画
彭恭甫 566045 8 画
邱石冥 602874 -6 美术
汪慎生 652727 16 画
陈半丁 652731 12 画
周肇祥 652761 38 画
帅铭初 685501 6 画
段拭 687565 31 画
王秋湄 693477 3 题跋
裘柱常 741322 12 画
傅雷 742229 42 写生
路大荒 752072 26 书法
徐丹甫 760353 92 山水
黄嘉德 762189 35 画
方叔轩 785243 7 山水
黄用明 785826 29 山水
鲍君白 789937 38 画
邢端 798787 6 题跋
陈景昭 804266 11 山水
王凤池 807955 61 画
释理岩 809986 35 画
汪聪 816445 31 法书
苏可拉 820210 -2 画
汪日章 836543 50 山水
姚鹓雏 847130 30 绘
王准 848233 4 绘
陶广 853640 12 山水
刘贞晦 866996 34 山水
吴鸣 869886 23 山水
王病山 874437 6 画
郑轶甫 882704 4 山水
赖少其 890585 37 美术
朱金楼 890632 25 美术
王传恭 898658 51 折箑
曾香亭 906177 14 画
汪达川 908747 50 画
黄映宇 915353 -19 画稿
黄般若 342414 4 山水
于希宁 921887 -8 美术
""",
    "金石考古": """
黄节 79431 2 刻印
李尹桑 181567 -12 金石
童大年 293517 41 篆刻
黄牧甫 89215 38 篆刻
丁辅之 180663 13 金石
蔡守 193730 63 治印
胡适 244286 -11 古文字
王国维 251399 24 古玺
秦更年 263337 20 篆刻
罗原觉 274904 79 金石
张丹斧 281335 15 金石
陈直 284801 73 金石
朱尊一 292035 32 篆刻
陈邦福 305746 33 甲骨
易大厂 306387 61 篆刻
阎甘园 449961 83 考古
曹一尘 502485 26 金石
白蕉 525944 40 篆刻
姚虞琴 687330 19 古印
郑履端 751350 25 籀篆
陈叔通 799042 81 古玺
张海清 842910 26 古印
金祖同 851621 17 古玺
郭若愚 851625 13 古玺
严西凤 853908 33 篆刻
沙孟海 869007 34 古印
金息侯 871193 32 古印
商承祚 885273 57 考古
""",
    "诗文师友": """
黄崇惺 54130 12 诗
杨长年 73908 60 著有
汪孝文 75969 6 笔记
汪孔祁 75984 103 著有
释理 88262 -1 致释理书
陈去病 98439 113 国学
柳亚子 102236 16 诗
许承尧 107791 4 诗
黄节 111264 229 撰《黄史》
郑文焯 238422 10 《念奴娇》
邓实 111514 105 国学
潘飞声 140002 73 文学
杨古酝 143302 27 词人
高燮 235120 64 国学
姚光 246802 47 国学
杜燕 249914 36 文章
姜可生 272349 41 著有
胡韫玉 275240 70 国学
古公愚 281145 24 南社社友
陶牧 292212 22 南社社友
童大年 293517 36 南社社友
金天翮 298775 -4 南社社友
杨铁夫 318249 90 著有
黄般若 323325 55 撰文
徐积余 327090 61 著述
顾颉刚 350555 64 史学
陈三立 375616 4 题诗
余绍宋 409079 31 学者
陈邦怀 418904 68 国学
江𬀩 430394 117 诗
费范九 433595 30 著述
马孟容 458464 83 著有
傅雷 461708 10 文学
方旭 486625 27 文学
庞石帚 492355 19 诗
福开森 681993 4 著有
谢国桢 689419 26 史学
徐石雪 790528 7 诗
黄铎 791161 15 著述
江振华 797543 94 撰文
潘然 813973 55 著有
李宣龚 814201 3 诗
舒国华 832237 39 著有
""",
    "出版传媒": """
高天梅 145322 52 杂志
陈独秀 237814 -11 主编
傅熊湘 254331 85 编印
陈柱 262360 2 主编
沈泊尘 263140 33 报社
徐珂 287325 45 编辑
任堇叔 296216 37 印行
狄平子 306166 -2 书局
罗振玉 319574 12 杂志撰稿
许士骐 331896 37 书局
谢海燕 570516 3 主编
施济群 638764 -3 报主人
黄萍荪 659239 33 编辑
陆丹林 681055 3 主编
傅增湘 689510 3 编纂
瞿宣颖 697071 44 出版
""",
    "教育弟子": """
黄济川 58386 8 老师
杨仁山 73834 7 佛学
王云五 155173 -2 教员
庞檗子 208333 5 任教
苏干英 518784 -2 助教
李济深 330033 105 校长
陶冷月 335504 98 执教
王陶民 371281 -4 教授
汪英宾 371711 14 弟子
王个簃 371715 10 弟子
商笙伯 378179 -6 教授
马公愚 410801 8 教员
叶恭绰 420960 -3 教授
顾飞 428295 4 拜师
顾飞 428758 8 老师
德里斯珂 430997 -2 教授
熊松泉 434313 -10 教授
田边华 455630 81 教授
段虚谷 472040 43 校长
方叔轩 489362 -2 校长
邓只淳 508598 78 教授
王浩 515110 46 教诲
陈中凡 518861 -2 院长
朱砚英 542535 -4 学生
于非厂 603135 -10 教授
过旭初 621916 -2 门人
朱砚英 684625 -2 门人
赫宠恩 688801 7 老师
陈景昭 699239 -2 受业
吴咏香 717073 114 门下
汪溶 721733 12 教授
卓自浩 858786 13 任教
储南强 883880 50 老师
""",
    "政商护持": """
邓实 111633 13 捐款
黄节 111636 10 捐款
汪律本 236640 6 议员
黄居素 288571 39 县长
陈铭枢 329697 14 政府
余绍宋 409079 42 政府
于右任 588306 -7 赞助
黄昂青 652382 7 实业
周肇祥 652761 24 省长
黄居素 798404 7 县长
侯士泰 837625 -2 画商
""",
    "社团": """
许承尧 101597 4 会长
柳亚子 145467 9 南社
于右任 157797 -4 社长
高剑父 184504 9 会长
古公愚 281145 24 南社社友
陶牧 292212 22 南社社友
童大年 293517 36 南社
金天翮 298775 -4 南社社友
汪律本 436920 -9 会员
蔡元培 442956 -3 发起人
张善孖 456688 -3 社员
王一亭 486434 -12 南社
蔡元培 545517 -2 会长
周肇祥 665395 -2 会长
""",
}
# Upstream candidates with no participant in the supposed exchange.
EXCLUSIONS = {
    "许恭寿": (180134, "收藏品三项", "品三是清单断词，非人名"),
    "汪宝瑜": (439990, "罗时镕与汪宝瑜书", "第三方家书，非谱主交游"),
}
# Only externally adjudicated records belong here; rule checks are not signatures.
ADJUDICATIONS = {}


def decide(roles, verified_primary=None):
    votes = defaultdict(set)
    for item in roles:
        votes[item["role"]].add(item["event_id"])
    order = people.CIRCLES
    main = verified_primary or max(order, key=lambda c: len(votes.get(c, ())))
    if main not in order or not votes.get(main):
        raise ValueError("missing primary evidence")
    cross = bool(votes.keys() & set(order[:3]) and votes.keys() & {"政商护持", "社团"})
    return main, cross, {c: len(votes.get(c, ())) for c in order}


def build_circles(events, aliases):
    by_id = {e["event_id"]: e for e in events}
    mentions = {m["raw_start"]: m for m in people.extract_mentions(events, aliases)}
    social = defaultdict(set)
    for row in people.extract_interactions(events, aliases):
        social[row["person_id"]].add(row["raw_start"])
    excluded = {}
    for pid, (start, phrase, reason) in EXCLUSIONS.items():
        m = mentions[start]
        event = by_id[m["event_id"]]
        if (social[pid] != {start} or m["person_id"] != pid
                or phrase not in event["text"][max(0, m["start"]-5):m["end"]+5]):
            raise ValueError(("stale exclusion", pid))
        excluded[pid] = dict(reason=reason, basis=phrase, spans=m["evidence_spans"])

    evidence = defaultdict(dict)
    for role, entries in CONCORDANCE.items():
        for line in entries.strip().splitlines():
            pid, pos, delta, cue = line.split()
            m = mentions[int(pos)]
            event = by_id[m["event_id"]]
            point = m["start"] + int(delta)
            if (pid != m["person_id"] or point < 0 or not event["text"].startswith(cue, point)
                    or m["is_scholar_source"]):
                raise ValueError(("unresolved role", line))
            left = max(0, min(point, m["start"]) - 12)
            right = min(len(event["text"]), max(m["end"], point + len(cue)) + 16)
            spans = people._spans(event, left, right, "REQ-08")
            key = role, m["event_id"]
            if key in evidence[pid]:
                raise ValueError(("duplicate vote", pid, key))
            evidence[pid][key] = dict(
                role=role, cue=cue, event_id=m["event_id"], para_id=m["para_id"],
                year=m["year"], page=m["page"], alias=m["alias"],
                raw_start=m["raw_start"], raw_end=m["raw_end"],
                evidence_spans=spans, basis=event["raw_text"][left:right],
                source_type=m["source_type"], confidence=m["confidence"],
                reviewer="scripts/build_circles.py:source-check", review_status="unreviewed")

    required = social.keys() - excluded.keys()
    if not required or required != evidence.keys() or ADJUDICATIONS.keys() - required:
        raise ValueError(("unresolved people", required ^ evidence.keys()))
    circles = {}
    for pid in sorted(required):
        roles = list(evidence[pid].values())
        review = ADJUDICATIONS.get(pid)
        verified = None
        if review is not None:
            if (not review["reviewer"] or not review["basis"] or review["version"] != VERSION
                    or (review["primary"], review["event_id"]) not in evidence[pid]):
                raise ValueError(("unsupported adjudication", pid))
            verified = review["primary"]
        main, cross, counts = decide(roles, verified)
        circles[pid] = dict(person_id=pid, version=VERSION, roles=roles, votes=counts,
                            adjudication=review, verified_primary=verified,
                            primary_circle=main, cross_circle=cross)
    return circles, excluded


def main():
    paths = [Path("data/hbh_events_raw.json"), Path("data/alias_map.json")]
    source, names = [json.loads(p.read_text(encoding="utf-8-sig")) for p in paths]
    provenance = source["provenance"]
    if (names["provenance"] != provenance or provenance["source"] != SOURCE.as_posix()
            or provenance["document_id"] != sha256(SOURCE.read_bytes()).hexdigest()):
        raise ValueError("source mismatch")
    events = source["outputs"]["events"]
    aliases = {a["alias"]: a for a in names["outputs"]["aliases"]}
    if (len(aliases) != len(names["outputs"]["aliases"]) or len(aliases) != names["counts"]["aliases"]
            or len(events) != source["counts"]["events"] or len({e["event_id"] for e in events}) != len(events)):
        raise ValueError("duplicate or incomplete inputs")
    circles, excluded = build_circles(events, aliases)
    counts = dict(persons=len(circles), roles=sum(len(c["roles"]) for c in circles.values()),
                  cross_circle=sum(c["cross_circle"] for c in circles.values()), excluded=len(excluded))
    inputs = {p.as_posix(): sha256(p.read_bytes()).hexdigest() for p in paths}
    result = dict(outputs=dict(circles=circles, exclusions=excluded), counts=counts, issues=[],
                  provenance=dict(provenance, inputs=inputs, version=VERSION))
    TARGET.parent.mkdir(exist_ok=True)
    TARGET.write_bytes(json.dumps(result, ensure_ascii=False, indent=2).encode())
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
