"""Run from the candidate root: python tests/test_data_cases.py."""
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data_cases as checks


class D(unittest.TestCase):
    def provenance(self):
        """D.provenance"""
        checks.provenance()

    def inputs(self):
        """D.inputs"""
        checks.inputs()

    def pipeline(self):
        """D.pipeline"""
        checks.pipeline(self)

    def pages_dates(self):
        """D.pages_dates"""
        for verify in (checks.pages, checks.check_tsv, checks.check_simple, checks.dates):
            with self.subTest(check=verify.__name__):
                verify()

    def sources(self):
        """D.sources"""
        checks.sources()

    def people(self):
        """D.people"""
        checks.people()

    def places(self):
        """D.places"""
        with self.subTest(table="hbh_locations"):
            checks.locations()
        with self.subTest(table="hbh_residences"):
            checks.calendar()
        with self.subTest(anchor_at="1937-06-22"):
            checks.boundary("1937-06-22")

    def themes(self):
        """D.themes"""
        for verify in (checks.topics, checks.creations, checks.density):
            with self.subTest(check=verify.__name__):
                verify()

    def graph(self):
        """D.graph"""
        nodes, edges = checks.graph()
        original = next(e for e in edges if e["type"] == "CREATED")
        broken = dict(original, target=original["event_id"])
        broken["properties"] = dict(original["properties"],
                                    direction=[original["source"], broken["target"]])
        with self.assertRaisesRegex(AssertionError, r"CREATED\.target"):
            checks.validate_edges([broken], nodes)
        with self.assertRaisesRegex(AssertionError, "duplicate edge"):
            checks.validate_edges([original, dict(original, id="duplicate")], nodes)


CASES = {
    "AC-02": "D.provenance", "AC-03": "D.inputs", "AC-05": "D.pipeline",
    "AC-06": "D.pages_dates", "AC-07": "D.sources", "AC-08": "D.people",
    "AC-09": "D.places", "AC-10": "D.themes", "AC-11": "D.graph",
}


