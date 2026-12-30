"""Read-only Chronicle checks. All paths are relative to the candidate root."""
from collections import Counter, defaultdict
from functools import cache
from hashlib import sha256
from importlib import import_module
from io import BytesIO
import json
from pathlib import Path
import re

DOC = Path("raw_data/黄賓虹年譜黄賓虹年譜1.doc")
DOCUMENT_ID = "4852d435d119216dd9734756317e0f11cd5ae90c1c6311122cfba98ec1c9228a"
TSV = Path("data/paras_with_pages.txt")
SIMPLE = Path("data/huangbinhong_simplified.txt")
YEARS = range(1865, 1956)
TABLES = """simplified_text text_alignment hbh_events_raw hbh_source_layer alias_map
hbh_persons hbh_interactions places hbh_locations hbh_residences hbh_topics
hbh_creations artworks hbh_density hbh_knowledge_graph""".split()
AUDITS = ("config/circles.json", "audit/results/health_candidates.json",
          "audit/results/rejected_edges.json")


def clean(path):
    text = Path(path).read_bytes().decode("utf-8")
    assert text and not re.search(r"\ufeff|\ufffd|\?{2}", text), str(path)
    return text


def unique(pairs):
    result = dict(pairs)
    assert len(result) == len(pairs), "duplicate JSON key"
    return result


def read(path):
    return json.loads(clean(path), object_pairs_hook=unique)


def data(name):
    return read(f"data/{name}.json")


def output(name):
    return data(name)["outputs"]


def index(rows, key):
    result = {row[key]: row for row in rows}
    assert result and len(result) == len(rows) and all(result), key
    return result


@cache
def events():
    return index(output("hbh_events_raw")["events"], "event_id")


def evidence(event, spans):
    assert spans, event["event_id"]
    for s in spans:
        assert s["event_id"] == event["event_id"] and s["para_id"] == event["para_id"]
        assert s["rule_id"] and any(
            f["page"] == s["page"] and f["start"] <= s["raw_start"] < s["raw_end"] <= f["end"]
            for f in event["fragments"]), s


def provenance():
    from check_cards import validate_cards, check_isolation
    from check_events import check_position

    cards = data("art_history_cards")
    validate_cards(cards)
    origin = data("hbh_events_raw")["provenance"]
    assert origin["source"] == DOC.as_posix()
    assert origin["document_id"] == sha256(DOC.read_bytes()).hexdigest() == DOCUMENT_ID
    assert origin["layout_id"] == data("page_boundaries")["layout_id"]
    for path in [*(f"data/{name}.json" for name in TABLES), *AUDITS]:
        table = read(path)
        assert all(table["provenance"][k] == v for k, v in origin.items()), path
        check_isolation(table, cards, path)
    rows = {}
    aligned = output("text_alignment")["paragraphs"]
    for line, (row, raw) in enumerate(zip(aligned, data("paragraphs"), strict=True), 1):
        assert all(row[k] == v for k, v in raw.items()), line
        rows[row["para_id"]] = line, row
    assert len(rows) == len(aligned)
    assert {e["year"] for e in events().values()} == set(YEARS)
    for eid, event in events().items():
        check_position(eid, event, rows)
    for row in output("hbh_density")["density"]:
        ids = row["event_ids"]
        assert len(ids) == row["event_count"] == len(set(ids))
        assert row["evidence_spans"] == [
            dict(event_id=eid, para_id=events()[eid]["para_id"], page=f["page"],
                 raw_start=f["start"], raw_end=f["end"], rule_id="S1.73")
            for eid in ids for f in events()[eid]["fragments"]
        ], (row["year"], row["month"])


@cache
def measured():
    from pipeline import word_pages

    assert word_pages.SOURCE.resolve() == DOC.resolve()
    layout = {}
    with word_pages.open_chronicle() as doc:
        assert doc.ReadOnly and Path(doc.FullName).resolve() == DOC.resolve()
        pages = word_pages.repaginate(doc, layout)
        rows = word_pages.export_paragraphs(doc, pages)
        full = "".join(r["raw_para"] for r in rows)
        for page, span in zip(pages, pages.page_source, strict=True):
            assert full[page["raw_start"]:page["raw_end"]] == span.Text, page["page"]
    return layout, list(pages), rows


