"""Build the alias PK table from dated biographies and correspondence."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import people
from pipeline.word_pages import SOURCE

DATA = Path("data")
TARGET = DATA / "alias_map.json"
# Preserve offsets: match typographical variants in place, never rewrite the event.
DATES = re.compile(r"(三子映（火\+勇）|[㐀-鿿\U00020000-\U000323af]{2,4})"
                   r"(?:[A-Z][a-zA-Z. \u00a0]+)?[（(](\d{4})(?:——|[—–\-~～至到一－]) *(\d{4})[）)]")
STYLE = re.compile(r"[，。]*(?:原名|又名|一名|改名|本名|谱名|别名|笔名|名|讳|字|又字|一字|号|晚号|别号|又号|别署|自署|一作)([一-鿿]{1,5}(?:、[一-鿿]{1,5})*)(?=[，。])")
LETTER = re.compile(r"^(?:与|致|复|寄|答)?([一-鿿]{2,4}?)(?:来书|来函|来信|书|信|函)：")
NON_NAMES = {"二妹乃耐", "南社入社", "征集资料", "四弟", "与公"}
SIGNATURE = re.compile(r"^([一-鿿]{2,4}?)(?:自题|题跋|题|跋|序|记)：")
CATALOG = re.compile(r"(?:^|[，、）：])([一-鿿]{2,4})（《")
# Rows, not a name-keyed dict: repeated contributions must be unioned.
MANUAL = (
    ("侯士泰", "侯石泰"), ("汪律本", "汪鞠友"), ("郑履端", "郑茮亭"),
    ("陈三立", "伯严 陈伯严"), ("陈三立", "散原 陈散原 散原老人"),
    ("张虹", "张谷雏"), ("胡韫玉", "胡朴安 朴安"),
    ("陈柱", "陈柱尊"), ("高燮", "高夑"), ("许士骐", "许士祺"),
    ("费范九", "费师洪"), ("许承尧", "许际唐 际唐"),
    ("黄懋赓", "黄赓 黄仲方 懋赓 元昌 仲方 仲芳"),
    ("黄懋贡", "黄贡 懋贡 元清 廉叔"), ("黄懋赞", "黄赞 懋赞 元秀 晋新"),
    ("王准", "伯尹 王伯尹"), ("陈邦福", "墨移"), ("蒋莲僧", "蒋瑞麒"),
    ("汪福熙", "劼修"), ("汪克劭", "汪勗予"), ("朱祖谋", "彊村"),
    ("黄用明", "黄映容 映容"), ("顾飞", "顾默飞 默飞"),
    ("黄崇惺", "次荪"), ("黄济川", "梅溪"), ("许恭寿", "品三"),
    ("鲍振炳", "蔚文"), ("过旭初", "过遇春"), ("郑文焯", "郑叔问"),
    ("刘贞晦", "景晨"), ("吴秉钧", "吴衡之"), ("瞿宣颖", "瞿兑之"),
    ("黄公渚", "黄匑厂"), ("邓椿澍", "邓春澍"),
    ("黄用明", "用明"), ("朱少屏", "朱葆康"),
)
RELATIVES = {"二弟赓": "黄懋赓", "三弟贡": "黄懋贡", "四弟赞": "黄懋赞",
             "三子映（火+勇）": "黄用明", "家苏可拉": "苏可拉",
             "姓王名准": "王准", "名瑞麒": "蒋莲僧", "今关天彭": "今关天彭"}


def identity(token):
    if token in RELATIVES:
        return RELATIVES[token]
    if re.fullmatch("[长次四五][子女]映.", token):
        return "黄" + token[2:]
    name = people.PREFIX.sub("", token) if len(token) > 2 else token
    if (len(name) >= 2 and name not in people.EXCLUDED
            and not re.search(r"[的了是在卒第省县市]|^[姓一二三四五六七八九十长次]", name)):
        return name


def styles(name, text, pos, corpus):
    while match := STYLE.match(text, pos):
        pos = match.end()
        for item in match[1].split("、"):
            token = item.removesuffix("等")
            if token in people.EXCLUDED:
                continue
            if len(token) > 1 and token not in {"万里", "自在"}:
                yield token, match
            if len(token) <= 2 and not token.startswith(name[0]) and name[0]+token in corpus:
                yield name[0] + token, match


def build_aliases(events):
    reviewed = [dict(standard_name=n, aliases=a.split()) for n, a in MANUAL]
    evidence = defaultdict(list)
    corpus = "\n".join(e["text"] for e in events)
    candidates = set()
    for event in events:
        text = event["text"]
        for m in DATES.finditer(text):
            b, d = int(m[2]), int(m[3])
            if not (1750 <= b <= 1950 and b < d < b + 110):
                continue
            name = identity(m[1])
            if not name:
                raise ValueError(("unresolved biography", m[0]))
            start = m.end(1)-len(name) if m[1].endswith(name) else m.start()
            evidence[name].extend(people._spans(event, start, m.end(), "S1.42"))
            tokens = []
            if m[1] == "三子映（火+勇）":
                tokens.extend(["映容", "用明"])
            for token, clause in styles(name, text, m.end(), corpus):
                tokens.append(token)
                evidence[token].extend(people._spans(event, clause.start(), clause.end(), "style"))
            if name.startswith("黄映"):
                tokens.append(name[1:])
            reviewed.append(dict(standard_name=name, aliases=tokens, birth_year=b, death_year=d))
        for rule, pattern in (("letter", LETTER), ("signature", SIGNATURE), ("catalog", CATALOG)):
            for match in pattern.finditer(text):
                token = match[1].removesuffix("等")
                if (token in NON_NAMES or token in people.EXCLUDED or len(token) < 2
                        or token in {"合影", "戊子年", "不方不圆"} or token.startswith("其")
                        or token.endswith("题")):
                    continue
                candidates.add(token)
                start = match.start(1)
                evidence[token].extend(people._spans(event, start, start+len(token), rule))

    # Dates are already decoded above, including split names and compound surnames.
    aliases = people.build_aliases([], reviewed)
    reviewed.extend(dict(standard_name=t) for t in sorted(candidates - aliases.keys()))
    aliases = people.build_aliases([], reviewed)
    rows = []
    for token, person in sorted(aliases.items()):
        name = person["standard_name"]
        life = [s for a in person["aliases"] for s in evidence[a] if s["rule_id"] == "S1.42"]
        spans = evidence[token].copy()
        origin = "owner" if name == people.OWNER else "manual"
        if evidence[token] and name != people.OWNER:
            origin = "lifespan" if any(s["rule_id"] == "S1.42" for s in spans) else spans[0]["rule_id"]
        literal_missing = not spans and token not in corpus
        if not spans:
            anchor = name if literal_missing else token
            rule = "identity_only" if literal_missing else "literal"
            for event in events:
                pos = event["text"].find(anchor)
                if pos >= 0:
                    spans = people._spans(event, pos, pos+len(anchor), rule)
                    break
            if not spans:
                spans = [dict(s, rule_id="identity_only") for s in life]
            if not spans:
                raise ValueError(("missing identity evidence", token))
        rows.append(dict(person, alias=token, origin=origin, evidence=spans,
                         life_evidence=life, review_status="unreviewed",
                         evidence_reason="manual alias; no literal occurrence" if literal_missing else None,
                         years_reason=None if life else "no dated biography",
                         rule_id="S1.42" if origin == "lifespan" else "S1.43"))
    return rows


def main():
    source = json.loads((DATA / "hbh_events_raw.json").read_text(encoding="utf-8-sig"))
    events = source["outputs"]["events"]
    if (not events or len(events) != source["counts"]["events"]
            or len({e["event_id"] for e in events}) != len(events)
            or any(e["kind"] != "content" for e in events)
            or sha256(SOURCE.read_bytes()).hexdigest() != source["provenance"]["document_id"]):
        raise ValueError("invalid chronology or source")
    rows = build_aliases(events)
    counts = dict(aliases=len(rows), persons=len({r["person_id"] for r in rows}))
    table = dict(outputs=dict(aliases=rows), counts=counts, issues=[], provenance=source["provenance"])
    TARGET.write_bytes(json.dumps(table, ensure_ascii=False, separators=(",", ":")).encode())
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