def load_tests(loader, tests, pattern):
    if not __debug__:
        raise RuntimeError("Chronicle assertions require unoptimized Python")
    return unittest.TestSuite(D(title.split(".")[1]) for title in CASES.values())


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestChronicleEvidence(unittest.TestCase):
    """Additional discovery cases; the script's frozen D suite remains unchanged."""

    def test_provenance(self):
        with self.subTest("D.provenance"):
            raw = "".join(p["raw_para"] for p in checks.data("paragraphs"))
            for event in checks.events().values():
                spans = event["evidence_spans"]
                checks.evidence(event, spans)
                self.assertEqual(event["raw_text"], "".join(
                    raw[s["raw_start"]:s["raw_end"]] for s in spans), event["event_id"])
            cards = checks.data("art_history_cards")
            self.assertTrue(cards)
            for card in cards:
                self.assertTrue(card["text"].startswith("画史一般认为"))
                self.assertNotIn(card["card_id"], checks.events())

    def test_inputs(self):
        with self.subTest("D.inputs"):
            import olefile
            with checks.DOC.open("rb") as stream:
                self.assertEqual(checks.sha256(stream.read()).hexdigest(), checks.DOCUMENT_ID)
                stream.seek(0)
                with olefile.OleFileIO(stream) as doc:
                    self.assertEqual(doc.get_metadata().num_pages, 638)
                    self.assertTrue(doc.exists("WordDocument"))
            bounds = checks.data("page_boundaries")
            self.assertEqual(bounds["document_id"], checks.DOCUMENT_ID)
            self.assertEqual(len(bounds["pages"]), bounds["actual_pages"])
            self.assertEqual({e["year"] for e in checks.events().values()}, set(range(1865, 1956)))

    def test_pipeline(self):
        from io import BytesIO
        from pipeline.environment import read_text, write_text
        with self.subTest("D.pipeline"):
            exported = BytesIO("452\t入住石駙馬後宅七號。".encode("utf-8-sig"))
            result = BytesIO()
            write_text(result, read_text(exported))
            self.assertEqual(result.getvalue(), "452\t入住石駙馬後宅七號。".encode())
            manifest = checks.read("indexes/manifest.json")
            for path, digest in manifest["outputs"].items():
                self.assertEqual(checks.sha256(Path(path).read_bytes()).hexdigest(), digest, path)

    def test_pages_dates(self):
        with self.subTest("D.pages_dates", file=str(checks.TSV)):
            lines = checks.clean(checks.TSV).splitlines()
            self.assertEqual(len(lines), len(checks.data("paragraphs")))
            checks.check_tsv()
        with self.subTest("D.pages_dates", file=str(checks.SIMPLE)):
            text = checks.clean(checks.SIMPLE)
            self.assertEqual(text.count("[P_"), checks.data("page_boundaries")["actual_pages"])
            checks.check_simple()
        with self.subTest("D.pages_dates", date="1955-09-15"):
            entry, = [e for e in checks.events().values() if "下午登永年轮" in e["text"]]
            self.assertEqual(entry["date"], "1955-09-15")
            self.assertTrue(entry["posthumous_or_addendum"])
            self.assertFalse(entry["trajectory_eligible"])

    def test_sources(self):
        with self.subTest("D.sources"):
            layer = checks.index(checks.output("hbh_source_layer")["sources"], "event_id")
            self.assertEqual(layer.keys(), checks.events().keys())
            for eid, row in layer.items():
                event = checks.events()[eid]
                checks.evidence(event, row["evidence_spans"])
                self.assertEqual((row["source_type"], row["confidence"]),
                                 (event["source_type"], event["confidence"]), eid)

    def test_people(self):
        with self.subTest("D.people"):
            rows = checks.output("hbh_interactions")["interactions"]
            raw = "".join(p["raw_para"] for p in checks.data("paragraphs"))
            years, types = checks.interaction_counts(rows, raw)
            people = checks.index(checks.output("hbh_persons")["persons"], "person_id")
            self.assertTrue(years.keys() <= people.keys())
            for pid, person in people.items():
                self.assertEqual(person["byYear"], dict(years[pid]), pid)
                self.assertEqual(person["typeCounts"], dict(types[pid]), pid)
                self.assertEqual(person["total"], sum(years[pid].values()), pid)
            with self.assertRaisesRegex(AssertionError, "duplicate action"):
                checks.interaction_counts([rows[0], dict(rows[0])], raw)

    def test_places(self):
        from pipeline.geography import anchor_at
        out = checks.output("hbh_residences")
        daily = checks.index(out["daily_anchors"], "date")
        day = "1937-06-22"
        with self.subTest("D.places", evidence=day):
            candidate, = [r for r in out["candidates"] if r["start"] == day]
            event = checks.events()[candidate["event_id"]]
            raw = "".join(p["raw_para"] for p in checks.data("paragraphs"))
            checks.validate_transition(day, daily[day], event, raw)
            self.assertEqual(daily["1937-06-21"]["place_id"], "place:上海")
            broken = dict(daily[day], place_id="place:上海")
            with self.assertRaisesRegex(AssertionError, "wrong boundary place"):
                checks.validate_transition(day, broken, event, raw)
        for pending in ("1907-01-01", "1948-09-16", "1948-10-10"):
            with self.subTest("D.places", unresolved=pending):
                self.assertEqual(daily[pending]["status"], "unresolved_transition")
                self.assertIsNone(daily[pending]["place_id"])
                self.assertIsNone(daily[pending]["residence_id"])
        with self.subTest("D.places", anchor_at=day):
            actual = anchor_at(day)
            self.assertEqual(actual["place_id"], daily[day]["place_id"])
            self.assertEqual(actual["residence_id"], daily[day]["residence_id"])

    def test_themes(self):
        with self.subTest("D.themes"):
            topics = checks.index(checks.output("hbh_topics")["topics"], "event_id")
            self.assertEqual(topics.keys(), checks.events().keys())
            for eid, row in topics.items():
                self.assertEqual(row["text"], checks.events()[eid]["text"], eid)
                self.assertEqual(row["source"]["event_id"], eid)
                self.assertTrue(row["topics"], eid)
                if "其他" in row["topics"]:
                    self.assertEqual(row["topics"], ["其他"], eid)

    def test_graph(self):
        with self.subTest("D.graph"):
            graph = checks.output("hbh_knowledge_graph")
            nodes = checks.index(graph["nodes"], "id")
            edge = next(e for e in graph["edges"] if e["type"] == "CREATED")
            self.assertEqual(nodes[edge["target"]]["kind"], "artworks")
            checks.validate_edges([edge], nodes)
            wrong = dict(edge, target=edge["event_id"])
            wrong["properties"] = dict(edge["properties"], direction=[edge["source"], wrong["target"]])
            with self.assertRaisesRegex(AssertionError, r"CREATED\.target"):
                checks.validate_edges([wrong], nodes)