def inputs():
    import olefile

    with DOC.open("rb") as stream:
        raw = stream.read()
        assert sha256(raw).hexdigest() == DOCUMENT_ID
        with olefile.OleFileIO(BytesIO(raw)) as ole:
            assert ole.exists("WordDocument")
            saved = ole.get_metadata().num_pages
    layout, pages, _ = measured()
    print(f"D.inputs {len(raw)} bytes vs 2.52 MB; saved={saved} vs 638; "
          f"measured={len(pages)} vs ~637; delta={len(pages)-saved}")
    assert round(len(raw)/1_000_000, 2) == 2.52
    assert saved == layout["saved_pages"] == 638
    assert len(pages) == data("page_boundaries")["actual_pages"] >= 600
    assert sha256(DOC.read_bytes()).hexdigest() == DOCUMENT_ID
    rows = list(events().values())
    assert sorted({e["year"] for e in rows}) == list(YEARS)
    assert rows[0]["date"] == "1865-01-27" and "生于浙江金华" in rows[0]["text"]
    death, = [e for e in rows if e["date"] == "1955-03-25" and "长辞人间" in e["text"]]
    assert death["page"] == 622 and death["trajectory_eligible"]
    assert output("hbh_residences")["annual_anchors"][-1]["place_id"] == "place:杭州"


def pipeline(case):
    for name in "win32com.client zhconv olefile fastapi uvicorn playwright PIL networkx scipy".split():
        with case.subTest(dependency=name):
            assert import_module(name).__name__ == name
    from pipeline import environment, chronology, graph
    from scripts.build_graph import read_tables

    stream = BytesIO()
    environment.write_text(stream, environment.read_text(BytesIO("年譜".encode("utf-8-sig"))))
    assert stream.getvalue() == "年譜".encode()
    paths = [TSV, SIMPLE, *AUDITS, "data/paragraphs.json", "data/page_boundaries.json",
             "data/art_history_cards.json", "indexes/manifest.json", "indexes/retrieval.json",
             *(f"data/{name}.json" for name in TABLES)]
    for path in paths:
        with case.subTest(file=str(path)):
            assert Path(path).is_file(), str(path)
            clean(path)
    manifest = read("indexes/manifest.json")
    assert set(manifest["outputs"]) == {"indexes/retrieval.json"}
    assert {DOC.as_posix(), "data/hbh_knowledge_graph.json", "data/hbh_events_raw.json",
            "data/hbh_source_layer.json", "config/circles.json"} <= manifest["inputs"].keys()
    for path, digest in (manifest["inputs"] | manifest["outputs"]).items():
        assert Path(path).resolve().is_relative_to(Path.cwd())
        assert sha256(Path(path).read_bytes()).hexdigest() == digest, path
    for name in TABLES:
        table = data(name)
        assert table["counts"] and table["outputs"] and isinstance(table["issues"], list), name
        assert table["provenance"]["document_id"] == DOCUMENT_ID, name
        for k, rows in table["outputs"].items():
            if isinstance(rows, list) and type(table["counts"].get(k)) is int:
                assert len(rows) == table["counts"][k], (name, k)
    # Replay in memory; never run a builder's publishing entry point.
    baseline = chronology.simplify(data("paragraphs"))
    assert baseline["outputs"] == {**output("text_alignment"), **output("simplified_text")}
    split = chronology.split_events(baseline)["outputs"]
    assert [e["event_id"] for e in split["events"]] == list(events())
    tables, batch = read_tables()
    replay = graph.build_graph(tables, {})
    saved = data("hbh_knowledge_graph")
    assert saved["provenance"] == batch and saved["counts"] == replay["counts"]
    assert saved["outputs"]["edges"] == replay["outputs"]["edges"]


def pages():
    from zhconv import convert

    layout, pages, rows = measured()
    bounds = data("page_boundaries")
    assert all(bounds[k] == v for k, v in layout.items())
    assert bounds["pages"] == pages and rows == data("paragraphs")
    aligned = output("text_alignment")
    cursor = 0
    for row, coords, simple in zip(rows, bounds["paragraphs"], aligned["paragraphs"], strict=True):
        assert row == dict(coords, raw_para=row["raw_para"])
        assert simple == dict(row, text=convert(row["raw_para"], "zh-hans"),
                              simple_start=cursor, simple_end=row["raw_end"])
        for f in row["fragments"]:
            page = pages[f["page"]-1]
            assert page["raw_start"] <= cursor == f["start"] < f["end"] <= page["raw_end"]
            cursor = f["end"]
        assert cursor == row["raw_end"]
    assert cursor == pages[-1]["raw_end"]
    assert aligned["anchors"] == [dict(page=p["page"], raw_start=p["raw_start"],
                                      simple_start=p["raw_start"]) for p in pages]


