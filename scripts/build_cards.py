"""离线生成独立画史卡，不向年谱或图谱写入记录。"""

import json
from pathlib import Path


def build_cards():
    source = "郭熙述、郭思编《林泉高致集·山水训》"
    return [
        {
            "card_id": "art_history:linquan:distance",
            "source": source,
            "citation": "山有三远。自山下而仰山巅，谓之高远；自山前而窥山后，谓之深远；自近山而望远山，谓之平远。",
            "scope": "仅解释山水画的空间构图，不据此判定黄宾虹的师承或具体作品。",
            "text": "画史一般认为：山水画的“三远”可从观看位置理解：仰望山巅为高远，向山后探看为深远，从近山望向远山为平远。",
            "review_status": "unreviewed",
        },
        {
            "card_id": "art_history:linquan:seasons",
            "source": source,
            "citation": "春山淡冶而如笑，夏山苍翠而如滴，秋山明净而如妆，冬山惨淡而如睡。",
            "scope": "仅解释山水画的四时景象，不据此推断黄宾虹的游踪或作画日期。",
            "text": "画史一般认为：山色可以传达季节变化，春山淡冶，夏山苍翠，秋山明净，冬山惨淡。",
            "review_status": "unreviewed",
        },
    ]


if __name__ == "__main__":
    cards = build_cards()
    output = Path("data/art_history_cards.json")
    output.write_bytes((json.dumps(cards, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"{output.as_posix()}: {len(cards)} cards")