def check_tsv():
    text = clean(TSV)
    for line, row in zip(text.splitlines(), data("paragraphs"), strict=True):
        page, encoded = line.split("\t")
        assert int(page) == row["page"] == row["fragments"][0]["page"]
        assert json.loads('"' + encoded + '"') == row["raw_para"], row["para_id"]


def check_simple():
    text = clean(SIMPLE)
    assert text == output("simplified_text")["text"]
    bare = "".join(row["text"] for row in output("text_alignment")["paragraphs"])
    assert re.sub(r"\[P_\d+\]", "", text) == bare
    assert text == "".join(f"[P_{p['page']}]" + bare[p["raw_start"]:p["raw_end"]]
                           for p in data("page_boundaries")["pages"])


def dates():
    from pipeline.chronology import parse_date, split_events, simplify

    table = data("hbh_events_raw")
    out = table["outputs"]
    heads = out["headings"]
    assert [h["year"] for h in heads] == sorted(h["year"] for h in heads)
    assert set(YEARS) - {h["year"] for h in heads} == {1903}
    gap, = table["issues"]
    assert gap["year"] == 1903 and gap["cycle"] == "癸卯" and gap["evidence_spans"]
    raw = "".join(p["raw_para"] for p in data("paragraphs"))
    for s in gap["evidence_spans"]:
        evidence(events()[s["event_id"]], [s])
        assert s["page"] == 70 and raw[s["raw_start"]:s["raw_end"]] == "癸卯"
    rows = output("text_alignment")["paragraphs"]
    replay = split_events({"outputs": {"paragraphs": rows}, "provenance": {}})["outputs"]
    assert heads == replay["headings"] and out["excluded"] == replay["excluded"]
    for h in heads:
        assert len(h["text"]) <= 60 and not re.search('[：:“”「」"]', h["text"])
        assert int(re.match(r"^公元\s*(\d{4})\s*年", h["text"])[1]) == h["year"]
    assert {x["reason"] for x in out["excluded"]} == {"front_matter", "running_header"}
    previous = 1865
    appendix = False
    grouped = defaultdict(list)
    for e, parsed in zip(out["events"], replay["events"], strict=True):
        year = e["year"]
        assert previous <= year <= 1955 and e["raw_start"] >= heads[0]["raw_end"]
        previous = year
        grouped[year].append(e["event_id"])
        assert all(parsed[k] == e[k] for k in ("event_id", "fragments", "raw_text", "text"))
        assert year == (1903 if e["event_id"] in gap["event_ids"] else parsed["year"])
        assert all(e[k] == v for k, v in parse_date(e["text"], year).items()), e["event_id"]
        appendix |= e["date"] > "1955-03-25"
        pending = not appendix and e["date"] in ("1955", "1955-03")
        assert e["posthumous_or_addendum"] is appendix and e["death_boundary_unresolved"] is pending
        assert e["trajectory_eligible"] is not (appendix or pending or year == 1903)
    assert out["years"] == [dict(year=y, event_ids=grouped[y]) for y in YEARS]
    for phrase, when in (("公元1911年离粤返苏", "1912"), ("下午登永年轮", "1955-09-15")):
        match, = [e for e in events().values() if phrase in e["text"]]
        assert match["date"] == when
    assert match["posthumous_or_addendum"] and not match["trajectory_eligible"]
    tokens = {word: "1912" for word in "春 夏 秋 冬 是年 六七月间".split()}
    tokens.update({"3月25日": "1912-03-25", "闰二月廿日": "1912-02-20",
                   "十二月卅日": "1912-12-30", "十二月三十一日": "1912-12-31"})
    for i, m in enumerate("一 二 三 四 五 六 七 八 九 十 十一 十二".split(), 1):
        tokens[m+"月"] = f"1912-{i:02}"
    for i, n in enumerate("一二三四五六七八九", 1):
        tokens["三月初"+n+"日"] = f"1912-03-0{i}"
        tokens["三月二十"+n+"日"] = f"1912-03-2{i}"
    for token, when in tokens.items():
        result = parse_date(token, 1912)
        assert result["date"] == when and result["date_raw"] == token, token
        assert result["leap_month"] == token.startswith("闰")
    lines = ["公元1912年存考：正文", "公元1911年追述", "公元1913年"+"甲"*54,
             "公元1914年：“引文”", "前公元1912年壬子四十八岁后"]
    pos, fixture = 0, []
    for i, line in enumerate(lines):
        end = pos + len(line)
        fixture.append(dict(para_id=str(i), raw_para=line, raw_start=pos, raw_end=end,
                            page=1, fragments=[dict(start=pos, end=end, page=1)]))
        pos = end
    result = split_events(simplify(fixture))["outputs"]["events"]
    assert [e["text"] for e in result] == ["存考：正文", *lines[1:4], "前后"]
    assert all(e["year"] == 1912 for e in result)


def sources():
    from check_sources import validate
    from pipeline.sources import classify_source

    layer = index(output("hbh_source_layer")["sources"], "event_id")
    paras = index(output("text_alignment")["paragraphs"], "para_id")
    nodes = index([n for n in output("hbh_knowledge_graph")["nodes"]
                   if n["kind"] == "events"], "id")
    assert layer.keys() == events().keys() == nodes.keys()
    for eid, event in events().items():
        row, node = layer[eid], nodes[eid]
        validate(event, row, paras[event["para_id"]])
        assert node["event_id"] == eid and node["source_type"] == row["source_type"], eid
        for field in ("source_type", "confidence"):
            assert node["properties"][field] == row[field], eid
    cases = {"按：自题": ("编者按语", .95), "录自自题": ("引用文献", .9),
             "自题": ("HBH自撰", .9), "无信号": ("他人记述", .6),
             "傅雷函：谈黄宾虹": ("他人记述", .6), "黄宾虹函：": ("HBH自撰", .85),
             "甲"*7+"仆": ("HBH自撰", .9), "甲"*8+"仆": ("他人记述", .6)}
    for pos, score in [(50, .9), (51, .85), (150, .85), (151, .6)]:
        cases["与傅雷书：".ljust(pos-1, "甲")+"余"] = ("他人记述" if pos == 151 else "HBH自撰", score)
    for text, (kind, score) in cases.items():
        assert classify_source(text) == dict(source_type=kind, confidence=score), text


def people():
    from check_aliases import check_aliases
    from check_social import check_disk
    from pipeline.people import extract_interactions

    check_aliases()
    check_disk()
    persons = index(output("hbh_persons")["persons"], "person_id")
    scholars = {pid for pid, p in persons.items() if p["is_scholar_source"]}
    assert set("王伯敏 黄警吾 汪世清 王中秀 卞孝萱 石谷风".split()) <= scholars
    for edge in output("hbh_knowledge_graph")["edges"]:
        assert scholars.isdisjoint((edge["source"], edge["target"])), edge["id"]
    for pid, p in persons.items():
        years = Counter({int(y): n for y, n in p["byYear"].items()})
        peaks = sorted(y for y in years if years[y] == max(years.values()))
        assert p["peakYears"] == peaks and p["peakYear"] == next(iter(peaks), None), pid
        assert p["total"] == sum(years.values()) == sum(p["typeCounts"].values()), pid
        assert p["long_companion"] == (pid not in scholars and p["total_mentions"] >= 5
                                      and p["last_mention"]-p["first_mention"] >= 40), pid
    alias = {"甲乙": dict(standard_name="甲乙", birth_year=1900)}
    for year, count in ((1897, 0), (1898, 1)):
        event = dict(year=year, text="致甲乙函", para_id="p", event_id="e", page=1, raw_start=0)
        assert len(extract_interactions([event], alias)) == count


def locations():
    from check_locations import Locations, SCENIC, ALIASES
    from pipeline.geography import resolve_places

    validator = Locations()
    places = output("places")["places"]
    validator.index = index(places, "place_id")
    assert {p["name"] for p in places if p["scenic_only"]} == SCENIC
    names = {}
    for p in places:
        validator.check_point(p)
        for token in [p["name"], *p["aliases"]]:
            assert token not in names and token not in ("宁", "闽")
            names[token] = p["name"]
    assert all(names[token] == value for token, value in ALIASES.items())
    table = data("hbh_locations")
    rows = table["outputs"]["locations"]
    index(rows, "location_id")
    counts = Counter(r["semantic_type"] for r in rows)
    assert set(counts) == {"居住", "实际游历", "通信去向", "画题/间接提及"}
    assert counts == table["counts"]["by_type"]
    seen = set()
    for r in rows:
        e = events()[r["event_id"]]
        a, b = r["span"]
        hit = (r["event_id"], a, b)
        assert hit not in seen, hit
        seen.add(hit)
        assert r["raw_name"] == e["text"][a:b]
        assert names[r["raw_name"]] == validator.index[r["place_id"]]["name"] == r["place"]
        for field in ("year", "source_type", "date", "trajectory_eligible", "posthumous_or_addendum"):
            assert r[field] == e[field], hit
        left, right = validator.check_semantics(r, e["text"])
        evidence(e, r["evidence"])
        coords = [i for f in e["fragments"] for i in range(f["start"], f["end"])]
        assert coords[left:right] == [i for s in r["evidence"]
                                      for i in range(s["raw_start"], s["raw_end"])], hit
    pattern = re.compile("|".join(sorted((n for n in names if len(n)>1), key=len, reverse=True)))
    for eid, e in events().items():
        for m in pattern.finditer(e["text"]):
            assert (eid, *m.span()) in seen, (eid, m[0])
    assert [r["category"] for r in resolve_places("居沪，赴黄山，寄北平，在上海画《黄山图》")] == [
        "居住", "实际游历", "通信去向", "画题/间接提及", "画题/间接提及"]
    for name in SCENIC:
        assert [r["category"] for r in resolve_places("卜居"+name)] == ["实际游历"]
    for text in ("赴黄山派", "访扬州八怪", "在北京时期", "傅雷赴黄山", "转寄至北平", "来友游黄山"):
        assert all(r["category"] != "实际游历" for r in resolve_places(text)), text
    assert not resolve_places("赴宁，居闽")
    for token in "沪杭苏穗":
        assert resolve_places("赴"+"甲"*5+token) and not resolve_places("赴"+"甲"*6+token)


def calendar():
    from check_residences import validate_calendar

    table = data("hbh_residences")
    days, years, unresolved = validate_calendar(table)
    print(f"D.places days={days} years={years} unresolved={unresolved}")
    out = table["outputs"]
    assert [(p["period"], p["start_year"], p["end_year"]) for p in out["periods"]] == [
        ("歙县/金华", 1865, 1907), ("上海", 1907, 1937), ("北平", 1937, 1948), ("杭州", 1948, 1955)]
    annual = index(out["annual_anchors"], "year")
    assert annual[1907]["status"] == "unresolved_transition" and annual[1907]["place_id"] is None
    assert annual[1937]["place_id"] == "place:北京"
    assert annual[1948]["place_id"] == annual[1955]["place_id"] == "place:杭州"
    assert years == 91 and unresolved > 0 and table["issues"]


def boundary(day):
    from pipeline.geography import anchor_at

    daily = index(output("hbh_residences")["daily_anchors"], "date")
    expected = daily[day]
    assert expected["status"] == "boundary" and expected["place_id"] == "place:北京"
    assert daily["1937-06-21"]["place_id"] == "place:上海"
    try:
        actual = anchor_at(day)
    except ValueError as exc:
        raise AssertionError(f"pipeline/geography.py anchor_at({day}) vs daily_anchors "
                             f"{expected['place_id']}: {exc}") from exc
    for key in ("place_id", "residence_id"):
        assert actual[key] == expected[key], (day, key, actual[key], expected[key])


def topics():
    from check_health import Health
    from check_topics import Topics, NAMES
    from pipeline.themes import tag_topics

    Health.setUpClass()
    health = Health()
    health.check_keys(health.rows)
    for row in health.rows:
        health.check_row(row)
    relatives = [[r["event_id"], r["offset"]] for r in health.rows if r["subject"] == "亲属"]
    assert relatives == health.report["outputs"]["relatives"]
    assert health.report["counts"] == dict(health_candidates=len(health.rows), relatives=len(relatives),
        subjects=Counter(r["subject"] for r in health.rows), included=sum(r["included"] for r in health.rows))
    Topics.setUpClass()
    validator = Topics()
    assert index(validator.rows, "event_id").keys() == events().keys()
    for row in validator.rows:
        validator.check_row(row)
    totals = Counter(t for r in validator.rows for t in r["topics"])
    assert totals.keys() == NAMES | {"其他"} and totals == validator.output["counts"]["by_topic"]
    for text, topic in (("执教", "教学育人"), ("致函", "通信往来"), ("黄宾虹作《黄山图》", "创作")):
        assert topic in tag_topics(dict(text=text))["topics"], text
    for text in "民国三年 《民国》 学校 学堂 学院 学生 石函 百函 函谷 苏曼殊病逝".split():
        assert tag_topics(dict(text=text))["topics"] == ["其他"], text


def creations():
    from check_creations import validate
    from pipeline.themes import bind_creations

    names = tuple(r["alias"] for r in output("alias_map")["aliases"] if r["person_id"] == "黄宾虹")
    hits = defaultdict(list)
    for r in output("hbh_locations")["locations"]:
        hits[r["event_id"]].append(r)
    rows = output("hbh_creations")["creations"]
    works = output("artworks")["artworks"]
    validate(rows, works, events(), names, "黄宾虹", hits,
             set(index(output("places")["places"], "place_id")), {})
    assert {r["action"] for r in rows} == set("作画 著述 题跋 篆刻 出版 书法".split())
    assert {r["genre"] for r in rows} == set("山水 花鸟 人物 书法 篆刻 其他".split())
    for name in "年谱 传记 日记 全集 选集 文集 词典 杂志 报 刊 丛书 汇编 地方志 县志".split():
        assert not bind_creations(dict(text=f"黄宾虹作《他人{name}》")), name


def density():
    from pipeline.themes import measure_density

    groups = defaultdict(list)
    for e in events().values():
        groups[e["year"], None].append(e)
        if e["month"] is not None:
            groups[e["year"], e["month"]].append(e)
    rows = output("hbh_density")["density"]
    assert Counter((r["year"], r["month"]) for r in rows) == Counter(
        (y, m) for y in YEARS for m in [None, *range(1, 13)])
    for r in rows:
        y, m = r["year"], r["month"]
        group = groups[y, m]
        assert r["event_ids"] == [e["event_id"] for e in group], (y, m)
        size = sum(len(e["text"]) for e in group)
        assert (r["event_count"], r["char_count"]) == (len(group), size), (y, m)
        unknown = [e for e in group if e["month"] is None]
        assert r["unknown_month_count"] == len(unknown)
        if m is None:
            assert r["unknown_month_char_count"] == sum(len(e["text"]) for e in unknown)
            assert r["unknown_month_event_ids"] == [e["event_id"] for e in unknown]
        window = list(range(y-5, y)) if y > 1907 and m is None else []
        total = sum(len(groups[t, None]) for t in window)
        assert r["baseline_years"] == window and r["baseline5"] == (total/5 if window else None)
        assert r["silent"] is (25*len(group) < 2*total and size < 800), (y, m)
    base = [dict(year=y, text="年", event_id=str(i)) for y in range(1903, 1908) for i in range(10)]
    for count, size, silent in [(3, 799, True), (4, 799, False), (3, 800, False)]:
        more = [dict(year=1908, event_id=str(i), text="年"*(size-count+1 if not i else 1))
                for i in range(count)]
        assert measure_density(base+more)[1908-1865]["silent"] is silent


def validate_edges(edges, nodes):
    seen = set()
    for edge in edges:
        assert set(edge) == {"id", "source", "target", "type", "year", "event_id", "properties"}
        key = tuple(edge[k] for k in ("source", "target", "type", "event_id"))
        assert key not in seen, f"duplicate edge {key}"
        seen.add(key)
        src, dst, relation, eid = key
        assert src in nodes and dst in nodes and eid in events(), key
        props = edge["properties"]
        assert props["direction"] == [src, dst] and props["verified"] is True
        evidence(events()[eid], props["evidence"])
        if relation == "CREATED":
            assert nodes[dst]["kind"] == "artworks", f"CREATED.target {dst}"
        if relation == "MENTIONS_CONCEPT" and nodes[dst]["properties"]["category"] == "情感":
            assert len(props["match"]) > 1 and props["context_confirmed"]
            assert events()[eid]["source_type"] == "HBH自撰" and nodes[eid]["properties"]["confirmed"]


def graph():
    import check_graph as oracle

    tables, origin = oracle.inputs()
    graph = data("hbh_knowledge_graph")
    audit = read("audit/results/rejected_edges.json")
    assert graph["provenance"] == audit["provenance"] == origin
    expected, rejected, orgs = oracle.original_candidates(tables)
    nodes = oracle.check_nodes(graph["outputs"]["nodes"], tables, orgs)
    edges = graph["outputs"]["edges"]
    counts = Counter(n["properties"]["category"] for n in nodes.values() if n["kind"] == "concepts")
    assert counts == {"墨法": 7, "笔法": 9, "画学": 20, "情感": 5}
    assert {e["type"] for e in edges} == oracle.ROLES.keys()
    validate_edges(edges, nodes)
    oracle.check_edges(edges, nodes, expected)
    rows = audit["outputs"]["rejected_edges"]
    oracle.check_rejections(rows, rejected, tables, expected)
    assert graph["counts"] == dict(nodes=Counter(n["kind"] for n in nodes.values()),
                                   edges=Counter(e["type"] for e in edges), rejected=len(rows))
    assert audit["counts"]["rejected_edges"] == len(rows)
    return nodes, edges


def validate_transition(day, anchor, event, raw):
    """Compare a daily boundary with its dated paragraph, not a reconstructed period."""
    assert event["date_precision"] == "day" and event["trajectory_eligible"], day
    assert anchor["date"] == day == event["date"], day
    assert anchor["status"] == "boundary", day
    assert anchor["place_id"] == "place:北京", "wrong boundary place"
    assert anchor["residence_id"] == f"residence:place:北京:{event['event_id']}", day
    assert event["page"] == 452 and event["date_raw"] == "6月22日"
    assert raw[event["raw_start"]:event["raw_end"]] == event["raw_text"]
    assert event["raw_text"].startswith("6月22日，入住石駙馬後宅七號。")


def interaction_counts(rows, raw):
    years, types = defaultdict(Counter), defaultdict(Counter)
    seen = set()
    for row in rows:
        pid = row["person_id"]
        event = events()[row["event_id"]]
        start, end = row["action_span"]
        assert row["verified"] is True and not row["is_scholar_source"], row["interaction_id"]
        assert row["action_id"] == f"{event['para_id']}:{start}:{end}", row["interaction_id"]
        key = event["event_id"], pid, row["action_id"]
        assert key not in seen, f"duplicate action {key}"
        seen.add(key)
        assert event["raw_start"] <= start < end <= event["raw_end"], key
        assert raw[start:end] == row["action_text"], key
        assert row["year"] == event["year"], key
        years[pid][str(event["year"])] += 1
        types[pid][row["type"]] += 1
    return years, types


def require_export(check, path, producer):
    """Report missing build inputs separately from malformed exported content."""
    from functools import wraps

    @wraps(check)
    def verify():
        assert path.is_file(), f"缺少同批产物 {path.as_posix()}（生成入口 {producer}）"
        check()

    return verify


check_tsv = require_export(check_tsv, TSV, "scripts/build_pages.py")
check_simple = require_export(check_simple, SIMPLE, "scripts/build_text.py")


def check_boundary_evidence(day):
    out = output("hbh_residences")
    daily = index(out["daily_anchors"], "date")
    anchor = daily[day]
    # A verified start can belong to an interval whose end is still unknown.
    record, = [row for row in out["candidates"] + out["residences"]
               if row["residence_id"] == anchor["residence_id"]]
    assert record["start"] == day and record["place_id"] == anchor["place_id"], day
    event = events()[record["event_id"]]
    raw = "".join(row["raw_para"] for row in data("paragraphs"))
    validate_transition(day, anchor, event, raw)
    for row in daily.values():
        if row["status"] == "unresolved_transition":
            assert row["place_id"] is None and row["residence_id"] is None, row["date"]
    return len(out["residences"])


def with_boundary_evidence(check):
    from functools import wraps

    @wraps(check)
    def verify(day):
        count = check_boundary_evidence(day)
        try:
            check(day)
        except AssertionError as exc:
            exc.add_note(f"data/hbh_residences.json: daily_anchors[{day}] 经原件第452页核对，"
                         f"默认 anchor_at 读取的 outputs.residences 共 {count} 条")
            raise

    return verify


boundary = with_boundary_evidence(boundary)


def with_export_diagnostics(check):
    """Identify missing prerequisites before the first D.pipeline file assertion."""
    from functools import wraps
    import sys

    @wraps(check)
    def verify(case):
        for path, producer in ((TSV, "scripts/build_pages.py"),
                               (SIMPLE, "scripts/build_text.py")):
            if not path.is_file():
                print(f"D.pipeline 缺少同批产物 {path.as_posix()}，生成入口 {producer}",
                      file=sys.stderr, flush=True)
        check(case)

    return verify


pipeline = with_export_diagnostics(pipeline)
